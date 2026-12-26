"""Saving MAUS's own records never loses data and never makes a finished check fail."""
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path[:0] = [str(REPO / 'scripts/lib'), str(REPO / 'src/studio')]
GATE = REPO / 'src/guardrails'
SERVER = REPO / 'src/studio/maus_mcp_server.py'
POLICY = '{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"], "verify": ["true"]}\n'


def tool(name, *calls):
    body = ''.join(json.dumps({'jsonrpc': '2.0', 'id': i, 'method': 'tools/call', 'params': {'name': name, 'arguments': a}}) + '\n'
                   for i, a in enumerate(calls))
    done = subprocess.run([sys.executable, '-I', '-B', str(SERVER)], input=body, capture_output=True, text=True, check=True, timeout=60)
    replies = [json.loads(line) for line in done.stdout.splitlines()]
    assert all('result' in r for r in replies), (name, replies, done.stderr)
    return [r['result'] for r in replies]


def git(ws, *args):
    return subprocess.run(['git', *args], cwd=ws, capture_output=True, text=True, check=True).stdout.strip()


def project(home, name):
    ws = home / name
    (ws / '.maus').mkdir(parents=True)
    (ws / '.maus/policy.json').write_text(POLICY)
    (ws / '.gitignore').write_text('artifacts/\n')
    git(ws, 'init', '-q')
    git(ws, 'config', 'user.name', 't')
    git(ws, 'config', 'user.email', 't@example.com')
    git(ws, 'add', '-A')
    git(ws, 'commit', '-qm', 'base')
    return ws


def score(ws, text):
    return {'workspace_path': str(ws), 'track': 'eng', 'score': 7, 'status': 'PASS', 'summary': text}


def damaged_files(home):
    ws = project(home, 'damaged')
    tool('record_review_score', score(ws, 'one'), score(ws, 'two'))
    history = ws / '.maus/review-history.json'
    broken = history.read_text().replace('"rounds"', '<<<<<<< HEAD\n"rounds"', 1)
    history.write_text(broken)
    reply = tool('record_review_score', score(ws, 'three'))[0]
    assert reply['isError'] and 'damaged' in reply['structuredContent']['error'], reply
    assert history.read_text() == broken, 'a damaged history must be left as it is'
    (ws / 'a.html').write_text('<p>x</p>')
    drafts = ws / '.maus/canvas/drafts.json'
    drafts.parent.mkdir()
    drafts.write_text('<<<<<<< HEAD')
    pushed = tool('push_canvas_draft', {'workspace_path': str(ws), 'drafts': [{'id': 'd1', 'title': 'x', 'path': 'a.html'}]})[0]
    assert pushed['isError'] and drafts.read_text() == '<<<<<<< HEAD', pushed


def damaged_settings(home):
    ws = project(home, 'settings')
    cfg = Path(os.environ['MAUS_CONFIG_DIR'])
    (cfg / 'ui-taste').mkdir(parents=True, exist_ok=True)
    habit = {'id': 'h1', 'trigger': 'code', 'rule': 'Keep it short', 'tags': [], 'scale': 'any'}
    broken = '{"old": 1}\n<<<<<<<'
    for name, args, file in (
            ('app_save_prefs', {'report': 'plain'}, cfg / 'prefs.json'),
            ('app_select_project', {'workspace_path': str(ws)}, cfg / 'projects.json'),
            ('app_set_auto_follow', {'enabled': False}, cfg / 'projects.json'),
            ('app_save_habits', {'habits': [habit]}, cfg / 'habits.json'),
            ('app_save_project_habits', {'workspace_path': str(ws), 'habits': [habit]}, ws / '.maus/preferences.json')):
        file.write_text(broken)
        reply = tool(name, args)[0]
        assert file.read_text() == broken, (name, reply)
        assert reply.get('isError'), (name, reply)
        opened = tool('open_maus_studio', {'workspace_path': str(ws)})[0]
        assert not opened.get('isError') and file.read_text() == broken, (name, 'opening Studio')
        file.unlink()


def parallel_saves(home):
    ws = project(home, 'parallel')
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda who: tool('record_review_score', *(score(ws, f'{who}{i}') for i in range(8))), 'abcd'))
    rounds = json.loads((ws / '.maus/review-history.json').read_text())['rounds']
    assert sorted(r['round'] for r in rounds) == list(range(1, 33)), len(rounds)


def delivery_after_recording(home):
    core = importlib.import_module('handoff_core')
    ws = project(home, 'delivery')
    start = {'start': core.code_state(ws)}
    (ws / 'a.py').write_text('a = 1\n')
    git(ws, 'add', '-A')
    git(ws, 'commit', '-qm', 'work')

    def verify():
        return subprocess.run(['bash', str(GATE / 'verify.sh')], cwd=ws, capture_output=True, text=True, timeout=60, check=False)

    first = verify()
    assert first.returncode == 0, first.stdout + first.stderr
    (ws / 'artifacts/review.json').write_text(json.dumps({'head_sha': git(ws, 'rev-parse', 'HEAD'), 'verdict': 'PASS'}))
    passed = core.turn_verdict(ws, GATE, start)
    assert passed == core.msg('turn.pass'), passed
    tool('record_review_score', score(ws, 'x'))
    assert git(ws, 'status', '--porcelain') == '?? .maus/review-history.json'
    assert core.turn_verdict(ws, GATE, start) == passed, 'an uncommitted record is not unfinished work'
    assert verify().returncode == 0, 'verify agrees with the end-of-turn check'
    git(ws, 'add', '-A')
    git(ws, 'commit', '-qm', 'record')
    assert core.turn_verdict(ws, GATE, start) == passed, 'committing the record keeps the report and the review valid'
    state = tool('app_get_state', {'workspace_path': str(ws)})[0]['structuredContent']['state']
    assert state['project']['verify_summary']['status'] == 'pass', state['project']['verify_summary']
    changed = core.msg('turn.fail', reason=core.msg('turn.changed', files='a.py、b.py、c.py' if core._messages.ui_lang() == 'zh' else 'a.py, b.py, c.py'))
    (ws / 'a.py').write_text('a = 2\n')
    assert core.turn_verdict(ws, GATE, start) is None, 'a one-shot change ends without a MAUS line'
    (ws / 'b.py').write_text('b = 1\n' * 100)
    git(ws, 'add', '-A')
    git(ws, 'commit', '-qm', 'small')
    assert core.turn_verdict(ws, GATE, start) is None
    now = {'start': core.code_state(ws)}
    (ws / 'c.py').write_text('c = 1\n' * 60)
    assert core.turn_verdict(ws, GATE, now) == changed, 'small turns add up since the last verified commit'
    git(ws, 'add', '-A')
    git(ws, 'commit', '-qm', 'more work')
    assert core.turn_verdict(ws, GATE, now) == changed
    (ws / 'artifacts/verify-report.json').unlink()
    assert core.one_shot_sized(ws, now['start'], '')
    assert not core.one_shot_sized(ws, now['start'], 'c.py'), 'a high-risk path is never one-shot'
    assert core.load_line({'level': 'strict'}, 'x').startswith('Load skill x')
    assert 'one-shot' in core.load_line({'level': 'standard'}, 'x')


def before_the_commit(home):
    """Check and review first, commit after: the result follows the files, and any edit ends it."""
    core = importlib.import_module('handoff_core')
    ws = project(home, 'uncommitted')
    start = {'start': core.code_state(ws)}

    def verify():
        done = subprocess.run(['bash', str(GATE / 'verify.sh')], cwd=ws, capture_output=True, text=True, timeout=60, check=False)
        return done.returncode, json.loads((ws / 'artifacts/verify-report.json').read_text())

    def panel():
        shown = tool('app_get_state', {'workspace_path': str(ws)})[0]['structuredContent']['state']['project']
        return shown['verify_summary'], shown['review_history'][-1] if shown['review_history'] else None

    (ws / 'new file.py').write_text('a = 1\n' * 160)
    (ws / 'notes.md').write_text('x\n')
    objects = sorted(ws.glob('.git/objects/*/*'))
    code, report = verify()
    assert (code, report['checks_passed'], report['overall_pass']) == (3, True, False), report
    assert report['uncommitted'] == ['new file.py', 'notes.md'], report
    assert sorted(ws.glob('.git/objects/*/*')) == objects and not git(ws, 'diff', '--cached', '--name-only'), 'the repository is left alone'
    ready = core.msg('turn.ready', count=2)
    assert core.turn_verdict(ws, GATE, start) == core._messages.sentences(ready, core.msg('turn.no_review_yet', file=core.REVIEW_FILE))
    (ws / 'artifacts/review.json').write_text(json.dumps({'head_sha': git(ws, 'rev-parse', 'HEAD'), 'verdict': 'PASS'}))
    assert core.turn_verdict(ws, GATE, start) != ready, 'a commit id cannot vouch for uncommitted files'
    (ws / 'artifacts/review.json').write_text(json.dumps({'content_id': report['content_id'], 'verdict': 'PASS'}))
    assert core.turn_verdict(ws, GATE, start) == ready
    tool('record_review_score', {**score(ws, 'x'), 'scope': 'change'})
    checks, review = panel()
    assert (checks['status'], checks['uncommitted'], checks['checks'][-1]['ok']) == ('ready', 2, True), checks
    assert (review['scope'], review['changed_count'], review['commits_since']) == ('change', 0, 0), review
    git(ws, 'add', '-A')
    git(ws, 'commit', '-qm', 'as checked')
    assert core.turn_verdict(ws, GATE, start) == core.msg('turn.pass'), 'committing unchanged files keeps the result'
    checks, review = panel()
    assert checks['status'] == 'pass' and checks['checks'][-2] == {'name': 'All changes committed', 'ok': True} and review['changed_count'] == 0, checks
    assert core.one_shot_sized(ws, {'head': ''}, ''), 'later small edits are counted from the commit that holds the checked files'
    (ws / 'notes.md').write_text('y\n')
    checks, review = panel()
    assert checks['status'] == 'stale' and checks['changed'] == ['notes.md'] == review['changed'], (checks, review)
    (ws / 'notes.md').write_text('x\n')
    assert panel()[0]['status'] == 'pass', 'undoing the edit brings the result back'
    (ws / 'key.py').write_text('k = "' + 'ghp_' + '1234567890abcdefghijklmnopqrstuvwx12"\n')
    if shutil.which('gitleaks'):
        assert verify()[0] == 1 and json.loads((ws / 'artifacts/verify-report.json').read_text())['gitleaks_exit'] == 1, 'secrets are found before the commit'
    (ws / 'key.py').write_text('# TO' 'DO: later\nx = 1\n')
    assert verify()[1]['comment_exit'] == 1, 'new files get the comment check too'
    (ws / 'key.py').write_text('x = 1\n')
    policy = json.loads((ws / '.maus/policy.json').read_text())
    (ws / '.maus/policy.json').write_text(json.dumps({**policy, 'verify': ['echo x >> grows.txt']}))
    assert verify()[1]['checks_passed'] is False, 'files that change during the checks were not checked'


def web_page(home):
    web = importlib.import_module('web_server')
    cfg = home / 'webcfg'
    cfg.mkdir()
    state = cfg / 'instance.json'
    thread = threading.Thread(target=web.serve, args=(state,), daemon=True)
    thread.start()
    while not state.exists():
        time.sleep(0.02)
    host = json.loads(state.read_text())
    web.control(host, '/attach', {'key': 'k' * 20, 'args': ['--prefs', str(cfg / 'prefs.json')], 'workspace': ''})

    def rpc(name, args):
        body = json.dumps({'method': 'tools/call', 'params': {'name': name, 'arguments': args}}).encode()
        req = urllib.request.Request(f'http://127.0.0.1:{host["port"]}/rpc', body, {'Content-Type': 'application/json', 'X-Maus-Token': 'k' * 20})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.load(resp)['result']

    assert rpc('app_save_prefs', {'report': 'plain'})['structuredContent']['ok'] is True
    if os.geteuid() != 0:
        cfg.chmod(0o500)
        try:
            failed = rpc('app_save_prefs', {'report': 'balanced'})
        finally:
            cfg.chmod(0o700)
        assert failed['isError'] and failed['structuredContent']['error_key'] == 'Could not read or save {file}: {reason}', failed

    # A chat that keeps polling holds the server open past the idle limit; silence closes it.
    clock, real = [0.0], time.monotonic
    web.time = type('Clock', (), {'monotonic': staticmethod(lambda: real() + clock[0]), 'sleep': staticmethod(time.sleep)})
    for _ in range(4):
        clock[0] += 400
        assert web.control(host, '/drain', {'key': 'k' * 20}) == {'messages': []}
    assert thread.is_alive() and rpc('app_get_state', {})['structuredContent']['ok'] is True
    clock[0] += 700
    thread.join(timeout=5)
    assert not thread.is_alive(), 'an idle server still closes'
    page = web.HOST_PAGE
    assert page.count('.catch(lost)') == 2 and 'document.hidden' not in page


CHECKS = (damaged_files, damaged_settings, parallel_saves, delivery_after_recording, before_the_commit, web_page)
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp).resolve()
    os.environ.update(MAUS_CONFIG_DIR=str(base / 'cfg'), XDG_CONFIG_HOME=str(base / 'xdg'), MAUS_NO_BROWSER='1', MAUS_GATE_HOME=str(GATE))
    for check in CHECKS:
        check(base)
print(f'ok: {len(CHECKS)} record checks')
