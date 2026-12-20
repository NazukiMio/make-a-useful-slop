"""Install offline media under an empty home and exercise the real bridges."""
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

repo = Path(__file__).resolve().parents[2]


def run(*cmd, body='', success=True):
    proc = subprocess.run(cmd, input=body, cwd=home, env=env, capture_output=True, text=True, timeout=40, check=False)
    assert (proc.returncode == 0) == success, (cmd, proc.stderr)
    return proc.stdout


def call(plugin, name, args=None):
    request = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
               'params': {'name': name, 'arguments': args or {}}}
    output = run(sys.executable, '-IB', plugin / 'mcp/maus_mcp_server.py', body=json.dumps(request) + '\n')
    return json.loads(output)['result']


def open_panel(plugin):
    reply = call(plugin, 'open_maus_studio', {'workspace_path': str(project)})
    url = re.search(r'(http://127.0.0.1:\d+)/studio\?t=([\w-]+)', reply['content'][0]['text'])
    assert url
    return url.groups()


def rpc(panel, name):
    base, token = panel
    body = {'method': 'tools/call', 'params': {'name': name, 'arguments': {'workspace_path': str(project)}}}
    request = urllib.request.Request(base + '/rpc', data=json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json', 'X-Maus-Token': token})
    with urllib.request.urlopen(request, timeout=8) as response:
        result = json.load(response)['result']['structuredContent']
        return result['state'] if name == 'app_get_state' else result


def hook(plugin, event):
    path = plugin / 'hooks' / ('handoff.py' if plugin == codex else 'maus_hook.py')
    run(sys.executable, '-IB', path, body=json.dumps({'cwd': str(project), 'session_id': 'same-session',
                                                     'hook_event_name': event, 'prompt': 'never persist me'}))


with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp).resolve()
    env = {**os.environ, 'HOME': str(home), 'XDG_CONFIG_HOME': str(home / '.config'), 'MAUS_NO_BROWSER': '1'}
    for key in ('MAUS_CONFIG_DIR', 'MAUS_RUNTIME_HOME', 'MAUS_BIN_DIR', 'MAUS_GATE_HOME', 'MAUS_RELEASE_HOME'):
        env.pop(key, None)
    bundle = home / 'release'
    root = home / '.local/share/maus/runtime'
    config = home / '.config/make-a-useful-slop'
    run('bash', repo / 'scripts/package-runtime.sh', bundle)
    assert not root.exists()
    plugins = bundle / 'plugins'
    agy = plugins / 'antigravity'
    claude = plugins / 'claude-plugin/make-a-useful-slop'
    codex = plugins / 'codex-plugin/make-a-useful-slop'
    for plugin in (agy, plugins / 'antigravity-official', claude, codex):
        assert not any(p.name in ('studio.html', 'lib.sh', 'handoff_core.py', 'structure_check.py')
                       for p in plugin.rglob('*'))
    project = home / 'project'
    (project / '.maus').mkdir(parents=True)
    (project / '.maus/policy.json').write_text('{"level": "standard", "modules": ["ui", "structure"], "manual": ["structure"]}\n')
    (project / '.maus/mitignore').write_text('templates/\n')
    (project / 'docs/spec').mkdir(parents=True)
    (project / 'docs/spec/02-arch.md').write_text("""## Feature-Module Table
| Feature | Primary Module | Also Uses |
| :--- | :--- | :--- |
| Read | a | b |
| Save | b | - |

## Module-Path Table
| Module | Path |
| :--- | :--- |
| a | a.js |
| b | b.js |
""")
    (project / 'templates').mkdir()
    (project / 'templates/mock.js').write_text('import "./missing.js";')
    (project / 'a.js').write_text('import "./b.js";')
    (project / 'b.js').write_text('export const b = 1;')
    args = {'workspace_path': str(project)}
    # First launch must install from the release even when there is no checkout or prior install.
    initial = call(agy, 'app_get_state', args)['structuredContent']['state']['project']
    assert initial['structure'] is None and initial['manual'] == ['structure']
    manifest = root / 'manifest.json'
    before = manifest.stat().st_ino
    run('bash', bundle / 'scripts/install-skill.sh', '--target', 'codex')
    assert manifest.stat().st_ino == before
    assert (config / 'active-gate').read_text().strip() == str(root / 'guardrails')
    assert run(home / '.local/bin/maus-gate', 'which').strip() == str(root / 'guardrails')
    proof = call(agy, 'app_run_structure', args)['structuredContent']['state']['project']['structure']
    assert proof['verdict'] == 'ordered' and proof['score'] and proof['coverage']['ignored'] == 1
    hook(claude, 'UserPromptSubmit')
    hook(codex, 'UserPromptSubmit')
    records = list((config / 'sessions').glob('*.json'))
    assert len(records) == 2 and all('never persist' not in f.read_text() for f in records)
    # Simulate an interrupted browser launch with a partial state record.
    (config / 'studio').mkdir(exist_ok=True)
    (config / 'studio/instance.json').write_text('{}')
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        a, b = pool.map(open_panel, (claude, codex))
    assert a[0] == b[0] and a[1] != b[1]
    for panel, name in ((a, 'claude'), (b, 'codex')):
        state = rpc(panel, 'app_get_state')
        assert state['host']['name'] == name and state['saved_projects'][0]['harnesses'] == ['Claude Code', 'Codex']
        assert state['project']['structure'] is None
        rpc(panel, 'app_run_structure')
        assert rpc(panel, 'app_get_structure')['summary']['score'] == proof['score']
    hook(claude, 'Stop')
    assert rpc(b, 'app_get_state')['saved_projects'][0]['harnesses'] == ['Codex']
    record = next((config / 'sessions').glob('*.json'))
    record.write_text(json.dumps({**json.loads(record.read_text()), 'updated_at': 0}))
    assert not rpc(a, 'app_get_state')['saved_projects'][0]['harnesses']
    archive = bundle / 'maus-runtime.tar.gz'
    archive.write_bytes(b'broken download')
    run('bash', bundle / 'scripts/install-skill.sh', '--runtime-only', success=False)
    assert manifest.stat().st_ino == before and rpc(b, 'app_get_state')['host']['name'] == 'codex'
    print('Runtime: offline bootstrap, atomic install, singleton browser, activity, MIT and failed update passed')
