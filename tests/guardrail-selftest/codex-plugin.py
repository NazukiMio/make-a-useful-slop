import importlib
import json
import os
import py_compile
import shutil
import subprocess
import sys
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
failing_cp.write_text('#!/bin/bash\ncase "$1" in\n  */handoff_core.py) exit 77 ;;\nesac\nexec /bin/cp "$@"\n')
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
assert legacy_marker.read_bytes() != older_marker and (legacy_plugin / 'hooks/handoff_core.py').is_file()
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
assert (plugin / 'mcp/maus_mcp_server.py').is_file() and (plugin / 'mcp/studio.html').is_file()
codex_studio = (plugin / 'skills/maus-studio/SKILL.md').read_text(encoding='utf-8')
assert 'name: maus-studio\n' in codex_studio and 'open_maus_studio' in codex_studio
for shortcut in ('maus-new-style', 'maus-onboarding', 'maus-studio', 'maus-tools', 'maus-upgrade'):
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
assert codex_tools['open_maus_studio']['_meta']['ui']['resourceUri'] == 'ui://maus/studio.html'
assert codex_tools['open_maus_studio']['_meta']['openai/ui']['preferredModelDisplayMode'] == 'fullscreen'
assert 'com.google.antigravity/ui' not in codex_tools['open_maus_studio']['_meta'], 'Antigravity entrypoints leaked into Codex install'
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
        if set(output) == {'decision', 'reason'}:
            assert output['decision'] == 'block'
            return 'BLOCK:' + output['reason']
        assert set(output) == {'systemMessage'}
        return output['systemMessage']
    return ''


def handoff(turn):
    assert not hook('UserPromptSubmit', turn)
    result = hook('Stop', turn)
    assert not hook('Stop', turn)
    return result


git('init', '-q')
git('config', 'core.hooksPath', '/dev/null')
git('config', 'user.name', 'Selftest')
git('config', 'user.email', 'selftest@example.com')
git('config', 'commit.gpgsign', 'false')
assert not handoff(1)
(repo / '.maus').mkdir()
(repo / '.maus/profile').write_text('preset=medium\n')
git('add', '.')
git('commit', '-qm', 'Initialize fixture')

assert not hook('UserPromptSubmit', 2, prompt='不用再检查一遍了')
assert not hook('Stop', 2)
assert not hook('UserPromptSubmit', 3, permission_mode='plan')
assert not hook('Stop', 3)
plain_note = handoff(4)
assert plain_note.startswith('MakeAUsefulSlop · 交付核对没通过') and 'artifacts' not in plain_note, plain_note
report_prefs = sandbox / 'handoff-xdg/make-a-useful-slop/prefs.json'
assert json.loads(report_prefs.read_text()) == {'lang': 'zh', 'lang_auto': True}
report_prefs.write_text('{"report": "technical"}')

report = repo / 'artifacts/verify-report.json'
report.parent.mkdir()
report.write_text('{invalid')
assert '不符合 schema 0.5' in handoff(5)

document = {
    'schema_version': '0.5', 'profile_level': 'standard', 'head_sha': git('rev-parse', 'HEAD'),
    'gate2_sha': '', 'init_sha': '', 'diff_base': '', 'timestamp_utc': '2026-01-01T00:00:00Z',
    'manifest_ok': False, 'worktree_clean': True, 'tamper_files': [], 'suppression_hits': [],
    'high_risk_files': [], 'audit_required': False, 'gitleaks_exit': 0, 'comment_exit': 0,
    'lint_exit': 0, 'test_exit': 0, 'overall_pass': True,
}
report.write_text(json.dumps(document))
assert '核对通过' in handoff(6)
assert not hook('UserPromptSubmit', 7)
assert not hook('Stop', 7, session_id='other-session')
assert '核对通过' in hook('Stop', 7)
(repo / 'untracked.txt').touch()
assert '未提交变更' in handoff(8)
git('add', 'untracked.txt')
git('commit', '-qm', 'Advance fixture')
assert '旧提交' in handoff(9)
document.update(head_sha=git('rev-parse', 'HEAD'), overall_pass=False, test_exit=1)
report.write_text(json.dumps(document))
assert '验证未通过' in handoff(10)
report_prefs.unlink()
auto_code = repo / 'tool.py'
assert not hook('UserPromptSubmit', 20, prompt='修一下导出按钮')
auto_code.write_text('VALUE = 1\n')
bounce = hook('Stop', 20, last_assistant_message='已修好，可以试了。')
assert bounce.startswith('BLOCK:') and '交付核对没通过' in bounce and 'verify.sh' in bounce, bounce
notice = hook('Stop', 20, stop_hook_active=True, last_assistant_message='好了')
assert '补救过一次' in notice and 'verify.sh' not in notice, notice
assert not hook('Stop', 20, stop_hook_active=True)
assert not hook('UserPromptSubmit', 21, prompt='再改一下')
auto_code.write_text('VALUE = 2\n')
assert not hook('Stop', 21, last_assistant_message='想先问你：按钮用哪个颜色？')
assert not hook('UserPromptSubmit', 22, prompt='one more')
auto_code.write_text('VALUE = 3\n')
codex_reply = json.dumps({'type': 'response_item', 'payload': {'type': 'message', 'role': 'assistant', 'content': [
    {'type': 'output_text', 'text': 'Done, ready to try.'}]}}) + '\n'
assert hook('Stop', 22, transcript_suffix=codex_reply).startswith('BLOCK:')
assert not hook('UserPromptSubmit', 24)
assert not hook('Stop', 24, stop_hook_active=True)
assert not hook('UserPromptSubmit', 23, prompt='just docs')
(repo / 'notes.md').write_text('docs\n')
assert not hook('Stop', 23, last_assistant_message='done')
(repo / '.maus/profile').write_text('preset=medium\nmodules=critique:brief\n')
assert not hook('UserPromptSubmit', 25, prompt='再修一次')
auto_code.write_text('VALUE = 4\n')
assert not hook('Stop', 25, last_assistant_message='已修好')
assert '交付核对没通过' in handoff(26)
(repo / '.maus/profile').write_text('preset=medium\n')
auto_code.unlink()
report_prefs.write_text('{"report": "technical"}')
(repo / 'notes.md').unlink()
assert not hook('UserPromptSubmit', 11)
(repo / '.maus/profile').unlink()
assert '缺失或无效' in hook('Stop', 11)
assert not hook('Stop', 11)
env['PLUGIN_DATA'] = '/dev/null'
assert not hook('Stop', 12)
env['PLUGIN_DATA'] = str(sandbox / 'handoff-data')
(repo / '.maus/profile').write_text('preset=medium\n')
assert not hook('UserPromptSubmit', 13)
assert not hook('Stop', 13, mode='plan')
assert not hook('Stop', 13)
assert not hook('UserPromptSubmit', 14)
assert not hook('Stop', 14, transcript_path=None)
long_turn = json.dumps({'type': 'response_item', 'payload': 'a' * 1_100_000}) + '\n'
assert not hook('UserPromptSubmit', 15)
assert '验证未通过' in hook('Stop', 15, transcript_suffix=long_turn)
assert not hook('UserPromptSubmit', 16)
assert not hook('Stop', 16, mode='plan', transcript_suffix=long_turn)


def pre(name, tool_input, session='session'):
    event = {'hook_event_name': 'PreToolUse', 'cwd': str(repo), 'session_id': session, 'turn_id': 'pre',
             'tool_name': name, 'tool_input': tool_input}
    command = hooks['PreToolUse'][0]['hooks'][0]['command']
    result = subprocess.run(['bash', '-c', command], env=env, input=json.dumps(event), capture_output=True, text=True,
                            check=True)
    return json.loads(result.stdout)['hookSpecificOutput'] if result.stdout else None


profile_patch = {'command': '*** Begin Patch\n*** Update File: .maus/profile\n@@\n-a\n+b\n*** End Patch'}
assert pre('Bash', {'command': 'git commit --no-verify -m x'})['permissionDecision'] == 'deny'
denied = pre('apply_patch', profile_patch)
assert denied['permissionDecision'] == 'deny' and '允许改门禁配置' in denied['permissionDecisionReason'], denied
assert pre('apply_patch', {'command': '*** Begin Patch\n*** Add File: .maus/preferences.json\n+{}\n*** End Patch'}) is None
assert pre('apply_patch', {'command': '*** Begin Patch\n*** Update File: src/guardrails/lib.sh\n@@\n-a\n+b\n*** End Patch'}) is None
assert pre('apply_patch', {'command': '*** Begin Patch\n*** Add File: src/x.py\n+x\n*** End Patch'}) is None
assert '允许读搁置的想法' in pre('Bash', {'command': 'cat docs/spec/deferred.md'})['permissionDecisionReason']
secret_denied = pre('Bash', {'command': 'cat .env.local'})
assert secret_denied['permissionDecision'] == 'deny' and '允许读 .env' in secret_denied['permissionDecisionReason'], secret_denied
assert pre('Bash', {'command': 'cut -s -d= -f1 .env.local'}) is None
assert '允许重新锁定门禁' in pre('Bash', {'command': '.guardrails/reseal.sh'})['permissionDecisionReason']
assert '允许重新锁定门禁' in pre('Bash', {'command': 'maus-gate reseal'})['permissionDecisionReason']
assert pre('Bash', {'command': 'maus-gate reseal --dry-run'}) is None
assert not hook('UserPromptSubmit', 40, prompt='这次允许你改门禁配置')
assert not hook('Stop', 40)
assert pre('apply_patch', profile_patch) is None
assert not hook('UserPromptSubmit', 41, prompt='收回授权')
assert not hook('Stop', 41)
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

document.update(overall_pass=True, test_exit=0)
for turn, name, reviewed in ((30, 'export_feature', False), (31, 'import_feature', True)):
    assert not hook('UserPromptSubmit', turn, prompt=f'加一个{name}')
    (repo / f'{name}.py').write_text('X = 1\n')
    git('add', '.')
    git('commit', '-qm', name)
    document.update(head_sha=git('rev-parse', 'HEAD'))
    report.write_text(json.dumps(document))
    reviewer_call = json.dumps({'type': 'response_item', 'payload': {
        'type': 'function_call', 'name': 'spawn_agent', 'arguments': json.dumps({'agent': 'maus-reviewer'})}}) + '\n'
    result = hook('Stop', turn, last_assistant_message='做好了', transcript_suffix=reviewer_call if reviewed else '')
    if reviewed:
        assert not result, result
    else:
        assert result.startswith('BLOCK:') and '没看到独立审稿' in result, result
        assert not hook('Stop', turn, stop_hook_active=True)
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

