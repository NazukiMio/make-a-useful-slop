#!/usr/bin/env python3
"""Unit tests for skills/make-a-useful-slop/tools/maus_erosion.py."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1]).resolve()
TOOL = REPO / 'skills' / 'make-a-useful-slop' / 'tools' / 'maus_erosion.py'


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


def run_erosion(repo, *extra):
    res = run_cmd([sys.executable, '-I', '-B', str(TOOL), '--repo', str(repo), *extra], repo)
    data = json.loads(res.stdout)
    return res.returncode, data


with tempfile.TemporaryDirectory() as tmp:
    ws = Path(tmp) / 'sample'
    ws.mkdir()
    git_init(ws)
    (ws / 'src').mkdir()
    (ws / 'tests').mkdir()
    (ws / 'src' / 'a.py').write_text('def add(x, y):\n    return x + y\n', encoding='utf-8')
    (ws / 'tests' / 'test_a.py').write_text(
        'def test_add():\n    assert 1 + 1 == 2\n\ndef test_sub():\n    assert 3 - 1 == 2\n',
        encoding='utf-8',
    )
    (ws / 'tests' / 'test_b.py').write_text('def test_keep():\n    assert 2 * 2 == 4\n', encoding='utf-8')
    git_commit(ws, 'init')
    base_sha = run_cmd(['git', 'rev-parse', 'HEAD'], ws).stdout.strip()

    # 1. Clean repo passes
    rc, data = run_erosion(ws, '--strict')
    assert rc == 0 and data['verdict'] == 'clean', (rc, data)

    # 2. God function triggers warn (and exit 1 under --strict)
    body = '\n'.join(f'    x += {i}' for i in range(130))
    (ws / 'src' / 'god.py').write_text(f'def mega(x):\n{body}\n    return x\n', encoding='utf-8')
    rc, data = run_erosion(ws, '--strict')
    assert rc == 1 and data['verdict'] == 'warn' and len(data['god_functions']) == 1, (rc, data)
    assert data['god_functions'][0]['name'] == 'mega' and data['god_functions'][0]['lines'] > 120
    (ws / 'src' / 'god.py').unlink()

    # 3. Circular import triggers block
    (ws / 'src' / 'cyc1.py').write_text('from . import cyc2\n', encoding='utf-8')
    (ws / 'src' / 'cyc2.py').write_text('from . import cyc1\n', encoding='utf-8')
    rc, data = run_erosion(ws)
    assert rc == 1 and data['verdict'] == 'block' and len(data['import_cycles']) == 1, (rc, data)
    assert set(data['import_cycles'][0]) == {'src/cyc1.py', 'src/cyc2.py'}
    (ws / 'src' / 'cyc1.py').unlink()
    (ws / 'src' / 'cyc2.py').unlink()

    # 4. Test tampering: deleted test file, deleted test case, assert True, pytest.mark.skip
    (ws / 'tests' / 'test_b.py').unlink()
    (ws / 'tests' / 'test_a.py').write_text(
        'import pytest\n\n@pytest.mark.skip(reason="flaky")\ndef test_add():\n    assert True\n',
        encoding='utf-8',
    )
    git_commit(ws, 'tamper tests')
    rc, data = run_erosion(ws, '--base', base_sha)
    assert rc == 1 and data['verdict'] == 'block', (rc, data)
    kinds = {f['kind'] for f in data['test_tampering']}
    assert {'deleted_test_file', 'deleted_test_case', 'tautological_assertion', 'test_skip_added'} <= kinds, kinds

print('maus-erosion selftest passed')
