import importlib
import json
import os
import py_compile
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

marketplace, sandbox = map(Path, sys.argv[1:])
installer = Path(__file__).resolve().parents[2] / 'scripts/install-skill.sh'
version = (installer.parents[1] / 'src/guardrails/VERSION').read_text().strip()
assert json.loads((marketplace / 'make-a-useful-slop/.codex-plugin/plugin.json').read_text())['version'] == version
codex_upgrade = (marketplace / 'make-a-useful-slop/skills/maus-upgrade/SKILL.md').read_text(encoding='utf-8')
assert 'name: maus-upgrade\n' in codex_upgrade and '../make-a-useful-slop/procedures/upgrade.md' in codex_upgrade
home = sandbox / 'codex-upgrade-home'
codex_home = home / 'custom-codex'
codex_home.mkdir(parents=True)
user_config = codex_home / 'config.toml'
user_config.write_text('[plugins."make-a-useful-slop@make-a-useful-slop-local"]\nenabled = false\n')
cache = codex_home / 'plugins/cache/make-a-useful-slop-local/make-a-useful-slop/local'
cache.mkdir(parents=True)
plugin_data = sandbox / 'codex-upgrade-data'
plugin_data.mkdir()
user_prefs = home / '.config/make-a-useful-slop/plugin-prefs.json'
user_prefs.parent.mkdir(parents=True)
sentinels = {user_config: user_config.read_bytes(), user_prefs: b'{"codex":"declined"}',
             cache / 'cached': b'cached', plugin_data / 'state': b'state'}
for path, content in sentinels.items():
    path.write_bytes(content)
upgrade_env = {**os.environ, 'HOME': str(home), 'CODEX_HOME': str(codex_home),
               'XDG_CONFIG_HOME': str(home / '.config'), 'PLUGIN_DATA': str(plugin_data)}


def install_args(dest, *flags):
    return ['bash', str(installer), '--target', 'codex-plugin', '--dest', str(dest), *flags]


def package(dest, *flags, expected=None):
    result = subprocess.run(install_args(dest, *flags), check=False, env=upgrade_env, cwd=sandbox,
                            capture_output=True, text=True)
    output = result.stdout + result.stderr
    if expected is None:
        assert result.returncode == 0, output
    else:
        assert result.returncode != 0 and expected in output, output
    return output


sys.path.insert(0, str(installer.parent / 'codex-plugin'))
packager = importlib.import_module('package_marketplace')


def reseal(plugin):
    names, _ = packager.package_inventory(plugin)
    (plugin / '.maus-package.json').write_text(json.dumps(packager.checksums(plugin, names)))


legacy = sandbox / 'older marketplace'
shutil.copytree(marketplace, legacy)
legacy_plugin = legacy / 'make-a-useful-slop'
legacy_marker = legacy_plugin / '.maus-package.json'
core = legacy_plugin / 'hooks/handoff_core.py'
core.write_text('# Legacy embedded runtime\n')
py_compile.compile(str(core), doraise=True)
bytecode_dir = core.parent / '__pycache__'
legacy_hook = legacy_plugin / 'hooks/handoff.py'
legacy_hook.write_text('# Hook implementation from an older checkout\n')
hook_config = legacy_plugin / 'hooks/hooks.json'
new_hook_config = hook_config.read_bytes()
hook_config.write_bytes(new_hook_config.replace(b'python3 -B ', b'python3 '))
legacy_skill = legacy_plugin / 'skills/make-a-useful-slop/SKILL.md'
legacy_skill.write_text('Skill snapshot from an older checkout\n')
reseal(legacy_plugin)
older_marker = legacy_marker.read_bytes()
legacy_index = legacy / '.agents/plugins/marketplace.json'
catalog = json.loads(legacy_index.read_text())
catalog['plugins'][0]['source'] = './make-a-useful-slop'
catalog['plugins'][0]['policy'] = {'installation': 'NOT_AVAILABLE', 'authentication': 'ON_INSTALL'}
catalog['plugins'].append({'name': 'custom', 'source': './custom'})
catalog['interface']['displayName'] = 'My Marketplace'
legacy_index.write_text(json.dumps(catalog, indent=4) + '\n')
index_bytes = legacy_index.read_bytes()
index_inode = legacy_index.stat().st_ino
custom = legacy / 'custom'
custom.mkdir()
(custom / 'sentinel').write_text('Other plugin data')

loose = codex_home / 'skills/make-a-useful-slop'
loose.parent.mkdir()
loose.symlink_to(home / 'old-skill')
preview = package(legacy.name, '--upgrade', '--dry-run')
assert 'operation=upgrade' in preview and 'may shadow' in preview and str(loose) in preview, preview
assert legacy_marker.read_bytes() == older_marker
assert not (sandbox / 'missing-parent').exists()
package('missing-parent/fresh', '--dry-run')
assert not (sandbox / 'missing-parent').exists()
package(legacy, expected='already exists')
package('does-not-exist', '--upgrade', expected='requires an existing')
package(custom, '--upgrade', expected='Expected an installer-managed')
package(cache, '--upgrade', expected='registered local marketplace source')

alias = sandbox / 'marketplace-link'
alias.symlink_to(legacy, target_is_directory=True)
package(alias, '--upgrade', expected='symbolic link')
catalog['plugins'].append({'name': 'other', 'source': './make-a-useful-slop'})
legacy_index.write_text(json.dumps(catalog))
package(legacy, '--upgrade', expected='shares the Codex plugin directory')
legacy_index.write_bytes(index_bytes)
original_hook = legacy_hook.read_bytes()
legacy_hook.unlink()
legacy_hook.symlink_to(custom / 'sentinel')
package(legacy, '--upgrade', expected='Unsupported file or link')
legacy_hook.unlink()
legacy_hook.write_bytes(original_hook)
unpackaged = legacy_plugin / 'notes.txt'
unpackaged.write_text('Local changes')
package(legacy, '--upgrade', expected='notes.txt')
assert unpackaged.read_text() == 'Local changes'
unpackaged.unlink()
unpackaged_cache = bytecode_dir / 'notes.txt'
unpackaged_cache.write_text('Local cache data')
package(legacy, '--upgrade', expected='notes.txt')
unpackaged_cache.unlink()
original_hook_config = hook_config.read_bytes()
custom_hooks = json.loads(original_hook_config)
custom_hooks['hooks']['Stop'][0]['hooks'][0]['timeout'] = 45
hook_config.write_text(json.dumps(custom_hooks))
package(legacy, '--upgrade', expected='hooks/hooks.json')
assert json.loads(hook_config.read_text()) == custom_hooks
hook_config.write_bytes(original_hook_config)

failing_bin = sandbox / 'codex-staging-failure-bin'
failing_bin.mkdir()
failing_cp = failing_bin / 'cp'
failing_cp.write_text('#!/bin/bash\ncase "$1" in\n  */launcher.py) exit 77 ;;\nesac\nexec /bin/cp "$@"\n')
failing_cp.chmod(0o755)
failed = subprocess.run(install_args(legacy, '--upgrade'), check=False, cwd=sandbox,
                        env={**upgrade_env, 'PATH': f'{failing_bin}{os.pathsep}{upgrade_env["PATH"]}'},
                        capture_output=True, text=True)
assert failed.returncode == 77, failed.stdout + failed.stderr
assert legacy_hook.read_text() == '# Hook implementation from an older checkout\n'
assert legacy_marker.read_bytes() == older_marker

(legacy_plugin / '.DS_Store').write_bytes(b'finder')
updated = package(legacy, '--upgrade')
assert 'review Hook trust again' in updated, updated
assert not (legacy_plugin / '.DS_Store').exists()
assert legacy_marker.read_bytes() != older_marker and not (legacy_plugin / 'hooks/handoff_core.py').exists()
assert not bytecode_dir.exists()
assert legacy_hook.read_bytes() == (marketplace / 'make-a-useful-slop/hooks/handoff.py').read_bytes()
assert legacy_index.read_bytes() == index_bytes and legacy_index.stat().st_ino == index_inode
assert (custom / 'sentinel').read_text() == 'Other plugin data'

unmanaged = sandbox / 'unmanaged marketplace'
shutil.copytree(marketplace, unmanaged)
(unmanaged / 'make-a-useful-slop/.maus-package.json').unlink()
package(unmanaged, '--upgrade', expected='predates managed upgrades')
assert all(path.read_bytes() == content for path, content in sentinels.items())

hook_config.write_text(json.dumps(custom_hooks))
package(legacy, '--upgrade', expected='hooks/hooks.json')
hook_config.write_bytes(new_hook_config)
package(legacy, '--upgrade')

concurrent = sandbox / 'concurrent-marketplace'
for flags, statuses in [((), [0, 1]), (('--upgrade',), [0, 0])]:
    jobs = [subprocess.Popen(install_args(concurrent, *flags), env=upgrade_env, cwd=sandbox,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    messages = [job.communicate() for job in jobs]
    assert sorted(job.returncode for job in jobs) == statuses, messages
assert (concurrent / 'make-a-useful-slop/.maus-package.json').is_file()
assert not list(sandbox.glob('.makeausefulslop-marketplace.*'))

index = json.loads((marketplace / '.agents/plugins/marketplace.json').read_text())
plugin = marketplace / index['plugins'][0]['source']['path']
manifest = json.loads((plugin / '.codex-plugin/plugin.json').read_text())
assert manifest['name'] == 'make-a-useful-slop'
assert manifest['mcpServers'] == './.mcp.json'
codex_mcp = json.loads((plugin / '.mcp.json').read_text(encoding='utf-8'))
assert codex_mcp['mcpServers']['studio']['args'] == ['-B', str((plugin / 'mcp/maus_mcp_server.py').resolve()), '--title', 'MAUS Studio']
assert (plugin / 'mcp/maus_mcp_server.py').is_file() and not (plugin / 'mcp/studio.html').exists()
codex_studio = (plugin / 'skills/maus-studio/SKILL.md').read_text(encoding='utf-8')
assert 'name: maus-studio\n' in codex_studio and 'open_maus_studio' in codex_studio
for shortcut in ('maus-critique', 'maus-new-style', 'maus-onboarding', 'maus-studio', 'maus-tools', 'maus-upgrade'):
    skill = (plugin / 'skills' / shortcut / 'SKILL.md').read_text(encoding='utf-8')
    assert f'# ${shortcut}\n' in skill and f'# /{shortcut}\n' not in skill
codex_adapter = (plugin / 'skills/make-a-useful-slop/adapters/codex.md').read_text(encoding='utf-8')
assert '$maus-studio' in codex_adapter
mcp_reqs = [
    {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}}},
    {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
    {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
    {'jsonrpc': '2.0', 'id': 3, 'method': 'resources/read', 'params': {'uri': 'ui://maus/studio.html'}},
    {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call',
     'params': {'name': 'open_maus_studio', 'arguments': {'workspace_path': str(sandbox)}}},
]
mcp_proc = subprocess.run(
    ['python3', '-I', '-B', str(plugin / 'mcp/maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in mcp_reqs) + '\n',
    text=True, capture_output=True, check=True, env=upgrade_env,
)
mcp_res = {obj['id']: obj['result'] for obj in (json.loads(ln) for ln in mcp_proc.stdout.splitlines() if ln.strip())}
codex_tools = {t['name']: t for t in mcp_res[2]['tools']}
assert not codex_tools['open_maus_studio'].get('_meta')
assert 'http://127.0.0.1:' in mcp_res[4]['content'][0]['text']
assert mcp_res[3]['contents'][0]['mimeType'] == 'text/html;profile=mcp-app'
assert mcp_res[4]['structuredContent']['host']['name'] == 'codex'
assert mcp_res[4]['structuredContent']['active_workspace'] == str(sandbox.resolve())
maus_alias = (plugin / 'skills/maus/SKILL.md').read_text(encoding='utf-8')
assert 'name: maus\n' in maus_alias and '../make-a-useful-slop/SKILL.md' in maus_alias
hooks = json.loads((plugin / manifest['hooks']).read_text())['hooks']
assert set(hooks) == {'PreToolUse', 'UserPromptSubmit', 'Stop'}
assert hooks['PreToolUse'][0]['matcher'] == 'Bash|apply_patch|Edit|Write'

repo = sandbox / 'handoff-repo'
repo.mkdir()
env = {**os.environ, 'PLUGIN_ROOT': str(plugin), 'PLUGIN_DATA': str(sandbox / 'handoff-data'),
       'XDG_CONFIG_HOME': str(sandbox / 'handoff-xdg')}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=repo, text=True).strip()


def hook(name, turn, **overrides):
    transcript = sandbox / 'handoff-transcript.jsonl'
    mode = overrides.pop('mode', 'default')
    transcript.write_text(json.dumps({'type': 'turn_context', 'payload': {
        'turn_id': str(turn), 'collaboration_mode': {'mode': mode},
    }}) + '\n' + overrides.pop('transcript_suffix', ''))
    event = {
        'hook_event_name': name, 'cwd': str(repo), 'session_id': 'session',
        'turn_id': str(turn), 'permission_mode': 'default', 'prompt': '再检查一遍\n检查证据',
        'transcript_path': str(transcript),
        **overrides,
    }
    command = hooks[name][0]['hooks'][0]['command']
    result = subprocess.run(['bash', '-c', command], env=env, input=json.dumps(event),
                            capture_output=True, text=True, check=True)
    if result.stdout:
        output = json.loads(result.stdout)
        assert set(output) == {'systemMessage'}, output
        return output['systemMessage']
    return ''


code = repo / 'tool.py'
counter = iter(range(10_000))


def edit_code():
    code.write_text(f'VALUE = {next(counter)}\n' * 200)


def handoff(turn, action=edit_code, **stop):
    assert not hook('UserPromptSubmit', turn)
    if action:
        action()
    result = hook('Stop', turn, **stop)
    assert not hook('Stop', turn)
    return result


git('init', '-q')
git('config', 'core.hooksPath', '/dev/null')
git('config', 'user.name', 'Selftest')
git('config', 'user.email', 'selftest@example.com')
git('config', 'commit.gpgsign', 'false')
assert not handoff(1)
(repo / '.maus').mkdir()
(repo / '.maus/policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"]}\n')
git('add', '.')
git('commit', '-qm', 'Initialize fixture')

# Only deterministic state counts: what the user typed or the agent claimed never starts or skips the check.
assert not handoff(2, action=None)
assert not handoff(3, action=lambda: (repo / 'notes.md').write_text('docs\n'))
assert not hook('UserPromptSubmit', 4, permission_mode='plan')
edit_code()
assert not hook('Stop', 4)
plain_note = handoff(5)
assert plain_note.startswith('MakeAUsefulSlop · 交付核对没通过') and '缺少 artifacts/verify-report.json' in plain_note, plain_note
report_prefs = sandbox / 'handoff-xdg/make-a-useful-slop/prefs.json'
assert json.loads(report_prefs.read_text()) == {'lang': 'zh', 'lang_auto': True}
git('add', '-A')
git('commit', '-qm', 'Advance fixture')

report = repo / 'artifacts/verify-report.json'
report.parent.mkdir()
document = {
    'schema_version': '0.6', 'profile_level': 'standard', 'head_sha': '',
    'gate2_sha': '', 'init_sha': '', 'diff_base': '', 'timestamp_utc': '2026-01-01T00:00:00Z',
    'manifest_ok': False, 'worktree_clean': True, 'tamper_files': [],
    'high_risk_files': [], 'audit_required': False, 'gitleaks_exit': 0, 'comment_exit': 0,
    'checks_declared': True, 'checks': [], 'overall_pass': True,
}


def commit_code(text=None, write=True, **fields):
    edit_code()
    git('add', 'tool.py', '.maus/policy.json')
    git('commit', '-qm', 'turn')
    if text is not None:
        report.write_text(text)
    elif write:
        report.write_text(json.dumps({**document, 'head_sha': git('rev-parse', 'HEAD'), **fields}))


assert '缺少 artifacts/verify-report.json' in handoff(6, lambda: commit_code(write=False))
assert '不符合 schema 0.6' in handoff(7, lambda: commit_code('{invalid'))
h8 = handoff(8, commit_code); assert h8 == 'MakeAUsefulSlop · 交付核对通过：已提交，验证报告对应当前提交。没有本提交的审稿记录（artifacts/review.json）。', h8
assert not hook('UserPromptSubmit', 9)
edit_code()
assert not hook('Stop', 9, session_id='other-session')
assert '没通过' in hook('Stop', 9)
git('checkout', '--', 'tool.py')
assert '上次检查之后代码又改了' in handoff(10, lambda: commit_code(write=False))
assert '检查命令没通过：pytest -q' in handoff(11, lambda: commit_code(overall_pass=False, checks=[{'source': 'brief', 'command': 'pytest -q', 'exit': 1}]))
(repo / '.maus/policy.json').write_text('{"level": "standard", "modules": ["gate", "critique:brief", "security:light"]}\n')
assert not handoff(12)
(repo / '.maus/policy.json').write_text('{"level": "standard", "modules": ["gate", "critique:brief", "review", "security:light"]}\n')
assert handoff(13, lambda: commit_code(write=False)) == 'MakeAUsefulSlop · 没有本提交的审稿记录（artifacts/review.json）。'


def reviewed():
    commit_code(write=False)
    (repo / 'artifacts/review.json').write_text(json.dumps({'head_sha': git('rev-parse', 'HEAD'), 'reviewer': 'x'}))


assert not handoff(14, reviewed)
(repo / '.maus/policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"]}\n')
assert not hook('UserPromptSubmit', 15)
edit_code()
(repo / '.maus/policy.json').unlink()
assert '缺失、无效' in hook('Stop', 15)
assert not hook('Stop', 15)
env['PLUGIN_DATA'] = '/dev/null'
assert not hook('Stop', 16)
env['PLUGIN_DATA'] = str(sandbox / 'handoff-data')
(repo / '.maus/policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"]}\n')
assert not handoff(17, mode='plan')
assert not handoff(18, transcript_path=None)
long_turn = json.dumps({'type': 'response_item', 'payload': 'a' * 1_100_000}) + '\n'
assert '上次检查之后代码又改了' in handoff(19, transcript_suffix=long_turn)
assert not handoff(20, mode='plan', transcript_suffix=long_turn)
git('checkout', '--', 'tool.py')


def pre(name, tool_input, session='session'):
    event = {'hook_event_name': 'PreToolUse', 'cwd': str(repo), 'session_id': session, 'turn_id': 'pre',
             'tool_name': name, 'tool_input': tool_input}
    command = hooks['PreToolUse'][0]['hooks'][0]['command']
    result = subprocess.run(['bash', '-c', command], env=env, input=json.dumps(event), capture_output=True, text=True,
                            check=True)
    return json.loads(result.stdout)['hookSpecificOutput'] if result.stdout else None


profile_patch = {'command': '*** Begin Patch\n*** Update File: .maus/profile\n@@\n-a\n+b\n*** End Patch'}
assert pre('Bash', {'command': 'git commit --no-verify -m x'})['permissionDecision'] == 'deny'
# A git that never answers: commits are stopped with a retry note, everything else and plain repos stay quiet.
slow_bin = sandbox / 'codex-slow-git'
slow_bin.mkdir()
(slow_bin / 'git').write_text('#!/bin/sh\nexec sleep 8\n', encoding='utf-8')
(slow_bin / 'git').chmod(0o755)
normal_path = env.get('PATH', os.environ['PATH'])
env['PATH'] = f'{slow_bin}:{normal_path}'
with ThreadPoolExecutor(3) as pool:
    slow = list(pool.map(lambda text: pre('Bash', {'command': text}), [
        'git commit -m x', 'git commit --no-verify -m x', 'git status']))
env['PATH'] = normal_path
assert slow[0]['permissionDecision'] == slow[1]['permissionDecision'] == 'deny' and slow[2] is None, slow
denied = pre('apply_patch', profile_patch)
assert denied['permissionDecision'] == 'deny' and 'maus-gate grant config' in denied['permissionDecisionReason'], denied
assert pre('apply_patch', {'command': '*** Begin Patch\n*** Add File: .maus/preferences.json\n+{}\n*** End Patch'}) is None
assert pre('apply_patch', {'command': '*** Begin Patch\n*** Update File: src/guardrails/lib.sh\n@@\n-a\n+b\n*** End Patch'}) is None
assert pre('apply_patch', {'command': '*** Begin Patch\n*** Add File: src/x.py\n+x\n*** End Patch'}) is None
assert 'maus-gate grant deferred' in pre('Bash', {'command': 'cat docs/spec/deferred.md'})['permissionDecisionReason']
secret_denied = pre('Bash', {'command': 'cat .env.local'})
assert secret_denied['permissionDecision'] == 'deny' and 'maus-gate grant secret' in secret_denied['permissionDecisionReason'], secret_denied
assert pre('Bash', {'command': 'cut -s -d= -f1 .env.local'}) is None
assert 'maus-gate grant' not in pre('Bash', {'command': '.guardrails/reseal.sh'})['permissionDecisionReason']
assert 'maus-gate grant' not in pre('Bash', {'command': 'maus-gate reseal'})['permissionDecisionReason']
assert pre('Bash', {'command': 'maus-gate reseal --dry-run'}) is None
assert not hook('UserPromptSubmit', 40, prompt='这次允许你改门禁配置')
assert not hook('Stop', 40)
assert pre('apply_patch', profile_patch)['permissionDecision'] == 'deny'
assert pre('Bash', {'command': 'maus-gate grant config'})['permissionDecision'] == 'deny'
grants = repo / '.git/maus-grants.json'
grants.write_text(json.dumps({'config': time.time() + 3600}))
assert pre('apply_patch', profile_patch) is None
grants.write_text(json.dumps({'config': time.time() - 1}))
assert pre('apply_patch', profile_patch)['permissionDecision'] == 'deny'
grants.unlink()
heredoc = {'command': "apply_patch <<'EOF'\n*** Begin Patch\n*** Update File: .maus/profile\n@@\n-a\n+b\n*** End Patch\nEOF"}
assert pre('Bash', heredoc)['permissionDecision'] == 'deny'
assert pre('Bash', {'command': f"sed -i '' s/a/b/ {repo}/.maus/profile"})['permissionDecision'] == 'deny'
assert pre('Bash', {'command': 'npm install && .guardrails/verify.sh'}) is None
for loose in ('go ahead and update the package.json deps', 'ok to modify the payment modules',
              'allow you to update the package version'):
    assert not hook('UserPromptSubmit', 42, prompt=loose)
    assert not hook('Stop', 42)
    assert pre('apply_patch', profile_patch)['permissionDecision'] == 'deny', loose
for sneaky in ('printf x >| .maus/profile', 'echo x 2> .maus/profile'):
    assert pre('Bash', {'command': sneaky})['permissionDecision'] == 'deny', sneaky
assert pre('apply_patch', profile_patch, session='other')['permissionDecision'] == 'deny'

assert not (plugin / 'hooks/__pycache__').exists()

package(legacy, '--uninstall')
assert not legacy_plugin.exists() and (custom / 'sentinel').read_text() == 'Other plugin data'
assert [entry['name'] for entry in json.loads(legacy_index.read_text())['plugins']] == ['custom']
solo = sandbox / 'solo marketplace'
shutil.copytree(marketplace, solo)
package(solo, '--uninstall', '--dry-run')
assert solo.is_dir()
package(solo, '--uninstall')
assert not solo.exists()

