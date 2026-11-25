import json
import os
import subprocess
import sys
from pathlib import Path

marketplace, sandbox = map(Path, sys.argv[1:])
index = json.loads((marketplace / '.agents/plugins/marketplace.json').read_text())
plugin = marketplace / index['plugins'][0]['source']['path']
manifest = json.loads((plugin / '.codex-plugin/plugin.json').read_text())
assert manifest['name'] == 'make-a-useful-slop'
hooks = json.loads((plugin / manifest['hooks']).read_text())['hooks']
assert set(hooks) == {'UserPromptSubmit', 'Stop'}

repo = sandbox / 'handoff-repo'
repo.mkdir()
env = {**os.environ, 'PLUGIN_ROOT': str(plugin), 'PLUGIN_DATA': str(sandbox / 'handoff-data')}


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
        'turn_id': str(turn), 'permission_mode': 'default', 'prompt': 'MAUS 交付检查\n检查证据',
        'transcript_path': str(transcript),
        **overrides,
    }
    command = hooks[name][0]['hooks'][0]['command']
    result = subprocess.run(['bash', '-c', command], env=env, input=json.dumps(event),
                            capture_output=True, text=True, check=True)
    if result.stdout:
        output = json.loads(result.stdout)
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
(repo / '.guardrails').mkdir()
(repo / '.guardrails/profile').write_text('level=standard\n')
git('add', '.')
git('commit', '-qm', 'Initialize fixture')

assert not hook('UserPromptSubmit', 2, prompt='普通对话\nMAUS 交付检查')
assert not hook('Stop', 2)
assert not hook('UserPromptSubmit', 3, permission_mode='plan')
assert not hook('Stop', 3)
assert '缺少 artifacts/verify-report.json' in handoff(4)

report = repo / 'artifacts/verify-report.json'
report.parent.mkdir()
report.write_text('{invalid')
assert '不符合 v5.0' in handoff(5)

document = {
    'schema_version': '5.0', 'profile_level': 'standard', 'head_sha': git('rev-parse', 'HEAD'),
    'gate2_sha': '', 'init_sha': '', 'diff_base': '', 'timestamp_utc': '2026-01-01T00:00:00Z',
    'manifest_ok': False, 'worktree_clean': True, 'tamper_files': [], 'suppression_hits': [],
    'high_risk_files': [], 'audit_required': False, 'gitleaks_exit': 0, 'comment_exit': 0,
    'lint_exit': 0, 'test_exit': 0, 'overall_pass': True,
}
report.write_text(json.dumps(document))
assert not handoff(6)
assert not hook('UserPromptSubmit', 7)
assert not hook('Stop', 7, session_id='other-session')
assert not hook('Stop', 7)
(repo / 'untracked.txt').touch()
assert '未提交变更' in handoff(8)
git('add', 'untracked.txt')
git('commit', '-qm', 'Advance fixture')
assert '旧提交' in handoff(9)
document.update(head_sha=git('rev-parse', 'HEAD'), overall_pass=False, test_exit=1)
report.write_text(json.dumps(document))
assert '验证未通过' in handoff(10)
assert not hook('UserPromptSubmit', 11)
(repo / '.guardrails/profile').unlink()
assert '.guardrails/profile 缺失或无效' in hook('Stop', 11)
assert not hook('Stop', 11)
env['PLUGIN_DATA'] = '/dev/null'
assert not hook('Stop', 12)
env['PLUGIN_DATA'] = str(sandbox / 'handoff-data')
(repo / '.guardrails/profile').write_text('level=standard\n')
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
