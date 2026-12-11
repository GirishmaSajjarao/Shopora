"""Order-local return eligibility and transactional demo refunds."""
from datetime import datetime, timezone
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field

POLICY = ('Only delivered orders are eligible for a return. An administrator must approve '
          'the request before a full simulated refund. An order can be refunded once.')


class ReturnInput(BaseModel):
    reason: Literal['Damaged', 'Wrong item', 'No longer needed', 'Other']
    note: str = Field(default='', max_length=500)


class Decision(BaseModel):
    action: Literal['approve', 'decline']


def install(m):
    with m.db() as c:
        m.run(c, """CREATE TABLE IF NOT EXISTS order_returns(
            order_id INTEGER PRIMARY KEY REFERENCES orders(id),
            reason TEXT NOT NULL, note TEXT NOT NULL, state TEXT NOT NULL,
            requested_at TEXT NOT NULL, resolved_at TEXT, reviewer INTEGER,
            refund_amount INTEGER NOT NULL DEFAULT 0,
            CHECK (state IN ('pending','declined','refunded')))""")

    customer_fields = 'order_id,reason,note,state,requested_at,resolved_at,refund_amount'

    @m.app.post('/api/orders/{order_id}/return')
    def request_return(order_id: int, request: ReturnInput, u=Depends(m.user)):
        if u['role'] != 'customer':
            raise HTTPException(403, 'Customer required')
        with m.db() as c:
            m.run(c,'UPDATE orders SET id=id WHERE id=:id AND uid=:uid',id=order_id,uid=u['id'])
            order = m.rows(c, 'SELECT status FROM orders WHERE id=:id AND uid=:uid', id=order_id, uid=u['id'])
            if not order:
                raise HTTPException(404, 'Order not found')
            existing = m.rows(c, f'SELECT {customer_fields} FROM order_returns WHERE order_id=:id', id=order_id)
            if existing:
                return existing[0]
            if m.rows(c,"SELECT id FROM refund_requests WHERE order_id=:id AND state IN "
                      "('PENDING_APPROVAL','NEEDS_INFORMATION','PARTIALLY_REFUNDED','REFUNDED')",id=order_id):
                raise HTTPException(409,'Open Returns and refunds to manage this order or view an existing request.')
            if m.rows(c,"SELECT order_id FROM payment_pricing WHERE order_id=:id",id=order_id) or m.rows(c,
                      "SELECT id FROM replacement_requests WHERE order_id=:id AND state!='REJECTED'",id=order_id):
                raise HTTPException(409,'Open Returns and refunds to manage this order or view an existing request.')
            if order[0]['status'] != 'Delivered':
                raise HTTPException(409, 'Only delivered orders are eligible for a return')
            m.run(c, """INSERT INTO order_returns(order_id,reason,note,state,requested_at)
                       VALUES(:id,:reason,:note,'pending',:timestamp) ON CONFLICT(order_id) DO NOTHING""",
                  id=order_id, reason=request.reason, note=request.note.strip(),
                  timestamp=datetime.now(timezone.utc).isoformat())
            return m.rows(c, f'SELECT {customer_fields} FROM order_returns WHERE order_id=:id', id=order_id)[0]

    @m.app.get('/api/admin/returns')
    def return_queue(u=Depends(m.admin)):
        with m.db() as c:
            return m.rows(c, """SELECT r.*,o.total FROM order_returns r JOIN orders o ON o.id=r.order_id
                               ORDER BY CASE WHEN r.state='pending' THEN 0 ELSE 1 END,
                               r.requested_at DESC LIMIT 100""")

    @m.app.post('/api/admin/returns/{order_id}')
    def review_return(order_id: int, decision: Decision, u=Depends(m.admin)):
        state = 'refunded' if decision.action == 'approve' else 'declined'
        with m.db() as c:
            m.run(c,'UPDATE orders SET id=id WHERE id=:id',id=order_id)
            changed = m.run(c, """UPDATE order_returns SET state=:state,reviewer=:reviewer,
                                  resolved_at=:timestamp WHERE order_id=:id AND state='pending'""",
                            state=state, reviewer=u['id'], id=order_id,
                            timestamp=datetime.now(timezone.utc).isoformat()).rowcount
            if not changed:
                existing = m.rows(c, 'SELECT * FROM order_returns WHERE order_id=:id', id=order_id)
                if not existing:
                    raise HTTPException(404, 'Return request not found')
                if existing[0]['state'] != state:
                    raise HTTPException(409, 'Return request already resolved')
                return existing[0]
            if state == 'refunded':
                amount = m.run(c, """UPDATE orders SET status='Refunded' WHERE id=:id
                                     AND status IN ('Delivered','Returned') RETURNING total""",
                               id=order_id).scalar_one_or_none()
                if amount is None:
                    raise HTTPException(409, 'Order is no longer eligible for a refund')
                payment = m.rows(c,'SELECT id,captured,refunded FROM payments WHERE order_id=:id',id=order_id)
                if payment:
                    record=payment[0]
                    if record['refunded'] or record['captured']!=amount*100:
                        raise HTTPException(409,'Payment balance changed')
                    timestamp=datetime.now(timezone.utc).isoformat()
                    m.run(c,"UPDATE payments SET refunded=captured,state='REFUNDED',updated=:stamp WHERE id=:id",
                          id=record['id'],stamp=timestamp)
                    m.run(c,'UPDATE payment_items SET returned=quantity WHERE order_id=:id',id=order_id)
                    m.run(c,"INSERT INTO payment_events VALUES(:event,:id,'REFUNDED',:amount,:stamp)",
                          event=f'legacy_refund_{order_id}',id=record['id'],amount=amount*100,stamp=timestamp)
                m.run(c, 'UPDATE order_returns SET refund_amount=:amount WHERE order_id=:id',
                      amount=amount, id=order_id)
            return m.rows(c, 'SELECT * FROM order_returns WHERE order_id=:id', id=order_id)[0]
