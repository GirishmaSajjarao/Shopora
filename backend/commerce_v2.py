"""Authoritative v2 simulated payments and return accounting."""
import hashlib
import json
import os
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

PaymentMethod = Literal['upi','credit_card','debit_card','net_banking','wallet','cash_on_delivery']
PaymentOutcome = Literal['success','failed','cancelled','insufficient_funds']
Reason = Literal['damaged','defective','wrong_item','missing_item','change_of_mind']
POLICY_VERSION = 'shopora-demo-2026-12-09'
POLICY = {'version':POLICY_VERSION, 'default_days':30, 'change_of_mind_days':14,
          'restricted_categories':['Beauty','Grocery'], 'currency':'INR',
          'approval':'An administrator must approve this exact proposed simulated refund.',
          'shipping_refundable':False}


def now():
    return datetime.now(timezone.utc)


class Line(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=99)


class Proposal(BaseModel):
    order_id: int = Field(gt=0)
    items: list[Line] = Field(min_length=1,max_length=20)
    reason: Reason
    idempotency_key: str = Field(min_length=8,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')


class Approval(BaseModel):
    decision: Literal['approve','reject']
    version: str = Field(pattern=r'^[a-f0-9]{64}$')
    reason: str = Field(min_length=2,max_length=240)


def lock_order(m,c,oid):
    return m.run(c,'UPDATE orders SET id=id WHERE id=:id',id=oid).rowcount


def fingerprint(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def checkout(m,a,uid):
    key=a.idempotency_key or uuid.uuid4().hex
    outcome=a.outcome if a.success else 'failed'
    intent=fingerprint([a.address,a.method,outcome])
    with m.db() as c:
        m.run(c,'UPDATE users SET id=id WHERE id=:uid',uid=uid)
        old=m.rows(c,'SELECT * FROM payments WHERE uid=:uid AND request_key=:key',uid=uid,key=key)
        if old:
            payment=old[0]
            if payment['intent']!=intent:
                raise HTTPException(409,'The payment key was already used with different input')
            return receipt(payment)
        items=m.rows(c,'SELECT products.*,cart.qty FROM cart JOIN products ON products.id=cart.pid '
                     'WHERE uid=:u ORDER BY products.id',u=uid)
        if not items:
            raise HTTPException(400,'Empty cart')
        total=sum(p['price']*p['qty'] for p in items)
        pid='sim_'+uuid.uuid4().hex
        stamp=now().isoformat()
        ref=uuid.uuid4().hex[:16]
        oid=None
        state={'failed':'FAILED','cancelled':'CANCELLED','insufficient_funds':'FAILED'}.get(outcome,'CAPTURED')
        if state=='CAPTURED':
            for p in items:
                if m.run(c,'UPDATE products SET stock=stock-:q WHERE id=:id AND stock>=:q',
                         q=p['qty'],id=p['id']).rowcount!=1:
                    raise HTTPException(409,'Insufficient stock')
            oid=m.run(c,"INSERT INTO orders(uid,total,status,items,address,reference) VALUES "
                        "(:u,:total,'Order Placed',:items,:address,:ref) RETURNING id",u=uid,total=total,
                        items=json.dumps(items),address=a.address,ref=ref).scalar_one()
            m.run(c,'DELETE FROM cart WHERE uid=:u',u=uid)
            for item in items:
                m.run(c,'INSERT INTO payment_items VALUES(:oid,:pid,:qty,:unit,0)',
                      oid=oid,pid=item['id'],qty=item['qty'],unit=item['price']*100)
        captured=total*100 if state=='CAPTURED' else 0
        payment=dict(id=pid,uid=uid,oid=oid,key=key,intent=intent,method=a.method,amount=total*100,
                     captured=captured,state=state,stamp=stamp,reference=ref,outcome=outcome)
        m.run(c,"INSERT INTO payments VALUES(:id,:uid,:oid,:key,:intent,:method,'INR',:amount,:captured,0,"
                ":state,:stamp,:stamp,:reference,:outcome)",**payment)
        states=['CREATED','PENDING']
        if captured:
            states.append('AUTHORIZED')
        states.append(state)
        for event in states:
            m.run(c,'INSERT INTO payment_events VALUES(:event,:pid,:state,:amount,:stamp)',
                  event=uuid.uuid4().hex,pid=pid,state=event,
                  amount=captured if event in ('AUTHORIZED','CAPTURED') else 0,stamp=stamp)
        return receipt({'id':pid,'order_id':oid,'amount':total*100,'captured':captured,'refunded':0,
                        'state':state,'reference':ref,'method':a.method,'outcome':outcome,'currency':'INR'})


def receipt(p):
    return {'id':p['order_id'],'total':p['amount']//100,'reference':p['reference'],'payment':'simulated',
            'payment_id':p['id'],'payment_state':p['state'],'method':p['method'],'currency':'INR',
            'amount_minor':p['amount'],'captured_minor':p['captured'],'refunded_minor':p['refunded'],
            'outcome':p['outcome']}


def refundable_amount(unit_minor, purchased, returned, requested):
    if unit_minor<=0 or purchased<=0 or returned<0 or returned>purchased or requested<=0 or requested>purchased-returned:
        raise HTTPException(409,'Requested quantity exceeds the refundable purchase')
    return unit_minor*requested


def quote(m,c,uid,order_id,items,reason):
    found=m.rows(c,"SELECT o.status,d.delivered_at,p.id AS payment_id,p.captured,p.refunded "
                  "FROM orders o JOIN payments p ON p.order_id=o.id LEFT JOIN demo_deliveries d ON d.order_id=o.id "
                  "WHERE o.id=:id AND o.uid=:uid",id=order_id,uid=uid)
    if not found:
        raise HTTPException(404,'Order with a recorded demo payment not found')
    order=found[0]
    if order['status'] not in ('Delivered','Returned') or not order['delivered_at']:
        raise HTTPException(409,'A recorded delivery is required')
    if m.rows(c,'SELECT order_id FROM order_returns WHERE order_id=:id AND state IN (\'pending\',\'refunded\')',id=order_id):
        raise HTTPException(409,'An existing return already covers this order')
    days=POLICY['change_of_mind_days'] if reason=='change_of_mind' else POLICY['default_days']
    if datetime.fromisoformat(order['delivered_at'])+timedelta(days=days)<now():
        raise HTTPException(409,'Return window expired')
    purchased={line['product_id']:line for line in m.rows(c,"SELECT i.*,p.category FROM payment_items i "
                            "LEFT JOIN products p ON p.id=i.product_id WHERE order_id=:id",id=order_id)}
    unique={item.product_id for item in items}
    if len(unique)!=len(items):
        raise HTTPException(422,'List each product only once')
    lines=[]
    for item in sorted(items,key=lambda row:row.product_id):
        saved=purchased.get(item.product_id)
        if not saved:
            raise HTTPException(409,'Requested quantity exceeds the refundable purchase')
        if not saved['category'] or (reason=='change_of_mind' and saved['category'] in POLICY['restricted_categories']):
            raise HTTPException(409,'This category requires staff review for this reason')
        lines.append({'product_id':item.product_id,'quantity':item.quantity,
                      'unit_minor':saved['unit_minor'],'amount_minor':refundable_amount(
                          saved['unit_minor'],saved['quantity'],saved['returned'],item.quantity)})
    amount=sum(line['amount_minor'] for line in lines)
    if amount<=0 or amount>order['captured']-order['refunded']:
        raise HTTPException(409,'Amount exceeds the captured balance')
    recent=m.run(c,'SELECT count(*) FROM refund_requests WHERE uid=:uid AND created>:since',
                 uid=uid,since=(now()-timedelta(days=30)).isoformat()).scalar_one()
    flags=[]
    if amount>=2000000:flags.append('High simulated refund value')
    if recent>=3:flags.append('Three or more requests in the last 30 days')
    if order['refunded']:flags.append('Prior partial refund on the order')
    return {'order_id':order_id,'payment_id':order['payment_id'],'currency':'INR','policy':POLICY_VERSION,
            'amount_minor':amount,'reason':reason,'lines':lines,'risk_flags':flags,
            'risk_level':'review' if flags else 'standard'}


def details(row, admin=False):
    value={'id':row['id'],'state':row['state'],'version':row['version'],
           'created':row['created'],'transaction_id':row['transaction_id'],**json.loads(row['proposal'])}
    if admin:
        value.update(decision_reason=row['decision_reason'],reviewer=row['reviewer'],reviewed=row['reviewed'])
    return value


def propose(m,c,uid,request):
    if not m.run(c,'UPDATE orders SET id=id WHERE id=:id AND uid=:uid',id=request.order_id,uid=uid).rowcount:
        raise HTTPException(404,'Order not found')
    previous=m.rows(c,'SELECT * FROM refund_requests WHERE uid=:uid AND request_key=:key',uid=uid,key=request.idempotency_key)
    if previous:
        existing=details(previous[0])
        expected=sorted((line['product_id'],line['quantity']) for line in existing['lines'])
        if (existing['order_id']!=request.order_id or existing['reason']!=request.reason or
                expected!=sorted((item.product_id,item.quantity) for item in request.items)):
            raise HTTPException(409,'The refund key was already used with different input')
        return existing
    candidate=quote(m,c,uid,request.order_id,request.items,request.reason)
    rid=uuid.uuid4().hex
    candidate['id']=rid
    version=fingerprint(candidate)
    args=dict(id=rid,uid=uid,oid=request.order_id,key=request.idempotency_key,
              proposal=json.dumps(candidate),version=version,created=now().isoformat())
    count=m.run(c,"INSERT INTO refund_requests(id,uid,order_id,request_key,proposal,version,state,created) "
                  "VALUES(:id,:uid,:oid,:key,:proposal,:version,'PENDING_APPROVAL',:created) "
                  "ON CONFLICT DO NOTHING",**args).rowcount
    if not count:
        raise HTTPException(409,'An open proposal or duplicate request already exists')
    return details(m.rows(c,'SELECT * FROM refund_requests WHERE id=:id',id=rid)[0])


def review(m,c,rid,approval,admin):
    first=m.rows(c,'SELECT order_id FROM refund_requests WHERE id=:id',id=rid)
    if not first:raise HTTPException(404,'Refund request not found')
    lock_order(m,c,first[0]['order_id'])
    row=m.rows(c,'SELECT * FROM refund_requests WHERE id=:id',id=rid)[0]
    if row['version']!=approval.version:raise HTTPException(409,'Proposal changed')
    if row['state']!='PENDING_APPROVAL':
        if row['decision']==approval.decision:return details(row,True)
        raise HTTPException(409,'Proposal already resolved')
    if datetime.fromisoformat(row['created'])+timedelta(days=7)<now():
        raise HTTPException(409,'Proposal expired')
    data=details(row)
    if fingerprint(json.loads(row['proposal']))!=approval.version:
        raise HTTPException(409,'Proposal integrity check failed')
    stamp=now().isoformat()
    tid=None
    state='REJECTED'
    if approval.decision=='approve':
        latest=quote(m,c,row['uid'],row['order_id'],[Line(**line) for line in data['lines']],data['reason'])
        for field in ('order_id','payment_id','currency','policy','amount_minor','reason','lines'):
            if latest[field]!=data[field]:raise HTTPException(409,'Eligibility or financial details changed')
        paid=m.run(c,"UPDATE payments SET refunded=refunded+:total,state=CASE WHEN refunded+:total=captured "
                       "THEN 'REFUNDED' ELSE 'PARTIALLY_REFUNDED' END,updated=:stamp WHERE id=:id AND "
                       "refunded+:total<=captured AND state IN ('CAPTURED','PARTIALLY_REFUNDED') RETURNING state",
                   total=data['amount_minor'],stamp=stamp,id=data['payment_id']).scalar_one_or_none()
        if not paid:raise HTTPException(409,'Refund no longer available')
        for line in data['lines']:
            if m.run(c,'UPDATE payment_items SET returned=returned+:q WHERE order_id=:id '
                       'AND product_id=:p AND returned+:q<=quantity',q=line['quantity'],
                     id=row['order_id'],p=line['product_id']).rowcount!=1:
                raise HTTPException(409,'Refundable quantity changed')
        tid='sim_ref_'+uuid.uuid4().hex
        m.run(c,'INSERT INTO refund_transactions VALUES(:tid,:rid,:pid,:amount,:stamp)',
              tid=tid,rid=rid,pid=data['payment_id'],amount=data['amount_minor'],stamp=stamp)
        m.run(c,'INSERT INTO payment_events VALUES(:tid,:pid,:state,:amount,:stamp)',
              tid=tid,pid=data['payment_id'],state=paid,amount=data['amount_minor'],stamp=stamp)
        state=paid
        if paid=='REFUNDED':m.run(c,"UPDATE orders SET status='Refunded' WHERE id=:id",id=row['order_id'])
    m.run(c,"UPDATE refund_requests SET state=:state,decision=:decision,decision_reason=:reason,"
            "reviewer=:reviewer,reviewed=:stamp,transaction_id=:tid WHERE id=:id",state=state,
          decision=approval.decision,reason=approval.reason,reviewer=admin,stamp=stamp,tid=tid,id=rid)
    m.run(c,"INSERT INTO refund_notifications VALUES(:id,'queued',0,:stamp,NULL)",id=rid,stamp=stamp)
    return details(m.rows(c,'SELECT * FROM refund_requests WHERE id=:id',id=rid)[0],True)


def notify(m,rid):
    stamp=now().isoformat()
    stale=(now()-timedelta(minutes=3)).isoformat()
    with m.db() as c:
        if not m.run(c,"UPDATE refund_notifications SET state='sending',attempts=attempts+1,updated=:stamp "
                     "WHERE request_id=:rid AND attempts<3 AND (state IN ('queued','failed') "
                     "OR (state='sending' AND updated<:stale))",stamp=stamp,stale=stale,rid=rid).rowcount:
            return
        claim=m.rows(c,"SELECT n.attempts,r.proposal,r.state,u.email FROM refund_notifications n "
                     "JOIN refund_requests r ON r.id=n.request_id JOIN users u ON r.uid=u.id "
                     "WHERE n.request_id=:rid AND u.verified=1",rid=rid)
    outcome='failed'
    error='transactional email unavailable'
    if claim and m.EMAIL_PROVIDER=='brevo':
        result=claim[0]
        proposal=json.loads(result['proposal'])
        amount=proposal['amount_minor']
        payload={'sender':{'email':os.getenv('EMAIL_FROM','')},'to':[{'email':result['email']}],
                 'subject':'Shopora simulated refund update',
                 'textContent':f"Order #{proposal['order_id']}: {result['state']}. "
                               f"Proposed amount INR {amount//100}.{amount%100:02d}. This is a demonstration only.",
                 'headers':{'idempotencyKey':rid}}
        query=urllib.request.Request('https://api.brevo.com/v3/smtp/email',json.dumps(payload).encode(),
                         {'api-key':os.getenv('BREVO_API_KEY',''),'Content-Type':'application/json',
                          'User-Agent':'Shopora/2.0'})
        try:
            with urllib.request.urlopen(query,timeout=10):
                outcome,error='sent',None
        except OSError:
            pass
    with m.db() as c:
        m.run(c,"UPDATE refund_notifications SET state=:state,error=:error,updated=:done "
                "WHERE request_id=:rid AND state='sending' AND updated=:stamp",
              state=outcome,error=error,done=now().isoformat(),rid=rid,stamp=stamp)


def install(m):
    definitions=[
        """CREATE TABLE IF NOT EXISTS payments(id TEXT PRIMARY KEY,uid INTEGER NOT NULL REFERENCES users(id),
        order_id INTEGER UNIQUE REFERENCES orders(id),request_key TEXT NOT NULL,intent TEXT NOT NULL,
        method TEXT NOT NULL,currency TEXT NOT NULL,amount BIGINT NOT NULL CHECK(amount>0),
        captured BIGINT NOT NULL CHECK(captured>=0 AND captured<=amount),refunded BIGINT NOT NULL CHECK(refunded>=0 AND refunded<=captured),
        state TEXT NOT NULL,created TEXT NOT NULL,updated TEXT NOT NULL,reference TEXT NOT NULL,outcome TEXT NOT NULL,UNIQUE(uid,request_key))""",
        """CREATE TABLE IF NOT EXISTS payment_items(order_id INTEGER REFERENCES orders(id),product_id INTEGER,
        quantity INTEGER NOT NULL CHECK(quantity>0),unit_minor BIGINT NOT NULL CHECK(unit_minor>0),
        returned INTEGER NOT NULL CHECK(returned>=0 AND returned<=quantity),PRIMARY KEY(order_id,product_id))""",
        """CREATE TABLE IF NOT EXISTS payment_events(id TEXT PRIMARY KEY,payment_id TEXT NOT NULL REFERENCES payments(id),
        state TEXT NOT NULL,amount BIGINT NOT NULL CHECK(amount>=0),created TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS demo_deliveries(order_id INTEGER PRIMARY KEY REFERENCES orders(id),delivered_at TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS refund_requests(id TEXT PRIMARY KEY,uid INTEGER NOT NULL REFERENCES users(id),
        order_id INTEGER NOT NULL REFERENCES orders(id),request_key TEXT NOT NULL,proposal TEXT NOT NULL,version TEXT NOT NULL,
        state TEXT NOT NULL,created TEXT NOT NULL,decision TEXT,decision_reason TEXT,reviewer INTEGER,reviewed TEXT,
        transaction_id TEXT UNIQUE,UNIQUE(uid,request_key))""",
        """CREATE UNIQUE INDEX IF NOT EXISTS refund_one_pending_v2 ON refund_requests(order_id) WHERE state='PENDING_APPROVAL'""",
        """CREATE TABLE IF NOT EXISTS refund_transactions(id TEXT PRIMARY KEY,request_id TEXT UNIQUE REFERENCES refund_requests(id),
        payment_id TEXT NOT NULL REFERENCES payments(id),amount BIGINT NOT NULL CHECK(amount>0),created TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS refund_notifications(request_id TEXT PRIMARY KEY REFERENCES refund_requests(id),
        state TEXT NOT NULL,attempts INTEGER NOT NULL,updated TEXT NOT NULL,error TEXT)""",
    ]
    with m.db() as c:
        for statement in definitions:m.run(c,statement)

    @m.app.get('/api/payments/{payment_id}')
    def payment_details(payment_id:str,u=Depends(m.user)):
        with m.db() as c:
            result=m.rows(c,'SELECT * FROM payments WHERE id=:id AND uid=:uid',id=payment_id,uid=u['id'])
        if not result:raise HTTPException(404,'Payment not found')
        return receipt(result[0])

    @m.app.get('/api/refunds/policy')
    def refund_policy(u=Depends(m.user)):
        return POLICY

    @m.app.get('/api/refunds')
    def my_refunds(u=Depends(m.user)):
        with m.db() as c:
            return [details(row) for row in m.rows(c,'SELECT * FROM refund_requests WHERE uid=:uid ORDER BY created DESC LIMIT 50',uid=u['id'])]

    @m.app.post('/api/refunds')
    def request_refund(request:Proposal,u=Depends(m.user)):
        if u['role']!='customer':raise HTTPException(403,'Customer required')
        with m.db() as c:return propose(m,c,u['id'],request)

    @m.app.get('/api/admin/refunds')
    def all_refunds(u=Depends(m.admin)):
        with m.db() as c:
            return [details(row,True) for row in m.rows(c,'SELECT * FROM refund_requests ORDER BY created DESC LIMIT 100')]

    @m.app.post('/api/admin/refunds/{rid}')
    def decide(rid:str,approval:Approval,tasks:BackgroundTasks,u=Depends(m.admin)):
        with m.db() as c:result=review(m,c,rid,approval,u['id'])
        tasks.add_task(notify,m,rid)
        return result

    @m.app.post('/api/admin/refunds/{rid}/notify')
    def retry_notice(rid:str,tasks:BackgroundTasks,u=Depends(m.admin)):
        with m.db() as c:
            if not m.rows(c,'SELECT request_id FROM refund_notifications WHERE request_id=:rid',rid=rid):
                raise HTTPException(404,'Notification not found')
        tasks.add_task(notify,m,rid)
        return {'scheduled':True}
