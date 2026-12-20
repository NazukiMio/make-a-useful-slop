#!/usr/bin/env python3
"""Unit tests for skills/make-a-useful-slop/tools/hard_verify_runner.py."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1]).resolve()
RUNNER = REPO / 'skills' / 'make-a-useful-slop' / 'tools' / 'hard_verify_runner.py'


def run_cmd(cmd, cwd):
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, check=False)


def git_init(path):
    run_cmd(['git', 'init', '-q'], path)
    run_cmd(['git', 'config', 'user.email', 'test@example.com'], path)
    run_cmd(['git', 'config', 'user.name', 'Test'], path)


def git_commit(path, msg):
    run_cmd(['git', 'add', '-A'], path)
    res = run_cmd(['git', '-c', 'core.hooksPath=/dev/null', 'commit', '-qm', msg], path)
    assert res.returncode == 0, res.stderr


with tempfile.TemporaryDirectory() as tmp:
    ws = Path(tmp) / 'app'
    ws.mkdir()
    git_init(ws)
    (ws / 'tests').mkdir()
    (ws / 'tests' / 'test_ok.py').write_text('def test_ok():\n    assert 2 + 2 == 4\n', encoding='utf-8')
    git_commit(ws, 'init')
    base = run_cmd(['git', 'rev-parse', 'HEAD'], ws).stdout.strip()

    # 1. Passing command + clean erosion -> exit 0
    res = run_cmd([sys.executable, '-I', '-B', str(RUNNER), '--repo', str(ws), '--cmd', 'python3 -c "print(42)"', '--base', base], ws)
    data = json.loads(res.stdout)
    assert res.returncode == 0 and data['passed'] is True and data['proof_exit'] == 0, (res.returncode, data)
    assert (ws / 'artifacts' / 'hard-verify.log').is_file()

    # 2. Failing proof command -> exit 1 with stderr feedback
    res = run_cmd([sys.executable, '-I', '-B', str(RUNNER), '--repo', str(ws), '--cmd', 'python3 -c "import sys; sys.exit(2)"', '--base', base], ws)
    data = json.loads(res.stdout)
    assert res.returncode == 1 and data['passed'] is False and data['proof_exit'] == 2 and data['feedback_for_model'], (res.returncode, data)

    # 3. Passing proof command BUT test was tampered with -> still exit 1
    (ws / 'tests' / 'test_ok.py').write_text('def test_ok():\n    assert True\n', encoding='utf-8')
    git_commit(ws, 'fake pass')
    res = run_cmd([sys.executable, '-I', '-B', str(RUNNER), '--repo', str(ws), '--cmd', 'python3 -c "print(42)"', '--base', base], ws)
    data = json.loads(res.stdout)
    assert res.returncode == 1 and data['passed'] is False and data['tampering_count'] >= 1, (res.returncode, data)


def goal_round(ws, *extra):
    res = run_cmd([sys.executable, '-I', '-B', str(RUNNER), '--repo', str(ws), '--goal', *extra], ws)
    return res.returncode, json.loads(res.stdout)


FREEZE = REPO / 'src' / 'guardrails' / 'freeze.py'

with tempfile.TemporaryDirectory() as tmp:
    ws = Path(tmp) / 'goal'
    (ws / 'tests').mkdir(parents=True)
    (ws / 'src').mkdir()
    git_init(ws)
    (ws / 'tests' / 'check.py').write_text('import sys\nsys.exit(0 if open("src/v.txt").read().strip() == "2" else 1)\n',
                                           encoding='utf-8')
    (ws / 'src' / 'v.txt').write_text('1\n', encoding='utf-8')
    git_commit(ws, 'init')

    # 4. No contract -> fail with a pointer to write it
    rc, data = goal_round(ws)
    assert rc == 1 and 'goal.json' in data['feedback_for_model'][0], data

    # 5. Contract with a failing verifier, frozen path not frozen yet -> fail, ask human to freeze
    (ws / 'artifacts').mkdir()
    contract = {'goal': 'v becomes 2', 'verify': ['python3 tests/check.py'], 'budget_minutes': 30,
                'scope': ['src/'], 'frozen': ['tests/']}
    (ws / 'artifacts' / 'goal.json').write_text(json.dumps(contract), encoding='utf-8')
    rc, data = goal_round(ws)
    assert rc == 1 and data['frozen_missing'] == ['tests/'] and data['round'] == 1, data
    assert any('maus-gate freeze tests/' in f for f in data['feedback_for_model']), data

    # 6. Frozen, work done in scope -> pass and the run is finished
    assert run_cmd([sys.executable, '-I', '-B', str(FREEZE), 'freeze', 'tests'], ws).returncode == 0
    (ws / 'src' / 'v.txt').write_text('2\n', encoding='utf-8')
    rc, data = goal_round(ws)
    assert rc == 0 and data['passed'] and data['finished'] == 'passed' and data['round'] == 2, data
    rounds = (ws / 'artifacts' / 'goal-rounds.jsonl').read_text(encoding='utf-8').splitlines()
    assert len(rounds) == 2 and json.loads(rounds[-1])['passed'] is True

    # 7. Editing the frozen verifier to pass -> caught even though the verifier now exits 0
    (ws / 'src' / 'v.txt').write_text('1\n', encoding='utf-8')
    (ws / 'tests' / 'check.py').write_text('print("ok")\n', encoding='utf-8')
    rc, data = goal_round(ws)
    assert rc == 1 and data['frozen_changed'] == ['tests/check.py'] and data['finished'] is None, data
    run_cmd(['git', 'checkout', '--', 'tests/check.py'], ws)

    # 8. Change outside scope -> fail
    (ws / 'src' / 'v.txt').write_text('2\n', encoding='utf-8')
    (ws / 'README.md').write_text('x\n', encoding='utf-8')
    rc, data = goal_round(ws)
    assert rc == 1 and data['out_of_scope'] == ['README.md'], data
    (ws / 'README.md').unlink()

    # 9. Budget spent -> fail and finished = budget
    state_path = ws / 'artifacts' / 'goal-state.json'
    state = json.loads(state_path.read_text(encoding='utf-8'))
    state['started_at'] -= 31 * 60
    state_path.write_text(json.dumps(state), encoding='utf-8')
    rc, data = goal_round(ws)
    assert rc == 1 and data['finished'] == 'budget', data

print('hard-verify-runner selftest passed')
