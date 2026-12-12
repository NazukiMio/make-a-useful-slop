"""Build and atomically install one frozen MAUS runtime per user."""
import fcntl
import hashlib
import importlib
import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
atomic_swap = importlib.import_module('atomic_dir').atomic_swap
ROOT = Path(__file__).resolve().parents[2]
REQUIRED = ('guardrails/maus-gate', 'guardrails/lib.sh', 'studio/maus_mcp_server.py',
            'studio/web_server.py', 'studio/studio.html', 'lib/handoff_core.py',
            'tools/structure_check.py', 'templates/ui-presets/manifest.json', 'VERSION')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(root):
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(root.rglob('*'))
            if p.is_file() and p != root / 'manifest.json' and '__pycache__' not in p.parts}


def freeze(stage):
    ignore = shutil.ignore_patterns('.DS_Store', '__pycache__', '*.pyc')
    for folder, source in [('guardrails', 'src/guardrails'), ('tools', 'skills/make-a-useful-slop/tools'),
                           ('templates', 'templates')]:
        shutil.copytree(ROOT / source, stage / folder, ignore=ignore)
    for folder, source, names in [
        ('studio', 'src/studio', ['maus_mcp_server.py', 'studio.html', 'web_server.py']),
        ('lib', 'scripts/lib', ['handoff_core.py', 'policy.py', 'commit_guard.py', 'sessions.py']),
    ]:
        (stage / folder).mkdir()
        for name in names:
            shutil.copy2(ROOT / source / name, stage / folder / name)
    shutil.copy2(stage / 'guardrails/VERSION', stage / 'VERSION')
    files = inventory(stage)
    manifest = {'format': 'maus-runtime-1', 'created': time.time_ns(), 'version': (stage / 'VERSION').read_text().strip(),
                'build': hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest(), 'files': files}
    (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')


def version(value):
    numbers, _, tag = value.partition('-')
    return tuple(map(int, numbers.split('.'))), not tag, re.split(r'(\d+)', tag)


def unpack(archive, stage):
    expected = json.loads((archive.parent / 'manifest.json').read_text())['sha256']
    if digest(archive) != expected:
        raise ValueError('Runtime archive checksum mismatch')
    with tarfile.open(archive, 'r:gz') as package:
        for member in package:
            if not member.isfile() or Path(member.name).is_absolute() or '..' in Path(member.name).parts:
                raise ValueError('Unexpected runtime archive entry')
            target = stage / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as out:
                shutil.copyfileobj(package.extractfile(member), out)
            target.chmod(0o755 if member.mode & 0o111 else 0o644)


def install(target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with (target.parent / '.maus-install.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if (target.is_symlink() or (target.exists() and (not (target / 'manifest.json').is_file()
                or any(path.is_symlink() for path in target.rglob('*'))))):
            raise ValueError(f'Not a managed MAUS runtime: {target}')
        with tempfile.TemporaryDirectory(dir=target.parent, prefix='.maus-runtime-') as tmp:
            stage = Path(tmp)
            if (ROOT / 'src/guardrails/maus-gate').is_file():
                freeze(stage)
            else:
                unpack(ROOT / 'maus-runtime.tar.gz', stage)
            new = json.loads((stage / 'manifest.json').read_text())
            if (not all(name in new['files'] for name in REQUIRED) or inventory(stage) != new['files']
                    or not os.access(stage / 'guardrails/maus-gate', os.X_OK)):
                raise ValueError('Incomplete MAUS runtime')
            if target.exists():
                old = json.loads((target / 'manifest.json').read_text())
                if old.get('format') != 'maus-runtime-1':
                    raise ValueError('Unknown runtime format')
                if version(old['version']) > version(new['version']):
                    if inventory(target) != old['files']:
                        raise ValueError('Newer runtime requires repair')
                    return
                if old['build'] == new['build'] and inventory(target) == new['files'] and os.access(target / 'guardrails/maus-gate', os.X_OK):
                    return
            atomic_swap(stage, target, target.exists())


def pack(dest):
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        freeze(stage)
        archive = dest / 'maus-runtime.tar.gz'
        with tarfile.open(archive, 'w:gz') as package:
            for path in sorted(stage.rglob('*')):
                if path.is_file():
                    package.add(path, arcname=path.relative_to(stage).as_posix())
        meta = json.loads((stage / 'manifest.json').read_text())
        meta.pop('files')
        meta['sha256'] = digest(archive)
        (dest / 'manifest.json').write_text(json.dumps(meta, indent=2) + '\n')


if __name__ == '__main__':
    {'install': install, 'pack': pack}[sys.argv[1]](Path(sys.argv[2]).absolute())
