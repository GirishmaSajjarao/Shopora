"""Persistent evidence and simulated replacement fulfillment."""
import hashlib
import io
import json
import uuid
from collections import Counter
from datetime import datetime, timedelta
from typing import Literal

from fastapi import BackgroundTasks, Depends, HTTPException, Request, Response
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field

from commerce_notices import drain, enqueue
from commerce_v2 import Proposal, fingerprint, lock_order, now, quote

EVIDENCE_REASONS = ('damaged', 'defective', 'wrong_item')
MAX_BYTES = 1024 * 1024
MAX_STORAGE = 24 * MAX_BYTES


class ReplacementProposal(Proposal):
    reason: Literal['damaged', 'defective', 'wrong_item']


class ReplacementDecision(BaseModel):
    action: Literal['approve', 'reject', 'ship', 'deliver']
    version: str = Field(pattern=r'^[a-f0-9]{64}$')


def normalize_image(data):
    try:
        with Image.open(io.BytesIO(data), formats=['PNG', 'JPEG', 'WEBP']) as source:
            if source.width * source.height > 8_000_000 or getattr(source, 'n_frames', 1) != 1:
                raise HTTPException(422, 'Evidence must be a still image of at most eight megapixels')
            source.load()
            image = ImageOps.exif_transpose(source).convert('RGB')
            image.thumbnail((1400, 1400))
            buffer = io.BytesIO()
            image.save(buffer, format='JPEG', quality=82, optimize=True)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise HTTPException(422, 'Upload a valid JPEG, PNG or WebP image') from error
    result = buffer.getvalue()
    if len(result) > MAX_BYTES:
        raise HTTPException(413, 'Normalized evidence exceeds 1 MiB')
    return result


def replacement_data(row):
    return {**json.loads(row['details']), 'id': row['id'], 'state': row['state'],
            'version': row['version'], 'reference': row['reference'], 'updated': row['updated']}


def install(m):
    binary = 'BYTEA' if m.POSTGRES else 'BLOB'
    with m.db() as c:
        m.run(c, f"""CREATE TABLE IF NOT EXISTS return_evidence(
              id TEXT PRIMARY KEY, refund_id TEXT NOT NULL REFERENCES refund_requests(id),
              sha256 TEXT NOT NULL, size INTEGER NOT NULL, content {binary} NOT NULL, created TEXT NOT NULL,
              UNIQUE(refund_id,sha256))""")
        m.run(c, """CREATE TABLE IF NOT EXISTS evidence_capacity(
              id INTEGER PRIMARY KEY, bytes_used BIGINT NOT NULL CHECK(bytes_used>=0))""")
        m.run(c, "INSERT INTO evidence_capacity VALUES(1,0) ON CONFLICT(id) DO NOTHING")
        m.run(c, """CREATE TABLE IF NOT EXISTS replacement_requests(
              id TEXT PRIMARY KEY, uid INTEGER NOT NULL REFERENCES users(id), order_id INTEGER NOT NULL REFERENCES orders(id),
              request_key TEXT NOT NULL, details TEXT NOT NULL, version TEXT NOT NULL, state TEXT NOT NULL,
              updated TEXT NOT NULL, reference TEXT, UNIQUE(uid,request_key))""")
        m.run(c, """CREATE TABLE IF NOT EXISTS replacement_items(
              request_id TEXT NOT NULL REFERENCES replacement_requests(id), product_id INTEGER NOT NULL,
              quantity INTEGER NOT NULL CHECK(quantity>0), PRIMARY KEY(request_id,product_id))""")
        m.run(c, """CREATE TABLE IF NOT EXISTS replacement_events(
              request_id TEXT NOT NULL REFERENCES replacement_requests(id), state TEXT NOT NULL,
              reviewer INTEGER NOT NULL REFERENCES users(id), created TEXT NOT NULL, PRIMARY KEY(request_id,state))""")

    def authorized_refund(c, rid, user):
        rows = m.rows(c, 'SELECT * FROM refund_requests WHERE id=:id AND (uid=:uid OR :staff=1)',
                      id=rid, uid=user['id'], staff=int(user['role']=='admin'))
        if not rows:
            raise HTTPException(404, 'Refund request not found')
        return rows[0]

    @m.app.post('/api/refunds/{rid}/evidence')
    async def upload_evidence(rid: str, req: Request, u=Depends(m.user)):
        if u['role'] != 'customer':
            raise HTTPException(403, 'Customer required')
        if req.headers.get('content-type') not in ('image/png', 'image/jpeg', 'image/webp'):
            raise HTTPException(415, 'Upload JPEG, PNG or WebP evidence')
        with m.db() as c:
            authorized_refund(c, rid, u)
        data = bytearray()
        async for chunk in req.stream():
            if len(chunk) > MAX_BYTES - len(data):
                raise HTTPException(413, 'Evidence exceeds 1 MiB')
            data.extend(chunk)
        from starlette.concurrency import run_in_threadpool
        return await run_in_threadpool(save_evidence, rid, u, data)

    def save_evidence(rid, user, data):
        cleaned = normalize_image(data)
        digest = hashlib.sha256(cleaned).hexdigest()
        with m.db() as c:
            row = authorized_refund(c, rid, user)
            lock_order(m, c, row['order_id'])
            row = authorized_refund(c, rid, user)
            if (json.loads(row['proposal'])['reason'] not in EVIDENCE_REASONS or
                    row['state'] not in ('PENDING_APPROVAL', 'NEEDS_INFORMATION')):
                raise HTTPException(409, 'This request cannot accept evidence')
            prior = m.rows(c, 'SELECT id,size FROM return_evidence WHERE refund_id=:id AND sha256=:sha',
                           id=rid, sha=digest)
            if prior:
                return prior[0]
            count = m.run(c, 'SELECT count(*) FROM return_evidence WHERE refund_id=:id', id=rid).scalar_one()
            if count >= 3:
                raise HTTPException(409, 'A refund can have at most three evidence images')
            reserved = m.run(c, 'UPDATE evidence_capacity SET bytes_used=bytes_used+:size '
                             'WHERE id=1 AND bytes_used+:size<=:limit', size=len(cleaned), limit=MAX_STORAGE)
            if reserved.rowcount != 1:
                raise HTTPException(503, 'Evidence storage capacity reached')
            eid = uuid.uuid4().hex
            m.run(c, 'INSERT INTO return_evidence VALUES(:id,:refund,:sha,:size,:data,:stamp)',
                  id=eid, refund=rid, sha=digest, size=len(cleaned), data=cleaned, stamp=now().isoformat())
            proposal=json.loads(row['proposal'])
            proposal['evidence']=[*proposal.get('evidence',[]),{'id':eid,'sha256':digest}]
            m.run(c,"UPDATE refund_requests SET state='PENDING_APPROVAL',proposal=:proposal,version=:version WHERE id=:id",
                  id=rid,proposal=json.dumps(proposal),version=fingerprint(proposal))
        return {'id':eid, 'size':len(cleaned)}

    @m.app.get('/api/refunds/{rid}/evidence')
    def list_evidence(rid: str, u=Depends(m.user)):
        with m.db() as c:
            authorized_refund(c, rid, u)
            return m.rows(c, 'SELECT id,size,created FROM return_evidence WHERE refund_id=:id ORDER BY created',id=rid)

    @m.app.get('/api/refunds/{rid}/evidence/{eid}')
    def download_evidence(rid: str, eid: str, u=Depends(m.user)):
        with m.db() as c:
            authorized_refund(c, rid, u)
            content = m.run(c, 'SELECT content FROM return_evidence WHERE refund_id=:rid AND id=:eid',
                            rid=rid, eid=eid).scalar_one_or_none()
        if content is None:
            raise HTTPException(404, 'Evidence not found')
        return Response(bytes(content),media_type='image/jpeg',headers={
            'Content-Disposition':'attachment; filename="shopora-evidence.jpg"',
            'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})

    @m.app.get('/api/admin/refund-analytics')
    def refund_analytics(days: Literal[30,90,365]=90, u=Depends(m.admin)):
        with m.db() as c:
            records=m.rows(c,'SELECT r.proposal,r.state,r.decision,r.created,r.reviewed,o.items,t.amount '
                           'FROM refund_requests r JOIN orders o ON o.id=r.order_id '
                           'LEFT JOIN refund_transactions t ON t.request_id=r.id WHERE r.created>=:begin',
                           begin=(now()-timedelta(days=days)).isoformat())
        states, reasons, departments, monthly = Counter(), Counter(), Counter(), Counter()
        times=[]
        for row in records:
            value=json.loads(row['proposal'])
            states[row['state']]+=1
            reasons[value['reason']]+=1
            categories={item['id']:item['category'] for item in json.loads(row['items'])}
            for category in {categories.get(item['product_id'],'Unknown') for item in value['lines']}:
                departments[category]+=1
            if row['reviewed']:
                times.append((datetime.fromisoformat(row['reviewed'])-datetime.fromisoformat(row['created'])).total_seconds())
            if row['amount'] is not None:
                monthly[row['reviewed'][:7]]+=row['amount']
        approved=sum(row['decision']=='approve' for row in records)
        concluded=len(times)
        return {'requests':len(records),'approved':approved,'reviewed':concluded,
                'approval_rate':approved/concluded if concluded else None,
                'average_processing_seconds':sum(times)/concluded if concluded else None,
                'refunded_minor':sum(monthly.values()),'states':dict(states),'reasons':dict(reasons),
                'departments':dict(departments),'monthly_minor':dict(sorted(monthly.items()))}

    @m.app.post('/api/replacements')
    def request_replacement(request: ReplacementProposal, tasks: BackgroundTasks, u=Depends(m.user)):
        if u['role'] != 'customer':
            raise HTTPException(403, 'Customer required')
        uid, oid = u['id'], request.order_id
        supplied = sorted((item.product_id,item.quantity) for item in request.items)
        with m.db() as c:
            owned = m.run(c, 'UPDATE orders SET id=id WHERE id=:oid AND uid=:uid',oid=oid,uid=uid)
            if owned.rowcount != 1:
                raise HTTPException(404, 'Order not found')
            previous = m.rows(c, 'SELECT * FROM replacement_requests WHERE uid=:uid AND request_key=:key',
                              uid=uid,key=request.idempotency_key)
            if previous:
                value = replacement_data(previous[0])
                if (value['order_id'],value['reason'],sorted((x['product_id'],x['quantity']) for x in value['lines'])) != (oid,request.reason,supplied):
                    raise HTTPException(409,'Replacement key was used with different input')
                return value
            if m.rows(c,"SELECT id FROM refund_requests WHERE order_id=:oid AND state IN "
                      "('PENDING_APPROVAL','NEEDS_INFORMATION')",oid=oid):
                raise HTTPException(409,'Resolve the open refund first')
            result = quote(m,c,uid,oid,request.items,request.reason)
            result = {'order_id':oid,'reason':request.reason,'policy':result['policy'],
                      'lines':[{'product_id':item.product_id,'quantity':item.quantity} for item in request.items]}
            rid, stamp = uuid.uuid4().hex, now().isoformat()
            version = fingerprint({'id':rid,**result})
            m.run(c,"INSERT INTO replacement_requests VALUES(:id,:uid,:oid,:key,:data,:version,'REQUESTED',:stamp,NULL)",
                  id=rid,uid=uid,oid=oid,key=request.idempotency_key,data=json.dumps(result),version=version,stamp=stamp)
            for item in request.items:
                m.run(c,'INSERT INTO replacement_items VALUES(:id,:product,:qty)',
                      id=rid,product=item.product_id,qty=item.quantity)
            enqueue(m,c,uid,rid,'replacement_requested',{**result,'replacement_id':rid,'state':'REQUESTED'})
        tasks.add_task(drain,m)
        return {**result,'id':rid,'state':'REQUESTED','version':version,'reference':None,'updated':stamp}

    @m.app.get('/api/replacements')
    def my_replacements(u=Depends(m.user)):
        with m.db() as c:
            return [replacement_data(row) for row in m.rows(c,'SELECT * FROM replacement_requests WHERE uid=:uid '
                    'ORDER BY updated DESC LIMIT 50',uid=u['id'])]

    @m.app.get('/api/admin/replacements')
    def admin_replacements(u=Depends(m.admin)):
        with m.db() as c:
            return [replacement_data(row) for row in m.rows(c,'SELECT * FROM replacement_requests '
                    'ORDER BY updated DESC LIMIT 100')]

    @m.app.post('/api/admin/replacements/{rid}')
    def fulfill_replacement(rid: str, decision: ReplacementDecision, tasks: BackgroundTasks, u=Depends(m.admin)):
        transitions = {'approve':('REQUESTED','APPROVED'),'reject':('REQUESTED','REJECTED'),
                       'ship':('APPROVED','SHIPPED'),'deliver':('SHIPPED','DELIVERED')}
        before, after = transitions[decision.action]
        with m.db() as c:
            order = m.run(c,'SELECT order_id FROM replacement_requests WHERE id=:id',id=rid).scalar_one_or_none()
            if order is None:
                raise HTTPException(404,'Replacement request not found')
            lock_order(m,c,order)
            row = m.rows(c,'SELECT * FROM replacement_requests WHERE id=:id',id=rid)[0]
            if row['version'] != decision.version:
                raise HTTPException(409,'Replacement request version changed')
            if row['state']==after:
                return replacement_data(row)
            if row['state']!=before:
                raise HTTPException(409,'Invalid replacement transition')
            reference = row['reference']
            if after=='APPROVED':
                for line in sorted(json.loads(row['details'])['lines'],key=lambda x:x['product_id']):
                    count = m.run(c,'UPDATE products SET stock=stock-:qty WHERE id=:product AND stock>=:qty',
                                  qty=line['quantity'],product=line['product_id']).rowcount
                    if count!=1:
                        raise HTTPException(409,'Replacement stock unavailable')
            if after=='SHIPPED':
                reference = 'demo_ship_'+uuid.uuid4().hex
            stamp = now().isoformat()
            m.run(c,'UPDATE replacement_requests SET state=:state,updated=:stamp,reference=:reference WHERE id=:id',
                  state=after,stamp=stamp,reference=reference,id=rid)
            m.run(c,'INSERT INTO replacement_events VALUES(:id,:state,:reviewer,:stamp)',
                  id=rid,state=after,reviewer=u['id'],stamp=stamp)
            result=replacement_data(m.rows(c,'SELECT * FROM replacement_requests WHERE id=:id',id=rid)[0])
            enqueue(m,c,row['uid'],rid,'replacement_'+after.lower(),{**result,'replacement_id':rid})
        tasks.add_task(drain,m)
        return result
