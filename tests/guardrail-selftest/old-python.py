"""macOS developer tools ship Python 3.9: every shipped script must load there, and the gate and Studio must really run."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def old_python():
    for name in ('/usr/bin/python3', 'python3.9', 'python3.10'):
        path = shutil.which(name)
        if path:
            found = subprocess.run([path, '-c', 'import sys; print(sys.version_info[:2] < (3, 11))'], capture_output=True, text=True, check=False)
            if found.stdout.strip() == 'True':
                return path
    return None


OLD = old_python()
if OLD is None:
    print('skipped: no Python older than 3.11 here')
    sys.exit(3)


def run(*args, cwd=REPO, stdin='', env=None):
    return subprocess.run([str(a) for a in args], cwd=cwd, input=stdin, capture_output=True, text=True,
                          env={**os.environ, **(env or {})}, timeout=60, check=False)


shipped = run('git', 'ls-files', 'src/*.py', 'scripts/*.py', 'skills/make-a-useful-slop/*.py').stdout.split()
assert len(shipped) > 30, shipped
check = "import sys\nfor p in sys.argv[1:]:\n    compile(open(p, encoding='utf-8').read(), p, 'exec')"
parsed = run(OLD, '-c', check, *shipped)
assert parsed.returncode == 0, parsed.stderr[-600:]

with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp).resolve()
    env = {'MAUS_CONFIG_DIR': str(home / 'cfg'), 'XDG_CONFIG_HOME': str(home / 'xdg'), 'MAUS_NO_BROWSER': '1'}
    # Definitions are evaluated on import, which is where newer annotation syntax fails.
    load = ("import importlib.util, sys\nsys.dont_write_bytecode = True\nsys.path[:0] = ['scripts/lib', 'src/guardrails', 'src/studio']\n"
            "for p in sys.argv[1:]:\n    s = importlib.util.spec_from_file_location('m', p)\n    s.loader.exec_module(importlib.util.module_from_spec(s))")
    # These two hand over to the installed copy, which is not what is tested here.
    libraries = [p for p in shipped if p.startswith(('src/', 'scripts/lib/', 'skills/make-a-useful-slop/tools/')) and Path(p).name not in ('runtime_bridge.py', 'launcher.py')]
    loaded = run(OLD, '-B', '-c', load, *libraries, env=env)
    assert loaded.returncode == 0, loaded.stderr[-600:]

    call = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {}}}
    studio = run(OLD, '-I', '-B', REPO / 'src/studio/maus_mcp_server.py', stdin=json.dumps(call) + '\n', env=env)
    assert json.loads(studio.stdout)['result']['structuredContent']['ok'] is True, studio.stderr[-600:]

    ws = home / 'repo'
    (ws / '.maus').mkdir(parents=True)
    (ws / '.maus/policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery"], "verify": ["true"]}\n')
    (ws / 'a.ts').write_text('export const a = 1;\n')
    for args in (('init', '-q'), ('config', 'user.name', 't'), ('config', 'user.email', 't@example.com'), ('add', '-A')):
        run('git', *args, cwd=ws)
    bins = home / 'bin'
    bins.mkdir()
    (bins / 'python3').symlink_to(OLD)
    old_first = {**env, 'PATH': f'{bins}:/usr/bin:/bin:/usr/sbin:/sbin'}
    gate = run('bash', REPO / 'src/guardrails/commit-gate.sh', cwd=ws, env=old_first)
    assert gate.returncode == 0 and 'Traceback' not in gate.stderr, gate.stderr[-600:]
    (ws / 'a.ts').write_text('export const a = 1;\n// TODO later\n')
    run('git', 'add', '-A', cwd=ws)
    gate = run('bash', REPO / 'src/guardrails/commit-gate.sh', cwd=ws, env=old_first)
    assert gate.returncode != 0 and 'COMMENT-SLOP' in gate.stdout + gate.stderr, gate.stderr[-600:]
print(f'ok: {len(shipped)} scripts load, Studio answers and the gate runs on {OLD}')
