#!/usr/bin/env python3
"""Zero-config code erosion & test-tampering radar for MakeAUsefulSlop (stdlib only).

Detects long-horizon structural decay without hand-written architecture tables:
1. God functions & high cyclomatic complexity (Python AST + JS/TS/Go scanner)
2. Source-level circular imports (Tarjan SCC on real repo imports)
3. Test tampering (deleted tests, tautological assertions, newly added skips)
"""

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

CODE_EXTS = {'.py', '.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs', '.go'}
SKIP_DIRS = {
    '.git', 'node_modules', 'dist', 'build', 'artifacts', 'vendor',
    '.venv', 'venv', '__pycache__', '.mypy_cache', '.ruff_cache',
}
TEST_FILE_RE = re.compile(
    r'(?:^|/)(?:tests?|__tests__|spec)/|(?:^|/)test_[^/]+\.py$|_test\.(?:py|go|js|ts|jsx|tsx)$|\.(?:test|spec)\.(?:js|ts|jsx|tsx|mjs)$',
    re.IGNORECASE,
)
JS_IMPORT_RE = re.compile(
    r"""(?:import\s+(?:[^'"]+\s+from\s+)?|export\s+[^'"]*\s+from\s+|require\s*\(\s*)['"](\.[^'"]+)['"]""",
)
JS_FUNC_RE = re.compile(
    r'^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\('
    r'|^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>'
    r'|^\s*func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*\(',
)
BRANCH_RE = re.compile(r'\b(?:if|else\s+if|for|while|case|catch)\b|&&|\|\||\?')
DEL_TEST_FUNC_RE = re.compile(
    r'^-\s*(?:async\s+)?def\s+(test_\w+)\s*\(|^-\s*func\s+(Test\w+)\s*\(|^-\s*(?:it|test)\s*\(\s*[\'"]([^\'"]+)[\'"]',
)
ADD_TEST_FUNC_RE = re.compile(
    r'^\+\s*(?:async\s+)?def\s+(test_\w+)\s*\(|^\+\s*func\s+(Test\w+)\s*\(|^\+\s*(?:it|test)\s*\(\s*[\'"]([^\'"]+)[\'"]',
)
TAUTOLOGY_RE = re.compile(
    r'^\+\s*(?:assert\s+(?:True|1\s*==\s*1)\b|expect\s*\(\s*(?:true|1)\s*\)\s*\.\s*to(?:Be|Equal)\s*\(\s*(?:true|1)\s*\))',
)
SKIP_ADDED_RE = re.compile(
    r'^\+\s*(?:@pytest\.mark\.skip|@unittest\.skip|it\.skip\s*\(|test\.skip\s*\(|xit\s*\(|xdescribe\s*\(|t\.Skip\s*\()',
)


def _git(repo, *args):
    return subprocess.run(
        ['git', '-C', str(repo), *args],
        capture_output=True, text=True, check=False,
    )


def is_test_path(rel):
    return bool(TEST_FILE_RE.search(rel.replace('\\', '/')))


def _iter_repo_code_files(repo):
    files = []
    for root, dirs, names in os.walk(repo):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith('.'))
        for name in sorted(names):
            p = Path(root) / name
            if p.suffix.lower() in CODE_EXTS and not p.is_symlink():
                files.append(p.relative_to(repo).as_posix())
    return files


def _changed_files(repo, base):
    if base:
        res = _git(repo, 'diff', '--name-only', f'{base}..HEAD')
        if res.returncode == 0:
            return [line.strip() for line in res.stdout.splitlines() if line.strip()]
    res = _git(repo, 'status', '--porcelain', '-uall')
    if res.returncode != 0:
        return _iter_repo_code_files(repo)
    out = []
    for line in res.stdout.splitlines():
        if len(line) > 3:
            path = line[3:].strip().split(' -> ')[-1]
            if path:
                out.append(path)
    return out if out else _iter_repo_code_files(repo)


def _py_complexity(node):
    score = 1
    for child in ast.walk(node):
        if isinstance(child, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With, ast.AsyncWith, ast.IfExp)):
            score += 1
        elif isinstance(child, ast.BoolOp):
            score += max(0, len(child.values) - 1)
        elif hasattr(ast, 'match_case') and isinstance(child, ast.match_case):
            score += 1
    return score


def scan_god_functions(repo, rel_paths, max_lines=120, max_complexity=20):
    findings = []
    for rel in rel_paths:
        full = repo / rel
        if not full.is_file() or full.is_symlink() or is_test_path(rel):
            continue
        ext = full.suffix.lower()
        if ext not in CODE_EXTS:
            continue
        try:
            text = full.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        if ext == '.py':
            try:
                tree = ast.parse(text, filename=rel)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    end = getattr(node, 'end_lineno', node.lineno) or node.lineno
                    length = end - node.lineno + 1
                    comp = _py_complexity(node)
                    if length > max_lines or comp > max_complexity:
                        findings.append({
                            'file': rel,
                            'line': node.lineno,
                            'name': node.name,
                            'lines': length,
                            'complexity': comp,
                        })
        else:
            lines = text.splitlines()
            idx = 0
            while idx < len(lines):
                m = JS_FUNC_RE.match(lines[idx])
                if not m:
                    idx += 1
                    continue
                fname = next(g for g in m.groups() if g)
                start = idx
                depth = 0
                started = False
                branches = 1
                j = idx
                while j < len(lines):
                    ln = lines[j]
                    branches += len(BRANCH_RE.findall(ln))
                    opens = ln.count('{')
                    closes = ln.count('}')
                    if opens:
                        started = True
                    depth += opens - closes
                    j += 1
                    if started and depth <= 0:
                        break
                length = j - start
                if started and (length > max_lines or branches > max_complexity):
                    findings.append({
                        'file': rel,
                        'line': start + 1,
                        'name': fname,
                        'lines': length,
                        'complexity': branches,
                    })
                idx = max(idx + 1, j)
    return findings


def _resolve_py_import(repo, rel, mod_name, level, file_set):
    parts = Path(rel).parent.parts
    if level > 0:
        base_parts = parts[:max(0, len(parts) - (level - 1))]
    else:
        base_parts = ()
    mod_parts = tuple(p for p in (mod_name or '').split('.') if p)
    cand_parts = base_parts + mod_parts
    if not cand_parts:
        return None
    for suffix in ('.py', '/__init__.py'):
        cand = '/'.join(cand_parts) + suffix
        if cand in file_set and cand != rel:
            return cand
    return None


def _resolve_js_import(rel, spec, file_set):
    base = (Path(rel).parent / spec).as_posix()
    norm = os.path.normpath(base).replace('\\', '/')
    for suffix in ('', '.ts', '.tsx', '.js', '.jsx', '.mjs', '/index.ts', '/index.tsx', '/index.js'):
        cand = norm + suffix
        if cand in file_set and cand != rel:
            return cand
    return None


def _tarjan_scc(graph):
    index = 0
    indices = {}
    lowlink = {}
    stack = []
    on_stack = set()
    sccs = []

    def strongconnect(v):
        nonlocal index
        indices[v] = lowlink[v] = index
        index += 1
        stack.append(v)
        on_stack.add(v)
        for w in graph.get(v, ()):
            if w not in indices:
                strongconnect(w)
                lowlink[v] = min(lowlink[v], lowlink[w])
            elif w in on_stack:
                lowlink[v] = min(lowlink[v], indices[w])
        if lowlink[v] == indices[v]:
            comp = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                comp.append(w)
                if w == v:
                    break
            if len(comp) > 1:
                sccs.append(sorted(comp))

    for node in sorted(graph):
        if node not in indices:
            strongconnect(node)
    return sccs


def scan_import_cycles(repo):
    all_files = [f for f in _iter_repo_code_files(repo) if not is_test_path(f)]
    file_set = set(all_files)
    graph = {f: set() for f in all_files}
    for rel in all_files:
        full = repo / rel
        ext = full.suffix.lower()
        try:
            text = full.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        if ext == '.py':
            try:
                tree = ast.parse(text, filename=rel)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        hit = _resolve_py_import(repo, rel, alias.name, 0, file_set)
                        if hit:
                            graph[rel].add(hit)
                elif isinstance(node, ast.ImportFrom):
                    hit = _resolve_py_import(repo, rel, node.module, node.level, file_set)
                    if hit:
                        graph[rel].add(hit)
                    for alias in node.names:
                        sub = f'{node.module}.{alias.name}' if node.module else alias.name
                        hit2 = _resolve_py_import(repo, rel, sub, node.level, file_set)
                        if hit2:
                            graph[rel].add(hit2)
        elif ext in {'.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs'}:
            for spec in JS_IMPORT_RE.findall(text):
                hit = _resolve_js_import(rel, spec, file_set)
                if hit:
                    graph[rel].add(hit)
    return _tarjan_scc(graph)


def scan_test_tampering(repo, base):
    findings = []
    diff_range = [f'{base}..HEAD'] if base else ['HEAD']
    deleted = _git(repo, 'diff', '--name-only', '--diff-filter=D', *diff_range)
    if deleted.returncode == 0:
        for rel in deleted.stdout.splitlines():
            rel = rel.strip()
            if rel and is_test_path(rel):
                findings.append({'kind': 'deleted_test_file', 'file': rel, 'detail': 'Test file deleted'})

    patch = _git(repo, 'diff', '-U0', *diff_range)
    if patch.returncode != 0:
        return findings
    cur_file = None
    removed_tests = {}
    added_tests = {}
    for line in patch.stdout.splitlines():
        if line.startswith('+++ b/'):
            cur_file = line[6:].strip()
            continue
        if not cur_file or not is_test_path(cur_file):
            continue
        if line.startswith('-') and not line.startswith('---'):
            m = DEL_TEST_FUNC_RE.match(line)
            if m:
                name = next(g for g in m.groups() if g)
                removed_tests.setdefault(cur_file, set()).add(name)
        elif line.startswith('+') and not line.startswith('+++'):
            m = ADD_TEST_FUNC_RE.match(line)
            if m:
                name = next(g for g in m.groups() if g)
                added_tests.setdefault(cur_file, set()).add(name)
            if TAUTOLOGY_RE.match(line):
                findings.append({'kind': 'tautological_assertion', 'file': cur_file, 'detail': line[1:].strip()})
            if SKIP_ADDED_RE.match(line):
                findings.append({'kind': 'test_skip_added', 'file': cur_file, 'detail': line[1:].strip()})
    for rel, names in sorted(removed_tests.items()):
        gone = sorted(names - added_tests.get(rel, set()))
        for name in gone:
            findings.append({'kind': 'deleted_test_case', 'file': rel, 'detail': f'Removed test {name}'})
    return findings


def analyze(repo, *, base=None, max_lines=120, max_complexity=20):
    repo = Path(repo).resolve()
    changed = _changed_files(repo, base)
    god_funcs = scan_god_functions(repo, changed, max_lines=max_lines, max_complexity=max_complexity)
    cycles = scan_import_cycles(repo)
    tampering = scan_test_tampering(repo, base)
    if tampering or cycles:
        verdict = 'block'
    elif god_funcs:
        verdict = 'warn'
    else:
        verdict = 'clean'
    return {
        'schema': 'maus-erosion-1',
        'verdict': verdict,
        'checked_files': len(changed),
        'god_functions': god_funcs,
        'import_cycles': cycles,
        'test_tampering': tampering,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description='Zero-config code erosion and test-tampering radar.')
    parser.add_argument('--repo', default='.', help='Target repository path')
    parser.add_argument('--base', default=None, help='Base git ref (e.g. HEAD~1 or main)')
    parser.add_argument('--max-func-lines', type=int, default=120)
    parser.add_argument('--max-complexity', type=int, default=20)
    parser.add_argument('--strict', action='store_true', help='Exit 1 on block or warn findings')
    args = parser.parse_args(argv)
    report = analyze(args.repo, base=args.base, max_lines=args.max_func_lines, max_complexity=args.max_complexity)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report['verdict'] == 'block' or (args.strict and report['verdict'] != 'clean'):
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
