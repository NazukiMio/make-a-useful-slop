import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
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
assert set(hooks_cfg[f'{hook_prefix}-handoff'].keys()) == {'PreInvocation', 'PostInvocation'}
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
assert 'missing or invalid' in run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(plain_repo)})['injectSteps'][0]['systemMessage']['systemMessage']
subprocess.run(['git', 'config', '--unset', 'core.hooksPath'], cwd=plain_repo, check=True)
(plain_repo / '.guardrails').rmdir()
(plain_repo / '.git/hooks').mkdir(parents=True, exist_ok=True)
(plain_repo / '.git/hooks/pre-commit').write_text('#!/usr/bin/env bash\n# MAUS-MANAGED-PRE-COMMIT\n', encoding='utf-8')
(plain_repo / '.git/hooks/pre-commit').chmod(0o755)
assert 'missing or invalid' in run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(plain_repo)})['injectSteps'][0]['systemMessage']['systemMessage']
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
(repo / '.maus/policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"], "high_risk": ["internal/auth/**"]}\n', encoding='utf-8')
(repo / 'README.md').write_text('# app\n', encoding='utf-8')
git('add', '.')
git('commit', '-qm', 'Initialize fixture')

session_out = run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(repo)})
session_msg = session_out['injectSteps'][0]['systemMessage']['systemMessage']
assert 'tier=medium' in session_msg and 'high_risk=internal/auth/**' in session_msg
assert 'one-shot job' in session_msg and f"load skill '{expected_name}' (alias: '{expected_alias}')" in session_msg, session_msg
assert 'Report style not chosen' in session_msg
agy_prefs = agy_xdg / 'make-a-useful-slop/prefs.json'
agy_prefs.parent.mkdir(parents=True, exist_ok=True)
agy_prefs.write_text('{"report": "plain", "ask": "thorough"}')
plain_msg = run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(repo)})['injectSteps'][0]['systemMessage']['systemMessage']
assert 'Report style=plain' in plain_msg and 'asking=thorough' in plain_msg and '回复语言' not in plain_msg, plain_msg
agy_prefs.write_text('{"report": "plain", "lang": "zh-CN"}')
lang_msg = run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(repo)})['injectSteps'][0]['systemMessage']['systemMessage']
assert 'Reply language=zh-CN' in lang_msg and '按钮' in lang_msg, lang_msg
agy_prefs.write_text('{"report": 1}')
assert 'Report style not chosen' in run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(repo)})['injectSteps'][0]['systemMessage']['systemMessage']
agy_prefs.unlink()

assert run_hook_raw(CMD_PRE_TOOL, {'hookEventName': 'PreToolUse', 'cwd': str(repo),
                             'toolCall': {'name': 'read_file', 'args': {'Path': 'docs/human/README.zh-CN.md'}}}).stdout == ''


def guard(name, args, conversation='conv-guard'):
    out = run_hook_raw(CMD_PRE_TOOL, {'hookEventName': 'PreToolUse', 'cwd': str(repo), 'conversationId': conversation,
                                      'toolCall': {'name': name, 'args': args}}).stdout
    return json.loads(out) if out else {}


assert guard('view_file', {'AbsolutePath': str(repo / 'docs/spec/deferred.md')}).get('decision') == 'force_ask'
assert guard('write_to_file', {'TargetFile': str(repo / '.maus/policy.json'), 'CodeContent': 'x'}).get('decision') == 'force_ask'
assert guard('write_to_file', {'TargetFile': str(repo / '.maus/preferences.json'), 'CodeContent': '{}'}) == {}
assert guard('write_to_file', {'TargetFile': str(repo / 'src/guardrails/lib.sh'), 'CodeContent': 'x'}) == {}
assert guard('replace_file_content', {'TargetFile': str(repo / 'src/app.py')}) == {}
assert guard('view_file', {'AbsolutePath': str(repo / '.env')}).get('decision') == 'force_ask'
assert guard('read_file', {'Path': str(sandbox / 'home/.ssh/id_rsa')}).get('decision') == 'force_ask'
assert guard('read_file', {'Path': str(sandbox / 'home/.ssh/config')}) == {}
assert guard('view_file', {'AbsolutePath': str(repo / '.env.sample')}) == {}
assert guard('run_command', {'CommandLine': 'head -3 .env'}).get('decision') == 'force_ask'
assert guard('run_command', {'CommandLine': 'cut -s -d= -f1 .env'}) == {}
assert guard('run_command', {'CommandLine': 'sed -i "" s/a/b/ .maus/policy.json'}).get('decision') == 'force_ask'
assert guard('run_command', {'CommandLine': 'maus-gate reseal'}).get('decision') == 'deny'
assert guard('run_command', {'CommandLine': 'maus-gate reseal --dry-run'}) == {}
assert run_hook(CMD_PRE_INV, {'hookEventName': 'PreInvocation', 'cwd': str(repo), 'conversationId': 'conv-guard',
                              'lastUserInput': '<USER_REQUEST>这次允许你改门禁配置</USER_REQUEST>'}) == {}
assert json.loads(agy_prefs.read_text()) == {'lang': 'zh', 'lang_auto': True}
assert guard('write_to_file', {'TargetFile': str(repo / '.maus/policy.json'), 'CodeContent': 'x'}).get('decision') == 'force_ask'
assert guard('run_command', {'CommandLine': 'maus-gate grant config'}).get('decision') == 'deny'
(repo / '.git/maus-grants.json').write_text(json.dumps({'config': time.time() + 3600}))
assert guard('write_to_file', {'TargetFile': str(repo / '.maus/policy.json'), 'CodeContent': 'x'}) == {}
(repo / '.git/maus-grants.json').unlink()
assert guard('write_to_file', {'TargetFile': str(repo / '.maus/policy.json')}, 'conv-other').get('decision') == 'force_ask'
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
(repo / '.maus/policy.json').write_text('{"level": "standard", "modules": ["bogus"]}\n', encoding='utf-8')
assert run_hook(CMD_PRE_TOOL, {'hookEventName': 'PreToolUse', 'cwd': str(repo),
                               'toolCall': {'name': 'read_file', 'args': {'Path': 'docs/spec/deferred.md'}}}).get('decision') == 'force_ask'
assert 'missing or invalid' in run_hook(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(repo)})['injectSteps'][0]['systemMessage']['systemMessage']
(repo / '.maus/policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "critique:brief", "review", "security:light"], "high_risk": ["internal/auth/**"]}\n', encoding='utf-8')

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


# A git that never answers: commits are stopped with a retry note, everything else and plain repos stay quiet.
slow_bin = sandbox / f'agy-slow-git-{edition}'
slow_bin.mkdir()
(slow_bin / 'git').write_text('#!/bin/sh\nexec sleep 8\n', encoding='utf-8')
(slow_bin / 'git').chmod(0o755)
normal_path = os.environ['PATH']
os.environ['PATH'] = f'{slow_bin}:{normal_path}'
with ThreadPoolExecutor(3) as pool:
    slow = list(pool.map(lambda text: run_hook(CMD_PRE_TOOL, {
        'hookEventName': 'PreToolUse', 'cwd': str(repo),
        'toolCall': {'name': 'run_command', 'args': {'CommandLine': text}},
    }), ['git commit -m x', 'git commit --no-verify -m x', 'git status']))
os.environ['PATH'] = normal_path
assert slow[0]['decision'] == slow[1]['decision'] == 'deny' and slow[2] == {}, slow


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


code = repo / 'tool.py'
counter = iter(range(10_000))


def edit_code():
    code.write_text(f'V = {next(counter)}\n' * 200)


def turn(step_idx, action=edit_code, prompt='继续', reply='已完成。'):
    write_transcript(step_idx, prompt, [])
    assert run_hook(CMD_PRE_INV, base_event('PreInvocation', prompt)) == {}
    if action:
        action()
    write_transcript(step_idx, prompt, [{'content': '', 'tool_calls': [{'name': 'run_command'}]}])
    assert run_hook(CMD_POST_INV, base_event('PostInvocation', prompt)) == {}
    write_transcript(step_idx, prompt, [{'content': reply}])
    out = run_hook(CMD_POST_INV, base_event('PostInvocation', prompt))
    assert run_hook(CMD_POST_INV, base_event('PostInvocation', prompt)) == {}
    if not out:
        return ''
    step = out['injectSteps'][0]['systemMessage']
    assert step['systemMessage'] == '', step
    return step['metadata']['user_markdown']


# Only deterministic state counts: the prompt or reply wording never starts or skips the check.
assert turn(0, action=None, prompt='再检查一遍') == ''
assert turn(5, action=lambda: (repo / 'notes.md').write_text('docs\n'), reply='done') == ''
(repo / 'notes.md').unlink()
plain_note = turn(10, prompt='<USER_REQUEST>\n不用检查\n</USER_REQUEST>', reply='想先问你：按钮用哪个颜色？')
assert '交付核对没通过' in plain_note and '缺少 artifacts/verify-report.json' in plain_note, plain_note
assert '交付核对没通过' in turn(15, lambda: (repo / 'style.css').write_text('a{}\n'))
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
    git('add', 'tool.py')
    git('commit', '-qm', 'turn')
    if text is not None:
        report.write_text(text, encoding='utf-8')
    elif write:
        report.write_text(json.dumps({**document, 'head_sha': git('rev-parse', 'HEAD'), **fields}), encoding='utf-8')


assert '不符合 schema 0.6' in turn(20, lambda: commit_code('{invalid'))
passed = turn(30, commit_code)
assert '交付核对通过' in passed and '审稿记录' in passed, passed
assert '上次检查之后代码又改了' in turn(40, lambda: commit_code(write=False))
assert '检查命令没通过：pytest -q' in turn(50, lambda: commit_code(overall_pass=False, checks=[{'source': 'brief', 'command': 'pytest -q', 'exit': 1}]))


def reviewed():
    commit_code()
    (repo / 'artifacts/review.json').write_text(json.dumps({'head_sha': git('rev-parse', 'HEAD'), 'reviewer': 'swarm'}))


assert turn(60, reviewed) == '> **MakeAUsefulSlop 交付检查**：交付核对通过：已提交，验证报告对应当前提交。'
profile_text = (repo / '.maus/policy.json').read_text(encoding='utf-8')
(repo / '.maus/policy.json').write_text('{"level": "standard", "modules": ["gate", "critique:brief", "security:light"]}\n', encoding='utf-8')
assert turn(70) == ''
(repo / '.maus/policy.json').write_text(profile_text, encoding='utf-8')
git('checkout', '--', 'tool.py')

plan_prompt = 'check delivery'
write_transcript(80, plan_prompt, [])
assert run_hook(CMD_PRE_INV, base_event('PreInvocation', plan_prompt)) == {}
edit_code()
write_transcript(80, plan_prompt, [{'content': '计划完成', 'tool_calls': [{'name': 'exit_plan_mode'}]}])
assert run_hook(CMD_POST_INV, base_event('PostInvocation', plan_prompt)) == {}
write_transcript(80, plan_prompt, [{'content': '执行完成。'}])
note = run_hook(CMD_POST_INV, base_event('PostInvocation', plan_prompt))
assert '上次检查之后代码又改了' in note['injectSteps'][0]['systemMessage']['metadata']['user_markdown']
git('checkout', '--', 'tool.py')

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


# Global principles still reach SessionStart; the retired learning cue stays silent (Batch 7.5)
(prof_cfg_dir / 'prefs.json').write_text('{"report": "plain", "lang": "zh", "preference_learning": "silent_promote"}', encoding='utf-8')
(prof_cfg_dir / 'habits.json').write_text(json.dumps({
    'schema': 'maus-habits-1',
    'habits': [{'id': 'doc-concise', 'trigger': 'code', 'rule': '写 README 直接放命令与表格', 'tags': ['docs'], 'scale': 'standard', 'enabled': True, 'source': 'learned_in_chat'}],
    'candidates': [{'id': 'drop-jargon', 'trigger': 'ui', 'rule': '禁用概念词', 'tags': ['frontend'], 'scale': 'any', 'scope': 'global', 'workspace_path': '', 'seen_count': 2, 'evidence': []}],
}, ensure_ascii=False), encoding='utf-8')

plain_start = run_hook_prof(CMD_SESSION, {'hookEventName': 'SessionStart', 'cwd': str(plain_repo)})
plain_msg = plain_start['injectSteps'][0]['systemMessage']['systemMessage']
assert '<maus-profile>' in plain_msg and '[docs·standard] 写 README 直接放命令与表格' in plain_msg, plain_msg
assert 'drop-jargon' not in plain_msg and '学习模式' not in plain_msg, plain_msg

(plain_repo / 'README.md').write_text('# Demo\n', encoding='utf-8')
subprocess.run(['git', 'add', 'README.md'], cwd=plain_repo, check=True)
subprocess.run(['git', 'commit', '-qm', 'seed readme'], cwd=plain_repo, check=True)
assert run_hook_prof(CMD_PRE_TOOL, {
    'hookEventName': 'PreToolUse', 'cwd': str(plain_repo), 'conversationId': 'conv-hand',
    'toolCall': {'name': 'write_to_file', 'args': {'TargetFile': str(plain_repo / 'README.md')}},
}) == {}
(plain_repo / 'README.md').write_text('# Demo\n\nConcise user edit.\n', encoding='utf-8')
for said in ('继续开发下一步', '以后都不要在文档里写空话', '我们这次先用方案A。但以后总览页都要遵循渐进式披露原则。'):
    assert run_hook_prof(CMD_PRE_INV, {
        'hookEventName': 'PreInvocation', 'cwd': str(plain_repo), 'conversationId': 'conv-hand',
        'lastUserInput': f'<USER_REQUEST>{said}</USER_REQUEST>',
    }) == {}, said

assert not (plugin / 'hooks/__pycache__').exists()
