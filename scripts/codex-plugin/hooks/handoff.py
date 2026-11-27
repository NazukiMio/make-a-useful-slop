import hashlib
import importlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def _load_core():
    hooks_dir = Path(__file__).resolve().parent
    if str(hooks_dir) not in sys.path:
        sys.path.insert(0, str(hooks_dir))
    return importlib.import_module('handoff_core')


_core = _load_core()
_guard = importlib.import_module('commit_guard')
_policy = importlib.import_module('policy')
TRIGGER = _core.TRIGGER
git_root = _core.git_root
read_profile = _core.read_profile

GUARDRAILS = Path(__file__).resolve().parents[1] / 'skills/make-a-useful-slop/resources/.guardrails'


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
    cwd = event.get('cwd')
    repo = _core.guarded_repo(Path(cwd)) if isinstance(cwd, str) and Path(cwd).is_dir() else None
    if repo is None or not isinstance(tool_input, dict):
        return None
    grants = _policy.load_grants(data, event.get('session_id'), repo)
    active = read_profile(repo, GUARDRAILS) is not None
    name = event.get('tool_name')
    command = tool_input.get('command')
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
    name = event.get('hook_event_name')
    data = os.environ.get('PLUGIN_DATA')
    if name == 'PreToolUse':
        return pre_tool_use(event, data)
    if name == 'UserPromptSubmit' and isinstance(event.get('cwd'), str) and Path(event['cwd']).is_dir():
        guarded = _core.guarded_repo(Path(event['cwd']))
        if guarded is not None:
            _policy.record_grants(data, event.get('session_id'), guarded, event.get('prompt'))
    session, turn = event.get('session_id'), event.get('turn_id')
    if not all(isinstance(value, str) and value for value in (data, session, turn)):
        return None
    key = hashlib.sha256(json.dumps([session, turn]).encode()).hexdigest()
    marker = Path(data) / 'handoff' / key

    if name == 'UserPromptSubmit':
        if event.get('permission_mode') == 'plan':
            return None
        explicit = event.get('prompt', '').partition('\n')[0].strip() == TRIGGER
        repo = git_root(event['cwd'])
        if (repo is not None and read_profile(repo, GUARDRAILS) is not None
                and (explicit or _core.checks_enabled(repo, GUARDRAILS))):
            path = event.get('transcript_path')
            try:
                submitted_at = Path(path).stat().st_size if isinstance(path, str) else 0
            except OSError:
                submitted_at = 0
            registration = {'repo': str(repo), 'submitted_at': submitted_at, 'explicit': explicit,
                            'start': _core.code_state(repo)}
            marker.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=marker.parent,
                                             delete=False) as pending:
                json.dump(registration, pending)
            os.replace(pending.name, marker)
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
        if repo is None or str(repo) != registration['repo']:
            return None
        records = _core.transcript_records(event.get('transcript_path'), registration['submitted_at'])
        problem = _core.turn_problem(repo, GUARDRAILS, registration, _core.last_assistant_text(event), records,
                                     bounced=bounced)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        problem = 'delivery', '无法读取或检查本轮交付证据。'
    if not problem:
        return None
    kind, message = problem
    if bounced:
        return {'systemMessage': f'MakeAUsefulSlop · {_core.still_failing_notice(message)}'}
    if not registration.get('explicit', True):
        marker.write_text(json.dumps({**registration, 'bounced': True}), encoding='utf-8')
        return {'decision': 'block', 'reason': _core.bounce_reason(message) if kind == 'delivery' else message}
    return {'systemMessage': f'MakeAUsefulSlop · {message}'}


if __name__ == '__main__':
    try:
        event = json.load(sys.stdin)
        output = handle(event) if isinstance(event, dict) else None
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        output = None
    if output:
        print(json.dumps(output, ensure_ascii=False))
