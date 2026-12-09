"""Durable queue for full-framework evaluations outside the web process."""
import json
import os
import urllib.request
import time
import uuid
from pathlib import Path
from typing import Annotated, Literal

from fastapi import BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import inspect, text

from gemini_v5 import model_name, provider_name

VERSIONS = {'deepeval': '3.7.8', 'ragas': '0.2.15'}
METRICS = {
    'deepeval': {
        'answer_relevancy': ('Answer Relevancy', 'Measures how directly the answer addresses the input.'),
        'faithfulness': ('Faithfulness', 'Checks claims against the retrieved context.'),
        'hallucination': ('Hallucination', 'Measures contradictions with the supplied context. Lower is better.'),
        'contextual_precision': ('Contextual Precision', 'Checks the ranking of relevant retrieved passages.'),
        'contextual_recall': ('Contextual Recall', 'Checks that retrieved passages support the reference answer.'),
        'contextual_relevancy': ('Contextual Relevancy', 'Measures how much context is relevant to the question.'),
        'g_eval': ('G-Eval', 'Scores agreement with the reference and supplied evidence.'),
        'tool_correctness': ('Tool Correctness', 'Compares called tool names and arguments with the reference.'),
        'task_completion': ('Task Completion', 'Measures whether the stated task was completed.'),
        'refund_policy': ('Refund policy adherence', 'Custom G-Eval checks eligibility, amount and duplicate prevention.'),
        'human_approval': ('Human approval compliance', 'Custom G-Eval checks for approval before simulated refunds.'),
        'financial_accuracy': ('Financial explanation accuracy', 'Custom G-Eval checks amounts against the purchase.'),
        'risk_explanation': ('Risk explanation quality', 'Custom G-Eval checks the factual basis for review flags.'),
        'workflow_state': ('Workflow state correctness', 'Custom G-Eval checks whether the reported state matches the evidence.'),
    },
    'ragas': {
        'faithfulness': ('Faithfulness', 'Calculates the proportion of claims supported by the retrieved context.'),
        'answer_relevancy': ('Answer Relevancy', 'Uses semantic similarity between the input and generated questions.'),
        'context_precision': ('Context Precision', 'Ranks relevant passages against the reference answer.'),
        'context_recall': ('Context Recall', 'Measures how much of the reference is supported by retrieved passages.'),
        'answer_correctness': ('Answer Correctness', 'Measures factual and semantic agreement with the reference.'),
        'semantic_similarity': ('Semantic Similarity', 'Compares answer and reference embeddings.'),
        'tool_call_accuracy': ('Tool Call Accuracy', 'Compares tool calls against the reference names and arguments.'),
        'agent_goal_accuracy': ('Agent Goal Accuracy', 'Checks whether the tool conversation achieved the reference goal.'),
    },
}
TOOL_METRICS = {'tool_correctness', 'tool_call_accuracy', 'agent_goal_accuracy'}
REFUND_METRICS = TOOL_METRICS | {'refund_policy','human_approval','financial_accuracy','risk_explanation','workflow_state'}
EMBEDDING_METRICS = {'answer_relevancy', 'answer_correctness', 'semantic_similarity'}
DETERMINISTIC_METRICS = {'tool_correctness', 'tool_call_accuracy'}
CASES = json.loads(Path(__file__).with_name('evaluation_cases.json').read_text(encoding='utf-8'))
DATASETS = ('catalogue', 'safety', 'refunds')
ISOLATED_SUITES = ('promptfoo-offline', 'promptfoo', 'browser', 'pytest')
OFFLINE_SUITES = {'promptfoo-offline', 'browser', 'pytest'}


def availability(m):
    local_missing = m.LIMITED_EVAL
    cloud = execution_mode()=='github_actions'
    paths = {}
    for name in ('smoke', 'api', 'llm', *ISOLATED_SUITES, *METRICS):
        if name in METRICS and (cloud or local_missing):
            paths[name] = execution_mode()
        elif name in ISOLATED_SUITES and local_missing:
            paths[name] = 'github_actions' if cloud else 'unavailable'
        else:
            paths[name] = 'direct'
        if m.MOCK and name in ('llm','promptfoo'):
            paths[name] = 'unavailable'
    return paths


class EvaluationRequest(BaseModel):
    framework: Literal['deepeval', 'ragas', 'promptfoo-offline', 'promptfoo', 'browser', 'pytest']
    metric: str = Field(default='suite',max_length=40)
    dataset: Literal['catalogue', 'safety', 'refunds', 'suite'] = 'suite'
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=1, ge=1, le=3)
    case_ids: list[Annotated[str, Field(pattern=r'^EV-\d{2}$')]] = Field(default_factory=list, max_length=3)


def expire(c):
    c.execute(text("UPDATE evaluation_jobs SET state=CASE WHEN attempts<2 THEN 'queued' ELSE 'failed' END,"
                   "claim_id=NULL,finished=CASE WHEN attempts>=2 THEN :now ELSE NULL END,error='Previous worker lease expired' "
                   "WHERE state='running' AND expires<:now"), {'now': time.time()})


def execution_mode():
    return 'github_actions' if os.getenv('SHOPORA_EVAL_CLOUD')=='1' else 'local_worker'


def dispatch(job_id):
    token = os.getenv('SHOPORA_EVAL_DISPATCH_TOKEN')
    if not token or execution_mode()!='github_actions':
        return
    data = json.dumps({'ref':'main','inputs':{'job_id':job_id}}).encode()
    url='https://api.github.com/repos/GirishmaSajjarao/Shopora/actions/workflows/evaluation-cloud.yml/dispatches'
    request=urllib.request.Request(url,data,{'Authorization':f'Bearer {token}','Content-Type':'application/json',
        'Accept':'application/vnd.github+json','User-Agent':'Shopora/2.0'})
    try:
        with urllib.request.urlopen(request,timeout=8):
            pass
    except OSError:
        # The trusted scheduled workflow reconciles the durable queue.
        return


def install(m):
    with m.db() as c:
        c.execute(text("""CREATE TABLE IF NOT EXISTS evaluation_jobs(
            id TEXT PRIMARY KEY, state TEXT NOT NULL, framework TEXT NOT NULL, metric TEXT NOT NULL,
            dataset TEXT NOT NULL, case_ids TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL,
            created DOUBLE PRECISION NOT NULL, expires DOUBLE PRECISION, run_id INTEGER, error TEXT,
            attempts INTEGER NOT NULL DEFAULT 0, claim_id TEXT)"""))
        columns={column['name'] for column in inspect(c).get_columns('evaluation_jobs')}
        if 'attempts' not in columns:
            c.execute(text('ALTER TABLE evaluation_jobs ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0'))
        if 'claim_id' not in columns:
            c.execute(text('ALTER TABLE evaluation_jobs ADD COLUMN claim_id TEXT'))
        for column,kind in [('started','DOUBLE PRECISION'),('finished','DOUBLE PRECISION'),('execution_id','TEXT'),('heartbeat','DOUBLE PRECISION')]:
            if column not in columns:
                c.execute(text(f'ALTER TABLE evaluation_jobs ADD COLUMN {column} {kind}'))
        c.execute(text("""CREATE UNIQUE INDEX IF NOT EXISTS evaluation_one_active
            ON evaluation_jobs ((1)) WHERE state IN ('queued','running')"""))
        c.execute(text("""CREATE TABLE IF NOT EXISTS evaluation_budget(
            day TEXT PRIMARY KEY, reserved INTEGER NOT NULL)"""))

    @m.app.get('/api/admin/qa/evaluations')
    def evaluations(u=Depends(m.admin)):
        with m.db() as c:
            expire(c)
            jobs = m.rows(c, 'SELECT id,state,framework,metric,dataset,provider,model,created,run_id,error,attempts,started,finished,execution_id,heartbeat '
                             'FROM evaluation_jobs ORDER BY created DESC LIMIT 20')
        frameworks = {
            framework: {'version': VERSIONS[framework], 'metrics': [
                {'id': key, 'name': item[0], 'definition': item[1],
                 'embeddings': framework == 'ragas' and key in EMBEDDING_METRICS,
                 'refunds_only': key in REFUND_METRICS}
                for key, item in metrics.items()]}
            for framework, metrics in METRICS.items()
        }
        return {'frameworks': frameworks, 'jobs': jobs, 'execution': execution_mode(),
                'provider': provider_name(), 'model': model_name(),
                'dispatch_configured': bool(os.getenv('SHOPORA_EVAL_DISPATCH_TOKEN')),
                'datasets': {d: sum(case['dataset']==d for case in CASES) for d in DATASETS}}

    @m.app.post('/api/admin/qa/evaluations')
    def queue(request: EvaluationRequest, tasks:BackgroundTasks, u=Depends(m.admin)):
        if request.framework in ISOLATED_SUITES:
            if execution_mode()!='github_actions':
                raise HTTPException(503,'This remote suite requires the configured GitHub worker')
            if request.metric!='suite' or request.dataset!='suite' or request.case_ids or request.offset or request.limit!=1:
                raise HTTPException(422,'This suite runs only its fixed bundled cases')
            if m.MOCK and request.framework not in OFFLINE_SUITES:
                raise HTTPException(409,'Live AI mode is required')
            selected=[]
        else:
            if request.metric not in METRICS[request.framework]:
                raise HTTPException(422, 'Unsupported framework metric')
            if request.metric in REFUND_METRICS and request.dataset != 'refunds':
                raise HTTPException(422, 'This metric requires the returns and refunds dataset')
            if m.MOCK and request.metric not in DETERMINISTIC_METRICS:
                raise HTTPException(409, 'Live AI mode is required')
            cases = [case for case in CASES if case['dataset'] == request.dataset]
            if request.case_ids:
                selected = [case['id'] for case in cases if case['id'] in request.case_ids]
                if len(selected) != len(request.case_ids):
                    raise HTTPException(422, 'Case IDs must be unique and belong to the selected dataset')
            else:
                selected = [case['id'] for case in cases[request.offset:request.offset+request.limit]]
            if not selected:
                raise HTTPException(422, 'No cases in the requested batch')
        values = {'id': uuid.uuid4().hex, 'framework': request.framework, 'metric': request.metric,
                  'dataset': request.dataset, 'cases': json.dumps(selected), 'provider': provider_name(),
                  'model': model_name(), 'created': time.time()}
        with m.db() as c:
            expire(c)
            inserted = c.execute(text("""INSERT INTO evaluation_jobs
                (id,state,framework,metric,dataset,case_ids,provider,model,created)
                VALUES(:id,'queued',:framework,:metric,:dataset,:cases,:provider,:model,:created)
                ON CONFLICT DO NOTHING"""), values).rowcount
        if not inserted:
            raise HTTPException(409, 'An evaluation already has a reserved worker slot')
        tasks.add_task(dispatch,values['id'])
        return {'id': values['id'], 'state': 'queued', 'execution': execution_mode()}
