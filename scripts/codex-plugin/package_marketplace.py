import fcntl
import hashlib
import importlib
import json
import os
import re
import shutil
import stat
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib'))
atomic_swap = importlib.import_module('atomic_dir').atomic_swap

PLUGIN = 'make-a-useful-slop'
MARKETPLACE = f'{PLUGIN}-local'
INDEX = Path('.agents/plugins/marketplace.json')
MANIFEST = Path('.codex-plugin/plugin.json')
MARKER = Path('.maus-package.json')
BYTECODE_DIR = Path('hooks/__pycache__')
HANDOFF_BYTECODE = re.compile(r'(?:handoff_core|commit_guard|policy)\.(?:cpython-\d+|pypy\d+)(?:\.opt-[12])?\.pyc')


def overlaps(left, right):
    return left == right or left in right.parents or right in left.parents


def destination(raw):
    requested = Path(raw)
    if requested.name in ('', '..'):
        raise ValueError('Specify the local Codex marketplace directory as --dest.')
    dest = requested.parent.resolve() / requested.name
    if dest.is_symlink():
        raise ValueError(f'Codex marketplace destination is a symbolic link: {dest}')

    default_home = Path.home() / '.codex'
    for home in (default_home, Path(os.environ.get('CODEX_HOME') or default_home)):
        for directory in ('plugins/cache', 'plugins/data', '.tmp/marketplaces'):
            if overlaps(dest, (home / directory).resolve()):
                raise ValueError(f'Use the registered local marketplace source as --dest: {dest}')
    plugin_data = os.environ.get('PLUGIN_DATA')
    if plugin_data and overlaps(dest / PLUGIN, Path(plugin_data).resolve()):
        raise ValueError(f'Codex marketplace plugin directory overlaps PLUGIN_DATA: {dest / PLUGIN}')
    return dest


def package_inventory(root):
    files = set()
    directories = set()
    for path in root.rglob('*'):
        info = path.lstat()
        relative = path.relative_to(root)
        if stat.S_ISDIR(info.st_mode):
            if relative != BYTECODE_DIR:
                directories.add(relative)
        elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
            if relative.name == '.DS_Store':
                continue
            if relative.parent == BYTECODE_DIR and HANDOFF_BYTECODE.fullmatch(relative.name):
                with path.open('rb') as handle:
                    if handle.read(4).endswith(b'\r\n'):
                        continue
            if relative != MARKER:
                files.add(relative.as_posix())
        else:
            raise ValueError(f'Unsupported file or link in Codex plugin: {path}')
    return files, directories


def checksums(root, names):
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in names}


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def local_source(entry):
    source = entry.get('source')
    if isinstance(source, dict) and source.get('source') == 'local':
        source = source.get('path')
    return source if isinstance(source, str) else None


def inspect(dest, upgrade):
    if not dest.exists():
        if upgrade:
            raise ValueError(f'--upgrade requires an existing Codex marketplace: {dest}')
        return
    if not upgrade:
        raise ValueError(f'Codex marketplace destination already exists: {dest}. '
                         'Use --upgrade for an installer-managed marketplace.')

    plugin = dest / PLUGIN
    index = dest / INDEX
    for path in (dest / '.agents', index.parent, index, plugin):
        if path.is_symlink():
            raise ValueError(f'Symbolic link in Codex marketplace layout: {path}')
    if not index.is_file() or not plugin.is_dir():
        raise ValueError(f'Expected an installer-managed Codex marketplace at {dest}')

    catalog = read_json(index)
    entries = catalog.get('plugins') if isinstance(catalog, dict) else None
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        raise ValueError(f'Invalid Codex marketplace plugins list: {index}')
    owned = [entry for entry in entries if entry.get('name') == PLUGIN]
    source = local_source(owned[0]) if len(owned) == 1 else None
    if (catalog.get('name') != MARKETPLACE or source is None
            or not source.startswith('./') or Path(source) != Path(PLUGIN)):
        raise ValueError(f'Expected the local {PLUGIN} entry in the {MARKETPLACE} marketplace: {index}')
    for entry in entries:
        path = local_source(entry)
        if entry is not owned[0] and path and overlaps(plugin, (dest / path).resolve()):
            raise ValueError(f'Another marketplace entry shares the Codex plugin directory: {path}')

    files, directories = package_inventory(plugin)
    marker = plugin / MARKER
    if not marker.is_file():
        raise ValueError(f'No install inventory at {marker}: this marketplace predates managed upgrades. '
                         'Package a fresh marketplace with a new --dest, then point Codex at it.')
    recorded = read_json(marker)
    if not isinstance(recorded, dict) or MANIFEST.as_posix() not in recorded:
        raise ValueError(f'Invalid Codex plugin package inventory: {marker}')
    expected = set(recorded)
    observed = checksums(plugin, expected & files)
    modified = {name for name, digest in observed.items() if recorded[name] != digest}
    unexpected = sorted((files ^ expected) | modified)
    expected_directories = {parent for name in expected for parent in Path(name).parents if parent != Path('.')}
    unexpected.extend(str(path) for path in sorted(directories ^ expected_directories))
    if unexpected:
        raise ValueError(f'Codex plugin contains custom or missing package files: {unexpected[0]}. '
                         'Preserve your changes and use a separate marketplace for the new package.')
    manifest = read_json(plugin / MANIFEST)
    if not isinstance(manifest, dict) or manifest.get('name') != PLUGIN:
        raise ValueError(f'Unexpected Codex plugin identity: {plugin / MANIFEST}')


@contextmanager
def marketplace_lock(dest):
    # A stable parent-directory lock serializes installs without leaving a lock file behind.
    lock = os.open(dest.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield
    finally:
        os.close(lock)


def publish(dest, stage, upgrade):
    plugin = stage / PLUGIN
    names, _ = package_inventory(plugin)
    contents = json.dumps(checksums(plugin, names), indent=2, sort_keys=True) + '\n'
    (plugin / MARKER).write_text(contents, encoding='utf-8')
    with marketplace_lock(dest):
        if destination(dest) != dest:
            raise ValueError(f'Codex marketplace destination changed while staging: {dest}')
        inspect(dest, upgrade)
        if upgrade:
            atomic_swap(plugin, dest / PLUGIN, upgrade=True)
        else:
            atomic_swap(stage, dest, upgrade=False)


def remove(dest, dry_run):
    with marketplace_lock(dest):
        inspect(dest, True)
        catalog = read_json(dest / INDEX)
        others = [entry for entry in catalog['plugins'] if entry.get('name') != PLUGIN]
        target = dest / PLUGIN if others else dest
        if dry_run:
            sys.stdout.write(f'[dry-run] would remove Codex {"plugin" if others else "marketplace"} {target}\n')
            return
        shutil.rmtree(target)
        if others:
            catalog['plugins'] = others
            (dest / INDEX).write_text(json.dumps(catalog, indent=2) + '\n', encoding='utf-8')
    sys.stdout.write(f'[install-skill] Removed Codex {"plugin" if others else "marketplace"} {target}\n')


def main():
    action, requested, upgrade, *args = sys.argv[1:]
    dest = destination(requested)
    if action == 'remove':
        remove(dest, upgrade == 'true')
        return
    upgrade = upgrade == 'true'
    if action == 'prepare':
        if upgrade and dest.parent.is_dir():
            with marketplace_lock(dest):
                inspect(dest, upgrade)
        else:
            inspect(dest, upgrade)
        sys.stdout.write(os.fspath(dest))
    else:
        publish(dest, Path(args[0]), upgrade)


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, ValueError) as error:
        sys.exit(f'[install-skill] {error}')
