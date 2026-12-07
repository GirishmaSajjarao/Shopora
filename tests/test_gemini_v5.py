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
