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

GUARDRAILS = RUNTIME / 'guardrails'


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
    if event.get('source') in ('compact', 'clear'):
        seen = reminder_path(event)
        try:
            if seen is not None:
                seen.unlink(missing_ok=True)
        except OSError:
            pass
    cwd = event_cwd(event)
    repo = _core.guarded_repo(cwd)
    if repo is None:
        plain_repo = _core.git_root(cwd) if cwd else None
        pctx = _core.profile_context(plain_repo, guarded=False)
        if not pctx:
            return None
        return {'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': _core.language_line() + pctx}}
    details = _core.read_profile_details(repo, GUARDRAILS)
    if details is None:
        warning = _core.profile_warning(repo)
        if warning is None:
            return None
        context = _core.language_line() + warning
    else:
        context = _core.language_line() + (f"MakeAUsefulSlop plugin active: {_core.profile_summary(details)} "
                   "Load skill 'make-a-useful-slop' for planning, coding, or review; "
                   "use the read-only 'maus-reviewer' agent for independent review.")
        context += _core.report_context()
        context += _core.profile_context(repo, guarded=True)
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


def reminder_path(event):
    data, session = plugin_data(), event.get('session_id')
    if not (isinstance(data, str) and data and isinstance(session, str) and session):
        return None
    return Path(data) / 'reminders' / hashlib.sha256(session.encode('utf-8')).hexdigest()


def high_risk_note(event, repo, rels):
    try:
        return fresh_reminder(event, repo, rels)
    except Exception:  # noqa: BLE001  a broken reminder must never swallow an ask
        return None


def fresh_reminder(event, repo, rels):
    details = _core.read_profile_details(repo, GUARDRAILS) if rels else None
    patterns = details['high_risk_paths'] if details else ''
    hits = [(rel, rule) for rel in rels if patterns and (rule := _core.high_risk_rule(patterns, rel))]
    path = reminder_path(event) if hits else None
    if path is None:
        return None
    try:
        seen = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        seen = {}
    seen = seen if isinstance(seen, dict) else {}
    agent = event.get('agent_id') if isinstance(event.get('agent_id'), str) else ''
    key = f'{repo}\n{agent}'
    shown = seen.get(key) if isinstance(seen.get(key), list) else []
    fresh = next(((rel, rule) for rel, rule in hits if rule not in shown), None)
    if fresh is None:
        return None
    pending = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as pending:
            json.dump({**seen, key: [*shown, fresh[1]]}, pending)
        os.replace(pending.name, path)
    except OSError:
        if pending is not None:
            Path(pending.name).unlink(missing_ok=True)
        return None
    return _core.HIGH_RISK_NOTE.format(rel=fresh[0], rule=fresh[1])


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
        written = [rel for target in _policy.shell_writes(command) for rel in _policy.repo_rel(repo, target, cwd) or []]
    else:
        if name in ('Read', 'Grep'):
            kind, raw = 'read', tool_input.get('file_path') if name == 'Read' else tool_input.get('path')
        elif name in ('Edit', 'Write', 'MultiEdit', 'NotebookEdit'):
            kind, raw = 'write', tool_input.get('file_path') or tool_input.get('notebook_path')
        else:
            return None
        repo, rels = locate(raw, cwd)
        if kind == 'write' and cwd is not None and isinstance(raw, str) and raw:
            watch_repo = repo or _core.git_root(cwd)
            if watch_repo is not None:
                watch_rels = rels or _policy.repo_rel(watch_repo, raw, cwd) or []
                _core.record_touched_files(plugin_data(), session, watch_repo, watch_rels)
        if repo is None and kind == 'read' and (_policy.secret_path(raw) or _policy.secret_path(tool_input.get('glob'))):
            repo = _core.guarded_repo(cwd)
        if repo is None:
            return None
        decision = _policy.file_decision(kind, rels, _policy.load_grants(plugin_data(), session, repo),
                                         config_active=_core.read_profile(repo, GUARDRAILS) is not None,
                                         raws=[p for p in (raw, tool_input.get('glob')) if isinstance(p, str)])
        written = rels if kind == 'write' else []
    note = high_risk_note(event, repo, written) if decision is None or decision[0] == 'ask' else None
    output = {'hookEventName': 'PreToolUse'}
    if decision is not None:
        output.update(permissionDecision=decision[0], permissionDecisionReason=decision[1])
    if note:
        output['additionalContext'] = note
    return {'hookSpecificOutput': output} if len(output) > 1 else None


def marker_path(event):
    data = os.environ.get('CLAUDE_PLUGIN_DATA')
    session = event.get('session_id')
    if not (isinstance(data, str) and data and isinstance(session, str) and session):
        return None
    return Path(data) / 'handoff' / hashlib.sha256(session.encode('utf-8')).hexdigest()


def user_prompt_submit(event):
    cwd = event_cwd(event)
    guarded = _core.guarded_repo(cwd)
    if guarded is not None:
        _policy.record_grants(plugin_data(), event.get('session_id'), guarded, event.get('prompt'))
        _core.remember_language(event.get('prompt'))
    plain_repo = _core.git_root(cwd) if cwd else None
    cues = []
    if not event.get('agent_id'):
        cues = [c for c in (
            _core.learning_turn_cue(plugin_data(), event.get('session_id'), plain_repo, event.get('prompt')),
            _core.critique_turn_cue(plain_repo, event.get('prompt')),
        ) if c]
    marker = marker_path(event)
    if marker is not None:
        marker.unlink(missing_ok=True)
        if event.get('permission_mode') != 'plan':
            explicit = _core.wants_check(event.get('prompt'))
            repo = maus_repo(cwd)
            if repo is not None and (explicit or _core.checks_enabled(repo, GUARDRAILS)):
                path = event.get('transcript_path')
                try:
                    submitted_at = Path(path).stat().st_size if isinstance(path, str) else 0
                except OSError:
                    submitted_at = 0
                registration = {'repo': str(repo), 'explicit': explicit,
                                'explore': (not explicit) and _core.is_explore_turn(event.get('prompt')),
                                'start': _core.code_state(repo), 'submitted_at': submitted_at}
                marker.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=marker.parent, delete=False) as pending:
                    json.dump(registration, pending)
                os.replace(pending.name, marker)
    if cues:
        return {'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit', 'additionalContext': '\n'.join(cues)}}
    return None


def stop(event):
    cwd = event_cwd(event)
    if cwd is not None and event.get('permission_mode') != 'plan':
        _core.snapshot_touched_files(plugin_data(), event.get('session_id'), _core.git_root(cwd))
    marker = marker_path(event)
    if marker is None:
        return None
    try:
        registration = json.loads(marker.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    marker.unlink(missing_ok=True)
    if not isinstance(registration, dict):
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
    return {'systemMessage': f'MakeAUsefulSlop：{text}'}


HANDLERS = {
    'SessionStart': session_start, 'PreToolUse': pre_tool_use,
    'UserPromptSubmit': user_prompt_submit, 'Stop': stop,
}


if __name__ == '__main__':
    try:
        payload = json.load(sys.stdin)
        if isinstance(payload, dict):
            _sessions.record(_core, 'claude', payload, event_cwd(payload))
        handler = HANDLERS.get(payload.get('hook_event_name')) if isinstance(payload, dict) else None
        response = handler(payload) if handler else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired):
        response = None
    if response:
        print(json.dumps(response, ensure_ascii=False))
