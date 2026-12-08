import sys, pathlib, io, json, urllib.error
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'backend'))
import gemini_v5 as g
from fastapi import HTTPException
import pytest

def test_pacing_and_quota(monkeypatch):
    clock=[0.]; calls=[]
    monkeypatch.setenv('GEMINI_API_KEY','test-key'); monkeypatch.setenv('GEMINI_INTERVAL_SECONDS','8')
    monkeypatch.setattr(g,'_next',0.); monkeypatch.setattr(g,'_usage',dict(requests=0,tokens=0,errors=0))
    monkeypatch.setattr(g.time,'monotonic',lambda:clock[0]); monkeypatch.setattr(g.time,'sleep',lambda t:clock.__setitem__(0,clock[0]+t))
    def request(*a,**kw):
        calls.append(clock[0])
        if len(calls)==3:raise urllib.error.HTTPError('https://example.invalid',429,'quota',{'Retry-After':'60'},io.BytesIO(b'{"error":{"status":"RESOURCE_EXHAUSTED"}}'))
        return io.BytesIO(json.dumps({'candidates':[{'content':{'parts':[{'text':'OK'}]}}],'usageMetadata':{'totalTokenCount':4}}).encode())
    monkeypatch.setattr(g.urllib.request,'urlopen',request)
    assert g.generate('test')=='OK'; assert g.generate('test')=='OK'
    with pytest.raises(HTTPException) as e:g.generate('test')
    assert e.value.status_code==429
    assert calls==[0,8,16] and g._next==76
    assert g.usage()==dict(requests=3,tokens=8,errors=1)


def test_groq_uses_the_same_budget_and_usage_tracking(monkeypatch):
    monkeypatch.setenv('SHOPORA_AI_PROVIDER', 'groq')
    monkeypatch.setenv('GROQ_API_KEY', 'synthetic-key')
    monkeypatch.setenv('GROQ_MODEL', 'openai/gpt-oss-20b')
    monkeypatch.setenv('GEMINI_DAILY_REQUEST_BUDGET', '1')
    monkeypatch.setattr(g, '_budget_day', None)
    monkeypatch.setattr(g, '_daily_requests', 0)
    monkeypatch.setattr(g, '_next', 0.)
    monkeypatch.setattr(g, '_usage', {'requests': 0, 'tokens': 0, 'errors': 0})

    def request(req, timeout):
        assert req.full_url == 'https://api.groq.com/openai/v1/chat/completions'
        assert req.get_header('Authorization') == 'Bearer synthetic-key'
        assert req.get_header('User-agent') == 'Shopora/1.0'
        assert json.loads(req.data)['model'] == 'openai/gpt-oss-20b'
        return io.BytesIO(b'{"choices":[{"message":{"content":"OK"}}],"usage":{"total_tokens":12}}')

    monkeypatch.setattr(g.urllib.request, 'urlopen', request)
    assert g.generate('test') == 'OK'
    with pytest.raises(HTTPException) as error:
        g.generate('test again')
    assert error.value.status_code == 429
    assert g.usage() == {'requests': 1, 'tokens': 12, 'errors': 0}
