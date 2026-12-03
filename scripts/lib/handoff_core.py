import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

REPORT = 'artifacts/verify-report.json'
LEGACY_SCHEMA_VERSIONS = {'5.0'}
REPORT_TIERS = ('plain', 'balanced', 'technical')
ASK_STYLES = ('brief', 'thorough')
LANG_TAG = re.compile(r'[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,2}')
CODE_EXTS = ('ts', 'tsx', 'mts', 'cts', 'js', 'jsx', 'mjs', 'cjs', 'py', 'pyi', 'go', 'rs', 'swift', 'c', 'cpp',
             'cc', 'h', 'hpp', 'java', 'kt', 'rb', 'sh', 'bash', 'sql',
             'html', 'htm', 'css', 'scss', 'sass', 'less', 'vue', 'svelte', 'astro')
CODE_PATHSPECS = tuple(f':(glob)**/*.{ext}' for ext in CODE_EXTS)
DELIVERY = re.compile(r'(?<!没)(?<!未)(?<!不)(?<!法)(?<!没能)(?<!不能)(?<!未能)(?:完成|做好|搞定|交付|已修复|已修好|已实现|可以试)|'
                      r"(?<!not )(?<!n't )\b(?:done|finished|completed|ready|implemented|fixed|shipped)\b",
                      re.IGNORECASE)
PROTECTED_FILE = 'docs/spec/deferred.md'
CHECK_CORE = (r'(?:(?:再|重新)(?:检查|核对|验证|查)(?:一?[遍下次])?|复查|复核)(?:一下)?(?:交付|证据)?'
              r'|(?:检查|核对|验证)(?:一下)?(?:交付|证据)|(?:交付|验收)(?:检查|核对)'
              r"|\b(?:re-?check(?: the delivery)?|(?:check|verify) (?:the )?delivery|run the delivery check"
              r"|check (?:it )?again)\b")
CHECK_TAIL = r'(?:\s*(?:一下|一遍|吧|了|呢|吗|啊|哈|please|again|now))*\s*(?=$|[，,。.;；！!？?\n])'
CHECK_REQUEST = re.compile(f'(?:{CHECK_CORE}){CHECK_TAIL}', re.IGNORECASE)
CHECK_NEGATION = re.compile(r"(?:不用|不必|不要|不需要|无需|没必要|别|甭|勿|\bno need to|\bdon[\'’]?t|\bdo not|\bnever"
                            r"|\bnot)\s*(?:再|to)?\s*$", re.IGNORECASE)
CLAUSE_END = re.compile(r'[，,。.;；！!？?\n]')
INJECTED = re.compile(r'<(task-notification|system-reminder)\b.*?</\1>', re.DOTALL)
PASS_NOTE = '交付核对通过：这一版已通过自动验证，改动也都已提交。'
CHECK_FAILED = '交付核对没通过：验证结果缺失、过期或没通过，或者还有改动没提交。可以让 AI 先提交改动、重新跑验证后再交付。'


def run(cwd, args, *, input_text=None):
    return subprocess.run(
        args, cwd=cwd, input=input_text, capture_output=True, text=True, timeout=4, check=False,
    )


def git(cwd, *args):
    return run(cwd, ['git', '--no-optional-locks', *args])


def local_file(path):
    return path.is_file() and path.resolve() == path


def prefs_path():
    xdg = os.environ.get('XDG_CONFIG_HOME', '')
    return (Path(xdg) if os.path.isabs(xdg) else Path.home() / '.config') / 'make-a-useful-slop/prefs.json'


def read_prefs():
    try:
        path = prefs_path()
        if not path.is_file() or path.stat().st_size > 4096:
            return {}
        prefs = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, RuntimeError, ValueError, KeyError):
        return {}
    return prefs if isinstance(prefs, dict) else {}


LANG_NAMES = {'zh': ('中文', 'Chinese'), 'en': ('英文', 'English'), 'ja': ('日文', 'Japanese'), 'ko': ('韩文', 'Korean')}
CJK_LANGS = ('ja', 'ko', 'zh')
NOT_PROSE = re.compile(r'```.*?(?:```|$)|`[^`\n]*`|[!-~]+://[!-~]+|[!-~]*[/\\][!-~]*|[!-~]+\.[A-Za-z0-9]{1,5}\b|[!-~]+\([!-~]*',
                       re.DOTALL)


def detect_language(text):
    if not isinstance(text, str) or text.lstrip().startswith('/'):
        return None
    text = NOT_PROSE.sub(' ', INJECTED.sub(' ', text))
    latin = len(re.findall(r'[A-Za-z]{2,}', text))
    for lang, pattern in (('ja', r'[\u3041-\u3096\u30a1-\u30fa]'), ('ko', r'[\uac00-\ud7af]'), ('zh', r'[\u4e00-\u9fff]')):
        count = len(re.findall(pattern, text))
        if count >= 2 and count >= latin:
            return lang
    return 'en' if latin >= 5 else None


def remember_language(prompt):
    try:
        lang = detect_language(prompt)
        path = prefs_path()
        if lang is None or path.is_symlink() or (path.exists() and not path.is_file()):
            return None
        if path.exists() and path.stat().st_size > 4096:
            return None
        prefs = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        if not isinstance(prefs, dict):
            return None
        current = prefs.get('lang')
        if isinstance(current, str) and LANG_TAG.fullmatch(current):
            switch = current == 'en' and lang in CJK_LANGS or lang in ('ja', 'ko') and current != lang
            if prefs.get('lang_auto') is not True or not switch:
                return None
        path.parent.mkdir(parents=True, exist_ok=True)
        pending = path.with_name(f'.prefs-{os.getpid()}.tmp')
        pending.write_text(json.dumps({**prefs, 'lang': lang, 'lang_auto': True}, ensure_ascii=False, indent=2) + '\n',
                           encoding='utf-8')
        if path.exists():
            os.chmod(pending, path.stat().st_mode & 0o777)
        os.replace(pending, path)
    except (OSError, ValueError, RuntimeError):
        return None
    return lang


def language_line():
    lang = read_prefs().get('lang')
    if isinstance(lang, str) and LANG_TAG.fullmatch(lang):
        zh_name, en_name = LANG_NAMES.get(lang.split('-')[0].lower(), (lang, lang))
        return (f'回复语言={lang}：始终用{zh_name}回复用户，包括对话被压缩之后、用户只发了按钮上的英文字（如 Commit）的时候；'
                '用户明确要求换语言时照做，并把 prefs.json 的 lang 改成新语言。'
                f'Always reply to the user in {en_name}, even after compaction or when their message is only '
                'an English button label, unless they ask to switch languages. ')
    return ('未记录回复语言：用用户自己写的话的语言回复，按钮与选项上的文字不算。'
            "No reply language recorded: answer in the language of the user's own words, not of button labels. ")


def report_context():
    prefs = read_prefs()
    tier, ask = prefs.get('report'), prefs.get('ask')
    ask = ask if ask in ASK_STYLES else 'brief'
    if tier in REPORT_TIERS:
        return f' 汇报档位={tier}；提问节奏={ask}：按 onboarding.md 的该档写法与提问节奏行事。'
    return f' 未定汇报档位：先按 onboarding.md 定档，在此之前一律大白话优先；提问节奏={ask}。'


def bounce_reason(message):
    return (f'MakeAUsefulSlop：你说本轮已完成，但交付核对没通过：{message} '
            '请先提交本轮改动并运行 .guardrails/verify.sh，通过后再向用户交付；确实做不到，就按用户的汇报档位说明原因。')


def still_failing_notice(message):
    notice = ('这次改动还没通过交付前的自动核对：AI 已经自己补救过一次，仍未通过，结果可能不可靠。'
              '可以回一句「再检查一遍」让它继续处理。')
    return f'{notice}（原因：{message}）' if read_prefs().get('report') in ('balanced', 'technical') else notice


def protected_rel(rel):
    return rel.casefold() == PROTECTED_FILE


def git_bytes(cwd, *args):
    return subprocess.run(['git', '--no-optional-locks', *args], cwd=cwd, capture_output=True, timeout=4,
                          check=False)


def code_state(repo):
    head = git(repo, 'rev-parse', '--verify', '-q', 'HEAD').stdout.strip()
    digest = hashlib.sha256()
    digest.update(git_bytes(repo, 'diff', 'HEAD' if head else '--cached', '--no-ext-diff', '--',
                            *CODE_PATHSPECS).stdout)
    if not head:
        digest.update(git_bytes(repo, 'diff', '--no-ext-diff', '--', *CODE_PATHSPECS).stdout)
    untracked = git_bytes(repo, 'ls-files', '-o', '--exclude-standard', '-z', '--', *CODE_PATHSPECS).stdout
    for name in sorted(filter(None, untracked.split(b'\0'))):
        path = repo / os.fsdecode(name)
        digest.update(name)
        try:
            info = path.stat()
            digest.update(path.read_bytes() if info.st_size <= 2_000_000 else f'{info.st_size}:{info.st_mtime_ns}'.encode())
        except OSError:
            continue
    return {'head': head, 'work': digest.hexdigest(), 'untracked': sorted(zero_split(untracked)), 'lines': changed_lines(repo, head)}


def changed_lines(repo, head):
    if not head:
        return 0
    total = 0
    for line in git(repo, 'diff', '--numstat', head, '--', *CODE_PATHSPECS).stdout.splitlines():
        total += sum(int(x) for x in line.split('\t')[:2] if x.isdigit())
    return total


def code_changed(repo, start):
    if not isinstance(start, dict):
        return False
    now = code_state(repo)
    if now['work'] != start.get('work'):
        return True
    if now['head'] == start.get('head'):
        return False
    if not start.get('head'):
        return True
    return git(repo, 'diff', '--quiet', start['head'], now['head'], '--', *CODE_PATHSPECS).returncode != 0


def assistant_text(record):
    if record.get('type') == 'assistant':
        content = (record.get('message') or {}).get('content')
    elif record.get('type') == 'response_item' and (record.get('payload') or {}).get('role') == 'assistant':
        content = record['payload'].get('content')
    elif record.get('type') == 'event_msg' and (record.get('payload') or {}).get('type') == 'agent_message':
        return record['payload'].get('message') if isinstance(record['payload'].get('message'), str) else None
    else:
        return None
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return None
    texts = [part.get('text') for part in content if isinstance(part, dict) and isinstance(part.get('text'), str)]
    return '\n'.join(texts) or None


def last_assistant_text(event):
    text = event.get('last_assistant_message')
    if isinstance(text, str):
        return text
    path = event.get('transcript_path')
    if not isinstance(path, str):
        return None
    try:
        with Path(path).open('rb') as transcript:
            transcript.seek(max(0, transcript.seek(0, os.SEEK_END) - 524_288))
            lines = transcript.read().splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        try:
            record = json.loads(line)
        except ValueError:
            continue
        found = assistant_text(record) if isinstance(record, dict) else None
        if found:
            return found
    return None


def auto_due(repo, registration, final_text):
    claims = not isinstance(final_text, str) or not final_text.strip() or bool(DELIVERY.search(final_text))
    return claims and code_changed(repo, registration.get('start'))


FEATURE_LINES = 150
REVIEW_MARKERS = ('maus-reviewer', 'slop-audit')
REVIEW_BOUNCE = ('MakeAUsefulSlop：本轮交付了新功能（新增了代码文件或改动较大），但没看到独立审稿。项目订了独立审稿：'
                 '请先按 slop-audit.md 派只读审稿子代理审完再交付；如果这个功能之前已经审过，说明审稿依据后结束即可。')


def zero_split(raw):
    return {os.fsdecode(name) for name in raw.split(b'\0') if name}


def feature_sized(repo, start):
    if not isinstance(start, dict):
        return False
    head, before = start.get('head'), set(start.get('untracked') or [])
    now = zero_split(git_bytes(repo, 'ls-files', '-o', '--exclude-standard', '-z', '--', *CODE_PATHSPECS).stdout)
    if now - before:
        return True
    if not head:
        return False
    added = zero_split(git_bytes(repo, 'diff', '--name-only', '-z', '--diff-filter=A', head, '--', *CODE_PATHSPECS).stdout)
    if added - before:
        return True
    return changed_lines(repo, head) - int(start.get('lines') or 0) >= FEATURE_LINES


def subagent_calls(record):
    calls = []
    if record.get('type') == 'assistant':
        content = (record.get('message') or {}).get('content')
        calls += [c.get('input') for c in content or []
                  if isinstance(c, dict) and c.get('type') == 'tool_use' and c.get('name') in ('Agent', 'Task')]
    payload = record.get('payload') if record.get('type') == 'response_item' else None
    if isinstance(payload, dict) and payload.get('type') in ('function_call', 'custom_tool_call') and \
            'agent' in str(payload.get('name', '')).casefold():
        calls.append(payload.get('arguments') or payload.get('input'))
    for call in record.get('tool_calls') or []:
        if isinstance(call, dict) and re.search(r'agent|workflow|swarm', str(call.get('name', '')), re.IGNORECASE):
            calls.append(call.get('args') or call.get('arguments'))
    return calls


def reviewer_seen(records):
    for record in records:
        if not isinstance(record, dict):
            continue
        for call in subagent_calls(record):
            text = (call if isinstance(call, str) else json.dumps(call, ensure_ascii=False)).casefold()
            if any(marker in text for marker in REVIEW_MARKERS):
                return True
    return False


def transcript_records(path, offset=0):
    if not isinstance(path, str):
        return []
    try:
        with Path(path).open('rb') as transcript:
            size = transcript.seek(0, os.SEEK_END)
            transcript.seek(max(offset if isinstance(offset, int) else 0, size - 2_097_152, 0))
            lines = transcript.read().splitlines()
    except OSError:
        return []
    records = []
    for line in lines:
        try:
            records.append(json.loads(line))
        except ValueError:
            continue
    return records


def turn_problem(repo, guardrails_dir, registration, final_text, records, *, bounced=False):
    explicit = registration.get('explicit', True)
    due = bounced or auto_due(repo, registration, final_text)
    if not (due or explicit):
        return None
    details = read_profile_details(repo, guardrails_dir)
    if details is None:
        return 'delivery', '当前仓库的 .guardrails/profile 缺失或无效。'
    if 'delivery' in details['modules']:
        message = check_report(repo, details['level'], guardrails_dir)
        if message:
            return 'delivery', message
    if (not bounced and due and 'review' in details['modules']
            and feature_sized(repo, registration.get('start')) and not reviewer_seen(records)):
        return 'review', REVIEW_BOUNCE
    if explicit and 'delivery' not in details['modules']:
        message = check_report(repo, details['level'], guardrails_dir)
        if message:
            return 'delivery', message
    return None


def manual_notice(message):
    return f'{CHECK_FAILED}（原因：{message}）' if read_prefs().get('report') in ('balanced', 'technical') else CHECK_FAILED


def turn_verdict(repo, guardrails_dir, registration, final_text, records, *, bounced=False):
    explicit = registration.get('explicit', True)
    try:
        problem = turn_problem(repo, guardrails_dir, registration, final_text, records, bounced=bounced)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        problem = 'delivery', '无法读取或检查本轮交付证据。'
    if problem is None:
        return ('notify', PASS_NOTE) if explicit else None
    kind, message = problem
    if bounced:
        return 'notify', still_failing_notice(message)
    try:
        details = read_profile_details(repo, guardrails_dir)
        auto = (details is not None and (kind == 'review' or 'delivery' in details['modules'])
                and auto_due(repo, registration, final_text))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        auto = False
    if auto:
        return 'bounce', bounce_reason(message) if kind == 'delivery' else message
    return 'notify', manual_notice(message)


def checks_enabled(repo, guardrails_dir):
    details = read_profile_details(repo, guardrails_dir)
    return details is not None and bool({'delivery', 'review'} & set(details['modules']))


def git_root(cwd):
    root = git(cwd, 'rev-parse', '--show-toplevel')
    if root.returncode == 0:
        return Path(root.stdout.rstrip('\n')).resolve()
    return None


def read_profile(repo, guardrails_dir):
    if not local_file(repo / '.guardrails/profile'):
        return None
    profile = run(repo, ['bash', '-c', 'source "$1" && read_profile', '_', guardrails_dir / 'lib.sh'])
    if profile.returncode == 0:
        return profile.stdout.strip()
    return None


def read_profile_details(repo, guardrails_dir):
    if not local_file(repo / '.guardrails/profile'):
        return None
    script = ('source "$1" && parse_profile || exit 1; '
              'printf "%s\\n%s\\n%s\\n" "$PROFILE_PRESET" "$PROFILE_MODULES" "$PROFILE_HR"')
    result = run(repo, ['bash', '-c', script, '_', guardrails_dir / 'lib.sh'])
    if result.returncode != 0:
        return None
    preset, modules, high_risk = (result.stdout.split('\n') + ['', '', ''])[:3]
    return {'level': 'strict' if preset == 'heavy' else 'standard', 'preset': preset,
            'modules': modules.split(), 'high_risk_paths': high_risk}


def guarded_repo(cwd):
    if cwd is None:
        return None
    repo = git_root(cwd)
    guard = repo / '.guardrails' if repo else None
    return repo if guard is not None and guard.is_dir() and not guard.is_symlink() else None


def delivery_enabled(repo, guardrails_dir):
    details = read_profile_details(repo, guardrails_dir)
    return details is not None and 'delivery' in details['modules']


def profile_summary(details):
    name = '严格' if details['preset'] == 'heavy' else '标准'
    text = f"套餐={name}（preset={details['preset']}，对用户说「{name}」）；已订模块={','.join(details['modules']) or '无'}"
    if details['high_risk_paths']:
        text += f"；high_risk_paths={details['high_risk_paths']}"
    return text + '。未订的模块不要执行；用户要增减模块时按 onboarding.md 改 profile 并记进 decisions.md。'


HIGH_RISK_NOTE = ('MakeAUsefulSlop：{rel} 在高风险路径（{rule}）里：只做最小改动，改完跑 .guardrails/verify.sh，'
                  '交付前派独立审稿；这一步只用官方直连模型，别派给第三方接口。')


def glob_to_re(pattern):
    index, out = 0, ['^']
    while index < len(pattern):
        if pattern[index:index + 3] == '**/':
            out.append('(?:.*/)?')
            index += 3
        elif pattern[index:index + 2] == '**':
            out.append('.*')
            index += 2
        else:
            char = pattern[index]
            out.append('[^/]*' if char == '*' else '[^/]' if char == '?' else re.escape(char))
            index += 1
    return re.compile(''.join(out) + '$')


def high_risk_rule(patterns, rel):
    return next((rule for rule in (p.strip() for p in patterns.split(','))
                 if rule and any(glob_to_re(rule).fullmatch(path) for path in (rel, rel.rstrip('/') + '/_'))), None)


PROFILE_BROKEN = ('MakeAUsefulSlop：本仓库有 .guardrails/ 但 profile 缺失或无效，提交会被门禁拦下；'
                  '先按技能 make-a-useful-slop 的 onboarding.md 修好 profile。')


def gate_wired(repo):
    hooks = git(repo, 'config', '--get', 'core.hooksPath')
    if hooks.returncode != 0 or not hooks.stdout.strip():
        return False
    target = Path(hooks.stdout.strip()).expanduser()
    try:
        return (target if target.is_absolute() else repo / target).resolve() == (repo / '.guardrails').resolve()
    except (OSError, RuntimeError):
        return False


def profile_warning(repo):
    # Silent where .guardrails/ is only present (MAUS source repo, half-done setup): nothing is blocked there.
    if os.path.lexists(repo / '.guardrails/profile') or gate_wired(repo):
        return PROFILE_BROKEN
    return None


def schema_version(schema):
    return json.loads(schema.read_text(encoding='utf-8'))['properties']['schema_version']['const']


def gate_version(guardrails):
    try:
        return (guardrails / 'VERSION').read_text(encoding='utf-8').strip() or 'unknown'
    except OSError:
        return 'unknown'


def version_drift(repo, guardrails_dir):
    ours, theirs = gate_version(guardrails_dir), gate_version(repo / '.guardrails')
    if ours == theirs:
        return ''
    return f'仓库门禁版本 {theirs} 与插件版本 {ours} 不一致，请先按 bootstrap.md 更新 .guardrails/ 再重跑 verify.sh。'


def accept_legacy_schema(contents, current):
    try:
        document = json.loads(contents)
    except ValueError:
        return contents
    if isinstance(document, dict) and document.get('schema_version') in LEGACY_SCHEMA_VERSIONS:
        return json.dumps({**document, 'schema_version': current})
    return contents


def check_report(repo, profile, guardrails_dir):
    status = git(repo, 'status', '--porcelain', '--untracked-files=normal', '--', '.', ':(exclude)artifacts')
    if status.returncode != 0:
        return '无法读取 Git 工作区状态。'
    if status.stdout:
        return '工作区有未提交变更，验证报告无法覆盖当前工作区。'
    head = git(repo, 'rev-parse', '--verify', 'HEAD')
    if head.returncode != 0:
        return '仓库还没有提交，验证报告需要绑定到提交。'
    report_path = repo / REPORT
    if not report_path.exists() and not report_path.is_symlink():
        return f'缺少 {REPORT}。'
    if not local_file(report_path):
        return f'{REPORT} 不是仓库内的普通文件。'
    with report_path.open(encoding='utf-8') as report_file:
        contents = report_file.read(1_048_577)
    if len(contents) > 1_048_576:
        return f'{REPORT} 超出了检查大小。'
    schema = guardrails_dir / 'verify-report.schema.json'
    contents = accept_legacy_schema(contents, schema_version(schema))
    validation = run(
        repo,
        ['bash', '-c', 'source "$1" && validate_report_schema "$2" /dev/fd/3 3<&0', '_',
         guardrails_dir / 'lib.sh', schema],
        input_text=contents,
    )
    if validation.returncode != 0:
        return f'{REPORT} 不符合 schema {schema_version(schema)} 报告格式。{version_drift(repo, guardrails_dir)}'
    report = json.loads(contents)
    if report['head_sha'] != head.stdout.strip():
        return '验证报告对应旧提交。'
    if report['profile_level'] != profile:
        return '验证报告与当前护栏档位不一致。'
    if not report['overall_pass'] or not report['worktree_clean']:
        return '当前提交的护栏验证未通过。'
    return None


def wants_check(text):
    if not isinstance(text, str):
        return False
    text = INJECTED.sub(' ', text)
    for match in CHECK_REQUEST.finditer(text):
        start = max((m.end() for m in CLAUSE_END.finditer(text, 0, match.start())), default=0)
        if not CHECK_NEGATION.search(text[start:match.start()]):
            return True
    return False
