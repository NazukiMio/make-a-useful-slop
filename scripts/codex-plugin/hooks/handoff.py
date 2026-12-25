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
read_level = _core.read_level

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
    name = event.get('tool_name')
    command = tool_input.get('command')
    if repo is None:
        return None
    grants = _policy.load_grants(repo)
    active = read_level(repo, GUARDRAILS) is not None
    if name == 'Bash':
        decision = _policy.shell_decision(command, grants, _guard.configured_aliases(cwd), repo=repo, cwd=cwd,
                                          config_active=active, frozen=_policy.load_frozen(repo))
    else:
        raws = _policy.patch_paths(command) if name == 'apply_patch' else [
            tool_input.get(key) for key in ('file_path', 'path', 'notebook_path') if tool_input.get(key)]
        rels = [rel for raw in raws for rel in (_policy.repo_rel(repo, raw, cwd) or [])]
        decision = _policy.file_decision('write', rels, grants, config_active=active, frozen=_policy.load_frozen(repo))
    decision = _policy.without_dialog(decision)
    if decision is None:
        return None
    return {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': decision[0],
                                   'permissionDecisionReason': decision[1]}}


def slow_git(event):
    tool_input, cwd = event.get('tool_input'), event.get('cwd')
    if event.get('hook_event_name') != 'PreToolUse' or event.get('tool_name') != 'Bash' or not isinstance(cwd, str) \
            or not isinstance(tool_input, dict):
        return None
    decision = _policy.slow_git_decision(tool_input.get('command'), _core.guarded_without_git(cwd))
    return decision and {'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': decision[0],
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
        cue = _core.critique_turn_cue(repo, event.get('prompt'))
        cues = [cue] if cue else []
        if (event.get('permission_mode') != 'plan' and repo is not None
                and read_level(repo, GUARDRAILS) is not None and _core.checks_enabled(repo, GUARDRAILS)):
            path = event.get('transcript_path')
            try:
                submitted_at = Path(path).stat().st_size if isinstance(path, str) else 0
            except OSError:
                submitted_at = 0
            registration = {'repo': str(repo), 'submitted_at': submitted_at, 'start': _core.code_state(repo)}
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
    try:
        contents = marker.read_text(encoding='utf-8')
        marker.unlink()
    except FileNotFoundError:
        return None
    registration = json.loads(contents)
    if not isinstance(registration, dict) or not isinstance(registration.get('submitted_at'), int):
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
        text = _core.turn_verdict(repo, GUARDRAILS, registration)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        text = _core.failed('unreadable')
    return {'systemMessage': f'MakeAUsefulSlop · {text}'} if text else None


if __name__ == '__main__':
    try:
        event = json.load(sys.stdin)
        output = handle(event) if isinstance(event, dict) else None
    except subprocess.TimeoutExpired:
        output = slow_git(event)
    except (OSError, ValueError, KeyError):
        output = None
    if output:
        print(json.dumps(output, ensure_ascii=False))
