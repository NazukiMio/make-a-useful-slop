import re
import shlex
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
CONTROL = set(';&|()`')
REDIRECT = set('<>')
HOOKS_PATH = 'core.hookspath'
ANSI_C = re.compile(r"\$'((?:[^'\\]|\\.)*)'")
CONFIG_ENV = re.compile(r'GIT_CONFIG_(?:KEY_\d+|PARAMETERS)=', re.IGNORECASE)
NO_VERIFY = 'MakeAUsefulSlop 禁止使用 git commit --no-verify 绕过提交门禁。'
SHORT_NO_VERIFY = 'MakeAUsefulSlop 禁止使用 git commit -n/--no-verify 绕过提交门禁。'
HOOKS_OVERRIDE = 'MakeAUsefulSlop 禁止在提交时通过 core.hooksPath 绕过提交门禁。'


def decode_ansi_c(match):
    try:
        return shlex.quote(match.group(1).encode('utf-8').decode('unicode_escape'))
    except UnicodeDecodeError:
        return shlex.quote(match.group(1))


def tokenize(command):
    text = ANSI_C.sub(decode_ansi_c, command.replace('\\\n', '')).replace('\n', ';')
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
        if set(tokens[idx]) <= REDIRECT:
            idx += 2
            continue
        words.append(tokens[idx])
        idx += 1
    return words


def alias_reason(body, args, depth):
    rest = ' '.join(shlex.quote(arg) for arg in args)
    return is_blocked_git_commit(f'{body[1:]} {rest}' if body.startswith('!') else f'git {body} {rest}', depth + 1)


def commit_reason(words, depth):
    idx = 0
    hooks_override = False
    subcommand = None
    aliases = {}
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
    if subcommand in aliases:
        return alias_reason(aliases[subcommand], words[idx:], depth)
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


def is_blocked_git_commit(command, depth=0):
    if not isinstance(command, str) or depth > 3:
        return None
    tokens = tokenize(command)
    git_seen = False
    for idx, tok in enumerate(tokens):
        name = Path(tok).name
        if name == 'git':
            git_seen = True
            reason = commit_reason(command_words(tokens, idx + 1), depth)
            if reason:
                return reason
        elif name == 'eval':
            reason = is_blocked_git_commit(' '.join(command_words(tokens, idx + 1)), depth + 1)
            if reason:
                return reason
        elif name in SHELLS:
            words = command_words(tokens, idx + 1)
            for pos, word in enumerate(words):
                if re.fullmatch(r'-[a-z]*c[a-z]*', word):
                    script = next((arg for arg in words[pos + 1:] if arg != '--'), '')
                    reason = is_blocked_git_commit(script, depth + 1)
                    if reason:
                        return reason
                    break
    if git_seen and 'commit' in tokens and any(CONFIG_ENV.match(tok) and HOOKS_PATH in tok.lower() for tok in tokens):
        return HOOKS_OVERRIDE
    return None
