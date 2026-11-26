import argparse
import shutil
import subprocess
from pathlib import Path


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False).stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--src', required=True)
    parser.add_argument('--dest', required=True)
    args = parser.parse_args()

    src = Path(args.src).resolve()
    dest = Path(args.dest).resolve()
    repo_dest = dest / 'repo'
    if repo_dest.exists():
        shutil.rmtree(repo_dest)
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, repo_dest, ignore=shutil.ignore_patterns('.git'))
    (dest / 'git-log.txt').write_text(
        run(['git', 'log', '--stat', '--pretty=fuller'], src),
        encoding='utf-8',
    )
    (dest / 'git-diff-stat.txt').write_text(
        run(['git', 'diff', '--stat', 'HEAD~0'], src) + '\n' + run(['git', 'status', '-sb'], src),
        encoding='utf-8',
    )


if __name__ == '__main__':
    main()
