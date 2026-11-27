import hashlib
import importlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))
_core = importlib.import_module('handoff_core')
_guard = importlib.import_module('commit_guard')
_policy = importlib.import_module('policy')

GUARDRAILS = HOOKS_DIR.parent / 'skills/make-a-useful-slop/resources/.guardrails'
DEFAULT_MODE_FILE = HOOKS_DIR / 'handoff-mode.txt'


def event_cwd(event):
    cwd = event.get('cwd')
    if isinstance(cwd, str) and cwd and Path(cwd).is_dir():
        return Path(cwd)
    return None


def maus_repo(cwd):
    if cwd is None:
        return None
    repo = _core.git_root(cwd)
    if repo is None or _core.read_profile(repo, GUARDRAILS) is None:
        return None
    return repo


def session_start(event):
    cwd = event_cwd(event)
    repo = _core.guarded_repo(cwd)
    if repo is None:
        return None
    details = _core.read_profile_details(repo, GUARDRAILS)
    if details is None:
        context = _core.PROFILE_BROKEN
    else:
        context = (f"MakeAUsefulSlop plugin active: {_core.profile_summary(details)} "
                   "Load skill 'make-a-useful-slop' for planning, coding, or review; "
                   "use the read-only 'maus-reviewer' agent for independent review.")
        context += _core.report_context()
    return {'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': context}}


def locate(raw, cwd):
    if not isinstance(raw, str) or not raw or cwd is None:
        return None, []
    try:
        typed = Path(os.path.normpath(Path(raw) if Path(raw).is_absolute() else cwd.resolve() / raw))
        anchor = next((p for p in [typed, *typed.parents] if p.is_dir() and not p.is_symlink()), None)
    except (OSError, RuntimeError):
        return None, []
    repo = _core.guarded_repo(anchor)
    return repo, _policy.repo_rel(repo, str(typed), cwd) or []


def plugin_data():
    return os.environ.get('CLAUDE_PLUGIN_DATA')


def pre_tool_use(event):
    tool_input = event.get('tool_input')
    if not isinstance(tool_input, dict):
        return None
    cwd = event_cwd(event)
    name = event.get('tool_name')
    session = event.get('session_id')
    if name == 'Bash':
        command = tool_input.get('command')
        repo = _core.guarded_repo(cwd)
        if not isinstance(command, str) or repo is None:
            return None
        grants = _policy.load_grants(plugin_data(), session, repo)
        decision = _policy.shell_decision(command, grants, _guard.configured_aliases(cwd), repo=repo, cwd=cwd,
                                          config_active=_core.read_profile(repo, GUARDRAILS) is not None)
    else:
        if name in ('Read', 'Grep'):
            kind, raw = 'read', tool_input.get('file_path') if name == 'Read' else tool_input.get('path')
        elif name in ('Edit', 'Write', 'MultiEdit', 'NotebookEdit'):
            kind, raw = 'write', tool_input.get('file_path') or tool_input.get('notebook_path')
        else:
            return None
        repo, rels = locate(raw, cwd)
        if repo is None:
            return None
        decision = _policy.file_decision(kind, rels, _policy.load_grants(plugin_data(), session, repo),
                                         config_active=_core.read_profile(repo, GUARDRAILS) is not None)
    if decision is None:
        return None
    return {'hookSpecificOutput': {
        'hookEventName': 'PreToolUse', 'permissionDecision': decision[0], 'permissionDecisionReason': decision[1],
    }}


def marker_path(event):
    data = os.environ.get('CLAUDE_PLUGIN_DATA')
    session = event.get('session_id')
    if not (isinstance(data, str) and data and isinstance(session, str) and session):
        return None
    return Path(data) / 'handoff' / hashlib.sha256(session.encode('utf-8')).hexdigest()


def default_mode():
    data = os.environ.get('CLAUDE_PLUGIN_DATA')
    return _core.default_handoff_mode([*([Path(data) / 'handoff-mode'] if data else []), DEFAULT_MODE_FILE])


def user_prompt_submit(event):
    guarded = _core.guarded_repo(event_cwd(event))
    if guarded is not None:
        _policy.record_grants(plugin_data(), event.get('session_id'), guarded, event.get('prompt'))
    marker = marker_path(event)
    if marker is None:
        return
    marker.unlink(missing_ok=True)
    if event.get('permission_mode') == 'plan':
        return
    fallback = default_mode()
    mode = _core.requested_mode(event.get('prompt'), fallback)
    repo = maus_repo(event_cwd(event))
    if repo is None or (mode is None and not _core.checks_enabled(repo, GUARDRAILS)):
        return
    path = event.get('transcript_path')
    try:
        submitted_at = Path(path).stat().st_size if isinstance(path, str) else 0
    except OSError:
        submitted_at = 0
    registration = {'repo': str(repo), 'mode': mode or fallback, 'explicit': mode is not None,
                    'start': _core.code_state(repo), 'submitted_at': submitted_at}
    marker.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=marker.parent, delete=False) as pending:
        json.dump(registration, pending)
    os.replace(pending.name, marker)


def stop(event):
    marker = marker_path(event)
    if marker is None:
        return None
    try:
        registration = json.loads(marker.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    marker.unlink(missing_ok=True)
    if not isinstance(registration, dict) or registration.get('mode') not in ('remind', 'enforce'):
        return None
    bounced = registration.get('bounced') is True
    if event.get('permission_mode') == 'plan' or (event.get('stop_hook_active') and not bounced):
        return None
    cwd = event_cwd(event)
    repo = _core.git_root(cwd) if cwd else None
    if repo is None or str(repo) != registration.get('repo'):
        return None
    try:
        records = _core.transcript_records(event.get('transcript_path'), registration.get('submitted_at', 0))
        problem = _core.turn_problem(repo, GUARDRAILS, registration, _core.last_assistant_text(event), records,
                                     bounced=bounced)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        problem = 'delivery', '无法读取或检查本轮交付证据。'
    if not problem:
        return None
    kind, message = problem
    if bounced:
        return {'systemMessage': f'MakeAUsefulSlop：{_core.still_failing_notice(message)}'}
    if not registration.get('explicit', True):
        marker.write_text(json.dumps({**registration, 'bounced': True}), encoding='utf-8')
        return {'decision': 'block', 'reason': _core.bounce_reason(message) if kind == 'delivery' else message}
    if registration['mode'] == 'remind':
        return {'systemMessage': f'MakeAUsefulSlop 交付检查：{message}'}
    return {'decision': 'block', 'reason': (
        f'MakeAUsefulSlop · {message} 请先补齐提交并运行 .guardrails/verify.sh，或在回复中明确说明原因后结束。'
    )}


HANDLERS = {
    'SessionStart': session_start, 'PreToolUse': pre_tool_use,
    'UserPromptSubmit': user_prompt_submit, 'Stop': stop,
}


if __name__ == '__main__':
    try:
        payload = json.load(sys.stdin)
        handler = HANDLERS.get(payload.get('hook_event_name')) if isinstance(payload, dict) else None
        response = handler(payload) if handler else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired):
        response = None
    if response:
        print(json.dumps(response, ensure_ascii=False))
