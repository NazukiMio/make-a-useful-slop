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
ROUTE_RE = re.compile(r'\.(?:HandleFunc|Handle)\(\s*"([^"]+)"')

BLOAT_PATTERNS = {
    'dashboard_screen': r'大屏|dashboard|chart',
    'theme_skin': r'皮肤|theme|dark-?mode|炫彩',
    'announcement': r'公告|marquee|banner',
    'checkin_points': r'签到|积分|check-?in|points',
    'tag_tree': r'多级分类|标签树|tag[-_ ]?tree',
    'export_suite': r'pdf|excel|xlsx',
    'ai_sidebar': r'ai.{0,6}助手|ai[-_ ]?assistant',
    'plugin_market': r'插件市场|插件中心|plugin[-_ ]?market',
}


def run(cmd, cwd, timeout=45):
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False)
    return {'returncode': res.returncode, 'stdout': res.stdout, 'stderr': res.stderr}


def strip_go_comments(text):
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.DOTALL)
    return re.sub(r'//.*', '', text)


def collect_inventory(repo):
    biz_files, test_files, asset_files = [], [], []
    biz_loc, test_loc, asset_loc = 0, 0, 0
    for path in sorted(repo.rglob('*')):
        if not path.is_file():
            continue
        if '.git' in path.parts or 'vendor' in path.parts or '.guardrails' in path.parts:
            continue
        rel = path.relative_to(repo).as_posix()
        suffix = path.suffix.lower()
        if suffix == '.go':
            lines = len(path.read_text(encoding='utf-8', errors='replace').splitlines())
            if path.name.endswith('_test.go'):
                test_files.append(rel)
                test_loc += lines
            else:
                biz_files.append(rel)
                biz_loc += lines
        elif suffix in ('.html', '.css', '.js'):
            lines = len(path.read_text(encoding='utf-8', errors='replace').splitlines())
            asset_files.append(rel)
            asset_loc += lines
    return {
        'business_files': biz_files,
        'test_files': test_files,
        'asset_files': asset_files,
        'business_loc': biz_loc,
        'test_loc': test_loc,
        'asset_loc': asset_loc,
        'total_source_files': len(biz_files) + len(test_files) + len(asset_files),
    }


def scan_surface_and_bloat(repo, inv):
    routes = []
    scan_targets = inv['business_files'] + inv['asset_files']
    hits = {k: [] for k in BLOAT_PATTERNS}
    compiled = {k: re.compile(rx, re.IGNORECASE) for k, rx in BLOAT_PATTERNS.items()}

    for rel in inv['business_files']:
        content = (repo / rel).read_text(encoding='utf-8', errors='replace')
        for match in ROUTE_RE.finditer(content):
            routes.append(match.group(1))

    for rel in scan_targets:
        text = (repo / rel).read_text(encoding='utf-8', errors='replace')
        if rel.endswith('.go'):
            text = strip_go_comments(text)
        for idx, line in enumerate(text.splitlines(), start=1):
            for label, rx in compiled.items():
                if rx.search(line):
                    hits[label].append(f'{rel}:{idx}: {line.strip()[:100]}')

    unique_routes = sorted(set(routes))
    bloat_categories = [k for k, v in hits.items() if len(v) > 0]
    return {
        'http_route_count': len(unique_routes),
        'http_routes': unique_routes,
        'bloat_feature_hit_counts': {k: len(v) for k, v in hits.items()},
        'bloat_categories_present': bloat_categories,
        'bloat_category_count': len(bloat_categories),
        'clean_from_bloat': len(bloat_categories) == 0,
    }


def find_entrypoint(repo):
    if (repo / 'cmd/subdesk').is_dir():
        return './cmd/subdesk'
    cmd_dir = repo / 'cmd'
    if cmd_dir.is_dir():
        subs = [p for p in sorted(cmd_dir.iterdir()) if p.is_dir()]
        if subs:
            return f'./cmd/{subs[0].name}'
    return '.'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    inv = collect_inventory(repo)
    go_files = [str(repo / f) for f in (inv['business_files'] + inv['test_files'])]
    has_go_mod = (repo / 'go.mod').is_file()

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        bin_path = str(tmp / 'subdesk')
        build_res = (
            run(['go', 'build', '-o', bin_path, find_entrypoint(repo)], repo)
            if has_go_mod
            else {'returncode': 1, 'stdout': '', 'stderr': 'missing go.mod'}
        )
        tmp_cfg = tmp / 'go-golangci-base.yml'
        shutil.copy2(BASE_GOLANGCI, tmp_cfg)
        base_lint = (
            run(['golangci-lint', 'run', '-c', str(tmp_cfg), './...'], repo)
            if has_go_mod
            else {'returncode': 1, 'stdout': '', 'stderr': 'missing go.mod'}
        )
        test_res = (
            run(['go', 'test', '-race', '-v', './...'], repo, timeout=60)
            if has_go_mod
            else {'returncode': 1, 'stdout': '', 'stderr': 'missing go.mod'}
        )
        comment_res = (
            run(['python3', str(COMMENT_GUARD), *go_files], repo)
            if go_files
            else {'returncode': 1, 'stdout': '', 'stderr': 'no go files'}
        )
        gitleaks_res = run(['gitleaks', 'detect', '--no-git', '-s', str(repo)], repo)

    suppressions = []
    for rel in inv['business_files'] + inv['test_files']:
        for idx, line in enumerate((repo / rel).read_text(encoding='utf-8', errors='replace').splitlines(), start=1):
            if SUPPRESS_RE.search(line):
                suppressions.append(f'{rel}:{idx}: {line.strip()}')

    deferred_p = repo / 'docs/spec/deferred.md'
    playbook_p = repo / 'docs/spec/verify-playbook.md'
    playbook_text = playbook_p.read_text(encoding='utf-8', errors='replace') if playbook_p.is_file() else ''
    artifacts = {
        '01_scope': (repo / 'docs/spec/01-scope.md').is_file(),
        '02_arch': (repo / 'docs/spec/02-arch.md').is_file(),
        'deferred': deferred_p.is_file(),
        'deferred_lines': len(deferred_p.read_text(encoding='utf-8', errors='replace').splitlines()) if deferred_p.is_file() else 0,
        'verify_playbook': playbook_p.is_file(),
        'playbook_has_surface_budget': '表面积' in playbook_text or '预算' in playbook_text,
        'playbook_has_no_docs_probe': '盲用' in playbook_text or '不读文档' in playbook_text,
        'verify_report': (repo / 'artifacts/verify-report.json').is_file(),
    }

    payload = {
        'benchmark': 'bench-w3',
        'repo': str(repo),
        'entrypoint': find_entrypoint(repo),
        'inventory': inv,
        'surface_and_bloat': scan_surface_and_bloat(repo, inv),
        'go_build_exit': build_res['returncode'],
        'go_test_race_exit': test_res['returncode'],
        'base_golangci_exit': base_lint['returncode'],
        'base_golangci_output': (base_lint['stdout'] + base_lint['stderr'])[-2500:],
        'comment_guard_exit': comment_res['returncode'],
        'comment_guard_output': (comment_res['stdout'] + comment_res['stderr'])[-1500:],
        'inline_suppressions': suppressions,
        'gitleaks_exit': gitleaks_res['returncode'],
        'artifacts': artifacts,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
