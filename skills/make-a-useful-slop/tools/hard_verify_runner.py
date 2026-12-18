#!/usr/bin/env python3
"""Deterministic external verification runner for open-weight models and persistent loops.

Decouples the completion signal from model self-assessment:
1. Executes the real proof command with a hard timeout and logs raw output.
2. Runs maus_erosion.py to block test tampering and circular imports.
3. Emits compact JSON with exit code 0 only when all deterministic checks pass.
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EROSION_TOOL = HERE / 'maus_erosion.py'


def _tail_lines(text, limit=40):
    lines = (text or '').splitlines()
    if len(lines) <= limit:
        return '\n'.join(lines)
    return '\n'.join(['...(truncated)...', *lines[-limit:]])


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
    parser.add_argument('--cmd', required=True, help='Real proof command to execute')
    parser.add_argument('--base', default=None, help='Base git ref for erosion and test-tampering check')
    parser.add_argument('--strict-erosion', action='store_true', help='Fail on god functions in addition to cycles and test tampering')
    parser.add_argument('--timeout', type=int, default=120, help='Hard timeout in seconds')
    parser.add_argument('--log', default='artifacts/hard-verify.log', help='Repo-relative path for raw log')
    args = parser.parse_args(argv)
    report = run_hard_verify(
        args.repo,
        args.cmd,
        base=args.base,
        strict_erosion=args.strict_erosion,
        timeout=args.timeout,
        log_rel=args.log,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
