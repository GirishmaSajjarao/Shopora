from types import SimpleNamespace
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from evaluation_v6 import JudgeBudget, judge
from fastapi import HTTPException
import pytest
from pydantic import BaseModel

def test_judge_schema_and_budget():
    class Result(BaseModel): value:int
    model=SimpleNamespace(generate=lambda prompt:'```json\n{"value":1}\n```')
    assert judge(model,'test',Result).value==1
    budget=JudgeBudget(model)
    for _ in range(8):budget.generate('test')
    with pytest.raises(RuntimeError):budget.generate('test')

def test_provider_error_latched():
    calls=[]
    def fail(prompt):
        calls.append(prompt);raise HTTPException(429,'Gemini HTTP 429')
    budget=JudgeBudget(SimpleNamespace(generate=fail))
    for _ in range(2):
        with pytest.raises(HTTPException):budget.generate('test')
    assert len(calls)==1
