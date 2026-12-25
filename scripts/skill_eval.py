#!/usr/bin/env python3
"""Binary Skill Eval runner for MAUS."""

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

CASE_SCHEMA = 'maus-skill-eval-1'
REPORT_SCHEMA = 'maus-skill-eval-report-1'
MAX_FILE_BYTES = 262_144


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
        'evaluated_at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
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


def main(argv=None):
    parser = argparse.ArgumentParser(description='MAUS binary Skill Eval runner.')
    sub = parser.add_subparsers(dest='subcmd', required=True)

    p_run = sub.add_parser('run')
    p_run.add_argument('--cases', required=True)
    p_run.add_argument('--repo', default='.')
    p_run.add_argument('--runner-cmd', default='')
    p_run.add_argument('--timeout', type=int, default=60)
    p_run.add_argument('--out', default='')

    args = parser.parse_args(argv)
    try:
        report = run_eval(
            args.cases, repo=args.repo, runner_cmd=args.runner_cmd, timeout=args.timeout, out_path=args.out,
        )
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report['failed_cases'] == 0 else 1
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
