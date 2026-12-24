"""Locate Runtime, or bootstrap it from the pinned offline release on first use."""
import hashlib
import json
import os
import subprocess
from pathlib import Path

RELEASE = None  # Filled when producing a distributable plugin.


def locate():
    root = Path(os.environ.get('MAUS_RUNTIME_HOME') or Path.home() / '.local/share/maus/runtime')
    if (root / 'manifest.json').is_file():
        if not RELEASE:
            return root
        current = json.loads((root / 'manifest.json').read_text())
        if (current['build'] == RELEASE['build'] or current.get('created', 0) >= RELEASE['created']):
            return root
    if RELEASE:
        plugin = Path(__file__).resolve().parent
        for bundle in (plugin.parents[1], plugin.parents[2], Path(RELEASE['path'])):
            if not (bundle / 'maus-runtime.tar.gz').is_file():
                continue
            if all((bundle / name).is_file() and hashlib.sha256((bundle / name).read_bytes()).hexdigest() == sha
                   for name, sha in RELEASE['pins'].items()):
                subprocess.run(['bash', str(bundle / 'scripts/install-skill.sh'), '--runtime-only'],
                               check=True, stdout=subprocess.DEVNULL)
                return root
    if not (root / 'manifest.json').is_file():
        raise FileNotFoundError('MAUS Runtime is missing. Install the plugin with scripts/install-skill.sh from the release package.')
    return root
