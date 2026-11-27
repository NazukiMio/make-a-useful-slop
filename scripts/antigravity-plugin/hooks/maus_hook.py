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


def _load_core():
    hooks_dir = Path(__file__).resolve().parent
    if str(hooks_dir) not in sys.path:
        sys.path.insert(0, str(hooks_dir))
    return importlib.import_module('handoff_core')


_core = _load_core()
check_report = _core.check_report
git_root = _core.git_root
read_profile = _core.read_profile
read_profile_details = _core.read_profile_details
_guard = importlib.import_module('commit_guard')

GUARDRAILS = Path(__file__).resolve().parents[1] / 'skills/make-a-useful-slop/resources/.guardrails'
DEFAULT_MODE_FILE = Path(__file__).resolve().parent / 'handoff-mode.txt'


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


def default_handoff_mode(plugin_data):
    candidates = []
    if isinstance(plugin_data, str) and plugin_data:
        candidates.append(Path(plugin_data) / 'handoff-mode')
    candidates.append(DEFAULT_MODE_FILE)
    return _core.default_handoff_mode(candidates)


def parse_trigger(raw_input, default_mode):
    if not isinstance(raw_input, str):
        return None
    match = re.search(r'<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>', raw_input, re.DOTALL)
    return _core.requested_mode(match.group(1) if match else raw_input, default_mode)


def inspect_transcript(event):
    result = {'turn_key': None, 'is_ending': False, 'exited_plan': False, 'final_text': None}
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


def handle_session_start(cwd):
    repo = git_root(cwd) if cwd else None
    if repo is None:
        return {}
    details = read_profile_details(repo, GUARDRAILS)
    if details is None:
        return {}
    msg = f"MakeAUsefulSlop active: level={details['level']}"
    if details['high_risk_paths']:
        msg += f"; high_risk_paths={details['high_risk_paths']}"
    msg += ". Load skill 'make-a-useful-slop' for planning, coding, or review."
    msg += _core.report_context()
    return {'injectSteps': [{'systemMessage': {'systemMessage': msg}}]}


def handle_pre_tool_use(event, cwd):
    repo = git_root(cwd) if cwd else None
    if repo is None or read_profile(repo, GUARDRAILS) is None:
        return {}
    tool_call = event.get('toolCall')
    if not isinstance(tool_call, dict):
        return {}
    name = tool_call.get('name')
    args = tool_call.get('args')
    if not isinstance(args, dict):
        return {}
    if name == 'read_file':
        raw_path = args.get('Path')
        if not isinstance(raw_path, str) or not raw_path:
            return {}
        target = Path(raw_path)
        if not target.is_absolute():
            target = cwd / target
        try:
            rel = target.resolve().relative_to(repo).as_posix()
        except (OSError, ValueError):
            return {}
        if _core.protected_rel(rel):
            return {
                'decision': 'force_ask',
                'reason': f'MakeAUsefulSlop 规则限制读取 {rel}，请人类明确确认后再放行。',
            }
        return {}
    if name == 'run_command':
        command = args.get('CommandLine')
        reason = _guard.is_blocked_git_commit(command, known_aliases=_guard.configured_aliases(cwd))
        if reason:
            return {'decision': 'deny', 'reason': reason}
        reason = _guard.confirm_request(command)
        if reason:
            return {'decision': 'force_ask', 'reason': reason}
    return {}


def handle_pre_invocation(event, cwd):
    fallback = default_handoff_mode(os.environ.get('PLUGIN_DATA'))
    mode = parse_trigger(event.get('lastUserInput'), fallback)
    if cwd is None:
        return {}
    repo = git_root(cwd)
    if repo is None or read_profile(repo, GUARDRAILS) is None:
        return {}
    turn_info = inspect_transcript(event)
    marker = marker_path(event, turn_info['turn_key'])
    if marker is None or marker.exists():
        return {}
    prune_markers(marker.parent)
    write_json_atomic(marker, {'repo': str(repo), 'mode': mode or fallback, 'explicit': mode is not None,
                               'start': _core.code_state(repo), 'consumed': False})
    return {}


def verify_repo_state(cwd, registration, final_text, *, due_checked=False):
    if cwd is None:
        return None
    repo = git_root(cwd)
    if repo is None or str(repo) != registration.get('repo'):
        return None
    if not due_checked and not _core.delivery_due(repo, registration, final_text):
        return None
    profile = read_profile(repo, GUARDRAILS)
    if profile is None:
        return '当前仓库的 .guardrails/profile 缺失或无效。'
    return check_report(repo, profile, GUARDRAILS)


def checked(cwd, registration, final_text, **kwargs):
    try:
        return verify_repo_state(cwd, registration, final_text, **kwargs)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return '无法读取或检查本轮交付证据。'


def user_note(text):
    return {'injectSteps': [{'systemMessage': {
        'systemMessage': '', 'metadata': {'user_markdown': f'> **MakeAUsefulSlop 交付检查**：{text}'},
    }}]}


def handle_post_invocation(event, cwd):
    turn_info = inspect_transcript(event)
    marker = marker_path(event, turn_info['turn_key'])
    if marker is None:
        return {}
    registration = load_marker(marker)
    if not registration or registration.get('consumed'):
        return {}
    auto = not registration.get('explicit', True)
    if (auto and not registration.get('bounced')) or (not auto and registration.get('mode') != 'remind'):
        return {}
    if not turn_info['is_ending'] or turn_info['exited_plan']:
        return {}
    write_json_atomic(marker, {**registration, 'consumed': True})
    message = checked(cwd, registration, turn_info['final_text'], due_checked=auto)
    if not message:
        return {}
    return user_note(_core.still_failing_notice(message) if auto else message)


def handle_stop(event, cwd):
    turn_info = inspect_transcript(event)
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
    if not registration.get('explicit', True):
        message = checked(cwd, registration, turn_info['final_text'])
        if not message:
            return {}
        write_json_atomic(marker, {**registration, 'bounced': True})
        return {'decision': 'continue', 'reason': _core.bounce_reason(message)}
    if registration.get('mode') != 'enforce':
        return {}
    message = checked(cwd, registration, turn_info['final_text'])
    if not message:
        return {}
    return {
        'decision': 'continue',
        'reason': (
            f'MakeAUsefulSlop · {message} '
            '请先补齐提交并运行 .guardrails/verify.sh，或在回复中明确说明原因后结束。'
        ),
    }


def handle(event):
    name = event.get('hookEventName')
    cwd = resolve_cwd(event)
    if name == 'SessionStart':
        return handle_session_start(cwd)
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
