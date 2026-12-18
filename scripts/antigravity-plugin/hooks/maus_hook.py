import hashlib
import importlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
RUNTIME = importlib.import_module('runtime_bridge').locate()
sys.path.insert(0, str(RUNTIME / 'lib'))
_core = importlib.import_module('handoff_core')
_sessions = importlib.import_module('sessions')
check_report = _core.check_report
git_root = _core.git_root
read_profile = _core.read_profile
read_profile_details = _core.read_profile_details
_guard = importlib.import_module('commit_guard')
_policy = importlib.import_module('policy')

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
_OFFICIAL_SKILL = PLUGIN_ROOT / 'skills/make-a-useful-slop-official'
SKILL_NAME = 'make-a-useful-slop-official' if _OFFICIAL_SKILL.is_dir() else 'make-a-useful-slop'
SKILL_ALIAS = 'maus-o' if SKILL_NAME == 'make-a-useful-slop-official' else 'maus'
GUARDRAILS = RUNTIME / 'guardrails'


def resolve_cwd(event):
    cwd = event.get('cwd')
    if isinstance(cwd, str) and cwd:
        path = Path(cwd)
        if path.is_dir():
            return path
    workspaces = event.get('workspacePaths')
    if isinstance(workspaces, list) and workspaces and isinstance(workspaces[0], str):
        path = Path(workspaces[0])
        if path.is_dir():
            return path
    return None


def inspect_transcript(event):
    result = {'turn_key': None, 'is_ending': False, 'exited_plan': False, 'final_text': None, 'records': []}
    path = event.get('transcriptPath')
    if isinstance(path, str) and path:
        try:
            raw_lines = Path(path).read_text(encoding='utf-8', errors='replace').splitlines()
        except OSError:
            raw_lines = []
        records = []
        for raw in raw_lines:
            if not raw.strip():
                continue
            try:
                rec = json.loads(raw)
            except ValueError:
                continue
            if isinstance(rec, dict):
                records.append(rec)
        last_user_idx = None
        for idx in range(len(records) - 1, -1, -1):
            if records[idx].get('type') == 'USER_INPUT':
                last_user_idx = idx
                step_idx = records[idx].get('step_index')
                if step_idx is not None:
                    result['turn_key'] = f'step:{step_idx}'
                break
        if last_user_idx is not None:
            after = records[last_user_idx + 1:]
            result['records'] = after
            if after:
                tail = after[-1]
                content = tail.get('content')
                if (
                    tail.get('type') == 'PLANNER_RESPONSE'
                    and not tail.get('tool_calls')
                    and isinstance(content, str)
                    and bool(content.strip())
                ):
                    result['is_ending'] = True
                    result['final_text'] = content
                for rec in reversed(after):
                    if rec.get('type') == 'PLANNER_RESPONSE':
                        tool_calls = rec.get('tool_calls') or []
                        if any(isinstance(tc, dict) and tc.get('name') == 'exit_plan_mode' for tc in tool_calls):
                            result['exited_plan'] = True
                        break
    if result['turn_key'] is None:
        raw_input = event.get('lastUserInput')
        text = raw_input if isinstance(raw_input, str) else ''
        digest = hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]
        result['turn_key'] = f"init:{event.get('initialNumSteps', 0)}:{digest}"
    return result


def write_json_atomic(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as tmp:
        json.dump(payload, tmp, ensure_ascii=False)
    os.replace(tmp.name, path)


def load_marker(marker):
    try:
        data = json.loads(marker.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return data


def prune_markers(directory, max_age=7 * 86400):
    cutoff = time.time() - max_age
    try:
        entries = list(os.scandir(directory))
    except OSError:
        return
    for entry in entries:
        try:
            if entry.is_file(follow_symlinks=False) and entry.stat().st_mtime < cutoff:
                os.unlink(entry.path)
        except OSError:
            continue


def marker_path(event, turn_key):
    plugin_data = os.environ.get('PLUGIN_DATA')
    conv_id = event.get('conversationId')
    if not all(isinstance(v, str) and v for v in (plugin_data, conv_id, turn_key)):
        return None
    key = hashlib.sha256(json.dumps([conv_id, turn_key]).encode('utf-8')).hexdigest()
    return Path(plugin_data) / 'handoff' / key


def _active_session_path():
    return _core.prefs_path().with_name('active-session.json')


def record_active_session(event, cwd):
    if cwd is None:
        return
    try:
        resolved = cwd.resolve()
        ws = git_root(resolved) or resolved
        home = Path.home().resolve()
        if not ws.is_dir() or ws == ws.parent or ws == home:
            return
        sess_path = _active_session_path()
        if sess_path.is_symlink() or sess_path.parent.is_symlink():
            return
        ws_str = str(ws)
        conv_raw = event.get('conversationId') if isinstance(event, dict) else ''
        conv_id = conv_raw.strip()[:120] if isinstance(conv_raw, str) else ''
        now_iso = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        recent = []
        if sess_path.is_file() and sess_path.stat().st_size <= 32768:
            try:
                old = json.loads(sess_path.read_text(encoding='utf-8'))
                if isinstance(old, dict) and isinstance(old.get('recent_sessions'), list):
                    for item in old['recent_sessions']:
                        if isinstance(item, dict) and isinstance(item.get('workspace_path'), str):
                            wp = item['workspace_path'].strip()
                            if wp and wp != ws_str:
                                recent.append({
                                    'workspace_path': wp,
                                    'name': str(item.get('name') or Path(wp).name or wp)[:80],
                                    'conversation_id': str(item.get('conversation_id') or '')[:120],
                                    'updated_at': str(item.get('updated_at') or '')[:32],
                                })
            except (OSError, ValueError):
                recent = []
        entry = {
            'workspace_path': ws_str,
            'name': (ws.name or ws_str)[:80],
            'conversation_id': conv_id,
            'updated_at': now_iso,
        }
        payload = {
            'schema': 'maus-session-1',
            'workspace_path': ws_str,
            'name': entry['name'],
            'conversation_id': conv_id,
            'updated_at': now_iso,
            'recent_sessions': [entry] + recent[:7],
        }
        write_json_atomic(sess_path, payload)
    except (OSError, ValueError, RuntimeError):
        return


def handle_session_start(event, cwd):
    record_active_session(event, cwd)
    repo = _core.guarded_repo(cwd)
    if repo is None:
        plain_repo = git_root(cwd) if cwd is not None else None
        pctx = _core.profile_context(plain_repo, guarded=False)
        if not pctx:
            return {}
        return {'injectSteps': [{'systemMessage': {'systemMessage': _core.language_line() + pctx}}]}
    details = read_profile_details(repo, GUARDRAILS)
    if details is None:
        warning = _core.profile_warning(repo)
        if warning is None:
            return {}
        msg = _core.language_line() + warning
    else:
        msg = _core.language_line() + f"MakeAUsefulSlop active: {_core.profile_summary(details)}"
        msg += f" Load skill '{SKILL_NAME}' (alias: '{SKILL_ALIAS}') for planning, coding, or review."
        msg += _core.report_context()
        msg += _core.profile_context(repo, guarded=True)
    return {'injectSteps': [{'systemMessage': {'systemMessage': msg}}]}


READ_TOOLS = {'read_file', 'view_file'}
WRITE_TOOLS = {'write_to_file', 'replace_file_content', 'multi_replace_file_content', 'edit_file', 'create_file',
               'delete_file'}
PATH_KEYS = ('TargetFile', 'AbsolutePath', 'Path', 'FilePath', 'file_path', 'path')


def handle_pre_tool_use(event, cwd):
    tool_call = event.get('toolCall')
    if not isinstance(tool_call, dict) or not isinstance(tool_call.get('args'), dict):
        return {}
    name, args = tool_call.get('name'), tool_call['args']
    if name in WRITE_TOOLS and cwd is not None:
        watch_repo = git_root(cwd)
        if watch_repo is not None:
            watch_rels = [rel for key in PATH_KEYS if isinstance(args.get(key), str)
                          for rel in (_policy.repo_rel(watch_repo, args[key], cwd) or [])]
            _core.record_touched_files(os.environ.get('PLUGIN_DATA'), event.get('conversationId'), watch_repo, watch_rels)
    repo = _core.guarded_repo(cwd)
    if repo is None:
        return {}
    grants = _policy.load_grants(os.environ.get('PLUGIN_DATA'), event.get('conversationId'), repo)
    active = read_profile(repo, GUARDRAILS) is not None
    if name == 'run_command':
        decision = _policy.shell_decision(args.get('CommandLine'), grants, _guard.configured_aliases(cwd), repo=repo,
                                          cwd=cwd, config_active=active)
    elif name in READ_TOOLS or name in WRITE_TOOLS:
        rels = [rel for key in PATH_KEYS if isinstance(args.get(key), str)
                for rel in (_policy.repo_rel(repo, args[key], cwd) or [])]
        raws = [args[key] for key in PATH_KEYS if isinstance(args.get(key), str)]
        decision = _policy.file_decision('read' if name in READ_TOOLS else 'write', rels, grants, config_active=active,
                                         raws=raws)
    else:
        return {}
    if decision is None:
        return {}
    return {'decision': 'force_ask' if decision[0] == 'ask' else decision[0], 'reason': decision[1]}


def handle_pre_invocation(event, cwd):
    record_active_session(event, cwd)
    if cwd is None:
        return {}
    guarded = _core.guarded_repo(cwd)
    raw = event.get('lastUserInput')
    match = re.search(r'<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>', raw, re.DOTALL) if isinstance(raw, str) else None
    user_text = match.group(1) if match else (raw if isinstance(raw, str) else '')
    explicit = _core.wants_check(user_text)
    if guarded is not None and match:
        _policy.record_grants(os.environ.get('PLUGIN_DATA'), event.get('conversationId'), guarded, user_text)
        _core.remember_language(user_text)
    repo = git_root(cwd)
    cues = [c for c in (
        _core.learning_turn_cue(os.environ.get('PLUGIN_DATA'), event.get('conversationId'), repo, user_text),
        _core.critique_turn_cue(repo, user_text),
    ) if c]
    if repo is not None and read_profile(repo, GUARDRAILS) is not None and (explicit or _core.checks_enabled(repo, GUARDRAILS)):
        turn_info = inspect_transcript(event)
        marker = marker_path(event, turn_info['turn_key'])
        if marker is not None and not marker.exists():
            prune_markers(marker.parent)
            write_json_atomic(marker, {'repo': str(repo), 'explicit': explicit,
                                       'explore': (not explicit) and _core.is_explore_turn(user_text),
                                       'start': _core.code_state(repo), 'consumed': False})
    if cues:
        return {'injectSteps': [{'systemMessage': {'systemMessage': '\n'.join(cues)}}]}
    return {}


def checked(cwd, registration, turn_info, *, bounced=False):
    repo = git_root(cwd) if cwd is not None else None
    if repo is None or str(repo) != registration.get('repo'):
        return None
    return _core.turn_verdict(repo, GUARDRAILS, registration, turn_info['final_text'], turn_info['records'],
                              bounced=bounced)


def user_note(text):
    return {'injectSteps': [{'systemMessage': {
        'systemMessage': '', 'metadata': {'user_markdown': f'> **MakeAUsefulSlop 交付检查**：{text}'},
    }}]}


def handle_post_invocation(event, cwd):
    turn_info = inspect_transcript(event)
    if turn_info['is_ending'] and not turn_info['exited_plan'] and cwd is not None:
        _core.snapshot_touched_files(os.environ.get('PLUGIN_DATA'), event.get('conversationId'), git_root(cwd))
    marker = marker_path(event, turn_info['turn_key'])
    if marker is None:
        return {}
    registration = load_marker(marker)
    if not registration or registration.get('consumed'):
        return {}
    bounced = registration.get('bounced') is True
    if not registration.get('explicit', True) and not bounced:
        return {}
    if not turn_info['is_ending'] or turn_info['exited_plan']:
        return {}
    verdict = checked(cwd, registration, turn_info, bounced=bounced)
    if verdict is not None and verdict[0] == 'bounce':
        return {}
    write_json_atomic(marker, {**registration, 'consumed': True})
    return user_note(verdict[1]) if verdict else {}


def handle_stop(event, cwd):
    turn_info = inspect_transcript(event)
    if event.get('terminationReason') == 'NO_TOOL_CALL' and not turn_info['exited_plan'] and cwd is not None:
        _core.snapshot_touched_files(os.environ.get('PLUGIN_DATA'), event.get('conversationId'), git_root(cwd))
    marker = marker_path(event, turn_info['turn_key'])
    if marker is None:
        return {}
    registration = load_marker(marker)
    if not registration or registration.get('consumed'):
        return {}
    if event.get('terminationReason') != 'NO_TOOL_CALL' or registration.get('bounced'):
        write_json_atomic(marker, {**registration, 'consumed': True})
        return {}
    if turn_info['exited_plan']:
        return {}
    write_json_atomic(marker, {**registration, 'consumed': True})
    verdict = checked(cwd, registration, turn_info)
    if verdict is None or verdict[0] != 'bounce':
        return {}
    write_json_atomic(marker, {**registration, 'bounced': True})
    return {'decision': 'continue', 'reason': verdict[1]}


def handle(event):
    _sessions.record(_core, 'antigravity-official' if SKILL_ALIAS == 'maus-o' else 'antigravity', event, resolve_cwd(event))
    name = event.get('hookEventName')
    cwd = resolve_cwd(event)
    if name == 'SessionStart':
        return handle_session_start(event, cwd)
    if name == 'PreToolUse':
        return handle_pre_tool_use(event, cwd)
    if name == 'PreInvocation':
        return handle_pre_invocation(event, cwd)
    if name == 'PostInvocation':
        return handle_post_invocation(event, cwd)
    if name == 'Stop':
        return handle_stop(event, cwd)
    return {}


if __name__ == '__main__':
    payload = None
    try:
        payload = json.load(sys.stdin)
        response = handle(payload) if isinstance(payload, dict) else {}
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        response = {}
    if isinstance(payload, dict) and payload.get('hookEventName') == 'PreToolUse' and response == {}:
        sys.exit(0)
    print(json.dumps(response, ensure_ascii=False))
