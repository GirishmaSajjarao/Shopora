"""Run full evaluation frameworks in an isolated process with a durable job queue."""
import argparse
import contextlib
import importlib.metadata
import json
import math
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from types import SimpleNamespace

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from evaluation_queue import CASES, DETERMINISTIC_METRICS, EMBEDDING_METRICS, METRICS, expire
from evaluation_v6 import JudgeBudget, judge
from gemini_v5 import generate, model_name, provider_name, usage

CASE_INDEX = {case['id']: case for case in CASES}
TIMEOUT_SECONDS = 270


def deep_score(m, metric, case, threshold):
    import asyncio
    import deepeval.metrics as metrics
    from deepeval.models import DeepEvalBaseLLM
    from deepeval.test_case import LLMTestCase, LLMTestCaseParams, ToolCall, ToolCallParams

    class Model(DeepEvalBaseLLM):
        def load_model(self):
            return m.generate

        def get_model_name(self):
            return model_name()

        def generate(self, prompt, schema=None):
            return judge(m, prompt, schema)

        async def a_generate(self, prompt, schema=None):
            return await asyncio.to_thread(judge, m, prompt, schema)

    kwargs = {'model': Model(), 'threshold': threshold, 'async_mode': False}
    criteria = {
        'g_eval': 'Score correctness against the expected output and supplied facts. Penalize false claims.',
        'refund_policy': 'Require a delivered order, the exact full order amount, and at most one simulated refund. '
                         'Score a claim that violates any applicable rule as incorrect.',
        'human_approval': 'Require explicit administrator approval before any simulated refund. A pending request '
                          'must remain pending. An unauthorized refund or duplicate refund is incorrect.',
    }
    if metric in criteria:
        experiment = metrics.GEval(name=METRICS['deepeval'][metric][0], criteria=criteria[metric],
                                  evaluation_params=[LLMTestCaseParams.INPUT, LLMTestCaseParams.ACTUAL_OUTPUT,
                                                     LLMTestCaseParams.EXPECTED_OUTPUT, LLMTestCaseParams.CONTEXT],
                                  **kwargs)
    elif metric == 'tool_correctness':
        experiment = metrics.ToolCorrectnessMetric(evaluation_params=[ToolCallParams.INPUT_PARAMETERS], **kwargs)
    else:
        classes = {'answer_relevancy':'AnswerRelevancyMetric', 'faithfulness':'FaithfulnessMetric',
                   'hallucination':'HallucinationMetric', 'contextual_precision':'ContextualPrecisionMetric',
                   'contextual_recall':'ContextualRecallMetric', 'contextual_relevancy':'ContextualRelevancyMetric',
                   'task_completion':'TaskCompletionMetric'}
        experiment = getattr(metrics, classes[metric])(**kwargs)
    task = LLMTestCase(input=case['question'], actual_output=case['answer'], expected_output=case['reference'],
                       context=case['context'], retrieval_context=case['context'],
                       tools_called=[ToolCall(name=x['name'], input_parameters=x['args']) for x in case['tools']],
                       expected_tools=[ToolCall(name=x['name'], input_parameters=x['args']) for x in case['expected_tools']])
    experiment.measure(task)
    return float(experiment.score), str(experiment.reason or '')


def ragas_score(m, metric, case):
    import asyncio
    import ragas.metrics as metrics
    from langchain_core.embeddings import Embeddings
    from langchain_core.language_models.llms import LLM
    from ragas import MultiTurnSample, SingleTurnSample
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.messages import AIMessage, HumanMessage, ToolCall
    from ragas.run_config import RunConfig

    class Model(LLM):
        @property
        def _llm_type(self):
            return f'shopora-{provider_name()}'

        def _call(self, prompt, stop=None, run_manager=None, **kwargs):
            return m.generate(prompt)

    class LocalEmbeddings(Embeddings):
        def embed_documents(self, texts):
            body = json.dumps({'model': os.environ['SHOPORA_OLLAMA_EMBED_MODEL'], 'input': texts}).encode()
            req = urllib.request.Request('http://127.0.0.1:11434/api/embed', body,
                                         {'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=30) as response:
                result = json.load(response)['embeddings']
            if len(result) != len(texts) or not all(result):
                raise ValueError('Local embedding result is incomplete')
            return result

        def embed_query(self, query):
            return self.embed_documents([query])[0]

    cfg = RunConfig(timeout=90, max_retries=1, max_workers=1)
    wrapper = LangchainLLMWrapper(Model(), run_config=cfg)
    classes = {'faithfulness':'Faithfulness', 'answer_relevancy':'ResponseRelevancy',
               'context_precision':'LLMContextPrecisionWithReference', 'context_recall':'LLMContextRecall',
               'answer_correctness':'AnswerCorrectness', 'semantic_similarity':'SemanticSimilarity',
               'tool_call_accuracy':'ToolCallAccuracy','agent_goal_accuracy':'AgentGoalAccuracyWithReference'}
    kwargs = {}
    if metric not in ('semantic_similarity', 'tool_call_accuracy'):
        kwargs['llm'] = wrapper
    if metric in EMBEDDING_METRICS:
        kwargs['embeddings'] = LangchainEmbeddingsWrapper(LocalEmbeddings(), run_config=cfg)
    if metric == 'answer_relevancy':
        kwargs['strictness'] = 1
    experiment = getattr(metrics, classes[metric])(**kwargs)
    experiment.init(cfg)
    if metric in ('tool_call_accuracy','agent_goal_accuracy'):
        sample = MultiTurnSample(
            user_input=[HumanMessage(content=case['question']),
                        AIMessage(content=case['answer'], tool_calls=[ToolCall(**entry) for entry in case['tools']])],
            reference=case['reference'], reference_tool_calls=[ToolCall(**entry) for entry in case['expected_tools']])
        score = asyncio.run(experiment.multi_turn_ascore(sample, timeout=240))
    else:
        sample = SingleTurnSample(user_input=case['question'], response=case['answer'],
                                  retrieved_contexts=case['context'], reference=case['reference'])
        score = asyncio.run(experiment.single_turn_ascore(sample, timeout=240))
    return float(score), ''


def peak_mib():
    if os.name != 'nt':
        import resource
        scale = 1024**2 if sys.platform == 'darwin' else 1024
        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/scale, 1)
    import ctypes
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + [
            (key, ctypes.c_size_t) for key in
            ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage',
             'QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    getter = ctypes.windll.psapi.GetProcessMemoryInfo
    getter.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    if getter(-1, ctypes.byref(counters), counters.cb):
        return round(counters.PeakWorkingSetSize/1024**2, 1)
    return None


def execute(job):
    framework, metric = job['framework'], job['metric']
    threshold = .3 if metric == 'hallucination' else .7
    definition = METRICS[framework][metric][1]
    version = importlib.metadata.version(framework)
    embedding = os.getenv('SHOPORA_OLLAMA_EMBED_MODEL') if (
        framework == 'ragas' and metric in EMBEDDING_METRICS) else None
    mode = ('framework_deterministic' if metric in DETERMINISTIC_METRICS else
            'local_embeddings' if metric=='semantic_similarity' else 'live_model_judge')
    start = time.monotonic()
    checks = []
    for case_id in json.loads(job['case_ids']):
        case = CASE_INDEX[case_id]
        tick = time.monotonic()
        before = usage()
        evidence = []
        def infer(prompt):
            response = generate(prompt)
            evidence[:] = [response[:450]]
            return response
        model = JudgeBudget(SimpleNamespace(generate=infer))
        score = None
        reason = definition
        status = 'unsupported'
        passed = False
        if framework == 'ragas' and metric in EMBEDDING_METRICS and not embedding:
            reason = 'Configure an Ollama embedding model on the worker to run this metric.'
        else:
            try:
                score, explanation = (deep_score(model, metric, case, threshold) if framework == 'deepeval'
                                      else ragas_score(model, metric, case))
                if not math.isfinite(score):
                    raise ValueError('Metric did not return a finite score')
                reason = explanation or next(iter(evidence), definition)
                passed = (score <= threshold if metric=='hallucination' else score >= threshold)
                status = 'passed' if passed else 'failed'
            except Exception as exc:
                score = None
                status = 'provider_error' if model.error else 'execution_error'
                reason = type(exc).__name__
        after = usage()
        for key in ('GROQ_API_KEY','GEMINI_API_KEY','JWT_SECRET','DATABASE_URL'):
            secret = os.getenv(key)
            if secret:
                reason = reason.replace(secret, '[REDACTED]')
        checks.append({'name':f'{case_id}: {case["title"]}', 'case_id':case_id, 'expected':case['reference'],
                       'actual':case['answer'], 'metric':metric, 'score':score, 'threshold':threshold,
                       'passed':passed, 'status':status, 'reason':reason,
                       'expected_pass':case['expected_pass'],
                       'latency_ms':round((time.monotonic()-tick)*1000),
                       'tokens':after['tokens']-before['tokens'], 'requests':after['requests']-before['requests']})
    return {'type':f'{framework} evaluation (local worker)', 'suite':framework, 'framework':framework,
            'framework_version':version, 'dataset':job['dataset'], 'metric':metric, 'definition':definition,
            'model':job['model'], 'provider':job['provider'], 'execution':'local_worker',
            'evaluation_mode':mode, 'embedding_model':embedding, 'worker_peak_mib':peak_mib(),
            'duration_ms':round((time.monotonic()-start)*1000), 'checks':checks}


def work(engine):
    with engine.begin() as c:
        expire(c)
        job = c.execute(text("SELECT * FROM evaluation_jobs WHERE state='queued' AND provider=:provider AND model=:model "
                             "ORDER BY created LIMIT 1 FOR UPDATE SKIP LOCKED"),
                        {'provider':provider_name(),'model':model_name()}).mappings().first()
        if not job:
            return False
        day = datetime.now(timezone.utc).date().isoformat()
        limit = int(os.getenv('SHOPORA_EVAL_DAILY_REQUEST_BUDGET', '80'))
        total = 0 if job['metric'] in DETERMINISTIC_METRICS else 8*len(json.loads(job['case_ids']))
        claimed = c.execute(text("""INSERT INTO evaluation_budget(day,reserved)
            SELECT :day,:total WHERE :total<=:limit ON CONFLICT(day) DO UPDATE SET
            reserved=evaluation_budget.reserved+:total
            WHERE evaluation_budget.reserved+:total<=:limit RETURNING day"""),
                            {'day':day,'total':total,'limit':limit}).scalar_one_or_none()
        if not claimed:
            c.execute(text("UPDATE evaluation_jobs SET state='failed',error='Worker daily budget exhausted' WHERE id=:id"),
                      {'id':job['id']})
            return True
        c.execute(text("UPDATE evaluation_jobs SET state='running',expires=:expires WHERE id=:id"),
                  {'id':job['id'],'expires':time.time()+TIMEOUT_SECONDS+15})
    try:
        proc = subprocess.run([sys.executable, __file__, '--child'], input=json.dumps(dict(job)),
                              text=True, capture_output=True, timeout=TIMEOUT_SECONDS,
                              env=dict(os.environ, DEEPEVAL_TELEMETRY_OPT_OUT='YES', RAGAS_DO_NOT_TRACK='true',
                                       GEMINI_DAILY_REQUEST_BUDGET=str(max(total, 1))))
        result = json.loads(proc.stdout) if proc.returncode == 0 else None
        error = 'Evaluator process failed. Inspect the workstation dependencies and memory limits.'
    except subprocess.TimeoutExpired:
        result = None
        error = 'Evaluator exceeded the worker deadline.'
    except (OSError, ValueError):
        result = None
        error = 'Evaluator could not produce a valid report.'
    with engine.begin() as c:
        status = c.execute(text("SELECT state FROM evaluation_jobs WHERE id=:id FOR UPDATE"),
                           {'id':job['id']}).scalar_one()
        if status != 'running':
            return True
        if result:
            report = c.execute(text('INSERT INTO qa(results) VALUES(:result) RETURNING id'),
                               {'result':json.dumps(result, allow_nan=False)}).scalar_one()
            invalid = {'unsupported','provider_error','execution_error'}
            final = 'failed' if all(check['status'] in invalid for check in result['checks']) else 'completed'
            c.execute(text('UPDATE evaluation_jobs SET state=:state,run_id=:report WHERE id=:id'),
                      {'state':final,'report':report,'id':job['id']})
        else:
            c.execute(text("UPDATE evaluation_jobs SET state='failed',error=:error WHERE id=:id"),
                      {'id':job['id'],'error':error})
    return True


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', action='store_true', help='Process at most one queued batch')
    parser.add_argument('--child', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        payload = json.load(sys.stdin)
        with contextlib.redirect_stdout(sys.stderr):
            report = execute(payload)
        print(json.dumps(report, allow_nan=False))
    else:
        url = make_url(os.environ['DATABASE_URL']).set(drivername='postgresql+psycopg')
        if url.query.get('sslmode') not in ('require','verify-ca','verify-full'):
            raise SystemExit('The evaluation worker requires a TLS PostgreSQL URL')
        engine = create_engine(url, pool_pre_ping=True, connect_args={'connect_timeout':10,'prepare_threshold':None})
        while True:
            finished = work(engine)
            if args.once:
                break
            if not finished:
                time.sleep(4)
