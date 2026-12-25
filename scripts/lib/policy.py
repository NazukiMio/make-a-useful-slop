import fnmatch
import json
import os
import re
import shlex
import subprocess
import time
from pathlib import Path

import commit_guard
from handoff_core import msg

DEFERRED = 'docs/spec/deferred.md'
CONFIG_FILES = {'.gitleaks.toml', '.gitattributes', 'ruff.toml', '.ruff.toml', 'mypy.ini'}
CONFIG_DIRS = ('.guardrails', '.github/workflows')
CONFIG_PATTERN = re.compile(r'^(?:\.golangci\.[^/]+|eslint\.config\.[^/]+|\.eslintrc(?:\.[^/]+)?)$')
GRANT_SCOPES = ('deferred', 'config', 'uninstall', 'secret')
GRANT_FILE = 'maus-grants.json'
FROZEN_FILE = 'maus-frozen.json'
SAFE_ENV = ('example', 'sample', 'template', 'dist')
KEY_NAME = re.compile(r'^(?:id_(?:rsa|dsa|ecdsa|ed25519)(?:_sk)?|.+\.(?:pem|key|p12|pfx))$', re.IGNORECASE)
NO_READ = {'ls', 'test', '[', 'stat', 'wc', 'touch', 'chmod', 'chown', 'mkdir', 'rm', 'rmdir', 'mv', 'echo', 'printf',
           'cd', 'ssh', 'ssh-add', 'ssh-keygen'}
SSH_PUBLIC = {'config', 'known_hosts', 'known_hosts.old', 'authorized_keys'}
GIT_NO_READ = {'check-ignore', 'ls-files', 'add', 'rm', 'mv', 'status', 'restore', 'reset'}
MESSAGE_FLAGS = {'git': ('-m', '--message'), 'gh': ('-t', '--title', '-b', '--body', '-n', '--notes')}
GREP_NAMES = {'grep', 'egrep', 'fgrep', 'rg', 'ag'}
SECRET_SAMPLES = ('.env', '.env.local', '.env.production', 'prod.env', 'id_rsa', 'id_ed25519', 'server.key',
                  'server.pem')
GLOB = re.compile(r'[*?\[]')
BRACE = re.compile(r'\{([^{}]*,[^{}]*)\}')
XARGS_OPTS = {'-n', '-I', '-P', '-L', '-a', '-d', '-E', '-s', '--max-args', '--replace', '--arg-file', '--delimiter'}



SEGMENT = re.compile(r'\|\||&&|(?<!>)\||[;\n]')
REDIRECT = re.compile(r'(?<!>)>>?\|?\s*([^\s;|&<>]+)')
PLAIN_OPERATORS = {v: k for k, v in commit_guard.QUOTED_OPERATORS.items()}
APPEND = re.compile(r'(?<![\d>])>>\s*([^\s;|&<>]+)')
PATCH_HEADER = re.compile(r'^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)$', re.MULTILINE)


def common_dir_file(repo, name):
    if repo is None:
        return None
    try:
        found = subprocess.run(['git', 'rev-parse', '--git-common-dir'], cwd=repo, capture_output=True, text=True,
                               timeout=4, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    common = found.stdout.strip()
    if found.returncode != 0 or not common:
        return None
    return (Path(repo) / common) / name


def grant_file(repo):
    return common_dir_file(repo, GRANT_FILE)


def load_frozen(repo):
    """Repo-relative paths the human froze with `maus-gate freeze` for an unattended run."""
    path = common_dir_file(repo, FROZEN_FILE)
    try:
        data = json.loads(path.read_text(encoding='utf-8')) if path and not path.is_symlink() else {}
    except (OSError, ValueError):
        return frozenset()
    files = data.get('files') if isinstance(data, dict) else None
    return frozenset(k for k in files if isinstance(k, str)) if isinstance(files, dict) else frozenset()


def load_grants(repo):
    """Scopes the human granted with `maus-gate grant` in their own terminal and that have not expired."""
    path = grant_file(repo)
    try:
        data = json.loads(path.read_text(encoding='utf-8')) if path and not path.is_symlink() else {}
    except (OSError, ValueError):
        return set()
    if not isinstance(data, dict):
        return set()
    now = time.time()
    found = set()
    for scope, until in data.items():
        try:
            if scope in GRANT_SCOPES and float(until) > now:
                found.add(scope)
        except (TypeError, ValueError, OverflowError):
            continue
    return found


def gate_subcommands(command):
    if not isinstance(command, str) or 'maus-gate' not in command:
        return []
    tokens = commit_guard.tokenize(command)
    return [commit_guard.command_words(tokens, idx + 1)[:2] for idx, tok in enumerate(tokens)
            if Path(tok).name == 'maus-gate' and commit_guard.is_run(tokens, idx)]


def grant_command(command):
    return any(words[:1] == ['grant'] for words in gate_subcommands(command))


def freeze_command(command):
    """True for `maus-gate freeze <paths>` or `maus-gate thaw`; status and check stay open to the agent."""
    return any(words[:1] == ['thaw'] or (words[:1] == ['freeze'] and words[1:2] not in (['--status'], ['--check']))
               for words in gate_subcommands(command))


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


def without_messages(name, rest):
    """Drop commit messages, titles and descriptions: text about a file is not the file."""
    flags = MESSAGE_FLAGS.get(name, ())
    kept, skip = [], False
    for word in rest:
        if skip:
            skip = False
        elif word in flags or (name == 'git' and re.fullmatch(r'-[a-z]*m', word)):
            skip = True
        elif not any(word.startswith(f'{flag}=') for flag in flags):
            kept.append(word)
    return kept


def read_operands(words):
    start = command_index(words)
    if start >= len(words):
        return []
    name = Path(words[start]).name
    rest = without_messages(name, words[start + 1:])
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
    command = commit_guard.without_heredoc_text(command)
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


def file_decision(kind, rels, grants, config_active=True, raws=(), frozen=frozenset()):
    if kind == 'write' and frozen:
        hit = next((r for r in rels if r in frozen), None)
        if hit:
            return 'deny', msg('guard.frozen', rel=hit), None
    if kind == 'read' and 'secret' not in grants:
        hit = next((p for p in [*rels, *raws] if secret_path(p)), None)
        if hit:
            return 'ask', msg('guard.read_secret', rel=hit), 'secret'
    for rel in rels:
        if kind == 'read' and rel.casefold() == DEFERRED and 'deferred' not in grants:
            return 'ask', msg('guard.read_deferred', rel=rel), 'deferred'
        if kind == 'write' and config_active and guarded_config(rel) and 'config' not in grants:
            return 'ask', msg('guard.edit_config', rel=rel), 'config'
    return None


def show_quoted(text):
    return text.translate(PLAIN_OPERATORS)


def segments(command):
    return SEGMENT.split(commit_guard.without_comments(commit_guard.without_heredoc_text(command), hide_quoted=True))


def split_words(segment):
    try:
        words = shlex.split(segment, posix=True)
    except ValueError:
        words = segment.split()
    return [show_quoted(word) for word in words]


def command_index(words):
    index = 0
    while index < len(words) and (re.match(r'^\w+=', words[index]) or words[index] in ('sudo', 'command', 'env')):
        index += 1
    return index


def operands(words):
    return [w for w in words if not w.startswith('-') and not re.match(r'^\d*>', w) and w not in ('>', '>>', '>|')]


def written_paths(segment, words):
    found = [show_quoted(m.group(1)) for m in REDIRECT.finditer(segment) if not m.group(1).startswith('&')]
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
        only_index = rest[0] == 'restore' and {'--staged', '-S'} & set(rest) and not {'--worktree', '-W'} & set(rest)
        found += [] if only_index else args[1:]
    elif name == 'apply_patch':
        found += PATCH_HEADER.findall(segment)
    return found


def shell_writes(command):
    if not isinstance(command, str):
        return []
    targets = PATCH_HEADER.findall(command) if 'apply_patch' in command else []
    for segment in segments(command):
        targets += written_paths(segment, split_words(segment))
    return targets


def slow_git_decision(command, guarded):
    """Git timed out, so the rules could not be checked: stop commits, let everything else through."""
    if not guarded or not commit_guard.mentions_commit(command):
        return None
    return 'deny', msg(commit_guard.is_blocked_git_commit(command) or 'guard.git_slow'), None


def shell_decision(command, grants, aliases=None, *, repo=None, cwd=None, config_active=True, frozen=frozenset()):
    if not isinstance(command, str) or not command.strip():
        return None
    reason = commit_guard.is_blocked_git_commit(command, known_aliases=aliases or {})
    if reason:
        return 'deny', msg(reason), None
    if grant_command(command):
        return 'deny', msg('guard.grant_by_human'), None
    if freeze_command(command):
        return 'deny', msg('guard.freeze_by_human'), None
    reason = commit_guard.confirm_request(command)
    if reason:
        if reason == commit_guard.RESEAL:
            return 'deny', msg(reason), None
        return None if 'uninstall' in grants else ('ask', msg(reason), 'uninstall')

    def rels(token):
        if repo is not None:
            return repo_rel(repo, token, cwd) or []
        cleaned = os.path.normpath(token.strip('\'"')).replace('\\', '/')
        return [] if cleaned == '.' else [cleaned]

    if 'secret' not in grants:
        hit = secret_read(command)
        if hit:
            return 'ask', msg('guard.read_secret', rel=hit), 'secret'
    patch_targets = PATCH_HEADER.findall(command) if 'apply_patch' in command else []
    for segment in [*segments(command), *(['apply_patch'] if patch_targets else [])]:
        words = split_words(segment)
        if frozen:
            targets = patch_targets if segment == 'apply_patch' else written_paths(segment, words)
            hit = next((r for t in targets for r in rels(t) if r in frozen), None)
            if hit:
                return 'deny', msg('guard.frozen', rel=hit), None

        start = command_index(words)
        name, rest = (Path(words[start]).name, words[start + 1:]) if start < len(words) else ('', [])
        opens_files = not (name == 'git' and rest[:1] and rest[0] in GIT_NO_READ)
        if 'deferred' not in grants and opens_files and 'deferred.md' in segment.casefold():
            appended = {show_quoted(m.group(1)) for m in APPEND.finditer(segment)}
            for word in without_messages(name, rest):
                if word not in appended and any(r.casefold() == DEFERRED for r in rels(word)):
                    return 'ask', msg('guard.read_deferred', rel=DEFERRED), 'deferred'
        if config_active and 'config' not in grants:
            targets = patch_targets if segment == 'apply_patch' else written_paths(segment, words)
            for target in targets:
                hit = next((r for r in rels(target) if guarded_config(r)), None)
                if hit:
                    return 'ask', msg('guard.edit_config', rel=hit), 'config'
    return None


def without_dialog(decision):
    if decision is None or decision[0] != 'ask':
        return decision
    _, reason, scope = decision
    return 'deny', f'{reason} {msg("guard.no_dialog", scope=scope)}' if scope else reason, scope


def patch_paths(command):
    if not isinstance(command, str):
        return []
    return [p.strip() for p in PATCH_HEADER.findall(command)]
