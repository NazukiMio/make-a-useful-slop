#!/usr/bin/env python3
"""Static axiomatic structure & transitive-token auditor for prompt/skill repositories."""

import argparse
import importlib
import json
import math
import os
import posixpath
import re
import sys
from collections import Counter, deque
from pathlib import Path

_SKILL = Path(__file__).resolve().parent.parent
sys.path += [str(_SKILL / 'guardrails'), str(_SKILL / 'resources/guardrails')]
msg = importlib.import_module('messages').msg


sys.dont_write_bytecode = True

MAX_FILES = 200
MAX_FILE_BYTES = 262_144
SKIP_DIRS = frozenset({
    '.git', 'node_modules', 'dist', 'build', 'artifacts', '__pycache__',
    '.venv', 'venv', 'resources', 'templates', 'tests', 'fixtures',
})
ARCHIVE_PREFIXES = ('docs/archive/', 'docs/audit/', 'docs/research/')
DEFAULT_HUMAN_BASENAME_RE = re.compile(
    r'^(?:readme|start|install|changelog|contributing|license|security|code_of_conduct)(?:[._-].*)?\.md$',
    re.IGNORECASE,
)
DEFAULT_HUMAN_PREFIXES = (
    'docs/guide/',
    'docs/human/',
    'docs/maintainer/',
    'docs/spec/',
    'docs/design/',
)
DEFAULT_HUMAN_EXACT = frozenset({'docs/index.md'})
ROOT_ENTRY_FILES = ('SKILL.md', 'AGENTS.md', 'CLAUDE.md', 'GEMINI.md')
PROMPT_ROOT_DIRS = ('skills', 'prompts', 'agents', '.claude', '.codex', '.gemini')
ASSET_SCAN_DIRS = ('skills', 'prompts', 'agents')
SHARED_STATE_TOKENS = (
    'prefs.json',
    'habits.json',
    '.maus/policy.json',
    'docs/spec/decisions.md',
    'docs/spec/deferred.md',
    'docs/spec/impossible.md',
    'debug-events.json',
)

_FENCE_RE = re.compile(r'```[\s\S]*?```', re.MULTILINE)
_NEG_LINE_RE = re.compile(
    r'(?i)(?:forbidden\s+(?:inputs|context)|must\s+not\s+read|never\s+pass\s+or\s+read|\bskip\s+`?[A-Za-z0-9_./-]+\.md)'
)
_MD_LINK_RE = re.compile(r'\[[^\]]*\]\(([^)#\s]+\.md)(?:#[^)]*)?\)')
_MD_TOKEN_RE = re.compile(r'(?<![A-Za-z0-9_./-])((?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.md)\b')


def _is_cjk(code):
    return (
        0x3000 <= code <= 0x303F
        or 0x3040 <= code <= 0x30FF
        or 0x3400 <= code <= 0x4DBF
        or 0x4E00 <= code <= 0x9FFF
        or 0xAC00 <= code <= 0xD7AF
        or 0xFF00 <= code <= 0xFFEF
    )


def estimate_tokens(text):
    """Offline deterministic CJK+ASCII token estimator matching prompt-check.py."""
    if not text:
        return 0
    total = 0.0
    for ch in text:
        code = ord(ch)
        if code < 128:
            if ch.isalnum():
                total += 0.25
            elif ch.isspace():
                total += 0.25 if ch == '\n' else 0.1
            else:
                total += 0.5
        elif _is_cjk(code):
            total += 1.3
        else:
            total += 1.0
    return math.ceil(total)


def classify_kind(rel_path):
    """Classify a prompt file into entry, procedure, profile, adapter, agent, or prompt."""
    low = rel_path.lower()
    name = posixpath.basename(low)
    parts = set(low.split('/'))
    if 'procedures' in parts:
        return 'procedure'
    if 'profiles' in parts:
        return 'profile'
    if 'adapters' in parts:
        return 'adapter'
    if 'agents' in parts:
        return 'agent'
    if name == 'skill.md' or ('/' not in low and name in ('agents.md', 'claude.md', 'gemini.md')):
        return 'entry'
    return 'prompt'


def _glob_regex(pattern):
    parts = ['^']
    i = 0
    while i < len(pattern):
        if pattern.startswith('**/', i):
            parts.append('(?:.*/)?')
            i += 3
        elif pattern.startswith('**', i):
            parts.append('.*')
            i += 2
        elif pattern[i] == '*':
            parts.append('[^/]*')
            i += 1
        elif pattern[i] == '?':
            parts.append('[^/]')
            i += 1
        else:
            parts.append(re.escape(pattern[i]))
            i += 1
    parts.append('$')
    return re.compile(''.join(parts))


def _valid_ignore_glob(pattern):
    if not pattern or '\x00' in pattern or pattern.startswith(('/', '\\')):
        return False
    norm = pattern.replace('\\', '/')
    return '..' not in norm.split('/')


def load_promptignore_rules(repo_path):
    """Safely load `.maus/promptignore` glob matchers; returns (rules, exists)."""
    maus_dir = repo_path / '.maus'
    if maus_dir.is_symlink() or not maus_dir.is_dir():
        return [], False
    cfg = maus_dir / 'promptignore'
    if cfg.is_symlink() or not cfg.is_file():
        return [], False
    try:
        if cfg.stat().st_size > 65_536:
            return [], True
        lines = cfg.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return [], False
    rules = []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        pattern = line.replace('\\', '/').lstrip('./')
        if not _valid_ignore_glob(pattern):
            continue
        rules.append(_glob_regex(pattern + '**' if pattern.endswith('/') else pattern))
    return rules, True


def is_default_human_doc(rel_path):
    """Return True if repo-relative path is a standard human-reading document."""
    low = rel_path.replace('\\', '/').lstrip('./').lower()
    base = posixpath.basename(low)
    if DEFAULT_HUMAN_BASENAME_RE.match(base):
        return True
    if low in DEFAULT_HUMAN_EXACT:
        return True
    return any(low.startswith(prefix) for prefix in ARCHIVE_PREFIXES + DEFAULT_HUMAN_PREFIXES)


def _is_ignored_rel(rel_path, extra_rules):
    if is_default_human_doc(rel_path):
        return True
    norm = rel_path.replace('\\', '/').lstrip('./')
    return any(rule.match(norm) for rule in extra_rules)


def has_prompt_files(repo):
    """Probe whether a repo holds substantial prompt/skill assets (not just a single CLAUDE.md)."""
    root = Path(repo)
    if not root.is_dir():
        return False
    if (root / 'SKILL.md').is_file() and not (root / 'SKILL.md').is_symlink():
        return True
    budget = root / '.maus' / 'prompt-budget'
    if budget.is_file() and not budget.is_symlink():
        return True
    extra_rules, _ = load_promptignore_rules(root)
    found = []
    for d in ASSET_SCAN_DIRS:
        _walk_md_files(root, root / d, found)
    scripts_dir = root / 'scripts'
    if scripts_dir.is_dir() and not scripts_dir.is_symlink():
        try:
            for sub in sorted(scripts_dir.iterdir()):
                if not sub.is_symlink() and sub.is_dir() and (sub / 'agents').is_dir():
                    _walk_md_files(root, sub / 'agents', found)
        except OSError:
            pass
    kept = [rel for rel in dict.fromkeys(found) if not _is_ignored_rel(rel, extra_rules)]
    if any(posixpath.basename(rel).lower() == 'skill.md' for rel in kept):
        return True
    return len(kept) >= 2


def _is_human_only(text):
    head = '\n'.join(text.splitlines()[:3])
    return '<!-- HUMAN-ONLY' in head


def _walk_md_files(repo_path, start_dir, found):
    if start_dir.is_symlink() or not start_dir.is_dir():
        return
    for cur_root, dirs, files in os.walk(start_dir, followlinks=False):
        cur_path = Path(cur_root)
        rel_dir = cur_path.relative_to(repo_path).as_posix()
        dirs[:] = sorted(
            d for d in dirs
            if d not in SKIP_DIRS and not (cur_path / d).is_symlink()
            and not any((rel_dir + '/' + d + '/').startswith(p) for p in ARCHIVE_PREFIXES + DEFAULT_HUMAN_PREFIXES)
        )
        for fname in sorted(files):
            if not fname.lower().endswith('.md'):
                continue
            fpath = cur_path / fname
            if fpath.is_symlink() or not fpath.is_file():
                continue
            rel = fpath.relative_to(repo_path).as_posix()
            if any(rel.startswith(p) for p in ARCHIVE_PREFIXES):
                continue
            found.append(rel)
            if len(found) >= MAX_FILES:
                return


def discover_prompt_files(repo, roots=None):
    """Discover Markdown prompt/skill/agent files under a repository safely."""
    repo_path = Path(repo).expanduser().resolve()
    found = []
    if roots:
        for r in roots:
            cand = repo_path / str(r).strip()
            if cand.is_symlink():
                continue
            if cand.is_file() and cand.suffix.lower() == '.md':
                found.append(cand.relative_to(repo_path).as_posix())
            elif cand.is_dir():
                _walk_md_files(repo_path, cand, found)
            if len(found) >= MAX_FILES:
                break
    else:
        for name in ROOT_ENTRY_FILES:
            cand = repo_path / name
            if not cand.is_symlink() and cand.is_file():
                found.append(name)
        for d in PROMPT_ROOT_DIRS:
            _walk_md_files(repo_path, repo_path / d, found)
            if len(found) >= MAX_FILES:
                break
        scripts_dir = repo_path / 'scripts'
        if len(found) < MAX_FILES and scripts_dir.is_dir() and not scripts_dir.is_symlink():
            for sub in sorted(scripts_dir.iterdir()):
                if not sub.is_symlink() and sub.is_dir() and (sub / 'agents').is_dir():
                    _walk_md_files(repo_path, sub / 'agents', found)
                    if len(found) >= MAX_FILES:
                        break
    return sorted(dict.fromkeys(found))[:MAX_FILES]


def _skill_root_of(rel_path, entry_set):
    cur = posixpath.dirname(rel_path)
    while cur:
        cand = posixpath.join(cur, 'SKILL.md')
        if cand in entry_set:
            return cur
        parent = posixpath.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return ''


def _resolve_target(candidate, src_rel, known_set, skill_root, by_base):
    raw = candidate.strip().replace('\\', '/').lstrip('./')
    if not raw or raw.startswith(('http://', 'https://', '/')):
        return None
    src_dir = posixpath.dirname(src_rel)
    probes = [
        posixpath.normpath(posixpath.join(src_dir, raw)) if src_dir else raw,
    ]
    if skill_root:
        probes.append(posixpath.normpath(posixpath.join(skill_root, raw)))
    probes.append(posixpath.normpath(raw))
    for p in probes:
        if p in known_set and p != src_rel:
            return p
    if '/' not in raw:
        cands = [p for p in by_base.get(raw.lower(), ()) if p != src_rel]
        if skill_root:
            scoped = [p for p in cands if p.startswith(skill_root + '/')]
            if len(scoped) == 1:
                return scoped[0]
        if len(cands) == 1:
            return cands[0]
    return None


def extract_references(rel_path, text, known_set, by_base):
    """Extract referenced known Markdown paths outside fenced code blocks and negative exclusions."""
    cleaned = _FENCE_RE.sub('\n', text)
    active_lines = [ln for ln in cleaned.splitlines() if not _NEG_LINE_RE.search(ln)]
    filtered = '\n'.join(active_lines)
    skill_root = _skill_root_of(rel_path, known_set)
    seen = set()
    ordered = []
    for regex in (_MD_LINK_RE, _MD_TOKEN_RE):
        for match in regex.finditer(filtered):
            resolved = _resolve_target(match.group(1), rel_path, known_set, skill_root, by_base)
            if resolved and resolved not in seen:
                seen.add(resolved)
                ordered.append(resolved)
    return ordered


_DO_RE = re.compile(r'\b(?:must|always|required?)\b|必须|一定要|务必|始终|总是', re.IGNORECASE)
_DONT_RE = re.compile(r"\b(?:never|must not|do not|don't|cannot|forbidden)\b|不要|不得|不能|禁止|严禁|绝不|不许", re.IGNORECASE)
_WORD_RE = re.compile(r'[a-z0-9_./-]*[a-z0-9]|[\u3400-\u9fff]')
_FILLER = frozenset(re.findall(r"[a-z']+|[\u3400-\u9fff]", """a an and any are as at be by do for from if in into
is it its must never no not of on only or so than that the then this to when with you your always don't
的了和或在是不要必须就也都时"""))
_MIN_RULE_WORDS = 7


def _rules(texts):
    """Every sentence outside code blocks: where it stands, its words in order, and its content words."""
    out = []
    for rel, text in texts.items():
        text = _FENCE_RE.sub(lambda m: '\n' * m.group(0).count('\n'), text)
        for number, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith(('#', '|')) or line == '---':
                continue
            for part in re.split(r'(?<=[.;!?])\s+|[。；！？]', line):
                words = _WORD_RE.findall(part.lower())
                if len(words) >= _MIN_RULE_WORDS:
                    out.append({'at': f'{rel}:{number}', 'text': part.strip(' -*>')[:160], 'words': words, 'key': set(words) - _FILLER})
    return out


def find_repeats_and_clashes(texts):
    """Pairs worth reading: nearly the same sentence twice, and a do next to a don't about the same thing. Neither is proof."""
    rules = _rules(texts)
    by_word = {}
    for i, rule in enumerate(rules):
        for word in rule['key']:
            by_word.setdefault(word, []).append(i)
    shared = Counter()
    for hits in by_word.values():
        # A word in every other sentence says nothing about two of them being the same rule.
        if len(hits) <= 40:
            shared.update((a, b) for n, a in enumerate(hits) for b in hits[n + 1:])
    repeats, clashes = [], []
    for a, b in shared:
        one, two = rules[a], rules[b]
        files = [x['at'].rsplit(':', 1)[0] for x in (one, two)]
        # Copies for different clients are never loaded together.
        if one['at'] == two['at'] or (files[0] != files[1] and (
                posixpath.basename(files[0]) == posixpath.basename(files[1])
                or all(classify_kind(f) == 'adapter' for f in files))):
            continue
        both = one['key'] & two['key']
        alike = len(both) / len(one['key'] | two['key'])
        pair = {'a': one['at'], 'b': two['at'], 'text': [one['text'], two['text']], 'alike': round(alike, 2)}
        opposite = [bool(_DONT_RE.search(x['text'])) for x in (one, two)]
        if alike >= 0.75 and opposite[0] == opposite[1]:
            repeats.append(pair)
        elif opposite[0] != opposite[1] and len(both) >= 3 and len(both) / min(len(one['key']), len(two['key'])) >= 0.5 \
                and _DO_RE.search((two if opposite[0] else one)['text']):
            clashes.append(pair)
    order = lambda pairs: sorted(pairs, key=lambda p: (-p['alike'], p['a'], p['b']))[:20]
    return order(repeats), order(clashes)


def find_missing(repo_path, texts):
    """Named files that are not there, judged only inside folders the skill itself has."""
    out = []
    entries = {posixpath.dirname(rel) for rel in texts if posixpath.basename(rel).lower() == 'skill.md'}
    for rel, text in texts.items():
        root = _skill_root_of(rel, set(texts))
        if root not in entries:
            continue
        for number, line in enumerate(_FENCE_RE.sub(lambda m: '\n' * m.group(0).count('\n'), text).splitlines(), 1):
            for name in _MD_TOKEN_RE.findall(line):
                folder = name.split('/')[0]
                if '/' in name and folder not in ('.', '..') and (repo_path / root / folder).is_dir() \
                        and not (repo_path / root / name).is_file() and not (repo_path / name).is_file():
                    out.append({'at': f'{rel}:{number}', 'name': name})
    return out[:20]


def _tarjan_scc(nodes, adj):
    index_counter = [0]
    indices = {}
    lowlink = {}
    stack = []
    on_stack = set()
    sccs = []

    def strongconnect(v):
        indices[v] = index_counter[0]
        lowlink[v] = index_counter[0]
        index_counter[0] += 1
        stack.append(v)
        on_stack.add(v)
        for w in adj.get(v, ()):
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
            if len(comp) >= 2:
                sccs.append(sorted(comp))

    sys_limit = sys.getrecursionlimit()
    if len(nodes) + 64 > sys_limit:
        sys.setrecursionlimit(len(nodes) + 64)
    for node in nodes:
        if node not in indices:
            strongconnect(node)
    return sorted(sccs)


def _transitive_closure(start, adj, tokens_by_node):
    visited = {start}
    queue = deque([(start, 0)])
    max_depth = 0
    while queue:
        cur, depth = queue.popleft()
        max_depth = max(max_depth, depth)
        for nxt in adj.get(cur, ()):
            if nxt not in visited:
                visited.add(nxt)
                queue.append((nxt, depth + 1))
    eff_tokens = sum(tokens_by_node.get(n, 0) for n in visited)
    return eff_tokens, len(visited) - 1, max_depth


def analyze_repo(repo, roots=None):
    """Run static prompt/skill axiomatic structure audit on a repository."""
    repo_path = Path(repo).expanduser().resolve()
    extra_rules, promptignore_exists = load_promptignore_rules(repo_path)
    raw_files = discover_prompt_files(repo_path, roots=roots)
    texts = {}
    ignored_count = 0
    for rel in raw_files:
        if _is_ignored_rel(rel, extra_rules):
            ignored_count += 1
            continue
        fpath = repo_path / rel
        try:
            if fpath.stat().st_size > MAX_FILE_BYTES:
                continue
            content = fpath.read_text(encoding='utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        if _is_human_only(content):
            ignored_count += 1
            continue
        texts[rel] = content

    nodes = sorted(texts)
    if not nodes:
        return {
            'verdict': 'empty',
            'score': None,
            'file_count': 0,
            'edge_count': 0,
            'total_tokens': 0,
            'max_effective_tokens': 0,
            'ignored_count': ignored_count,
            'promptignore_exists': promptignore_exists,
            'cycles': [],
            'missing': [],
            'repeats': [],
            'clashes': [],
            'always_loaded': [],
            'orphans': [],
            'fanout_overload': [],
            'shared_state_coupling': {},
            'edges': [],
            'nodes': [],
            'methodology_note': msg('prompt.method'),
        }

    known_set = set(nodes)
    by_base = {}
    for rel in nodes:
        by_base.setdefault(posixpath.basename(rel).lower(), []).append(rel)

    tokens_by_node = {}
    adj = {}
    in_deg = Counter()
    shared_refs = {}
    edges = []

    for rel in nodes:
        txt = texts[rel]
        tokens_by_node[rel] = estimate_tokens(txt)
        refs = extract_references(rel, txt, known_set, by_base)
        adj[rel] = refs
        for tgt in refs:
            in_deg[tgt] += 1
            edges.append({'from': rel, 'to': tgt})
        st_hits = [tok for tok in SHARED_STATE_TOKENS if tok in txt]
        for tok in st_hits:
            shared_refs.setdefault(tok, []).append(rel)

    cycles = _tarjan_scc(nodes, adj)
    node_rows = []
    orphans = []
    fanout_overload = []

    for rel in nodes:
        kind = classify_kind(rel)
        out_d = len(adj[rel])
        in_d = in_deg[rel]
        eff_tok, reach_cnt, depth = _transitive_closure(rel, adj, tokens_by_node)
        shared_here = [tok for tok, files in shared_refs.items() if rel in files]
        if kind not in ('entry', 'adapter', 'agent') and in_d == 0:
            orphans.append(rel)
        limit = 20 if kind == 'entry' else 8
        if out_d > limit:
            fanout_overload.append({'path': rel, 'out_degree': out_d, 'limit': limit})
        node_rows.append({
            'path': rel,
            'kind': kind,
            'tokens': tokens_by_node[rel],
            'effective_tokens': eff_tok,
            'reachable_count': reach_cnt,
            'max_depth': depth,
            'in_degree': in_d,
            'out_degree': out_d,
            'shared_state': shared_here,
        })

    node_rows.sort(key=lambda r: (-r['effective_tokens'], -r['tokens'], r['path']))
    entry_max = max((r['effective_tokens'] for r in node_rows if r['kind'] == 'entry'), default=0)
    max_eff = max((r['effective_tokens'] for r in node_rows), default=0)
    max_proc = max((r['tokens'] for r in node_rows if r['kind'] == 'procedure'), default=0)

    if cycles:
        verdict = 'tangled'
    elif entry_max > 22_000 or max_proc > 3_000:
        verdict = 'bloated'
    elif edges:
        verdict = 'ordered'
    else:
        verdict = 'independent'

    score = 10.0
    score -= min(6.0, 3.0 * len(cycles))
    score -= min(2.0, 0.5 * len(orphans))
    score -= min(2.0, 0.5 * len(fanout_overload))
    if entry_max > 18_000:
        score -= min(2.0, (entry_max - 18_000) / 4_000)
    score = round(max(0.0, min(10.0, score)), 1)

    repeats, clashes = find_repeats_and_clashes(texts)
    shared_coupling = {tok: files for tok, files in sorted(shared_refs.items()) if len(files) >= 2}
    return {
        'verdict': verdict,
        'score': score,
        'file_count': len(nodes),
        'edge_count': len(edges),
        'total_tokens': sum(tokens_by_node.values()),
        'max_effective_tokens': max_eff,
        'ignored_count': ignored_count,
        'promptignore_exists': promptignore_exists,
        'cycles': cycles,
        'missing': find_missing(repo_path, texts),
        'repeats': repeats,
        'clashes': clashes,
        'always_loaded': [{'path': n['path'], 'tokens': n['tokens']} for n in node_rows if n['kind'] == 'entry'],
        'orphans': orphans,
        'fanout_overload': fanout_overload,
        'shared_state_coupling': shared_coupling,
        'edges': edges,
        'nodes': node_rows,
        'methodology_note': msg('prompt.method'),
    }


def compare_runs(won, runs, won_without, runs_without, fired=True):
    """What the rules did to the pass rate: useful, harmful, same, unsure or untested. Two-sided exact test, so luck is not a result."""
    if not fired or not runs or not runs_without:
        return 'untested'
    total, passed = runs + runs_without, won + won_without
    chance = [math.comb(runs, x) * math.comb(runs_without, passed - x) / math.comb(total, passed) if 0 <= passed - x <= runs_without else 0.0
              for x in range(min(runs, passed) + 1)]
    # 3 of 3 against 0 of 3 is exactly 0.1: the smallest experiment that can show anything.
    if sum(p for p in chance if p <= chance[won] * (1 + 1e-9)) <= 0.1 + 1e-9:
        return 'useful' if won / runs > won_without / runs_without else 'harmful'
    return 'same' if min(runs, runs_without) >= 3 and won / runs == won_without / runs_without else 'unsure'


def format_markdown(result):
    """Format a compact Markdown report from analyze_repo() output."""
    if not result or result.get('verdict') == 'empty':
        return '# Prompt Structure Audit\n\nNo prompt/skill Markdown files discovered.'
    lines = [
        '# Prompt & Skill Axiomatic Structure Audit (Beta)',
        '',
        f"- **Shape**: `{result['verdict']}`",
        (f"- **Files**: `{result['file_count']}` (ignored `{result.get('ignored_count', 0)}`) | "
         f"**Edges**: `{result['edge_count']}` | "
         f"**Total T(v)**: `{result['total_tokens']}` | **Max T_eff(v)**: `{result['max_effective_tokens']}`"),
        f"- **Note**: {result['methodology_note']}",
        '',
    ]
    if result['always_loaded']:
        lines += ['## Loaded First', *(f"- `{e['path']}` about {e['tokens']} tokens" for e in result['always_loaded']), '']
    if result['missing']:
        lines += ['## Named Files That Do Not Exist', *(f"- `{m['at']}` names `{m['name']}`" for m in result['missing']), '']
    for key, title in (('clashes', 'Do vs. Do Not (read both, may be fine)'), ('repeats', 'Same Rule Twice (read both, may be fine)')):
        if result[key]:
            lines.append(f'## {title}')
            for p in result[key]:
                lines += [f"- `{p['a']}`: {p['text'][0]}", f"  `{p['b']}`: {p['text'][1]}"]
            lines.append('')
    if result['cycles']:
        lines.append('## Circular Jumps (SCC)')
        for cyc in result['cycles']:
            lines.append(f"- {' <-> '.join(cyc)}")
        lines.append('')
    if result['orphans']:
        lines.append('## Unreferenced Nodes (in_degree = 0)')
        for item in result['orphans']:
            lines.append(f'- `{item}`')
        lines.append('')
    if result['fanout_overload']:
        lines.append('## Fan-out Overload')
        for item in result['fanout_overload']:
            lines.append(f"- `{item['path']}` (`out={item['out_degree']}` > `{item['limit']}`)")
        lines.append('')
    lines.extend(['## Top Nodes by Transitive Tokens', '', '| File | Kind | T(v) | T_eff(v) | In | Out |', '| :--- | :--- | ---: | ---: | ---: | ---: |'])
    for row in result['nodes'][:20]:
        lines.append(
            f"| `{row['path']}` | {row['kind']} | {row['tokens']} | {row['effective_tokens']} | "
            f"{row['in_degree']} | {row['out_degree']} |"
        )
    return '\n'.join(lines) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description='Axiomatic structure & transitive-token check for prompt/skill repos.')
    parser.add_argument('--repo', default='.')
    parser.add_argument('--roots', nargs='*', default=None)
    parser.add_argument('--markdown', action='store_true')
    args = parser.parse_args(argv)
    result = analyze_repo(args.repo, roots=args.roots)
    if args.markdown:
        print(format_markdown(result))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
