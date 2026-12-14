import fnmatch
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
CONFIG_FILES = {'.gitleaks.toml', '.gitattributes', 'ruff.toml', '.ruff.toml', 'mypy.ini'}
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
    'secret': [(rf'{OK}{STOP}{{0,12}}?(?:读|看|打开|查看){STOP}{{0,12}}?'
                r'(?:(?<![A-Za-z0-9_.-])\.env(?!\.(?:example|sample|template|dist)|[\w-])|env\s*文件(?!的?格式)|环境变量文件|密钥文件|私钥文件|密钥的值)'),
               (rf'{EN_OK}{STOP}{{0,30}}?\b(?:read|open|view|see|look at)\b{STOP}{{0,30}}?'
                r'(?:(?<![A-Za-z0-9_.-])\.env(?!\.(?:example|sample|template|dist)|[\w-])|env files?|secrets? files?|private keys?)')],
}
NEGATION = re.compile(r"不|别|没|勿|禁止|n[\'’]t\b|\bnot\b|\bnever\b|\bcannot\b|\bdont\b|\bno\b", re.IGNORECASE)
REVOKE = re.compile(rf'(?:收回|撤销|取消|撤回){STOP}{{0,6}}?(?:授权|放行)|\brevoke\b', re.IGNORECASE)
INJECTED = re.compile(r'<(task-notification|system-reminder)\b.*?</\1>', re.DOTALL)
CLAUSE_END = re.compile(r'[，,。.;；！!？?\n]')
GRANT_HINT = {'deferred': '允许读搁置的想法', 'config': '允许改门禁配置', 'reseal': '允许重新锁定门禁', 'uninstall': '允许卸载门禁',
              'secret': '允许读 .env'}
READ_DEFERRED = 'MakeAUsefulSlop：{rel} 是搁置的计划外想法，用户确认后再读。'
EDIT_CONFIG = 'MakeAUsefulSlop：{rel} 属于门禁或检查配置（含套餐模块），改动要人类确认。'
READ_SECRET = ('MakeAUsefulSlop：{rel} 可能含密钥，读到的内容会进入对话。只想知道有哪些变量，用 `cut -s -d= -f1 {rel}` '
               '或看 `.env.example`；确实要看值，先说明原因并等用户确认。')
SAFE_ENV = ('example', 'sample', 'template', 'dist')
KEY_NAME = re.compile(r'^(?:id_(?:rsa|dsa|ecdsa|ed25519)(?:_sk)?|.+\.(?:pem|key|p12|pfx))$', re.IGNORECASE)
NO_READ = {'ls', 'test', '[', 'stat', 'wc', 'touch', 'chmod', 'chown', 'mkdir', 'rm', 'rmdir', 'mv', 'echo', 'printf',
           'cd', 'ssh', 'ssh-add', 'ssh-keygen'}
SSH_PUBLIC = {'config', 'known_hosts', 'known_hosts.old', 'authorized_keys'}
GIT_NO_READ = {'check-ignore', 'ls-files', 'add', 'rm', 'mv', 'status'}
GREP_NAMES = {'grep', 'egrep', 'fgrep', 'rg', 'ag'}
SECRET_SAMPLES = ('.env', '.env.local', '.env.production', 'prod.env', 'id_rsa', 'id_ed25519', 'server.key',
                  'server.pem')
GLOB = re.compile(r'[*?\[]')
BRACE = re.compile(r'\{([^{}]*,[^{}]*)\}')
XARGS_OPTS = {'-n', '-I', '-P', '-L', '-a', '-d', '-E', '-s', '--max-args', '--replace', '--arg-file', '--delimiter'}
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
    try:
        fresh = isinstance(data, dict) and time.time() - float(data.get('at', 0)) <= GRANT_TTL
        scopes = data.get('scopes') if fresh else []
        return {scope for scope in scopes if isinstance(scope, str) and scope in GRANT_PATTERNS}
    except (TypeError, ValueError, OverflowError):
        return set()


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
    if folded == '.maus/preferences.json':
        return False
    if folded == '.git/hooks/pre-commit' or folded == '.maus' or folded.startswith('.maus/'):
        return True
    base = Path(folded).name
    if (not folded.startswith('node_modules/') and '/node_modules/' not in folded
            and (base == 'tsconfig.json' or CONFIG_PATTERN.match(base) is not None)):
        return True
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


def secret_name(name):
    name = name.lower()
    if name == '.env' or name.startswith('.env.') or name.endswith('.env'):
        return not any(marker in name for marker in SAFE_ENV)
    return bool(KEY_NAME.match(name)) and not name.endswith('.pub')


def secret_path(raw):
    if not isinstance(raw, str) or not raw:
        return False
    brace = BRACE.search(raw)
    if brace:
        return any(secret_path(raw[:brace.start()] + option + raw[brace.end():]) for option in brace.group(1).split(','))
    cleaned = raw.strip('\'"()`&;').replace('\\', '/')
    parts = [part for part in cleaned.split('/') if part]
    if not parts:
        return False
    name = parts[-1]
    if name == '.ssh':
        return True
    if any(part == '.ssh' or (GLOB.search(part) and fnmatch.fnmatch('.ssh', part)) for part in parts[:-1]):
        return name.lower() not in SSH_PUBLIC and not name.lower().endswith('.pub')
    if GLOB.search(name):
        literal = GLOB.sub('', name)
        return len(literal) >= 2 and any(fnmatch.fnmatch(sample, name) for sample in SECRET_SAMPLES)
    return secret_name(name)


def simple_commands(command):
    words, current, pending, inputs = [], [], None, []
    for token in commit_guard.tokenize(command):
        if commit_guard.is_control(token):
            words.append(current)
            current, pending = [], None
        elif token and set(token) <= commit_guard.REDIRECT:
            pending = token
        elif pending is not None:
            if '<' in pending:
                inputs.append(['cat', token])
            pending = None
        elif not re.fullmatch(r'\d+', token) or current:
            current.append(token)
    words.append(current)
    return [w for w in words + inputs if w]


def read_operands(words):
    start = command_index(words)
    if start >= len(words):
        return []
    name, rest = Path(words[start]).name, words[start + 1:]
    if name in NO_READ or (name == 'git' and rest[:1] and rest[0] in GIT_NO_READ):
        return []
    rest = [w for i, w in enumerate(rest) if not w.startswith('--env-file') and (i == 0 or rest[i - 1] != '--env-file')]
    if name == 'cut':
        files = [w for w in rest if not w.startswith('-') and w not in ('=', '1')]
        options = ' '.join(w for w in rest if w not in files).replace('-d =', '-d=').replace('-f 1', '-f1')
        return [] if sorted(options.split()) == ['-d=', '-f1', '-s'] else files
    if name == 'find':
        names = [rest[i + 1] for i, w in enumerate(rest[:-1]) if w in ('-name', '-iname', '-path', '-ipath')]
        execs = any(w in ('-exec', '-execdir', '-ok', '-okdir') for w in rest)
        return names if execs else []
    if name in GREP_NAMES:
        globs = [w.split('=', 1)[1] for w in rest if w.startswith(('--include=', '--glob='))]
        globs += [rest[i + 1] for i, w in enumerate(rest[:-1]) if w in ('-g', '--glob', '--include')]
        flags = ''.join(w.lstrip('-') for w in rest if w.startswith('-') and not w.startswith('--'))
        quiet = bool(flags) and bool(set(flags) & set('qclL')) and set(flags) <= set('qclLiwxEF')
        operands = [w for w in rest if not w.startswith('-') and w not in globs]
        explicit = any(w in ('-e', '-f') or w.startswith(('--regexp', '--file')) for w in rest)
        files = operands if explicit else operands[1:]
        return [] if quiet and not globs else files + globs
    operands = [w for w in rest if not w.startswith('-') or '=' in w]
    return operands[:-1] if name in ('cp', 'install', 'ln') else operands


def secret_read(command, depth=0):
    if depth < 3:
        for match in re.finditer(r'\$\(([^()]*)\)|`([^`]*)`', command):
            hit = secret_read(match.group(1) or match.group(2) or '', depth + 1)
            if hit:
                return hit
    commands = simple_commands(command)
    for words in commands:
        hit = next((word for word in read_operands(words) if secret_path(word.split('=', 1)[-1])), None)
        if hit:
            return hit.split('=', 1)[-1].strip('\'"')
    if any(xargs_reads(words) for words in commands):
        return next((word.strip('\'"') for words in commands for word in words if secret_path(word)), None)
    return None


def xargs_reads(words):
    start = command_index(words)
    if start >= len(words) or Path(words[start]).name != 'xargs':
        return False
    rest = words[start + 1:]
    for i, word in enumerate(rest):
        if not word.startswith('-') and (i == 0 or rest[i - 1] not in XARGS_OPTS):
            return Path(word).name not in NO_READ
    return True


def file_decision(kind, rels, grants, config_active=True, raws=()):
    if kind == 'read' and 'secret' not in grants:
        hit = next((p for p in [*rels, *raws] if secret_path(p)), None)
        if hit:
            return 'ask', READ_SECRET.format(rel=hit), 'secret'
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


def shell_writes(command):
    if not isinstance(command, str):
        return []
    targets = PATCH_HEADER.findall(command) if 'apply_patch' in command else []
    for segment in SEGMENT.split(command):
        targets += written_paths(segment, split_words(segment))
    return targets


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

    if 'secret' not in grants:
        hit = secret_read(command)
        if hit:
            return 'ask', READ_SECRET.format(rel=hit), 'secret'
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
