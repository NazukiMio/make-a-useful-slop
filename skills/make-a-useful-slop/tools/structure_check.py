import argparse
import ast
import importlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

_SKILL = Path(__file__).resolve().parent.parent
sys.path += [str(_SKILL / 'guardrails'), str(_SKILL / 'resources/guardrails')]
msg = importlib.import_module('messages').msg


MAX_ROWS = 7
UNMAPPED_LIMIT = 0.3
NONE_MARKS = {'', '—', '-', '–', '无', 'none'}
SHARED_NAMES = {'（共用）', '(共用)', '共用', '(shared)', 'shared'}
SPLIT = re.compile(r'[,，、]')
PY_EXTS = ('.py',)
JS_EXTS = ('.ts', '.tsx', '.mts', '.cts', '.js', '.jsx', '.mjs', '.cjs')
GO_EXTS = ('.go',)
CODE_EXTS = PY_EXTS + JS_EXTS + GO_EXTS
DEFAULT_SKIP = {'node_modules', 'dist', 'build', 'vendor', 'migrations', '.next', 'out', 'coverage', 'generated',
                'benchmarks', 'fixtures', 'examples', '__pycache__', 'tests', 'test', '__tests__', 'spec', '.git', '.venv', 'venv'}
TEST_FILE = re.compile(r'(^test_.*\.py$|_test\.(py|go)$|\.(test|spec)\.[cm]?[jt]sx?$|\.d\.ts$|^conftest\.py$)')
JS_IMPORT = re.compile(r'''(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)(['"])([^'"\n]+)\1''')
JS_TYPE_IMPORT = re.compile(r'''\b(?:import|export)\s+type\b[^;'"]*?\bfrom\s*(['"])([^'"\n]+)\1''', re.DOTALL)
GO_IMPORT_BLOCK = re.compile(r'^\s*import\s*\((.*?)\)', re.DOTALL | re.MULTILINE)
GO_IMPORT_LINE = re.compile(r'^\s*import\s+(?:[\w.]+\s+)?"([^"]+)"', re.MULTILINE)
GO_SPEC = re.compile(r'(?:[\w.]+\s+)?"([^"]+)"')
STDLIB = set(getattr(sys, 'stdlib_module_names', ()))


class TableError(Exception):
    pass


def strip_comments(text, quotes):
    out, index, size = [], 0, len(text)
    while index < size:
        char = text[index]
        if char in quotes:
            end = index + 1
            while end < size and text[end] != char and (char == '`' or text[end] != '\n'):
                end += 2 if text[end] == '\\' else 1
            out.append(text[index:end + 1])
            index = end + 1
        elif text.startswith('//', index):
            end = text.find('\n', index)
            index = size if end < 0 else end
        elif text.startswith('/*', index):
            end = text.find('*/', index + 2)
            end = size if end < 0 else end + 2
            out.append('\n' * text.count('\n', index, end))
            index = end
        else:
            out.append(char)
            index += 1
    return ''.join(out)


def cells(line):
    return [cell.strip() for cell in line.strip().strip('|').split('|')]


def markdown_tables(text):
    blocks, current = [], []
    for line in text.replace('｜', '|').splitlines():
        stripped = line.strip()
        if stripped.startswith('|'):
            current.append(cells(stripped))
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    found = []
    for block in blocks:
        header = ' '.join(block[0]).lower()
        body = [row for row in block[1:] if not all(re.fullmatch(r':?-+:?', cell) for cell in row if cell)]
        if '主模块' in header or 'primary' in header:
            found.append(('features', body))
        elif ('模块' in header or 'module' in header) and ('目录' in header or 'dir' in header or 'path' in header):
            found.append(('dirs', body))
    return found


def names(raw):
    return [part.strip() for part in SPLIT.split(raw) if part.strip() and part.strip().lower() not in NONE_MARKS]


def valid_glob(pattern):
    return not (pattern.startswith(('/', './', '../')) or pattern in ('.', '..') or '/../' in pattern
                or pattern.endswith('/..'))


def parse_tables(text):
    found = markdown_tables(text)
    kinds = [kind for kind, _ in found]
    errors = []
    for kind, label in (('features', msg('structure.features')), ('dirs', msg('structure.dirs'))):
        if kinds.count(kind) == 0:
            raise TableError([msg(f'structure.no_{kind}')])
        if kinds.count(kind) > 1:
            errors.append(msg('structure.many_tables', count=kinds.count(kind), label=label))
    features = next(body for kind, body in found if kind == 'features')
    dirs = next(body for kind, body in found if kind == 'dirs')
    if not features:
        errors.append(msg('structure.empty'))
    if len(features) > MAX_ROWS:
        errors.append(msg('structure.too_many', count=len(features), limit=MAX_ROWS))
    primary, uses = {}, {}
    for row in features:
        if len(row) < 2 or not row[0] or not row[1]:
            errors.append(msg('structure.feature_row', row=" | ".join(row)))
            continue
        feature, module = row[0], row[1]
        if module in primary:
            errors.append(msg('structure.primary_twice', module=module, first=primary[module], second=feature))
            continue
        primary[module] = feature
        uses[module] = names(row[2]) if len(row) > 2 else []
    globs, shared = {}, []
    for row in dirs:
        if len(row) < 2 or not row[0]:
            errors.append(msg('structure.dir_row', row=" | ".join(row)))
            continue
        patterns = [p.rstrip('/') for p in names(row[1])]
        for pattern in patterns:
            if not valid_glob(pattern):
                errors.append(msg('structure.dir_path', path=pattern))
        target = shared if row[0] in SHARED_NAMES else globs.setdefault(row[0], [])
        for pattern in patterns:
            if pattern not in target:
                target.append(pattern)
    for module, used in uses.items():
        for other in used:
            if other == module:
                errors.append(msg('structure.uses_itself', module=module))
            elif other not in primary:
                errors.append(msg('structure.uses_unknown', feature=primary[module], module=other))
    for module in globs:
        if module not in primary:
            errors.append(msg('structure.dir_unknown', module=module))
    for module in primary:
        if module not in globs:
            errors.append(msg('structure.no_dir', module=module))
    if errors:
        raise TableError(errors)
    return primary, uses, globs, shared


def glob_regex(pattern):
    if not re.search(r'[*?]', pattern):
        return re.compile('^' + re.escape(pattern) + '(?:/.*)?$')
    out, index = ['^'], 0
    while index < len(pattern):
        if pattern.startswith('**/', index):
            out.append('(?:.*/)?')
            index += 3
        elif pattern.startswith('**', index):
            out.append('.*')
            index += 2
        elif pattern[index] == '*':
            out.append('[^/]*')
            index += 1
        elif pattern[index] == '?':
            out.append('[^/]')
            index += 1
        else:
            out.append(re.escape(pattern[index]))
            index += 1
    out.append('$')
    return re.compile(''.join(out))


def specificity(pattern):
    return len(re.split(r'[*?]', pattern, maxsplit=1)[0])


def listed_files(repo):
    try:
        listed = subprocess.run(['git', '-C', str(repo), 'ls-files', '-co', '--exclude-standard', '-z'],
                                capture_output=True, check=False, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        listed = None
    if listed is not None and listed.returncode == 0:
        return [name for name in listed.stdout.decode('utf-8', 'replace').split('\0') if name]
    paths = []
    for folder, subdirs, files in os.walk(repo):
        subdirs[:] = [d for d in subdirs if d not in ('.git', 'node_modules')]
        paths += [Path(folder, name).relative_to(repo).as_posix() for name in files]
    return paths


class Ownership:
    def __init__(self, globs, shared):
        self.rules = [(specificity(p), glob_regex(p), module) for module, patterns in globs.items() for p in patterns]
        self.rules += [(specificity(p), glob_regex(p), None) for p in shared]

    def hits(self, rel):
        return [(score, module) for score, regex, module in self.rules if regex.match(rel)]


def regular_file(repo, rel):
    # Check each component before descending, including stale paths from the Git index.
    path = repo
    for part in Path(rel).parts:
        if part == '..' or os.path.isabs(part):
            return False
        path = path / part
        if path.is_symlink():
            return False
    return path.is_file()


def ignore_rules(repo):
    name = '.maus/mitignore'
    if not regular_file(repo, name):
        return []
    rules = []
    try:
        lines = read_text(repo / name).splitlines()
    except OSError as error:
        raise TableError([msg('structure.unreadable', name=name, error=error.strerror)]) from error
    for line in lines:
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        pattern = line.removeprefix('/')
        if not valid_glob(pattern) or not pattern:
            raise TableError([msg('structure.relative', name=name, line=line)])
        rules.append(glob_regex(pattern + '**' if pattern.endswith('/') else pattern))
    return rules


def select_sources(repo, all_files, ownership):
    keep, skipped, ignored, visible = [], 0, [], []
    rules = ignore_rules(repo)
    for rel in all_files:
        parts = rel.split('/')
        source = rel.endswith(CODE_EXTS) and not TEST_FILE.search(parts[-1])
        # Keep the resolver's top-level directory index even for non-source assets.
        if not source and parts[-1] not in ('package.json', 'go.mod') and not rel.endswith(PY_EXTS):
            if not any(rule.match(rel) for rule in rules):
                visible.append(rel)
            continue
        if not regular_file(repo, rel):
            continue
        if any(rule.match(rel) for rule in rules):
            if source:
                ignored.append(rel)
            continue
        visible.append(rel)
        if not source:
            continue
        if any(part in DEFAULT_SKIP for part in parts[:-1]) and not ownership.hits(rel):
            skipped += 1
            continue
        keep.append(rel)
    return sorted(keep), skipped, ignored, visible, rules


def assign(files, ownership, modules):
    owner, shared_files, ambiguous = {}, set(), []
    for rel in files:
        hits = ownership.hits(rel)
        if not hits:
            continue
        best = max(score for score, _ in hits)
        winners = {module for score, module in hits if score == best}
        if len(winners) > 1:
            ambiguous.append({'file': rel, 'modules': sorted(m or msg('structure.shared') for m in winners)})
        elif None in winners:
            shared_files.add(rel)
        else:
            owner[rel] = winners.pop()
    empty = sorted(m for m in modules if m not in set(owner.values()))
    return owner, shared_files, ambiguous, empty


def read_text(path):
    return path.read_text(encoding='utf-8', errors='replace')


def load_json(path):
    text = re.sub(r',(\s*[}\]])', r'\1', strip_comments(read_text(path), '"'))
    return json.loads(text)


def normalize(path):
    parts = []
    for part in str(path).replace('\\', '/').split('/'):
        if part in ('', '.'):
            continue
        if part == '..':
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(part)
    return '/'.join(parts)


def join(*parts):
    return normalize('/'.join(p for p in parts if p))


class Resolver:
    def __init__(self, repo, all_files, sources, ignored, rules):
        self.ignored = ignored
        self.rules = rules
        self.repo = repo
        self.all_files = set(all_files)
        self.sources = sources
        self.dir_index = {}
        for rel in all_files:
            if rel.endswith(PY_EXTS):
                parts = rel.split('/')
                for depth in range(len(parts)):
                    name = parts[depth][:-3] if depth == len(parts) - 1 else parts[depth]
                    self.dir_index.setdefault(name, set()).add('/'.join(parts[:depth]))
        self.top_dirs = {rel.split('/')[0] for rel in all_files if '/' in rel} - {'node_modules'}
        self.ts_cache = {}
        self.workspaces = self.load_workspaces()
        self.go_modules = self.load_go_modules()

    def exists(self, rel):
        return rel is not None and (rel in self.all_files or regular_file(self.repo, rel))

    def load_workspaces(self):
        found = []
        for rel in self.all_files:
            if rel.split('/')[-1] != 'package.json' or 'node_modules' in rel.split('/'):
                continue
            try:
                data = load_json(self.repo / rel)
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and isinstance(data.get('name'), str):
                entries = [data.get(k) for k in ('source', 'module', 'main', 'types') if isinstance(data.get(k), str)]
                exports = data.get('exports')
                found.append((data['name'], normalize(Path(rel).parent.as_posix()) or '', entries, exports))
        return sorted(found, key=lambda item: -len(item[0]))

    def load_go_modules(self):
        found = []
        for rel in self.all_files:
            if rel.split('/')[-1] != 'go.mod':
                continue
            try:
                match = re.search(r'^\s*module\s+(\S+)', read_text(self.repo / rel), re.MULTILINE)
            except OSError:
                continue
            if match:
                found.append((match.group(1), normalize(Path(rel).parent.as_posix()) or ''))
        return sorted(found, key=lambda item: -len(item[0]))

    def ts_config(self, folder):
        if folder in self.ts_cache:
            return self.ts_cache[folder]
        config = None
        for name in ('tsconfig.json', 'jsconfig.json'):
            rel = join(folder, name)
            if rel and not any(rule.match(rel) for rule in self.rules) and regular_file(self.repo, rel):
                config = self.read_ts(rel, 0)
                break
        if config is None and folder:
            config = self.ts_config(normalize(Path(folder).parent.as_posix()) or '')
        self.ts_cache[folder] = config
        return config

    def read_ts(self, rel, depth):
        merged = {'paths': None, 'paths_dir': '', 'base_url': None}
        try:
            data = load_json(self.repo / rel)
        except (OSError, ValueError):
            return merged
        here = normalize(Path(rel).parent.as_posix()) or ''
        parents = data.get('extends') if isinstance(data, dict) else None
        for parent in [parents] if isinstance(parents, str) else parents if isinstance(parents, list) else []:
            if isinstance(parent, str) and parent.startswith('.') and depth < 5:
                target = join(here, parent if parent.endswith('.json') else parent + '.json')
                if target and not any(rule.match(target) for rule in self.rules) and regular_file(self.repo, target):
                    merged.update({k: v for k, v in self.read_ts(target, depth + 1).items() if v is not None})
        options = data.get('compilerOptions') if isinstance(data, dict) else None
        if isinstance(options, dict):
            if isinstance(options.get('baseUrl'), str):
                merged['base_url'] = join(here, options['baseUrl']) or ''
            if isinstance(options.get('paths'), dict):
                merged['paths'] = options['paths']
                merged['paths_dir'] = here
        return merged

    def js_candidates(self, base):
        name = base.rsplit('/', 1)[-1]
        out = [base]
        if '.' in name:
            stem, suffix = base.rsplit('.', 1)
            swap = {'js': ('ts', 'tsx'), 'jsx': ('tsx',), 'mjs': ('mts',), 'cjs': ('cts',)}.get(suffix, ())
            out += [f'{stem}.{ext}' for ext in swap]
        out += [base + ext for ext in JS_EXTS] + [f'{base}/index{ext}' for ext in JS_EXTS]
        return out

    def first_js(self, base):
        if base is None:
            return None
        for candidate in self.js_candidates(base):
            normalized = normalize(candidate)
            if self.exists(normalized) and normalized.endswith(JS_EXTS):
                return normalized
        return None

    def is_ignored_path(self, base):
        if base is None:
            return False
        for candidate in self.js_candidates(base):
            normalized = normalize(candidate)
            if normalized and any(rule.match(normalized) for rule in self.rules):
                return True
        return False

    def _export_targets(self, value):
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        if isinstance(value, list):
            out = []
            for item in value:
                out.extend(self._export_targets(item))
            return out
        if isinstance(value, dict):
            order = ('source', 'types', 'import', 'default', 'require', 'browser', 'node')
            seen = set()
            out = []
            for key in (*order, *value.keys()):
                if key in seen or key not in value:
                    continue
                seen.add(key)
                out.extend(self._export_targets(value[key]))
            return out
        return []

    def _resolve_export_targets(self, exports, rest):
        subpath = '.' if not rest else f'./{rest}'
        if isinstance(exports, (str, list)):
            return self._export_targets(exports) if subpath == '.' else []
        if not isinstance(exports, dict):
            return []
        keys = [k for k in exports if isinstance(k, str)]
        if keys and all(not k.startswith('.') for k in keys):
            return self._export_targets(exports) if subpath == '.' else []
        if subpath in exports:
            return self._export_targets(exports[subpath])
        best_match = None
        best_len = -1
        for pat, val in exports.items():
            if not isinstance(pat, str) or pat.count('*') != 1:
                continue
            prefix, suffix = pat.split('*', 1)
            if subpath.startswith(prefix) and subpath.endswith(suffix) and len(subpath) >= len(prefix) + len(suffix):
                score = len(prefix) + len(suffix)
                if score > best_len:
                    best_len = score
                    star = subpath[len(prefix):len(subpath) - len(suffix) if suffix else len(subpath)]
                    best_match = (val, star)
        if best_match is None:
            return []
        val, star = best_match
        return [target.replace('*', star) for target in self._export_targets(val)]

    def _workspace_js(self, folder, target):
        bases = [join(folder, target)]
        cleaned = re.sub(r'\.d\.ts$|\.[cm]?jsx?$', '', target)
        if cleaned != target:
            bases.append(join(folder, cleaned))
        stripped = target.lstrip('./')
        for prefix in ('dist/', 'build/', 'lib/'):
            if stripped.startswith(prefix):
                src_target = 'src/' + stripped[len(prefix):]
                bases.append(join(folder, src_target))
                src_cleaned = re.sub(r'\.d\.ts$|\.[cm]?jsx?$', '', src_target)
                if src_cleaned != src_target:
                    bases.append(join(folder, src_cleaned))
                break
        for base in bases:
            found = self.first_js(base)
            if found:
                return found
        return None

    def resolve_js(self, rel, spec):
        spec = spec.split('?', 1)[0]
        last = spec.rsplit('/', 1)[-1]
        asset = '.' in last and not last.endswith(JS_EXTS)
        if spec.startswith('.'):
            base = join(Path(rel).parent.as_posix(), spec)
            found = self.first_js(base)
            if found:
                return found
            return 'ignore' if (asset or self.is_ignored_path(base)) else 'unresolved'
        config = self.ts_config(normalize(Path(rel).parent.as_posix()) or '') or {}
        for key, targets in (config.get('paths') or {}).items():
            prefix = key.removesuffix('*')
            if (key.endswith('*') and spec.startswith(prefix)) or spec == key:
                rest = spec[len(prefix):] if key.endswith('*') else ''
                root = config['base_url'] if config.get('base_url') is not None else config.get('paths_dir', '')
                ignored_hit = False
                for target in targets if isinstance(targets, list) else []:
                    base = join(root, str(target).replace('*', rest))
                    found = self.first_js(base)
                    if found:
                        return found
                    if self.is_ignored_path(base):
                        ignored_hit = True
                return 'ignore' if (asset or ignored_hit) else 'unresolved'
        if config.get('base_url') is not None:
            base = join(config['base_url'], spec)
            found = self.first_js(base)
            if found:
                return found
            if self.is_ignored_path(base):
                return 'ignore'
        for name, folder, entries, exports in self.workspaces:
            if spec == name or spec.startswith(name + '/'):
                rest = spec[len(name):].strip('/')
                if exports is not None:
                    for target in self._resolve_export_targets(exports, rest):
                        found = self._workspace_js(folder, target)
                        if found:
                            return found
                bases = [join(folder, rest), join(folder, 'src', rest)] if rest else [
                    *(join(folder, e) for e in entries), join(folder, 'index'), join(folder, 'src/index')]
                for base in bases:
                    found = self.first_js(base) or self.first_js(base and re.sub(r'\.d\.ts$|\.[cm]?jsx?$', '', base))
                    if found:
                        return found
                if self.is_ignored_path(join(folder, rest) if rest else join(folder, 'index')):
                    return 'ignore'
                return 'ignore' if asset else 'unresolved'
        if spec.startswith(('@/', '~/', '#')):
            return 'unresolved'
        if spec.split('/')[0] in self.top_dirs:
            base = normalize(spec)
            found = self.first_js(base)
            if found:
                return found
            return 'ignore' if self.is_ignored_path(base) else 'unresolved'
        return 'ignore'

    def py_roots(self, top):
        return ['', 'src', *sorted(self.dir_index.get(top, ()))]

    def py_module(self, dotted):
        parts = dotted.split('.')
        for root in self.py_roots(parts[0]):
            for cut in range(len(parts), 0, -1):
                base = join(root, *parts[:cut])
                for candidate in (f'{base}.py', f'{base}/__init__.py'):
                    if self.exists(candidate):
                        return candidate
        return None

    def py_local(self, top):
        return top not in STDLIB and top in self.dir_index

    def resolve_py(self, rel, node):
        found = []
        if isinstance(node, ast.Import):
            for alias in node.names:
                target = self.py_module(alias.name)
                found.append(target or ('unresolved' if self.py_local(alias.name.split('.')[0]) else 'ignore'))
            return found
        if node.level == 0:
            base = node.module or ''
            local = self.py_local(base.split('.')[0])
            for alias in node.names:
                target = self.py_module(f'{base}.{alias.name}') or self.py_module(base)
                found.append(target or ('unresolved' if local else 'ignore'))
            return found
        package = Path(rel).parent
        for _ in range(node.level - 1):
            package = package.parent
        base = join(package.as_posix(), *(node.module or '').split('.'))
        for alias in node.names:
            target = None
            for candidate in (f'{base}/{alias.name}.py', f'{base}/{alias.name}/__init__.py', f'{base}.py',
                              f'{base}/__init__.py'):
                normalized = normalize(candidate)
                if normalized != rel and self.exists(normalized):
                    target = normalized
                    break
            found.append(target or 'unresolved')
        return found

    def resolve_go(self, spec):
        for module, root in self.go_modules:
            if spec == module or spec.startswith(module + '/'):
                folder = join(root, spec[len(module):].strip('/')) or ''
                targets = [f for f in self.sources if f.endswith('.go') and (normalize(Path(f).parent.as_posix()) or '') == folder]
                if not targets and any(f.endswith('.go') and (normalize(Path(f).parent.as_posix()) or '') == folder
                                       for f in self.ignored):
                    return ['ignore']
                return sorted(targets) or ['unresolved']
        return ['ignore']


def type_checking(test):
    return (isinstance(test, ast.Name) and test.id == 'TYPE_CHECKING') or (
        isinstance(test, ast.Attribute) and test.attr == 'TYPE_CHECKING')


def py_imports(node, type_only=False):
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.Import, ast.ImportFrom)):
            yield child, type_only
        elif isinstance(child, ast.If) and type_checking(child.test):
            for inner in child.body:
                yield from py_imports(ast.Module(body=[inner], type_ignores=[]), True)
            for inner in child.orelse:
                yield from py_imports(ast.Module(body=[inner], type_ignores=[]), type_only)
        else:
            yield from py_imports(child, type_only)


def imports_of(repo, rel, resolver, sizes=None):
    try:
        text = read_text(repo / rel)
        if sizes is not None:
            sizes[rel] = text.count('\n') + int(bool(text) and not text.endswith('\n'))
    except OSError as error:
        return [(0, msg('structure.unreadable_file', error=error.strerror), 'unresolved', False)]
    found = []
    if rel.endswith(PY_EXTS):
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError) as error:
            return [(getattr(error, 'lineno', 0) or 0, msg('structure.syntax_error'), 'unresolved', False)]
        for node, type_only in py_imports(tree):
            label = ast.get_source_segment(text, node) or ''
            found += [(node.lineno, label, target, type_only) for target in resolver.resolve_py(rel, node)]
    elif rel.endswith(JS_EXTS):
        clean = strip_comments(text, '\'"`')
        typed = {match.start(2) for match in JS_TYPE_IMPORT.finditer(clean)}
        for match in JS_IMPORT.finditer(clean):
            line = clean.count('\n', 0, match.start()) + 1
            found.append((line, match.group(2), resolver.resolve_js(rel, match.group(2)), match.start(2) in typed))
    else:
        clean = strip_comments(text, '\'"`')
        specs = []
        for block in GO_IMPORT_BLOCK.finditer(clean):
            start = clean.count('\n', 0, block.start(1)) + 1
            for offset, line in enumerate(block.group(1).splitlines()):
                spec = GO_SPEC.search(line)
                if spec:
                    specs.append((start + offset, spec.group(1)))
        for match in GO_IMPORT_LINE.finditer(clean):
            specs.append((clean.count('\n', 0, match.start()) + 1, match.group(1)))
        for line, spec in specs:
            found += [(line, spec, target, False) for target in resolver.resolve_go(spec)]
    return found


def tarjan(nodes, edges):
    index, low, stack, on_stack, result, counter = {}, {}, [], set(), [], [0]

    def visit(node):
        index[node] = low[node] = counter[0]
        counter[0] += 1
        stack.append(node)
        on_stack.add(node)
        for nxt in sorted(edges.get(node, ())):
            if nxt not in index:
                visit(nxt)
                low[node] = min(low[node], low[nxt])
            elif nxt in on_stack:
                low[node] = min(low[node], index[nxt])
        if low[node] == index[node]:
            component = []
            while True:
                member = stack.pop()
                on_stack.discard(member)
                component.append(member)
                if member == node:
                    break
            if len(component) > 1:
                result.append(sorted(component))

    for node in sorted(nodes):
        if node not in index:
            visit(node)
    return sorted(result)


def build_order(nodes, edges):
    remaining = {node: set(edges.get(node, ())) for node in nodes}
    order = []
    while remaining:
        ready = sorted(node for node, deps in remaining.items() if not deps)
        if not ready:
            return []
        order += ready
        for node in ready:
            remaining.pop(node)
        for deps in remaining.values():
            deps.difference_update(ready)
    return order


def code_edges(repo, files, owner, resolver, sizes=None):
    graph, unresolved = {}, []
    for rel in files:
        hops = []
        for line, label, target, type_only in imports_of(repo, rel, resolver, sizes):
            if target == 'unresolved':
                unresolved.append({'file': rel, 'line': line, 'import': label})
            elif target != 'ignore' and target != rel:
                hops.append((line, target, type_only))
        graph[rel] = hops
    runtime, typed, evidence = {}, {}, {}
    for rel, module in owner.items():
        for line, first, first_typed in graph.get(rel, []):
            seen, queue = {rel}, [(first, first_typed)]
            while queue:
                current, path_typed = queue.pop()
                if current in seen:
                    continue
                seen.add(current)
                target = owner.get(current)
                if target is None:
                    queue += [(nxt, path_typed or t) for _, nxt, t in graph.get(current, [])]
                elif target != module:
                    (typed if path_typed else runtime).setdefault(module, set()).add(target)
                    via = '' if current == first else msg('structure.via', path=first)
                    key = (module, target, path_typed)
                    evidence.setdefault(key, f'{rel}:{line} → {current}{via}')
    for module, targets in runtime.items():
        if module in typed:
            typed[module] -= targets
    return runtime, typed, evidence, unresolved


def judge(nodes, edges):
    cycles = tarjan(nodes, edges)
    if cycles:
        return 'tangled', cycles, []
    if not any(edges.values()):
        return 'independent', [], build_order(nodes, edges)
    return 'ordered', [], build_order(nodes, edges)


def pairs_of(edges):
    return {(a, b) for a in edges for b in edges[a]}


def _structure_score(data):
    """MAUS heuristic. The design table alone cannot establish code independence."""
    if data['mode'] != 'code' or data['verdict'] == 'incomplete':
        return None
    nodes, edges = data['modules'], data['edges']
    if data['verdict'] == 'independent':
        return 10.0
    n = len(nodes)
    density = len(edges) / max(1, n * (n - 1))
    drift = sum(len(items) for items in data['drift'].values())
    mismatch = drift / max(1, len(edges) + len(data['type_only_edges']) + len(data['drift']['table_only']))
    if data['verdict'] == 'ordered':
        return round(9.9 - 1.4 * density - 0.5 * mismatch, 1)
    cyclic = sum(len(group) for group in data['cycles'])
    internal = sum(any(e['from'] in group and e['to'] in group for group in data['cycles']) for e in edges)
    return round(max(0, 7.9 - 3 * cyclic / n - 2 * internal / len(edges) - density - mismatch), 1)


def check(repo, arch, mode, city=False):
    primary, uses, globs, shared = parse_tables(read_text(arch))
    nodes = sorted(primary)
    design = {module: set(used) for module, used in uses.items() if used}
    ownership = Ownership(globs, shared)
    all_files = listed_files(repo)
    files, skipped, ignored, visible, rules = select_sources(repo, all_files, ownership)
    if mode == 'auto':
        mode = 'code' if files else 'design'
    result = {'mode': mode, 'features': primary, 'modules': nodes, 'note': msg('structure.note')}
    if city:
        result['score'] = None
    if mode == 'design':
        result['coverage'] = {'source_files': 0, 'mapped': 0, 'shared': 0, 'unmapped': 0, 'ignored': len(ignored),
                              'skipped_by_default_dirs': skipped}
        verdict, cycles, order = judge(nodes, design)
        result.update(verdict=verdict, cycles=cycles, order=order,
                      edges=[{'from': a, 'to': b} for a, b in sorted(pairs_of(design))])
        return result
    owner, shared_files, ambiguous, empty = assign(files, ownership, nodes)
    resolver = Resolver(repo, visible, files, ignored, rules)
    sizes = {} if city else None
    runtime, typed, evidence, unresolved = code_edges(repo, files, owner, resolver, sizes)
    if city:
        result['files'] = [{'path': rel, 'lines': sizes.get(rel), 'module': owner.get(rel),
                            'shared': rel in shared_files} for rel in files]
    unmapped = [f for f in files if f not in owner and f not in shared_files]
    dirs = Counter(f.split('/', 1)[0] + '/' if '/' in f else './' for f in unmapped)
    top = sorted(dirs.items(), key=lambda item: (-item[1], item[0]))[:3]
    counted = len(files) - len(shared_files)
    ratio = round(len(unmapped) / counted, 3) if counted else 0.0
    verdict, cycles, order = judge(nodes, runtime)
    if verdict != 'tangled' and (unresolved or ambiguous or empty or ratio > UNMAPPED_LIMIT):
        verdict, order = 'incomplete', []
    run_pairs, type_pairs = pairs_of(runtime), pairs_of(typed)
    code_pairs = run_pairs | type_pairs
    declared = pairs_of(design)

    def proof(a, b):
        return evidence.get((a, b, False)) or evidence.get((a, b, True))

    result.update(
        verdict=verdict, cycles=cycles, order=order,
        edges=[{'from': a, 'to': b, 'evidence': proof(a, b)} for a, b in sorted(run_pairs)],
        type_only_edges=[{'from': a, 'to': b, 'evidence': proof(a, b)} for a, b in sorted(type_pairs)],
        drift={'code_only': [{'from': a, 'to': b, 'evidence': proof(a, b)} for a, b in sorted(code_pairs - declared)],
               'table_only': [{'from': a, 'to': b} for a, b in sorted(declared - code_pairs)]},
        unresolved=unresolved[:50], unresolved_count=len(unresolved), ambiguous=ambiguous,
        empty_modules=empty, unmapped=unmapped[:20],
        coverage={'ignored': len(ignored), 'unmapped_limit': UNMAPPED_LIMIT,
                  'top_unmapped_dirs': [{'path': path, 'count': count} for path, count in top],
                  'source_files': len(files), 'mapped': len(owner), 'shared': len(shared_files),
                  'unmapped': len(unmapped), 'unmapped_ratio': ratio, 'skipped_by_default_dirs': skipped},
    )
    if city:
        result['score'] = _structure_score(result)
    return result


def main():
    parser = argparse.ArgumentParser(description='MakeAUsefulSlop structure check (feature/module matrix).')
    parser.add_argument('--city', action='store_true', help='Include file ownership and physical line counts for Studio.')
    parser.add_argument('--repo', default='.')
    parser.add_argument('--arch', default='docs/spec/02-arch.md')
    parser.add_argument('--mode', choices=('auto', 'design', 'code'), default='auto')
    args = parser.parse_args()
    repo = Path(args.repo).resolve()
    arch = repo / args.arch
    try:
        if not arch.is_relative_to(repo) or not regular_file(repo, arch.relative_to(repo)):
            raise TableError([msg('structure.not_found', path=args.arch)])
        result = check(repo, arch, args.mode, args.city)
    except TableError as error:
        print(json.dumps({'verdict': 'table_error', 'errors': error.args[0]}, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
