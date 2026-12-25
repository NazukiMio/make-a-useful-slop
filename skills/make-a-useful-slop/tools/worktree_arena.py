#!/usr/bin/env python3
"""Multi-worktree isolated competition runner for MAUS wild ambition mode."""

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True

SCHEMA = 'maus-arena-1'
SLUG_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,23}$')
MAX_VARIANTS = 4
_METRIC_RE = re.compile(r'METRIC\s*=\s*(-?\d+(?:\.\d+)?)')
_FLOAT_RE = re.compile(r'-?\d+(?:\.\d+)?')


def _git(repo, *args, check=False):
    return subprocess.run(
        ['git', '--no-optional-locks', '-C', str(repo), *args],
        capture_output=True, text=True, check=check,
    )


def _assert_slug(value, label):
    clean = str(value or '').strip()
    if not SLUG_RE.fullmatch(clean):
        raise ValueError(f'Invalid {label}: {value!r} (expected lowercase [a-z0-9-], max 24 chars)')
    return clean


def _assert_safe_dir(path):
    p = Path(path)
    if p.is_symlink():
        raise ValueError(f'Refusing symlink path: {p}')
    for parent in p.parents:
        if parent.is_symlink():
            raise ValueError(f'Refusing symlink ancestor: {parent}')
        if parent.exists():
            break


def _arena_dir(repo, name):
    return Path(repo) / 'artifacts' / 'arena' / _assert_slug(name, 'arena name')


def _atomic_write_json(path, payload):
    p = Path(path)
    _assert_safe_dir(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + '\n'
    fd, tmp_name = tempfile.mkstemp(dir=p.parent, prefix='.arena.')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            fh.write(text)
        os.replace(tmp_name, p)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def _read_arena(repo, name):
    adir = _arena_dir(repo, name)
    meta = adir / 'arena.json'
    _assert_safe_dir(meta)
    if not meta.is_file():
        raise FileNotFoundError(f'Arena not found: {meta}')
    data = json.loads(meta.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or data.get('schema') != SCHEMA:
        raise ValueError(f'Invalid arena schema in {meta}')
    return adir, meta, data


def _dirty_lines(wt_path):
    res = _git(
        wt_path, 'status', '--porcelain', '--', '.',
        ':(exclude)artifacts', ':(exclude)__pycache__', ':(exclude)*.pyc',
        ':(exclude).pytest_cache', ':(exclude).mypy_cache', ':(exclude).ruff_cache',
    )
    if res.returncode != 0:
        return []
    return [ln for ln in res.stdout.splitlines() if ln.strip()]


def _diff_stats(wt_path, base_sha):
    res = _git(wt_path, 'diff', '--numstat', base_sha, '--', '.', ':(exclude)artifacts')
    files_changed = 0
    lines_changed = 0
    if res.returncode == 0:
        for ln in res.stdout.splitlines():
            parts = ln.split('\t')
            if len(parts) >= 3:
                files_changed += 1
                for col in parts[:2]:
                    if col.isdigit():
                        lines_changed += int(col)
    return files_changed, lines_changed


def _extract_metric(stdout):
    m = _METRIC_RE.search(stdout or '')
    if m:
        return float(m.group(1))
    nums = _FLOAT_RE.findall(stdout or '')
    return float(nums[-1]) if nums else None


def init_arena(repo, name, variants_raw, base='HEAD'):
    """Create isolated git worktrees for competing implementation variants."""
    repo_path = Path(repo).expanduser().resolve()
    if not (repo_path / '.git').exists():
        raise ValueError(f'Not a git repository: {repo_path}')
    base_res = _git(repo_path, 'rev-parse', '--verify', f'{base}^{{commit}}')
    if base_res.returncode != 0 or not base_res.stdout.strip():
        raise ValueError(f'Cannot resolve base commit: {base}')
    base_sha = base_res.stdout.strip()

    seen = []
    for raw in str(variants_raw or '').split(','):
        slug = _assert_slug(raw, 'variant')
        if slug not in seen:
            seen.append(slug)
    if len(seen) < 2 or len(seen) > MAX_VARIANTS:
        raise ValueError(f'Provide 2..{MAX_VARIANTS} unique variants')

    adir = _arena_dir(repo_path, name)
    meta = adir / 'arena.json'
    if adir.exists():
        raise ValueError(f'Arena already exists: {adir}')
    _assert_safe_dir(adir)
    adir.mkdir(parents=True, exist_ok=True)

    variants = []
    created_paths = []
    try:
        for slug in seen:
            branch = f'arena/{name}/{slug}'
            wt_path = adir / f'wt-{slug}'
            res = _git(repo_path, 'worktree', 'add', '-b', branch, str(wt_path), base_sha)
            if res.returncode != 0:
                raise RuntimeError(res.stderr.strip() or f'worktree add failed for {slug}')
            created_paths.append((wt_path, branch))
            variants.append({'name': slug, 'branch': branch, 'path': str(wt_path)})
    except BaseException:
        for wt_path, branch in created_paths:
            _git(repo_path, 'worktree', 'remove', '--force', str(wt_path))
            _git(repo_path, 'branch', '-D', branch)
        _git(repo_path, 'worktree', 'prune')
        raise

    arena = {
        'schema': SCHEMA,
        'name': name,
        'base_sha': base_sha,
        'created_at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
        'variants': variants,
        'evaluations': [],
        'recommended_winner': '',
        'winner': '',
        'merged': False,
        'cleaned': False,
    }
    _atomic_write_json(meta, arena)
    return arena


def evaluate_arena(repo, name, cmd, *, bench_cmd='', higher_is_better=False, timeout=120):
    """Run verification and optional benchmark in each worktree and rank results."""
    repo_path = Path(repo).expanduser().resolve()
    _adir, meta, arena = _read_arena(repo_path, name)
    if not cmd or not str(cmd).strip():
        raise ValueError('--cmd is required')

    rows = []
    for var in arena.get('variants', []):
        wt_path = Path(var['path'])
        if not wt_path.is_dir():
            rows.append({
                'name': var['name'],
                'branch': var['branch'],
                'verify_exit': 127,
                'duration_ms': 0,
                'files_changed': 0,
                'lines_changed': 0,
                'dirty_files': 0,
                'bench_metric': None,
                'output_tail': 'worktree directory missing',
            })
            continue
        files_ch, lines_ch = _diff_stats(wt_path, arena['base_sha'])
        dirty_n = len(_dirty_lines(wt_path))
        t0 = time.monotonic()
        eval_env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
        try:
            proc = subprocess.run(
                cmd, shell=True, cwd=str(wt_path), capture_output=True, text=True,
                timeout=timeout, env=eval_env, check=False,
            )
            exit_code = proc.returncode
            combined = ((proc.stdout or '') + '\n' + (proc.stderr or '')).strip()[-600:]
        except subprocess.TimeoutExpired:
            exit_code = 124
            combined = f'Timed out after {timeout}s'
        dur_ms = round((time.monotonic() - t0) * 1000)

        bench_val = None
        if bench_cmd and exit_code == 0:
            try:
                bproc = subprocess.run(
                    bench_cmd, shell=True, cwd=str(wt_path), capture_output=True, text=True,
                    timeout=timeout, env=eval_env, check=False,
                )
                if bproc.returncode == 0:
                    bench_val = _extract_metric(bproc.stdout)
            except subprocess.TimeoutExpired:
                bench_val = None

        rows.append({
            'name': var['name'],
            'branch': var['branch'],
            'verify_exit': exit_code,
            'duration_ms': dur_ms,
            'files_changed': files_ch,
            'lines_changed': lines_ch,
            'dirty_files': dirty_n,
            'bench_metric': bench_val,
            'output_tail': combined,
        })

    def rank_key(row):
        passed = 0 if row['verify_exit'] == 0 else 1
        m = row['bench_metric']
        if bench_cmd:
            bench_k = (1, 0.0) if m is None else (0, -m if higher_is_better else m)
        else:
            bench_k = (0, 0.0)
        return (passed, bench_k, row['lines_changed'], row['duration_ms'], row['name'])

    ranked = sorted(rows, key=rank_key)
    passing = [r for r in ranked if r['verify_exit'] == 0]
    rec = passing[0]['name'] if passing else ''
    arena['evaluations'] = ranked
    arena['recommended_winner'] = rec
    arena['evaluated_at'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    _atomic_write_json(meta, arena)
    return arena


def _cleanup_worktrees(repo_path, arena, *, keep_branch=''):
    for var in arena.get('variants', []):
        wt_path = Path(var['path'])
        if wt_path.exists():
            _git(repo_path, 'worktree', 'remove', '--force', str(wt_path))
        if var['branch'] != keep_branch:
            _git(repo_path, 'branch', '-D', var['branch'])
    _git(repo_path, 'worktree', 'prune')


def select_winner(repo, name, winner, *, merge=False, cleanup=False, force=False):
    """Select the winning variant, optionally merge into repo HEAD and remove losers."""
    repo_path = Path(repo).expanduser().resolve()
    _adir, meta, arena = _read_arena(repo_path, name)
    var = next((v for v in arena.get('variants', []) if v['name'] == winner), None)
    if not var:
        raise ValueError(f'Unknown variant: {winner}')
    ev = next((e for e in arena.get('evaluations', []) if e['name'] == winner), None)
    if ev and ev.get('verify_exit', 1) != 0 and not force:
        raise ValueError(f'Variant {winner} failed verification (exit {ev.get("verify_exit")}); pass --force to override')

    wt_path = Path(var['path'])
    if merge:
        if not wt_path.is_dir():
            raise ValueError(f'Winner worktree missing: {wt_path}')
        if _dirty_lines(wt_path):
            raise ValueError(f'Winner worktree {wt_path} has uncommitted changes; commit inside it before --merge')
        if _dirty_lines(repo_path):
            raise ValueError('Main repository worktree has uncommitted changes; commit or stash before --merge')

    arena['winner'] = winner
    merged_now = bool(arena.get('merged'))
    if merge:
        res = _git(repo_path, 'merge', '--no-edit', var['branch'])
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or res.stdout.strip() or f'Failed to merge {var["branch"]}')
        merged_now = True
    arena['merged'] = merged_now

    if cleanup:
        _cleanup_worktrees(repo_path, arena, keep_branch='' if merged_now else var['branch'])
        arena['cleaned'] = bool(merged_now)
    _atomic_write_json(meta, arena)
    return arena


def cleanup_arena(repo, name):
    """Remove all arena worktrees and temporary branches."""
    repo_path = Path(repo).expanduser().resolve()
    _adir, meta, arena = _read_arena(repo_path, name)
    _cleanup_worktrees(repo_path, arena)
    arena['cleaned'] = True
    _atomic_write_json(meta, arena)
    return arena


def status_arena(repo, name):
    """Return arena metadata plus live directory and dirty status."""
    repo_path = Path(repo).expanduser().resolve()
    _adir, _meta, arena = _read_arena(repo_path, name)
    live = []
    for var in arena.get('variants', []):
        wp = Path(var['path'])
        live.append({
            **var,
            'exists': wp.is_dir(),
            'dirty_files': len(_dirty_lines(wp)) if wp.is_dir() else 0,
        })
    return {**arena, 'variants': live}


def main(argv=None):
    parser = argparse.ArgumentParser(description='MAUS wild-mode multi-worktree competition helper.')
    sub = parser.add_subparsers(dest='subcmd', required=True)

    p_init = sub.add_parser('init')
    p_init.add_argument('--repo', default='.')
    p_init.add_argument('--name', required=True)
    p_init.add_argument('--variants', required=True, help='Comma-separated variant names (2..4)')
    p_init.add_argument('--base', default='HEAD')

    p_eval = sub.add_parser('evaluate')
    p_eval.add_argument('--repo', default='.')
    p_eval.add_argument('--name', required=True)
    p_eval.add_argument('--cmd', required=True, help='Shell command to verify each worktree')
    p_eval.add_argument('--bench-cmd', default='')
    p_eval.add_argument('--higher-is-better', action='store_true')
    p_eval.add_argument('--timeout', type=int, default=120)

    p_sel = sub.add_parser('select')
    p_sel.add_argument('--repo', default='.')
    p_sel.add_argument('--name', required=True)
    p_sel.add_argument('--winner', required=True)
    p_sel.add_argument('--merge', action='store_true')
    p_sel.add_argument('--cleanup', action='store_true')
    p_sel.add_argument('--force', action='store_true')

    p_cln = sub.add_parser('cleanup')
    p_cln.add_argument('--repo', default='.')
    p_cln.add_argument('--name', required=True)

    p_st = sub.add_parser('status')
    p_st.add_argument('--repo', default='.')
    p_st.add_argument('--name', required=True)

    args = parser.parse_args(argv)
    try:
        if args.subcmd == 'init':
            out = init_arena(args.repo, args.name, args.variants, base=args.base)
        elif args.subcmd == 'evaluate':
            out = evaluate_arena(
                args.repo, args.name, args.cmd,
                bench_cmd=args.bench_cmd, higher_is_better=args.higher_is_better, timeout=args.timeout,
            )
        elif args.subcmd == 'select':
            out = select_winner(
                args.repo, args.name, args.winner,
                merge=args.merge, cleanup=args.cleanup, force=args.force,
            )
        elif args.subcmd == 'cleanup':
            out = cleanup_arena(args.repo, args.name)
        else:
            out = status_arena(args.repo, args.name)
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps({'ok': True, 'arena': out}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
