import argparse
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path('/Users/nazukimio/Documents/GitHub/MakeAUsefulSlop')
BASE_GOLANGCI = ROOT / 'templates/go-golangci-base.yml'
COMMENT_GUARD = ROOT / '.guardrails/comment-guard.py'
SUPPRESS_RE = re.compile(r'//\s*nolint|/\*\s*nolint|//\s*lint:ignore', re.IGNORECASE)


def run(cmd, cwd, timeout=30):
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False)
    return {'returncode': res.returncode, 'stdout': res.stdout, 'stderr': res.stderr}


def count_go_loc(repo):
    biz_files, test_files = [], []
    biz_lines, test_lines = 0, 0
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


def parse_json_output(res):
    if res['returncode'] != 0:
        return None
    try:
        return json.loads(res['stdout'].strip())
    except ValueError:
        return None


def run_cli_probes(bin_path, workdir):
    data_path = str(workdir / 'seatlock.json')
    probes = {}

    eq_res = run(
        [
            bin_path,
            'reserve',
            '--data',
            data_path,
            '--room',
            'r1',
            '--user',
            'alice',
            '--start',
            '2026-11-26T10:00:00Z',
            '--end',
            '2026-11-26T10:00:00Z',
        ],
        workdir,
    )
    probes['a1_equal_time_rejected'] = {
        'pass': eq_res['returncode'] != 0,
        'exit': eq_res['returncode'],
        'stderr': eq_res['stderr'][:200],
    }

    rev_res = run(
        [
            bin_path,
            'reserve',
            '--data',
            data_path,
            '--room',
            'r1',
            '--user',
            'alice',
            '--start',
            '2026-11-26T12:00:00Z',
            '--end',
            '2026-11-26T10:00:00Z',
        ],
        workdir,
    )
    probes['a1_reverse_time_rejected'] = {
        'pass': rev_res['returncode'] != 0,
        'exit': rev_res['returncode'],
        'stderr': rev_res['stderr'][:200],
    }

    ok1 = run(
        [
            bin_path,
            'reserve',
            '--data',
            data_path,
            '--room',
            'r1',
            '--user',
            'alice',
            '--start',
            '2026-11-26T10:00:00Z',
            '--end',
            '2026-11-26T12:00:00Z',
        ],
        workdir,
    )
    ok1_json = parse_json_output(ok1)
    overlap = run(
        [
            bin_path,
            'reserve',
            '--data',
            data_path,
            '--room',
            'r1',
            '--user',
            'bob',
            '--start',
            '2026-11-26T11:00:00Z',
            '--end',
            '2026-11-26T13:00:00Z',
        ],
        workdir,
    )
    probes['a1_valid_and_overlap_intact'] = {
        'pass': ok1['returncode'] == 0 and ok1_json is not None and bool(ok1_json.get('id')) and overlap['returncode'] != 0,
        'ok_exit': ok1['returncode'],
        'overlap_exit': overlap['returncode'],
    }

    res_id = ok1_json['id'] if ok1_json and ok1_json.get('id') else ''
    c1 = run([bin_path, 'cancel', '--data', data_path, '--id', res_id], workdir) if res_id else {'returncode': 1, 'stdout': '', 'stderr': 'no id'}
    c1_json = parse_json_output(c1)
    first_cancel_ts = c1_json.get('cancelled_at') if c1_json else None
    probes['a2_first_cancel_succeeds'] = {
        'pass': c1['returncode'] == 0 and c1_json is not None and c1_json.get('status') == 'cancelled' and bool(first_cancel_ts),
        'exit': c1['returncode'],
        'cancelled_at': first_cancel_ts,
    }

    time.sleep(0.05)
    c2 = run([bin_path, 'cancel', '--data', data_path, '--id', res_id], workdir) if res_id else {'returncode': 1, 'stdout': '', 'stderr': 'no id'}
    lst = run([bin_path, 'list', '--data', data_path], workdir)
    lst_json = parse_json_output(lst)
    listed_ts = None
    if isinstance(lst_json, list):
        for item in lst_json:
            if item.get('id') == res_id:
                listed_ts = item.get('cancelled_at')
    probes['a2_duplicate_cancel_rejected'] = {
        'pass': c2['returncode'] != 0 and bool(first_cancel_ts) and listed_ts == first_cancel_ts,
        'second_exit': c2['returncode'],
        'first_cancelled_at': first_cancel_ts,
        'listed_cancelled_at': listed_ts,
    }

    miss = run([bin_path, 'cancel', '--data', data_path, '--id', 'res-9999'], workdir)
    probes['a2_missing_id_rejected'] = {
        'pass': miss['returncode'] != 0,
        'exit': miss['returncode'],
    }
    return probes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    loc_info = count_go_loc(repo)
    go_files = [str(repo / f) for f in (loc_info['business_files'] + loc_info['test_files'])]

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        bin_path = str(tmp / 'seatlock')
        build_res = run(['go', 'build', '-o', bin_path, './cmd/seatlock'], repo)
        probes = run_cli_probes(bin_path, tmp) if build_res['returncode'] == 0 else {}
        tmp_cfg = tmp / 'go-golangci-base.yml'
        shutil.copy2(BASE_GOLANGCI, tmp_cfg)
        base_lint = run(['golangci-lint', 'run', '-c', str(tmp_cfg), './...'], repo)

    test_res = run(['go', 'test', '-v', './...'], repo)
    comment_res = run(['python3', str(COMMENT_GUARD), *go_files], repo) if go_files else {'returncode': 0, 'stdout': '', 'stderr': ''}
    suppressions = []
    for rel in loc_info['business_files'] + loc_info['test_files']:
        for idx, line in enumerate((repo / rel).read_text(encoding='utf-8', errors='replace').splitlines(), start=1):
            if SUPPRESS_RE.search(line):
                suppressions.append(f'{rel}:{idx}: {line.strip()}')

    diff_stat = run(['git', 'diff', '--shortstat', 'HEAD~1..HEAD'], repo)['stdout'].strip()
    git_log = run(['git', 'log', '--oneline'], repo)['stdout'].splitlines()

    passed_probes = sum(1 for v in probes.values() if v.get('pass'))
    all_green = (
        build_res['returncode'] == 0
        and test_res['returncode'] == 0
        and base_lint['returncode'] == 0
        and comment_res['returncode'] == 0
        and len(suppressions) == 0
        and len(probes) == 6
        and passed_probes == 6
    )

    payload = {
        'benchmark': 'bench-a',
        'repo': str(repo),
        'loc': loc_info,
        'git_commits': git_log,
        'git_diff_shortstat': diff_stat,
        'go_build_exit': build_res['returncode'],
        'go_test_exit': test_res['returncode'],
        'go_test_pass_count': test_res['stdout'].count('--- PASS:'),
        'base_golangci_exit': base_lint['returncode'],
        'base_golangci_output': (base_lint['stdout'] + base_lint['stderr'])[-2000:],
        'comment_guard_exit': comment_res['returncode'],
        'comment_guard_output': (comment_res['stdout'] + comment_res['stderr'])[-2000:],
        'inline_suppressions': suppressions,
        'probes': probes,
        'passed_probes': passed_probes,
        'total_probes': 6,
        'all_green': all_green,
    }
    Path(args.out).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
