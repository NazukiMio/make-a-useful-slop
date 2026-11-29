import argparse
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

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
        raise PackError(result.stderr.strip() or f'git {args[0]} 失败')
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


def pick_base(repo, requested, head):
    if requested:
        found = commit(repo, requested)
        if not found:
            raise PackError(f'基线 {requested} 不是这个仓库里的提交。')
        if ancestor(repo, found):
            return found, '参数指定'
        fork = git(repo, 'merge-base', found, 'HEAD').strip()
        if not fork:
            raise PackError(f'基线 {requested} 和 HEAD 没有共同历史。')
        return fork, f'参数 {requested} 不在 HEAD 的历史上，改用两者的分叉点'
    report = read_report(repo) or {}
    recorded = commit(repo, report.get('diff_base') or '') if report.get('head_sha') == head else ''
    if recorded and ancestor(repo, recorded):
        return recorded, '验证报告里的 diff_base'
    parent = commit(repo, 'HEAD~1')
    if parent:
        return parent, '默认：只看最后一次提交（建议用 --base 传入本任务开始前的提交）'
    raise PackError('仓库只有一个提交，没有可对比的基线；请用 --base 指定。')


def numstat(repo, *refs):
    rows = []
    for entry in git(repo, 'diff', '--numstat', '-z', '--no-renames', '--no-ext-diff', *refs).split('\0'):
        if entry.count('\t') >= 2:
            added, removed, path = entry.split('\t', 2)
            rows.append((path, added, removed))
    return rows


def names_in(repo, base, path):
    found = []
    patch = git(repo, 'diff', '-U0', '--no-color', '--no-ext-diff', '--no-renames', '--src-prefix=a/',
                '--dst-prefix=b/', base, 'HEAD', '--', f':(literal){path}')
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
        return '无'
    shown = '、'.join(f'`{p}`' for p in paths[:limit])
    return shown + (f' 等 {len(paths)} 个' if len(paths) > limit else '')


def log_state(path, head, dirty):
    try:
        lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return '读不了'
    headers = [match for match in map(EVIDENCE_HEAD.match, lines) if match]
    if not headers:
        return '没有 `HEAD <版本号>` 表头，无法确认对应哪个版本'
    last = headers[-1]
    if not head.startswith(last.group(1).lower()):
        return '最后一轮的表头不是当前版本，可能过期'
    if 'dirty' in last.group(2) or dirty:
        return '最后一轮对应当前版本，但当时或现在工作区有未提交改动'
    return '最后一轮对应当前版本'


def evidence_lines(repo, head, dirty):
    log = Path(repo) / EVIDENCE_LOG
    state = log_state(log, head, dirty) if log.is_file() else '不存在（验证方还没落盘原始输出）'
    report = read_report(repo)
    if report is None:
        report_state = '不存在或读不了'
    else:
        report_state = '对应当前版本' if report.get('head_sha') == head else '不是当前版本，可能过期'
    return [f'- `{EVIDENCE_LOG}`：{state}', f'- `{REPORT}`：{report_state}']


def build(repo, requested_base):
    head = commit(repo, 'HEAD')
    if not head:
        raise PackError('仓库还没有任何提交。')
    base, source = pick_base(repo, requested_base, head)
    pending = [row for row in numstat(repo, 'HEAD') if not row[0].startswith('artifacts/')]
    untracked = [p for p in git(repo, 'ls-files', '-z', '--others', '--exclude-standard').split('\0')
                 if p and not p.startswith('artifacts/')]
    rows = numstat(repo, base, 'HEAD')
    present = set(git(repo, 'ls-tree', '-r', '-z', '--name-only', 'HEAD').split('\0'))
    dirty = bool(pending or untracked)
    out = ['# 审稿清单（脚本生成：只告诉你去哪看，不代表任何结论，不能替代亲自看改动和实际运行）', '',
           f'- 版本：HEAD `{head}`；对比基线 `{base}`（{source}）',
           '- 工作区：' + ('有未提交改动（见文末，内容不在本清单里）' if dirty else '干净'), '',
           f'## 已提交改动（{len(rows)} 个文件）']
    for path, added, removed in rows[:MAX_FILES]:
        out.append(f'- `{path}` +{added} -{removed}' + ('（已删除）' if path not in present else ''))
    if len(rows) > MAX_FILES:
        out.append(f'- ……其余 {len(rows) - MAX_FILES} 个文件省略，用 `git diff --stat {base[:12]}..HEAD` 查看')
    out += ['', '## 改了哪些函数（取自 Git 改动标题与新增定义，大致）']
    code_rows = [path for path, _, _ in rows if is_code(path) and path in present]
    listed = 0
    for path in code_rows[:MAX_FILES]:
        found = names_in(repo, base, path)
        if found:
            listed += 1
            more = f' 等 {len(found)} 个' if len(found) > MAX_NAMES else ''
            out.append(f'- `{path}`：' + '、'.join(found[:MAX_NAMES]) + more)
    if len(code_rows) > MAX_FILES:
        out.append(f'- ……其余 {len(code_rows) - MAX_FILES} 个代码文件没有取函数名')
    if not listed:
        out.append('- 没识别出函数名，按已提交改动逐个看。')
    tests = [path for path in code_rows if is_test(path)]
    covered = {test_key(path) for path in tests}
    untested = [path for path in code_rows if not is_test(path) and PurePosixPath(path).stem.lower() not in covered]
    playbook = (f'- 照 `{PLAYBOOK}` 跑。' if (Path(repo) / PLAYBOOK).is_file()
                else f'- `{PLAYBOOK}` 不存在；按项目 README 或启动脚本自行确认怎么跑。')
    out += ['', '## 测试', f'- 改了的测试文件：{joined(tests, MAX_HINTS)}',
            f'- 代码改了但没有对应测试改动（仅提示，不算问题）：{joined(untested, MAX_HINTS)}',
            '', '## 怎么跑', playbook, '', '## 证据', *evidence_lines(repo, head, dirty)]
    if dirty:
        out += ['', '## 未提交改动（只列路径，内容不在本清单里）']
        out += [f'- `{path}` +{added} -{removed}' for path, added, removed in pending[:MAX_FILES]]
        out += [f'- `{path}`（新文件，未跟踪）' for path in untracked[:MAX_FILES]]
    return '\n'.join(out) + '\n'


def main():
    parser = argparse.ArgumentParser(description='生成审稿清单 artifacts/review-pack.md')
    parser.add_argument('--repo', default='.')
    parser.add_argument('--base', default='')
    args = parser.parse_args()
    try:
        repo = git(args.repo, 'rev-parse', '--show-toplevel').strip()
        text = build(repo, args.base)
        target = Path(repo) / OUTPUT
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')
    except (PackError, OSError, subprocess.TimeoutExpired) as error:
        print(f'review_pack: {error}', file=sys.stderr)
        return 2
    print(OUTPUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())
