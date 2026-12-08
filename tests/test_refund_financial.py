import json
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'backend'))
from commerce_v2 import refundable_amount

CASES=json.loads(Path(__file__).with_name('refund_financial_cases.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('case',CASES,ids=[case['id'] for case in CASES])
def test_refundable_minor_unit_boundaries(case):
    values={key:case[key] for key in ('unit_minor','purchased','returned','requested')}
    if case['expected_minor'] is None:
        with pytest.raises(HTTPException) as error:
            refundable_amount(**values)
        assert error.value.status_code==409
    else:
        assert refundable_amount(**values)==case['expected_minor']
