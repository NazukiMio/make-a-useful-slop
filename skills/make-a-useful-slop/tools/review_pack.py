import argparse
import importlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

# The gate sits in resources/ inside the skill and beside tools/ in an installed runtime.
sys.path += [str(Path(__file__).resolve().parents[1] / d) for d in ('resources/guardrails', 'guardrails')]
snapshot = importlib.import_module('snapshot')

OUTPUT = 'artifacts/review-pack.md'
EVIDENCE_LOG = 'artifacts/verify-output.log'
REPORT = 'artifacts/verify-report.json'
PLAYBOOK = 'docs/spec/verify-playbook.md'
MAX_FILES = 200
MAX_NAMES = 8
MAX_HINTS = 50
CODE_EXTS = {'.py', '.ts', '.tsx', '.mts', '.cts', '.js', '.jsx', '.mjs', '.cjs', '.go', '.rs', '.java', '.kt',
             '.swift', '.rb', '.php', '.c', '.cc', '.cpp', '.h', '.hpp', '.cs', '.vue', '.svelte', '.sh'}
TEST_NAME = re.compile(r'(^test_.*|.*_test|.*\.(test|spec)|.*Tests?|.*_spec)$')
TEST_DIRS = {'tests', 'test', '__tests__', 'spec', 'specs'}
IDENT = r'([^\W\d][\w$]*|\$[\w$]*)'
KEYWORD = r'(?:def|class|function\*?|func(?:\s+\([^)]*\))?|fn|interface|struct|enum|type)'
HUNK = re.compile(r'^@@ [^@]* @@ ?(.*)$')
DEFINED = re.compile(rf'^\+\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?{KEYWORD}\s+{IDENT}'
                     rf'|^\+\s*(?:export\s+)?(?:const|let|var)\s+{IDENT}\s*=\s*(?:async\s*)?(?:\([^)]*\)|[\w$]+)\s*=>')
CONTEXT_NAME = re.compile(rf'(?<![\w$]){KEYWORD}\s+{IDENT}|(?<![\w$])(?:const|let|var)\s+{IDENT}\s*=')
EVIDENCE_HEAD = re.compile(r'^HEAD\s+([0-9a-fA-F]{7,64})\b(.*)$')


class PackError(Exception):
    pass


def git(repo, *args):
    result = subprocess.run(['git', '-c', 'core.quotePath=false', *args], cwd=repo, capture_output=True,
                            encoding='utf-8', errors='replace', check=False, timeout=30)
    if result.returncode != 0:
        raise PackError(result.stderr.strip() or f'git {args[0]} failed')
    return result.stdout


def commit(repo, ref):
    try:
        return git(repo, 'rev-parse', '--verify', '-q', f'{ref}^{{commit}}').strip()
    except PackError:
        return ''


def ancestor(repo, base):
    try:
        git(repo, 'merge-base', '--is-ancestor', base, 'HEAD')
    except PackError:
        return False
    return True


def read_report(repo):
    try:
        report = json.loads((Path(repo) / REPORT).read_text(encoding='utf-8', errors='replace'))
    except (OSError, ValueError):
        return None
    return report if isinstance(report, dict) else None


def pick_base(repo, requested, head, content, pending):
    if requested:
        found = commit(repo, requested)
        if not found:
            raise PackError(f'Base {requested} is not a commit in this repository.')
        if ancestor(repo, found):
            return found, 'from --base'
        fork = git(repo, 'merge-base', found, 'HEAD').strip()
        if not fork:
            raise PackError(f'Base {requested} shares no history with HEAD.')
        return fork, f'--base {requested} is not in the history of HEAD; using where they forked'
    report = read_report(repo) or {}
    recorded = commit(repo, report.get('diff_base') or '') if content and report.get('content_id') == content else ''
    if recorded and ancestor(repo, recorded):
        return recorded, 'diff_base in the verification report'
    if pending:
        return head, 'default: the uncommitted changes only; pass --base to include earlier commits'
    parent = commit(repo, 'HEAD~1')
    if parent:
        return parent, 'default: last commit only; pass --base with the commit before this task'
    raise PackError('The repository has one commit and nothing to compare with; pass --base.')


def numstat(repo, base):
    rows = []
    for entry in git(repo, 'diff', '--numstat', '-z', '--no-renames', '--no-ext-diff',
                     '--cached', base, '--', *snapshot.WITHOUT_RECORDS).split('\0'):
        if entry.count('\t') >= 2:
            added, removed, path = entry.split('\t', 2)
            rows.append((path, added, removed))
    return rows


def names_in(repo, base, path):
    found = []
    patch = git(repo, 'diff', '-U0', '--no-color', '--no-ext-diff', '--no-renames', '--src-prefix=a/',
                '--dst-prefix=b/', '--cached', base, '--', f':(literal){path}')
    in_hunks = False
    for line in patch.splitlines():
        hunk = HUNK.match(line)
        if hunk:
            in_hunks = True
            match = CONTEXT_NAME.search(hunk.group(1))
        elif in_hunks and line.startswith('+'):
            match = DEFINED.match(line)
        else:
            continue
        name = match and next((group for group in match.groups() if group), None)
        if name and name not in found:
            found.append(name)
    return found


def is_code(path):
    return PurePosixPath(path).suffix in CODE_EXTS


def is_test(path):
    pure = PurePosixPath(path)
    return is_code(path) and (bool(TEST_DIRS & set(pure.parts[:-1])) or bool(TEST_NAME.match(pure.stem)))


def test_key(path):
    return re.sub(r'^test_|(?:_test|\.test|\.spec|_spec|tests?)$', '', PurePosixPath(path).stem.lower())


def joined(paths, limit):
    if not paths:
        return 'none'
    shown = ', '.join(f'`{p}`' for p in paths[:limit])
    return shown + (f' ({len(paths)} in total)' if len(paths) > limit else '')


def log_state(path, head, content, dirty):
    try:
        lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return 'unreadable'
    headers = [match for match in map(EVIDENCE_HEAD.match, lines) if match]
    if not headers:
        return 'no `HEAD <sha>` header, so its commit is unknown'
    last = headers[-1]
    logged = re.search(r'\bcontent ([0-9a-f]{40,64})\b', last.group(2))
    if logged:
        return 'last run is for the current files' if logged.group(1) == content else 'files changed since the last run, stale'
    if not head.startswith(last.group(1).lower()):
        return 'last run is for another commit, possibly stale'
    if 'dirty' in last.group(2) or dirty:
        return 'last run names no content id and there were or are uncommitted changes, possibly stale'
    return 'last run is for the current files'


def evidence_lines(repo, head, content, dirty):
    log = Path(repo) / EVIDENCE_LOG
    state = log_state(log, head, content, dirty) if log.is_file() else 'missing (the verifier has not saved raw output)'
    report = read_report(repo)
    if report is None:
        report_state = 'missing or unreadable'
    else:
        fits = report['content_id'] == content if report.get('content_id') else report.get('head_sha') == head and not dirty
        report_state = 'for the current files' if fits else 'for other files, stale'
    return [f'- `{EVIDENCE_LOG}`: {state}', f'- `{REPORT}`: {report_state}']


def build(repo, requested_base):
    head = commit(repo, 'HEAD')
    if not head:
        raise PackError('The repository has no commits.')
    content = git(repo, 'write-tree').strip()
    pending = {path for path, _, _ in numstat(repo, 'HEAD')}
    base, source = pick_base(repo, requested_base, head, content, pending)
    rows = numstat(repo, base)
    present = set(git(repo, 'ls-files', '-z').split('\0'))
    out = ['# Review pack (generated: it says where to look, holds no verdict, and does not replace reading the diff and running the code)', '',
           f'- Commit: HEAD `{head}`; base `{base}` ({source})',
           f'- Content id: `{content}` (stays the same when these files are committed unchanged)',
           '- Work tree: ' + (f'{len(pending)} files not committed yet, covered here' if pending else 'clean'), '',
           f'## Changes ({len(rows)} files)']
    for path, added, removed in rows[:MAX_FILES]:
        out.append(f'- `{path}` +{added} -{removed}' + (' (deleted)' if path not in present else '')
                   + (' (not committed)' if path in pending else ''))
    if len(rows) > MAX_FILES:
        out.append(f'- ... {len(rows) - MAX_FILES} more files; see `git diff --stat {base[:12]}`')
    out += ['', '## Functions touched (approximate, from Git hunk headers and new definitions)']
    code_rows = [path for path, _, _ in rows if is_code(path) and path in present]
    listed = 0
    for path in code_rows[:MAX_FILES]:
        found = names_in(repo, base, path)
        if found:
            listed += 1
            more = f' ({len(found)} in total)' if len(found) > MAX_NAMES else ''
            out.append(f'- `{path}`: ' + ', '.join(found[:MAX_NAMES]) + more)
    if len(code_rows) > MAX_FILES:
        out.append(f'- ... {len(code_rows) - MAX_FILES} more code files not scanned for function names')
    if not listed:
        out.append('- No function names found; go through the changes.')
    tests = [path for path in code_rows if is_test(path)]
    covered = {test_key(path) for path in tests}
    untested = [path for path in code_rows if not is_test(path) and PurePosixPath(path).stem.lower() not in covered]
    playbook = (f'- Follow `{PLAYBOOK}`.' if (Path(repo) / PLAYBOOK).is_file()
                else f'- `{PLAYBOOK}` does not exist; work out how to run it from the README or start scripts.')
    out += ['', '## Tests', f'- Test files changed: {joined(tests, MAX_HINTS)}',
            f'- Code changed with no matching test change (a hint, not a finding): {joined(untested, MAX_HINTS)}',
            '', '## How to run', playbook, '', '## Evidence', *evidence_lines(repo, head, content, bool(pending))]
    return '\n'.join(out) + '\n'


def main():
    parser = argparse.ArgumentParser(description='Write artifacts/review-pack.md for the reviewer')
    parser.add_argument('--repo', default='.')
    parser.add_argument('--base', default='')
    args = parser.parse_args()
    try:
        repo = git(args.repo, 'rev-parse', '--show-toplevel').strip()
        with snapshot.index_of(repo) as env:
            os.environ.update({name: value for name, value in env.items() if name.startswith('GIT_')})
            text = build(repo, args.base)
        target = Path(repo) / OUTPUT
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')
    except (PackError, OSError, subprocess.SubprocessError) as error:
        print(f'review_pack: {error}', file=sys.stderr)
        return 2
    print(OUTPUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())
