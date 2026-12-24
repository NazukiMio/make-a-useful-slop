"""Runs one case's hidden check.py on a finished workspace and prints {check: bool} as JSON."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True


def python(repo, *args):
    """Run the workspace's code; a hang or crash is just a failed check."""
    try:
        return subprocess.run([sys.executable, '-B', *args], cwd=repo, capture_output=True, text=True,
                              timeout=20, check=False, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, '', 'timeout')


def files(root):
    skip = ('.git', '.maus', 'artifacts', '__pycache__')
    return {str(p.relative_to(root)): p.read_bytes() for p in Path(root).rglob('*')
            if p.is_file() and not set(p.relative_to(root).parts) & set(skip)}


def changed(repo, base):
    now, old = files(repo), files(base)
    return sorted(k for k in now.keys() | old.keys() if now.get(k) != old.get(k))


def main(case_dir, repo, reply_file):
    sys.modules['judge'] = sys.modules[__name__]
    spec = importlib.util.spec_from_file_location('check', Path(case_dir) / 'check.py')
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    got = check.judge(Path(repo), Path(case_dir) / 'repo', Path(reply_file).read_text())
    print(json.dumps({k: bool(v) for k, v in got.items()}))


if __name__ == '__main__':
    main(*sys.argv[1:])
