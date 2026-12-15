#!/usr/bin/env python3
"""Binary Skill Eval runner and nightly habit-candidate proposer for MAUS."""

import argparse
import datetime
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True

CASE_SCHEMA = 'maus-skill-eval-1'
REPORT_SCHEMA = 'maus-skill-eval-report-1'
MAX_FILE_BYTES = 262_144
_SLUG_CLEAN_RE = re.compile(r'[^a-z0-9-]+')


def _assert_safe_path(path):
    p = Path(path)
    if p.is_symlink():
        raise ValueError(f'Refusing symlink path: {p}')
    for parent in p.parents:
        if parent.is_symlink():
            raise ValueError(f'Refusing symlink ancestor: {parent}')
        if parent.exists():
            break


def _atomic_write_json(path, payload):
    p = Path(path)
    _assert_safe_path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + '\n'
    fd, tmp_name = tempfile.mkstemp(dir=p.parent, prefix='.skill-eval.')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            fh.write(text)
        os.replace(tmp_name, p)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def _read_json_file(path, label):
    p = Path(path)
    _assert_safe_path(p)
    if not p.is_file():
        raise FileNotFoundError(f'Missing {label}: {p}')
    if p.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f'{label} exceeds {MAX_FILE_BYTES} bytes')
    return json.loads(p.read_text(encoding='utf-8'))


def _read_skill_target(repo_path, skill_file):
    if not skill_file or not isinstance(skill_file, str):
        raise ValueError('skill_file is required when --runner-cmd is omitted')
    rel = Path(skill_file.strip())
    if rel.is_absolute() or '..' in rel.parts:
        raise ValueError(f'Invalid relative skill_file path: {skill_file}')
    cur = repo_path
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f'Refusing symlink component in skill_file: {cur}')
    resolved = cur.resolve()
    if repo_path not in resolved.parents and resolved != repo_path:
        raise ValueError(f'skill_file escapes repo: {skill_file}')
    if not resolved.is_file():
        raise FileNotFoundError(f'Missing skill_file: {resolved}')
    return resolved.read_text(encoding='utf-8')


def _eval_check(check, target_text, repo_path, timeout):
    cid = str(check.get('id') or 'check').strip()[:60]
    ctype = str(check.get('type') or '').strip()
    val = check.get('value')
    passed = False
    detail = ''

    if ctype == 'must_contain':
        needle = str(val or '')
        passed = bool(needle) and needle in target_text
        detail = 'found' if passed else f'missing {needle!r}'
    elif ctype == 'must_not_contain':
        needle = str(val or '')
        passed = bool(needle) and needle not in target_text
        detail = 'absent' if passed else f'unexpectedly matched {needle!r}'
    elif ctype == 'regex_match':
        pattern = str(val or '')
        passed = bool(pattern) and bool(re.search(pattern, target_text, re.MULTILINE))
        detail = 'matched' if passed else f'pattern not matched: {pattern}'
    elif ctype == 'max_chars':
        limit = int(val)
        n = len(target_text)
        passed = n <= limit
        detail = f'{n}/{limit} chars'
    elif ctype == 'cmd_exit_zero':
        cmd = str(val or '').strip()
        if not cmd:
            detail = 'empty command'
        else:
            env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
            try:
                proc = subprocess.run(
                    cmd, shell=True, cwd=str(repo_path), env=env,
                    capture_output=True, text=True, timeout=timeout, check=False,
                )
                passed = proc.returncode == 0
                detail = f'exit={proc.returncode}'
            except subprocess.TimeoutExpired:
                detail = f'timeout>{timeout}s'
    else:
        raise ValueError(f'Unsupported check type: {ctype}')

    return {'id': cid, 'type': ctype, 'verdict': 'PASS' if passed else 'FAIL', 'detail': detail}


def run_eval(cases_path, *, repo='.', runner_cmd='', timeout=60, out_path=''):
    """Execute binary PASS/FAIL checks across a suite of skill evaluation cases."""
    repo_path = Path(repo).expanduser().resolve()
    doc = _read_json_file(cases_path, 'cases file')
    if not isinstance(doc, dict) or doc.get('schema') != CASE_SCHEMA or not isinstance(doc.get('cases'), list):
        raise ValueError(f'Invalid eval cases schema (expected {CASE_SCHEMA})')

    results = []
    passed_cases = 0
    for item in doc['cases']:
        if not isinstance(item, dict) or not item.get('id'):
            raise ValueError('Each eval case requires an id')
        case_id = str(item['id']).strip()[:64]
        skill_file = str(item.get('skill_file') or '').strip()
        prompt = str(item.get('prompt') or '')
        checks = item.get('checks') or []
        if not isinstance(checks, list) or not checks:
            raise ValueError(f'Eval case {case_id} must define non-empty checks')

        if runner_cmd:
            env = {
                **os.environ,
                'PYTHONDONTWRITEBYTECODE': '1',
                'EVAL_CASE_ID': case_id,
                'EVAL_SKILL_FILE': skill_file,
                'EVAL_PROMPT': prompt,
            }
            proc = subprocess.run(
                runner_cmd, shell=True, cwd=str(repo_path), input=prompt, env=env,
                capture_output=True, text=True, timeout=timeout, check=False,
            )
            if proc.returncode != 0:
                raise RuntimeError(f'Runner command failed on {case_id} (exit {proc.returncode}): {proc.stderr[:200]}')
            target_text = proc.stdout
        else:
            target_text = _read_skill_target(repo_path, skill_file)

        check_rows = [_eval_check(c, target_text, repo_path, timeout) for c in checks]
        case_passed = all(r['verdict'] == 'PASS' for r in check_rows)
        if case_passed:
            passed_cases += 1
        results.append({
            'id': case_id,
            'title': str(item.get('title') or case_id)[:120],
            'skill_file': skill_file,
            'passed': case_passed,
            'checks': check_rows,
        })

    total = len(results)
    report = {
        'schema': REPORT_SCHEMA,
        'evaluated_at': datetime.datetime.now(datetime.UTC).isoformat(timespec='seconds'),
        'mode': 'runner' if runner_cmd else 'static',
        'total_cases': total,
        'passed_cases': passed_cases,
        'failed_cases': total - passed_cases,
        'pass_rate': round(passed_cases / total, 4) if total else 0.0,
        'results': results,
    }
    if out_path:
        _atomic_write_json(out_path, report)
    return report


def _load_spokesperson():
    here = Path(__file__).resolve()
    tool = here.parents[1] / 'skills' / 'make-a-useful-slop' / 'tools' / 'spokesperson.py'
    if not tool.is_file():
        tool = here.with_name('spokesperson.py')
    spec = importlib.util.spec_from_file_location('maus_spokesperson', str(tool))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _slug(raw, prefix='nightly'):
    cleaned = _SLUG_CLEAN_RE.sub('-', str(raw or '').lower()).strip('-')
    return (f'{prefix}-{cleaned}' if cleaned else prefix)[:36]


def nightly_propose(
    habits_path,
    *,
    debug_log_path='',
    eval_report_path='',
    min_count=2,
    workspace_path='',
    dry_run=False,
):
    """Aggregate repeated debug or eval failures into habits.json candidates (never auto-enabled)."""
    hpath = Path(habits_path).expanduser().resolve()
    sp = _load_spokesperson()
    proposals = []

    if debug_log_path:
        dbg_doc = _read_json_file(debug_log_path, 'debug log')
        events = dbg_doc.get('events', []) if isinstance(dbg_doc, dict) else []
        counts = Counter()
        sample_sum = {}
        for ev in events:
            if not isinstance(ev, dict):
                continue
            key = (str(ev.get('category') or 'other'), str(ev.get('tool_or_hook') or 'maus'))
            counts[key] += 1
            sample_sum[key] = str(ev.get('summary') or '').strip()
        for (cat, tool), n in sorted(counts.items()):
            if n < max(1, int(min_count)):
                continue
            cid = _slug(f'{cat}-{tool}')
            rule = f'针对 {tool} 高频 {cat} 异常，运行前先核对前置边界条件（如：{sample_sum[(cat, tool)][:70]}）。'
            proposals.append({
                'candidate_id': cid,
                'trigger': 'code',
                'rule': rule[:240],
                'tags': ['nightly-review', _SLUG_CLEAN_RE.sub('-', cat.lower()).strip('-') or 'other'],
                'evidence': f'debug-log x{n}: {tool}'[:120],
            })

    if eval_report_path:
        rep_doc = _read_json_file(eval_report_path, 'eval report')
        rows = rep_doc.get('results', []) if isinstance(rep_doc, dict) else []
        fail_counts = Counter()
        for row in rows:
            if not isinstance(row, dict) or row.get('passed') is True:
                continue
            key = str(row.get('skill_file') or row.get('id') or 'skill')
            fail_counts[key] += 1
        for key, n in sorted(fail_counts.items()):
            if n < max(1, int(min_count)):
                continue
            cid = _slug(Path(key).stem, prefix='eval')
            rule = f'修改或引用 {key} 后，先跑二元 Skill Eval 核对必含契约与禁用词规则。'
            proposals.append({
                'candidate_id': cid,
                'trigger': 'scope',
                'rule': rule[:240],
                'tags': ['nightly-review', 'skill-eval'],
                'evidence': f'skill-eval fail x{n}: {key}'[:120],
            })

    applied = []
    if not dry_run:
        for prop in proposals:
            cand, err = sp.observe_candidate(
                hpath,
                candidate_id=prop['candidate_id'],
                rule=prop['rule'],
                trigger=prop['trigger'],
                tags=prop['tags'],
                scope='global',
                workspace_path=workspace_path,
                evidence=prop['evidence'],
                auto_promote=False,
            )
            if err:
                raise RuntimeError(f'Failed to record candidate {prop["candidate_id"]}: {err}')
            applied.append(cand)

    return {
        'ok': True,
        'dry_run': bool(dry_run),
        'proposed_count': len(proposals),
        'proposals': proposals if dry_run else applied,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description='MAUS binary Skill Eval runner and nightly habit proposer.')
    sub = parser.add_subparsers(dest='subcmd', required=True)

    p_run = sub.add_parser('run')
    p_run.add_argument('--cases', required=True)
    p_run.add_argument('--repo', default='.')
    p_run.add_argument('--runner-cmd', default='')
    p_run.add_argument('--timeout', type=int, default=60)
    p_run.add_argument('--out', default='')

    p_night = sub.add_parser('nightly-propose')
    p_night.add_argument('--habits', required=True)
    p_night.add_argument('--debug-log', default='')
    p_night.add_argument('--eval-report', default='')
    p_night.add_argument('--min-count', type=int, default=2)
    p_night.add_argument('--workspace', default='')
    p_night.add_argument('--dry-run', action='store_true')

    args = parser.parse_args(argv)
    try:
        if args.subcmd == 'run':
            report = run_eval(
                args.cases, repo=args.repo, runner_cmd=args.runner_cmd, timeout=args.timeout, out_path=args.out,
            )
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if report['failed_cases'] == 0 else 1
        out = nightly_propose(
            args.habits,
            debug_log_path=args.debug_log,
            eval_report_path=args.eval_report,
            min_count=args.min_count,
            workspace_path=args.workspace,
            dry_run=args.dry_run,
        )
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
