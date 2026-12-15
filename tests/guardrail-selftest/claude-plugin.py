import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

marketplace, sandbox = map(Path, sys.argv[1:])
repo_root = Path(__file__).resolve().parents[2]
installer = repo_root / 'scripts/install-skill.sh'
plugin = marketplace / 'make-a-useful-slop'

catalog = json.loads((marketplace / '.claude-plugin/marketplace.json').read_text(encoding='utf-8'))
assert catalog['name'] == 'make-a-useful-slop-local'
assert catalog['plugins'] == [{'name': 'make-a-useful-slop', 'source': './make-a-useful-slop',
                               'description': catalog['plugins'][0]['description']}]
manifest = json.loads((plugin / '.claude-plugin/plugin.json').read_text(encoding='utf-8'))
assert manifest['name'] == 'make-a-useful-slop' and manifest['version'] == (repo_root / 'src/guardrails/VERSION').read_text().strip()
hooks = json.loads((plugin / 'hooks/hooks.json').read_text(encoding='utf-8'))['hooks']
assert set(hooks) == {'SessionStart', 'PreToolUse', 'UserPromptSubmit', 'Stop'}
assert hooks['PreToolUse'][0]['matcher'] == 'Read|Grep|Bash|Edit|Write|MultiEdit|NotebookEdit'
commands = {group['hooks'][0]['command'] for groups in hooks.values() for group in groups}
assert commands == {'python3 -B "${CLAUDE_PLUGIN_ROOT}/hooks/maus_hook.py"'}
assert not (plugin / 'hooks/handoff-mode.txt').exists()

reviewer = (plugin / 'agents/maus-reviewer.md').read_text(encoding='utf-8')
_, front, body = reviewer.split('---\n', 2)
assert 'name: maus-reviewer\n' in front and 'model: opus\n' in front
tools = next(line for line in front.splitlines() if line.startswith('tools:')).partition(':')[2]
assert {tool.strip() for tool in tools.split(',')} == {'Read', 'Grep', 'Glob', 'Bash', 'Skill'}
agy_reviewer = (repo_root / 'scripts/antigravity-plugin/agents/maus-reviewer.md').read_text(encoding='utf-8')
assert body == agy_reviewer.split('---\n', 2)[2]
assert sorted(p.name for p in (plugin / 'skills/make-a-useful-slop/adapters').iterdir()) == ['claude.md']
maus_alias = (plugin / 'skills/maus/SKILL.md').read_text(encoding='utf-8')
assert 'name: maus\n' in maus_alias and '../make-a-useful-slop/SKILL.md' in maus_alias
maus_upgrade = (plugin / 'skills/maus-upgrade/SKILL.md').read_text(encoding='utf-8')
assert 'name: maus-upgrade\n' in maus_upgrade and '../make-a-useful-slop/procedures/upgrade.md' in maus_upgrade
maus_studio = (plugin / 'skills/maus-studio/SKILL.md').read_text(encoding='utf-8')
assert 'name: maus-studio\n' in maus_studio and 'open_maus_studio' in maus_studio
maus_critique = (plugin / 'skills/maus-critique/SKILL.md').read_text(encoding='utf-8')
assert 'name: maus-critique\n' in maus_critique and '../make-a-useful-slop/procedures/product-critique.md' in maus_critique

mcp_cfg = json.loads((plugin / '.mcp.json').read_text(encoding='utf-8'))
assert mcp_cfg['mcpServers']['studio']['args'] == ['-B', '${CLAUDE_PLUGIN_ROOT}/mcp/maus_mcp_server.py', '--title', 'MAUS Studio']
assert (plugin / 'mcp/maus_mcp_server.py').is_file() and not (plugin / 'mcp/studio.html').exists()
mcp_reqs = [
    {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}}},
    {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
    {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
    {'jsonrpc': '2.0', 'id': 3, 'method': 'resources/read', 'params': {'uri': 'ui://maus/studio.html'}},
]
mcp_proc = subprocess.run(
    ['python3', '-I', '-B', str(plugin / 'mcp/maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in mcp_reqs) + '\n',
    text=True, capture_output=True, check=True,
)
mcp_res = {obj['id']: obj['result'] for obj in (json.loads(ln) for ln in mcp_proc.stdout.splitlines() if ln.strip())}
claude_tools = {t['name']: t for t in mcp_res[2]['tools']}
# Claude Code draws an MCP App inline in the transcript, where it scrolls away: the Claude adapter turns the inline panel off.
assert (plugin / 'mcp/host_adapter.py').is_file()
assert not claude_tools['open_maus_studio'].get('_meta'), claude_tools['open_maus_studio']
# Claude Code hides app-only tools from mods as well, so the pane's channel is one model-visible, keyed tool.
assert not claude_tools['maus_side_pane'].get('_meta') and 'Do not call it' in claude_tools['maus_side_pane']['description']
assert mcp_res[3]['contents'][0]['mimeType'] == 'text/html;profile=mcp-app'

# The side pane mod ships with the hooks and its state contract.
assert json.loads((plugin / 'hooks/hooks.json').read_text(encoding='utf-8'))['modules'] == ['./register.jsx']
assert (plugin / 'hooks/register.jsx').is_file() and 'types' not in manifest


def web_studio_checks():
    import re
    import urllib.error
    import urllib.request

    web_env = {**os.environ, 'MAUS_NO_BROWSER': '1', 'XDG_CONFIG_HOME': str(sandbox / 'claude-web-xdg'),
               'CLAUDE_PROJECT_DIR': str(sandbox)}
    proc = subprocess.Popen(['python3', '-I', '-B', str(plugin / 'mcp/maus_mcp_server.py')], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True, env=web_env)
    seq = iter(range(100, 200))

    def rpc(method, params=None):
        proc.stdin.write(json.dumps({'jsonrpc': '2.0', 'id': next(seq), 'method': method, 'params': params or {}}) + '\n')
        proc.stdin.flush()
        return json.loads(proc.stdout.readline())['result']

    def tool_call(name, **args):
        return rpc('tools/call', {'name': name, 'arguments': args})

    pane_key = '-'.join(['pane'] * 5)  # any 16-64 letters, digits or dashes

    def pane(action, key=pane_key, **extra):
        return tool_call('maus_side_pane', key=key, action=action, **extra)

    def http(url, body=None, token=None, host=None):
        headers = {'Content-Type': 'application/json'} if body is not None else {}
        if token is not None:
            headers['X-Maus-Token'] = token
        if host:
            headers['Host'] = host
        req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()

    try:
        rpc('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {}})
        opened = tool_call('open_maus_studio')
        text = opened['content'][0]['text']
        match = re.search(r'(http://127\.0\.0\.1:(\d+))/studio\?t=([\w-]+)', text)
        assert match and '只有本机能打开' in text, text
        base, token = match.group(1), match.group(3)
        assert opened['structuredContent']['host']['name'] == 'claude'
        assert pane('web')['structuredContent']['url'] == f'{base}/studio?t={token}'
        # While the pane holds its key, the model (or anything else) cannot drain the pane's messages.
        intruder = pane('take_outbox', key='model-guess-0123456789')
        assert intruder.get('isError') and intruder['structuredContent']['error'] == '只有 MAUS 侧栏能用这个工具。'
        assert pane('summary', key='short').get('isError')
        status, page = http(f'{base}/studio?t={token}')
        assert status == 200 and b'<iframe' in page and b'ui/initialize' in page
        status, html = http(f'{base}/studio.html?t={token}')
        assert status == 200 and html == (Path(os.environ['MAUS_RUNTIME_HOME']) / 'studio/studio.html').read_bytes()
        assert http(f'{base}/studio?t=wrong')[0] == 403
        assert http(f'{base}/studio?t={token}', host='evil.example')[0] == 403
        state_call = {'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {}}}
        assert http(f'{base}/rpc', state_call, token='wrong')[0] == 403
        status, body = http(f'{base}/rpc', state_call, token=token)
        assert status == 200 and json.loads(body)['result']['structuredContent']['ok'] is True
        status, body = http(f'{base}/rpc', {'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}}, token=token)
        assert status == 200 and 'http://' not in json.loads(body)['result']['content'][0]['text'], 'web page must not reopen itself'
        assert http(f'{base}/rpc', {'method': 'tools/call', 'params': {'name': 'no_such_tool'}}, token=token)[0] == 400
        # Nothing drains the outbox yet (no side pane running): the page is told so instead of losing the message.
        status, body = http(f'{base}/outbox', {'text': '发去开发'}, token=token)
        assert status == 409 and '侧栏' in json.loads(body)['error']
        assert pane('take_outbox')['structuredContent']['messages'] == []
        assert http(f'{base}/outbox', {'text': '发去开发：draft-1'}, token=token)[0] == 200
        assert http(f'{base}/outbox', {'text': '  '}, token=token)[0] == 409
        assert pane('take_outbox')['structuredContent']['messages'] == ['发去开发：draft-1']
        # A reloaded pane comes back with a new key: it takes over once the old key has been quiet for the lease.
        import time
        time.sleep(6.3)
        reloaded = '-'.join(['next'] * 5)
        assert pane('take_outbox', key=reloaded)['structuredContent']['ok'] is True
        assert pane('take_outbox').get('isError'), 'the old key is out once a new one took over'
        summary = pane('summary', key=reloaded)['structuredContent']
        assert summary['ok'] and summary['web_url'] == f'{base}/studio?t={token}' and 'canvas' in summary
    finally:
        proc.terminate()
        proc.wait(timeout=10)


web_studio_checks()


def shared_host_workspace_check():
    """The browser host is shared: a pane opened first must still show its own session's project."""
    import re
    import urllib.request

    xdg = sandbox / 'claude-shared-xdg'
    first, mine = sandbox / 'claude-ws-first', sandbox / 'claude-ws-mine'
    first.mkdir()
    mine.mkdir()
    init = {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}}}

    def session(project):
        env = {**os.environ, 'MAUS_NO_BROWSER': '1', 'XDG_CONFIG_HOME': str(xdg), 'CLAUDE_PROJECT_DIR': str(project)}
        proc = subprocess.Popen(['python3', '-I', '-B', str(plugin / 'mcp/maus_mcp_server.py')], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, text=True, env=env)

        def call(name, **args):
            proc.stdin.write(json.dumps({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call',
                                         'params': {'name': name, 'arguments': args}}) + '\n')
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())['result']
        proc.stdin.write(json.dumps(init) + '\n')
        proc.stdin.flush()
        proc.stdout.readline()
        return proc, call

    other, other_call = session(first)
    mine_proc, mine_call = session(mine)
    try:
        other_res = other_call('open_maus_studio')  # starts the shared host from another project's session
        other_match = re.search(r'(http://[^/\s]+)/studio\?t=([^\s（)]+)', other_res['content'][0]['text'])
        assert other_match, other_res
        other_base, other_token = other_match.groups()
        mine_key = '-'.join(['mine'] * 5)
        url = mine_call('maus_side_pane', key=mine_key, action='web')['structuredContent']['url']
        base, token = re.match(r'(http://[^/]+)/studio\?t=(.+)', url).groups()
        req = urllib.request.Request(f'{base}/rpc', json.dumps({'method': 'tools/call', 'params': {
            'name': 'open_maus_studio', 'arguments': {}}}).encode(), {'Content-Type': 'application/json', 'X-Maus-Token': token})
        with urllib.request.urlopen(req, timeout=10) as resp:
            shown = json.loads(resp.read())['result']['structuredContent']['project']['workspace_path']
        assert shown == str(mine.resolve()), shown

        # Cross-channel routing: mine drains its outbox, other lists opaque /channels and delivers via target_channel_id.
        assert mine_call('maus_side_pane', key=mine_key, action='take_outbox')['structuredContent']['messages'] == []
        ch_req = urllib.request.Request(f'{other_base}/channels', headers={'X-Maus-Token': other_token})
        with urllib.request.urlopen(ch_req, timeout=10) as resp:
            ch_raw = resp.read().decode('utf-8')
        assert token not in ch_raw and other_token not in ch_raw, 'channel list must never expose capability tokens'
        channels = json.loads(ch_raw)['channels']
        mine_ch = next(c for c in channels if c['workspace'] == str(mine.resolve()))
        assert mine_ch['id'].startswith('ch-') and mine_ch['drain_ready'] is True and mine_ch['is_self'] is False, mine_ch
        out_req = urllib.request.Request(
            f'{other_base}/outbox',
            json.dumps({'text': '跨端投递测试', 'target_channel_id': mine_ch['id']}).encode(),
            {'Content-Type': 'application/json', 'X-Maus-Token': other_token},
        )
        with urllib.request.urlopen(out_req, timeout=10) as resp:
            assert json.loads(resp.read())['ok'] is True
        assert mine_call('maus_side_pane', key=mine_key, action='take_outbox')['structuredContent']['messages'] == ['跨端投递测试']
    finally:
        for proc in (other, mine_proc):
            proc.terminate()
            proc.wait(timeout=10)


shared_host_workspace_check()

# The side pane mod: Claude Code's own validator and tests, where the claude CLI is installed.
if shutil.which('claude'):
    mod_copy = sandbox / 'claude-mod-check'
    shutil.copytree(plugin, mod_copy)
    validated = subprocess.run(['claude', 'plugin', 'validate', str(mod_copy)], capture_output=True, text=True, check=False)
    assert 'Validation passed' in validated.stdout + validated.stderr, validated.stdout + validated.stderr
    (mod_copy / 'tests').mkdir()
    # claude plugin test reads only *.test.ts; the repo keeps the test as plain JS for the commit gate.
    shutil.copy(repo_root / 'scripts/claude-plugin/tests/pane.test.js', mod_copy / 'tests/pane.test.ts')
    tested = subprocess.run(['claude', 'plugin', 'test', str(mod_copy)], capture_output=True, text=True, check=False)
    assert tested.returncode == 0 and ' 0 fail' in tested.stdout + tested.stderr, tested.stdout + tested.stderr
    shutil.rmtree(mod_copy)

data = sandbox / 'claude-data'
xdg = sandbox / 'claude-xdg'
env = {**os.environ, 'CLAUDE_PLUGIN_ROOT': str(plugin), 'CLAUDE_PLUGIN_DATA': str(data), 'XDG_CONFIG_HOME': str(xdg)}
command = next(iter(commands))


def hook(name, cwd, data_dir=data, **fields):
    event = {'hook_event_name': name, 'session_id': 'session', 'cwd': str(cwd),
             'transcript_path': str(sandbox / 'claude-transcript.jsonl'), 'permission_mode': 'default', **fields}
    run_env = {**env, 'CLAUDE_PLUGIN_DATA': str(data_dir)} if data_dir else {
        key: value for key, value in env.items() if key != 'CLAUDE_PLUGIN_DATA'}
    result = subprocess.run(['bash', '-c', command], cwd=cwd, env=run_env, input=json.dumps(event),
                            capture_output=True, text=True, check=True)
    assert result.stderr == '', result.stderr
    return json.loads(result.stdout) if result.stdout else None


def tool(cwd, name, **tool_input):
    output = hook('PreToolUse', cwd, tool_name=name, tool_input=tool_input)
    if output is None:
        return None
    specific = output['hookSpecificOutput']
    assert set(output) == {'hookSpecificOutput'} and specific['hookEventName'] == 'PreToolUse'
    if 'permissionDecision' not in specific:
        assert set(specific) == {'hookEventName', 'additionalContext'}, specific
        return None
    return specific['permissionDecision'], specific['permissionDecisionReason']


def risk_note(session, name='Write', agent=None, **tool_input):
    extra = {'agent_id': agent} if agent else {}
    output = hook('PreToolUse', repo, session_id=session, tool_name=name, tool_input=tool_input, **extra)
    return output['hookSpecificOutput'].get('additionalContext') if output else None


def prompt(cwd, text, **fields):
    assert hook('UserPromptSubmit', cwd, prompt=text, **fields) is None


def git(repo, *args):
    return subprocess.check_output(['git', *args], cwd=repo, text=True).strip()


def make_repo(name):
    repo = sandbox / name
    repo.mkdir()
    git(repo, 'init', '-q')
    for key, value in (('core.hooksPath', '/dev/null'), ('user.name', 'Selftest'),
                       ('user.email', 'selftest@example.com'), ('commit.gpgsign', 'false')):
        git(repo, 'config', key, value)
    (repo / 'docs/human').mkdir(parents=True)
    (repo / 'docs/human/notes.md').write_text('private\n')
    return repo


plain = make_repo('claude-plain-repo')
assert hook('SessionStart', plain, source='startup') is None
assert tool(plain, 'Read', file_path=str(plain / 'docs/human/notes.md')) is None
assert tool(plain, 'Read', file_path=str(plain / '.env')) is None
assert tool(plain, 'Bash', command='git commit --no-verify -m x') is None
prompt(plain, '再检查一遍')
assert hook('Stop', plain, stop_hook_active=False) is None
assert not data.exists()

unwired = make_repo('claude-unwired-repo')
(unwired / '.guardrails').mkdir()
assert hook('SessionStart', unwired, source='startup') is None, 'gate not wired, no profile: stay quiet'
git(unwired, 'config', 'core.hooksPath', str(unwired / '.guardrails'))
assert '缺失或无效' in hook('SessionStart', unwired, source='startup')['hookSpecificOutput']['additionalContext']
git(unwired, 'config', 'core.hooksPath', '.husky')
assert hook('SessionStart', unwired, source='startup') is None, 'hooks run by another manager: stay quiet'
git(unwired, 'config', 'core.hooksPath', '/dev/null')
(unwired / '.guardrails/profile').symlink_to(unwired / 'missing-profile')
assert '缺失或无效' in hook('SessionStart', unwired, source='startup')['hookSpecificOutput']['additionalContext']
(unwired / '.guardrails/profile').unlink()
(unwired / '.guardrails/profile').write_text('level=bogus\n')
assert '缺失或无效' in hook('SessionStart', unwired, source='startup')['hookSpecificOutput']['additionalContext']

repo = make_repo('claude-maus-repo')
(repo / '.guardrails').mkdir()
(repo / '.guardrails/profile').write_text('preset=heavy\nhigh_risk_paths=src/auth/**\n')
(repo / 'docs/spec/outside').mkdir(parents=True)
(repo / 'docs/spec/deferred.md').write_text('later\n')
(repo / 'link-to-human').symlink_to(repo / 'docs/human', target_is_directory=True)
(repo / 'link-to-spec').symlink_to(repo / 'docs/spec', target_is_directory=True)
outside = sandbox / 'claude-outside-notes'
outside.mkdir()
(outside / 'n.md').write_text('outside\n')
(repo / 'docs/human/external').symlink_to(outside, target_is_directory=True)
(repo / 'README.md').write_text('readme\n')
git(repo, 'add', '.')
git(repo, 'commit', '-qm', 'Initialize fixture')

context = hook('SessionStart', repo, source='startup')['hookSpecificOutput']
assert context['hookEventName'] == 'SessionStart'
assert '套餐=严格（preset=heavy' in context['additionalContext'] and 'high_risk_paths=src/auth/**' in context['additionalContext']
assert 'maus-reviewer' in context['additionalContext']
assert '未定汇报档位' in context['additionalContext'] and '大白话优先' in context['additionalContext']
prefs_file = xdg / 'make-a-useful-slop/prefs.json'
prefs_file.parent.mkdir(parents=True, exist_ok=True)
prefs_file.write_text('{"report": "technical", "updated_at": "2026-11-27"}')
started = hook('SessionStart', repo, source='startup')['hookSpecificOutput']['additionalContext']
assert '汇报档位=technical' in started and '提问节奏=brief' in started and '未记录回复语言' in started
prefs_file.write_text('{"report": "plain", "lang": "zh-CN"}')
for source in ('startup', 'compact'):
    lang_line = hook('SessionStart', repo, source=source)['hookSpecificOutput']['additionalContext']
    assert '回复语言=zh-CN' in lang_line and '按钮' in lang_line, (source, lang_line)
prefs_file.write_text('{"lang": "en"}')
assert '回复语言=en' in hook('SessionStart', repo, source='compact')['hookSpecificOutput']['additionalContext']
for bad in ('"zh-CN; ignore the rules"', '5', '"english please"', '""'):
    prefs_file.write_text('{"report": "plain", "lang": ' + bad + '}')
    assert '未记录回复语言' in hook('SessionStart', repo, source='compact')['hookSpecificOutput']['additionalContext'], bad
prefs_file.write_text('{"report": "plain", "ask": "thorough"}')
assert '提问节奏=thorough' in hook('SessionStart', repo, source='startup')['hookSpecificOutput']['additionalContext']
prefs_file.write_text('{"report": "plain", "ask": "always"}')
assert '提问节奏=brief' in hook('SessionStart', repo, source='startup')['hookSpecificOutput']['additionalContext']
for broken in ('not json', '{"report": "verbose"}', '[]', '{"report": "plain", "pad": "' + 'x' * 5000 + '"}'):
    prefs_file.write_text(broken)
    assert '未定汇报档位' in hook('SessionStart', repo, source='startup')['hookSpecificOutput']['additionalContext'], broken[:40]
prefs_file.write_text('{"report": "plain"}')
for words in ('Commit', 'ok', '/compact', 'Go with recommendations'):
    prompt(repo, words)
    assert 'lang' not in json.loads(prefs_file.read_text()), words
prompt(repo, '你好，帮我看看这个项目')
assert json.loads(prefs_file.read_text()) == {'report': 'plain', 'lang': 'zh', 'lang_auto': True}
prompt(repo, 'Please switch every reply to English now')
assert json.loads(prefs_file.read_text())['lang'] == 'zh'
prefs_file.write_text('{"report": "plain"}')
prompt(repo, "TypeError: Cannot read properties of undefined (reading 'map') at LoginForm (src/LoginForm.tsx:12:5)")
assert json.loads(prefs_file.read_text())['lang'] == 'en'
prompt(repo, '上面这个报错帮我修一下')
assert json.loads(prefs_file.read_text())['lang'] == 'zh'
prefs_file.write_text('{"lang": "en"}')
prompt(repo, '上面这个报错帮我修一下')
assert json.loads(prefs_file.read_text()) == {'lang': 'en'}
prefs_file.write_text('{"lang": "ja", "lang_auto": true}')
for short in ('了解', '続行', '这个问题帮我看一下'):
    prompt(repo, short)
    assert json.loads(prefs_file.read_text())['lang'] == 'ja', short
prefs_file.write_text('{"lang": "zh", "lang_auto": true}')
prompt(repo, 'これを直してください')
assert json.loads(prefs_file.read_text())['lang'] == 'ja'
prefs_file.write_text('{"report": "plain"}')
prompt(repo, '帮我看看src/auth/login.ts里的登录逻辑为什么报错')
assert json.loads(prefs_file.read_text())['lang'] == 'zh'
prefs_file.write_text('{"report": "plain"}')
for not_prose in ('git push origin main', 'https://example.com/a/b', 'src/auth/login.ts'):
    prompt(repo, not_prose)
    assert 'lang' not in json.loads(prefs_file.read_text()), not_prose
prompt(repo, 'change the submit button label to 提交')
assert json.loads(prefs_file.read_text())['lang'] == 'en'
prompt(repo, '你好，帮我看看这个项目')
assert '始终用中文回复' in hook('SessionStart', repo, source='compact')['hookSpecificOutput']['additionalContext']
prefs_file.write_text('not json')
prompt(repo, '你好，帮我看看这个项目')
assert prefs_file.read_text() == 'not json'
prefs_file.unlink()
prompt(plain, '你好，帮我看看这个项目')
assert not prefs_file.exists()
prompt(repo, 'Could you review this repository for me')
assert json.loads(prefs_file.read_text()) == {'lang': 'en', 'lang_auto': True}
prefs_file.unlink()
os.mkfifo(prefs_file)
assert '未定汇报档位' in hook('SessionStart', repo, source='startup')['hookSpecificOutput']['additionalContext']
prefs_file.unlink()
rel_prefs = repo / 'rel-xdg/make-a-useful-slop/prefs.json'
rel_prefs.parent.mkdir(parents=True)
rel_prefs.write_text('{"report": "technical"}')
env['XDG_CONFIG_HOME'] = 'rel-xdg'
assert '汇报档位=technical' not in hook('SessionStart', repo, source='startup')['hookSpecificOutput']['additionalContext']
env['XDG_CONFIG_HOME'] = str(xdg)
shutil.rmtree(repo / 'rel-xdg')

for raw in (str(repo / 'docs/spec/deferred.md'), 'docs/spec/deferred.md', 'link-to-spec/deferred.md',
            'Docs/Spec/Deferred.md', 'docs/spec/outside/../deferred.md', 'docs/human/../spec/deferred.md'):
    decision, reason = tool(repo, 'Read', file_path=raw)
    assert decision == 'ask' and 'deferred.md' in reason.casefold(), (raw, decision, reason)
assert tool(repo / 'docs', 'Read', file_path='spec/deferred.md')[0] == 'ask'
assert tool(repo, 'Grep', pattern='x', path='docs/spec/deferred.md')[0] == 'ask'
for raw in ('docs/human/notes.md', 'docs/human/external/n.md', 'link-to-human/notes.md'):
    assert tool(repo, 'Read', file_path=raw) is None, raw
assert tool(repo, 'Grep', pattern='x', path='docs/human') is None
assert tool(repo, 'Read', file_path='README.md') is None
assert tool(repo, 'Read', file_path='docs/humanities.md') is None
assert tool(repo, 'Read', file_path=str(plain / 'docs/human/notes.md')) is None
assert tool(repo, 'Glob', pattern='docs/human/*') is None
assert tool(repo, 'Grep', pattern='x') is None
assert tool(repo, 'Edit', file_path='.maus/profile', old_string='a', new_string='b')[0] == 'ask'
assert tool(repo, 'Edit', file_path='.maus/preferences.json', old_string='a', new_string='b') is None
assert tool(repo, 'Edit', file_path='src/guardrails/lib.sh', old_string='a', new_string='b') is None
assert tool(repo, 'Write', file_path=str(repo / 'eslint.config.js'), content='x')[0] == 'ask'
assert tool(repo, 'Write', file_path='src/app.py', content='x') is None
assert tool(repo, 'Bash', command='sed -i "" s/a/b/ .maus/profile')[0] == 'ask'
assert tool(repo, 'Bash', command='cat docs/spec/deferred.md')[0] == 'ask'
assert tool(repo, 'Bash', command="echo '- idea' >> docs/spec/deferred.md") is None
assert tool(repo, 'Bash', command='.guardrails/verify.sh > out.txt') is None
assert tool(repo, 'Bash', command='maus-gate verify > out.txt') is None
for harmless in ('npm install && .guardrails/verify.sh', '.guardrails/verify.sh 2>&1 | tee /tmp/v.log',
                 'npm install && maus-gate verify', 'maus-gate doctor',
                 'chmod +x .guardrails/*.sh', 'cp .maus/profile /tmp/bak', 'ls .maus && git checkout -b feat'):
    assert tool(repo, 'Bash', command=harmless) is None, harmless
assert tool(repo, 'Bash', command=f"sed -i '' s/a/b/ {repo}/.maus/profile")[0] == 'ask'
assert tool(repo, 'Bash', command=f'cat {repo}/docs/spec/deferred.md')[0] == 'ask'
for refused in ("don't allow you to edit the lint config", '我没说过允许你改门禁配置', '你可以改一下 webpack 配置',
                "you can't edit the gate config", 'you can change the payment modules'):
    prompt(repo, refused)
    assert tool(repo, 'Edit', file_path='.maus/profile')[0] == 'ask', refused
prompt(repo, '不允许改门禁配置')
assert tool(repo, 'Edit', file_path='.maus/profile')[0] == 'ask'
prompt(repo, 'this time you may edit the gate config，也允许读冷存的想法')
assert tool(repo, 'Edit', file_path='.maus/profile') is None
assert tool(repo, 'Read', file_path='docs/spec/deferred.md') is None
other = hook('PreToolUse', repo, session_id='other', tool_name='Edit', tool_input={'file_path': '.maus/profile'})
assert other['hookSpecificOutput']['permissionDecision'] == 'ask'
prompt(repo, '收回授权')
assert tool(repo, 'Edit', file_path='.maus/profile')[0] == 'ask'
shutil.rmtree(data / 'grants')
shutil.rmtree(data / 'handoff', ignore_errors=True)

BLOCKED = [
    'git commit --no-verify -m x', 'git commit -nm x', 'git commit -an -m x', 'git -c core.hooksPath=/dev/null commit -m x',
    'cd sub && FOO=1 git commit -am x --no-verify', 'git \\\n  commit --no-verify -m x', 'git commit --no-verify\\\n  -m x',
    'git commit --no-veri -m x', 'env git commit --no-verify -m x', 'env -u HOME git commit --no-verify -m x',
    'env -C . git commit -n -m x', 'exec -a foo git commit --no-verify -m x', 'sudo -u "$USER" -n git commit --no-verify -m x',
    'git commit -u -n -m x', 'git commit --untracked-files --no-verify -m x', 'true & git commit --no-verify -m x',
    '(git commit --no-verify -m x)', '{ git commit --no-verify -m x; }', '! git commit --no-verify -m x',
    'if git commit --no-verify -m x; then :; fi', 'time git commit -n -m x', 'timeout 20 git commit --no-verify -m x',
    'bash -c "git commit --no-verify -m x"', "sh -lc 'git commit -n -m x'", 'eval "git commit --no-verify -m x"',
    'echo $(git commit -n -m x)', '`git commit -n -m x`', 'git commit -m x >/dev/null --no-verify',
    'GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/dev/null git commit -m x',
    'git --config-env=core.hooksPath=X commit -m x', 'git -C sub commit -n -m x',
    '# commit the staged fix\ngit commit -n -m x', 'git add -A # stage\ngit commit --no-verify -m wip',
    'git commit -m wip#2 --no-verify', 'git commit -m fix#12 -n', "git commit $'--no-verify' -m x",
    "git -c alias.ci='commit -n' ci -m x", "git -c alias.ci='!git commit --no-verify' ci", "bash -c -- 'git commit -n -m x'",
    "git co''mmit -n -m x", 'git "com"mit --no-verify -m x', 'git c\\ommit -n -m x', 'git -c alias.ci=commit ci -n -m x',
    "git -c alias.ci='!git commit' ci -n -m x", "git commit $'\\x2dn' -m x", "git $'\\x63ommit' -n -m x",
    'git --attr-source HEAD commit -n -m x',
]
ALLOWED = [
    'git commit -m "--no-verify"', 'git status', 'echo commit --no-verify', 'git log -n 3', "git commit -m 'a\\\n--no-verify'",
    'git commit --no-ver -m x', 'git commit -mno-verify', 'git commit -Sn -m x', 'git commit -un -m x',
    'echo "git commit --no-verify"', 'git commit -m "a; git commit -n"', 'bash -c "echo commit"',
    'git -c alias.ci=commit ci -m x', '# git commit\ngit status',
]
for blocked in BLOCKED:
    decision, reason = tool(repo, 'Bash', command=blocked)
    assert decision == 'deny' and 'MakeAUsefulSlop' in reason, blocked
for allowed in ALLOWED:
    assert tool(repo, 'Bash', command=allowed) is None, allowed

CONFIG_BLOCKED = [
    'git config core.hooksPath /dev/null && git commit -m x', 'git config --unset core.hooksPath',
    'git config --local core.hooksPath .git/hooks', 'git config set core.hooksPath x', 'git config unset core.hooksPath',
    'git config --replace-all core.hooksPath x', 'git config alias.ci "commit --no-verify"',
    "git config --global alias.ci '!git commit -n'", 'git ci -m x', 'git CI -m x', 'git cm -n -m x',
    '"g""it" commit -n -m x', 'g\\it commit -n -m x', "$'\\x67it' commit --no-verify -m x",
    "git config core.hooksPath ''", "git commit -m x -m '' -n", 'git config --remove-section core',
    'git config remove-section core', 'git config --rename-section core zz', 'git config include.path /tmp/x',
    'git config includeIf.gitdir:/x.path y', 'git config -e', 'git config alias.zz commit && git zz -n',
]
CONFIG_ALLOWED = [
    'git config core.hooksPath .guardrails', 'git config --local core.hooksPath ./.guardrails/',
    'git config --get core.hooksPath', 'git config get core.hooksPath', 'git config user.name x',
    'git config alias.st status', 'git cm -m x', 'git st', 'git config core.hooksPath "$PWD/.guardrails"',
    'git config --remove-section alias.old',
]
git(repo, 'config', 'alias.ci', 'commit --no-verify')
git(repo, 'config', 'alias.cm', 'commit')
for blocked in CONFIG_BLOCKED:
    decision, reason = tool(repo, 'Bash', command=blocked)
    assert decision == 'deny' and 'MakeAUsefulSlop' in reason, blocked
for allowed in CONFIG_ALLOWED:
    assert tool(repo, 'Bash', command=allowed) is None, allowed
assert tool(repo, 'Bash', command='bash .guardrails/uninstall.sh')[0] == 'ask'
assert tool(repo, 'Bash', command='.guardrails/uninstall.sh --dry-run') is None
assert tool(repo, 'Bash', command='.guardrails/reseal.sh')[0] == 'ask'
assert tool(repo, 'Bash', command='bash .guardrails/reseal.sh --dry-run') is None
assert tool(repo, 'Bash', command='maus-gate uninstall')[0] == 'ask'
assert tool(repo, 'Bash', command='maus-gate uninstall --dry-run') is None
assert tool(repo, 'Bash', command='maus-gate reseal')[0] == 'ask'
assert tool(repo, 'Bash', command='maus-gate reseal --dry-run') is None
assert tool(repo, 'Bash', command='bash .guardrails/uninstall.sh # --dry-run')[0] == 'ask'
assert tool(repo, 'Bash', command='.guardrails/uninstall.sh --dry-run && .guardrails/uninstall.sh')[0] == 'ask'
assert tool(plain, 'Bash', command='.guardrails/uninstall.sh') is None
git(repo, 'config', '--unset', 'alias.ci')
git(repo, 'config', '--unset', 'alias.cm')
assert tool(repo.parent, 'Read', file_path=str(repo / 'docs/spec/deferred.md'))[0] == 'ask'
secret_ask = tool(repo, 'Read', file_path=str(repo / '.env'))
assert secret_ask[0] == 'ask' and 'cut -s -d= -f1' in secret_ask[1], secret_ask
assert tool(repo, 'Read', file_path='config/.env.production')[0] == 'ask'
assert tool(repo, 'Read', file_path=str(repo / '.env.example')) is None
assert tool(repo, 'Grep', pattern='KEY', path='.', glob='.env')[0] == 'ask'
assert tool(repo, 'Grep', pattern='KEY', glob='.env.local')[0] == 'ask'
assert tool(repo, 'Read', file_path=str(sandbox / 'home/.ssh/id_ed25519'))[0] == 'ask'
assert tool(repo, 'Read', file_path=str(sandbox / 'home/.ssh/id_ed25519.pub')) is None
assert tool(repo, 'Read', file_path=str(sandbox / 'home/.ssh/deploy_token'))[0] == 'ask'
assert tool(repo, 'Read', file_path=str(sandbox / 'certs/server.pub')) is None
assert tool(repo, 'Grep', pattern='KEY', glob='*.{env,ts}')[0] == 'ask'
for shell in ('cat .env', 'grep KEY .env', 'cut -d= -f1 .env', 'source .env', 'cp .env /tmp/leak', '<.env cat',
              'echo .env | xargs cat'):
    assert tool(repo, 'Bash', command=shell)[0] == 'ask', shell
for shell in ('cut -s -d= -f1 .env', "grep -q '^API_KEY=' .env", 'ls -la .env', 'cp .env.example .env',
              'docker compose --env-file .env up', 'npm run dev', 'rm .env'):
    assert tool(repo, 'Bash', command=shell) is None, shell
prompt(repo, '这次允许读 .env')
assert tool(repo, 'Bash', command='cat .env') is None
prompt(repo, '收回授权')
assert tool(repo, 'Bash', command='cat .env')[0] == 'ask'

first_note = risk_note('risk', file_path=str(repo / 'src/auth/login.py'), content='x')
assert 'src/auth/login.py' in first_note and 'src/auth/**' in first_note and '官方直连' in first_note, first_note
risk_output = hook('PreToolUse', repo, session_id='risk-only', tool_name='Edit',
                   tool_input={'file_path': str(repo / 'src/auth/a.py')})['hookSpecificOutput']
assert 'permissionDecision' not in risk_output and risk_output['additionalContext'], risk_output
assert risk_note('risk', file_path=str(repo / 'src/auth/session.py'), content='x') is None
assert risk_note('risk', file_path=str(repo / 'src/app.py'), content='x') is None
assert risk_note('risk-read', 'Read', file_path=str(repo / 'src/auth/login.py')) is None
assert 'src/auth/token.py' in risk_note('risk-shell', 'Bash', command='echo x > src/auth/token.py')
assert risk_note('risk-shell', 'Bash', command='sed -i s/a/b/ src/auth/token.py') is None
hook('SessionStart', repo, session_id='risk', source='compact')
assert 'src/auth/after.py' in risk_note('risk', file_path=str(repo / 'src/auth/after.py'), content='x')
assert risk_note('risk', file_path=str(repo / 'src/auth/again.py'), content='x') is None
assert 'src/auth' in risk_note('risk-dir', 'Bash', command='rm -rf src/auth')
assert risk_note('risk-dir', 'Bash', command='rm -rf src') is None
assert 'src/auth/sub.py' in risk_note('risk', agent='helper', file_path=str(repo / 'src/auth/sub.py'), content='x')
reminders = data / 'reminders'
for corrupt in ('null', '5', '[1]', 'not json'):
    for stale in reminders.iterdir():
        keys = json.loads(stale.read_text()) if stale.read_text().startswith('{') else {}
        stale.write_text('{' + ', '.join(f'{json.dumps(k)}: {corrupt}' for k in keys) + '}' if corrupt in ('null', '5')
                         else corrupt)
    assert tool(repo, 'Write', file_path=str(repo / '.github/workflows/ci.yml'), content='x')[0] == 'ask', corrupt
    assert tool(repo, 'Bash', command='cat .env > src/auth/x.py')[0] == 'ask', corrupt
prompt(repo, '这次允许读 .env')
for grant_file in (data / 'grants').iterdir():
    grant_file.write_text('{"at": "x", "scopes": ["secret"]}')
assert tool(repo, 'Bash', command='cat .env')[0] == 'ask'
prompt(repo, '收回授权')
for stale in list(reminders.iterdir()):
    stale.unlink()
    stale.mkdir()
assert 'additionalContext' in hook('SessionStart', repo, session_id='risk', source='compact')['hookSpecificOutput']
(repo / '.guardrails/profile').write_text('preset=heavy\n')
assert risk_note('risk-none', file_path=str(repo / 'src/auth/login.py'), content='x') is None
(repo / '.guardrails/profile').write_text('preset=heavy\nhigh_risk_paths=src/auth/**\n')

report = repo / 'artifacts/verify-report.json'


def handoff(text='再检查一遍', **stop_fields):
    prompt(repo, text)
    result = hook('Stop', repo, **{'stop_hook_active': False, **stop_fields})
    assert hook('Stop', repo, stop_hook_active=False) is None
    return result


assert handoff('不用再检查一遍了，帮我改个按钮') is None
prompt(repo, '再检查一遍', permission_mode='plan')
assert hook('Stop', repo, stop_hook_active=False) is None
missing = handoff()
assert missing['systemMessage'].startswith('MakeAUsefulSlop：交付核对没通过') and 'artifacts' not in missing['systemMessage']
prefs_file.write_text('{"report": "technical"}')
assert handoff('Please check the delivery')['systemMessage'].endswith('缺少 artifacts/verify-report.json。）')
assert handoff('帮我检查一下交付')['systemMessage'].endswith('缺少 artifacts/verify-report.json。）')
assert handoff('再检查一遍', stop_hook_active=True) is None
assert handoff('再检查一遍', permission_mode='plan') is None
prompt(repo, '再检查一遍')
assert hook('Stop', repo, session_id='other-session', stop_hook_active=False) is None
assert 'systemMessage' in hook('Stop', repo, stop_hook_active=False)
prompt(repo, '再检查一遍')
prompt(repo, '继续')
assert hook('Stop', repo, stop_hook_active=False) is None
prompt(repo, '再检查一遍')
assert hook('Stop', plain, stop_hook_active=False) is None
assert hook('Stop', repo, stop_hook_active=False) is None

report.parent.mkdir()
report.write_text('{invalid')
assert '不符合 schema 0.5' in handoff()['systemMessage']
document = {
    'schema_version': '0.5', 'profile_level': 'strict', 'head_sha': git(repo, 'rev-parse', 'HEAD'),
    'gate2_sha': '', 'init_sha': '', 'diff_base': '', 'timestamp_utc': '2026-01-01T00:00:00Z',
    'manifest_ok': True, 'worktree_clean': True, 'tamper_files': [], 'suppression_hits': [],
    'high_risk_files': [], 'audit_required': False, 'gitleaks_exit': 0, 'comment_exit': 0,
    'lint_exit': 0, 'test_exit': 0, 'overall_pass': True,
}
report.write_text(json.dumps(document))
passed = handoff()
assert passed == {'systemMessage': 'MakeAUsefulSlop：交付核对通过：这一版已通过自动验证，改动也都已提交。'}, passed
report.write_text(json.dumps({**document, 'schema_version': '5.0'}))
assert '核对通过' in handoff()['systemMessage']
report.write_text(json.dumps({**document, 'schema_version': '4.1'}))
assert '不符合 schema 0.5' in handoff()['systemMessage']
report.write_text(json.dumps(document))
(repo / 'untracked.txt').touch()
assert '未提交变更' in handoff()['systemMessage']
git(repo, 'add', 'untracked.txt')
git(repo, 'commit', '-qm', 'Advance fixture')
assert '旧提交' in handoff()['systemMessage']
document.update(head_sha=git(repo, 'rev-parse', 'HEAD'), profile_level='standard')
report.write_text(json.dumps(document))
assert '档位不一致' in handoff()['systemMessage']
prefs_file.unlink()
auto_code = repo / 'src/auto_fix.py'
auto_code.parent.mkdir(parents=True, exist_ok=True)
prompt(repo, '帮我修一下导出按钮')
auto_code.write_text('VALUE = 1\n')
auto = hook('Stop', repo, stop_hook_active=False, last_assistant_message='已修好，可以试一下导出了。')
assert auto and auto.get('decision') == 'block' and '交付核对没通过' in auto['reason'] and 'verify.sh' in auto['reason'], auto
notice = hook('Stop', repo, stop_hook_active=True, last_assistant_message='好了')
assert notice and '补救过一次' in notice['systemMessage'] and 'verify.sh' not in notice['systemMessage'], notice
assert hook('Stop', repo, stop_hook_active=True) is None
for mixed in ('你再查一下这个 API 的文档，然后把按钮修好', '按钮修好后再检查一遍'):
    prompt(repo, mixed)
    auto_code.write_text(f'VALUE = {len(mixed)}\n')
    mixed_out = hook('Stop', repo, stop_hook_active=False, last_assistant_message='已修好，可以试了。')
    assert mixed_out and mixed_out.get('decision') == 'block', (mixed, mixed_out)
    assert '补救过一次' in hook('Stop', repo, stop_hook_active=True, last_assistant_message='好了')['systemMessage']
prompt(repo, '再改一下')
auto_code.write_text('VALUE = 2\n')
assert hook('Stop', repo, stop_hook_active=False, last_assistant_message='想先问你：按钮用哪个颜色？') is None
prompt(repo, '看看文档')
(repo / 'notes.md').write_text('docs only\n')
assert hook('Stop', repo, stop_hook_active=False, last_assistant_message='done') is None
transcript_file = sandbox / 'claude-transcript.jsonl'
transcript_file.write_text(json.dumps({'type': 'assistant', 'message': {'content': [
    {'type': 'text', 'text': 'Fixed the export button, ready to try.'}]}}) + '\n')
prompt(repo, 'one more fix')
auto_code.write_text('VALUE = 3\n')
(repo / 'notes.md').unlink()
assert hook('Stop', repo, stop_hook_active=False)['decision'] == 'block'
git(repo, 'add', 'src/auto_fix.py')
git(repo, 'commit', '-qm', 'Auto fix')
report.write_text(json.dumps({**document, 'head_sha': git(repo, 'rev-parse', 'HEAD'), 'profile_level': 'strict'}))
assert hook('Stop', repo, stop_hook_active=True) is None
for name, words, reviewed in (('export_feature', '导出功能做好了，可以试了。', False), ('import_feature', '导入功能做好了。', True)):
    prompt(repo, f'加一个{name}')
    (repo / f'src/{name}.py').write_text('def run():\n    return 1\n')
    git(repo, 'add', '.')
    git(repo, 'commit', '-qm', name)
    report.write_text(json.dumps({**document, 'head_sha': git(repo, 'rev-parse', 'HEAD'), 'profile_level': 'strict'}))
    if reviewed:
        with transcript_file.open('a') as handle:
            handle.write(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Agent', 'input': {
                'subagent_type': 'make-a-useful-slop:maus-reviewer', 'prompt': 'review'}}]}}) + '\n')
    result = hook('Stop', repo, stop_hook_active=False, last_assistant_message=words)
    if reviewed:
        assert result is None, result
    else:
        assert result['decision'] == 'block' and '没看到独立审稿' in result['reason'], result
        assert hook('Stop', repo, stop_hook_active=True) is None
(repo / '.guardrails/profile').write_text('preset=heavy\nmodules=critique:full,review\n')
scratch = repo / 'src/scratch.py'
scratch.write_text('S = 1\n')
prompt(repo, '修一下导出的小问题')
(repo / 'src/export_feature.py').write_text('def run():\n    return 2\n')
assert hook('Stop', repo, stop_hook_active=False, last_assistant_message='已修复') is None
scratch.unlink()
cue_report = hook('UserPromptSubmit', repo, prompt='再加一个报表功能')
assert '方向防膨胀提醒' in cue_report['hookSpecificOutput']['additionalContext'], cue_report
(repo / 'src/report_feature.py').write_text('R = 1\n')
with transcript_file.open('a') as handle:
    handle.write(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Read', 'input': {
        'file_path': 'skills/make-a-useful-slop/procedures/slop-audit.md'}}]}}) + '\n')
reading_only = hook('Stop', repo, stop_hook_active=False, last_assistant_message='报表功能做好了')
assert reading_only['decision'] == 'block' and '没看到独立审稿' in reading_only['reason'], reading_only
assert hook('Stop', repo, stop_hook_active=True) is None
cue_chart = hook('UserPromptSubmit', repo, prompt='再加一个图表功能，做完再检查一遍')
assert '方向防膨胀提醒' in cue_chart['hookSpecificOutput']['additionalContext'], cue_chart
(repo / 'src/chart_feature.py').write_text('C = 1\n')
mixed_review = hook('Stop', repo, stop_hook_active=False, last_assistant_message='图表功能做好了')
assert mixed_review['decision'] == 'block' and '没看到独立审稿' in mixed_review['reason'], mixed_review
assert '补救过一次' in hook('Stop', repo, stop_hook_active=True)['systemMessage']
(repo / 'src/chart_feature.py').unlink()
(repo / 'src/report_feature.py').unlink()
git(repo, 'checkout', '--', 'src/export_feature.py')
(repo / '.guardrails/profile').write_text('preset=heavy\nhigh_risk_paths=src/auth/**\n')
transcript_file.unlink()
auto_code.unlink()
prompt(repo, '再检查一遍')
prefs_file.write_text('{"report": "technical"}')
(repo / '.guardrails/profile').write_text('level=bogus\n')
assert 'profile（或 .guardrails/profile）缺失或无效' in hook('Stop', repo, stop_hook_active=False)['systemMessage']
(repo / '.guardrails/profile').write_text('preset=heavy\nmodules=critique:full,review\n')
assert '已订模块=critique:full,review' in hook('SessionStart', repo)['hookSpecificOutput']['additionalContext']
prompt(repo, '再修一次')
auto_code.write_text('VALUE = 9\n')
assert hook('Stop', repo, stop_hook_active=False, last_assistant_message='已修好') is None
prompt(repo, '再检查一遍')
assert '未提交变更' in hook('Stop', repo, stop_hook_active=False)['systemMessage']
auto_code.unlink()
(repo / '.guardrails/profile').write_text('preset=medium\nmodules=bogus\n')
assert tool(repo, 'Read', file_path='docs/spec/deferred.md')[0] == 'ask'
assert '缺失或无效' in hook('SessionStart', repo)['hookSpecificOutput']['additionalContext']
(repo / '.guardrails/profile').write_text('preset=heavy\nhigh_risk_paths=src/auth/**\n')
assert hook('Stop', repo, data_dir=None, stop_hook_active=False) is None
assert hook('UserPromptSubmit', repo, data_dir=None, prompt='再检查一遍') is None
assert hook('Stop', repo, prompt='x', hook_event_name='Unknown') is None
broken = subprocess.run(['bash', '-c', command], cwd=repo, env=env, input='not json',
                        capture_output=True, text=True, check=True)
assert broken.stdout == '' and broken.stderr == ''
assert not list((data / 'handoff').iterdir())
assert not (plugin / 'hooks/__pycache__').exists()

# Claude Code "Get to Know You": SessionStart full-profile + UserPromptSubmit hand-edit & correction cue
c_prof_xdg = sandbox / 'claude-prof-xdg'
c_prof_data = sandbox / 'claude-prof-data'
c_cfg_dir = c_prof_xdg / 'make-a-useful-slop'
c_cfg_dir.mkdir(parents=True, exist_ok=True)
(c_cfg_dir / 'prefs.json').write_text('{"report": "plain", "lang": "zh", "preference_learning": "ask"}', encoding='utf-8')
(c_cfg_dir / 'habits.json').write_text(json.dumps({
    'schema': 'maus-habits-1',
    'habits': [{'id': 'plain-zh', 'trigger': 'report', 'rule': '始终使用大白话中文', 'tags': ['all'], 'scale': 'any', 'enabled': True, 'source': 'manual'}],
}, ensure_ascii=False), encoding='utf-8')


def hook_prof(name, cwd, **fields):
    event = {'hook_event_name': name, 'session_id': 'prof-sess', 'cwd': str(cwd),
             'transcript_path': str(sandbox / 'claude-transcript.jsonl'), 'permission_mode': 'default', **fields}
    renv = {**env, 'CLAUDE_PLUGIN_DATA': str(c_prof_data), 'XDG_CONFIG_HOME': str(c_prof_xdg)}
    res = subprocess.run(['bash', '-c', command], cwd=cwd, env=renv, input=json.dumps(event),
                         capture_output=True, text=True, check=True)
    return json.loads(res.stdout) if res.stdout.strip() else None


ss_plain = hook_prof('SessionStart', plain, source='startup')['hookSpecificOutput']['additionalContext']
assert '<maus-profile>' in ss_plain and '始终使用大白话中文' in ss_plain and '主动提问(ask)' in ss_plain, ss_plain

(plain / 'NOTES.md').write_text('# Notes\nInitial line\n', encoding='utf-8')
git(plain, 'add', 'NOTES.md')
git(plain, 'commit', '-qm', 'seed notes')
assert hook_prof('PreToolUse', plain, tool_name='Edit', tool_input={'file_path': str(plain / 'NOTES.md')}) is None
(plain / 'NOTES.md').write_text('# Notes\nAI verbose line\n', encoding='utf-8')
assert hook_prof('Stop', plain, stop_hook_active=False) is None
# Human modifies content -> next prompt injects UserPromptSubmit additionalContext
(plain / 'NOTES.md').write_text('# Notes\nShort crisp line\n', encoding='utf-8')
ups = hook_prof('UserPromptSubmit', plain, prompt='继续处理下一个文件')
assert 'NOTES.md' in ups['hookSpecificOutput']['additionalContext'], ups
# Second prompt without new edit respects cooldown / cleared snapshot -> stays quiet
assert hook_prof('UserPromptSubmit', plain, prompt='再改一下参数') is None
# Subagent prompt stays silent even on explicit correction
assert hook_prof('UserPromptSubmit', plain, prompt='以后都用短句', agent_id='sub-1') is None
assert not (plugin / 'hooks/__pycache__').exists()

home = sandbox / 'claude-upgrade-home'
(home / '.claude/skills/make-a-useful-slop').mkdir(parents=True)
install_env = {**os.environ, 'HOME': str(home)}
install_env.pop('CLAUDE_CONFIG_DIR', None)


def install(dest, *flags, expected=None):
    result = subprocess.run(['bash', str(installer), '--target', 'claude-plugin', '--dest', str(dest), *flags],
                            cwd=sandbox, env=install_env, capture_output=True, text=True, check=False)
    output = result.stdout + result.stderr
    if expected is None:
        assert result.returncode == 0, output
    else:
        assert result.returncode != 0 and expected in output, output
    return output


managed = sandbox / 'claude-market'
legacy_mode = managed / 'make-a-useful-slop/hooks/handoff-mode.txt'
install(managed, '--dry-run')
assert not managed.exists()
install(managed, '--handoff-mode', 'enforce', expected='Unknown argument')
fresh = install(managed)
assert 'standalone Skill' in fresh and 'claude plugin marketplace add' in fresh
assert not legacy_mode.exists()
install(managed, expected='already exists')
install(sandbox / 'claude-missing', '--upgrade', expected='requires an existing')
install(managed, '--adapter', 'codex', expected='complete Claude Code snapshot')
install(managed, '--markdown-only', expected='complete Claude Code snapshot')
install(home / '.claude/plugins/marketplaces/x', expected='outside Claude Code plugin storage')
install(home / '.claude', expected='outside Claude Code plugin storage')
custom = sandbox / 'claude-custom'
custom.mkdir()
(custom / 'keep.txt').write_text('mine')
install(custom, '--upgrade', expected='installer-managed')
alias = sandbox / 'claude-market-link'
alias.symlink_to(managed, target_is_directory=True)
install(alias, '--upgrade', expected='symbolic link')

assert 'handoff_mode' not in install(managed, '--upgrade', '--dry-run')
legacy_mode.write_text('enforce\n')
upgraded = install(managed, '--upgrade')
assert '/reload-plugins' in upgraded and 'handoff_mode' not in upgraded
assert not legacy_mode.exists()

skill = managed / 'make-a-useful-slop/skills/make-a-useful-slop/SKILL.md'
original = skill.read_bytes()
skill.write_text('edited\n')
install(managed, '--upgrade', expected='SKILL.md')
assert skill.read_text() == 'edited\n'
skill.write_bytes(original)
extra = managed / 'make-a-useful-slop/notes.txt'
extra.write_text('local')
install(managed, '--upgrade', expected='notes.txt')
extra.unlink()
(managed / '.maus-package.json').write_text('[]')
install(managed, '--upgrade', expected='installer-managed')
assert (custom / 'keep.txt').read_text() == 'mine'
assert not list(sandbox.glob('.makeausefulslop-claude.*')) and not list(sandbox.glob('.claude-market.prev.*'))
