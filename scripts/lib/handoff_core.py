import json
import subprocess
from pathlib import Path

REPORT = 'artifacts/verify-report.json'
TRIGGER = 'MAUS 交付检查'
LEGACY_SCHEMA_VERSIONS = {'5.0'}
PROTECTED_DIR = 'docs/human'
PROTECTED_FILE = 'docs/spec/deferred.md'
TRIGGER_MODES = {
    f'{TRIGGER} 提醒': 'remind', f'{TRIGGER} --remind': 'remind',
    f'{TRIGGER} 拦回': 'enforce', f'{TRIGGER} --enforce': 'enforce',
}


def run(cwd, args, *, input_text=None):
    return subprocess.run(
        args, cwd=cwd, input=input_text, capture_output=True, text=True, timeout=4, check=False,
    )


def git(cwd, *args):
    return run(cwd, ['git', '--no-optional-locks', *args])


def local_file(path):
    return path.is_file() and path.resolve() == path


def protected_rel(rel):
    folded = rel.casefold()
    return folded in (PROTECTED_DIR, PROTECTED_FILE) or folded.startswith(f'{PROTECTED_DIR}/')


def git_root(cwd):
    root = git(cwd, 'rev-parse', '--show-toplevel')
    if root.returncode == 0:
        return Path(root.stdout.rstrip('\n')).resolve()
    return None


def read_profile(repo, guardrails_dir):
    if not local_file(repo / '.guardrails/profile'):
        return None
    profile = run(repo, ['bash', '-c', 'source "$1" && read_profile', '_', guardrails_dir / 'lib.sh'])
    if profile.returncode == 0:
        return profile.stdout.strip()
    return None


def read_profile_details(repo, guardrails_dir):
    level = read_profile(repo, guardrails_dir)
    if level is None:
        return None
    high_risk = ''
    for raw in (repo / '.guardrails/profile').read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        if line.startswith('high_risk_paths='):
            high_risk = line.partition('=')[2].strip()
    return {'level': level, 'high_risk_paths': high_risk}


def schema_version(schema):
    return json.loads(schema.read_text(encoding='utf-8'))['properties']['schema_version']['const']


def gate_version(guardrails):
    try:
        return (guardrails / 'VERSION').read_text(encoding='utf-8').strip() or 'unknown'
    except OSError:
        return 'unknown'


def version_drift(repo, guardrails_dir):
    ours, theirs = gate_version(guardrails_dir), gate_version(repo / '.guardrails')
    if ours == theirs:
        return ''
    return f'仓库门禁版本 {theirs} 与插件版本 {ours} 不一致，请先按 bootstrap.md 更新 .guardrails/ 再重跑 verify.sh。'


def accept_legacy_schema(contents, current):
    try:
        document = json.loads(contents)
    except ValueError:
        return contents
    if isinstance(document, dict) and document.get('schema_version') in LEGACY_SCHEMA_VERSIONS:
        return json.dumps({**document, 'schema_version': current})
    return contents


def check_report(repo, profile, guardrails_dir):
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
    schema = guardrails_dir / 'verify-report.schema.json'
    contents = accept_legacy_schema(contents, schema_version(schema))
    validation = run(
        repo,
        ['bash', '-c', 'source "$1" && validate_report_schema "$2" /dev/fd/3 3<&0', '_',
         guardrails_dir / 'lib.sh', schema],
        input_text=contents,
    )
    if validation.returncode != 0:
        return f'{REPORT} 不符合 schema {schema_version(schema)} 报告格式。{version_drift(repo, guardrails_dir)}'
    report = json.loads(contents)
    if report['head_sha'] != head.stdout.strip():
        return '验证报告对应旧提交。'
    if report['profile_level'] != profile:
        return '验证报告与当前护栏档位不一致。'
    if not report['overall_pass'] or not report['worktree_clean']:
        return '当前提交的护栏验证未通过。'
    return None


def default_handoff_mode(candidates):
    for path in candidates:
        try:
            mode = path.read_text(encoding='utf-8').strip()
        except OSError:
            continue
        if mode in ('remind', 'enforce'):
            return mode
    return 'remind'


def requested_mode(text, default_mode):
    if not isinstance(text, str):
        return None
    first = next((line.strip() for line in text.splitlines() if line.strip()), '')
    if first == TRIGGER:
        return default_mode
    return TRIGGER_MODES.get(first)
