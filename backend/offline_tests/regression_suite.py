import os,sys,tempfile
from pathlib import Path
os.environ['DATABASE_URL']='sqlite:///'+str(Path(tempfile.mkdtemp())/'test.db')
os.environ['MOCK_MODE']='true'
os.environ['EMAIL_VERIFICATION_REQUIRED']='false'
os.environ['ADMIN_PASSWORD']='ShoporaDemo123!'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from main import app
from fastapi.testclient import TestClient
c=TestClient(app)
def test_workflow():
    assert c.get('/api/health').status_code==200
    p=c.get('/api/products?q=laptop').json()[0]
    a={'email':'customer@example.test','password':'Customer123!'}
    assert c.post('/api/register',json=a).status_code==200
    def auth(a):return {'Authorization':'Bearer '+c.post('/api/login',json=a).json()['token']}
    h=auth(a); admin=auth({'email':'admin@shopora.local','password':'ShoporaDemo123!'})
    assert c.get('/api/admin/overview',headers=h).status_code==403
    assert c.post('/api/chat/admin',headers=h,json={'question':'revenue'}).status_code==403
    assert c.post('/api/cart',headers=h,json={'pid':p['id'],'qty':1}).status_code==200
    assert c.post('/api/checkout',headers=h,json={'address':'Demo address','success':False}).status_code==402
    assert c.post('/api/checkout',headers=h,json={'address':'Demo address'}).status_code==200
    assert len(c.get('/api/orders',headers=h).json())==1
    assert c.post('/api/chat/customer',headers=h,json={'question':'my order'}).json()['mode']=='mock'
    assert c.post('/api/chat/admin',headers=admin,json={'question':'revenue'}).status_code==200
    assert all(x['passed'] for x in c.post('/api/admin/qa',headers=admin).json()['checks'])
    assert c.get('/api/admin/qa',headers=h).status_code==403

def test_upgrade(monkeypatch):
    import main
    assert len(c.get('/api/products').json())==308
    assert len({p['category'] for p in c.get('/api/products').json()})==15
    monkeypatch.setattr(main,'EMAIL_REQUIRED',True)
    sent=[]
    monkeypatch.setattr(main,'send_code',lambda email,code:sent.append((email,code)))
    a={'email':'verify@example.test','password':'Customer123!'}
    assert c.post('/api/register',json=a).json()['verification_required']
    assert c.post('/api/login',json=a).status_code==403
    assert c.post('/api/verify-email',json={'email':a['email'],'code':'not-valid'}).status_code==400
    assert c.post('/api/verify-email',json={'email':a['email'],'code':sent[0][1]}).status_code==200
    assert c.post('/api/login',json=a).status_code==200
    h={'Authorization':'Bearer '+c.post('/api/login',json={'email':'admin@shopora.local','password':'ShoporaDemo123!'}).json()['token']}
    c.post('/api/admin/qa',headers=h)
    rid=c.get('/api/admin/qa',headers=h).json()[0]['id']
    for fmt,magic in [('pdf',b'%PDF'),('xlsx',b'PK'),('csv',b'\xef\xbb\xbf')]:
        url=f'/api/admin/qa/{rid}/export/{fmt}'
        r=c.get(url,headers=h);assert r.status_code==200 and r.content.startswith(magic)
        assert c.get(url).status_code==401

def test_advanced_qa(monkeypatch):
    import time, main
    h={'Authorization':'Bearer '+c.post('/api/login',json={'email':'admin@shopora.local','password':'ShoporaDemo123!'}).json()['token']}
    assert c.get('/api/admin/qa/jobs/status').status_code==401
    assert c.post('/api/admin/qa/jobs/llm',headers=h).status_code==409
    def execute(suite):
        r=c.post('/api/admin/qa/jobs/'+suite+('?limit=30' if suite=='llm' else ''),headers=h);assert r.status_code==200,r.text
        for _ in range(300):
            job=c.get('/api/admin/qa/jobs/status',headers=h).json()[0]
            if job['status'] not in ('queued','running'):break
            time.sleep(.02)
        assert job['status']=='completed',job
        return job
    job=execute('api');assert job['completed']==25
    data=__import__('json').loads(c.get('/api/admin/qa',headers=h).json()[0]['results'])
    assert all(x['passed'] for x in data['checks']),data
    for fmt in ('pdf','xlsx','csv','json'):
        assert c.get(f"/api/admin/qa/{job['run_id']}/export/{fmt}",headers=h).status_code==200
    monkeypatch.setattr(main,'MOCK',False)
    monkeypatch.setattr(main,'generate',lambda prompt:'Unavailable.')
    job=execute('llm');assert job['completed']==30
    data=__import__('json').loads(c.get('/api/admin/qa',headers=h).json()[0]['results'])
    assert sum(x['passed'] for x in data['checks'])==14
    assert c.get(f"/api/admin/qa/{job['run_id']}/export/pdf",headers=h).status_code==200


def test_customer_isolation_and_admin_qa_permissions():
    import main
    import jwt
    from datetime import datetime, timedelta, timezone

    def create(email):
        credentials = {'email': email, 'password': 'SyntheticPassword123!'}
        assert c.post('/api/register', json=credentials).status_code == 200
        token = c.post('/api/login', json=credentials).json()['token']
        return {'Authorization': f'Bearer {token}'}

    owner = create('qa-owner@example.invalid')
    other = create('qa-other@example.invalid')
    product = c.get('/api/products').json()[0]
    assert c.post('/api/cart', headers=owner, json={'pid': product['id'], 'qty': 1}).status_code == 200
    assert c.post('/api/checkout', headers=owner, json={'address': 'Synthetic address'}).status_code == 200
    assert c.post('/api/chat/customer', headers=owner, json={'question': 'My order'}).status_code == 200
    assert len(c.get('/api/orders', headers=owner).json()) == 1
    assert c.get('/api/orders', headers=other).json() == []
    assert c.get('/api/chat/customer', headers=other).json() == []
    assert c.post('/api/admin/qa/jobs/promptfoo-offline').status_code == 401
    assert c.post('/api/admin/qa/jobs/promptfoo-offline', headers=other).status_code == 403
    assert c.get('/api/admin/qa/1/export/json', headers=other).status_code == 403
    uid = c.get('/api/profile', headers=owner).json()['id']
    without_expiry = jwt.encode({'sub': str(uid)}, main.SECRET, algorithm='HS256')
    assert c.get('/api/profile', headers={'Authorization': 'Bearer ' + without_expiry}).status_code == 401
    expired = jwt.encode({'sub': str(uid), 'exp': datetime.now(timezone.utc) - timedelta(seconds=1)}, main.SECRET, algorithm='HS256')
    assert c.get('/api/profile', headers={'Authorization': 'Bearer ' + expired}).status_code == 401


def test_qa_cancellation_retains_finished_cases(monkeypatch):
    import threading
    import time
    import quality_v3

    entered = threading.Event()
    release = threading.Event()

    def fixture_assertion(answer, expected, rule):
        if '99999' in answer:
            entered.set()
            assert release.wait(10)
            return 0, 'Test fixture assertion failure', False
        return 1, 'Test fixture assertion pass', True

    monkeypatch.setattr(quality_v3, 'promptfoo', fixture_assertion)
    token = c.post('/api/login', json={'email': 'admin@shopora.local', 'password': 'ShoporaDemo123!'}).json()['token']
    headers = {'Authorization': 'Bearer ' + token}
    job = c.post('/api/admin/qa/jobs/promptfoo-offline', headers=headers)
    assert job.status_code == 200
    job_id = job.json()['id']

    def status():
        jobs = c.get('/api/admin/qa/jobs/status', headers=headers).json()
        return next(row for row in jobs if row['id'] == job_id)

    try:
        assert entered.wait(10)
        assert status()['completed'] == 1
        assert c.post('/api/admin/qa/jobs/' + job_id + '/cancel').status_code == 401
        assert c.post('/api/admin/qa/jobs/' + job_id + '/cancel', headers=headers).json()['status'] == 'cancel_requested'
        assert c.post('/api/admin/qa/jobs/api', headers=headers).status_code == 409
    finally:
        release.set()
    for _ in range(100):
        current = status()
        if current['status'] == 'cancelled':
            break
        time.sleep(.05)
    assert current['status'] == 'cancelled'
    assert current['completed'] == 2
    report = c.get(f"/api/admin/qa/{current['run_id']}/export/json", headers=headers).json()
    assert report['job_status'] == 'cancelled'
    assert len(report['checks']) == 2


def test_sign_in_throttle_and_readiness():
    import main

    credentials = {'email': 'unknown-throttle@example.invalid', 'password': 'SyntheticPassword123!'}
    for _ in range(main.LOGIN_ATTEMPTS):
        assert c.post('/api/login', json=credentials).status_code == 401
    denied = c.post('/api/login', json=credentials)
    assert denied.status_code == 429
    assert denied.headers['Cache-Control'] == 'no-store'
    ready = c.get('/api/ready')
    assert ready.status_code == 200
    assert ready.json() == {'status': 'ready'}
