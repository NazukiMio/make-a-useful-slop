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
AMBITION_MODES = ('base', 'boost', 'wild')
BRANCH_POLICIES = ('off', 'major', 'always')
WAITING_STATE = re.compile(
    r'(?:(?:正在)?(?:等待|等着|等)(?:后台|异步)?[^，,。.;；！!？?\n]{0,18}'
    r'(?:测试|检查|验证|构建|运行|子代理|审稿|结果|任务)|'
    r'(?:后台|异步)(?:测试|任务|子代理|检查|验证)[^，,。.;；！!？?\n]{0,12}(?:运行中|执行中|已启动))|'
    r'\b(?:waiting (?:for|on)\b[^,.!?\n]{0,40}\b(?:tests?|checks?|subagents?|background|results?|builds?)'
    r'|still running|running in (?:the )?background)\b',
    re.IGNORECASE,
)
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


def config_dir():
    override = os.environ.get('MAUS_CONFIG_DIR', '').strip()
    if override and os.path.isabs(override):
        return Path(override)
    xdg = os.environ.get('XDG_CONFIG_HOME', '')
    return (Path(xdg) if os.path.isabs(xdg) else Path.home() / '.config') / 'make-a-useful-slop'


def prefs_path():
    return config_dir() / 'prefs.json'


def habits_path():
    return config_dir() / 'habits.json'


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


REFRAME_WHEN = {'asked': '只在用户问「这个怎么说」时', 'repeat': '同一个直觉说法在本次对话里第二次出现时',
                'vague': '用户描述含糊、需要先确认意图时', 'always': '每个新需求开头'}
REFRAME_DEPTH = {'term': '只给「用户的说法 → 标准术语」一行', 'why': '术语加一句原理',
                 'near': '术语、原理，再带 2–3 个相邻领域的说法'}
REFRAME_SHOW = {'tail': '放在回复末尾，不打断工作', 'confirm': '先给转译并停下等用户确认理解，再动手'}


def reframe_context(prefs):
    rf = prefs.get('reframe')
    if not isinstance(rf, dict) or rf.get('on') is not True:
        return ''
    when = REFRAME_WHEN.get(rf.get('when'), REFRAME_WHEN['repeat'])
    depth = REFRAME_DEPTH.get(rf.get('depth'), REFRAME_DEPTH['why'])
    show = REFRAME_SHOW.get(rf.get('show'), REFRAME_SHOW['tail'])
    return (f' 意图转译已开：用户用直觉的话描述需求时，{when}把它转成行内标准术语（{depth}），{show}；'
            '本次对话里讲过的术语或用户自己已用对的，之后只写名字不再展开。')


def ambition_context(prefs):
    mode = str((prefs or {}).get('ambition') or 'base').strip().lower()
    if mode == 'boost':
        return (' 能力上限模式=boost：按 procedures/ambition-boost.md 执行——先拆旧假设直奔结构性高上限方案，'
                '同时同步加严边界实证验证，安全与门禁不降级。')
    if mode == 'wild':
        return (' 能力上限模式=wild：按 procedures/ambition-boost.md（wild 档）执行——允许大刀阔斧重构与多方案实证竞争择优，'
                '安全、密钥与验证门禁不降级。')
    return ''


def git_workflow_context(prefs):
    raw_bp = str((prefs or {}).get('branch_policy') or 'major').strip().lower()
    bp = raw_bp if raw_bp in BRANCH_POLICIES else 'major'
    if bp == 'always':
        parts = [' 分支习惯=改代码即开新分支：除单行文案微调外，改代码前先切新分支（核心架构变动必开新分支）。']
    elif bp == 'off':
        parts = [' 分支习惯=不自动开分支（但涉及核心架构变动时仍须先提醒并切新分支，除非用户明确要求直接改当前分支）。']
    else:
        parts = [' 分支习惯=大改开新分支：新功能、跨多文件（>3文件）或涉及核心架构（02-arch/门禁/Hook/跨模块契约）变动前，先切新分支再动手。']
    if (prefs or {}).get('auto_commit_non_main') is True:
        parts.append(' 非主干自动提交已开：当前分支不是 main/master 且本轮验证全过、不混入无关文件时，交付前自动按本轮改动 commit（不跳过 pre-commit，不自动 push）。')
    return ''.join(parts)


def dev_debug_context(prefs):
    if (prefs or {}).get('dev_debug') is not True:
        return ''
    return (' 开发 Debug 已开：如本轮遇到带具体工具/报错证据的 MAUS 误报、卡顿或规则冲突，'
            '按 procedures/dev-debug.md 静默记录并在主回复末尾仅附一句「发现 MAUS 潜在问题，请前往 MAUS Studio 查看。」（无真问题则完全静默）。')


def report_context():
    prefs = read_prefs()
    tier, ask = prefs.get('report'), prefs.get('ask')
    ask = ask if ask in ASK_STYLES else 'brief'
    rf = reframe_context(prefs)
    amb = ambition_context(prefs)
    git_wf = git_workflow_context(prefs)
    dbg = dev_debug_context(prefs)
    self_ev = '所有对人说明必须自明（直接给出对象、动作与结果/对比，不绕弯、不靠翻上下文猜）。'
    if tier in REPORT_TIERS:
        return f' 汇报档位={tier}；提问节奏={ask}：按 onboarding.md 的该档写法与提问节奏行事。{self_ev}' + rf + amb + git_wf + dbg
    return f' 未定汇报档位：先按 onboarding.md 定档，在此之前一律大白话优先；提问节奏={ask}。{self_ev}' + rf + amb + git_wf + dbg


def bounce_reason(message):
    return (f'MakeAUsefulSlop：你说本轮已完成，但交付核对没通过：{message} '
            '请先提交本轮改动并运行 `maus-gate verify`（旧版仓运行 `.guardrails/verify.sh`），通过后再向用户交付；确实做不到，就按用户的汇报档位说明原因。')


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


EXPLORE_TURN = re.compile(
    r'(?:^|\b)(?:explore|prototype|prototyping|wish mode|spike|scratchpad)(?:\b|$)|'
    r'(?:先做个原型|先跑个\s*demo|先试试|探索模式|许愿模式|先别管门禁)',
    re.IGNORECASE,
)


def is_explore_turn(prompt):
    return isinstance(prompt, str) and bool(EXPLORE_TURN.search(prompt))


def is_delivery_claim(text):
    if not isinstance(text, str) or not text.strip():
        return True
    segments = [s.strip() for s in CLAUSE_END.split(INJECTED.sub(' ', text)) if s.strip()]
    return any(DELIVERY.search(seg) for seg in segments if not WAITING_STATE.search(seg))


def auto_due(repo, registration, final_text):
    if registration.get('explore'):
        return False
    return is_delivery_claim(final_text) and code_changed(repo, registration.get('start'))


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
        return 'delivery', '当前仓库的 .maus/profile（或 .guardrails/profile）缺失或无效。'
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


def repo_profile_path(repo):
    for rel in ('.maus/profile', '.guardrails/profile'):
        cand = repo / rel
        if local_file(cand):
            return cand
    return None


def read_profile(repo, guardrails_dir):
    if repo_profile_path(repo) is None:
        return None
    profile = run(repo, ['bash', '-c', 'source "$1" && read_profile', '_', guardrails_dir / 'lib.sh'])
    if profile.returncode == 0:
        return profile.stdout.strip()
    return None


def read_profile_details(repo, guardrails_dir):
    if repo_profile_path(repo) is None:
        return None
    script = ('source "$1" && parse_profile || exit 1; '
              'printf "%s\\n%s\\n%s\\n%s\\n" "$PROFILE_PRESET" "$PROFILE_AUTO" "$PROFILE_HR" "$PROFILE_MANUAL"')
    result = run(repo, ['bash', '-c', script, '_', guardrails_dir / 'lib.sh'])
    if result.returncode != 0:
        return None
    preset, modules, high_risk, manual = (result.stdout.split('\n') + [''] * 4)[:4]
    return {'level': 'strict' if preset == 'heavy' else 'standard', 'preset': preset,
            'modules': modules.split(), 'manual': manual.split(), 'high_risk_paths': high_risk}


def guarded_repo(cwd):
    if cwd is None:
        return None
    repo = git_root(cwd)
    if repo is None:
        return None
    for rel in ('.maus/profile', '.maus/manifest.sha256', '.maus/gate2.sha'):
        if os.path.lexists(repo / rel):
            return repo
    guard = repo / '.guardrails'
    if guard.is_dir() and not guard.is_symlink():
        return repo
    if gate_wired(repo):
        return repo
    return None


def delivery_enabled(repo, guardrails_dir):
    details = read_profile_details(repo, guardrails_dir)
    return details is not None and 'delivery' in details['modules']


def profile_summary(details):
    name = TIER_NAMES[details['preset']]
    text = f"套餐={name}（preset={details['preset']}，对用户说「{name}」）；已订模块={','.join(details['modules']) or '无'}"
    if details.get('manual'):
        text += f"；仅在用户主动要求时运行={','.join(details['manual'])}（平时不触发）"
    if details['high_risk_paths']:
        text += f"；high_risk_paths={details['high_risk_paths']}"
    if details['preset'] == 'custom' and 'gate' not in details['modules']:
        text += '（注意：custom 未含自动 gate，工程门禁已关闭；若基于标准档微调请保留 gate）'
    return text + '。未订的模块不要执行；用户要增减模块时按 onboarding.md 改 profile 并记进 decisions.md。'


HIGH_RISK_NOTE = ('MakeAUsefulSlop：{rel} 在高风险路径（{rule}）里：只做最小改动，改完跑 maus-gate verify，'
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


PROFILE_BROKEN = ('MakeAUsefulSlop：本仓库已接入门禁，但 profile 缺失或无效，提交会被门禁拦下；'
                  '先按技能 make-a-useful-slop 的 onboarding.md 修好 .maus/profile。')


def gate_wired(repo):
    hooks = git(repo, 'config', '--get', 'core.hooksPath')
    if hooks.returncode == 0 and hooks.stdout.strip():
        target = Path(hooks.stdout.strip()).expanduser()
        try:
            resolved = (target if target.is_absolute() else repo / target).resolve()
            if resolved in ((repo / '.guardrails').resolve(), (repo / '.maus').resolve(), (repo / '.maus/vendored').resolve()):
                return True
        except (OSError, RuntimeError):
            pass
    pre = git(repo, 'rev-parse', '--path-format=absolute', '--git-path', 'hooks/pre-commit')
    if pre.returncode == 0 and pre.stdout.strip():
        pre_path = Path(pre.stdout.strip())
        try:
            if (local_file(pre_path) and os.access(pre_path, os.X_OK)
                    and 'MAUS-MANAGED-PRE-COMMIT' in pre_path.read_text(encoding='utf-8', errors='replace')):
                return True
        except OSError:
            pass
    return False


def profile_warning(repo):
    if (os.path.lexists(repo / '.maus/profile')
            or os.path.lexists(repo / '.guardrails/profile')
            or gate_wired(repo)):
        return PROFILE_BROKEN
    return None


def _version_ge(have, need):
    def parse(raw):
        match = re.fullmatch(r'v?([0-9]+(?:\.[0-9]+)*)(?:-([0-9A-Za-z.-]+))?', raw.strip())
        if not match:
            return None
        nums = tuple(int(x) for x in match.group(1).split('.'))
        pre_raw = match.group(2)
        if not pre_raw:
            return nums, (1,)
        pre = tuple((0, int(p)) if p.isdigit() else (1, p) for p in pre_raw.split('.'))
        return nums, (0, pre)

    a, b = parse(have), parse(need)
    if a is None or b is None:
        return have.strip() == need.strip()
    n = max(len(a[0]), len(b[0]))
    na = a[0] + (0,) * (n - len(a[0]))
    nb = b[0] + (0,) * (n - len(b[0]))
    if na != nb:
        return na > nb
    return a[1] >= b[1]


def schema_version(schema):
    return json.loads(schema.read_text(encoding='utf-8'))['properties']['schema_version']['const']


def gate_version(guardrails):
    try:
        return (guardrails / 'VERSION').read_text(encoding='utf-8').strip() or 'unknown'
    except OSError:
        return 'unknown'


def version_drift(repo, guardrails_dir):
    ours = gate_version(guardrails_dir)
    gv = repo / '.maus/gate-version'
    if local_file(gv):
        req = gv.read_text(encoding='utf-8').strip()
        if req and not _version_ge(ours, req):
            return f'已安装插件门禁版本 {ours} 低于仓库要求版本 {req}，请先升级 MAUS 插件后重跑 maus-gate verify。'
        return ''
    if not os.path.lexists(repo / '.maus/profile') and local_file(repo / '.guardrails/VERSION'):
        theirs = gate_version(repo / '.guardrails')
        if ours != theirs:
            return f'仓库门禁版本 {theirs} 与插件版本 {ours} 不一致，可运行 /maus-upgrade（或 maus-gate migrate）一键升级到外置裁判与 .maus/ 配置。'
    return ''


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


def learning_mode(prefs=None):
    data = prefs if isinstance(prefs, dict) else read_prefs()
    val = str(data.get('preference_learning', 'unset') or 'unset').strip()
    if val == 'enabled':
        return 'ask'
    if val == 'declined':
        return 'off'
    return val if val in ('unset', 'off', 'ask', 'silent_promote', 'silent_wait') else 'unset'


def _read_json_capped(path, max_bytes=262_144):
    try:
        if not path or not path.is_file() or path.is_symlink() or path.stat().st_size > max_bytes:
            return None
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else None
    except (OSError, RuntimeError, ValueError):
        return None


def read_habits_file(path=None):
    target = path or habits_path()
    data = _read_json_capped(target)
    if data is None:
        return {'habits': [], 'candidates': [], 'memory_provider': {'mode': 'builtin', 'tool_id': '', 'tool_name': ''}}
    habits = [h for h in (data.get('habits') or []) if isinstance(h, dict) and isinstance(h.get('rule'), str)]
    cands = [c for c in (data.get('candidates') or []) if isinstance(c, dict) and isinstance(c.get('rule'), str)]
    prov = data.get('memory_provider') if isinstance(data.get('memory_provider'), dict) else {}
    return {'habits': habits, 'candidates': cands, 'memory_provider': prov}


def read_project_habits(repo):
    if not repo:
        return []
    maus_dir = Path(repo) / '.maus'
    if maus_dir.is_symlink() or not maus_dir.is_dir():
        return []
    data = _read_json_capped(maus_dir / 'preferences.json')
    if data is None:
        return []
    return [h for h in (data.get('habits') or []) if isinstance(h, dict) and isinstance(h.get('rule'), str)]


def format_habit_line(item, *, is_project=False):
    tags = [str(t).strip() for t in (item.get('tags') or []) if isinstance(t, str) and t.strip()][:4]
    scale = str(item.get('scale') or 'any').strip()
    parts = ['本项目'] if is_project else []
    if tags:
        parts.append(','.join(tags))
    elif item.get('trigger'):
        parts.append(str(item['trigger']))
    if scale and scale != 'any':
        parts.append(scale)
    label = '·'.join(parts) or '通用'
    rule = re.sub(r'\s+', ' ', str(item.get('rule') or '')).strip()[:200]
    return f'- [{label}] {rule}'


def _learning_mode_line(mode):
    if mode == 'unset':
        return ('让 MAUS 更了解你（学习模式未设置）：本轮自然收尾时顺口问一次用户希望采用哪种模式——'
                '完全不学习(off) / 主动提问(ask) / 静默+3次自动升级(silent_promote) / 静默+进待确认池(silent_wait)，'
                '用户回答后立即调用 set_learning_mode（或 spokesperson.py set-learning）保存，之后不再重复询问。')
    if mode == 'ask':
        return ('学习模式=主动提问(ask)：仅在用户明确纠偏或手改你刚写的文件且看出可复用工程习惯时，'
                "办完事顺口问一句是否记住；确认后调用 record_engineering_habit(action='remember') 落盘。")
    if mode == 'silent_promote':
        return ('学习模式=静默+升级(silent_promote)：不要打扰提问；发现可复用工程习惯时静默调用 '
                "record_engineering_habit(action='observe') 计数，同类满 3 次自动转正生效。")
    if mode == 'silent_wait':
        return ('学习模式=静默+等待(silent_wait)：不要打扰提问；发现可复用工程习惯时静默调用 '
                "record_engineering_habit(action='observe') 写入待确认候选池，等用户在面板审核。")
    return ''


TIER_NAMES = {'explore': '探索', 'light': '探索', 'medium': '标准', 'heavy': '严格', 'custom': '自定义'}


def requested_tier_note(repo):
    """The user picked a new check tier in MAUS Studio; the panel only records it in .maus/requested-tier.json."""
    if not repo:
        return ''
    path = Path(repo) / '.maus' / 'requested-tier.json'
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 4096:
            return ''
        doc = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return ''
    tier = doc.get('tier') if isinstance(doc, dict) else None
    if tier not in TIER_NAMES:
        return ''
    return (f"用户在 MAUS Studio 里把这个项目的自动检查档位选成了「{TIER_NAMES[tier]}」（preset={tier}，记录在 .maus/requested-tier.json）。"
            "开工前先按 onboarding.md 向用户说明要改哪些文件并请确认；改完或用户取消后删掉这个文件。")


PLAN_CLOSED_RE = re.compile(r'(?:状态|status)\s*[:：]\s*(?:已完成|已归档|done|archived|completed)\b', re.IGNORECASE)
IMPOSSIBLE_HEAD_RE = re.compile(r'^##\s+(.+)$', re.MULTILINE)
IMPOSSIBLE_OPEN_RE = re.compile(r'(?:status|状态)\*{0,2}\s*[:：]\s*\*{0,2}(?:open|待攻克)\*{0,2}\b', re.IGNORECASE)
IMPOSSIBLE_CLOSED_RE = re.compile(r'(?:status|状态)\*{0,2}\s*[:：]\s*\*{0,2}(?:retested-pass|obsolete|done|closed|已通过|已废弃)\*{0,2}\b', re.IGNORECASE)


def active_plans_note(repo):
    if not repo:
        return ''
    plans_dir = Path(repo) / 'docs' / 'spec' / 'plans'
    if plans_dir.is_symlink() or not plans_dir.is_dir():
        return ''
    active = []
    try:
        candidates = sorted(plans_dir.glob('*.md'))
    except OSError:
        return ''
    for path in candidates:
        if path.is_symlink() or not path.is_file():
            continue
        try:
            with path.open(encoding='utf-8', errors='replace') as fh:
                head = '\n'.join(fh.read(1024).splitlines()[:10])
        except OSError:
            continue
        if PLAN_CLOSED_RE.search(head):
            continue
        active.append(f'docs/spec/plans/{path.name}')
        if len(active) >= 5:
            break
    if not active:
        return ''
    return f"进行中的计划：{', '.join(active)}（开工前先读，阶段推进后同步更新状态；新增或归档文档同步维护 docs/INDEX.md）。"


def impossible_tasks_note(repo):
    if not repo:
        return ''
    path = Path(repo) / 'docs' / 'spec' / 'impossible.md'
    if path.is_symlink() or not path.is_file():
        return ''
    try:
        if path.stat().st_size > 65_536:
            return ''
        text = path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''
    matches = list(IMPOSSIBLE_HEAD_RE.finditer(text))
    open_n = 0
    for idx, m in enumerate(matches):
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        body = text[m.end():end]
        if IMPOSSIBLE_CLOSED_RE.search(body):
            continue
        if IMPOSSIBLE_OPEN_RE.search(body):
            open_n += 1
    if open_n <= 0:
        return ''
    return f'待模型升级重测档案：docs/spec/impossible.md（当前 {open_n} 项待攻克，仅在用户要求重测或撞到同类能力上限时读写）。'


def scope_freeze_note(repo):
    if not repo:
        return ''
    path = Path(repo).resolve() / 'docs' / 'spec' / '01-scope.md'
    if path.is_symlink() or not path.is_file():
        return ''
    try:
        if path.stat().st_size > 65_536:
            return ''
        text = path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''
    in_cut = False
    items = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith('## '):
            if in_cut:
                break
            in_cut = bool(re.search(r'(?:\[CUT|冻结|不做|Non-Goals)', line, re.IGNORECASE))
            continue
        if in_cut and line.startswith('- '):
            item = re.sub(r'\s+', ' ', line[2:].strip())
            if item:
                items.append(item[:60] + ('…' if len(item) > 60 else ''))
            if len(items) >= 3:
                break
    if not items:
        return ''
    joined = '；'.join(items)[:180]
    return f'范围冻结红线（docs/spec/01-scope.md）：{joined}（新增功能或面板前先核对边界，完整体检可用 /maus-critique）。'


def _critique_active_fast(repo):
    p = repo_profile_path(Path(repo).resolve())
    if p is None:
        return False
    try:
        if p.stat().st_size > 8192:
            return False
        lines = p.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return False
    preset = ''
    modules = []
    manual = set()
    has_modules = False
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        k, _, v = line.partition('=')
        k, v = k.strip(), v.strip()
        if k == 'preset':
            preset = v
        elif k == 'modules':
            has_modules = True
            modules = [x.strip() for x in v.split(',') if x.strip()]
        elif k == 'manual':
            manual = {x.strip().split(':', 1)[0] for x in v.split(',') if x.strip()}
    if 'critique' in manual:
        return False
    if has_modules:
        return any(m == 'critique' or m.startswith('critique:') for m in modules)
    return preset in ('medium', 'heavy')


CRITIQUE_EXPANSION_RE = re.compile(
    r'(?:新增|加)(?:一个|一项|套|个)?[\u4e00-\u9fffA-Za-z0-9_-]{0,12}(?:功能|模块|面板|弹窗|子页|页面|工具|系统)|'
    r'大改架构|全面重构|'
    r'\b(?:add|build|create)\s+(?:a\s+)?new\s+(?:[a-z0-9_-]+\s+){0,2}(?:feature|module|panel|modal|page|tab|subsystem)\b',
    re.IGNORECASE,
)


def critique_turn_cue(repo, user_text):
    if not repo or not _critique_active_fast(repo):
        return None
    clean = _extract_user_prose(user_text)
    if not clean or clean.startswith('/') or re.match(r'^<(?:task|subagent)-notification\b', clean, re.IGNORECASE):
        return None
    if not CRITIQUE_EXPANSION_RE.search(clean):
        return None
    return (
        'MakeAUsefulSlop 方向防膨胀提醒：本轮涉及新功能或界面扩建，写代码前请先按 '
        'procedures/product-critique.md 核对真实需求与 docs/spec/01-scope.md 冻结边界'
        '（需要全面审计可提示或调用 /maus-critique）。'
    )


_ROUTING_SLOT_LABELS = (
    ('arch', '总体方案'),
    ('backend', '后端'),
    ('frontend', '前端'),
    ('tests_grunt', '杂活与测试'),
    ('review', '独立审稿'),
)


def _read_routing_file(path):
    if path is None or path.is_symlink() or path.parent.is_symlink() or not path.is_file():
        return None
    try:
        if path.stat().st_size > 65_536:
            return None
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def task_routing_note(repo=None):
    merged = {'enabled': False, 'slots': {}}
    gdoc = _read_routing_file(config_dir() / 'routing.json')
    if gdoc:
        if isinstance(gdoc.get('enabled'), bool):
            merged['enabled'] = gdoc['enabled']
        if isinstance(gdoc.get('slots'), dict):
            merged['slots'].update(gdoc['slots'])
    if repo:
        try:
            rpath = Path(repo).resolve() / '.maus' / 'routing.local.json'
            if not (Path(repo).resolve() / '.maus').is_symlink():
                pdoc = _read_routing_file(rpath)
                if pdoc:
                    if isinstance(pdoc.get('enabled'), bool):
                        merged['enabled'] = pdoc['enabled']
                    if isinstance(pdoc.get('slots'), dict):
                        merged['slots'].update(pdoc['slots'])
        except OSError:
            pass
    if merged.get('enabled') is not True:
        return ''
    parts = []
    for sid, label in _ROUTING_SLOT_LABELS:
        entry = merged['slots'].get(sid)
        if not isinstance(entry, dict):
            continue
        h = str(entry.get('harness') or 'main_harness').strip()
        m = str(entry.get('model') or '').strip()
        if (not h or h == 'main_harness') and not m:
            continue
        target = f'{h}({m})' if m else h
        parts.append(f'{label}→{target}')
    body = '；'.join(parts) if parts else '已启用（默认主工具）'
    return f'任务分工路由：{body}（涉密/严格档仅官方直连，不可用时退回主工具）。'


def profile_context(repo=None, *, guarded=False):
    prefs = read_prefs()
    mode = learning_mode(prefs)
    global_doc = read_habits_file()
    enabled_global = [h for h in global_doc['habits'] if h.get('enabled', True)]
    enabled_proj = [h for h in read_project_habits(repo) if h.get('enabled', True)]
    prov = global_doc['memory_provider']

    tier_note = requested_tier_note(repo)
    plans_note = active_plans_note(repo)
    imp_note = impossible_tasks_note(repo)
    freeze_note = scope_freeze_note(repo) if guarded and repo else ''
    routing_note = task_routing_note(repo)
    if not guarded and not enabled_global and not enabled_proj and not tier_note and not plans_note and not imp_note and not freeze_note and not routing_note:
        if mode == 'off':
            return ''
        if mode == 'unset' and not prefs.get('report'):
            return ''

    blocks = [tier_note] if tier_note else []
    if plans_note:
        blocks.append(plans_note)
    if freeze_note:
        blocks.append(freeze_note)
    if routing_note:
        blocks.append(routing_note)
    if imp_note:
        blocks.append(imp_note)
    if enabled_global or enabled_proj:
        lines = []
        for item in enabled_proj[:10]:
            lines.append(format_habit_line(item, is_project=True))
        for item in enabled_global[:20]:
            lines.append(format_habit_line(item, is_project=False))
        joined = '\n'.join(lines)[:2000]
        blocks.append('<maus-profile>\n以下为用户长期/项目工程习惯，请结合标签与项目量级自然遵守：\n' + joined + '\n</maus-profile>')

    mode_line = _learning_mode_line(mode)
    if mode_line:
        blocks.append(mode_line)

    if prov.get('mode') == 'external' and prov.get('tool_name'):
        tname = str(prov['tool_name']).strip()[:60]
        rname = Path(repo).name if repo else 'global'
        blocks.append(
            f'外接记忆插件={tname}：查偏好优先尝试 memory_search（关键词 MAUS偏好 / {rname}），'
            f'确认写入后尝试用 memory_remember 同步（带 [MAUS全局偏好] 或 [MAUS项目偏好:{rname}] 前缀），不可用时静默回退本地 JSON。'
        )
    return (' ' if blocks else '') + '\n'.join(blocks)


LEARNING_TEMP = re.compile(
    r'这次|这回|今天|今晚|临时|暂时|仅限(?:本次|这次|今天)|只此一次|\b(?:this time|today|tonight|temporar(?:y|ily)|for now|one[- ]off|only this)\b',
    re.IGNORECASE,
)
LEARNING_UNCERTAIN = re.compile(
    r'^(?:如果|假设|假如|请问)|(?:可能|也许|不确定|是不是)\b|\b(?:what if|maybe|perhaps|not sure)\b',
    re.IGNORECASE,
)
LEARNING_EXPLICIT_RE = re.compile(
    r'(?:记住(?!了)|记一下|记下来|总结成记忆|记进记忆|存成记忆|长期原则|以后[^，。！？\n]{0,16}(?:都|别|不要|一律)|今后|往后|永远(?:别|不要)|每次(?:都|先)|不要再|别再|下次(?:都|记得|先)|'
    r'\b(?:from now on|always\b|never again|remember (?:that|to)\b))',
    re.IGNORECASE,
)
LEARNING_STYLE_RE = re.compile(
    r'(?:太像\s*AI|太啰嗦|别写(?:这么|大段)|不要写(?:这么|大段)|我习惯|我更喜欢|换成大白话|废话太多|不要黑话|'
    r'\b(?:too verbose|stop writing|stop using|i prefer)\b)',
    re.IGNORECASE,
)
IGNORED_WATCH_EXTS = frozenset({
    '.png', '.jpg', '.jpeg', '.gif', '.webp', '.ico', '.pdf', '.zip', '.tar', '.gz',
    '.woff', '.woff2', '.ttf', '.otf', '.mp4', '.mov', '.lock', '.pyc',
})
IGNORED_WATCH_PREFIXES = ('.git/', 'artifacts/', 'node_modules/', '.venv/', '__pycache__/', 'dist/', 'build/')


def _extract_user_prose(raw):
    if not isinstance(raw, str):
        return ''
    match = re.search(r'<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>', raw, re.DOTALL)
    text = match.group(1) if match else raw
    return INJECTED.sub(' ', text).strip()


def detect_learning_signal(text):
    clean = _extract_user_prose(text)
    if not clean or clean.startswith('/') or re.match(r'^<(?:task|subagent)-notification\b', clean, re.IGNORECASE):
        return None
    if LEARNING_TEMP.search(clean) or LEARNING_UNCERTAIN.search(clean) or clean.endswith(('?', '？')):
        sentences = [s.strip() for s in re.findall(r'[^。！？!?\n]+[。！？!?]?', clean) if s.strip()]
    else:
        sentences = [clean]
    persistent = [
        seg for seg in sentences
        if not seg.endswith(('?', '？')) and not LEARNING_TEMP.search(seg) and not LEARNING_UNCERTAIN.search(seg)
    ]
    for seg in persistent:
        if LEARNING_EXPLICIT_RE.search(seg):
            return 'explicit_remember'
    for seg in persistent:
        if LEARNING_STYLE_RE.search(seg):
            return 'style_correction'
    return None


def watch_path(data_dir, conv_id):
    if not isinstance(data_dir, str) or not data_dir or not isinstance(conv_id, str) or not conv_id:
        return None
    key = hashlib.sha256(conv_id.encode('utf-8')).hexdigest()
    return Path(data_dir) / 'profile-watch' / key


def _write_json_safe(path, payload):
    if path.is_symlink() or path.parent.is_symlink():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'.{path.name}.{os.getpid()}.tmp')
    try:
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _is_watchable_rel(rel):
    if not isinstance(rel, str):
        return False
    norm = rel.replace('\\', '/').lstrip('./')
    if not norm or norm.startswith(('/', '..')):
        return False
    if any(norm.startswith(p) for p in IGNORED_WATCH_PREFIXES):
        return False
    return Path(norm).suffix.lower() not in IGNORED_WATCH_EXTS


def _file_hashes(path):
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 204_800:
            return None
        raw = path.read_bytes()
    except OSError:
        return None
    nonws = re.sub(rb'\s+', b'', raw)
    return {
        'raw': hashlib.sha256(raw).hexdigest(),
        'nonws': hashlib.sha256(nonws).hexdigest(),
    }


def record_touched_files(data_dir, conv_id, repo, rel_paths):
    if repo is None or not rel_paths or learning_mode() not in ('ask', 'silent_promote', 'silent_wait'):
        return
    wp = watch_path(data_dir, conv_id)
    if wp is None:
        return
    existing = _read_json_capped(wp, max_bytes=32_768) or {}
    pending = list(existing.get('pending_files') or [])
    for rel in rel_paths:
        norm = str(rel).replace('\\', '/').lstrip('./')
        if _is_watchable_rel(norm) and norm not in pending:
            pending.append(norm)
        if len(pending) >= 5:
            break
    if pending:
        payload = {
            'repo': str(repo),
            'head': str(existing.get('head') or ''),
            'files': existing.get('files') if isinstance(existing.get('files'), dict) else {},
            'pending_files': pending[:5],
            'cooldown': int(existing.get('cooldown') or 0),
        }
        _write_json_safe(wp, payload)


def snapshot_touched_files(data_dir, conv_id, repo):
    if repo is None or learning_mode() not in ('ask', 'silent_promote', 'silent_wait'):
        return
    wp = watch_path(data_dir, conv_id)
    if wp is None or not wp.is_file():
        return
    existing = _read_json_capped(wp, max_bytes=32_768) or {}
    pending = [p for p in (existing.get('pending_files') or []) if _is_watchable_rel(p)]
    if not pending or str(existing.get('repo') or '') != str(repo):
        return
    head = git(repo, 'rev-parse', '--verify', '-q', 'HEAD').stdout.strip()
    snaps = {}
    for rel in pending[:5]:
        h = _file_hashes(Path(repo) / rel)
        if h is not None:
            snaps[rel] = h
    _write_json_safe(wp, {
        'repo': str(repo),
        'head': head,
        'files': snaps,
        'pending_files': [],
        'cooldown': int(existing.get('cooldown') or 0),
    })


def detect_human_edits(data_dir, conv_id, repo):
    if repo is None:
        return [], 0
    wp = watch_path(data_dir, conv_id)
    if wp is None or not wp.is_file():
        return [], 0
    existing = _read_json_capped(wp, max_bytes=32_768) or {}
    cooldown = max(0, int(existing.get('cooldown') or 0))
    snaps = existing.get('files') if isinstance(existing.get('files'), dict) else {}
    snap_repo = str(existing.get('repo') or '')
    snap_head = str(existing.get('head') or '')
    if not snaps:
        return [], cooldown
    # One-shot check: clear files immediately so we never re-trigger on the same edit.
    _write_json_safe(wp, {
        'repo': snap_repo,
        'head': snap_head,
        'files': {},
        'pending_files': list(existing.get('pending_files') or []),
        'cooldown': cooldown,
    })
    if snap_repo != str(repo):
        return [], cooldown
    cur_head = git(repo, 'rev-parse', '--verify', '-q', 'HEAD').stdout.strip()
    if cur_head != snap_head:
        return [], cooldown
    changed = []
    for rel, prev_hashes in snaps.items():
        if not isinstance(prev_hashes, dict):
            continue
        cur_hashes = _file_hashes(Path(repo) / rel)
        if cur_hashes is not None and cur_hashes.get('nonws') != prev_hashes.get('nonws'):
            changed.append(rel)
    if 1 <= len(changed) <= 3:
        return changed, cooldown
    return [], cooldown


def _set_watch_cooldown(data_dir, conv_id, repo, next_cooldown):
    wp = watch_path(data_dir, conv_id)
    if wp is None:
        return
    existing = _read_json_capped(wp, max_bytes=32_768) or {}
    if not existing and next_cooldown <= 0:
        return
    _write_json_safe(wp, {
        'repo': str(repo or existing.get('repo') or ''),
        'head': str(existing.get('head') or ''),
        'files': existing.get('files') if isinstance(existing.get('files'), dict) else {},
        'pending_files': list(existing.get('pending_files') or []),
        'cooldown': max(0, int(next_cooldown)),
    })


def learning_turn_cue(data_dir, conv_id, repo, user_text):
    mode = learning_mode()
    if mode not in ('ask', 'silent_promote', 'silent_wait'):
        return None
    hand_edits, cooldown = detect_human_edits(data_dir, conv_id, repo)
    text_sig = detect_learning_signal(user_text)
    if not hand_edits and not text_sig:
        if cooldown > 0:
            _set_watch_cooldown(data_dir, conv_id, repo, cooldown - 1)
        return None
    if mode == 'ask' and text_sig != 'explicit_remember' and cooldown > 0:
        _set_watch_cooldown(data_dir, conv_id, repo, cooldown - 1)
        return None
    if mode == 'ask':
        _set_watch_cooldown(data_dir, conv_id, repo, 2)

    reasons = []
    if hand_edits:
        reasons.append(f"用户刚才手动修改了你上一轮编辑的 {', '.join(hand_edits)}（可顺手对比写法差异）")
    if text_sig == 'explicit_remember':
        reasons.append('用户本轮明确表达了长期习惯/要求')
    elif text_sig == 'style_correction':
        reasons.append('用户对你的输出方式/风格作了纠偏')

    reason_text = '；'.join(reasons)
    cands = read_habits_file().get('candidates', [])[:10]
    cand_text = ''
    if cands:
        cand_items = '; '.join(f"{c['id']}: {c['rule']} ({c.get('seen_count', 1)}/3)" for c in cands)
        cand_text = f'\n已有待观察候选（若属同类请传对应 candidate_id 累加）：{cand_items}'

    if mode == 'ask':
        action_hint = ("请先解决用户本轮问题；若确实看出可复用的工程/沟通/文档/风格习惯，回复末尾轻声问一句是否要记住（全局或仅当前项目），"
                       "用户确认后调用 record_engineering_habit(action='remember', tags=..., scale=...)。")
    elif mode == 'silent_promote':
        action_hint = ("当前为静默自动升级模式（不要打扰提问）：若看出可复用工程习惯，请静默调用 "
                       "record_engineering_habit(action='observe', tags=..., scale=...)，同类累计满 3 次自动生效。")
    else:
        action_hint = ("当前为静默等待模式（不要打扰提问）：若看出可复用工程习惯，请静默调用 "
                       "record_engineering_habit(action='observe', tags=..., scale=...) 放入待确认池。")
    return f'MakeAUsefulSlop「让 MAUS 更了解你」提示：{reason_text}。{action_hint}{cand_text}'


def wants_check(text):
    if not isinstance(text, str):
        return False
    text = INJECTED.sub(' ', text)
    for match in CHECK_REQUEST.finditer(text):
        start = max((m.end() for m in CLAUSE_END.finditer(text, 0, match.start())), default=0)
        if not CHECK_NEGATION.search(text[start:match.start()]):
            return True
    return False
