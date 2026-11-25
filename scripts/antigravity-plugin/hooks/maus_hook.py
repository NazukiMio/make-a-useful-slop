import hashlib
import importlib
import json
import os
import re
import shlex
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
read_profile_details = _core.read_profile_details

GUARDRAILS = Path(__file__).resolve().parents[1] / 'skills/make-a-useful-slop/resources/.guardrails'
DEFAULT_MODE_FILE = Path(__file__).resolve().parent / 'handoff-mode.txt'
GIT_GLOBAL_VALUE_FLAGS = {
    '-C', '-c', '--git-dir', '--work-tree', '--namespace', '--super-prefix', '--exec-path', '--config-env',
}
GIT_COMMIT_VALUE_FLAGS = {
    '-m', '--message', '-F', '--file', '-C', '--reuse-message', '-c', '--reedit-message',
    '-t', '--template', '--author', '--date', '--fixup', '--squash', '--cleanup',
    '--untracked-files', '-u', '-S', '--gpg-sign', '--trailer',
}
GIT_COMMIT_SHORT_VALUE_CHARS = {'m', 'F', 'C', 'c', 't', 'u', 'S'}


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
    for path in candidates:
        try:
            mode = path.read_text(encoding='utf-8').strip()
        except OSError:
            continue
        if mode in ('remind', 'enforce'):
            return mode
    return 'remind'


def parse_trigger(raw_input, default_mode):
    if not isinstance(raw_input, str):
        return None
    match = re.search(r'<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>', raw_input, re.DOTALL)
    body = match.group(1) if match else raw_input
    first_line = ''
    for line in body.splitlines():
        stripped = line.strip()
        if stripped:
            first_line = stripped
            break
    if first_line == TRIGGER:
        return default_mode
    if first_line in (f'{TRIGGER} 提醒', f'{TRIGGER} --remind'):
        return 'remind'
    if first_line in (f'{TRIGGER} 拦回', f'{TRIGGER} --enforce'):
        return 'enforce'
    return None


def inspect_transcript(event):
    result = {'turn_key': None, 'is_ending': False, 'exited_plan': False}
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


def split_shell_segments(command):
    segments = []
    current = []
    quote = None
    i = 0
    n = len(command)
    while i < n:
        ch = command[i]
        if quote == "'":
            if ch == "'":
                quote = None
            current.append(ch)
            i += 1
        elif quote == '"':
            if ch == '\\' and i + 1 < n:
                current.append(command[i:i + 2])
                i += 2
                continue
            if ch == '"':
                quote = None
            current.append(ch)
            i += 1
        else:
            if ch == '\\' and i + 1 < n:
                current.append(command[i:i + 2])
                i += 2
                continue
            if ch in ("'", '"'):
                quote = ch
                current.append(ch)
                i += 1
                continue
            if command[i:i + 2] in ('&&', '||'):
                segments.append(''.join(current))
                current = []
                i += 2
                continue
            if ch in (';', '\n', '|'):
                segments.append(''.join(current))
                current = []
                i += 1
                continue
            current.append(ch)
            i += 1
    segments.append(''.join(current))
    return segments


def tokenize_segment(segment):
    try:
        return shlex.split(segment)
    except ValueError:
        return segment.split()


def is_env_assignment(token):
    return '=' in token and not token.startswith('-') and token.split('=', 1)[0].replace('_', 'a').isalnum()


def is_blocked_git_commit(command):
    if not isinstance(command, str) or 'commit' not in command:
        return None
    for segment in split_shell_segments(command):
        tokens = tokenize_segment(segment)
        idx = 0
        while idx < len(tokens) and is_env_assignment(tokens[idx]):
            idx += 1
        if idx >= len(tokens) or Path(tokens[idx]).name != 'git':
            continue
        idx += 1
        hooks_override = False
        subcommand = None
        while idx < len(tokens):
            tok = tokens[idx]
            if tok == '--':
                idx += 1
                if idx < len(tokens):
                    subcommand = tokens[idx]
                    idx += 1
                break
            if tok == '-c':
                if idx + 1 < len(tokens) and tokens[idx + 1].lower().startswith('core.hookspath='):
                    hooks_override = True
                idx += 2
                continue
            if tok.startswith('-c') and len(tok) > 2:
                if tok[2:].lower().startswith('core.hookspath='):
                    hooks_override = True
                idx += 1
                continue
            if tok.startswith('--config-env='):
                if tok.split('=', 1)[1].lower().startswith('core.hookspath='):
                    hooks_override = True
                idx += 1
                continue
            if tok in GIT_GLOBAL_VALUE_FLAGS:
                idx += 2
                continue
            if tok.startswith('-'):
                idx += 1
                continue
            subcommand = tok
            idx += 1
            break
        if subcommand != 'commit':
            continue
        if hooks_override:
            return 'MakeAUsefulSlop 禁止在提交时通过 -c core.hooksPath 绕过提交门禁。'
        while idx < len(tokens):
            tok = tokens[idx]
            if tok == '--':
                break
            if tok == '--no-verify':
                return 'MakeAUsefulSlop 禁止使用 git commit --no-verify 绕过提交门禁。'
            if tok in GIT_COMMIT_VALUE_FLAGS:
                idx += 2
                continue
            if tok.startswith('--'):
                idx += 1
                continue
            if tok.startswith('-') and len(tok) >= 2:
                for ch in tok[1:]:
                    if ch in GIT_COMMIT_SHORT_VALUE_CHARS:
                        break
                    if ch == 'n':
                        return 'MakeAUsefulSlop 禁止使用 git commit -n/--no-verify 绕过提交门禁。'
            idx += 1
    return None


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
        if rel == 'docs/human' or rel.startswith('docs/human/') or rel == 'docs/spec/deferred.md':
            return {
                'decision': 'force_ask',
                'reason': f'MakeAUsefulSlop 规则限制读取 {rel}，请人类明确确认后再放行。',
            }
        return {}
    if name == 'run_command':
        reason = is_blocked_git_commit(args.get('CommandLine'))
        if reason:
            return {'decision': 'deny', 'reason': reason}
    return {}


def handle_pre_invocation(event, cwd):
    mode = parse_trigger(event.get('lastUserInput'), default_handoff_mode(os.environ.get('PLUGIN_DATA')))
    if mode is None or cwd is None:
        return {}
    repo = git_root(cwd)
    if repo is None or read_profile(repo, GUARDRAILS) is None:
        return {}
    turn_info = inspect_transcript(event)
    marker = marker_path(event, turn_info['turn_key'])
    if marker is None or marker.exists():
        return {}
    write_json_atomic(marker, {'repo': str(repo), 'mode': mode, 'consumed': False})
    return {}


def verify_repo_state(cwd, expected_repo):
    if cwd is None:
        return None
    repo = git_root(cwd)
    if repo is None or str(repo) != expected_repo:
        return None
    profile = read_profile(repo, GUARDRAILS)
    if profile is None:
        return '当前仓库的 .guardrails/profile 缺失或无效。'
    return check_report(repo, profile, GUARDRAILS)


def handle_post_invocation(event, cwd):
    turn_info = inspect_transcript(event)
    marker = marker_path(event, turn_info['turn_key'])
    if marker is None:
        return {}
    registration = load_marker(marker)
    if not registration or registration.get('consumed') or registration.get('mode') != 'remind':
        return {}
    if not turn_info['is_ending'] or turn_info['exited_plan']:
        return {}
    write_json_atomic(marker, {**registration, 'consumed': True})
    try:
        message = verify_repo_state(cwd, registration.get('repo'))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        message = '无法读取或检查本轮交付证据。'
    if not message:
        return {}
    return {
        'injectSteps': [
            {
                'systemMessage': {
                    'systemMessage': '',
                    'metadata': {'user_markdown': f'> **MakeAUsefulSlop 交付检查**：{message}'},
                }
            }
        ]
    }


def handle_stop(event, cwd):
    turn_info = inspect_transcript(event)
    marker = marker_path(event, turn_info['turn_key'])
    if marker is None:
        return {}
    registration = load_marker(marker)
    if not registration or registration.get('consumed'):
        return {}
    if event.get('terminationReason') != 'NO_TOOL_CALL':
        write_json_atomic(marker, {**registration, 'consumed': True})
        return {}
    if turn_info['exited_plan']:
        return {}
    write_json_atomic(marker, {**registration, 'consumed': True})
    if registration.get('mode') != 'enforce':
        return {}
    try:
        message = verify_repo_state(cwd, registration.get('repo'))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        message = '无法读取或检查本轮交付证据。'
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
