"""An id for the files as they are now, committed or not. Committing them unchanged keeps the id; any edit changes it.

New files count, ignored files do not. Everything is worked out in a temporary index and object folder, so the user's
staging area stays as it is and no uncommitted file ends up inside .git.
"""
from __future__ import annotations

import contextlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Records MAUS writes itself: saving one does not make a finished check or review outdated.
# lib.sh has the same list for the shell scripts (RECORD_FILES).
RECORDS = ('artifacts', '.maus/canvas', '.maus/review-history.json', '.maus/preferences.json', '.maus/requested-tier.json')
WITHOUT_RECORDS = ('.', *(f':(exclude){p}' for p in RECORDS))
LISTS = 'artifacts/snapshots'
KEEP_LISTS = 20
CONTENT_ID = re.compile(r'[0-9a-f]{40}([0-9a-f]{24})?')
QUIET = ('--no-optional-locks', '-c', 'core.hooksPath=/dev/null', '-c', 'core.fsmonitor=false', '-c', 'core.safecrlf=false',
         '-c', 'advice.addEmbeddedRepo=false', '-c', 'core.quotePath=false')


def git(repo, *args, env=None, timeout=60):
    return subprocess.run(['git', *QUIET, *args], cwd=repo, env=env, capture_output=True, check=True,
                          timeout=timeout).stdout.decode('utf-8', 'surrogateescape')


@contextlib.contextmanager
def index_of(repo, commit=None, timeout=60):
    """Environment for git commands that see the current files (or one commit), minus MAUS's records, as staged."""
    real_index, objects = (git(repo, 'rev-parse', '--path-format=absolute', '--git-path', name).rstrip('\n')
                           for name in ('index', 'objects'))
    with tempfile.TemporaryDirectory(prefix='maus-snapshot-') as tmp:
        others = [objects, os.environ.get('GIT_ALTERNATE_OBJECT_DIRECTORIES', '')]
        env = {**os.environ, 'GIT_INDEX_FILE': f'{tmp}/index', 'GIT_OBJECT_DIRECTORY': f'{tmp}/objects',
               'GIT_ALTERNATE_OBJECT_DIRECTORIES': os.pathsep.join(filter(None, others))}
        os.mkdir(f'{tmp}/objects')
        if commit:
            git(repo, 'read-tree', commit, env=env, timeout=timeout)
        elif os.path.isfile(real_index):
            shutil.copy2(real_index, env['GIT_INDEX_FILE'])  # keeps the index time, which git needs to spot quick edits
        if not commit:
            # Naming the records as excluded here makes git fail when they are also ignored, so they are dropped after.
            git(repo, 'add', '-A', env=env, timeout=timeout)
        git(repo, 'rm', '-r', '-f', '-q', '--cached', '--ignore-unmatch', '--', *RECORDS, env=env, timeout=timeout)
        yield env


def content_id(repo, commit=None, timeout=60):
    """'' when it cannot be worked out; callers then fall back to comparing commits."""
    try:
        with index_of(repo, commit, timeout) as env:
            return git(repo, 'write-tree', env=env, timeout=timeout).strip()
    except (OSError, subprocess.SubprocessError):
        return ''


def list_path(repo, content):
    path = Path(repo) / LISTS / content
    safe = CONTENT_ID.fullmatch(content or '') and not any(p.is_symlink() for p in (path, path.parent, path.parent.parent))
    return path if safe else None


def save(repo):
    """The current id, with its file list kept so a later run can name what changed."""
    try:
        with index_of(repo) as env:
            content = git(repo, 'write-tree', env=env).strip()
            listing = git(repo, 'ls-files', '-s', '-z', env=env)
    except (OSError, subprocess.SubprocessError) as error:
        detail = getattr(error, 'stderr', None) or str(error).encode()
        print(f"[snapshot] {detail.decode('utf-8', 'replace').strip()}", file=sys.stderr)
        return ''
    path = list_path(repo, content)
    if path:
        with contextlib.suppress(OSError):
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.new-')
            with os.fdopen(fd, 'w', encoding='utf-8', errors='surrogateescape') as handle:
                handle.write(listing)
            os.replace(tmp, path)
            lists = sorted((p for p in path.parent.iterdir() if CONTENT_ID.fullmatch(p.name)), key=lambda p: p.stat().st_mtime)
            for old in lists[:-KEEP_LISTS]:
                old.unlink()
    return content


def changed_since(repo, content, timeout=60):
    """Paths that differ from a saved id, or None when its list is gone."""
    path = list_path(repo, content)
    try:
        before = path.read_text(encoding='utf-8', errors='surrogateescape') if path else ''
        if not before:
            return None
        with index_of(repo, None, timeout) as env:
            now = git(repo, 'ls-files', '-s', '-z', env=env, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return sorted({row.split('\t', 1)[1] for row in set(before.split('\0')) ^ set(now.split('\0')) if '\t' in row})


def commit_with(repo, content, after, limit=20):
    """The first commit after `after` that holds exactly this content, or ''."""
    try:
        commits = git(repo, 'rev-list', '--reverse', f'{after}..HEAD').split()[:limit]
    except (OSError, subprocess.SubprocessError):
        return ''
    return next((c for c in commits if content_id(repo, c) == content), '')


def uncommitted(repo):
    names = git(repo, 'diff', '--name-only', '-z', '--no-renames', '--no-ext-diff', 'HEAD', '--', *WITHOUT_RECORDS)
    names += git(repo, 'ls-files', '-o', '--exclude-standard', '-z', '--', *WITHOUT_RECORDS)
    return sorted(set(filter(None, names.split('\0'))))


def main(argv):
    action, rest = (argv[0] if argv else ''), argv[1:]
    try:
        repo = git('.', 'rev-parse', '--show-toplevel').rstrip('\n')
        if action == 'id' and not rest:
            print(save(repo))
        elif action == 'changed' and len(rest) == 1:
            print('\n'.join(changed_since(repo, rest[0]) or []))
        elif action == 'uncommitted' and not rest:
            print('\n'.join(uncommitted(repo)))
        elif action == 'run' and rest:
            with index_of(repo) as env:
                return subprocess.run(rest, cwd=repo, env=env, check=False).returncode
        else:
            print('Usage: snapshot.py id | changed <id> | uncommitted | run <command...>', file=sys.stderr)
            return 2
    except (OSError, subprocess.SubprocessError) as error:
        print(f'[snapshot] {error}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
