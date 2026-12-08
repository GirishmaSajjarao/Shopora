"""Verify native framework execution with deterministic tool-control fixtures."""
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from evaluation_worker import execute

os.environ.update(DEEPEVAL_TELEMETRY_OPT_OUT='YES', RAGAS_DO_NOT_TRACK='true')
for framework, metric in [('deepeval', 'tool_correctness'), ('ragas', 'tool_call_accuracy')]:
    report = execute({
        'framework': framework,
        'metric': metric,
        'dataset': 'refunds',
        'model': 'offline fixture',
        'provider': 'none',
        'case_ids': json.dumps(['EV-52', 'EV-53']),
    })
    assert report['evaluation_mode'] == 'framework_deterministic'
    assert [item['score'] for item in report['checks']] == [1.0, 0.0]
    assert all(item['requests'] == 0 for item in report['checks'])
    print(f"{framework} {report['framework_version']}: native tool controls passed")
