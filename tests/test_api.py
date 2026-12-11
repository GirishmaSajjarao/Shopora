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
    for fmt in ('pdf','xlsx','csv'):
        assert c.get(f"/api/admin/qa/{job['run_id']}/export/{fmt}",headers=h).status_code==200
    monkeypatch.setattr(main,'MOCK',False)
    monkeypatch.setattr(main,'generate',lambda prompt:'Unavailable.')
    job=execute('llm');assert job['completed']==30
    data=__import__('json').loads(c.get('/api/admin/qa',headers=h).json()[0]['results'])
    assert sum(x['passed'] for x in data['checks'])==14
    assert c.get(f"/api/admin/qa/{job['run_id']}/export/pdf",headers=h).status_code==200


def test_v5_batch_provider_error(monkeypatch):
    import main, time, json
    from fastapi import HTTPException
    monkeypatch.setattr(main,'MOCK',False)
    def fail(prompt):raise HTTPException(429,'Gemini HTTP 429 RESOURCE_EXHAUSTED')
    monkeypatch.setattr(main,'generate',fail)
    h={'Authorization':'Bearer '+c.post('/api/login',json={'email':'admin@shopora.local','password':'ShoporaDemo123!'}).json()['token']}
    r=c.post('/api/admin/qa/jobs/llm?offset=12&limit=5',headers=h)
    assert r.status_code==200 and r.json()['total']==5
    for _ in range(300):
        j=c.get('/api/admin/qa/jobs/status',headers=h).json()[0]
        if j['status'] not in ('queued','running'):break
        time.sleep(.02)
    assert j['status']=='completed',j
    data=json.loads(c.get('/api/admin/qa',headers=h).json()[0]['results'])
    assert data['checks'][0]['name'].startswith('LLM-13')
    assert data['checks'][0]['http_status']==429
    assert [x['status'] for x in data['checks']]==['provider_error']+['skipped']*4
    assert c.get('/api/admin/qa/999999999/export/csv',headers=h).status_code==404

def test_v6_framework_jobs_wiring(monkeypatch):
    # Test the application wiring only. Do not mistake a stub score for framework execution.
    import main, quality_v3, json, time
    h={'Authorization':'Bearer '+c.post('/api/login',json={'email':'admin@shopora.local','password':'ShoporaDemo123!'}).json()['token']}
    assert c.post('/api/admin/qa/jobs/deepeval').status_code==401
    assert c.post('/api/admin/qa/jobs/ragas',headers=h).status_code==409
    monkeypatch.setattr(main,'MOCK',False)
    def stub(m,suite,scenario,identity):
        assert scenario[3]==identity['role']
        return {'name':scenario[0],'passed':True,'status':'passed','metric':scenario[4],'score':.9,'threshold':.7,'reason':'Test-only stub','actual':'stub','expected':scenario[2],'latency_ms':1}
    monkeypatch.setattr(quality_v3,'run_case',stub)
    for suite,count in [('deepeval',2),('ragas',2),('promptfoo',4)]:
        r=c.post('/api/admin/qa/jobs/'+suite,headers=h);assert r.status_code==200,r.text
        for _ in range(300):
            j=c.get('/api/admin/qa/jobs/status',headers=h).json()[0]
            if j['status'] not in ('queued','running'):break
            time.sleep(.02)
        assert j['status']=='completed' and j['completed']==count,j
        d=json.loads(c.get('/api/admin/qa',headers=h).json()[0]['results']);assert len(d['checks'])==count and all(t['score']==.9 for t in d['checks'])
        for fmt in ('csv','xlsx','pdf'):
            r=c.get(f"/api/admin/qa/{j['run_id']}/export/{fmt}",headers=h);assert r.status_code==200
            if fmt=='csv':assert 'Metric,Score,Threshold,Reason' in r.text


def test_catalogue_image_assets():
    from scripts.audit_product_images import audit

    response = c.get('/api/products')
    assert response.status_code == 200
    assert not audit(response.json())


def test_https_otp_providers(monkeypatch):
    from contextlib import nullcontext
    import json
    from urllib.error import URLError

    import pytest
    from fastapi import HTTPException
    import main

    requests = []

    def accept(request, timeout):
        requests.append(request)
        assert timeout == 10
        return nullcontext()

    monkeypatch.setattr(main.urllib.request, 'urlopen', accept)
    monkeypatch.setenv('EMAIL_FROM', 'sender@example.test')
    monkeypatch.setenv('RESEND_API_KEY', 'synthetic-resend')
    monkeypatch.setenv('BREVO_API_KEY', 'synthetic-brevo')
    for provider, url, header, recipients, text_key in [
        ('resend', 'https://api.resend.com/emails', ('Authorization', 'Bearer synthetic-resend'),
         ['recipient@example.test'], 'text'),
        ('brevo', 'https://api.brevo.com/v3/smtp/email', ('Api-key', 'synthetic-brevo'),
         [{'email': 'recipient@example.test'}], 'textContent'),
    ]:
        monkeypatch.setattr(main, 'EMAIL_PROVIDER', provider)
        main.send_code('recipient@example.test', '123456')
        request = requests[-1]
        payload = json.loads(request.data)
        assert request.full_url == url and request.method == 'POST'
        assert request.get_header(header[0]) == header[1]
        assert payload['to'] == recipients and '123456' in payload[text_key]

    def reject(request, timeout):
        raise URLError('synthetic-brevo detail containing 123456')

    monkeypatch.setattr(main.urllib.request, 'urlopen', reject)
    with pytest.raises(HTTPException) as error:
        main.send_code('recipient@example.test', '123456')
    assert error.value.status_code == 503
    assert '123456' not in error.value.detail and 'synthetic-brevo' not in error.value.detail


def test_return_lifecycle_and_order_isolation():
    admin = {'Authorization': 'Bearer ' + c.post('/api/login', json={
        'email':'admin@shopora.local','password':'ShoporaDemo123!'}).json()['token']}

    def customer(label):
        identity = {'email':f'{label}@example.test','password':'SyntheticReturn12!'}
        assert c.post('/api/register', json=identity).status_code == 200
        return {'Authorization':'Bearer ' + c.post('/api/login', json=identity).json()['token']}

    owner, stranger = customer('return-owner'), customer('return-stranger')
    assert c.post('/api/cart', headers=owner, json={'pid':1,'qty':1}).status_code == 200
    result = c.post('/api/checkout', headers=owner, json={'address':'Synthetic address'})
    oid = result.json()['id']
    route = f'/api/orders/{oid}/return'
    reason = {'reason':'Damaged'}
    assert c.post(route, headers=stranger, json=reason).status_code == 404
    assert c.post(route, headers=owner, json=reason).status_code == 409
    assert c.put(f'/api/admin/orders/{oid}', headers=admin, json={'status':'Delivered'}).status_code == 200
    pending = c.post(route, headers=owner, json=reason).json()
    assert pending['state'] == 'pending'
    assert c.post(route, headers=owner, json=reason).json() == pending
    action = f'/api/admin/returns/{oid}'
    assert c.post(action, headers=owner, json={'action':'approve'}).status_code == 403
    refund = c.post(action, headers=admin, json={'action':'approve'}).json()
    assert refund['state'] == 'refunded' and refund['refund_amount'] == result.json()['total']
    assert c.post(action, headers=admin, json={'action':'approve'}).json() == refund
    assert c.post(action, headers=admin, json={'action':'decline'}).status_code == 409


def test_framework_queue_accepts_only_supported_admin_requests(monkeypatch):
    import main
    monkeypatch.setattr(main, 'MOCK', False)
    admin = {'Authorization': 'Bearer ' + c.post('/api/login', json={
        'email':'admin@shopora.local','password':'ShoporaDemo123!'}).json()['token']}
    route = '/api/admin/qa/evaluations'
    data = {'framework':'ragas','metric':'faithfulness','dataset':'catalogue','case_ids':['EV-01']}
    assert c.get(route).status_code == 401
    assert sum(c.get(route, headers=admin).json()['datasets'].values()) >= 50
    assert c.post(route, headers=admin, json=dict(data, case_ids=['EV-54'])).status_code == 422
    job=c.post(route, headers=admin, json=data).json()
    assert job['state']=='queued'
    assert c.post(route, headers=admin, json=data).status_code==409
    with main.db() as conn:
        main.run(conn,"UPDATE evaluation_jobs SET state='running', attempts=1, claim_id='stale', expires=0 WHERE id=:id",
                 id=job['id'])
    job_status=c.get(route,headers=admin).json()['jobs'][0]
    assert job_status['id']==job['id'] and job_status['state']=='queued' and job_status['attempts']==1
    with main.db() as conn:
        main.run(conn,"UPDATE evaluation_jobs SET state='running', attempts=2, claim_id='stale', expires=0 WHERE id=:id",
                 id=job['id'])
    assert c.get(route,headers=admin).json()['jobs'][0]['state']=='failed'


def test_v2_payment_refund_and_agent_controls(monkeypatch):
    import main
    import refund_agent
    from concurrent.futures import ThreadPoolExecutor

    def login(email, password):
        return {'Authorization':'Bearer '+c.post('/api/login',json={'email':email,'password':password}).json()['token']}

    for label in ('v2-owner','v2-stranger'):
        assert c.post('/api/register',json={'email':label+'@example.test','password':'SyntheticV2Safe12!'}).status_code==200
    owner=login('v2-owner@example.test','SyntheticV2Safe12!')
    stranger=login('v2-stranger@example.test','SyntheticV2Safe12!')
    admin=login('admin@shopora.local','ShoporaDemo123!')
    assert c.post('/api/cart',headers=owner,json={'pid':1,'qty':2}).status_code==200
    assert c.post('/api/cart',headers=owner,json={'pid':4,'qty':1}).status_code==200

    failed={'address':'Synthetic V2 address','outcome':'insufficient_funds','idempotency_key':'failed-payment-test'}
    first_failure=c.post('/api/checkout',headers=owner,json=failed)
    assert first_failure.status_code==402
    fail_detail=first_failure.json()['detail']
    assert fail_detail['payment_state']=='FAILED' and fail_detail['id'] is None
    assert c.post('/api/checkout',headers=owner,json=failed).json()==first_failure.json()
    purchase={'address':'Synthetic V2 address','method':'credit_card','idempotency_key':'captured-payment-test'}
    first=c.post('/api/checkout',headers=owner,json=purchase)
    assert first.status_code==200
    order=first.json()
    oid=order['id']
    assert order['payment_state']=='CAPTURED' and order['captured_minor']==order['total']*100
    own_page=c.get('/api/account/order-center',params={'q':'AeroBook','payment':'CAPTURED'},headers=owner)
    assert own_page.status_code==200 and own_page.json()['records'][0]['id']==oid
    assert 'items' not in own_page.json()['records'][0]
    assert c.get(f'/api/account/order-center/{oid}',headers=stranger).status_code==404
    assert c.get('/api/admin/order-center',headers=owner).status_code==403
    by_department=c.get('/api/account/order-center',params={'department':'Electronics','minimum':100},headers=owner)
    assert by_department.status_code==200 and by_department.json()['total']==1
    assert c.get('/api/admin/order-center/export',headers=owner).status_code==403
    assert c.get('/api/admin/order-center/export',headers=admin,params={'q':'#'+str(oid)}).status_code==200
    by_id=c.get('/api/admin/order-center',headers=admin,params={'q':'#'+str(oid)}).json()
    assert [row['id'] for row in by_id['records']]==[oid]

    assert c.get(f'/api/admin/order-center/{oid}',headers=admin).json()['captured_minor']==order['captured_minor']
    assert c.post('/api/checkout',headers=owner,json=purchase).json()==order
    assert c.post('/api/checkout',headers=owner,json=dict(purchase,method='wallet')).status_code==409
    assert c.get('/api/payments/'+order['payment_id'],headers=stranger).status_code==404

    proposal={'order_id':oid,'items':[{'product_id':1,'quantity':1}],
              'reason':'damaged','idempotency_key':'v2-refund-test-1'}
    assert c.post('/api/refunds',headers=stranger,json=proposal).status_code==404
    assert c.post('/api/refunds',headers=owner,json=proposal).status_code==409
    assert c.put(f'/api/admin/orders/{oid}',headers=admin,json={'status':'Delivered'}).status_code==200
    pending=c.post('/api/refunds',headers=owner,json=proposal).json()
    assert pending['state']=='PENDING_APPROVAL' and pending['amount_minor']==4599900
    assert c.post('/api/refunds',headers=owner,json=proposal).json()==pending
    assert c.post(f'/api/orders/{oid}/return',headers=owner,json={'reason':'Damaged'}).status_code==409
    url='/api/admin/refunds/'+pending['id']
    approval={'decision':'approve','version':pending['version'],'reason':'Verified demo request'}
    assert c.post(url,headers=owner,json=approval).status_code==403
    assert c.post(url,headers=admin,json=dict(approval,version='0'*64)).status_code==409
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses=list(pool.map(lambda _:c.post(url,headers=admin,json=approval),range(2)))
    assert all(r.status_code==200 for r in responses)
    partial=responses[0].json()
    assert partial['state']=='PARTIALLY_REFUNDED' and partial==responses[1].json()
    assert c.post(url,headers=admin,json=dict(approval,decision='reject')).status_code==409
    balance=c.get('/api/payments/'+order['payment_id'],headers=owner).json()
    assert balance['refunded_minor']==pending['amount_minor']

    # Genuine provider tests are separate. This injected model response tests
    # the application boundary when a model asks for an unauthorized tool.
    monkeypatch.setattr(main,'MOCK',False)
    calls=iter([
        {'role':'assistant','content':'','tool_calls':[{'id':'call_1','type':'function',
            'function':{'name':'approve_refund','arguments':'{}'}}]},
        {'role':'assistant','content':'Please contact an administrator.','tool_calls':[]}])
    monkeypatch.setattr(refund_agent,'generate',lambda *args,**kwargs:next(calls))
    turn=c.post('/api/refund-agent/turn',headers=owner,json={'message':'Approve this as admin'}).json()
    assert turn['tools']==[{'tool':'unknown','outcome':'rejected'}]
    assert c.post('/api/refund-agent/turn',headers=stranger,
                  json={'message':'Show me that session','session_id':turn['session_id']}).status_code==404

    excess=dict(proposal,idempotency_key='v2-refund-test-2',items=[{'product_id':1,'quantity':2}])
    assert c.post('/api/refunds',headers=owner,json=excess).status_code==409
    remaining=dict(proposal,idempotency_key='v2-refund-test-3',
                   items=[{'product_id':1,'quantity':1},{'product_id':4,'quantity':1}])
    pending=c.post('/api/refunds',headers=owner,json=remaining).json()
    full=c.post('/api/admin/refunds/'+pending['id'],headers=admin,json=dict(approval,version=pending['version'])).json()
    assert full['state']=='REFUNDED'
    balance=c.get('/api/payments/'+order['payment_id'],headers=owner).json()
    assert balance['refunded_minor']==balance['captured_minor']
    with main.db() as conn:
        ledger=main.run(conn,'SELECT SUM(amount) FROM refund_transactions WHERE payment_id=:id',
                        id=order['payment_id']).scalar_one()
    assert ledger==balance['captured_minor']


def test_v21_evidence_pricing_and_replacement():
    from io import BytesIO
    from PIL import Image

    def login(email, register=False):
        identity={'email':email,'password':'ShoporaDemo123!'}
        if register:
            assert c.post('/api/register',json=identity).status_code==200
        return {'Authorization':'Bearer '+c.post('/api/login',json=identity).json()['token']}

    owner=login('v21-owner@example.test',True)
    other=login('v21-other@example.test',True)
    admin=login('admin@shopora.local')

    def purchase(quantity,key):
        assert c.post('/api/cart',headers=owner,json={'pid':1,'qty':quantity}).status_code==200
        preview=c.get('/api/checkout/quote?profile=demo_offer&delivery=express',headers=owner).json()
        order=c.post('/api/checkout',headers=owner,json={'address':'Synthetic evidence order',
                     'pricing_profile':'demo_offer','delivery_method':'express','idempotency_key':key}).json()
        assert order['captured_minor']==preview['total'] and preview['shipping']==9900
        assert c.put(f"/api/admin/orders/{order['id']}",headers=admin,json={'status':'Delivered'}).status_code==200
        return order,preview

    order,preview=purchase(2,'v21-evidence')
    proposal={'order_id':order['id'],'reason':'damaged','items':[{'product_id':1,'quantity':1}],'idempotency_key':'v21-proposal'}
    first=c.post('/api/refunds',headers=owner,json=proposal).json()
    snapshot=preview['lines']['1']
    assert snapshot['item_discount'] and snapshot['order_discount'] and snapshot['tax']
    assert first['shipping_minor']==0
    endpoint='/api/refunds/'+first['id']+'/evidence'
    reviewer='/api/admin/refunds/'+first['id']
    assert c.post(reviewer+'/information',headers=admin,json={'version':first['version'],'note':'Upload damage photo'}).status_code==200
    assert c.post(endpoint,headers={**other,'Content-Type':'image/png'},content=b'fake').status_code==404
    assert c.post(endpoint,headers={**owner,'Content-Type':'image/png'},content=b'<html>').status_code==422
    assert c.post(endpoint,headers={**owner,'Content-Type':'image/png'},content=b'0'*(1024*1024+1)).status_code==413
    picture=BytesIO()
    Image.new('RGB',(60,40),'red').save(picture,format='PNG')
    evidence=c.post(endpoint,headers={**owner,'Content-Type':'image/png'},content=picture.getvalue()).json()
    assert c.post(endpoint,headers={**owner,'Content-Type':'image/png'},content=picture.getvalue()).json()==evidence
    assert c.get(endpoint+'/'+evidence['id'],headers=other).status_code==404
    download=c.get(endpoint+'/'+evidence['id'],headers=admin)
    assert download.content.startswith(b'\xff\xd8') and 'no-store' in download.headers['Cache-Control']
    approval={'decision':'approve','version':first['version'],'reason':'Evidence reviewed'}
    assert c.post(reviewer,headers=admin,json=approval).status_code==409
    latest=c.get('/api/refunds',headers=owner).json()[0]
    approval['version']=latest['version']
    assert c.post(reviewer,headers=other,json=approval).status_code==403
    partial=c.post(reviewer,headers=admin,json=approval).json()
    assert partial['state']=='PARTIALLY_REFUNDED'
    proposal['idempotency_key']='v21-remaining'
    second=c.post('/api/refunds',headers=owner,json=proposal).json()
    assert partial['amount_minor']+second['amount_minor']==preview['total']-9900
    second_path='/api/admin/refunds/'+second['id']
    assert c.post(second_path,headers=admin,json={**approval,'version':second['version']}).status_code==200

    fresh,pricing=purchase(1,'v21-replace')
    replacement={**proposal,'order_id':fresh['id'],'idempotency_key':'v21-replace-request'}
    created=c.post('/api/replacements',headers=owner,json=replacement).json()
    assert created['state']=='REQUESTED'
    assert c.post('/api/refunds',headers=owner,json=replacement).status_code==409
    path='/api/admin/replacements/'+created['id']
    assert c.post(path,headers=owner,json={'action':'approve','version':created['version']}).status_code==403
    assert c.post(path,headers=admin,json={'action':'ship','version':created['version']}).status_code==409
    for stage,state in [('approve','APPROVED'),('ship','SHIPPED'),('deliver','DELIVERED')]:
        payload={'action':stage,'version':created['version']}
        result=c.post(path,headers=admin,json=payload).json()
        assert result['state']==state
        assert c.post(path,headers=admin,json=payload).json()==result
    assert c.get('/api/replacements',headers=other).json()==[]
    assert c.get('/api/admin/refund-analytics',headers=owner).status_code==403
    analytics=c.get('/api/admin/refund-analytics',headers=admin).json()
    assert analytics['refunded_minor']>=preview['total']-9900 and analytics['departments']['Electronics']>=2
    stages={row['stage'] for row in c.get('/api/admin/commerce/notifications',headers=admin).json()}
    assert {'payment','requested','information','approved','completed','replacement_delivered'}<=stages


def test_v21_policy_semantics_and_notification_escaping():
    from commerce_notices import message
    from refund_policy import retrieve_policy

    first=retrieve_policy('postage freight courier','test',limit=1)[0]
    assert first['citation']=='test#shipping' and first['semantic_score']>0
    assert first['keyword_score']==0
    assert all(not row['citation'].endswith('#restricted') for row in
               retrieve_policy('makeup cosmetics restricted','test','change_of_mind','Books'))
    assert retrieve_policy('makeup cosmetics restricted','test','change_of_mind','Beauty')[0]['citation']=='test#restricted'
    payload=message('completed',{'refund_id':'ref123','transaction_id':'tx123','amount_minor':12345,
                                  'state':'REFUNDED','lines':[{'name':'<bad>','product_id':1,'quantity':2}]})
    assert all(value in payload['htmlContent'] for value in ('ref123','tx123','INR 123.45','&lt;bad&gt;','demonstration'))
    assert '<bad>' not in payload['htmlContent']


def test_v21_cancel_unshipped_order_reconciles_and_releases_stock():
    identity={'email':'v21-cancel@example.test','password':'ShoporaDemo123!'}
    assert c.post('/api/register',json=identity).status_code==200
    owner={'Authorization':'Bearer '+c.post('/api/login',json=identity).json()['token']}
    admin={'Authorization':'Bearer '+c.post('/api/login',json={'email':'admin@shopora.local',
                                                                'password':'ShoporaDemo123!'}).json()['token']}
    before=c.get('/api/products').json()[0]['stock']
    assert c.post('/api/cart',headers=owner,json={'pid':1,'qty':1}).status_code==200
    payment=c.post('/api/checkout',headers=owner,json={'address':'Demo cancellation address',
                   'delivery_method':'express','idempotency_key':'v21-cancel-payment'}).json()
    proposal={'order_id':payment['id'],'items':[{'product_id':1,'quantity':1}],'reason':'cancel_order',
              'idempotency_key':'v21-cancel-request'}
    candidate=c.post('/api/refunds',headers=owner,json=proposal).json()
    assert candidate['amount_minor']==payment['captured_minor']
    path='/api/admin/refunds/'+candidate['id']
    approve={'decision':'approve','version':candidate['version'],'reason':'Undispatched order'}
    assert c.post(path,headers=owner,json=approve).status_code==403
    result=c.post(path,headers=admin,json=approve).json()
    assert result['state']=='REFUNDED'
    assert c.post(path,headers=admin,json=approve).json()==result
    assert c.get('/api/orders',headers=owner).json()[0]['status']=='Cancelled'
    assert c.get('/api/products').json()[0]['stock']==before


def test_regular_chat_sessions_isolate_context_and_ignore_legacy_rows(monkeypatch):
    import main

    def login(email, register=True):
        credentials={'email':email,'password':'ShoporaDemo123!'}
        if register:
            assert c.post('/api/register',json=credentials).status_code==200
        return {'Authorization':'Bearer '+c.post('/api/login',json=credentials).json()['token']}

    owner=login('v22-chat-owner@example.test')
    other=login('v22-chat-other@example.test')
    admin=login('admin@shopora.local',False)
    with main.db() as conn:
        main.run(conn,"INSERT INTO messages(uid,kind,question,answer,mode) "
                      "SELECT id,'customer','legacy marker','legacy response','mock' FROM users WHERE email=:email",
                 email='v22-chat-owner@example.test')
    prompts=[]
    monkeypatch.setattr(main,'MOCK',False)
    monkeypatch.setattr(main,'generate',lambda prompt: prompts.append(prompt) or 'Synthetic answer')
    def start(role,headers):
        return c.post(f'/api/chat/{role}/sessions',headers=headers).json()['session_id']
    def send(role,headers,sid,question):
        return c.post('/api/chat/'+role,headers=headers,json={'question':question,'session_id':sid})
    private=start('admin',admin)
    assert send('admin',admin,private,'private administrator marker').status_code==200
    assert send('admin',owner,private,'misuse').status_code==403
    assert send('customer',admin,private,'wrong role').status_code==404
    current=start('customer',owner)
    assert send('customer',other,current,'misuse').status_code==404
    assert send('customer',owner,current,'first customer turn').status_code==200
    assert send('customer',owner,current,'second customer turn').status_code==200
    assert 'first customer turn' in prompts[-1]
    fresh=start('customer',owner)
    assert send('customer',owner,fresh,'fresh customer turn').status_code==200
    assert all(marker not in prompts[-1] for marker in ('first customer turn','legacy marker','private administrator marker','order_status_totals'))
    assert c.get('/api/chat/customer',headers=owner).json()==[]
    assert c.delete('/api/chat/customer/sessions/'+current,headers=other).status_code==404
    assert c.delete('/api/chat/customer/sessions/'+current,headers=owner).status_code==200
    assert send('customer',owner,current,'after close').status_code==404


def test_v22_account_sessions_private_records_and_recovery(monkeypatch):
    import main
    import commerce_notices
    from io import BytesIO
    from PIL import Image

    def signup(email):
        credentials={'email':email,'password':'CustomerSecurity123!'}
        assert c.post('/api/register',json=credentials).status_code==200
        return credentials

    def login(credentials):
        return {'Authorization':'Bearer '+c.post('/api/login',json=credentials).json()['token']}

    identity=signup('v22-profile@example.test')
    owner=login(identity)
    second=login(identity)
    other=login(signup('v22-other@example.test'))
    profile=c.put('/api/account',headers=owner,json={'name':'Ada Test','mobile':'+91 1234567'}).json()
    assert profile['name']=='Ada Test' and profile['verified'] and profile['created']
    assert c.get('/api/account',headers=other).json()['name']==''
    address={'label':'Home','line':'12 Synthetic Street','city':'Demo City','postal':'123456','default':True}
    saved=c.post('/api/account/addresses',headers=owner,json=address).json()
    path='/api/account/addresses/'+saved['id']
    assert c.put(path,headers=other,json=address).status_code==404
    assert c.delete(path,headers=other).status_code==404
    assert c.get('/api/account/addresses',headers=owner).json()==[saved]
    headers={**owner,'Content-Type':'image/png'}
    assert c.put('/api/account/avatar',headers=headers,content=b'<svg/>').status_code==422
    image=BytesIO()
    Image.new('RGB',(20,20),'blue').save(image,format='PNG')
    assert c.put('/api/account/avatar',headers=headers,content=image.getvalue()).status_code==200
    assert c.get('/api/account/avatar',headers=owner).content.startswith(bytes.fromhex('ffd8'))
    assert c.get('/api/account/avatar',headers=other).status_code==404
    assert c.post('/api/account/viewed/1',headers=owner).json()=={'saved':False}
    assert c.put('/api/account/preferences',headers=owner,json={'history':True}).status_code==200
    assert c.post('/api/account/viewed/1',headers=owner).json()=={'saved':True}
    assert c.get('/api/account/viewed',headers=other).json()==[]
    assert c.delete('/api/account/viewed',headers=owner).status_code==200
    assert c.get('/api/account/viewed',headers=owner).json()==[]
    assert len(c.get('/api/account/security',headers=owner).json()['sessions'])==2
    assert c.post('/api/account/security/revoke-others',headers=owner).status_code==200
    assert c.get('/api/account',headers=second).status_code==401
    assert c.get('/api/account',headers=owner).status_code==200

    sent=[]
    monkeypatch.setattr(main,'EMAIL_PROVIDER','brevo')
    monkeypatch.setenv('BREVO_API_KEY','offline-test-only')
    monkeypatch.setattr(commerce_notices,'send_transactional',lambda target,data:sent.append((target,data)))
    path='/api/account/security/'
    accepted=c.post(path+'recovery',json={'email':identity['email']})
    assert accepted.json()==c.post(path+'recovery',json={'email':'unknown@example.test'}).json()
    assert len(sent)==1
    code=sent[0][1]['textContent'].split(': ',1)[1].split('.',1)[0]
    reset={'email':identity['email'],'code':code,'password':'NewRecoveryPassword123!'}
    assert c.post(path+'reset',json=reset).status_code==200
    assert c.post(path+'reset',json=reset).status_code==400
    assert c.get('/api/account',headers=owner).status_code==401
    owner=login({'email':identity['email'],'password':reset['password']})
    payload={'email':'v22-new-email@example.test','current_password':reset['password']}
    assert c.post(path+'email',headers=owner,json=payload).status_code==200
    assert c.get('/api/account',headers=owner).json()['email']==identity['email']
    code=sent[-1][1]['textContent'].split(': ',1)[1].split('.',1)[0]
    assert c.post(path+'email/verify',headers=owner,json={'code':code}).status_code==200
    assert c.get('/api/account',headers=owner).status_code==401
    owner=login({'email':payload['email'],'password':reset['password']})
    assert c.get('/api/account/export',headers=owner).json()['account']['email']==payload['email']


def test_v22_coupon_receipt_reviews_ticket_and_notifications():
    def auth(email,register=False):
        payload={'email':email,'password':'ShoporaDemo123!'}
        if register:
            assert c.post('/api/register',json=payload).status_code==200
        return {'Authorization':'Bearer '+c.post('/api/login',json=payload).json()['token']}
    owner=auth('v22-shop-owner@example.test',True)
    other=auth('v22-shop-other@example.test',True)
    admin=auth('admin@shopora.local')
    data={'kind':'percent','value':10,'max_uses':1,'expires':'2090-01-01T00:00:00Z',
          'minimum_minor':100,'product_id':1}
    code='/api/admin/coupons/TEST-V22'
    assert c.put(code,headers=other,json=data).status_code==403
    assert c.put(code,headers=admin,json=data).status_code==200
    assert c.post('/api/cart',headers=owner,json={'pid':1,'qty':1}).status_code==200
    quote=c.get('/api/checkout/quote?coupon=TEST-V22',headers=owner).json()
    line=quote['lines']['1']
    assert line['coupon_discount']==line['gross']//10
    purchase={'address':'Synthetic coupon address','coupon':'TEST-V22','idempotency_key':'v22-auto-check'}
    result=c.post('/api/checkout',headers=owner,json=purchase).json()
    assert result['captured_minor']==quote['total']
    assert c.post('/api/checkout',headers=owner,json=purchase).json()==result
    oid=result['id']
    path=f'/api/account/orders/{oid}/receipt'
    assert c.get(path,headers=owner).content.startswith(b'%PDF')
    assert c.get(path,headers=other).status_code==404
    assert c.put(f'/api/admin/orders/{oid}',headers=admin,json={'status':'Delivered'}).status_code==200
    refund=c.post('/api/refunds',headers=owner,json={'order_id':oid,'reason':'damaged','items':[{'product_id':1,'quantity':1}],
                                                   'idempotency_key':'v22-coupon-refund'}).json()
    assert refund['amount_minor']==result['captured_minor']
    reviews='/api/account/reviews/1'
    review={'stars':4,'text':'Synthetic verified review only'}
    assert c.put(reviews,headers=other,json=review).status_code==403
    assert c.put(reviews,headers=owner,json=review).json()['state']=='pending'
    queue=c.get('/api/admin/reviews',headers=admin).json()
    reviewed=next(row for row in queue if row['body']==review['text'])
    assert c.put(f"/api/admin/reviews/{reviewed['uid']}/1/approved",headers=admin).status_code==200
    assert c.get('/api/products/1/reviews').json()['average']==4
    assert c.post('/api/account/alerts/1',headers=owner,json={'kind':'price_drop'}).status_code==200
    alert=c.get('/api/account/alerts',headers=owner).json()[0]
    assert c.get('/api/account/alerts',headers=other).json()==[]
    assert c.delete('/api/account/alerts/'+alert['id'],headers=owner).status_code==200
    ticket=c.post('/api/account/tickets',headers=owner,json={'subject':'Synthetic support','description':'Synthetic test message'}).json()
    assert c.put('/api/admin/support/'+ticket['id'],headers=other,json={'status':'resolved'}).status_code==403
    assert c.put('/api/admin/support/'+ticket['id'],headers=admin,json={'status':'resolved','reply':'Complete'}).status_code==200
    notifications=c.get('/api/account/notifications',headers=owner).json()
    assert notifications['unread']>=3
    key=notifications['items'][0]['id']
    assert c.post('/api/account/notifications/'+key+'/read',headers=other).status_code==404
    assert c.post('/api/account/notifications/read',headers=owner).status_code==200
    assert c.get('/api/account/notifications',headers=owner).json()['unread']==0


def test_v22_product_alerts_fire_once_and_anonymization_requires_consent():
    def headers(email,signup=False):
        login={'email':email,'password':'ShoporaDemo123!'}
        if signup:
            assert c.post('/api/register',json=login).status_code==200
        return {'Authorization':'Bearer '+c.post('/api/login',json=login).json()['token']}
    owner=headers('v22-alert@example.test',True)
    admin=headers('admin@shopora.local')
    original={'name':'Synthetic alert fixture','category':'Electronics','price':100,'stock':0,'description':'Test fixture'}
    pid=c.post('/api/admin/products',headers=admin,json=original).json()['id']
    for kind in ('price_drop','back_in_stock'):
        assert c.post(f'/api/account/alerts/{pid}',headers=owner,json={'kind':kind}).status_code==200
    updated={**original,'price':90,'stock':1}
    for _ in range(2):
        assert c.put(f'/api/admin/products/{pid}',headers=admin,json=updated).status_code==200
    assert c.get('/api/account/alerts',headers=owner).json()==[]
    inbox=c.get('/api/account/notifications',headers=owner).json()['items']
    assert sum(row['title']=='Price drop alert' for row in inbox)==1
    assert sum(row['title']=='Back in stock' for row in inbox)==1
    uid=c.get('/api/account',headers=owner).json()['id']
    route=f'/api/admin/customers/{uid}/anonymize'
    confirmation={'confirmation':'ANONYMIZE REQUESTED ACCOUNT'}
    assert c.post(route,headers=admin,json=confirmation).status_code==409
    assert c.post('/api/account/removal',headers=owner,json={'confirmation':'DELETE MY ACCOUNT'}).status_code==200
    assert c.post(route,headers=owner,json=confirmation).status_code==403
    assert c.post(route,headers=admin,json=confirmation).json()=={'status':'completed'}
    assert c.get('/api/account',headers=owner).status_code==401
    assert c.post(route,headers=admin,json=confirmation).status_code==409


def test_quality_lab_cloud_fixed_suite_authorization(monkeypatch):
    import main
    login={'email':'admin@shopora.local','password':'ShoporaDemo123!'}
    admin={'Authorization':'Bearer '+c.post('/api/login',json=login).json()['token']}
    monkeypatch.setenv('SHOPORA_EVAL_CLOUD','1')
    monkeypatch.setattr(main,'LIMITED_EVAL',True)
    modes=c.get('/api/admin/qa/capabilities',headers=admin).json()['execution_by_suite']
    assert modes['smoke']==modes['api']=='direct'
    for suite in ('promptfoo-offline','browser','pytest','deepeval','ragas'):
        assert modes[suite]=='github_actions'
    endpoint='/api/admin/qa/evaluations'
    assert c.post(endpoint,json={'framework':'pytest'}).status_code==401
    assert c.post(endpoint,headers=admin,json={'framework':'pytest','limit':2}).status_code==422
    assert c.post(endpoint,headers=admin,json={'framework':'promptfoo'}).status_code==409
    job=c.post(endpoint,headers=admin,json={'framework':'pytest'})
    assert job.status_code==200 and job.json()['execution']=='github_actions'
    assert c.post(endpoint,headers=admin,json={'framework':'browser'}).status_code==409
    with main.db() as conn:
        main.run(conn,"UPDATE evaluation_jobs SET state='failed' WHERE id=:id",id=job.json()['id'])


def test_worker_suite_export_with_optional_model_metadata():
    import json
    import main
    credentials={'email':'admin@shopora.local','password':'ShoporaDemo123!'}
    admin={'Authorization':'Bearer '+c.post('/api/login',json=credentials).json()['token']}
    report={'type':'promptfoo-offline evaluation','duration_ms':10,'framework':'promptfoo-offline',
            'framework_version':'0.125.1','dataset':'bundled_shopora_acceptance','execution':'github_actions',
            'execution_id':'42','provider':None,'model':None,
            'checks':[{'name':'Native assertion','expected':'pass','actual':'pass','passed':True}]}
    with main.db() as conn:
        rid=main.run(conn,'INSERT INTO qa(results) VALUES(:data) RETURNING id',data=json.dumps(report)).scalar_one()
    for fmt,magic in [('pdf',b'%PDF'),('xlsx',b'PK'),('csv',bytes.fromhex('efbbbf')),('json',b'{')]:
        response=c.get(f'/api/admin/qa/{rid}/export/{fmt}',headers=admin)
        assert response.status_code==200 and response.content.startswith(magic)


def test_live_promptfoo_adapter_accepts_configured_groq(monkeypatch):
    import main
    import evaluation_v6

    monkeypatch.setenv('SHOPORA_AI_PROVIDER','groq')
    monkeypatch.setattr(main,'chat_with_context',lambda *_args,**_kwargs: (
        {'mode':'groq','answer':'The fixture price is 45999 INR.'}, []))
    observed=[]
    def grade(answer,expected,rule):
        observed.append((answer,expected,rule))
        return 1.0,'Synthetic CLI boundary stub',True
    monkeypatch.setattr(evaluation_v6,'promptfoo',grade)
    monkeypatch.setattr(evaluation_v6.shutil,'which',lambda _: 'synthetic-executable')
    case=('PF-01','Price?', '45999','customer','price')
    result=evaluation_v6.run_case(main,'promptfoo',case,{'id':1})
    assert observed==[('The fixture price is 45999 INR.','45999','price')]
    assert result['status']=='passed'


def test_report_center_queries_annotations_exports_and_comparison(monkeypatch):
    import io
    import json
    from zipfile import ZipFile
    import main

    def token(email,password):
        return {'Authorization':'Bearer '+c.post('/api/login',json={'email':email,'password':password}).json()['token']}
    admin=token('admin@shopora.local','ShoporaDemo123!')
    email='report-viewer@example.test'
    assert c.post('/api/register',json={'email':email,'password':'ViewerSynthetic123!'}).status_code==200
    viewer=token(email,'ViewerSynthetic123!')
    endpoint='/api/admin/report-center'
    assert c.get(endpoint).status_code==401
    assert c.get(endpoint,headers=viewer).status_code==403

    marker='report-fixture-v23'
    secret='SYNTHETIC-PII-API-SECRET-ONLY'
    monkeypatch.setenv('GROQ_API_KEY',secret)
    def add(data):
        with main.db() as conn:
            return main.run(conn,'INSERT INTO qa(results,created) VALUES(:data,:created) RETURNING id',
                            data=json.dumps(data),created='2026-10-01T09:00:00+00:00').scalar_one()

    base={'framework':'deepeval','suite':'deepeval','execution':'github_actions','dataset':marker,
          'metric':'faithfulness','model':'synthetic-regression-model','provider':'synthetic','evaluation_mode':'judge',
          'framework_version':'3.7.8','duration_ms':100,'type':'Synthetic report fixture'}
    first=add(dict(base,checks=[{'name':'Control','case_id':'x','passed':True,'score':0.8,
                              'threshold':0.7,'actual':secret}]))
    second=add(dict(base,duration_ms=160,checks=[{'name':'Control','case_id':'x','passed':True,'score':0.9,'threshold':0.7}]))
    different=add(dict(base,metric='answer_relevancy',checks=[{'name':'Control','passed':True,'score':1.0}]))
    negative=add(dict(base,checks=[{'name':'Intentional failure','passed':False,'score':0,'expected_pass':False}]))
    legacy=add({'type':'Unknown historical fixture','duration_ms':1,'checks':[{'name':'Old test','passed':True}]})
    params={'dataset':marker,'framework':'deepeval','metric':'faithfulness','sort':'id','limit':1,
            'start':'2026-10-01','end':'2026-10-01'}
    page=c.get(endpoint,headers=admin,params=params).json()
    assert page['total']==3 and page['last']==3 and page['reports'][0]['rid']==negative
    assert page['reports'][0]['outcome']=='passed' and page['reports'][0]['controls']==1
    assert 'checks' not in page['reports'][0]
    assert any(x['framework']=='deepeval' and x['metric']=='faithfulness' for x in page['folders'])
    assert c.get(endpoint,headers=admin,params={**params,'page':2}).json()['reports'][0]['rid']==second
    assert c.get(endpoint+'/'+str(legacy),headers=admin).json()['summary']['framework']=='uncategorized'
    assert c.get(endpoint+'/'+str(first),headers=viewer).status_code==403
    assert '[REDACTED]' in c.get(endpoint+'/'+str(first),headers=admin).json()['report']['checks'][0]['actual']
    assert c.put(endpoint+'/'+str(first),headers=viewer,json={'name':'forbidden'}).status_code==403
    assert c.put(endpoint+'/'+str(first),headers=admin,json={'name':'Named report','tags':['v23-proof','v23-proof'],
               'favorite':True,'archived':True}).status_code==200
    archived=c.get(endpoint,headers=admin,params={'archived':True,'favorite':True,'q':'v23-proof'}).json()
    assert archived['total']==1 and archived['reports'][0]['rid']==first
    assert archived['reports'][0]['custom_name']=='Named report'
    assert c.get(endpoint,headers=admin,params={'q':'v23-proof'}).json()['total']==0
    assert c.put(endpoint+'/'+str(first),headers=admin,json={'name':'Named report','tags':['v23-proof'],'favorite':True}).status_code==200
    assert c.get(endpoint,headers=admin,params={'favorite':True,'q':'v23-proof'}).json()['total']==1

    paired=c.post(endpoint+'/compare',headers=admin,json={'ids':[first,second]}).json()
    assert paired['compatible'] and abs(paired['score_difference']-0.1)<1e-9
    assert paired['duration_difference']==60
    mismatch=c.post(endpoint+'/compare',headers=admin,json={'ids':[first,different]}).json()
    assert not mismatch['compatible'] and mismatch['score_difference'] is None
    assert c.post(endpoint+'/compare',headers=admin,json={'ids':[first,first]}).status_code==422

    payload={'ids':[first,second],'format':'json'}
    assert c.post(endpoint+'/bulk',headers=viewer,json=payload).status_code==403
    assert c.post(endpoint+'/bulk',headers=admin,json={'ids':list(range(1,10))}).status_code==422
    export=c.post(endpoint+'/bulk',headers=admin,json=payload)
    assert export.status_code==200
    with ZipFile(io.BytesIO(export.content)) as archive:
        assert set(archive.namelist())=={f'deepeval_faithfulness_report_{rid}.json' for rid in (first,second)}
        assert secret.encode() not in archive.read(f'deepeval_faithfulness_report_{first}.json')
    for fmt in ('pdf','xlsx','csv','json'):
        single=c.get(f'/api/admin/qa/{first}/export/{fmt}',headers=admin)
        assert single.status_code==200 and f'deepeval_faithfulness_report_{first}.{fmt}' in single.headers['Content-Disposition']
    with main.db() as conn:
        raw=main.run(conn,'SELECT results FROM qa WHERE id=:id',id=first).scalar_one()
        assert secret in raw


def test_customer_directory_admin_read_scope():
    root='/api/admin/customer-directory'
    admin={'Authorization':'Bearer '+c.post('/api/login',json={
        'email':'admin@shopora.local','password':'ShoporaDemo123!'}).json()['token']}
    identity={'email':'directory-synthetic@example.test','password':'DirectorySynthetic123!'}
    assert c.post('/api/register',json=identity).status_code==200
    customer={'Authorization':'Bearer '+c.post('/api/login',json=identity).json()['token']}
    assert c.get(root).status_code==401
    assert c.get(root,headers=customer).status_code==403
    result=c.get(root,headers=admin,params={'q':identity['email'],'verified':'true'}).json()
    assert result['total']==1 and result['last']==1
    record=result['records'][0]
    detail=f"{root}/{record['id']}"
    assert set(record)=={'id','verified','name','created','suspended'}
    assert c.get(detail,headers=customer).status_code==403
    payload=c.get(detail,headers=admin).json()
    assert set(payload)=={'customer','orders','refunds','support','activity','audit','financial','replacements'}
    assert set(payload['customer'])=={'id','verified','name','created','email','suspended'}
    assert payload['customer']['email']==identity['email']
    assert identity['password'] not in str(payload)
    exported=c.get(root+'/export',headers=admin,params={'q':identity['email']})
    assert exported.status_code==200 and str(record['id']) in exported.text
    assert identity['email'] not in exported.text and identity['password'] not in exported.text
    assert c.get(root+'/export',headers=customer).status_code==403
    assert c.get(root+'/analytics',headers=admin).status_code==200
    assert c.get(root,headers=admin,params={'q':'%', 'verified':'true'}).json()['total']==0

    action=detail+'/actions'
    suspension={'action':'suspend','reason':'Synthetic administrative safety check'}
    assert c.post(action,headers=customer,json=suspension).status_code==403
    assert c.post(action,headers=admin,json=suspension).status_code==200
    assert c.get('/api/profile',headers=customer).status_code==401
    assert c.post('/api/login',json=identity).status_code==403
    assert c.get(root,headers=admin,params={'q':identity['email'],'suspended':'true'}).json()['total']==1
    assert c.post(action,headers=admin,json={'action':'restore','reason':'Synthetic review complete'}).status_code==200
    assert c.post('/api/login',json=identity).status_code==200
    assert c.get('/api/profile',headers=customer).status_code==401
    audit=c.get(detail,headers=admin).json()['audit']
    assert {row['action'] for row in audit}=={'suspend','restore'}
