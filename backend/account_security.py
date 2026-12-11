"""Account credential changes, revocable sign-ins and verified recovery."""
import hashlib
import hmac
import re
import secrets
import time
from typing import Literal

from fastapi import BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from commerce_v2 import now


class CurrentPassword(BaseModel):
    current_password: str = Field(min_length=8,max_length=128)


class PasswordChange(CurrentPassword):
    password: str = Field(min_length=12,max_length=128)


class EmailChange(CurrentPassword):
    email: str = Field(max_length=254)


class RecoveryRequest(BaseModel):
    email: str = Field(max_length=254)


class RecoveryComplete(RecoveryRequest):
    code: str = Field(pattern=r'^[A-Za-z0-9_-]{32,64}$')
    password: str = Field(min_length=12,max_length=128)


class EmailVerify(BaseModel):
    code: str = Field(pattern=r'^[A-Za-z0-9_-]{32,64}$')


def lookup_email(value):
    value=value.strip().lower()
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',value):
        raise HTTPException(422,'Enter a valid email')
    return value


def record(m,c,uid,event):
    m.run(c,'INSERT INTO account_security_events VALUES(:id,:uid,:event,:stamp)',
          id=secrets.token_hex(16),uid=uid,event=event,stamp=now().isoformat())


def revoke(m,c,uid,keep=None):
    m.run(c,'DELETE FROM account_sessions WHERE uid=:uid AND (CAST(:keep AS TEXT) IS NULL OR id!=:keep)',uid=uid,keep=keep)
    m.run(c,'INSERT INTO account_revocations VALUES(:uid) ON CONFLICT(uid) DO NOTHING',uid=uid)


def install(m):
    with m.db() as c:
        m.run(c,"""CREATE TABLE IF NOT EXISTS account_sessions(
              id TEXT PRIMARY KEY,uid INTEGER NOT NULL REFERENCES users(id),created TEXT NOT NULL,expires BIGINT NOT NULL)""")
        m.run(c,"""CREATE TABLE IF NOT EXISTS account_suspensions(
              uid INTEGER PRIMARY KEY REFERENCES users(id),reviewer INTEGER NOT NULL REFERENCES users(id),
              created TEXT NOT NULL)""")
        m.run(c,"""CREATE TABLE IF NOT EXISTS account_admin_actions(
              id TEXT PRIMARY KEY,uid INTEGER NOT NULL REFERENCES users(id),reviewer INTEGER NOT NULL REFERENCES users(id),
              action TEXT NOT NULL,reason TEXT NOT NULL,created TEXT NOT NULL,
              previous_state TEXT NOT NULL,updated_state TEXT NOT NULL)""")
        m.run(c,'CREATE INDEX IF NOT EXISTS account_session_owner ON account_sessions(uid,expires)')
        m.run(c,'CREATE TABLE IF NOT EXISTS account_revocations(uid INTEGER PRIMARY KEY REFERENCES users(id))')
        m.run(c,"""CREATE TABLE IF NOT EXISTS account_security_events(
              id TEXT PRIMARY KEY,uid INTEGER NOT NULL REFERENCES users(id),event TEXT NOT NULL,created TEXT NOT NULL)""")
        m.run(c,"""CREATE TABLE IF NOT EXISTS account_challenges(
              uid INTEGER NOT NULL REFERENCES users(id),kind TEXT NOT NULL,target TEXT NOT NULL,digest TEXT NOT NULL,
              expires BIGINT NOT NULL,created BIGINT NOT NULL, PRIMARY KEY(uid,kind))""")

    def password_checked(c,uid,provided):
        m.run(c,'UPDATE users SET id=id WHERE id=:uid',uid=uid)
        stored=m.run(c,'SELECT password FROM users WHERE id=:uid',uid=uid).scalar_one()
        if not hmac.compare_digest(stored,m.password(provided,stored.split(':')[0])):
            raise HTTPException(403,'Current password is incorrect')

    def digest(kind,code):
        return hmac.new(m.SECRET.encode(),(kind+':'+code).encode(),hashlib.sha256).hexdigest()

    def challenge(c,uid,kind,target):
        timestamp=int(time.time())
        recent=m.run(c,'SELECT created FROM account_challenges WHERE uid=:uid AND kind=:kind',
                     uid=uid,kind=kind).scalar_one_or_none()
        if recent and recent>timestamp-60:
            return None
        code=secrets.token_urlsafe(32)
        m.run(c,'INSERT INTO account_challenges VALUES(:uid,:kind,:target,:digest,:expires,:created) '
              'ON CONFLICT(uid,kind) DO UPDATE SET target=excluded.target,digest=excluded.digest,'
              'expires=excluded.expires,created=excluded.created',uid=uid,kind=kind,target=target,
              digest=digest(kind,code),expires=timestamp+900,created=timestamp)
        return code

    def send_challenge(target,kind,code):
        if m.EMAIL_PROVIDER!='brevo' or not m.os.getenv('BREVO_API_KEY'):
            return
        from commerce_notices import send_transactional
        title='Password recovery' if kind=='reset' else 'Confirm your new email'
        try:
            m.reserve_otp_delivery()
            send_transactional(target,{'subject':'Shopora | '+title,
                'textContent':f'{title}. Enter this code in Shopora within 15 minutes: {code}. '
                              'Ignore this email if you did not request it.'})
        except (OSError,HTTPException):
            return

    @m.app.get('/api/account/security')
    def security(u=Depends(m.user)):
        with m.db() as c:
            return {'sessions':[dict(row,current=row['id']==u.get('_sid')) for row in m.rows(c,
                    'SELECT id,created,expires FROM account_sessions WHERE uid=:uid AND expires>:now ORDER BY created DESC LIMIT 20',
                    uid=u['id'],now=int(time.time()))],
                    'events':m.rows(c,'SELECT event,created FROM account_security_events WHERE uid=:uid '
                                    'ORDER BY created DESC LIMIT 20',uid=u['id'])}

    @m.app.post('/api/account/security/logout')
    def logout(u=Depends(m.user)):
        with m.db() as c:
            sid=u.get('_sid')
            if sid:
                m.run(c,'DELETE FROM account_sessions WHERE id=:sid AND uid=:uid',sid=sid,uid=u['id'])
            else:
                m.run(c,'INSERT INTO account_revocations VALUES(:uid) ON CONFLICT(uid) DO NOTHING',uid=u['id'])
            record(m,c,u['id'],'Signed out')
        return {'signed_out':True}

    @m.app.post('/api/account/security/revoke-others')
    def revoke_others(u=Depends(m.user)):
        with m.db() as c:
            revoke(m,c,u['id'],u.get('_sid'))
            record(m,c,u['id'],'Other sessions revoked')
        return {'revoked':True}

    @m.app.post('/api/account/security/password')
    def change_password(data:PasswordChange,request:Request,u=Depends(m.user)):
        m.count_login_attempt(('change-password',u['id']))
        with m.db() as c:
            password_checked(c,u['id'],data.current_password)
            m.run(c,'UPDATE users SET password=:value WHERE id=:uid',value=m.password(data.password),uid=u['id'])
            m.run(c,'DELETE FROM account_challenges WHERE uid=:uid',uid=u['id'])
            revoke(m,c,u['id'])
            record(m,c,u['id'],'Password changed')
        return {'changed':True}

    @m.app.post('/api/account/security/recovery')
    def recover(data:RecoveryRequest,tasks:BackgroundTasks,request:Request):
        email=lookup_email(data.email)
        m.count_login_attempt(('recover-ip',request.client.host if request.client else ''))
        m.count_login_attempt(('recover-email',email))
        with m.db() as c:
            uid=m.run(c,"SELECT id FROM users WHERE email=:email AND verified=1 AND role='customer'",email=email).scalar_one_or_none()
            if uid is not None:
                m.run(c,'UPDATE users SET id=id WHERE id=:uid',uid=uid)
                code=challenge(c,uid,'reset',email)
                if code:
                    tasks.add_task(send_challenge,email,'reset',code)
        return {'accepted':True}

    @m.app.post('/api/account/security/reset')
    def reset(data:RecoveryComplete,request:Request):
        email=lookup_email(data.email)
        m.count_login_attempt(('reset-ip',request.client.host if request.client else ''))
        m.count_login_attempt(('reset-email',email))
        with m.db() as c:
            uid=m.run(c,"SELECT id FROM users WHERE email=:email AND verified=1 AND role='customer'",email=email).scalar_one_or_none()
            if uid is not None:
                m.run(c,'UPDATE users SET id=id WHERE id=:uid',uid=uid)
            match=m.run(c,"DELETE FROM account_challenges WHERE uid=:uid AND target=:target AND kind='reset' "
                        "AND digest=:digest AND expires>:now RETURNING uid",uid=uid,target=email,
                        digest=digest('reset',data.code),now=int(time.time())).scalar_one_or_none()
            if match is None:
                raise HTTPException(400,'Invalid or expired recovery code')
            m.run(c,'UPDATE users SET password=:value WHERE id=:uid',uid=uid,value=m.password(data.password))
            revoke(m,c,uid)
            record(m,c,uid,'Password reset')
        return {'changed':True}

    @m.app.post('/api/account/security/email')
    def change_email(data:EmailChange,tasks:BackgroundTasks,u=Depends(m.user)):
        if u['role']!='customer':
            raise HTTPException(403,'Customer account required')
        m.count_login_attempt(('change-email',u['id']))
        email=lookup_email(data.email)
        with m.db() as c:
            password_checked(c,u['id'],data.current_password)
            if not m.rows(c,'SELECT id FROM users WHERE email=:email',email=email):
                code=challenge(c,u['id'],'email',email)
                if code:
                    tasks.add_task(send_challenge,email,'email',code)
        return {'accepted':True}

    @m.app.post('/api/account/security/email/verify')
    def verify_email(data:EmailVerify,u=Depends(m.user)):
        m.count_login_attempt(('verify-new-email',u['id']))
        from sqlalchemy.exc import IntegrityError
        try:
            with m.db() as c:
                m.run(c,'UPDATE users SET id=id WHERE id=:uid',uid=u['id'])
                email=m.run(c,"DELETE FROM account_challenges WHERE uid=:uid AND kind='email' AND digest=:digest "
                            "AND expires>:now RETURNING target",uid=u['id'],digest=digest('email',data.code),
                            now=int(time.time())).scalar_one_or_none()
                if not email:
                    raise HTTPException(400,'Invalid or expired confirmation code')
                m.run(c,'UPDATE users SET email=:email WHERE id=:uid',uid=u['id'],email=email)
                m.run(c,'DELETE FROM account_challenges WHERE uid=:uid',uid=u['id'])
                revoke(m,c,u['id'])
                record(m,c,u['id'],'Verified email changed')
        except IntegrityError:
            raise HTTPException(409,'The new address is unavailable') from None
        return {'changed':True}
