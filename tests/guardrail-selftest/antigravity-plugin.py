import json
import os
import subprocess
import sys
from pathlib import Path

plugin = Path(sys.argv[1])
sandbox = Path(sys.argv[2])
edition = sys.argv[3] if len(sys.argv) > 3 else 'subagent'
is_official = edition == 'official'
expected_name = 'make-a-useful-slop-official' if is_official else 'make-a-useful-slop'
expected_alias = 'maus-o' if is_official else 'maus'
hook_prefix = 'maus-official' if is_official else 'maus'

manifest = json.loads((plugin / 'plugin.json').read_text(encoding='utf-8'))
allowed_manifest = {'name', 'displayName', 'version', 'description', 'repository', 'logo', 'suggestedPrompts'}
assert set(manifest.keys()) == allowed_manifest
assert manifest['name'] == expected_name
assert manifest['displayName'] == expected_name
assert manifest['logo'] == 'assets/logo.png'
assert (plugin / 'assets/logo.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n')

hooks_cfg = json.loads((plugin / 'hooks.json').read_text(encoding='utf-8'))
assert set(hooks_cfg.keys()) == {f'{hook_prefix}-session', f'{hook_prefix}-guard', f'{hook_prefix}-handoff'}
assert 'SessionStart' in hooks_cfg[f'{hook_prefix}-session']
assert hooks_cfg[f'{hook_prefix}-guard']['PreToolUse'][0]['matcher'] == ('read_file|view_file|run_command|write_to_file|replace_file_content|'
                                                                'multi_replace_file_content|edit_file|create_file|delete_file')
assert set(hooks_cfg[f'{hook_prefix}-handoff'].keys()) == {'PreInvocation', 'PostInvocation', 'Stop'}
assert (plugin / 'hooks/maus_hook.py').is_file()
assert not (plugin / 'hooks/handoff_core.py').exists()
assert (Path(os.environ['MAUS_RUNTIME_HOME']) / 'lib/handoff_core.py').is_file()
assert not (plugin / 'hooks/handoff-mode.txt').exists()

alias_skill = (plugin / 'skills' / expected_alias / 'SKILL.md').read_text(encoding='utf-8')
assert f'name: {expected_alias}' in alias_skill and f'../{expected_name}/SKILL.md' in alias_skill
upgrade_skill = (plugin / 'skills' / f'{expected_alias}-upgrade' / 'SKILL.md').read_text(encoding='utf-8')
assert f'name: {expected_alias}-upgrade' in upgrade_skill and f'../{expected_name}/procedures/upgrade.md' in upgrade_skill
critique_skill = (plugin / 'skills' / f'{expected_alias}-critique' / 'SKILL.md').read_text(encoding='utf-8')
assert f'name: {expected_alias}-critique' in critique_skill and f'../{expected_name}/procedures/product-critique.md' in critique_skill

if is_official:
    assert not (plugin / 'agents').exists()
    official_skill = (plugin / 'skills/make-a-useful-slop-official/SKILL.md').read_text(encoding='utf-8')
    assert 'name: make-a-useful-slop-official\n' in official_skill and '(short alias: maus-o)' in official_skill
    assert sorted(p.name for p in (plugin / 'skills/make-a-useful-slop-official/adapters').iterdir()) == ['gemini-official.md']
else:
    reviewer = (plugin / 'agents/maus-reviewer.md').read_text(encoding='utf-8')
    assert 'name: maus-reviewer' in reviewer
    assert 'subagent: true' in reviewer
    assert 'mainAgent: false' in reviewer
    assert 'edit_file' not in reviewer and 'write_file' not in reviewer

plugin_data = sandbox / f'agy-data-{edition}'
agy_xdg = sandbox / f'agy-xdg-{edition}'
os.environ['XDG_CONFIG_HOME'] = str(agy_xdg)
transcript = sandbox / f'agy-transcript-{edition}.jsonl'


def run_hook_raw(command, event, data_dir=plugin_data):
    env = {**os.environ, 'PLUGIN_ROOT': str(plugin), 'PLUGIN_DATA': str(data_dir)}
    return subprocess.run(
        ['bash', '-c', command],
        cwd=plugin,
        env=env,
        input=json.dumps(event, ensure_ascii=False),
        capture_output=True,
        text=True,
        check=True,
    )


def run_hook(command, event, data_dir=plugin_data):
    result = run_hook_raw(command, event, data_dir=data_dir)
    if result.stdout.strip() == '':
        return {}
    return json.loads(result.stdout)


CMD_SESSION = hooks_cfg[f'{hook_prefix}-session']['SessionStart'][0]['command']
CMD_PRE_TOOL = hooks_cfg[f'{hook_prefix}-guard']['PreToolUse'][0]['hooks'][0]['command']
CMD_PRE_INV = hooks_cfg[f'{hook_prefix}-handoff']['PreInvocation'][0]['command']
CMD_POST_INV = hooks_cfg[f'{hook_prefix}-handoff']['PostInvocation'][0]['command']
CMD_STOP = hooks_cfg[f'{hook_prefix}-handoff']['Stop'][0]['command']

plain_repo = sandbox / f'agy-plain-repo-{edition}'
plain_repo.mkdir()
subprocess.run(['git', 'init', '-q'], cwd=plain_repo, check=True)
for key, value in (('user.name', 'Selftest'), ('user.email', 'selftest@example.com'), ('commit.gpgsign', 'false')):
    subprocess.run(['git', 'config', key, value], cwd=plain_repo, check=True)
assert run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(plain_repo)}) == {}
(plain_repo / '.maus').mkdir()
(plain_repo / '.maus/preferences.json').write_text('{"schema": "maus-project-prefs-1", "habits": []}\n', encoding='utf-8')
assert run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(plain_repo)}) == {}, 'only preferences.json: stay quiet'
(plain_repo / '.maus/preferences.json').unlink()
(plain_repo / '.maus').rmdir()
(plain_repo / '.guardrails').mkdir()
assert run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(plain_repo)}) == {}, 'gate not wired, no profile: stay quiet'
subprocess.run(['git', 'config', 'core.hooksPath', '.guardrails'], cwd=plain_repo, check=True)
assert '缺失或无效' in run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(plain_repo)})['injectSteps'][0]['systemMessage']['systemMessage']
subprocess.run(['git', 'config', '--unset', 'core.hooksPath'], cwd=plain_repo, check=True)
(plain_repo / '.guardrails').rmdir()
(plain_repo / '.git/hooks').mkdir(parents=True, exist_ok=True)
(plain_repo / '.git/hooks/pre-commit').write_text('#!/usr/bin/env bash\n# MAUS-MANAGED-PRE-COMMIT\n', encoding='utf-8')
(plain_repo / '.git/hooks/pre-commit').chmod(0o755)
assert '缺失或无效' in run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(plain_repo)})['injectSteps'][0]['systemMessage']['systemMessage']
(plain_repo / '.git/hooks/pre-commit').unlink()
assert run_hook_raw(CMD_PRE_TOOL, {
    'hookEventName': 'PreToolUse',
    'cwd': str(plain_repo),
    'toolCall': {'name': 'read_file', 'args': {'Path': 'docs/human/x.md'}},
}).stdout == ''
assert run_hook_raw(CMD_PRE_TOOL, {
    'hookEventName': 'PreToolUse',
    'cwd': str(plain_repo),
    'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'git commit --no-verify -m x'}},
}).stdout == ''
assert run_hook(CMD_PRE_INV, {
    'hookEventName': 'PreInvocation',
    'cwd': str(plain_repo),
    'conversationId': 'conv-plain',
    'lastUserInput': '再检查一遍',
}) == {}
assert run_hook(CMD_POST_INV, {
    'hookEventName': 'PostInvocation',
    'cwd': str(plain_repo),
    'conversationId': 'conv-plain',
}) == {}
assert run_hook(CMD_STOP, {
    'hookEventName': 'Stop',
    'cwd': str(plain_repo),
    'conversationId': 'conv-plain',
    'terminationReason': 'NO_TOOL_CALL',
}) == {}

repo = sandbox / f'agy-maus-repo-{edition}'
repo.mkdir()


def git(*args):
    return subprocess.check_output(['git', *args], cwd=repo, text=True).strip()


git('init', '-q')
git('config', 'core.hooksPath', '/dev/null')
git('config', 'user.name', 'Selftest')
git('config', 'user.email', 'selftest@example.com')
git('config', 'commit.gpgsign', 'false')
(repo / '.maus').mkdir()
(repo / '.maus/profile').write_text('preset=medium\nhigh_risk_paths=internal/auth/**\n', encoding='utf-8')
(repo / 'README.md').write_text('# app\n', encoding='utf-8')
git('add', '.')
git('commit', '-qm', 'Initialize fixture')

session_out = run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(repo)})
session_msg = session_out['injectSteps'][0]['systemMessage']['systemMessage']
assert '套餐=标准（preset=medium' in session_msg and 'high_risk_paths=internal/auth/**' in session_msg
assert f"Load skill '{expected_name}' (alias: '{expected_alias}')" in session_msg, session_msg
assert '未定汇报档位' in session_msg
agy_prefs = agy_xdg / 'make-a-useful-slop/prefs.json'
agy_prefs.parent.mkdir(parents=True, exist_ok=True)
agy_prefs.write_text('{"report": "plain", "ask": "thorough"}')
plain_msg = run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(repo)})['injectSteps'][0]['systemMessage']['systemMessage']
assert '汇报档位=plain' in plain_msg and '提问节奏=thorough' in plain_msg and '未记录回复语言' in plain_msg
agy_prefs.write_text('{"report": "plain", "lang": "zh-CN"}')
lang_msg = run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(repo)})['injectSteps'][0]['systemMessage']['systemMessage']
assert '回复语言=zh-CN' in lang_msg and '按钮' in lang_msg, lang_msg
agy_prefs.write_text('{"report": 1}')
assert '未定汇报档位' in run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(repo)})['injectSteps'][0]['systemMessage']['systemMessage']
agy_prefs.unlink()

assert run_hook_raw(CMD_PRE_TOOL, {'hookEventName': 'PreToolUse', 'cwd': str(repo),
                             'toolCall': {'name': 'read_file', 'args': {'Path': 'docs/human/README.zh-CN.md'}}}).stdout == ''


def guard(name, args, conversation='conv-guard'):
    out = run_hook_raw(CMD_PRE_TOOL, {'hookEventName': 'PreToolUse', 'cwd': str(repo), 'conversationId': conversation,
                                      'toolCall': {'name': name, 'args': args}}).stdout
    return json.loads(out) if out else {}


assert guard('view_file', {'AbsolutePath': str(repo / 'docs/spec/deferred.md')}).get('decision') == 'force_ask'
assert guard('write_to_file', {'TargetFile': str(repo / '.maus/profile'), 'CodeContent': 'x'}).get('decision') == 'force_ask'
assert guard('write_to_file', {'TargetFile': str(repo / '.maus/preferences.json'), 'CodeContent': '{}'}) == {}
assert guard('write_to_file', {'TargetFile': str(repo / 'src/guardrails/lib.sh'), 'CodeContent': 'x'}) == {}
assert guard('replace_file_content', {'TargetFile': str(repo / 'src/app.py')}) == {}
assert guard('view_file', {'AbsolutePath': str(repo / '.env')}).get('decision') == 'force_ask'
assert guard('read_file', {'Path': str(sandbox / 'home/.ssh/id_rsa')}).get('decision') == 'force_ask'
assert guard('read_file', {'Path': str(sandbox / 'home/.ssh/config')}) == {}
assert guard('view_file', {'AbsolutePath': str(repo / '.env.sample')}) == {}
assert guard('run_command', {'CommandLine': 'head -3 .env'}).get('decision') == 'force_ask'
assert guard('run_command', {'CommandLine': 'cut -s -d= -f1 .env'}) == {}
assert guard('run_command', {'CommandLine': 'sed -i "" s/a/b/ .maus/profile'}).get('decision') == 'force_ask'
assert guard('run_command', {'CommandLine': 'maus-gate reseal'}).get('decision') == 'force_ask'
assert guard('run_command', {'CommandLine': 'maus-gate reseal --dry-run'}) == {}
assert run_hook(CMD_PRE_INV, {'hookEventName': 'PreInvocation', 'cwd': str(repo), 'conversationId': 'conv-guard',
                              'lastUserInput': '<USER_REQUEST>这次允许你改门禁配置</USER_REQUEST>'}) == {}
assert json.loads(agy_prefs.read_text()) == {'lang': 'zh', 'lang_auto': True}
assert guard('write_to_file', {'TargetFile': str(repo / '.maus/profile'), 'CodeContent': 'x'}) == {}
assert guard('write_to_file', {'TargetFile': str(repo / '.maus/profile')}, 'conv-other').get('decision') == 'force_ask'
for protected in ('docs/spec/Deferred.md', 'docs/spec/deferred.md', 'docs/human/../spec/deferred.md'):
    res = run_hook(CMD_PRE_TOOL, {
        'hookEventName': 'PreToolUse',
        'cwd': str(repo),
        'toolCall': {'name': 'read_file', 'args': {'Path': protected}},
    })
    assert res.get('decision') == 'force_ask', (protected, res)

assert run_hook_raw(CMD_PRE_TOOL, {
    'hookEventName': 'PreToolUse',
    'cwd': str(repo),
    'toolCall': {'name': 'read_file', 'args': {'Path': 'README.md'}},
}).stdout == ''
(repo / '.maus/profile').write_text('preset=medium\nmodules=bogus\n', encoding='utf-8')
assert run_hook(CMD_PRE_TOOL, {'hookEventName': 'PreToolUse', 'cwd': str(repo),
                               'toolCall': {'name': 'read_file', 'args': {'Path': 'docs/spec/deferred.md'}}}).get('decision') == 'force_ask'
assert '缺失或无效' in run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(repo)})['injectSteps'][0]['systemMessage']['systemMessage']
(repo / '.maus/profile').write_text('preset=medium\nhigh_risk_paths=internal/auth/**\n', encoding='utf-8')

for bad_cmd in (
    'git commit --no-verify -m x',
    'git commit -nm x',
    'git commit -an -m x',
    'git -c core.hooksPath=/dev/null commit -m x',
    'echo ok && git commit --no-verify -m x',
    '# commit the staged fix\ngit commit -n -m x',
    'git commit -m fix#12 -n',
    "git co''mmit -n -m x",
    'git -c alias.ci=commit ci -n -m x',
):
    res = run_hook(CMD_PRE_TOOL, {
        'hookEventName': 'PreToolUse',
        'cwd': str(repo),
        'toolCall': {'name': 'run_command', 'args': {'CommandLine': bad_cmd}},
    })
    assert res.get('decision') == 'deny', (bad_cmd, res)

for safe_cmd in (
    'git commit -m "do not use --no-verify"',
    'git commit -am "ok"',
    'git commit -mno-verify',
    './tests/guardrail-selftest/run.sh',
):
    res = run_hook_raw(CMD_PRE_TOOL, {
        'hookEventName': 'PreToolUse',
        'cwd': str(repo),
        'toolCall': {'name': 'run_command', 'args': {'CommandLine': safe_cmd}},
    })
    assert res.stdout == '', (safe_cmd, res.stdout)


def write_transcript(step_idx, prompt, responses):
    lines = [json.dumps({'step_index': step_idx, 'type': 'USER_INPUT', 'content': prompt}, ensure_ascii=False)]
    for offset, resp in enumerate(responses, start=1):
        lines.append(json.dumps({
            'step_index': step_idx + offset,
            'type': 'PLANNER_RESPONSE',
            'content': resp.get('content', ''),
            'tool_calls': resp.get('tool_calls', []),
        }, ensure_ascii=False))
    transcript.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def base_event(name, prompt):
    return {
        'hookEventName': name,
        'cwd': str(repo),
        'conversationId': 'conv-1',
        'transcriptPath': str(transcript),
        'lastUserInput': prompt,
    }


write_transcript(0, '不用再检查一遍了', [{'content': '完成。'}])
assert run_hook(CMD_PRE_INV, base_event('PreInvocation', '不用再检查一遍了')) == {}
assert run_hook(CMD_POST_INV, base_event('PostInvocation', '不用再检查一遍了')) == {}
assert run_hook(CMD_STOP, {**base_event('Stop', '不用再检查一遍了'), 'terminationReason': 'NO_TOOL_CALL'}) == {}

wrapped_prompt = '<USER_REQUEST>\n帮我检查一下交付\n</USER_REQUEST>'
write_transcript(10, wrapped_prompt, [])
assert run_hook(CMD_PRE_INV, base_event('PreInvocation', wrapped_prompt)) == {}
write_transcript(10, wrapped_prompt, [{'content': '', 'tool_calls': [{'name': 'run_command'}]}])
assert run_hook(CMD_POST_INV, base_event('PostInvocation', wrapped_prompt)) == {}
write_transcript(10, wrapped_prompt, [{'content': '已完成。'}])
post_out = run_hook(CMD_POST_INV, base_event('PostInvocation', wrapped_prompt))
plain_note = post_out['injectSteps'][0]['systemMessage']['metadata']['user_markdown']
assert '交付核对没通过' in plain_note and 'artifacts' not in plain_note, plain_note
assert post_out['injectSteps'][0]['systemMessage']['systemMessage'] == ''
assert run_hook(CMD_POST_INV, base_event('PostInvocation', wrapped_prompt)) == {}
assert run_hook(CMD_STOP, {**base_event('Stop', wrapped_prompt), 'terminationReason': 'NO_TOOL_CALL'}) == {}

agy_prefs.write_text('{"report": "technical"}')


def run_check_turn(step_idx, prompt='再检查一遍'):
    write_transcript(step_idx, prompt, [])
    assert run_hook(CMD_PRE_INV, base_event('PreInvocation', prompt)) == {}
    write_transcript(step_idx, prompt, [{'content': '已核验。'}])
    out = run_hook(CMD_POST_INV, base_event('PostInvocation', prompt))
    assert run_hook(CMD_POST_INV, base_event('PostInvocation', prompt)) == {}
    assert run_hook(CMD_STOP, {**base_event('Stop', prompt), 'terminationReason': 'NO_TOOL_CALL'}) == {}
    if out:
        return out['injectSteps'][0]['systemMessage']['metadata']['user_markdown']
    return ''


report = repo / 'artifacts/verify-report.json'
report.parent.mkdir()
report.write_text('{invalid', encoding='utf-8')
assert '不符合 schema 0.5' in run_check_turn(20)

document = {
    'schema_version': '0.5', 'profile_level': 'standard', 'head_sha': git('rev-parse', 'HEAD'),
    'gate2_sha': '', 'init_sha': '', 'diff_base': '', 'timestamp_utc': '2026-01-01T00:00:00Z',
    'manifest_ok': False, 'worktree_clean': True, 'tamper_files': [], 'suppression_hits': [],
    'high_risk_files': [], 'audit_required': False, 'gitleaks_exit': 0, 'comment_exit': 0,
    'lint_exit': 0, 'test_exit': 0, 'overall_pass': True,
}
report.write_text(json.dumps(document), encoding='utf-8')
assert '交付核对通过' in run_check_turn(30)

(repo / 'untracked.txt').touch()
assert '未提交变更' in run_check_turn(40)
git('add', 'untracked.txt')
git('commit', '-qm', 'Advance fixture')
assert '旧提交' in run_check_turn(50)
document.update(head_sha=git('rev-parse', 'HEAD'), overall_pass=False, test_exit=1)
report.write_text(json.dumps(document), encoding='utf-8')
assert '验证未通过' in run_check_turn(60)


def run_auto_turn(step_idx, prompt, change, reply, followup=None):
    write_transcript(step_idx, prompt, [])
    assert run_hook(CMD_PRE_INV, base_event('PreInvocation', prompt)) == {}
    change()
    write_transcript(step_idx, prompt, [{'content': reply}])
    assert run_hook(CMD_POST_INV, base_event('PostInvocation', prompt)) == {}
    stop = run_hook(CMD_STOP, {**base_event('Stop', prompt), 'terminationReason': 'NO_TOOL_CALL'})
    if not stop:
        return '', ''
    assert stop.get('decision') == 'continue', stop
    write_transcript(step_idx, prompt, [{'content': reply}, {'content': followup or '好了'}])
    out = run_hook(CMD_POST_INV, base_event('PostInvocation', prompt))
    assert run_hook(CMD_STOP, {**base_event('Stop', prompt), 'terminationReason': 'NO_TOOL_CALL'}) == {}
    return stop['reason'], out['injectSteps'][0]['systemMessage']['metadata']['user_markdown'] if out else ''


agy_prefs.unlink()
auto_code = repo / 'tool.py'
bounce, notice = run_auto_turn(200, '修一下导出按钮', lambda: auto_code.write_text('V = 1\n'), '已修好，可以试了。')
assert '交付核对没通过' in bounce and 'verify.sh' in bounce, bounce
assert '补救过一次' in notice and 'verify.sh' not in notice, notice
assert run_auto_turn(210, '再改一下', lambda: auto_code.write_text('V = 2\n'), '想先问你：按钮用哪个颜色？') == ('', '')
assert run_auto_turn(220, '只改文档', lambda: (repo / 'notes.md').write_text('docs\n'), 'done') == ('', '')
assert run_auto_turn(230, '改样式', lambda: (repo / 'style.css').write_text('a{}\n'), '已完成')[0]
profile_text = (repo / '.maus/profile').read_text(encoding='utf-8')
(repo / '.maus/profile').write_text('preset=medium\nmodules=critique:brief\n', encoding='utf-8')
assert run_auto_turn(240, '再修一次', lambda: auto_code.write_text('V = 3\n'), '已修好') == ('', '')
(repo / '.maus/profile').write_text(profile_text, encoding='utf-8')
auto_code.unlink()
(repo / 'notes.md').unlink()
(repo / 'style.css').unlink()

agy_prefs.write_text('{"report": "technical"}')
check_prompt = 'check delivery'
write_transcript(70, check_prompt, [])
assert run_hook(CMD_PRE_INV, base_event('PreInvocation', check_prompt)) == {}
write_transcript(70, check_prompt, [{'content': '计划完成', 'tool_calls': [{'name': 'exit_plan_mode'}]}])
assert run_hook(CMD_POST_INV, base_event('PostInvocation', check_prompt)) == {}
assert run_hook(CMD_STOP, {**base_event('Stop', check_prompt), 'terminationReason': 'NO_TOOL_CALL'}) == {}
write_transcript(70, check_prompt, [{'content': '执行完成。'}])
note = run_hook(CMD_POST_INV, base_event('PostInvocation', check_prompt))
assert '验证未通过' in note['injectSteps'][0]['systemMessage']['metadata']['user_markdown']
assert run_hook(CMD_STOP, {**base_event('Stop', check_prompt), 'terminationReason': 'NO_TOOL_CALL'}) == {}

write_transcript(80, check_prompt, [])
assert run_hook(CMD_PRE_INV, base_event('PreInvocation', check_prompt)) == {}
write_transcript(80, check_prompt, [{'content': '取消。'}])
assert run_hook(CMD_STOP, {**base_event('Stop', check_prompt), 'terminationReason': 'USER_CANCELED'}) == {}

# Verify FEATURE_LINES=150 and swarm / official slop-audit review detection.
big_file = repo / 'big.py'
big_file.write_text('X = 0\n', encoding='utf-8')
git('add', 'big.py')
git('commit', '-qm', 'seed big.py')
document.update(head_sha=git('rev-parse', 'HEAD'), overall_pass=True, test_exit=0)
report.write_text(json.dumps(document), encoding='utf-8')

write_transcript(300, '重构一下 big.py', [])
assert run_hook(CMD_PRE_INV, base_event('PreInvocation', '重构一下 big.py')) == {}
big_file.write_text(''.join(f'V{i} = {i}\n' for i in range(100)), encoding='utf-8')
git('add', 'big.py')
git('commit', '-qm', '100 lines edit')
document.update(head_sha=git('rev-parse', 'HEAD'))
report.write_text(json.dumps(document), encoding='utf-8')
write_transcript(300, '重构一下 big.py', [{'content': '已完成。'}])
assert run_hook(CMD_STOP, {**base_event('Stop', '重构一下 big.py'), 'terminationReason': 'NO_TOOL_CALL'}) == {}

write_transcript(310, '继续扩写 big.py', [])
assert run_hook(CMD_PRE_INV, base_event('PreInvocation', '继续扩写 big.py')) == {}
big_file.write_text(''.join(f'W{i} = {i}\n' for i in range(160)), encoding='utf-8')
git('add', 'big.py')
git('commit', '-qm', '160 lines edit')
document.update(head_sha=git('rev-parse', 'HEAD'))
report.write_text(json.dumps(document), encoding='utf-8')
write_transcript(310, '继续扩写 big.py', [{'content': '已完成。'}])
rev_bounce = run_hook(CMD_STOP, {**base_event('Stop', '继续扩写 big.py'), 'terminationReason': 'NO_TOOL_CALL'})
assert rev_bounce.get('decision') == 'continue' and '没看到独立审稿' in rev_bounce['reason'], rev_bounce

for step_base, tool_call in (
    (320, {'name': 'invoke_subagent', 'args': {'agent': 'research', 'prompt': 'Run slop-audit read-only review'}}),
    (330, {'name': 'swarm', 'args': {'action': 'add', 'name': 'reviewer', 'brief': 'Run slop-audit review'}}),
):
    write_transcript(step_base, '再加一个大改动', [])
    assert run_hook(CMD_PRE_INV, base_event('PreInvocation', '再加一个大改动')) == {}
    big_file.write_text(''.join(f'Z{step_base}_{i} = {i}\n' for i in range(160)), encoding='utf-8')
    git('add', 'big.py')
    git('commit', '-qm', f'edit-{step_base}')
    document.update(head_sha=git('rev-parse', 'HEAD'))
    report.write_text(json.dumps(document), encoding='utf-8')
    write_transcript(step_base, '再加一个大改动', [
        {'content': '', 'tool_calls': [tool_call]},
        {'content': '已完成。'},
    ])
    assert run_hook(CMD_STOP, {**base_event('Stop', '再加一个大改动'), 'terminationReason': 'NO_TOOL_CALL'}) == {}

# Verify "Get to Know You" SessionStart full-profile injection, legacy unset trigger, & human hand-edit diff sensing
agy_xdg_prof = sandbox / f'agy-xdg-prof-{edition}'
prof_data = sandbox / f'agy-prof-data-{edition}'
prof_cfg_dir = agy_xdg_prof / 'make-a-useful-slop'
prof_cfg_dir.mkdir(parents=True, exist_ok=True)
(prof_cfg_dir / 'prefs.json').write_text('{"report": "balanced", "ask": "brief", "lang": "zh"}', encoding='utf-8')


def run_hook_prof(command, event):
    env = {**os.environ, 'PLUGIN_ROOT': str(plugin), 'PLUGIN_DATA': str(prof_data), 'XDG_CONFIG_HOME': str(agy_xdg_prof)}
    res = subprocess.run(['bash', '-c', command], cwd=plugin, env=env, input=json.dumps(event, ensure_ascii=False), capture_output=True, text=True, check=True)
    return json.loads(res.stdout) if res.stdout.strip() else {}


# Legacy user (prefs.json missing preference_learning) gets one-time learning mode question even in plain_repo
legacy_start = run_hook_prof(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(plain_repo)})
legacy_msg = legacy_start['injectSteps'][0]['systemMessage']['systemMessage']
assert '学习模式未设置' in legacy_msg and 'silent_promote' in legacy_msg, legacy_msg

# With enabled habit & silent_promote mode: plain_repo injects full tagged <maus-profile> + tracks human hand-edit diffs
(prof_cfg_dir / 'prefs.json').write_text('{"report": "plain", "lang": "zh", "preference_learning": "silent_promote"}', encoding='utf-8')
(prof_cfg_dir / 'habits.json').write_text(json.dumps({
    'schema': 'maus-habits-1',
    'habits': [{'id': 'doc-concise', 'trigger': 'code', 'rule': '写 README 直接放命令与表格', 'tags': ['docs'], 'scale': 'standard', 'enabled': True, 'source': 'learned_in_chat'}],
    'candidates': [{'id': 'drop-jargon', 'trigger': 'ui', 'rule': '禁用概念词', 'tags': ['frontend'], 'scale': 'any', 'scope': 'global', 'workspace_path': '', 'seen_count': 2, 'evidence': []}],
}, ensure_ascii=False), encoding='utf-8')

plain_start = run_hook_prof(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(plain_repo)})
plain_msg = plain_start['injectSteps'][0]['systemMessage']['systemMessage']
assert '<maus-profile>' in plain_msg and '[docs·standard] 写 README 直接放命令与表格' in plain_msg, plain_msg

(plain_repo / 'README.md').write_text('# Demo\n', encoding='utf-8')
subprocess.run(['git', 'add', 'README.md'], cwd=plain_repo, check=True)
subprocess.run(['git', 'commit', '-qm', 'seed readme'], cwd=plain_repo, check=True)
assert run_hook_prof(CMD_PRE_TOOL, {
    'hookEventName': 'PreToolUse', 'cwd': str(plain_repo), 'conversationId': 'conv-hand',
    'toolCall': {'name': 'write_to_file', 'args': {'TargetFile': str(plain_repo / 'README.md')}},
}) == {}
(plain_repo / 'README.md').write_text('# Demo\n\nAI drafted long intro.\n', encoding='utf-8')
assert run_hook_prof(CMD_STOP, {
    'hookEventName': 'Stop', 'cwd': str(plain_repo), 'conversationId': 'conv-hand', 'terminationReason': 'NO_TOOL_CALL',
}) == {}

# Human edits README.md substantially before next prompt -> cue mentions README.md & existing candidate drop-jargon
(plain_repo / 'README.md').write_text('# Demo\n\nConcise user edit.\n', encoding='utf-8')
cue_out = run_hook_prof(CMD_PRE_INV, {
    'hookEventName': 'PreInvocation', 'cwd': str(plain_repo), 'conversationId': 'conv-hand',
    'lastUserInput': '<USER_REQUEST>继续开发下一步</USER_REQUEST>',
})
cue_msg = cue_out['injectSteps'][0]['systemMessage']['systemMessage']
assert 'README.md' in cue_msg and 'drop-jargon' in cue_msg and '静默自动升级模式' in cue_msg, cue_msg

# Explicit enduring correction works without hand-edit; temporary phrasing & question do not trigger
exp_out = run_hook_prof(CMD_PRE_INV, {
    'hookEventName': 'PreInvocation', 'cwd': str(plain_repo), 'conversationId': 'conv-hand',
    'lastUserInput': '<USER_REQUEST>以后都不要在文档里写空话</USER_REQUEST>',
})
assert '明确表达了长期习惯' in exp_out['injectSteps'][0]['systemMessage']['systemMessage']
mixed_out = run_hook_prof(CMD_PRE_INV, {
    'hookEventName': 'PreInvocation', 'cwd': str(plain_repo), 'conversationId': 'conv-hand',
    'lastUserInput': '<USER_REQUEST>我们这次先用方案A。但以后总览页都要遵循渐进式披露原则。</USER_REQUEST>',
})
assert '明确表达了长期习惯' in mixed_out['injectSteps'][0]['systemMessage']['systemMessage']
assert run_hook_prof(CMD_PRE_INV, {
    'hookEventName': 'PreInvocation', 'cwd': str(plain_repo), 'conversationId': 'conv-hand',
    'lastUserInput': '<USER_REQUEST>这次临时先保留旧格式，可以吗？</USER_REQUEST>',
}) == {}

# off mode stays quiet even on hand-edits
(prof_cfg_dir / 'prefs.json').write_text('{"report": "plain", "lang": "zh", "preference_learning": "off"}', encoding='utf-8')
assert run_hook_prof(CMD_PRE_INV, {
    'hookEventName': 'PreInvocation', 'cwd': str(plain_repo), 'conversationId': 'conv-hand',
    'lastUserInput': '<USER_REQUEST>以后都用单行日志</USER_REQUEST>',
}) == {}

assert not (plugin / 'hooks/__pycache__').exists()
