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

print('hard-verify-runner selftest passed')
