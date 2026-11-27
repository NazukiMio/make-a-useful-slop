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
TRIGGER = _core.TRIGGER
check_report = _core.check_report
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


def handle(event):
    name = event.get('hook_event_name')
    data = os.environ.get('PLUGIN_DATA')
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
                and (explicit or _core.delivery_enabled(repo, GUARDRAILS))):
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
        if not bounced and not _core.delivery_due(repo, registration, _core.last_assistant_text(event)):
            return None
        profile = read_profile(repo, GUARDRAILS)
        message = check_report(repo, profile, GUARDRAILS) if profile else '当前仓库的 .guardrails/profile 缺失或无效。'
    except (OSError, ValueError, subprocess.TimeoutExpired):
        message = '无法读取或检查本轮交付证据。'
    if not message:
        return None
    if bounced:
        return {'systemMessage': f'MakeAUsefulSlop · {_core.still_failing_notice(message)}'}
    if not registration.get('explicit', True):
        marker.write_text(json.dumps({**registration, 'bounced': True}), encoding='utf-8')
        return {'decision': 'block', 'reason': _core.bounce_reason(message)}
    return {'systemMessage': f'MakeAUsefulSlop · {message}'}


if __name__ == '__main__':
    try:
        event = json.load(sys.stdin)
        output = handle(event) if isinstance(event, dict) else None
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        output = None
    if output:
        print(json.dumps(output, ensure_ascii=False))
