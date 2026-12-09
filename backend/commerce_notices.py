"""Bounded Brevo outbox for Shopora commerce events."""
import json
import os
import urllib.request
import uuid
from datetime import timedelta
from html import escape

from fastapi import BackgroundTasks, Depends

TITLES = {
    'price_drop':'Price drop alert','back_in_stock':'Back in stock',
    'payment':'Payment confirmation', 'requested':'Refund request received',
    'information':'Additional information required', 'approved':'Refund approved',
    'rejected':'Refund rejected', 'completed':'Simulated refund complete',
    'replacement_requested':'Replacement request received', 'replacement_approved':'Replacement approved',
    'replacement_rejected':'Replacement rejected', 'replacement_shipped':'Replacement shipped',
    'replacement_delivered':'Replacement delivered',
}


def in_app(m,c,uid,entity,stage,title,oid=None):
    from commerce_v2 import now
    key=str(uuid.uuid5(uuid.NAMESPACE_URL,'shopora:in-app:'+entity+':'+stage))
    m.run(c,"INSERT INTO customer_notifications VALUES(:id,:uid,:title,:oid,:created,NULL) "
          "ON CONFLICT(id) DO NOTHING",id=key,uid=uid,title=title,oid=oid,created=now().isoformat())


def enqueue(m,c,uid,entity,stage,data):
    from commerce_v2 import now
    event=str(uuid.uuid5(uuid.NAMESPACE_URL,'shopora:'+entity+':'+stage))
    m.run(c,"INSERT INTO commerce_outbox VALUES(:id,:uid,:stage,:payload,'queued',0,:stamp) ON CONFLICT(id) DO NOTHING",
          id=event,uid=uid,stage=stage,payload=json.dumps(data),stamp=now().isoformat())
    in_app(m,c,uid,entity,stage,TITLES[stage],data.get('order_id'))


def message(stage, data):
    title=TITLES[stage]
    fields=[('Order',data.get('order_id') or data.get('id')),('Refund request',data.get('refund_id')),
            ('Replacement request',data.get('replacement_id')),('Transaction',data.get('transaction_id')),
            ('Payment reference',data.get('payment_id')),('Fulfillment reference',data.get('reference')),
            ('Product',data.get('product_name')),('Current price',f"INR {data['price_minor']/100:.2f}" if 'price_minor' in data else None),
            ('Status',data.get('state') or data.get('payment_state')),('Review note',data.get('note'))]
    if data.get('amount_minor') is not None:
        amount=data['amount_minor']
        fields.append(('Approved amount' if stage in ('approved','completed') else 'Demonstration amount',
                       f'INR {amount//100:,}.{amount%100:02d}'))
    for item in data.get('lines',[]):
        fields.append(('Product',f"{item.get('name','Product #'+str(item['product_id']))} × {item['quantity']}"))
    rows=[(label,str(value)) for label,value in fields if value is not None]
    note='This Shopora demonstration does not move real money or dispatch physical goods.'
    text=title+'\n'+'\n'.join(f'{label}: {value}' for label,value in rows)+'\n'+note
    entries=''.join(f'<tr><th align="left" scope="row">{escape(label)}</th><td>{escape(value)}</td></tr>' for label,value in rows)
    html=('<html lang="en"><body style="background:#f4f5f7;color:#172033;font-family:Arial,sans-serif;padding:24px">'
          '<main style="margin:auto;max-width:600px;background:#fff;padding:24px;border-radius:12px">'
          '<p style="color:#155f4d;font-size:24px"><strong>Shopora</strong></p>'
          f'<h1>{escape(title)}</h1><table cellpadding="8">{entries}</table>'
          f'<p>{escape(note)}</p></main></body></html>')
    return {'subject':'Shopora | '+title,'textContent':text,'htmlContent':html}


def send_transactional(email,payload):
    payload={**payload,'sender':{'email':os.getenv('EMAIL_FROM','')},'to':[{'email':email}]}
    request=urllib.request.Request('https://api.brevo.com/v3/smtp/email',json.dumps(payload).encode(),
             {'api-key':os.getenv('BREVO_API_KEY',''),'Content-Type':'application/json','User-Agent':'Shopora/2.2'})
    with urllib.request.urlopen(request,timeout=8):
        return


def drain(m):
    from commerce_v2 import now
    if m.EMAIL_PROVIDER!='brevo' or not os.getenv('BREVO_API_KEY'):
        return
    for _ in range(8):
        stamp=now().isoformat()
        stale=(now()-timedelta(minutes=5)).isoformat()
        with m.db() as c:
            row=m.rows(c,"SELECT o.*,u.email FROM commerce_outbox o JOIN users u ON u.id=o.uid "
                       "WHERE u.verified=1 AND o.attempts<3 AND (o.state='queued' OR o.updated<:stale "
                       "AND o.state IN ('sending','failed')) ORDER BY o.updated,o.id LIMIT 1",stale=stale)
            if not row:
                return
            event=row[0]
            if not m.run(c,"UPDATE commerce_outbox SET state='sending',attempts=attempts+1,updated=:stamp "
                         "WHERE id=:id AND updated=:previous AND state=:before",stamp=stamp,id=event['id'],
                         previous=event['updated'],before=event['state']).rowcount:
                continue
        payload={**message(event['stage'],json.loads(event['payload'])),
                 'sender':{'email':os.getenv('EMAIL_FROM','')},'to':[{'email':event['email']}],
                 'headers':{'idempotencyKey':event['id']}}
        request=urllib.request.Request('https://api.brevo.com/v3/smtp/email',json.dumps(payload).encode(),
                 {'api-key':os.getenv('BREVO_API_KEY',''),'Content-Type':'application/json','User-Agent':'Shopora/2.1'})
        state='failed'
        try:
            with urllib.request.urlopen(request,timeout=8):
                state='sent'
        except OSError:
            pass
        with m.db() as c:
            m.run(c,"UPDATE commerce_outbox SET state=:state,updated=:done WHERE id=:id AND updated=:claim",
                  state=state,done=now().isoformat(),id=event['id'],claim=stamp)


def install(m):
    with m.db() as c:
        m.run(c,"""CREATE TABLE IF NOT EXISTS customer_notifications(
              id TEXT PRIMARY KEY,uid INTEGER NOT NULL REFERENCES users(id),title TEXT NOT NULL,
              order_id INTEGER,created TEXT NOT NULL,read_at TEXT)""")
        m.run(c,'CREATE INDEX IF NOT EXISTS account_notification_owner ON customer_notifications(uid,created)')
        m.run(c,"""CREATE TABLE IF NOT EXISTS commerce_outbox(
              id TEXT PRIMARY KEY,uid INTEGER NOT NULL REFERENCES users(id),stage TEXT NOT NULL,payload TEXT NOT NULL,
              state TEXT NOT NULL,attempts INTEGER NOT NULL,updated TEXT NOT NULL)""")

    @m.app.get('/api/admin/commerce/notifications')
    def notification_counts(u=Depends(m.admin)):
        with m.db() as c:
            return m.rows(c,'SELECT stage,state,count(*) AS count FROM commerce_outbox GROUP BY stage,state')

    @m.app.post('/api/admin/commerce/notifications/retry')
    def retry_notifications(tasks: BackgroundTasks,u=Depends(m.admin)):
        tasks.add_task(drain,m)
        return {'scheduled':True}
