import hashlib
import json
import os
import re
import shlex
import tempfile
import time
from pathlib import Path

import commit_guard

DEFERRED = 'docs/spec/deferred.md'
CONFIG_FILES = {'.gitleaks.toml', 'ruff.toml', '.ruff.toml', 'mypy.ini'}
CONFIG_DIRS = ('.guardrails', '.github/workflows')
CONFIG_PATTERN = re.compile(r'^(?:\.golangci\.[^/]+|eslint\.config\.[^/]+|\.eslintrc(?:\.[^/]+)?)$')
GRANT_TTL = 86400
STOP = r'[^，,。.;；！!？?\n]'
OK = r'(?:允许|可以|同意|授权|批准)'
EN_OK = r'\b(?:allow|approve|ok to|go ahead and|you may|you can)\b'
GRANT_PATTERNS = {
    'deferred': [rf'{OK}{STOP}{{0,12}}?(?:读|看|打开|回顾|翻){STOP}{{0,12}}?(?:deferred|冷存|搁置)',
                 rf'{EN_OK}{STOP}{{0,30}}?\b(?:read|open|review)\b{STOP}{{0,30}}?deferred'],
    'config': [(rf'{OK}{STOP}{{0,12}}?(?:改|修改|调整|动|编辑|增减|退订|加订){STOP}{{0,12}}?'
               r'(?:门禁|护栏|guardrail|套餐|检查配置|lint\s*配置)'),
               (rf'{EN_OK}{STOP}{{0,30}}?\b(?:edit|change|modify|update)\b{STOP}{{0,30}}?'
               r'(?:guardrail|gate config|lint config|maus (?:package|modules|profile)|gate modules)')],
    'reseal': [rf'{OK}{STOP}{{0,12}}?(?:重新封存|重新锁定|reseal)', rf'{EN_OK}{STOP}{{0,30}}?\b(?:reseal|re-seal)'],
    'uninstall': [rf'{OK}{STOP}{{0,12}}?(?:(?:卸载|移除){STOP}{{0,6}}?(?:门禁|护栏|guardrail|MAUS)|撤销接入)',
                  rf'{EN_OK}{STOP}{{0,30}}?\buninstall\b{STOP}{{0,12}}?(?:gate|guardrail|MAUS)'],
}
NEGATION = re.compile(r"不|别|没|勿|禁止|n[\'’]t\b|\bnot\b|\bnever\b|\bcannot\b|\bdont\b|\bno\b", re.IGNORECASE)
REVOKE = re.compile(rf'(?:收回|撤销|取消|撤回){STOP}{{0,6}}?(?:授权|放行)|\brevoke\b', re.IGNORECASE)
INJECTED = re.compile(r'<(task-notification|system-reminder)\b.*?</\1>', re.DOTALL)
CLAUSE_END = re.compile(r'[，,。.;；！!？?\n]')
GRANT_HINT = {'deferred': '允许读搁置的想法', 'config': '允许改门禁配置', 'reseal': '允许重新锁定门禁', 'uninstall': '允许卸载门禁'}
READ_DEFERRED = 'MakeAUsefulSlop：{rel} 是搁置的计划外想法，用户确认后再读。'
EDIT_CONFIG = 'MakeAUsefulSlop：{rel} 属于门禁或检查配置（含套餐模块），改动要人类确认。'
NO_DIALOG = '当前客户端无法弹窗确认：把原因告诉用户，等用户在对话里明确说「{hint}」后再试（只在本次会话有效）。'
SEGMENT = re.compile(r'\|\||&&|(?<!>)\||[;\n]')
REDIRECT = re.compile(r'(?<!>)>>?\|?\s*([^\s;|&<>]+)')
APPEND = re.compile(r'(?<![\d>])>>\s*([^\s;|&<>]+)')
PATCH_HEADER = re.compile(r'^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)$', re.MULTILINE)


def grants_from_prompt(text):
    if not isinstance(text, str):
        return set()
    text = INJECTED.sub(' ', text)
    found = set()
    for scope, patterns in GRANT_PATTERNS.items():
        for pattern in patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                start = max((m.end() for m in CLAUSE_END.finditer(text, 0, match.start())), default=0)
                if not NEGATION.search(text[start:match.end()]):
                    found.add(scope)
    return found


def grant_path(data_dir, session, repo):
    if not (isinstance(data_dir, str) and data_dir and isinstance(session, str) and session and repo):
        return None
    key = hashlib.sha256(json.dumps([session, str(repo)]).encode('utf-8')).hexdigest()
    return Path(data_dir) / 'grants' / key


def load_grants(data_dir, session, repo):
    path = grant_path(data_dir, session, repo)
    try:
        data = json.loads(path.read_text(encoding='utf-8')) if path else {}
    except (OSError, ValueError):
        return set()
    if not isinstance(data, dict) or time.time() - float(data.get('at', 0)) > GRANT_TTL:
        return set()
    return {scope for scope in data.get('scopes', []) if scope in GRANT_PATTERNS}


def record_grants(data_dir, session, repo, prompt):
    path = grant_path(data_dir, session, repo)
    if path is None or not isinstance(prompt, str):
        return set()
    if REVOKE.search(INJECTED.sub(' ', prompt)):
        path.unlink(missing_ok=True)
        return set()
    new = grants_from_prompt(prompt)
    if not new:
        return set()
    scopes = sorted(load_grants(data_dir, session, repo) | new)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as pending:
            json.dump({'scopes': scopes, 'at': time.time()}, pending)
        os.replace(pending.name, path)
    except OSError:
        return set()
    return new


def guarded_config(rel):
    folded = rel.casefold()
    return (folded in CONFIG_FILES or CONFIG_PATTERN.match(folded) is not None
            or any(folded == d or folded.startswith(d + '/') for d in CONFIG_DIRS))


def repo_rel(repo, raw, cwd):
    if not isinstance(raw, str) or not raw or repo is None:
        return None
    raw = raw.strip('\'"')
    try:
        typed = Path(os.path.normpath(Path(raw) if Path(raw).is_absolute() else Path(cwd or repo) / raw))
        candidates = [typed, typed.resolve()]
    except (OSError, RuntimeError, ValueError):
        return None
    found = []
    for path in candidates:
        for base in (repo, repo.resolve()):
            try:
                rel = path.relative_to(base).as_posix()
            except ValueError:
                continue
            if rel not in found:
                found.append(rel)
    return found or None


def file_decision(kind, rels, grants, config_active=True):
    for rel in rels:
        if kind == 'read' and rel.casefold() == DEFERRED and 'deferred' not in grants:
            return 'ask', READ_DEFERRED.format(rel=rel), 'deferred'
        if kind == 'write' and config_active and guarded_config(rel) and 'config' not in grants:
            return 'ask', EDIT_CONFIG.format(rel=rel), 'config'
    return None


def split_words(segment):
    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return segment.split()


def command_index(words):
    index = 0
    while index < len(words) and (re.match(r'^\w+=', words[index]) or words[index] in ('sudo', 'command', 'env')):
        index += 1
    return index


def operands(words):
    return [w for w in words if not w.startswith('-') and not re.match(r'^\d*>', w) and w not in ('>', '>>', '>|')]


def written_paths(segment, words):
    found = [m.group(1) for m in REDIRECT.finditer(segment) if not m.group(1).startswith('&')]
    start = command_index(words)
    if start >= len(words):
        return found
    name, rest = Path(words[start]).name, words[start + 1:]
    args = operands(rest)
    in_place = name in ('sed', 'perl') and any(re.match(r'^-[a-zA-Z]*i', w) or w.startswith('--in-place') for w in rest)
    if in_place or name == 'tee':
        found += args
    elif name in ('cp', 'install', 'ln') and args:
        found.append(args[-1])
    elif name in ('mv', 'rm', 'truncate', 'unlink', 'rmdir'):
        found += args
    elif name == 'git' and rest[:1] and rest[0] in ('checkout', 'restore', 'rm', 'mv'):
        found += args[1:]
    elif name == 'apply_patch':
        found += PATCH_HEADER.findall(segment)
    return found


def shell_decision(command, grants, aliases=None, *, repo=None, cwd=None, config_active=True):
    if not isinstance(command, str) or not command.strip():
        return None
    reason = commit_guard.is_blocked_git_commit(command, known_aliases=aliases or {})
    if reason:
        return 'deny', reason, None
    reason = commit_guard.confirm_request(command)
    if reason:
        scope = 'uninstall' if reason == commit_guard.UNINSTALL else 'reseal'
        return None if scope in grants else ('ask', reason, scope)

    def rels(token):
        if repo is not None:
            return repo_rel(repo, token, cwd) or []
        cleaned = os.path.normpath(token.strip('\'"')).replace('\\', '/')
        return [] if cleaned == '.' else [cleaned]

    patch_targets = PATCH_HEADER.findall(command) if 'apply_patch' in command else []
    for segment in [*SEGMENT.split(command), *(['apply_patch'] if patch_targets else [])]:
        words = split_words(segment)
        if 'deferred' not in grants and 'deferred.md' in segment.casefold():
            appended = {m.group(1) for m in APPEND.finditer(segment)}
            for word in words:
                if word not in appended and any(r.casefold() == DEFERRED for r in rels(word)):
                    return 'ask', READ_DEFERRED.format(rel=DEFERRED), 'deferred'
        if config_active and 'config' not in grants:
            targets = patch_targets if segment == 'apply_patch' else written_paths(segment, words)
            for target in targets:
                hit = next((r for r in rels(target) if guarded_config(r)), None)
                if hit:
                    return 'ask', EDIT_CONFIG.format(rel=hit), 'config'
    return None


def without_dialog(decision):
    if decision is None or decision[0] != 'ask':
        return decision
    _, reason, scope = decision
    return 'deny', f'{reason} {NO_DIALOG.format(hint=GRANT_HINT.get(scope, "允许这一步"))}', scope


def patch_paths(command):
    if not isinstance(command, str):
        return []
    return [p.strip() for p in PATCH_HEADER.findall(command)]
