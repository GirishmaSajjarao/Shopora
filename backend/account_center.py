"""Private account settings and customer service records."""
import io
import json
import uuid

from fastapi import Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from reportlab.pdfgen import canvas
from starlette.concurrency import run_in_threadpool

from commerce_v2 import now
from returns_v21 import MAX_BYTES, normalize_image


class PersonalInfo(BaseModel):
    name: str = Field(max_length=100)
    mobile: str = Field(default='',max_length=24,pattern=r'^(?:[+0-9][0-9 ()-]*)?$')


class Address(BaseModel):
    label: str = Field(pattern=r'^(Home|Work|Other)$')
    line: str = Field(min_length=5,max_length=300)
    city: str = Field(min_length=2,max_length=70)
    postal: str = Field(min_length=3,max_length=16,pattern=r'^[A-Za-z0-9 -]+$')
    default: bool = False


class Preferences(BaseModel):
    history: bool = False
    personalization: bool = False
    marketing: bool = False
    product_alerts: bool = True
    theme: str = Field(default='system',pattern=r'^(system|light|dark)$')


class Ticket(BaseModel):
    subject: str = Field(min_length=3,max_length=100)
    description: str = Field(min_length=10,max_length=1500)


class TicketUpdate(BaseModel):
    status: str = Field(pattern=r'^(open|in_progress|resolved)$')
    reply: str = Field(default='',max_length=1500)


class Anonymize(BaseModel):
    confirmation: str = Field(pattern=r'^ANONYMIZE REQUESTED ACCOUNT$')


class Removal(BaseModel):
    confirmation: str = Field(pattern=r'^DELETE MY ACCOUNT$')


def install(m):
    binary='BYTEA' if m.POSTGRES else 'BLOB'
    with m.db() as c:
        m.run(c,f"""CREATE TABLE IF NOT EXISTS customer_profiles(
              uid INTEGER PRIMARY KEY REFERENCES users(id), name TEXT NOT NULL DEFAULT '',
              mobile TEXT NOT NULL DEFAULT '', created TEXT, avatar {binary})""")
        m.run(c,'CREATE TABLE IF NOT EXISTS avatar_storage_guard(id INTEGER PRIMARY KEY)')
        m.run(c,'INSERT INTO avatar_storage_guard VALUES(1) ON CONFLICT(id) DO NOTHING')
        m.run(c,"""CREATE TABLE IF NOT EXISTS customer_addresses(
              id TEXT PRIMARY KEY, uid INTEGER NOT NULL REFERENCES users(id), data TEXT NOT NULL, is_default INTEGER NOT NULL)""")
        m.run(c,"CREATE UNIQUE INDEX IF NOT EXISTS account_default_address ON customer_addresses(uid) WHERE is_default=1")
        m.run(c,"CREATE TABLE IF NOT EXISTS customer_preferences(uid INTEGER PRIMARY KEY REFERENCES users(id),data TEXT NOT NULL)")
        m.run(c,"""CREATE TABLE IF NOT EXISTS customer_viewed(
              uid INTEGER NOT NULL REFERENCES users(id),pid INTEGER NOT NULL REFERENCES products(id),stamp TEXT NOT NULL,
              PRIMARY KEY(uid,pid))""")
        m.run(c,"""CREATE TABLE IF NOT EXISTS account_tickets(
              id TEXT PRIMARY KEY,uid INTEGER NOT NULL REFERENCES users(id),subject TEXT NOT NULL,
              description TEXT NOT NULL,status TEXT NOT NULL,reply TEXT NOT NULL,created TEXT NOT NULL)""")
        m.run(c,"""CREATE TABLE IF NOT EXISTS order_tracking(
              order_id INTEGER NOT NULL REFERENCES orders(id),status TEXT NOT NULL,stamp TEXT NOT NULL,
              PRIMARY KEY(order_id,status))""")
        m.run(c,"""CREATE TABLE IF NOT EXISTS account_removal(
              uid INTEGER PRIMARY KEY REFERENCES users(id),created TEXT NOT NULL,status TEXT NOT NULL)""")

    def customer(u=Depends(m.user)):
        if u['role']!='customer':
            raise HTTPException(403,'Customer account required')
        return u

    def settings(c,uid):
        row=m.run(c,'SELECT data FROM customer_preferences WHERE uid=:uid',uid=uid).scalar_one_or_none()
        return Preferences.model_validate_json(row).model_dump() if row else Preferences().model_dump()

    def profile(c,u):
        row=m.rows(c,'SELECT name,mobile,created,CASE WHEN avatar IS NULL THEN 0 ELSE 1 END AS avatar '
                   'FROM customer_profiles WHERE uid=:uid',uid=u['id'])
        return {**{key:u[key] for key in ('id','email','role')},**(row[0] if row else {'name':'','mobile':'','created':None,'avatar':0}),
                'verified':True,'preferences':settings(c,u['id'])}

    @m.app.get('/api/account')
    def my_account(u=Depends(customer)):
        with m.db() as c:
            return profile(c,u)

    @m.app.put('/api/account')
    def update_account(data:PersonalInfo,u=Depends(customer)):
        with m.db() as c:
            m.run(c,"INSERT INTO customer_profiles(uid,name,mobile) VALUES(:uid,:name,:mobile) "
                  "ON CONFLICT(uid) DO UPDATE SET name=excluded.name,mobile=excluded.mobile",
                  uid=u['id'],name=data.name.strip(),mobile=data.mobile.strip())
            return profile(c,u)

    @m.app.put('/api/account/avatar')
    async def upload_avatar(request:Request,u=Depends(customer)):
        if request.headers.get('content-type') not in ('image/png','image/jpeg','image/webp'):
            raise HTTPException(415,'Upload JPEG, PNG or WebP')
        data=bytearray()
        async for chunk in request.stream():
            if len(data)+len(chunk)>MAX_BYTES:
                raise HTTPException(413,'Profile image exceeds 1 MiB')
            data.extend(chunk)
        picture=await run_in_threadpool(normalize_image,data)
        # Smaller profile avatars protect the shared free database budget.
        if len(picture)>200_000:
            raise HTTPException(413,'Choose a smaller profile portrait')
        with m.db() as c:
            m.run(c,'UPDATE avatar_storage_guard SET id=id WHERE id=1')
            storage=m.run(c,'SELECT coalesce(sum(length(avatar)),0) FROM customer_profiles WHERE uid!=:uid',
                          uid=u['id']).scalar_one()
            if storage+len(picture)>12*1024*1024:
                raise HTTPException(503,'Profile photo storage is full')
            m.run(c,"INSERT INTO customer_profiles(uid,avatar) VALUES(:uid,:avatar) "
                  "ON CONFLICT(uid) DO UPDATE SET avatar=excluded.avatar",uid=u['id'],avatar=picture)
        return {'saved':True}

    @m.app.get('/api/account/avatar')
    def download_avatar(u=Depends(customer)):
        with m.db() as c:
            image=m.run(c,'SELECT avatar FROM customer_profiles WHERE uid=:uid',uid=u['id']).scalar_one_or_none()
        if image is None:
            raise HTTPException(404,'Profile image not set')
        return Response(bytes(image),media_type='image/jpeg',headers={'Cache-Control':'private, no-store',
                        'X-Content-Type-Options':'nosniff'})

    @m.app.get('/api/account/addresses')
    def addresses(u=Depends(customer)):
        with m.db() as c:
            return [{'id':row['id'],'default':bool(row['is_default']),**json.loads(row['data'])}
                    for row in m.rows(c,'SELECT * FROM customer_addresses WHERE uid=:uid ORDER BY is_default DESC,id',uid=u['id'])]

    def save_address(data,key,uid,update):
        fields=data.model_dump(exclude={'default'})
        if any(not fields[field].strip() for field in ('line','city','postal')):
            raise HTTPException(422,'Address fields cannot be blank')
        with m.db() as c:
            m.run(c,'UPDATE users SET id=id WHERE id=:uid',uid=uid)
            saved=m.rows(c,'SELECT id,is_default FROM customer_addresses WHERE uid=:uid',uid=uid)
            prior=next((row for row in saved if row['id']==key),None)
            if update and not prior:
                raise HTTPException(404,'Address not found')
            if not update and len(saved)>=12:
                raise HTTPException(409,'Address limit reached')
            default=int(data.default or not saved or bool(prior and prior['is_default']))
            if default:
                m.run(c,'UPDATE customer_addresses SET is_default=0 WHERE uid=:uid',uid=uid)
            m.run(c,"INSERT INTO customer_addresses VALUES(:id,:uid,:data,:default) "
                  "ON CONFLICT(id) DO UPDATE SET data=excluded.data,is_default=excluded.is_default",
                  id=key,uid=uid,data=json.dumps(fields),default=default)
        return {'id':key,**fields,'default':bool(default)}

    @m.app.post('/api/account/addresses')
    def create_address(data:Address,u=Depends(customer)):
        return save_address(data,uuid.uuid4().hex,u['id'],False)

    @m.app.put('/api/account/addresses/{key}')
    def edit_address(key:str,data:Address,u=Depends(customer)):
        return save_address(data,key,u['id'],True)

    @m.app.delete('/api/account/addresses/{key}')
    def remove_address(key:str,u=Depends(customer)):
        with m.db() as c:
            m.run(c,'UPDATE users SET id=id WHERE id=:uid',uid=u['id'])
            removed=m.run(c,'DELETE FROM customer_addresses WHERE uid=:uid AND id=:id RETURNING is_default',
                          uid=u['id'],id=key).scalar_one_or_none()
            if removed is None:
                raise HTTPException(404,'Address not found')
            if removed:
                m.run(c,'UPDATE customer_addresses SET is_default=1 WHERE uid=:uid AND id='
                      '(SELECT min(id) FROM customer_addresses WHERE uid=:uid)',uid=u['id'])
        return {'removed':True}

    @m.app.put('/api/account/preferences')
    def preferences(data:Preferences,u=Depends(customer)):
        with m.db() as c:
            m.run(c,'UPDATE users SET id=id WHERE id=:uid',uid=u['id'])
            m.run(c,'INSERT INTO customer_preferences VALUES(:uid,:data) ON CONFLICT(uid) DO UPDATE SET data=excluded.data',
                  uid=u['id'],data=data.model_dump_json())
            if not data.product_alerts:
                m.run(c,'DELETE FROM product_alerts WHERE uid=:uid',uid=u['id'])
            if not data.history:
                m.run(c,'DELETE FROM customer_viewed WHERE uid=:uid',uid=u['id'])
        return data

    @m.app.get('/api/account/recommendations')
    def recommendations(u=Depends(customer)):
        with m.db() as c:
            if not settings(c,u['id'])['personalization']:
                return []
            return m.rows(c,'SELECT * FROM products WHERE stock>0 AND category IN '
                          '(SELECT p.category FROM customer_viewed v JOIN products p ON p.id=v.pid WHERE v.uid=:uid) '
                          'AND id NOT IN (SELECT pid FROM customer_viewed WHERE uid=:uid) ORDER BY id LIMIT 4',uid=u['id'])

    @m.app.get('/api/account/viewed')
    def viewed(u=Depends(customer)):
        with m.db() as c:
            return m.rows(c,'SELECT p.* FROM customer_viewed v JOIN products p ON p.id=v.pid '
                          'WHERE v.uid=:uid ORDER BY v.stamp DESC,p.id LIMIT 12',uid=u['id'])

    @m.app.post('/api/account/viewed/{pid}')
    def view_product(pid:int,u=Depends(customer)):
        with m.db() as c:
            m.run(c,'UPDATE users SET id=id WHERE id=:uid',uid=u['id'])
            if not settings(c,u['id'])['history']:
                return {'saved':False}
            m.run(c,'INSERT INTO customer_viewed SELECT :uid,id,:stamp FROM products WHERE id=:pid '
                  'ON CONFLICT(uid,pid) DO UPDATE SET stamp=excluded.stamp',uid=u['id'],pid=pid,stamp=now().isoformat())
            m.run(c,'DELETE FROM customer_viewed WHERE uid=:uid AND pid NOT IN '
                  '(SELECT pid FROM customer_viewed WHERE uid=:uid ORDER BY stamp DESC,pid LIMIT 12)',uid=u['id'])
        return {'saved':True}

    @m.app.delete('/api/account/viewed')
    def clear_viewed(u=Depends(customer)):
        with m.db() as c:
            m.run(c,'UPDATE users SET id=id WHERE id=:uid',uid=u['id'])
            m.run(c,'DELETE FROM customer_viewed WHERE uid=:uid',uid=u['id'])
        return {'cleared':True}

    @m.app.get('/api/account/orders/{oid}/tracking')
    def tracking(oid:int,u=Depends(customer)):
        with m.db() as c:
            orders=m.rows(c,'SELECT id,status,created FROM orders WHERE id=:id AND uid=:uid',id=oid,uid=u['id'])
            if not orders:
                raise HTTPException(404,'Order not found')
            return {**orders[0],'events':m.rows(c,'SELECT status,stamp FROM order_tracking WHERE order_id=:id '
                                                'ORDER BY stamp',id=oid)}

    @m.app.get('/api/account/orders/{oid}/receipt')
    def order_receipt(oid:int,u=Depends(customer)):
        with m.db() as c:
            records=m.rows(c,'SELECT o.id,o.status,p.id AS payment,p.captured,p.refunded,p.currency FROM orders o '
                           'JOIN payments p ON p.order_id=o.id WHERE o.id=:oid AND o.uid=:uid',oid=oid,uid=u['id'])
        if not records:
            raise HTTPException(404,'Receipt not found')
        order=records[0]
        page=io.BytesIO()
        pdf=canvas.Canvas(page)
        pdf.setTitle(f'Shopora simulated receipt {oid}')
        pdf.setFont('Helvetica-Bold',20)
        pdf.drawString(48,790,'Shopora simulated payment receipt')
        pdf.setFont('Helvetica',11)
        lines=[f'Order #{oid}',f"Payment {order['payment']}",f"Order status {order['status']}"]
        for key in ('captured','refunded'):
            amount=order[key]
            lines.append(f"{key.title()} {order['currency']} {amount//100:,}.{amount%100:02d}")
        lines.append('Demonstration only. No real payment or refund was processed.')
        for index,line in enumerate(lines):
            pdf.drawString(48,755-index*22,line)
        pdf.save()
        return Response(page.getvalue(),media_type='application/pdf',headers={'Cache-Control':'private, no-store',
                        'Content-Disposition':f'attachment; filename="shopora-receipt-{oid}.pdf"'})

    @m.app.get('/api/account/notifications')
    def get_notifications(u=Depends(customer)):
        with m.db() as c:
            return {'unread':m.run(c,'SELECT count(*) FROM customer_notifications WHERE uid=:uid AND read_at IS NULL',
                                   uid=u['id']).scalar_one(),
                    'items':m.rows(c,'SELECT id,title,order_id,created,read_at FROM customer_notifications '
                                    'WHERE uid=:uid ORDER BY created DESC LIMIT 60',uid=u['id'])}

    @m.app.post('/api/account/notifications/read')
    def read_all(u=Depends(customer)):
        with m.db() as c:
            m.run(c,'UPDATE customer_notifications SET read_at=:stamp WHERE uid=:uid AND read_at IS NULL',
                  stamp=now().isoformat(),uid=u['id'])
        return {'saved':True}

    @m.app.post('/api/account/notifications/{key}/read')
    def read_notification(key:str,u=Depends(customer)):
        with m.db() as c:
            if not m.run(c,'UPDATE customer_notifications SET read_at=coalesce(read_at,:stamp) WHERE uid=:uid AND id=:id',
                         stamp=now().isoformat(),uid=u['id'],id=key).rowcount:
                raise HTTPException(404,'Notification not found')
        return {'saved':True}

    @m.app.get('/api/account/tickets')
    def tickets(u=Depends(customer)):
        with m.db() as c:
            return m.rows(c,'SELECT id,subject,description,status,reply,created FROM account_tickets '
                          'WHERE uid=:uid ORDER BY created DESC LIMIT 50',uid=u['id'])

    @m.app.post('/api/account/tickets')
    def create_ticket(data:Ticket,u=Depends(customer)):
        key=uuid.uuid4().hex
        with m.db() as c:
            m.run(c,'UPDATE users SET id=id WHERE id=:uid',uid=u['id'])
            if m.run(c,"SELECT count(*) FROM account_tickets WHERE uid=:uid AND status!='resolved'",uid=u['id']).scalar_one()>=5:
                raise HTTPException(409,'Resolve an existing support ticket first')
            m.run(c,"INSERT INTO account_tickets VALUES(:id,:uid,:subject,:description,'open','',:stamp)",
                  id=key,uid=u['id'],subject=data.subject.strip(),description=data.description.strip(),stamp=now().isoformat())
        return {'id':key,'status':'open'}

    @m.app.get('/api/admin/support')
    def support(u=Depends(m.admin)):
        with m.db() as c:
            return m.rows(c,'SELECT * FROM account_tickets ORDER BY created DESC LIMIT 100')

    @m.app.put('/api/admin/support/{key}')
    def update_ticket(key:str,data:TicketUpdate,u=Depends(m.admin)):
        with m.db() as c:
            if not m.run(c,'UPDATE account_tickets SET status=:status,reply=:reply WHERE id=:id',
                         id=key,**data.model_dump()).rowcount:
                raise HTTPException(404,'Ticket not found')
        return {'status':data.status}

    @m.app.get('/api/account/export')
    def export_account(u=Depends(customer)):
        uid=u['id']
        with m.db() as c:
            out={'account':profile(c,u)}
            for label,table in [('addresses','customer_addresses'),('orders','orders'),('wishlist','wishlist'),
                                ('notifications','customer_notifications'),('support','account_tickets'),
                                ('recently_viewed','customer_viewed'),('reviews','product_reviews'),
                                ('alerts','product_alerts')]:
                out[label]=m.rows(c,f'SELECT * FROM {table} WHERE uid=:uid',uid=uid)
        return Response(json.dumps(out),media_type='application/json',headers={'Cache-Control':'private, no-store',
                        'Content-Disposition':'attachment; filename="shopora-account.json"'})

    @m.app.post('/api/account/removal')
    def removal(data:Removal,u=Depends(customer)):
        with m.db() as c:
            m.run(c,"INSERT INTO account_removal VALUES(:uid,:stamp,'requested') ON CONFLICT(uid) DO NOTHING",
                  uid=u['id'],stamp=now().isoformat())
        return {'status':'requested'}


    @m.app.post('/api/admin/customers/{uid}/anonymize')
    def anonymize(uid:int,data:Anonymize,u=Depends(m.admin)):
        from account_security import record,revoke
        with m.db() as c:
            if not m.run(c,"UPDATE users SET id=id WHERE id=:uid AND role='customer'",uid=uid).rowcount:
                raise HTTPException(404,'Customer not found')
            if not m.run(c,"UPDATE account_removal SET status='completed' WHERE uid=:uid AND status='requested'",
                         uid=uid).rowcount:
                raise HTTPException(409,'Customer consent request is required')
            email=m.run(c,'SELECT email FROM users WHERE id=:uid',uid=uid).scalar_one()
            m.run(c,'DELETE FROM email_codes WHERE email=:email',email=email)
            for table in ('customer_profiles','customer_addresses','customer_preferences','customer_viewed','product_alerts',
                          'account_challenges','wishlist','wishlist_prices','cart'):
                m.run(c,f'DELETE FROM {table} WHERE uid=:uid',uid=uid)
            m.run(c,"UPDATE orders SET address='[removed]' WHERE uid=:uid",uid=uid)
            m.run(c,"UPDATE account_tickets SET description='[removed]',subject='[removed]',reply='' WHERE uid=:uid",uid=uid)
            m.run(c,"UPDATE product_reviews SET body='[removed]',state='rejected' WHERE uid=:uid",uid=uid)
            m.run(c,'UPDATE users SET email=:email,password=:password,verified=0 WHERE id=:uid',
                  email=f'removed-{uuid.uuid4().hex}@example.invalid',password=m.password(uuid.uuid4().hex),uid=uid)
            revoke(m,c,uid)
            record(m,c,uid,'Account anonymized')
        return {'status':'completed'}
