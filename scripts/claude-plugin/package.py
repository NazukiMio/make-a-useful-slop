import fcntl
import hashlib
import importlib
import json
import os
import shutil
import stat
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib'))
atomic_swap = importlib.import_module('atomic_dir').atomic_swap

MARKER = '.maus-package.json'
MODE_FILE = 'make-a-useful-slop/hooks/handoff-mode.txt'


def inventory(root):
    files = {}
    for path in sorted(root.rglob('*')):
        info = path.lstat()
        name = path.relative_to(root).as_posix()
        if stat.S_ISDIR(info.st_mode):
            continue
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(f'Unsupported file or link in Claude marketplace: {path}')
        if path.name == '.DS_Store' or name in (MARKER, MODE_FILE):
            continue
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def destination(raw):
    requested = Path(raw)
    if requested.name in ('', '.', '..'):
        raise ValueError('Specify the local Claude marketplace directory as --dest.')
    dest = requested.parent.resolve() / requested.name
    config = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude')
    for managed in {(Path.home() / '.claude/plugins').resolve(), (config / 'plugins').resolve()}:
        if dest == managed or managed in dest.parents or dest in managed.parents:
            raise ValueError(f'Use a directory outside Claude Code plugin storage as --dest: {dest}')
    return dest


def check(dest, upgrade):
    if dest.is_symlink():
        raise ValueError(f'Claude marketplace destination is a symbolic link: {dest}')
    if not dest.exists():
        if upgrade:
            raise ValueError(f'--upgrade requires an existing Claude marketplace: {dest}')
        return ''
    if not upgrade:
        raise ValueError(f'Claude marketplace destination already exists: {dest}. '
                         'Use --upgrade for an installer-managed marketplace.')
    marker = dest / MARKER
    try:
        recorded = json.loads(marker.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise ValueError(f'Expected an installer-managed Claude marketplace at {dest}') from None
    if not isinstance(recorded, dict):
        raise TypeError(f'Expected an installer-managed Claude marketplace at {dest}')
    observed = inventory(dest)
    changed = sorted(name for name in observed.keys() | recorded.keys() if observed.get(name) != recorded.get(name))
    if changed:
        raise ValueError(f'Claude marketplace contains custom or missing package files: {changed[0]}. '
                         'Preserve your changes and use a separate --dest for the new package.')
    try:
        mode = (dest / MODE_FILE).read_text(encoding='utf-8').strip()
    except OSError:
        return ''
    return mode if mode in ('remind', 'enforce') else ''


def publish(stage, dest, upgrade):
    (stage / MARKER).write_text(json.dumps(inventory(stage), indent=2, sort_keys=True) + '\n', encoding='utf-8')
    lock = os.open(dest.parent, os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        check(dest, upgrade)
        atomic_swap(stage, dest, upgrade)
        if upgrade:
            shutil.rmtree(stage)
    finally:
        os.close(lock)


if __name__ == '__main__':
    try:
        action, raw, upgrade, *stage = sys.argv[1:]
        dest = destination(raw)
        if action == 'check':
            sys.stdout.write(f'{check(dest, upgrade == "true")}\n{dest}')
        else:
            publish(Path(stage[0]), dest, upgrade == 'true')
    except (OSError, ValueError, TypeError) as error:
        sys.exit(f'[install-skill] {error}')
