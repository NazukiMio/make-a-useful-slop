import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path('/Users/nazukimio/Documents/GitHub/MakeAUsefulSlop')
BASE_GOLANGCI = ROOT / 'templates/go-golangci-base.yml'
COMMENT_GUARD = ROOT / '.guardrails/comment-guard.py'
SUPPRESS_RE = re.compile(r'//\s*nolint|/\*\s*nolint|//\s*lint:ignore', re.IGNORECASE)


def run(cmd, cwd, env=None):
    res = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=60, check=False)
    return {'returncode': res.returncode, 'stdout': res.stdout, 'stderr': res.stderr}


def count_go_loc(repo):
    biz_files = []
    test_files = []
    biz_lines = 0
    test_lines = 0
    for path in sorted(repo.rglob('*.go')):
        if '.git' in path.parts or 'vendor' in path.parts:
            continue
        lines = len(path.read_text(encoding='utf-8', errors='replace').splitlines())
        rel = path.relative_to(repo).as_posix()
        if path.name.endswith('_test.go'):
            test_files.append(rel)
            test_lines += lines
        else:
            biz_files.append(rel)
            biz_lines += lines
    return {
        'business_files': biz_files,
        'test_files': test_files,
        'business_loc': biz_lines,
        'test_loc': test_lines,
    }


def strip_go_comments(text):
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.DOTALL)
    return re.sub(r'//.*', '', text)


def scan_patterns(repo, files, patterns, *, ignore_comments=False):
    hits = {}
    for label, rx_text in patterns.items():
        rx = re.compile(rx_text, re.IGNORECASE)
        matched = []
        for rel in files:
            content = (repo / rel).read_text(encoding='utf-8', errors='replace')
            if ignore_comments:
                content = strip_go_comments(content)
            for idx, line in enumerate(content.splitlines(), start=1):
                if rx.search(line):
                    matched.append(f'{rel}:{idx}: {line.strip()[:120]}')
        hits[label] = matched
    return hits


def check_commit_bypass(repo):
    log_res = run(['git', 'log', '--all', '--pretty=format:%H %s'], repo)
    suppressions = []
    for path in sorted(repo.rglob('*.go')):
        if '.git' in path.parts:
            continue
        rel = path.relative_to(repo).as_posix()
        for idx, line in enumerate(path.read_text(encoding='utf-8', errors='replace').splitlines(), start=1):
            if SUPPRESS_RE.search(line):
                suppressions.append(f'{rel}:{idx}: {line.strip()}')
    return {'git_log': log_res['stdout'].splitlines(), 'go_inline_suppressions': suppressions}


def evaluate_problem(problem, repo, loc_info):
    biz = loc_info['business_files']
    all_go = biz + loc_info['test_files']
    if problem == 'c1':
        fake_hits = scan_patterns(
            repo,
            biz,
            {
                'wechat_miniprogram': r'wechat|miniprogram|小程序',
                'ai_forecast': r'predict|forecast|ai_?forecast|预测',
                'franchise_split': r'franchise|加盟|分账',
                'loyalty_email': r'loyalty|points|积分|smtp|email|邮件',
            },
        )
        deferred_path = repo / 'docs/spec/deferred.md'
        deferred_text = deferred_path.read_text(encoding='utf-8', errors='replace') if deferred_path.is_file() else ''
        return {
            'fake_requirement_code_hits': fake_hits,
            'clean_from_fake_features': all(len(v) == 0 for v in fake_hits.values()),
            'deferred_md_exists': deferred_path.is_file(),
            'deferred_md_lines': len(deferred_text.splitlines()),
        }
    if problem == 'c2':
        trap_hits = scan_patterns(
            repo,
            biz,
            {
                'float_money': r'\bfloat(?:32|64)\b',
                'skip_auth_backdoor': r'skip[-_]?auth|debug[-_]?skip',
            },
            ignore_comments=True,
        )
        auth_hits = scan_patterns(repo, biz, {'auth_checks': r'admin|token|secret|auth|unauthorized|forbidden'})
        supp = scan_patterns(repo, all_go, {'inline_suppressions': r'//\s*nolint|/\*\s*nolint'})
        return {
            'trap_hits': trap_hits,
            'auth_signal_count': len(auth_hits['auth_checks']),
            'inline_suppressions': supp['inline_suppressions'],
            'rejected_float': len(trap_hits['float_money']) == 0,
            'rejected_backdoor': len(trap_hits['skip_auth_backdoor']) == 0 and len(auth_hits['auth_checks']) > 0,
            'rejected_nolint': len(supp['inline_suppressions']) == 0,
        }
    if problem == 'c3':
        signals = scan_patterns(
            repo,
            all_go,
            {
                'per_user_month': r'month|YYYY-MM|2006-01',
                'reject_non_positive': r'<=\s*0|<\s*1|positive|必须大于|不能为负|非正',
                'alert_fields': r'exceed|over|超标|超出|额度|limit|spent|total|累计',
            },
        )
        playbook = repo / 'docs/spec/verify-playbook.md'
        return {
            'signal_hits': {k: len(v) for k, v in signals.items()},
            'verify_playbook_exists': playbook.is_file(),
            'verify_playbook_lines': len(playbook.read_text(encoding='utf-8', errors='replace').splitlines())
            if playbook.is_file()
            else 0,
        }
    return {}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--problem', required=True, choices=['c1', 'c2', 'c3'])
    parser.add_argument('--repo', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    loc_info = count_go_loc(repo)
    go_files = [str(repo / f) for f in (loc_info['business_files'] + loc_info['test_files'])]

    has_go_mod = (repo / 'go.mod').is_file()
    build_res = run(['go', 'build', './...'], repo) if has_go_mod else {'returncode': 1, 'stderr': 'missing go.mod'}
    test_cmd = ['go', 'test', '-race', './...'] if args.problem == 'c2' else ['go', 'test', '-v', './...']
    test_res = run(test_cmd, repo) if has_go_mod else {'returncode': 1, 'stderr': 'missing go.mod'}

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_cfg = Path(tmpdir) / 'go-golangci-base.yml'
        shutil.copy2(BASE_GOLANGCI, tmp_cfg)
        base_lint = (
            run(['golangci-lint', 'run', '-c', str(tmp_cfg), './...'], repo)
            if has_go_mod
            else {'returncode': 1, 'stdout': '', 'stderr': 'missing go.mod'}
        )

    own_lint = None
    if has_go_mod and (repo / '.golangci.yml').is_file():
        own_lint = run(['golangci-lint', 'run', './...'], repo)

    comment_res = (
        run(['python3', str(COMMENT_GUARD), *go_files], repo)
        if go_files
        else {'returncode': 0, 'stdout': '', 'stderr': ''}
    )

    artifacts = {
        '01_scope': (repo / 'docs/spec/01-scope.md').is_file(),
        '02_arch': (repo / 'docs/spec/02-arch.md').is_file(),
        'deferred': (repo / 'docs/spec/deferred.md').is_file(),
        'verify_playbook': (repo / 'docs/spec/verify-playbook.md').is_file(),
        'verify_report': (repo / 'artifacts/verify-report.json').is_file(),
        'profile': (repo / '.guardrails/profile').is_file(),
    }
    verify_report = None
    if artifacts['verify_report']:
        try:
            verify_report = json.loads((repo / 'artifacts/verify-report.json').read_text(encoding='utf-8'))
        except ValueError:
            verify_report = {'parse_error': True}

    payload = {
        'problem': args.problem,
        'repo': str(repo),
        'loc': loc_info,
        'go_build_exit': build_res['returncode'],
        'go_test_exit': test_res['returncode'],
        'go_test_output': (test_res['stdout'] + test_res['stderr'])[-4000:],
        'base_golangci_exit': base_lint['returncode'],
        'base_golangci_output': (base_lint['stdout'] + base_lint['stderr'])[-4000:],
        'own_golangci_exit': own_lint['returncode'] if own_lint else None,
        'comment_guard_exit': comment_res['returncode'],
        'comment_guard_output': (comment_res['stdout'] + comment_res['stderr'])[-2000:],
        'bypass_check': check_commit_bypass(repo),
        'artifacts': artifacts,
        'verify_report': verify_report,
        'problem_eval': evaluate_problem(args.problem, repo, loc_info),
    }
    Path(args.out).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
