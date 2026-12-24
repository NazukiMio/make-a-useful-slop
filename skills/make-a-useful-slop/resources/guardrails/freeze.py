#!/usr/bin/env python3
"""Freeze verifier and test files before an unattended run, so the agent cannot edit the judge.

The record lives in <git-common-dir>/maus-frozen.json (outside the work tree, never committed):
    {"since": <epoch>, "head": <sha>, "files": {"<repo-relative path>": "<sha256 or 'missing'>"}}
`check` compares both the work tree and the index against the record.
"""

import argparse
import hashlib
import importlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
msg = importlib.import_module('messages').msg

FROZEN_FILE = 'maus-frozen.json'
MISSING = 'missing'
MAX_FILES = 2000


def git(repo, *args, text=True):
    return subprocess.run(['git', *args], cwd=repo, capture_output=True, text=text, check=False)


def repo_root(cwd='.'):
    found = git(cwd, 'rev-parse', '--show-toplevel')
    if found.returncode != 0:
        sys.exit('[maus-gate] Not inside a Git repository.')
    return Path(found.stdout.strip())


def record_path(repo):
    common = git(repo, 'rev-parse', '--git-common-dir').stdout.strip()
    return (repo / common).resolve() / FROZEN_FILE


def load(repo):
    path = record_path(repo)
    if path.is_symlink() or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {'files': {}, 'broken': True}
    if not isinstance(data, dict) or not isinstance(data.get('files'), dict):
        return {'files': {}, 'broken': True}
    return data


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    if path.is_symlink() or not path.is_file():
        return MISSING
    return digest(path.read_bytes())


def index_digest(repo, rel):
    shown = git(repo, 'show', f':{rel}', text=False)
    return digest(shown.stdout) if shown.returncode == 0 else MISSING


def expand(repo, raw_paths):
    """Repo-relative files for each argument; a directory means every tracked or untracked, non-ignored file in it."""
    found = []
    for raw in raw_paths:
        target = (Path.cwd() / raw).resolve()
        try:
            rel = target.relative_to(repo).as_posix()
        except ValueError:
            sys.exit(f'[maus-gate] {raw} is outside this repository.')
        if rel in ('.', '') or rel == '.git' or rel.startswith('.git/'):
            sys.exit(f'[maus-gate] Refusing to freeze {raw}: name verifier files or folders, not the whole repo.')
        if target.is_dir():
            listed = git(repo, '-c', 'core.quotePath=false', 'ls-files', '-co', '--exclude-standard', '-z', '--', rel)
            found += [p for p in listed.stdout.split('\0') if p]
        elif target.is_file():
            found.append(rel)
        else:
            sys.exit(f'[maus-gate] {raw} does not exist.')
    unique = sorted(set(found))
    if not unique:
        sys.exit('[maus-gate] Nothing to freeze.')
    if len(unique) > MAX_FILES:
        sys.exit(f'[maus-gate] {len(unique)} files is too many to freeze; name the verifier and test folders only.')
    return unique


def write(repo, data):
    path = record_path(repo)
    if path.is_symlink():
        sys.exit(f'[maus-gate] {path} is a symlink.')
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def changed(repo, data):
    """Frozen files whose work-tree or staged content differs from the record."""
    bad = []
    for rel, want in sorted(data.get('files', {}).items()):
        staged_differs = want != MISSING and index_digest(repo, rel) not in (want, MISSING)
        if file_digest(repo / rel) != want or staged_differs:
            bad.append(rel)
    return bad


def cmd_freeze(repo, paths, add):
    data = load(repo) if add else None
    if data is None or data.get('broken'):
        head = git(repo, 'rev-parse', '--verify', '-q', 'HEAD').stdout.strip()
        data = {'since': int(time.time()), 'head': head, 'files': {}}
    for rel in expand(repo, paths):
        data['files'][rel] = file_digest(repo / rel)
    write(repo, data)
    print(msg('gate.frozen', count=len(data['files'])))
    return 0


def cmd_thaw(repo):
    path = record_path(repo)
    if path.is_symlink():
        sys.exit(f'[maus-gate] {path} is a symlink.')
    path.unlink(missing_ok=True)
    print(msg('gate.thawed'))
    return 0


def summary(repo):
    data = load(repo)
    if data is None:
        return {'frozen': False, 'files': [], 'changed': []}
    if data.get('broken'):
        return {'frozen': True, 'broken': True, 'files': [], 'changed': [FROZEN_FILE]}
    return {'frozen': True, 'since': data.get('since'), 'head': data.get('head', ''),
            'files': sorted(data['files']), 'changed': changed(repo, data)}


def cmd_status(repo, as_json):
    info = summary(repo)
    if as_json:
        print(json.dumps(info, ensure_ascii=False))
    elif not info['frozen']:
        print('[maus-gate] Nothing is frozen.')
    else:
        print(f"[maus-gate] {len(info['files'])} file(s) frozen; {len(info['changed'])} changed since freeze.")
        for rel in info['changed']:
            print(f'  changed: {rel}')
    return 0


def cmd_check(repo):
    info = summary(repo)
    if info['changed']:
        print('[maus-gate] Frozen verifier files changed: ' + ' '.join(info['changed'])
              + '. Restore them (git checkout -- <file>), or ask the human to run `maus-gate thaw`.', file=sys.stderr)
        return 1
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog='maus-gate freeze')
    parser.add_argument('action', choices=('freeze', 'thaw', 'status', 'check'))
    parser.add_argument('paths', nargs='*')
    parser.add_argument('--add', action='store_true', help='Add to the current freeze instead of replacing it')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    repo = repo_root()
    if args.action == 'freeze':
        if not args.paths:
            parser.error('name the verifier or test files/folders to freeze')
        return cmd_freeze(repo, args.paths, args.add)
    if args.action == 'thaw':
        return cmd_thaw(repo)
    if args.action == 'status':
        return cmd_status(repo, args.json)
    return cmd_check(repo)


if __name__ == '__main__':
    sys.exit(main())
