"""Run bundled regression tests in a separate process with a disposable database."""
import os,sys,subprocess,tempfile,time
from pathlib import Path
import xml.etree.ElementTree as ET
NAMES=['test_workflow','test_upgrade','test_advanced_qa','test_customer_isolation_and_admin_qa_permissions','test_qa_cancellation_retains_finished_cases','test_sign_in_throttle_and_readiness']
def run_pytest(emit):
    # Only the fixed bundled suite is executable; no user-provided command or file paths.
    root=Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix='shopora-qa-') as tmp:
        report=Path(tmp)/'junit.xml'
        env={k:v for k,v in os.environ.items() if k not in ('GEMINI_API_KEY','GROQ_API_KEY','SHOPORA_AI_PROVIDER','SMTP_PASSWORD','SMTP_USER','JWT_SECRET','DATABASE_URL','ADMIN_PASSWORD','ADMIN_EMAIL','SHOPORA_CLOUD','SHOPORA_STOREFRONT_DIR','SHOPORA_LIMITED_EVAL','ALLOW_EPHEMERAL_DB','EMAIL_PROVIDER','EMAIL_FROM','RESEND_API_KEY','BREVO_API_KEY')}
        python_path=os.pathsep.join(path for path in (str(root),env.get('PYTHONPATH')) if path)
        env.update(DATABASE_URL='sqlite:///'+str(Path(tmp)/'qa.db'),MOCK_MODE='true',EMAIL_VERIFICATION_REQUIRED='false',ADMIN_EMAIL='admin@shopora.local',ADMIN_PASSWORD='ShoporaDemo123!',PYTHONPATH=python_path)
        tick=time.monotonic()
        try:
            p=subprocess.run([sys.executable,'-m','pytest','-q',str(root/'offline_tests'/'regression_suite.py'),'--junitxml='+str(report),'-p','no:cacheprovider'],cwd=tmp,env=env,capture_output=True,timeout=120)
        except subprocess.TimeoutExpired:
            p=None
        cases={}
        if report.exists():
            try:cases={t.attrib['name']:t for t in ET.parse(report).iter('testcase')}
            except (ET.ParseError,KeyError):pass
        for i,name in enumerate(NAMES,1):
            t=cases.get(name);passed=t is not None and all(t.find(tag) is None for tag in ('failure','error','skipped'))
            actual='Pytest passed' if passed else ('Pytest failure/error/skip' if t is not None else 'Pytest did not produce a result (timeout or runner error)')
            emit({'name':f'PY-{i:02d} · {name}','expected':'Bundled integration test passes','actual':actual,'passed':passed,'status':'execution_error' if t is None else 'passed' if passed else 'failed','latency_ms':round(float(t.get('time','0'))*1000) if t is not None else round((time.monotonic()-tick)*1000)})
