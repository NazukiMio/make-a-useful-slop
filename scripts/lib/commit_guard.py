import re
import shlex
import subprocess
from pathlib import Path

GIT_GLOBAL_VALUE_FLAGS = {
    '-C', '-c', '--git-dir', '--work-tree', '--namespace', '--super-prefix', '--exec-path', '--config-env',
    '--attr-source',
}
GIT_COMMIT_VALUE_FLAGS = {
    '-m', '--message', '-F', '--file', '-C', '--reuse-message', '-c', '--reedit-message',
    '-t', '--template', '--author', '--date', '--fixup', '--squash', '--cleanup', '--trailer',
}
GIT_COMMIT_SHORT_VALUE_CHARS = {'m', 'F', 'C', 'c', 't', 'u', 'S'}
SHELLS = {'sh', 'bash', 'zsh', 'dash', 'ksh'}
HEREDOC = re.compile(r'(?<!<)<<(?!<)-?[ \t]*([\'"]?)(\w+)\1([^\n]*)\n(.*?)^[ \t]*\2[ \t]*$', re.DOTALL | re.MULTILINE)
QUOTED_OPERATORS = {ord(c): 0xE000 + i for i, c in enumerate('|&;<>\n')}
SUBSTITUTION = re.compile(r'\$\([^()]*\)|`[^`]*`')
# Commands that read their arguments and never run them.
READERS = {'cat', 'head', 'tail', 'less', 'more', 'grep', 'egrep', 'fgrep', 'rg', 'ag', 'sed', 'awk', 'git', 'ls', 'wc', 'diff', 'stat',
           'file', 'shellcheck', 'shasum', 'echo', 'printf', 'test', '['}
CONTROL = set(';&|()`')
REDIRECT = set('<>')
HOOKS_PATH = 'core.hookspath'
ANSI_C = re.compile(r"\$'((?:[^'\\]|\\.)*)'")
CONFIG_ENV = re.compile(r'GIT_CONFIG_(?:KEY_\d+|PARAMETERS)=', re.IGNORECASE)
COMMIT_TEXT = re.compile(r'\bgit\b[^;|&\n]*\bcommit\b')
# Codes in src/guardrails/messages.py; policy.py turns them into text.
NO_VERIFY = 'guard.no_verify'
SHORT_NO_VERIFY = 'guard.short_no_verify'
HOOKS_OVERRIDE = 'guard.hooks_override'
HOOKS_CONFIG = 'guard.hooks_config'
UNINSTALL = 'guard.uninstall'
RESEAL = 'guard.reseal'
CONFIRM_SCRIPTS = {'uninstall.sh': UNINSTALL, 'reseal.sh': RESEAL}
GATE_HOOKS = {'.guardrails', './.guardrails', '.maus', './.maus', '.maus/vendored', './.maus/vendored'}
CONFIG_VALUE_FLAGS = {'-f', '--file', '--blob', '--type', '--default', '--comment', '--value'}
CONFIG_READ_FLAGS = {'--get', '--get-all', '--get-regexp', '--get-urlmatch', '-l', '--list'}
CONFIG_SUBCOMMANDS = {'get', 'set', 'unset', 'list', 'edit', 'rename-section', 'remove-section'}


def without_heredoc_text(command):
    """Drop here-document bodies: they are data. Kept when the command also runs a shell, which may execute them."""
    if '<<' not in command:
        return command
    outer = HEREDOC.sub(lambda m: f'<< {m.group(2)}{m.group(3)}', command)
    if any(Path(word).name in SHELLS or word in ('ssh', 'eval', 'source') for word in re.split(r'[\s;|&()`"\']+', outer)):
        return command

    def body(m):
        # Without quotes around the end mark, the shell still runs $(...) and `...` inside the text.
        runs = '' if m.group(1) else ';'.join(SUBSTITUTION.findall(m.group(4)))
        return f'<< {m.group(2)}{m.group(3)}\n{runs}'
    return HEREDOC.sub(body, command)


def without_comments(command, hide_quoted=False):
    """Drop shell comments: an apostrophe in one would hide the next lines inside a "quoted" string.

    hide_quoted also swaps operators inside quotes for private characters, so `-m "a -> b; c"` is not cut up or read as a write.
    """
    swap = QUOTED_OPERATORS if hide_quoted else {}
    out, stack, i = [], [], 0
    while i < len(command):
        char, inside = command[i], stack[-1] if stack else ''
        if inside == "'":
            if char == "'":
                stack.pop()
        elif char == '\\' and i + 1 < len(command):
            following = command[i + 1]
            out.append(char + (following if following == '\n' else following.translate(swap)))
            i += 2
            continue
        elif char == '#' and inside != '"' and (i == 0 or command[i - 1] in ' \t\n;&|('):
            end = command.find('\n', i)
            i = len(command) if end < 0 else end
            continue
        elif command.startswith('$(', i):
            stack.append('(')
            out.append('$(')
            i += 2
            continue
        elif char == '"':
            if inside == '"':
                stack.pop()
            else:
                stack.append('"')
        elif char == "'" and inside != '"':
            stack.append("'")
        elif char == ')' and inside == '(':
            stack.pop()
        out.append(char.translate(swap) if stack and stack[-1] != '(' else char)
        i += 1
    return command if stack else ''.join(out)


def is_run(tokens, idx):
    """False when tokens[idx] is only an argument of a reading command, such as `cat reseal.sh`."""
    start = idx
    while start > 0 and not is_control(tokens[start - 1]):
        start -= 1
    while start < idx and (re.match(r'^\w+=', tokens[start]) or tokens[start] in ('sudo', 'command', 'env')):
        start += 1
    return start == idx or Path(tokens[start]).name not in READERS


def confirm_request(command):
    if not isinstance(command, str) or (
            not any(name in command for name in CONFIRM_SCRIPTS) and 'maus-gate' not in command):
        return None
    tokens = tokenize(command)
    for idx, tok in enumerate(tokens):
        name = Path(tok).name
        if (name in CONFIRM_SCRIPTS or name == 'maus-gate') and not is_run(tokens, idx):
            continue
        reason = CONFIRM_SCRIPTS.get(name)
        if reason is not None:
            words = command_words(tokens, idx + 1)
            comment = next((pos for pos, word in enumerate(words) if word.startswith('#')), len(words))
            if words[:comment] != ['--dry-run']:
                return reason
        elif name == 'maus-gate':
            words = command_words(tokens, idx + 1)
            comment = next((pos for pos, word in enumerate(words) if word.startswith('#')), len(words))
            args = words[:comment]
            if args and args[0] in ('uninstall', 'reseal') and args[1:] != ['--dry-run']:
                return UNINSTALL if args[0] == 'uninstall' else RESEAL
    return None


def mentions_commit(command):
    return isinstance(command, str) and (
        COMMIT_TEXT.search(command) is not None or is_blocked_git_commit(command) is not None)


def configured_aliases(cwd):
    try:
        found = subprocess.run(['git', 'config', '-z', '--get-regexp', r'^alias\.'], cwd=cwd, capture_output=True,
                               text=True, timeout=4, check=False)
    except (OSError, subprocess.SubprocessError):
        return {}
    aliases = {}
    for entry in found.stdout.split('\0'):
        name, _, body = entry.partition('\n')
        if name:
            aliases[name[len('alias.'):].lower()] = body
    return aliases


def gate_hooks_value(value):
    trimmed = value.rstrip('/')
    return trimmed in GATE_HOOKS or trimmed.endswith(('/.guardrails', '/.maus', '/.maus/vendored'))


def config_reason(words, known):
    positional = []
    flags = set()
    idx = 0
    while idx < len(words):
        tok = words[idx]
        if tok in CONFIG_VALUE_FLAGS:
            idx += 2
            continue
        if tok.startswith('-'):
            flags.add(tok.partition('=')[0])
        else:
            positional.append(tok)
        idx += 1
    sub = positional.pop(0) if positional and positional[0] in CONFIG_SUBCOMMANDS else None
    if flags & {'-e', '--edit'} or sub == 'edit':
        return HOOKS_CONFIG
    if not positional or flags & CONFIG_READ_FLAGS or sub in ('get', 'list'):
        return None
    key = positional[0].lower()
    if flags & {'--remove-section', '--rename-section'} or sub in ('remove-section', 'rename-section'):
        return HOOKS_CONFIG if key == 'core' else None
    if key.startswith('alias.') and len(positional) > 1:
        known[key[len('alias.'):]] = positional[1]
        return alias_reason(positional[1], [], 0, {})
    if key.startswith(('include.', 'includeif.')) and key.endswith('.path'):
        return HOOKS_CONFIG
    if key != HOOKS_PATH:
        return None
    if flags & {'--unset', '--unset-all'} or sub == 'unset':
        return HOOKS_CONFIG
    if len(positional) < 2 or gate_hooks_value(positional[1]):
        return None
    return HOOKS_CONFIG


def decode_ansi_c(match):
    try:
        return shlex.quote(match.group(1).encode('utf-8').decode('unicode_escape'))
    except UnicodeDecodeError:
        return shlex.quote(match.group(1))


def tokenize(command):
    text = ANSI_C.sub(decode_ansi_c, without_comments(without_heredoc_text(command)).replace('\\\n', '')).replace('\n', ';')
    lexer = shlex.shlex(text, posix=True, punctuation_chars=''.join(CONTROL | REDIRECT))
    lexer.whitespace_split = True
    lexer.commenters = ''
    try:
        return list(lexer)
    except ValueError:
        return text.split()


def is_control(token):
    return bool(token) and set(token) <= CONTROL


def command_words(tokens, start):
    words = []
    idx = start
    while idx < len(tokens) and not is_control(tokens[idx]):
        if tokens[idx] and set(tokens[idx]) <= REDIRECT:
            idx += 2
            continue
        words.append(tokens[idx])
        idx += 1
    return words


def alias_reason(body, args, depth, known):
    rest = ' '.join(shlex.quote(arg) for arg in args)
    command = f'{body[1:]} {rest}' if body.startswith('!') else f'git {body} {rest}'
    return is_blocked_git_commit(command, depth + 1, known)


def commit_reason(words, depth, known):
    idx = 0
    hooks_override = False
    subcommand = None
    aliases = dict(known)
    while idx < len(words):
        tok = words[idx]
        if tok == '--':
            subcommand = words[idx + 1] if idx + 1 < len(words) else None
            idx += 2
            break
        if tok in ('-c', '--config-env') or tok.startswith(('-c', '--config-env=')):
            separate = tok in ('-c', '--config-env')
            setting = (words[idx + 1] if idx + 1 < len(words) else '') if separate else tok.partition('c')[2]
            hooks_override |= HOOKS_PATH in setting.lower()
            name, _, body = setting.partition('=')
            if tok.startswith('-c') and name.lower().startswith('alias.'):
                aliases[name[len('alias.'):].lower()] = body
            idx += 2 if separate else 1
            continue
        if tok in GIT_GLOBAL_VALUE_FLAGS:
            idx += 2
            continue
        if tok.startswith('-'):
            idx += 1
            continue
        subcommand = tok
        idx += 1
        break
    if subcommand == 'config':
        return config_reason(words[idx:], known)
    if subcommand and subcommand.lower() in aliases:
        return alias_reason(aliases[subcommand.lower()], words[idx:], depth, known)
    if subcommand != 'commit':
        return None
    if hooks_override:
        return HOOKS_OVERRIDE
    while idx < len(words):
        tok = words[idx]
        if tok == '--':
            break
        if tok.startswith('--no-veri') and '--no-verify'.startswith(tok):
            return NO_VERIFY
        if tok in GIT_COMMIT_VALUE_FLAGS:
            idx += 2
            continue
        if tok.startswith('-') and not tok.startswith('--'):
            for ch in tok[1:]:
                if ch in GIT_COMMIT_SHORT_VALUE_CHARS:
                    break
                if ch == 'n':
                    return SHORT_NO_VERIFY
        idx += 1
    return None


def is_blocked_git_commit(command, depth=0, known_aliases=None):
    if not isinstance(command, str) or depth > 3:
        return None
    known = known_aliases if depth else dict(known_aliases or {})
    tokens = tokenize(command)
    git_seen = False
    for idx, tok in enumerate(tokens):
        name = Path(tok).name
        if name == 'git':
            git_seen = True
            reason = commit_reason(command_words(tokens, idx + 1), depth, known)
            if reason:
                return reason
        elif name == 'eval':
            reason = is_blocked_git_commit(' '.join(command_words(tokens, idx + 1)), depth + 1, known)
            if reason:
                return reason
        elif name in SHELLS:
            words = command_words(tokens, idx + 1)
            for pos, word in enumerate(words):
                if re.fullmatch(r'-[a-z]*c[a-z]*', word):
                    script = next((arg for arg in words[pos + 1:] if arg != '--'), '')
                    reason = is_blocked_git_commit(script, depth + 1, known)
                    if reason:
                        return reason
                    break
    if git_seen and 'commit' in tokens and any(CONFIG_ENV.match(tok) and HOOKS_PATH in tok.lower() for tok in tokens):
        return HOOKS_OVERRIDE
    return None
