"""Execute the bundled suites using a disposable database on the runner."""
import importlib.metadata
import os
from pathlib import Path
import secrets
import socket
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import time


def run(job):
    suite = job['framework']
    live = suite == 'promptfoo'
    start = time.monotonic()
    credentials = {'email':'worker-admin@example.invalid','password':secrets.token_urlsafe(24)}
    with TemporaryDirectory(prefix='shopora-evaluation-') as tmp:
        os.environ.update(DATABASE_URL='sqlite:///'+str(Path(tmp)/'qa.db'), SHOPORA_CLOUD='0',
                          SHOPORA_LIMITED_EVAL='0', SHOPORA_EVAL_CLOUD='0', MOCK_MODE='false' if live else 'true',
                          EMAIL_PROVIDER='smtp', EMAIL_VERIFICATION_REQUIRED='false', ADMIN_EMAIL=credentials['email'],
                          ADMIN_PASSWORD=credentials['password'], JWT_SECRET=secrets.token_urlsafe(40),
                          SHOPORA_STOREFRONT_DIR=str(Path(__file__).resolve().parents[1]/'frontend'))
        import main
        from fastapi.testclient import TestClient

        def evaluate():
            with TestClient(main.app) as client:
                login = client.post('/api/login',json=credentials)
                login.raise_for_status()
                headers = {'Authorization':'Bearer '+login.json()['token']}
                queued = client.post('/api/admin/qa/jobs/'+suite,headers=headers)
                queued.raise_for_status()
                jid = queued.json()['id']
                for _ in range(210):
                    response=client.get('/api/admin/qa/jobs/status',headers=headers)
                    response.raise_for_status()
                    job = next(row for row in response.json() if row['id']==jid)
                    if job['status']=='completed':
                        report=client.get(f"/api/admin/qa/{job['run_id']}/export/json",headers=headers)
                        report.raise_for_status()
                        return report.json()['checks']
                    if job['status'] not in ('queued','running'):
                        raise RuntimeError('Isolated suite failed')
                    time.sleep(1)
                raise TimeoutError('Isolated suite exceeded its deadline')

        if suite=='browser':
            from playwright.sync_api import sync_playwright
            import uvicorn
            with sync_playwright() as pw:
                os.environ.setdefault('CHROMIUM_PATH',pw.chromium.executable_path)
            with socket.socket() as listener:
                listener.bind(('127.0.0.1',0))
                os.environ['SHOPORA_BROWSER_URL']=f'http://127.0.0.1:{listener.getsockname()[1]}'
                server=uvicorn.Server(uvicorn.Config(main.app,log_level='error'))
                thread=Thread(target=server.run,kwargs={'sockets':[listener]},daemon=True)
                thread.start()
                try:
                    for _ in range(100):
                        if server.started:
                            break
                        time.sleep(.05)
                    else:
                        raise RuntimeError('Disposable storefront unavailable')
                    checks=evaluate()
                finally:
                    server.should_exit=True
                    thread.join(timeout=10)
        else:
            checks=evaluate()
        main.engine.dispose()
    if suite.startswith('promptfoo'):
        version=subprocess.check_output(['promptfoo','--version'],text=True,timeout=10).strip().splitlines()[-1]
    else:
        version=importlib.metadata.version('playwright' if suite=='browser' else 'pytest')
    return {'type':suite+' evaluation','suite':suite,'framework':suite,'framework_version':version,
            'dataset':'bundled_shopora_acceptance',
            'execution':'github_actions' if os.getenv('GITHUB_ACTIONS')=='true' else 'local_worker',
            'execution_id':os.getenv('GITHUB_RUN_ID'),
            'evaluation_mode':'live_response_assertions' if live else 'offline_assertions',
            'provider':job['provider'] if live else None,'model':job['model'] if live else None,
            'duration_ms':round((time.monotonic()-start)*1000),'checks':checks}
