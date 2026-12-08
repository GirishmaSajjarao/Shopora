"""Exercise the packaged cloud service with fresh SQLite state and no network."""
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

PORT = '9010'
BASE = f'http://127.0.0.1:{PORT}'
ADMIN = {'email':'shopora-qa@example.invalid', 'password':secrets.token_urlsafe(24)}


def request(path, body=None, token=None, status=200, headers=None, content_type=None):
    headers = dict(headers or {})
    if body is not None:
        headers['Content-Type'] = 'application/json'
    if token:
        headers['Authorization'] = f'Bearer {token}'
    req = Request(BASE+path, data=None if body is None else json.dumps(body).encode(), headers=headers)
    try:
        response = urlopen(req, timeout=30)
    except HTTPError as error:
        response = error
    with response:
        assert response.status == status, f'{path}: expected {status}, received {response.status}'
        if content_type is not None:
            assert response.headers.get_content_type() == content_type, path
        data = response.read()
        return json.loads(data) if response.headers.get_content_type() == 'application/json' else data


@contextmanager
def service(env):
    command = [sys.executable, '-m', 'uvicorn', 'main:app', '--host', '0.0.0.0',
               '--port', PORT, '--no-access-log']
    with subprocess.Popen(command, env=env) as server:
        try:
            deadline = time.monotonic()+45
            while time.monotonic()<deadline and server.poll() is None:
                try:
                    if request('/api/ready')['status']=='ready':
                        break
                except URLError:
                    time.sleep(.25)
            else:
                raise RuntimeError('Cloud container did not become ready')
            yield
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


def verify_suite(suite, token):
    job = request(f'/api/admin/qa/jobs/{suite}', {}, token)
    deadline = time.monotonic()+150
    while time.monotonic()<deadline:
        state = next(row for row in request('/api/admin/qa/jobs/status', token=token)
                     if row['id']==job['id'])
        if state['status'] not in ('queued','running'):
            break
        time.sleep(.5)
    else:
        raise AssertionError(f'{suite} timed out')
    assert state['status']=='completed', state['status']
    run_id = state['run_id']
    report = request(f'/api/admin/qa/{run_id}/export/json', token=token)['checks']
    assert len(report) == job['total'] and all(check['passed'] for check in report), [
        check['name'] for check in report if not check['passed']]
    print(f'{suite}: {len(report)} passed', flush=True)
    return run_id


def main():
    limited = os.getenv('SHOPORA_LIMITED_EVAL') == '1'
    with TemporaryDirectory(prefix='shopora-cloud-smoke-', dir='/tmp' if limited else '/data') as folder:
        database = Path(folder, 'shopora', 'test.db') if limited else Path(folder, 'test.db')
        env = dict(os.environ, PORT=PORT, ALLOW_EPHEMERAL_DB='true' if limited else '0',
                   DATABASE_URL='sqlite:///'+str(database),
                   MOCK_MODE='true', EMAIL_VERIFICATION_REQUIRED='true',
                   ADMIN_EMAIL=ADMIN['email'], ADMIN_PASSWORD=ADMIN['password'],
                   JWT_SECRET=secrets.token_urlsafe(32),
                   EMAIL_PROVIDER='resend', EMAIL_FROM='otp@example.invalid',
                   RESEND_API_KEY='offline-test-only')
        wrong_mode = dict(env, ALLOW_EPHEMERAL_DB='0' if limited else '1')
        failure = subprocess.run([sys.executable, '-c', 'import main'], env=wrong_mode,
                                 capture_output=True, text=True, timeout=30)
        assert failure.returncode and 'DATABASE_URL must point to a writable SQLite file' in failure.stderr
        with service(env):
            assert request('/api/health') == {
                'status': 'ok', 'mock_mode': True, 'ephemeral_database': limited}
            assert request('/api/ready') == {'status': 'ready'}
            assert database.is_file()
            assert b'Shopora' in request('/')
            assert request('/assets/deployment.json')['mode']=='local'
            assert request('/assets/hero.webp', content_type='image/webp').startswith(b'RIFF')
            assert request('/assets/images/products/aerobook-laptop.webp',
                           content_type='image/webp').startswith(b'RIFF')
            products = request('/api/products')
            assert len(products)==308 and len({p['category'] for p in products})==15
            request('/api/admin/qa', status=401)
            request('/api/admin/qa/jobs/browser', {}, status=401)
            token = request('/api/login', ADMIN)['token']
            request('/api/admin/qa/capabilities', status=401)
            unavailable = request('/api/admin/qa/capabilities', token=token)['unavailable_suites']
            run_id = verify_suite('api', token)
            queue = request('/api/admin/qa/evaluations', token=token)
            assert queue['execution'] == 'local_worker' and sum(queue['datasets'].values()) == 80
            request('/api/admin/qa/evaluations', status=401)
            request('/api/admin/returns', status=401)
            if limited:
                assert all(importlib.util.find_spec(name) is None for name in ('deepeval','ragas'))
                assert set(unavailable) == {'browser', 'pytest', 'promptfoo', 'promptfoo-offline', 'deepeval', 'ragas'}
                for suite in unavailable:
                    request(f'/api/admin/qa/jobs/{suite}', {}, token, status=503)
            else:
                assert unavailable == []
                verify_suite('pytest', token)
                verify_suite('promptfoo-offline', token)
                run_id = verify_suite('browser', token)
            for extension, magic in [('pdf',b'%PDF'),('csv',b'\xef\xbb\xbf'),('xlsx',b'PK')]:
                assert request(f'/api/admin/qa/{run_id}/export/{extension}', token=token).startswith(magic)
        with service(env):
            token = request('/api/login', ADMIN)['token']
            request(f'/api/admin/qa/{run_id}/export/json', token=token)
            assert len(request('/api/products'))==308
    peak = Path('/sys/fs/cgroup/memory.peak')
    if peak.is_file():
        print(f'Container peak memory: {int(peak.read_text())/1024**2:.0f} MiB')
    print('Cloud HTTP, asset, authorization, QA reports and SQLite restart checks passed.')


if __name__ == '__main__':
    main()
