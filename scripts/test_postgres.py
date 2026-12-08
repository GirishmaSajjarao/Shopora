"""Exercise PostgreSQL on two independent app processes against a disposable database."""
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
CUSTOMER = {'email': 'customer@example.invalid', 'password': 'synthetic-customer-otp'}
ADMIN = {'email': 'admin@example.invalid', 'password': 'synthetic-admin-qa'}


def check(phase):
    sys.path.insert(0, str(ROOT / 'backend'))
    import main
    import jwt
    from fastapi.testclient import TestClient

    assert main.POSTGRES
    sent = []
    main.send_code = lambda recipient, code: sent.append(code)
    with TestClient(main.app) as client:
        def call(method, path, *, status=200, **args):
            response = client.request(method, '/api' + path, **args)
            assert response.status_code == status, (path, response.status_code)
            return response.json()

        def auth(user):
            token = call('POST', '/login', json=user)['token']
            return {'Authorization': 'Bearer ' + token}

        catalogue = call('GET', '/products')
        assert len(catalogue) == (308 if phase == 'seed' else 309)
        assert [product['id'] for product in catalogue[:308]] == list(range(1, 309))
        assert len({product['category'] for product in catalogue}) == 15
        assert call('GET', '/ready')['status'] == 'ready'
        admin = auth(ADMIN)
        claims = jwt.decode(admin['Authorization'].split(' ', 1)[1], options={'verify_signature': False})
        claims.pop('aud')
        pre_migration = jwt.encode(claims, main.SECRET, algorithm='HS256')
        call('GET', '/admin/qa', headers={'Authorization': 'Bearer ' + pre_migration}, status=401)

        if phase == 'seed':
            assert call('POST', '/register', json=CUSTOMER)['verification_required']
            call('POST', '/login', json=CUSTOMER, status=403)
            call('POST', '/resend-code', json=CUSTOMER, status=429)
            call('POST', '/verify-email', json={'email': CUSTOMER['email'], 'code': 'invalid'}, status=400)
            with main.db() as connection:
                main.run(connection, 'UPDATE email_codes SET expires=:past,sent=:past', past=time.time()-301)
            call('POST', '/verify-email', json={'email': CUSTOMER['email'], 'code': sent[0]}, status=400)
            call('POST', '/resend-code', json=CUSTOMER)
            assert call('POST', '/verify-email', json={'email': CUSTOMER['email'], 'code': sent[-1]})['verified']
            customer = auth(CUSTOMER)
            for resource in ('cart', 'wishlist'):
                qty=2 if resource=='cart' else 1
                call('POST','/'+resource,headers=customer,json={'pid':1,'qty':qty})
            order=call('POST','/checkout',headers=customer,json={'address':'Synthetic delivery address',
                       'method':'wallet','idempotency_key':'postgres-payment-case'})
            oid=order['id']
            call('PUT',f'/admin/orders/{oid}',headers=admin,json={'status':'Delivered'})
            for number,target in ((1,'PARTIALLY_REFUNDED'),(2,'REFUNDED')):
                candidate=call('POST','/refunds',headers=customer,json={
                    'order_id':oid,'reason':'damaged','items':[{'product_id':1,'quantity':1}],
                    'idempotency_key':f'postgres-refund-{number}'})
                approval={'decision':'approve','version':candidate['version'],'reason':'Verified synthetic request'}
                refunded=call('POST','/admin/refunds/'+candidate['id'],headers=admin,json=approval)
                assert refunded['amount_minor']==order['total']*50 and refunded['state']==target
                assert call('POST','/admin/refunds/'+candidate['id'],headers=admin,json=approval)==refunded
            balance=call('GET','/payments/'+order['payment_id'],headers=customer)
            assert balance['refunded_minor']==balance['captured_minor']
            call('GET', '/admin/qa', headers=customer, status=403)
            product = call('POST', '/admin/products', headers=admin, json={
                'name': 'Synthetic item', 'category': 'Electronics', 'price': 10, 'stock': 1})
            assert product['id'] == 309
            queued = call('POST', '/admin/qa/jobs/api', headers=admin)
            for _ in range(100):
                job = next(j for j in call('GET', '/admin/qa/jobs/status', headers=admin) if j['id'] == queued['id'])
                if job['status'] == 'completed':
                    break
                time.sleep(.1)
            assert job['status'] == 'completed' and job['completed'] == 25
            report = call('GET', f"/admin/qa/{job['run_id']}/export/json", headers=admin)
            assert all(check['passed'] for check in report['checks'])
        else:
            customer = auth(CUSTOMER)
            orders = call('GET', '/orders', headers=customer)
            assert len(orders) == 1 and orders[0]['payment_state'] == 'REFUNDED'
            assert len(call('GET', '/wishlist', headers=customer)) == 1
            assert call('GET', '/admin/qa', headers=admin)
            assert call('GET', '/admin/qa/jobs/status', headers=admin)[0]['status'] == 'completed'


if __name__ == '__main__':
    if os.environ.get('SHOPORA_POSTGRES_TEST') != '1':
        raise SystemExit('Run this only against a disposable database with SHOPORA_POSTGRES_TEST=1')
    if len(sys.argv) == 2:
        check(sys.argv[1])
    else:
        env = dict(os.environ, ADMIN_EMAIL=ADMIN['email'], ADMIN_PASSWORD=ADMIN['password'],
                   MOCK_MODE='true', EMAIL_VERIFICATION_REQUIRED='true', SHOPORA_CLOUD='0')
        for phase in ('seed', 'verify'):
            subprocess.run([sys.executable, __file__, phase], env=env, check=True)
        print('PostgreSQL catalogue, OTP, commerce, authorization, Quality Lab and process restart verified.')
