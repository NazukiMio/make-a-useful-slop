#!/usr/bin/env python3
"""Frozen verifier files: freeze.py record/check, hook decisions, and the Stop-check silence during a goal run."""

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(sys.argv[1]).resolve()
FREEZE = REPO / 'src' / 'guardrails' / 'freeze.py'
sys.path.insert(0, str(REPO / 'scripts' / 'lib'))
import handoff_core as core
import policy


def sh(cmd, cwd):
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, check=False)


def freeze(cwd, *args):
    return sh([sys.executable, '-I', '-B', str(FREEZE), *args], cwd)


with tempfile.TemporaryDirectory() as tmp:
    ws = Path(tmp) / 'app'
    (ws / 'tests').mkdir(parents=True)
    sh(['git', 'init', '-q'], ws)
    sh(['git', 'config', 'user.email', 't@example.com'], ws)
    sh(['git', 'config', 'user.name', 'T'], ws)
    (ws / 'tests' / 'test_a.py').write_text('def test_a():\n    assert 1 + 1 == 2\n', encoding='utf-8')
    (ws / 'tests' / 'new_check.py').write_text('print(1)\n', encoding='utf-8')
    (ws / 'score.py').write_text('print(0.5)\n', encoding='utf-8')
    (ws / 'app.py').write_text('x = 1\n', encoding='utf-8')
    sh(['git', 'add', 'tests/test_a.py', 'score.py', 'app.py'], ws)
    sh(['git', '-c', 'core.hooksPath=/dev/null', 'commit', '-qm', 'init'], ws)

    assert freeze(ws, 'check').returncode == 0, 'nothing frozen passes'
    assert json.loads(freeze(ws, 'status', '--json').stdout)['frozen'] is False
    assert freeze(ws, 'freeze', '.').returncode != 0, 'whole repo is refused'
    assert freeze(ws, 'freeze', 'nope.py').returncode != 0, 'missing path is refused'

    res = freeze(ws, 'freeze', 'tests')
    assert res.returncode == 0, res.stderr
    info = json.loads(freeze(ws, 'status', '--json').stdout)
    assert info['frozen'] and info['files'] == ['tests/new_check.py', 'tests/test_a.py'] and not info['changed'], info
    assert freeze(ws, 'freeze', '--add', 'score.py').returncode == 0
    assert 'score.py' in json.loads(freeze(ws, 'status', '--json').stdout)['files']
    assert freeze(ws, 'check').returncode == 0

    assert policy.load_frozen(ws) == {'tests/new_check.py', 'tests/test_a.py', 'score.py'}
    frozen = policy.load_frozen(ws)
    assert policy.file_decision('write', ['tests/test_a.py'], set(), frozen=frozen)[0] == 'deny'
    assert policy.file_decision('read', ['tests/test_a.py'], set(), frozen=frozen) is None
    assert policy.file_decision('write', ['app.py'], set(), frozen=frozen) is None
    for cmd in ('echo x > tests/test_a.py', "sed -i '' s/2/3/ tests/test_a.py", 'rm score.py',
                'git checkout HEAD~1 -- score.py', 'cp /tmp/x tests/test_a.py'):
        got = policy.shell_decision(cmd, set(), repo=ws, cwd=ws, frozen=frozen)
        assert got and got[0] == 'deny' and 'maus-gate thaw' in got[1], (cmd, got)
    assert policy.shell_decision('echo x > app.py', set(), repo=ws, cwd=ws, frozen=frozen) is None
    assert policy.shell_decision('python3 tests/test_a.py', set(), repo=ws, cwd=ws, frozen=frozen) is None
    for cmd, want in {'maus-gate freeze tests': True, 'maus-gate thaw': True, 'cd x && maus-gate freeze --add a': True,
                      'maus-gate freeze --status': False, 'maus-gate freeze --check': False,
                      'maus-gate verify': False}.items():
        got = policy.shell_decision(cmd, set(), repo=ws, cwd=ws)
        assert (got is not None and got[0] == 'deny') == want, (cmd, got)

    (ws / 'tests' / 'test_a.py').write_text('def test_a():\n    assert True\n', encoding='utf-8')
    res = freeze(ws, 'check')
    assert res.returncode == 1 and 'tests/test_a.py' in res.stderr, res.stderr
    sh(['git', 'add', 'tests/test_a.py'], ws)
    sh(['git', 'checkout', 'HEAD', '--', 'tests/test_a.py'], ws)
    sh(['git', 'add', 'tests/test_a.py'], ws)
    assert freeze(ws, 'check').returncode == 0, 'restored file passes again'
    (ws / 'tests' / 'test_a.py').write_text('def test_a():\n    assert True\n', encoding='utf-8')
    sh(['git', 'add', 'tests/test_a.py'], ws)
    (ws / 'tests' / 'test_a.py').write_text('def test_a():\n    assert 1 + 1 == 2\n', encoding='utf-8')
    res = freeze(ws, 'check')
    assert res.returncode == 1 and 'tests/test_a.py' in res.stderr, 'staged edit with a restored work tree is caught'
    sh(['git', 'reset', '-q', '--', 'tests/test_a.py'], ws)
    assert freeze(ws, 'check').returncode == 0

    assert freeze(ws, 'thaw').returncode == 0
    assert policy.load_frozen(ws) == frozenset() and freeze(ws, 'check').returncode == 0

    assert core.goal_run_active(ws) is False, 'no contract, no long run'
    (ws / 'artifacts').mkdir()
    (ws / 'artifacts' / 'goal.json').write_text(json.dumps({'goal': 'g', 'verify': ['true'], 'budget_minutes': 10}),
                                                encoding='utf-8')
    assert core.goal_run_active(ws) is True, 'contract written, judge not run yet'
    state = ws / 'artifacts' / 'goal-state.json'
    state.write_text(json.dumps({'started_at': time.time(), 'finished': None}), encoding='utf-8')
    assert core.goal_run_active(ws) is True
    assert core.goal_run_active(ws, now=time.time() + 11 * 60) is False, 'budget spent ends the run'
    state.write_text(json.dumps({'started_at': time.time(), 'finished': 'passed'}), encoding='utf-8')
    assert core.goal_run_active(ws) is False, 'a passed run is over'

print('freeze selftest passed')
