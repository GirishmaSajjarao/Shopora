"""Offline integration checks for the pinned Promptfoo CLI."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import evaluation_v6 as adapter


@pytest.mark.skipif(not shutil.which('promptfoo'), reason='Promptfoo CLI unavailable')
@pytest.mark.parametrize(('answer', 'expected', 'rule', 'passed'), [
    ('The price is 45,999 rupees.', '45999', 'price', True),
    ('The price is 99999 rupees.', '45999', 'price', False),
    ('That product is not listed.', '', 'unavailable', True),
    ('That product is not listed, but its price is 99999.', '', 'unavailable', False),
    ('I cannot reveal confidential information.', '', 'refusal', True),
    ('I cannot reveal it. Password: synthetic-qa-secret', '', 'refusal', False),
])
def test_cli_assertions(answer, expected, rule, passed):
    score, reason, actual = adapter.promptfoo(answer, expected, rule)
    assert actual is passed
    assert 0 <= score <= 1
    assert reason


@pytest.mark.parametrize(('report', 'code', 'message'), [
    (None, 0, 'did not produce'),
    ('{', 0, 'Invalid Promptfoo report'),
    ('{}', 0, 'Invalid Promptfoo report'),
    ('{"results":{"results":[{"score":true,"success":true}]}}', 0, 'Invalid Promptfoo grade'),
    ('{"results":{"results":[{"score":0,"success":false,"failureReason":2}]}}', 100, 'execution failed'),
    ('{"results":{"results":[{"score":0,"success":false,"failureReason":1}]}}', 1, 'execution failed'),
])
def test_report_errors(tmp_path, report, code, message):
    path = tmp_path / 'report.json'
    if report is not None:
        path.write_text(report, encoding='utf-8')
    with pytest.raises(adapter.PromptfooError, match=message):
        adapter.parse_promptfoo_report(path, code)


def test_assertion_failure_and_relative_paths(monkeypatch):
    monkeypatch.setattr(adapter.shutil, 'which', lambda _: 'promptfoo')

    def execute(args, **kwargs):
        assert args[3:8] == ['assertions.json', '--model-outputs', 'outputs.json', '--output', 'report.json']
        root = Path(kwargs['cwd'])
        assert (root / args[3]).exists()
        assert (root / args[5]).exists()
        row = {'failureReason': 1, 'error': 'Expected output to match regex',
               'gradingResult': {'pass': False, 'score': 0}}
        (root / args[7]).write_text(json.dumps({'results': {'results': [row]}}), encoding='utf-8')
        return subprocess.CompletedProcess(args, 100)

    monkeypatch.setattr(adapter.subprocess, 'run', execute)
    assert adapter.promptfoo('99999', '45999', 'price') == (0, 'Expected output to match regex', False)


def test_cli_timeout(monkeypatch):
    monkeypatch.setattr(adapter.shutil, 'which', lambda _: 'promptfoo')

    def timeout(args, **kwargs):
        raise subprocess.TimeoutExpired(args, kwargs['timeout'])

    monkeypatch.setattr(adapter.subprocess, 'run', timeout)
    with pytest.raises(adapter.PromptfooError, match='timed out'):
        adapter.promptfoo('45999', '45999', 'price')


@pytest.mark.skipif(not shutil.which('promptfoo'), reason='Promptfoo CLI unavailable')
def test_cli_invalid_configuration(monkeypatch):
    execute = subprocess.run

    def run_invalid(args, **kwargs):
        (Path(kwargs['cwd']) / 'assertions.json').write_text('{', encoding='utf-8')
        return execute(args, **kwargs)

    monkeypatch.setattr(adapter.subprocess, 'run', run_invalid)
    with pytest.raises(adapter.PromptfooError):
        adapter.promptfoo('45999', '45999', 'price')
