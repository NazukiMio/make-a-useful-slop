import hashlib
import importlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
RUNTIME = importlib.import_module('runtime_bridge').locate()
sys.path.insert(0, str(RUNTIME / 'lib'))
_core = importlib.import_module('handoff_core')
_sessions = importlib.import_module('sessions')
_guard = importlib.import_module('commit_guard')
_policy = importlib.import_module('policy')
git_root = _core.git_root
read_profile = _core.read_profile

GUARDRAILS = RUNTIME / 'guardrails'


def is_default_turn(event, submitted_at):
    path = event.get('transcript_path')
    if event.get('permission_mode') == 'plan' or not isinstance(path, str):
        return False
    with Path(path).open('rb') as transcript:
        transcript.seek(max(0, submitted_at - 65_536))
        lines = transcript.read(1_048_576).splitlines()
    turn = event['turn_id']
    encoded_turn = turn.encode()
    for line in reversed(lines):
        if b'"turn_context"' not in line or encoded_turn not in line:
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict) or record.get('type') != 'turn_context':
            continue
        context = record.get('payload')
        if isinstance(context, dict) and context.get('turn_id') == turn:
            mode = context.get('collaboration_mode')
            return isinstance(mode, dict) and mode.get('mode') == 'default'
    return False


def pre_tool_use(event, data):
    tool_input = event.get('tool_input')
    if not isinstance(tool_input, dict):
        return None
    cwd = event.get('cwd')
    repo = _core.guarded_repo(Path(cwd)) if isinstance(cwd, str) and Path(cwd).is_dir() else None
    watch_repo = repo or (git_root(cwd) if isinstance(cwd, str) and Path(cwd).is_dir() else None)
    name = event.get('tool_name')
    command = tool_input.get('command')
    if name != 'Bash' and watch_repo is not None:
        raws_w = _policy.patch_paths(command) if name == 'apply_patch' else [
            tool_input.get(key) for key in ('file_path', 'path', 'notebook_path') if tool_input.get(key)]
        rels_w = [rel for raw in raws_w for rel in (_policy.repo_rel(watch_repo, raw, cwd) or [])]
        _core.record_touched_files(data, event.get('session_id'), watch_repo, rels_w)
    if repo is None:
        return None
    grants = _policy.load_grants(data, event.get('session_id'), repo)
    active = read_profile(repo, GUARDRAILS) is not None
    if name == 'Bash':
        decision = _policy.shell_decision(command, grants, _guard.configured_aliases(cwd), repo=repo, cwd=cwd,
                                          config_active=active)
    else:
        raws = _policy.patch_paths(command) if name == 'apply_patch' else [
            tool_input.get(key) for key in ('file_path', 'path', 'notebook_path') if tool_input.get(key)]
        rels = [rel for raw in raws for rel in (_policy.repo_rel(repo, raw, cwd) or [])]
        decision = _policy.file_decision('write', rels, grants, config_active=active)
    decision = _policy.without_dialog(decision)
    if decision is None:
        return None
    return {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': decision[0],
                                   'permissionDecisionReason': decision[1]}}


def handle(event):
    _sessions.record(_core, 'codex', event, event.get('cwd'))
    name = event.get('hook_event_name')
    data = os.environ.get('PLUGIN_DATA')
    if name == 'PreToolUse':
        return pre_tool_use(event, data)
    if name == 'UserPromptSubmit' and isinstance(event.get('cwd'), str) and Path(event['cwd']).is_dir():
        guarded = _core.guarded_repo(Path(event['cwd']))
        if guarded is not None:
            _policy.record_grants(data, event.get('session_id'), guarded, event.get('prompt'))
            _core.remember_language(event.get('prompt'))
    session, turn = event.get('session_id'), event.get('turn_id')
    if not all(isinstance(value, str) and value for value in (data, session, turn)):
        return None
    key = hashlib.sha256(json.dumps([session, turn]).encode()).hexdigest()
    marker = Path(data) / 'handoff' / key

    if name == 'UserPromptSubmit':
        cwd_str = event.get('cwd')
        cwd_path = Path(cwd_str) if isinstance(cwd_str, str) and Path(cwd_str).is_dir() else None
        repo = git_root(cwd_path) if cwd_path else None
        cues = [c for c in (
            _core.learning_turn_cue(data, session, repo, event.get('prompt')),
            _core.critique_turn_cue(repo, event.get('prompt')),
        ) if c]
        if event.get('permission_mode') != 'plan':
            explicit = _core.wants_check(event.get('prompt'))
            if (repo is not None and read_profile(repo, GUARDRAILS) is not None
                    and (explicit or _core.checks_enabled(repo, GUARDRAILS))):
                path = event.get('transcript_path')
                try:
                    submitted_at = Path(path).stat().st_size if isinstance(path, str) else 0
                except OSError:
                    submitted_at = 0
                registration = {'repo': str(repo), 'submitted_at': submitted_at, 'explicit': explicit,
                                'explore': (not explicit) and _core.is_explore_turn(event.get('prompt')),
                                'start': _core.code_state(repo)}
                marker.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=marker.parent,
                                                 delete=False) as pending:
                    json.dump(registration, pending)
                os.replace(pending.name, marker)
        if cues:
            return {'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit', 'additionalContext': '\n'.join(cues)}}
        return None

    if name != 'Stop':
        return None
    if isinstance(event.get('cwd'), str) and Path(event['cwd']).is_dir() and event.get('permission_mode') != 'plan':
        _core.snapshot_touched_files(data, session, git_root(event['cwd']))
    try:
        contents = marker.read_text(encoding='utf-8')
        marker.unlink()
    except FileNotFoundError:
        return None
    registration = json.loads(contents)
    if not isinstance(registration, dict) or not isinstance(registration.get('submitted_at'), int):
        return None
    bounced = registration.get('bounced') is True
    if event.get('stop_hook_active') and not bounced:
        return None
    try:
        if not is_default_turn(event, registration['submitted_at']):
            return None
    except (OSError, ValueError):
        return None
    try:
        repo = git_root(event['cwd'])
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    if repo is None or str(repo) != registration['repo']:
        return None
    try:
        records = _core.transcript_records(event.get('transcript_path'), registration['submitted_at'])
    except (OSError, ValueError):
        records = []
    verdict = _core.turn_verdict(repo, GUARDRAILS, registration, _core.last_assistant_text(event), records,
                                 bounced=bounced)
    if verdict is None:
        return None
    action, text = verdict
    if action == 'bounce':
        marker.write_text(json.dumps({**registration, 'bounced': True}), encoding='utf-8')
        return {'decision': 'block', 'reason': text}
    return {'systemMessage': f'MakeAUsefulSlop · {text}'}


if __name__ == '__main__':
    try:
        event = json.load(sys.stdin)
        output = handle(event) if isinstance(event, dict) else None
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        output = None
    if output:
        print(json.dumps(output, ensure_ascii=False))
