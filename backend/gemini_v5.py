"""Process-wide pacing and bounded provider retry. Single Uvicorn worker."""
import os, time, threading, json, urllib.request, urllib.error, re, random
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from fastapi import HTTPException
_lock=threading.Lock()
_next=0.0
_budget_day=None
_daily_requests=0
_usage={'requests':0,'tokens':0,'errors':0}

def usage():
    with _lock:return dict(_usage)

def retry_after(headers, fallback):
    value = headers.get('Retry-After') if headers else None
    if not value:
        return fallback
    try:
        return max(0, float(value))
    except ValueError:
        try:
            return max(0, parsedate_to_datetime(value).timestamp() - time.time())
        except (TypeError, ValueError, OverflowError):
            return fallback


def generate(prompt):
    global _next, _budget_day, _daily_requests
    key=os.getenv('GEMINI_API_KEY',''); model=os.getenv('GEMINI_MODEL','gemini-3.5-flash-lite')
    if not key:raise HTTPException(503,'Gemini API key missing')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+',model):raise HTTPException(500,'Invalid model configuration')
    try:
        delay = float(os.getenv('GEMINI_INTERVAL_SECONDS', '8'))
        daily_budget = int(os.getenv('GEMINI_DAILY_REQUEST_BUDGET', '0'))
        if not 0 < delay <= 3600 or daily_budget < 0:
            raise ValueError
    except ValueError:
        raise HTTPException(500, 'Invalid Gemini pacing or budget configuration') from None
    req=urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',data=json.dumps({'contents':[{'parts':[{'text':prompt}]}]}).encode(),headers={'Content-Type':'application/json','x-goog-api-key':key})
    with _lock:
        for attempt in range(3):
            today = datetime.now(timezone.utc).date()
            if _budget_day != today:
                _budget_day, _daily_requests = today, 0
            if daily_budget and _daily_requests >= daily_budget:
                raise HTTPException(429, 'Configured Gemini daily request budget exhausted')
            time.sleep(max(0,_next-time.monotonic()))
            _daily_requests += 1
            _next=time.monotonic()+delay
            _usage['requests']+=1
            try:
                with urllib.request.urlopen(req,timeout=40) as r:data=json.load(r)
                _usage['tokens']+=int(data.get('usageMetadata',{}).get('totalTokenCount',0))
                parts=data['candidates'][0]['content']['parts']
                answer=''.join(p.get('text','') for p in parts if not p.get('thought'))
                if not answer:raise ValueError('Empty response')
                return answer
            except urllib.error.HTTPError as e:
                _usage['errors']+=1
                code=e.code
                try:
                    provider_error=json.loads(e.read()).get('error',{})
                    status=provider_error.get('status','')
                    message=str(provider_error.get('message','')).casefold()
                    if not re.fullmatch('[A-Z_]{1,64}',status):status=''
                except Exception:
                    status = message = ''
                detail=f'Gemini HTTP {code} {status}'.strip()
                if code == 400 and status == 'FAILED_PRECONDITION':
                    if 'location is not supported' in message or 'free tier is not available in your country' in message:
                        detail += ': Google rejected the server location for Gemini API access'
                    elif 'billing' in message:
                        detail += ': Google requires billing for this request'
                if code==429: # Stop batch rather than burn quota on unknown daily/token limits.
                    wait = max(delay, retry_after(e.headers, 60))
                    _next=max(_next,time.monotonic()+wait)
                    raise HTTPException(429,detail)
                if code not in (500,502,503,504) or attempt==2:raise HTTPException(502,detail)
                _next=max(_next,time.monotonic()+2**(attempt+1)+random.uniform(0, 1))
            except (OSError,KeyError,IndexError,ValueError,TypeError) as e:
                _usage['errors']+=1
                if attempt==2:raise HTTPException(502,'Gemini transport/response error: '+type(e).__name__)
                _next=max(_next,time.monotonic()+2**(attempt+1)+random.uniform(0, 1))
