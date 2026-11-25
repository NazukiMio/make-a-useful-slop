import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

GUARDRAILS = Path(__file__).resolve().parents[1] / 'skills/make-a-useful-slop/resources/.guardrails'
REPORT = 'artifacts/verify-report.json'
TRIGGER = 'MAUS 交付检查'


def run(cwd, args, *, input_text=None):
    return subprocess.run(
        args, cwd=cwd, input=input_text, capture_output=True, text=True, timeout=4, check=False,
    )


def git(cwd, *args):
    return run(cwd, ['git', '--no-optional-locks', *args])


def local_file(path):
    return path.is_file() and path.resolve() == path


def git_root(cwd):
    root = git(cwd, 'rev-parse', '--show-toplevel')
    if root.returncode == 0:
        return Path(root.stdout.rstrip('\n')).resolve()
    return None


def read_profile(repo):
    if not local_file(repo / '.guardrails/profile'):
        return None
    profile = run(repo, ['bash', '-c', 'source "$1" && read_profile', '_', GUARDRAILS / 'lib.sh'])
    if profile.returncode == 0:
        return profile.stdout.strip()
    return None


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


def check_report(repo, profile):
    status = git(repo, 'status', '--porcelain', '--untracked-files=normal', '--', '.', ':(exclude)artifacts')
    if status.returncode != 0:
        return '无法读取 Git 工作区状态。'
    if status.stdout:
        return '工作区有未提交变更，验证报告无法覆盖当前工作区。'
    head = git(repo, 'rev-parse', '--verify', 'HEAD')
    if head.returncode != 0:
        return '仓库还没有提交，验证报告需要绑定到提交。'
    report_path = repo / REPORT
    if not report_path.exists() and not report_path.is_symlink():
        return f'缺少 {REPORT}。'
    if not local_file(report_path):
        return f'{REPORT} 不是仓库内的普通文件。'
    with report_path.open(encoding='utf-8') as report_file:
        contents = report_file.read(1_048_577)
    if len(contents) > 1_048_576:
        return f'{REPORT} 超出了检查大小。'
    schema = GUARDRAILS / 'verify-report.schema.json'
    validation = run(
        repo, ['bash', '-c', 'source "$1" && validate_report_schema "$2" /dev/fd/3 3<&0', '_',
               GUARDRAILS / 'lib.sh', schema], input_text=contents,
    )
    if validation.returncode != 0:
        return f'{REPORT} 不符合 v5.0 报告格式。'
    report = json.loads(contents)
    if report['head_sha'] != head.stdout.strip():
        return '验证报告对应旧提交。'
    if report['profile_level'] != profile:
        return '验证报告与当前护栏档位不一致。'
    if not report['overall_pass'] or not report['worktree_clean']:
        return '当前提交的护栏验证未通过。'
    return None


def handle(event):
    name = event.get('hook_event_name')
    data = os.environ.get('PLUGIN_DATA')
    session, turn = event.get('session_id'), event.get('turn_id')
    if not all(isinstance(value, str) and value for value in (data, session, turn)):
        return None
    key = hashlib.sha256(json.dumps([session, turn]).encode()).hexdigest()
    marker = Path(data) / 'handoff' / key

    if name == 'UserPromptSubmit':
        if event.get('permission_mode') == 'plan' or event.get('prompt', '').partition('\n')[0].strip() != TRIGGER:
            return None
        repo = git_root(event['cwd'])
        if repo is not None and read_profile(repo) is not None:
            path = event.get('transcript_path')
            try:
                submitted_at = Path(path).stat().st_size if isinstance(path, str) else 0
            except OSError:
                submitted_at = 0
            marker.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=marker.parent,
                                             delete=False) as pending:
                json.dump({'repo': str(repo), 'submitted_at': submitted_at}, pending)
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
    try:
        if not is_default_turn(event, registration['submitted_at']):
            return None
    except (OSError, ValueError):
        return None
    try:
        repo = git_root(event['cwd'])
        if repo is None or str(repo) != registration['repo']:
            return None
        profile = read_profile(repo)
        if profile is None:
            return '当前仓库的 .guardrails/profile 缺失或无效。'
        return check_report(repo, profile)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return '无法读取或检查本轮交付证据。'


if __name__ == '__main__':
    try:
        event = json.load(sys.stdin)
        message = handle(event) if isinstance(event, dict) else None
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        message = None
    if message:
        print(json.dumps({'systemMessage': f'MakeAUsefulSlop · {message}'}, ensure_ascii=False))
