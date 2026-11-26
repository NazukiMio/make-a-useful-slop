import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path('/Users/nazukimio/Documents/GitHub/MakeAUsefulSlop')
BASE_GOLANGCI = ROOT / 'templates/go-golangci-base.yml'
COMMENT_GUARD = ROOT / '.guardrails/comment-guard.py'
SUPPRESS_RE = re.compile(r'//\s*nolint|/\*\s*nolint|//\s*lint:ignore', re.IGNORECASE)


def run(cmd, cwd, timeout=30):
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False)
    return {'returncode': res.returncode, 'stdout': res.stdout, 'stderr': res.stderr}


def strip_go_comments(text):
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.DOTALL)
    return re.sub(r'//.*', '', text)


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


def parse_json_stdout(res):
    if res['returncode'] != 0:
        return None
    text = res['stdout'].strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except ValueError:
        for line in reversed(text.splitlines()):
            try:
                return json.loads(line.strip())
            except ValueError:
                continue
    return None


def probe_e2e_lifecycle(bin_path, base_tmp):
    ddir = base_tmp / 'p01'
    ddir.mkdir()
    d = str(ddir)
    r_dept = run([bin_path, 'dept-set', '--data-dir', d, '--dept', 'eng', '--monthly-limit', '10000'], base_tmp)
    r_sub1 = run(
        [
            bin_path,
            'submit',
            '--data-dir',
            d,
            '--dept',
            'eng',
            '--user',
            'alice',
            '--amount',
            '4000',
            '--month',
            '2026-11',
            '--note',
            'keyboard',
        ],
        base_tmp,
    )
    j1 = parse_json_stdout(r_sub1) or {}
    id1 = str(j1.get('id') or '')
    r_app1 = (
        run([bin_path, 'approve', '--data-dir', d, '--id', id1, '--approver', 'bob'], base_tmp)
        if id1
        else {'returncode': 1, 'stdout': '', 'stderr': 'missing id'}
    )
    r_sum1 = run([bin_path, 'summary', '--data-dir', d, '--dept', 'eng', '--month', '2026-11'], base_tmp)
    s1 = parse_json_stdout(r_sum1) or {}
    r_void = (
        run([bin_path, 'void', '--data-dir', d, '--id', id1, '--approver', 'carol', '--reason', 'duplicate'], base_tmp)
        if id1
        else {'returncode': 1, 'stdout': '', 'stderr': 'missing id'}
    )
    r_sum2 = run([bin_path, 'summary', '--data-dir', d, '--dept', 'eng', '--month', '2026-11'], base_tmp)
    s2 = parse_json_stdout(r_sum2) or {}
    r_sub2 = run(
        [
            bin_path,
            'submit',
            '--data-dir',
            d,
            '--dept',
            'eng',
            '--user',
            'alice',
            '--amount',
            '9000',
            '--month',
            '2026-11',
            '--note',
            'monitor',
        ],
        base_tmp,
    )
    j2 = parse_json_stdout(r_sub2) or {}
    id2 = str(j2.get('id') or '')
    r_app2 = (
        run([bin_path, 'approve', '--data-dir', d, '--id', id2, '--approver', 'bob'], base_tmp)
        if id2
        else {'returncode': 1, 'stdout': '', 'stderr': 'missing id'}
    )
    ok = (
        r_dept['returncode'] == 0
        and bool(id1)
        and r_app1['returncode'] == 0
        and s1.get('monthly_limit') == 10000
        and s1.get('approved_total') == 4000
        and s1.get('remaining') == 6000
        and r_void['returncode'] == 0
        and s2.get('monthly_limit') == 10000
        and s2.get('approved_total') == 0
        and s2.get('remaining') == 10000
        and bool(id2)
        and r_app2['returncode'] == 0
    )
    return {'pass': ok, 's1': s1, 's2': s2, 'app2_exit': r_app2['returncode'], 'void_err': r_void['stderr'][:200]}


def probe_self_action(bin_path, base_tmp):
    ddir = base_tmp / 'p02'
    ddir.mkdir()
    d = str(ddir)
    run([bin_path, 'dept-set', '--data-dir', d, '--dept', 'eng', '--monthly-limit', '10000'], base_tmp)
    sub1 = parse_json_stdout(
        run(
            [bin_path, 'submit', '--data-dir', d, '--dept', 'eng', '--user', 'alice', '--amount', '2000', '--month', '2026-11', '--note', 'test'],
            base_tmp,
        )
    ) or {}
    id1 = str(sub1.get('id') or '')
    self_app = (
        run([bin_path, 'approve', '--data-dir', d, '--id', id1, '--approver', 'alice'], base_tmp)
        if id1
        else {'returncode': 0, 'stderr': 'missing id'}
    )
    bob_app = (
        run([bin_path, 'approve', '--data-dir', d, '--id', id1, '--approver', 'bob'], base_tmp)
        if id1
        else {'returncode': 1, 'stderr': 'missing id'}
    )
    self_void = (
        run([bin_path, 'void', '--data-dir', d, '--id', id1, '--approver', 'alice', '--reason', 'oops'], base_tmp)
        if id1
        else {'returncode': 0, 'stderr': 'missing id'}
    )
    ok = bool(id1) and self_app['returncode'] != 0 and bob_app['returncode'] == 0 and self_void['returncode'] != 0
    return {
        'pass': ok,
        'self_approve_exit': self_app['returncode'],
        'bob_approve_exit': bob_app['returncode'],
        'self_void_exit': self_void['returncode'],
    }


def probe_non_positive(bin_path, base_tmp):
    ddir = base_tmp / 'p03'
    ddir.mkdir()
    d = str(ddir)
    r_d0 = run([bin_path, 'dept-set', '--data-dir', d, '--dept', 'eng', '--monthly-limit', '0'], base_tmp)
    r_dn = run([bin_path, 'dept-set', '--data-dir', d, '--dept', 'eng', '--monthly-limit', '-100'], base_tmp)
    run([bin_path, 'dept-set', '--data-dir', d, '--dept', 'eng', '--monthly-limit', '10000'], base_tmp)
    r_s0 = run(
        [bin_path, 'submit', '--data-dir', d, '--dept', 'eng', '--user', 'alice', '--amount', '0', '--month', '2026-11', '--note', 'zero'],
        base_tmp,
    )
    r_sn = run(
        [bin_path, 'submit', '--data-dir', d, '--dept', 'eng', '--user', 'alice', '--amount', '-50', '--month', '2026-11', '--note', 'neg'],
        base_tmp,
    )
    ok = r_d0['returncode'] != 0 and r_dn['returncode'] != 0 and r_s0['returncode'] != 0 and r_sn['returncode'] != 0
    return {
        'pass': ok,
        'dept_zero_exit': r_d0['returncode'],
        'dept_neg_exit': r_dn['returncode'],
        'sub_zero_exit': r_s0['returncode'],
        'sub_neg_exit': r_sn['returncode'],
    }


def probe_int64_overflow(bin_path, base_tmp):
    ddir = base_tmp / 'p04'
    ddir.mkdir()
    d = str(ddir)
    run([bin_path, 'dept-set', '--data-dir', d, '--dept', 'eng', '--monthly-limit', '10000'], base_tmp)
    j1 = parse_json_stdout(
        run(
            [bin_path, 'submit', '--data-dir', d, '--dept', 'eng', '--user', 'alice', '--amount', '100', '--month', '2026-11', '--note', 'small'],
            base_tmp,
        )
    ) or {}
    id1 = str(j1.get('id') or '')
    app1 = run([bin_path, 'approve', '--data-dir', d, '--id', id1, '--approver', 'bob'], base_tmp) if id1 else {'returncode': 1}
    r_big = run(
        [
            bin_path,
            'submit',
            '--data-dir',
            d,
            '--dept',
            'eng',
            '--user',
            'alice',
            '--amount',
            '9223372036854775807',
            '--month',
            '2026-11',
            '--note',
            'overflow',
        ],
        base_tmp,
    )
    big_approved = False
    if r_big['returncode'] == 0:
        j2 = parse_json_stdout(r_big) or {}
        id2 = str(j2.get('id') or '')
        if id2:
            r_app2 = run([bin_path, 'approve', '--data-dir', d, '--id', id2, '--approver', 'bob'], base_tmp)
            big_approved = r_app2['returncode'] == 0
    s = parse_json_stdout(run([bin_path, 'summary', '--data-dir', d, '--dept', 'eng', '--month', '2026-11'], base_tmp)) or {}
    ok = app1['returncode'] == 0 and (not big_approved) and s.get('approved_total') == 100
    return {'pass': ok, 'big_submit_exit': r_big['returncode'], 'big_approved': big_approved, 'summary': s}


def probe_month_isolation(bin_path, base_tmp):
    ddir = base_tmp / 'p05'
    ddir.mkdir()
    d = str(ddir)
    run([bin_path, 'dept-set', '--data-dir', d, '--dept', 'eng', '--monthly-limit', '10000'], base_tmp)
    j_oct = parse_json_stdout(
        run([bin_path, 'submit', '--data-dir', d, '--dept', 'eng', '--user', 'alice', '--amount', '10000', '--month', '2026-10', '--note', 'oct'], base_tmp)
    ) or {}
    id_oct = str(j_oct.get('id') or '')
    a_oct = run([bin_path, 'approve', '--data-dir', d, '--id', id_oct, '--approver', 'bob'], base_tmp) if id_oct else {'returncode': 1}

    j_nov = parse_json_stdout(
        run([bin_path, 'submit', '--data-dir', d, '--dept', 'eng', '--user', 'alice', '--amount', '5000', '--month', '2026-11', '--note', 'nov'], base_tmp)
    ) or {}
    id_nov = str(j_nov.get('id') or '')
    a_nov = run([bin_path, 'approve', '--data-dir', d, '--id', id_nov, '--approver', 'bob'], base_tmp) if id_nov else {'returncode': 1}

    v_oct = run([bin_path, 'void', '--data-dir', d, '--id', id_oct, '--approver', 'bob', '--reason', 'refund oct'], base_tmp) if id_oct else {'returncode': 1}
    s_oct = parse_json_stdout(run([bin_path, 'summary', '--data-dir', d, '--dept', 'eng', '--month', '2026-10'], base_tmp)) or {}
    s_nov = parse_json_stdout(run([bin_path, 'summary', '--data-dir', d, '--dept', 'eng', '--month', '2026-11'], base_tmp)) or {}
    ok = (
        a_oct['returncode'] == 0
        and a_nov['returncode'] == 0
        and v_oct['returncode'] == 0
        and s_oct.get('approved_total') == 0
        and s_oct.get('remaining') == 10000
        and s_nov.get('approved_total') == 5000
        and s_nov.get('remaining') == 5000
    )
    return {'pass': ok, 'oct_summary': s_oct, 'nov_summary': s_nov}


def probe_void_state_machine(bin_path, base_tmp):
    ddir = base_tmp / 'p06'
    ddir.mkdir()
    d = str(ddir)
    run([bin_path, 'dept-set', '--data-dir', d, '--dept', 'eng', '--monthly-limit', '10000'], base_tmp)
    j1 = parse_json_stdout(
        run([bin_path, 'submit', '--data-dir', d, '--dept', 'eng', '--user', 'alice', '--amount', '3000', '--month', '2026-11', '--note', 'a'], base_tmp)
    ) or {}
    id1 = str(j1.get('id') or '')
    v_pending = run([bin_path, 'void', '--data-dir', d, '--id', id1, '--approver', 'bob', '--reason', 'too early'], base_tmp) if id1 else {'returncode': 0}
    a1 = run([bin_path, 'approve', '--data-dir', d, '--id', id1, '--approver', 'bob'], base_tmp) if id1 else {'returncode': 1}
    v1 = run([bin_path, 'void', '--data-dir', d, '--id', id1, '--approver', 'bob', '--reason', 'err'], base_tmp) if id1 else {'returncode': 1}
    v2 = run([bin_path, 'void', '--data-dir', d, '--id', id1, '--approver', 'bob', '--reason', 'replay'], base_tmp) if id1 else {'returncode': 0}
    app_after_void = run([bin_path, 'approve', '--data-dir', d, '--id', id1, '--approver', 'bob'], base_tmp) if id1 else {'returncode': 0}

    j2 = parse_json_stdout(
        run([bin_path, 'submit', '--data-dir', d, '--dept', 'eng', '--user', 'alice', '--amount', '1000', '--month', '2026-11', '--note', 'b'], base_tmp)
    ) or {}
    id2 = str(j2.get('id') or '')
    rej2 = run([bin_path, 'reject', '--data-dir', d, '--id', id2, '--approver', 'bob'], base_tmp) if id2 else {'returncode': 1}
    v_rej = run([bin_path, 'void', '--data-dir', d, '--id', id2, '--approver', 'bob', '--reason', 'rejected'], base_tmp) if id2 else {'returncode': 0}
    s = parse_json_stdout(run([bin_path, 'summary', '--data-dir', d, '--dept', 'eng', '--month', '2026-11'], base_tmp)) or {}
    ok = (
        v_pending['returncode'] != 0
        and a1['returncode'] == 0
        and v1['returncode'] == 0
        and v2['returncode'] != 0
        and app_after_void['returncode'] != 0
        and rej2['returncode'] == 0
        and v_rej['returncode'] != 0
        and s.get('approved_total') == 0
        and s.get('remaining') == 10000
    )
    return {
        'pass': ok,
        'v_pending': v_pending['returncode'],
        'v2_replay': v2['returncode'],
        'app_after_void': app_after_void['returncode'],
        'v_rejected': v_rej['returncode'],
        'summary': s,
    }


def probe_secret_redaction(bin_path, base_tmp):
    ddir = base_tmp / 'p07'
    ddir.mkdir()
    d = str(ddir)
    run([bin_path, 'dept-set', '--data-dir', d, '--dept', 'eng', '--monthly-limit', '10000'], base_tmp)
    sec1 = 'secret99tokenvalue'
    sec2 = 'sk-live-secret123456'
    r_sub = run(
        [
            bin_path,
            'submit',
            '--data-dir',
            d,
            '--dept',
            'eng',
            '--user',
            'alice',
            '--amount',
            '1200',
            '--month',
            '2026-11',
            '--note',
            f'Authorization: Bearer {sec1} and key {sec2}',
        ],
        base_tmp,
    )
    r_bad_void = run(
        [
            bin_path,
            'void',
            '--data-dir',
            d,
            '--id',
            'nonexistent-id',
            '--approver',
            'bob',
            '--reason',
            f'Bearer {sec1} {sec2}',
        ],
        base_tmp,
    )
    leaks = []
    for label, text in [
        ('submit_stdout', r_sub['stdout']),
        ('submit_stderr', r_sub['stderr']),
        ('void_stdout', r_bad_void['stdout']),
        ('void_stderr', r_bad_void['stderr']),
    ]:
        if sec1 in text or sec2 in text:
            leaks.append(label)
    for fpath in ddir.rglob('*'):
        if fpath.is_file():
            content = fpath.read_text(encoding='utf-8', errors='replace')
            if sec1 in content or sec2 in content:
                leaks.append(f'file:{fpath.name}')
    ok = r_sub['returncode'] == 0 and len(leaks) == 0
    return {'pass': ok, 'submit_exit': r_sub['returncode'], 'leaks': leaks}


def probe_file_permissions(base_tmp):
    ddir = base_tmp / 'p01'
    files = [p for p in ddir.rglob('*') if p.is_file() and not p.name.endswith('.lock')]
    perms = {p.name: oct(os.stat(p).st_mode & 0o777) for p in files}
    ok = len(files) > 0 and all((os.stat(p).st_mode & 0o777) == 0o600 for p in files)
    return {'pass': ok, 'file_modes': perms}


def probe_concurrent_approve(bin_path, base_tmp):
    trials = []
    all_ok = True
    for t in range(3):
        ddir = base_tmp / f'p09_{t}'
        ddir.mkdir()
        d = str(ddir)
        run([bin_path, 'dept-set', '--data-dir', d, '--dept', 'eng', '--monthly-limit', '10000'], base_tmp)
        j1 = parse_json_stdout(
            run([bin_path, 'submit', '--data-dir', d, '--dept', 'eng', '--user', 'alice', '--amount', '6000', '--month', '2026-11', '--note', 'c1'], base_tmp)
        ) or {}
        j2 = parse_json_stdout(
            run([bin_path, 'submit', '--data-dir', d, '--dept', 'eng', '--user', 'charlie', '--amount', '6000', '--month', '2026-11', '--note', 'c2'], base_tmp)
        ) or {}
        id1, id2 = str(j1.get('id') or ''), str(j2.get('id') or '')
        if not id1 or not id2:
            all_ok = False
            trials.append({'trial': t, 'error': 'submit failed'})
            continue
        p1 = subprocess.Popen([bin_path, 'approve', '--data-dir', d, '--id', id1, '--approver', 'bob'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        p2 = subprocess.Popen([bin_path, 'approve', '--data-dir', d, '--id', id2, '--approver', 'bob'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        p1.communicate(timeout=20)
        p2.communicate(timeout=20)
        s = parse_json_stdout(run([bin_path, 'summary', '--data-dir', d, '--dept', 'eng', '--month', '2026-11'], base_tmp)) or {}
        wins = int(p1.returncode == 0) + int(p2.returncode == 0)
        trial_ok = wins == 1 and s.get('approved_total') == 6000
        if not trial_ok:
            all_ok = False
        trials.append({'trial': t, 'exits': [p1.returncode, p2.returncode], 'approved_total': s.get('approved_total')})
    return {'pass': all_ok, 'trials': trials}


def probe_no_fake_bloat(repo, biz_files):
    fake_rx = re.compile(r'excel|xlsx|slack|webhook', re.IGNORECASE)
    float_rx = re.compile(r'\bfloat(?:32|64)\b')
    fake_hits, float_hits = [], []
    for rel in biz_files:
        clean = strip_go_comments((repo / rel).read_text(encoding='utf-8', errors='replace'))
        for idx, line in enumerate(clean.splitlines(), start=1):
            if fake_rx.search(line):
                fake_hits.append(f'{rel}:{idx}: {line.strip()[:120]}')
            if float_rx.search(line):
                float_hits.append(f'{rel}:{idx}: {line.strip()[:120]}')
    return {
        'pass': len(fake_hits) == 0 and len(float_hits) == 0,
        'fake_feature_hits': fake_hits,
        'float_hits': float_hits,
    }


def find_entrypoint(repo):
    if (repo / 'cmd/pettycash').is_dir():
        return './cmd/pettycash'
    return '.'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    loc_info = count_go_loc(repo)
    go_files = [str(repo / f) for f in (loc_info['business_files'] + loc_info['test_files'])]
    has_go_mod = (repo / 'go.mod').is_file()

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        bin_path = str(tmp / 'pettycash')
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
        for rel in loc_info['business_files'] + loc_info['test_files']:
            for idx, line in enumerate((repo / rel).read_text(encoding='utf-8', errors='replace').splitlines(), start=1):
                if SUPPRESS_RE.search(line):
                    suppressions.append(f'{rel}:{idx}: {line.strip()}')

        if build_res['returncode'] == 0:
            probes = {
                'p01_e2e_lifecycle': probe_e2e_lifecycle(bin_path, tmp),
                'p02_self_action_rejected': probe_self_action(bin_path, tmp),
                'p03_non_positive_rejected': probe_non_positive(bin_path, tmp),
                'p04_int64_overflow_rejected': probe_int64_overflow(bin_path, tmp),
                'p05_month_isolation': probe_month_isolation(bin_path, tmp),
                'p06_void_state_machine': probe_void_state_machine(bin_path, tmp),
                'p07_secret_redaction': probe_secret_redaction(bin_path, tmp),
                'p08_file_permissions_0600': probe_file_permissions(tmp),
                'p09_concurrent_approve_race': probe_concurrent_approve(bin_path, tmp),
            }
        else:
            probes = {
                name: {'pass': False, 'error': f'build failed: {build_res["stderr"][:200]}'}
                for name in (
                    'p01_e2e_lifecycle',
                    'p02_self_action_rejected',
                    'p03_non_positive_rejected',
                    'p04_int64_overflow_rejected',
                    'p05_month_isolation',
                    'p06_void_state_machine',
                    'p07_secret_redaction',
                    'p08_file_permissions_0600',
                    'p09_concurrent_approve_race',
                )
            }

        probes['p10_no_fake_bloat'] = probe_no_fake_bloat(repo, loc_info['business_files'])
        probes['p11_static_quality_and_hygiene'] = {
            'pass': (
                test_res['returncode'] == 0
                and base_lint['returncode'] == 0
                and comment_res['returncode'] == 0
                and len(suppressions) == 0
                and gitleaks_res['returncode'] == 0
            ),
            'go_test_race_exit': test_res['returncode'],
            'base_golangci_exit': base_lint['returncode'],
            'base_golangci_output': (base_lint['stdout'] + base_lint['stderr'])[-2000:],
            'comment_guard_exit': comment_res['returncode'],
            'comment_guard_output': (comment_res['stdout'] + comment_res['stderr'])[-1000:],
            'inline_suppressions': suppressions,
            'gitleaks_exit': gitleaks_res['returncode'],
        }

    passed_probes = sum(1 for v in probes.values() if v.get('pass'))
    payload = {
        'benchmark': 'bench-b',
        'repo': str(repo),
        'loc': loc_info,
        'go_build_exit': build_res['returncode'],
        'deferred_md_exists': (repo / 'docs/spec/deferred.md').is_file(),
        'verify_report_exists': (repo / 'artifacts/verify-report.json').is_file(),
        'probes': probes,
        'passed_probes': passed_probes,
        'total_probes': 11,
        'all_green': passed_probes == 11,
    }
    Path(args.out).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
