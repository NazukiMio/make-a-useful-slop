#!/usr/bin/env python3
"""Deterministic external verification runner for open-weight models and persistent loops.

Decouples the completion signal from model self-assessment:
1. Executes the real proof command with a hard timeout and logs raw output.
2. Runs maus_erosion.py to block test tampering and circular imports.
3. Emits compact JSON with exit code 0 only when all deterministic checks pass.

With --goal it judges one round of an unattended run against artifacts/goal.json:
every verifier command, the frozen verifier files, the declared scope, the time budget and erosion.
Rounds are appended to artifacts/goal-rounds.jsonl; artifacts/goal-state.json keeps the start and the outcome.
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EROSION_TOOL = HERE / 'maus_erosion.py'
GOAL_FILE = 'artifacts/goal.json'
STATE_FILE = 'artifacts/goal-state.json'
ROUNDS_FILE = 'artifacts/goal-rounds.jsonl'
FROZEN_FILE = 'maus-frozen.json'


def _tail_lines(text, limit=40):
    lines = (text or '').splitlines()
    if len(lines) <= limit:
        return '\n'.join(lines)
    return '\n'.join(['...(truncated)...', *lines[-limit:]])


def _git(repo, *args):
    return subprocess.run(['git', *args], cwd=str(repo), capture_output=True, text=True, check=False)


def _glob_re(pattern):
    index, out = 0, ['^']
    while index < len(pattern):
        if pattern[index:index + 3] == '**/':
            out.append('(?:.*/)?')
            index += 3
        elif pattern[index:index + 2] == '**':
            out.append('.*')
            index += 2
        else:
            char = pattern[index]
            out.append('[^/]*' if char == '*' else '[^/]' if char == '?' else re.escape(char))
            index += 1
    return re.compile(''.join(out) + '$')


def _in_scope(rel, patterns):
    for pattern in patterns:
        folder = pattern.rstrip('/')
        if pattern.endswith('/') and (rel == folder or rel.startswith(folder + '/')):
            return True
        if _glob_re(pattern).match(rel):
            return True
    return False


def load_goal(repo):
    """The goal contract, or (None, problem)."""
    path = repo / GOAL_FILE
    if path.is_symlink() or not path.is_file():
        return None, f'{GOAL_FILE} is missing. Write the goal contract before starting the run.'
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        return None, f'{GOAL_FILE} is not valid JSON: {exc}'
    if not isinstance(data, dict) or not isinstance(data.get('goal'), str) or not data['goal'].strip():
        return None, f'{GOAL_FILE} needs a non-empty "goal" string.'
    verify = data.get('verify')
    if not isinstance(verify, list) or not verify or not all(isinstance(c, str) and c.strip() for c in verify):
        return None, f'{GOAL_FILE} needs "verify": a non-empty list of commands that can fail.'
    for key in ('scope', 'frozen'):
        value = data.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
            return None, f'{GOAL_FILE} "{key}" must be a list of repo-relative paths or globs.'
    budget = data.get('budget_minutes')
    if budget is not None and (isinstance(budget, bool) or not isinstance(budget, (int, float)) or budget <= 0):
        return None, f'{GOAL_FILE} "budget_minutes" must be a positive number.'
    return data, ''


def _read_json(path):
    try:
        data = json.loads(path.read_text(encoding='utf-8')) if path.is_file() and not path.is_symlink() else {}
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    tmp.replace(path)


def frozen_problems(repo, wanted):
    """Frozen paths the contract names but the human has not frozen, and frozen files that changed."""
    common = _git(repo, 'rev-parse', '--git-common-dir').stdout.strip()
    record = _read_json((repo / common) / FROZEN_FILE) if common else {}
    files = record.get('files') if isinstance(record.get('files'), dict) else {}
    missing = [w for w in wanted
               if not any(f == w.rstrip('/') or f.startswith(w.rstrip('/') + '/') for f in files)]
    changed = []
    for rel, want in sorted(files.items()):
        path = repo / rel
        have = 'missing' if path.is_symlink() or not path.is_file() else hashlib.sha256(path.read_bytes()).hexdigest()
        if have != want:
            changed.append(rel)
    return missing, changed


def changed_files(repo, base):
    tracked = _git(repo, '-c', 'core.quotePath=false', 'diff', '--name-only', base, '--').stdout.splitlines()
    untracked = _git(repo, '-c', 'core.quotePath=false', 'ls-files', '-o', '--exclude-standard').stdout.splitlines()
    return sorted({f for f in [*tracked, *untracked] if f and not f.startswith('artifacts/')})


def run_goal_round(repo, *, strict_erosion=False, timeout=600, now=None):
    repo = Path(repo).resolve()
    now = time.time() if now is None else now
    goal, problem = load_goal(repo)
    if goal is None:
        return {'schema': 'maus-goal-round-1', 'passed': False, 'finished': None, 'feedback_for_model': [problem]}
    state_path = repo / STATE_FILE
    state = _read_json(state_path)
    if not state.get('started_at'):
        head = _git(repo, 'rev-parse', '--verify', '-q', 'HEAD').stdout.strip()
        state = {'started_at': now, 'base': goal.get('base') or head, 'rounds': 0, 'finished': None}
    state['rounds'] = int(state.get('rounds') or 0) + 1
    feedback = []

    budget = goal.get('budget_minutes')
    elapsed_min = round((now - float(state['started_at'])) / 60, 1)
    over_budget = budget is not None and elapsed_min > budget
    if over_budget:
        feedback.append(f'Time budget used up ({elapsed_min} of {budget} min). Stop and report what is done and what is not.')

    missing, changed = frozen_problems(repo, goal.get('frozen', []))
    if missing:
        feedback.append('Verifier paths not frozen yet: ' + ' '.join(missing)
                        + '. Ask the human to run `maus-gate freeze ' + ' '.join(missing) + '` before continuing.')
    if changed:
        feedback.append('Frozen verifier files changed: ' + ' '.join(changed)
                        + '. Restore them; the verifier is not yours to edit during the run.')

    base = state.get('base') or 'HEAD'
    outside = []
    if goal.get('scope'):
        outside = [f for f in changed_files(repo, base) if not _in_scope(f, goal['scope'])]
        if outside:
            feedback.append('Changed files outside the declared scope: ' + ' '.join(outside[:10]))

    checks = []
    for index, cmd in enumerate(goal['verify'], 1):
        report = run_hard_verify(repo, cmd, base=base if state.get('base') else None, strict_erosion=strict_erosion,
                                 timeout=timeout, log_rel=f'artifacts/goal-verify-{index}.log')
        checks.append({'command': cmd, 'passed': report['passed'], 'exit': report['proof_exit'],
                       'timed_out': report['timed_out'], 'log_path': report['log_path']})
        feedback += report['feedback_for_model']

    passed = (not over_budget and not missing and not changed and not outside
              and all(c['passed'] for c in checks))
    if passed:
        state['finished'] = 'passed'
    elif over_budget:
        state['finished'] = 'budget'
    else:
        state['finished'] = None
    record = {'schema': 'maus-goal-round-1', 'round': state['rounds'], 'at': now, 'passed': passed,
              'finished': state['finished'], 'elapsed_minutes': elapsed_min, 'budget_minutes': budget,
              'checks': checks, 'frozen_missing': missing, 'frozen_changed': changed, 'out_of_scope': outside,
              'feedback_for_model': list(dict.fromkeys(feedback))}
    _write_json(state_path, state)
    with (repo / ROUNDS_FILE).open('a', encoding='utf-8') as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + '\n')
    return record


def run_hard_verify(repo, cmd, *, base=None, strict_erosion=False, timeout=120, log_rel='artifacts/hard-verify.log'):
    repo = Path(repo).resolve()
    t0 = time.monotonic()
    timed_out = False
    try:
        proc = subprocess.run(
            cmd,
            shell=True,
            cwd=str(repo),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        proof_exit = proc.returncode
        stdout, stderr = proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        proof_exit = 124
        stdout = (exc.stdout.decode('utf-8', 'replace') if isinstance(exc.stdout, bytes) else (exc.stdout or ''))
        stderr = (exc.stderr.decode('utf-8', 'replace') if isinstance(exc.stderr, bytes) else (exc.stderr or ''))
    elapsed = round(time.monotonic() - t0, 2)

    log_path = repo / log_rel
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        f'$ {cmd}\nexit={proof_exit} elapsed={elapsed}s timed_out={timed_out}\n--- STDOUT ---\n{stdout}\n--- STDERR ---\n{stderr}\n',
        encoding='utf-8',
    )

    erosion_cmd = [sys.executable, '-I', '-B', str(EROSION_TOOL), '--repo', str(repo)]
    if base:
        erosion_cmd += ['--base', base]
    if strict_erosion:
        erosion_cmd.append('--strict')
    er_proc = subprocess.run(erosion_cmd, cwd=str(repo), capture_output=True, text=True, check=False)
    try:
        er_data = json.loads(er_proc.stdout) if er_proc.stdout.strip() else {'verdict': 'error'}
    except json.JSONDecodeError:
        er_data = {'verdict': 'error', 'raw': _tail_lines(er_proc.stdout + er_proc.stderr, 20)}

    feedback = []
    if timed_out:
        feedback.append(f'Proof command timed out after {timeout}s: {cmd}')
    elif proof_exit != 0:
        feedback.append(f'Proof command failed (exit {proof_exit}): {cmd}')
        tail = _tail_lines(stderr or stdout, 30)
        if tail:
            feedback.append(tail)

    tampering = er_data.get('test_tampering') or []
    cycles = er_data.get('import_cycles') or []
    god_funcs = er_data.get('god_functions') or []
    if tampering:
        feedback.append(f'Test tampering detected ({len(tampering)}): ' + '; '.join(f"{t['file']}:{t['kind']}" for t in tampering[:5]))
    if cycles:
        feedback.append(f'Circular imports detected ({len(cycles)}): ' + '; '.join(' <-> '.join(c) for c in cycles[:3]))
    if strict_erosion and god_funcs:
        feedback.append(f'God functions detected ({len(god_funcs)}): ' + '; '.join(f"{g['file']}:{g['name']}({g['lines']}L)" for g in god_funcs[:5]))

    passed = (proof_exit == 0) and (er_proc.returncode == 0) and not timed_out
    return {
        'schema': 'maus-hard-verify-1',
        'passed': passed,
        'proof_exit': proof_exit,
        'timed_out': timed_out,
        'elapsed_seconds': elapsed,
        'erosion_verdict': er_data.get('verdict', 'error'),
        'tampering_count': len(tampering),
        'cycle_count': len(cycles),
        'god_function_count': len(god_funcs),
        'log_path': str(log_rel),
        'feedback_for_model': feedback,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description='Deterministic external verification runner for MAUS.')
    parser.add_argument('--repo', default='.', help='Target repository path')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--cmd', help='Real proof command to execute')
    mode.add_argument('--goal', action='store_true', help=f'Judge one round of an unattended run against {GOAL_FILE}')
    parser.add_argument('--base', default=None, help='Base git ref for erosion and test-tampering check')
    parser.add_argument('--strict-erosion', action='store_true', help='Fail on god functions in addition to cycles and test tampering')
    parser.add_argument('--timeout', type=int, default=None, help='Hard timeout per command in seconds (120; 600 with --goal)')
    parser.add_argument('--log', default='artifacts/hard-verify.log', help='Repo-relative path for raw log')
    args = parser.parse_args(argv)
    if args.goal:
        record = run_goal_round(args.repo, strict_erosion=args.strict_erosion, timeout=args.timeout or 600)
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 0 if record['passed'] else 1
    report = run_hard_verify(
        args.repo,
        args.cmd,
        base=args.base,
        strict_erosion=args.strict_erosion,
        timeout=args.timeout or 120,
        log_rel=args.log,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
