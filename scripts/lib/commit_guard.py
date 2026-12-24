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
CONTROL = set(';&|()`')
REDIRECT = set('<>')
HOOKS_PATH = 'core.hookspath'
ANSI_C = re.compile(r"\$'((?:[^'\\]|\\.)*)'")
CONFIG_ENV = re.compile(r'GIT_CONFIG_(?:KEY_\d+|PARAMETERS)=', re.IGNORECASE)
NO_VERIFY = 'MakeAUsefulSlop 禁止使用 git commit --no-verify 绕过提交门禁。'
SHORT_NO_VERIFY = 'MakeAUsefulSlop 禁止使用 git commit -n/--no-verify 绕过提交门禁。'
HOOKS_OVERRIDE = 'MakeAUsefulSlop 禁止在提交时通过 core.hooksPath 绕过提交门禁。'
HOOKS_CONFIG = ('MakeAUsefulSlop 禁止改写或取消 core.hooksPath，否则之后的提交会静默跳过门禁。'
                '如需撤销接入，请用户按 bootstrap.md 的「撤销接入」执行。')
UNINSTALL = 'MakeAUsefulSlop：这条命令会撤销本仓门禁接入（清理 .maus/.guardrails 门禁配置与 Git 钩子挂载），需要用户确认。'
RESEAL = ('MakeAUsefulSlop：重新锁定门禁设置只能由用户在自己的终端里运行 `maus-gate reseal`，AI 不能代劳；'
          'AI 可以先运行 `maus-gate reseal --dry-run`，把变动的文件列给用户看。')
CONFIRM_SCRIPTS = {'uninstall.sh': UNINSTALL, 'reseal.sh': RESEAL}
GATE_HOOKS = {'.guardrails', './.guardrails', '.maus', './.maus', '.maus/vendored', './.maus/vendored'}
CONFIG_VALUE_FLAGS = {'-f', '--file', '--blob', '--type', '--default', '--comment', '--value'}
CONFIG_READ_FLAGS = {'--get', '--get-all', '--get-regexp', '--get-urlmatch', '-l', '--list'}
CONFIG_SUBCOMMANDS = {'get', 'set', 'unset', 'list', 'edit', 'rename-section', 'remove-section'}


def confirm_request(command):
    if not isinstance(command, str) or (
            not any(name in command for name in CONFIRM_SCRIPTS) and 'maus-gate' not in command):
        return None
    tokens = tokenize(command)
    for idx, tok in enumerate(tokens):
        name = Path(tok).name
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
