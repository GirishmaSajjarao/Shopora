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


PROVIDERS = {
    'gemini': ('GEMINI_API_KEY', 'GEMINI_MODEL', 'gemini-3.5-flash-lite'),
    'groq': ('GROQ_API_KEY', 'GROQ_MODEL', 'openai/gpt-oss-20b'),
}


def provider_name():
    return os.getenv('SHOPORA_AI_PROVIDER', 'gemini').strip().lower()


def model_name():
    _, variable, default = PROVIDERS[provider_name()]
    return os.getenv(variable, default)


def generate(prompt, *, messages=None, tools=None, deadline=None):
    global _next, _budget_day, _daily_requests
    provider = provider_name()
    if provider not in PROVIDERS:
        raise HTTPException(500, 'Invalid AI provider configuration')
    label = 'Groq' if provider == 'groq' else 'Gemini'
    key = os.getenv(PROVIDERS[provider][0], '')
    model = model_name()
    if not key:
        raise HTTPException(503, f'{label} API key missing')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)?', model):
        raise HTTPException(500, 'Invalid model configuration')
    try:
        delay = float(os.getenv('GEMINI_INTERVAL_SECONDS', '8'))
        daily_budget = int(os.getenv('GEMINI_DAILY_REQUEST_BUDGET', '0'))
        if not 0 < delay <= 3600 or daily_budget < 0:
            raise ValueError
    except ValueError:
        raise HTTPException(500, 'Invalid Gemini pacing or budget configuration') from None
    if provider == 'groq':
        url = 'https://api.groq.com/openai/v1/chat/completions'
        payload = {'model': model, 'messages': [{'role': 'user', 'content': prompt}],
                   'max_completion_tokens': 2048}
        if tools:
            payload.update(messages=messages,tools=tools,tool_choice='auto',max_completion_tokens=850)
        headers = {'Authorization': f'Bearer {key}', 'User-Agent': 'Shopora/1.0',
                   'Accept': 'application/json'}
    else:
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
        payload = {'contents': [{'parts': [{'text': prompt}]}]}
        if tools:
            contents = []
            for message in messages:
                role = message['role']
                if role=='system':
                    payload['systemInstruction']={'parts':[{'text':message['content']}]}
                elif role=='tool':
                    contents.append({'role':'user','parts':[{'functionResponse':{'name':message['name'],
                                    'response':{'result':json.loads(message['content'])}}}]})
                elif message.get('tool_calls'):
                    parts=[{'functionCall':{'name':item['function']['name'],
                                            'args':json.loads(item['function']['arguments'])}}
                           for item in message['tool_calls']]
                    if message.get('_gemini_parts'):
                        parts=message['_gemini_parts']
                    contents.append({'role':'model','parts':parts})
                else:
                    contents.append({'role':'model' if role=='assistant' else 'user',
                                     'parts':[{'text':message.get('content','')}]})
            payload['contents']=contents
            payload['tools']=[{'functionDeclarations':[{'name':x['function']['name'],'description':x['function']['description'],
                                'parametersJsonSchema':x['function']['parameters']} for x in tools]}]
            payload['generationConfig']={'maxOutputTokens':850}
        headers = {'x-goog-api-key': key}
    headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers)
    remaining = (lambda: max(0.0,deadline-time.monotonic())) if deadline is not None else (lambda: 60.0)
    if not _lock.acquire(timeout=min(12,remaining()) if tools else 60):
        raise HTTPException(429,'AI provider is busy')
    try:
        for attempt in range(1 if tools else 3):
            today = datetime.now(timezone.utc).date()
            if _budget_day != today:
                _budget_day, _daily_requests = today, 0
            if daily_budget and _daily_requests >= daily_budget:
                raise HTTPException(429, 'Configured Gemini daily request budget exhausted')
            pause=max(0,_next-time.monotonic())
            if tools and pause>=min(12,remaining()):
                raise HTTPException(429,'AI provider is temporarily paced')
            time.sleep(pause)
            _daily_requests += 1
            _next=time.monotonic()+delay
            _usage['requests']+=1
            try:
                with urllib.request.urlopen(req,timeout=max(.05,min(15,remaining())) if tools else 40) as r:data=json.load(r)
                if provider == 'groq':
                    _usage['tokens'] += int(data.get('usage', {}).get('total_tokens', 0))
                    message=data['choices'][0]['message']
                    if tools:
                        return {'role':'assistant','content':message.get('content') or '',
                                'tool_calls':message.get('tool_calls') or [],
                                'tokens':int(data.get('usage',{}).get('total_tokens',0))}
                    answer = message['content']
                else:
                    _usage['tokens'] += int(data.get('usageMetadata', {}).get('totalTokenCount', 0))
                    parts = data['candidates'][0]['content']['parts']
                    answer = ''.join(p.get('text', '') for p in parts if not p.get('thought'))
                    if tools:
                        calls=[{'id':f'gemini-{i}','type':'function','function':{'name':part['functionCall']['name'],
                                'arguments':json.dumps(part['functionCall'].get('args',{}))}}
                               for i,part in enumerate(parts) if 'functionCall' in part]
                        return {'role':'assistant','content':answer,'tool_calls':calls,'_gemini_parts':parts,
                                'tokens':int(data.get('usageMetadata',{}).get('totalTokenCount',0))}
                if not isinstance(answer, str) or not answer.strip():
                    raise ValueError('Empty response')
                return answer
            except urllib.error.HTTPError as e:
                _usage['errors']+=1
                code=e.code
                try:
                    provider_error=json.loads(e.read()).get('error',{})
                    status=provider_error.get('status') or provider_error.get('code','').upper()
                    message=str(provider_error.get('message','')).casefold()
                    if not re.fullmatch('[A-Z_]{1,64}',status):status=''
                except Exception:
                    status = message = ''
                detail=f'{label} HTTP {code} {status}'.strip()
                if code == 400 and status == 'FAILED_PRECONDITION':
                    if 'location is not supported' in message or 'free tier is not available in your country' in message:
                        detail += ': Google rejected the server location for Gemini API access'
                    elif 'billing' in message:
                        detail += ': Google requires billing for this request'
                if code==429: # Stop batch rather than burn quota on unknown daily/token limits.
                    wait = max(delay, retry_after(e.headers, 60))
                    _next=max(_next,time.monotonic()+wait)
                    raise HTTPException(429,detail)
                if code not in (500,502,503,504) or tools or attempt==2:raise HTTPException(502,detail)
                _next=max(_next,time.monotonic()+2**(attempt+1)+random.uniform(0, 1))
            except (OSError,KeyError,IndexError,ValueError,TypeError) as e:
                _usage['errors']+=1
                if tools or attempt==2:raise HTTPException(502,f'{label} transport/response error: {type(e).__name__}')
                _next=max(_next,time.monotonic()+2**(attempt+1)+random.uniform(0, 1))
    finally:
        _lock.release()
