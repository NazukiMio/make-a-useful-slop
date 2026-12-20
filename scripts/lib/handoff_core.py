import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path

REPORT = 'artifacts/verify-report.json'
LEGACY_SCHEMA_VERSIONS = {'5.0'}
REPORT_TIERS = ('plain', 'balanced', 'technical')
ASK_STYLES = ('brief', 'thorough')
AMBITION_MODES = ('base', 'boost', 'wild')
BRANCH_POLICIES = ('off', 'major', 'always')
LANG_TAG = re.compile(r'[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,2}')
CODE_EXTS = ('ts', 'tsx', 'mts', 'cts', 'js', 'jsx', 'mjs', 'cjs', 'py', 'pyi', 'go', 'rs', 'swift', 'c', 'cpp',
             'cc', 'h', 'hpp', 'java', 'kt', 'rb', 'sh', 'bash', 'sql',
             'html', 'htm', 'css', 'scss', 'sass', 'less', 'vue', 'svelte', 'astro')
CODE_PATHSPECS = tuple(f':(glob)**/*.{ext}' for ext in CODE_EXTS)
INJECTED = re.compile(r'<(task-notification|system-reminder)\b.*?</\1>', re.DOTALL)
REVIEW_FILE = 'artifacts/review.json'
GOAL_FILE = 'artifacts/goal.json'
GOAL_STATE_FILE = 'artifacts/goal-state.json'
PASS_NOTE = '交付核对通过：已提交，验证报告对应当前提交。'
FAIL_NOTE = '交付核对没通过：{reason}'
NO_REVIEW = f'没有本提交的审稿记录（{REVIEW_FILE}）。'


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
    return ''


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
    return (f' 意图转译已开（Reframe）：用户用直觉大白话描述需求时，{when}把它映射为最小精准专业术语（{depth}），{show}；'
            '严禁堆砌大词诱发过度设计，且保留对错误前提的质疑权；讲过或用户已用对的术语不再重复展开。')


def ambition_context(prefs):
    mode = str((prefs or {}).get('ambition') or 'base').strip().lower()
    if mode in ('boost', 'wild'):
        return (' 极端算子已启用：按 procedures/ambition-boost.md 选用具体可验证算子（删半码/不变量爆破/单指标循环/worktree赛马），'
                '必须先有只读硬验证器再动手，安全与门禁不降级。')
    return ''


def git_workflow_context(prefs):
    raw_bp = str((prefs or {}).get('branch_policy') or 'major').strip().lower()
    bp = raw_bp if raw_bp in BRANCH_POLICIES else 'major'
    # Knobs inject only when the user moved them off the default ('major' = the model's own judgment).
    parts = []
    if bp == 'always':
        parts.append(' 分支习惯=改代码即开新分支：除单行文案微调外，改代码前先切新分支（核心架构变动必开新分支）。')
    elif bp == 'off':
        parts.append(' 分支习惯=不自动开分支（但涉及核心架构变动时仍须先提醒并切新分支，除非用户明确要求直接改当前分支）。')
    if (prefs or {}).get('auto_commit_non_main') is True:
        parts.append(' 非主干自动提交已开：当前分支不是 main/master 且本轮验证全过、不混入无关文件时，交付前自动按本轮改动 commit（不跳过 pre-commit，不自动 push）。')
    return ''.join(parts)


def report_context():
    prefs = read_prefs()
    tier, ask = prefs.get('report'), prefs.get('ask')
    ask_note = '；提问节奏=thorough' if ask == 'thorough' else ''
    rf = reframe_context(prefs)
    amb = ambition_context(prefs)
    git_wf = git_workflow_context(prefs)
    self_ev = '所有对人说明必须自明（直接给出对象、动作与结果/对比，不绕弯、不靠翻上下文猜）。'
    if tier in REPORT_TIERS:
        return f' 汇报档位={tier}{ask_note}：按 onboarding.md 的该档写法与提问节奏行事。{self_ev}' + rf + amb + git_wf
    return f' 未定汇报档位：先按 onboarding.md 定档，在此之前一律大白话优先{ask_note}。{self_ev}' + rf + amb + git_wf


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
    return {'head': head, 'work': digest.hexdigest()}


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


def review_recorded(repo, head):
    path = repo / REVIEW_FILE
    if not local_file(path):
        return False
    try:
        data = json.loads(path.read_text(encoding='utf-8')[:65_536])
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get('head_sha') == head


def goal_run_active(repo, now=None):
    """An unattended run is on: artifacts/goal.json exists and its judge has not recorded an outcome or a spent budget."""
    repo = Path(repo).resolve()
    goal_path, state_path = repo / GOAL_FILE, repo / GOAL_STATE_FILE
    if not local_file(goal_path):
        return False
    try:
        goal = json.loads(goal_path.read_text(encoding='utf-8')[:65_536])
        state = json.loads(state_path.read_text(encoding='utf-8')[:65_536]) if local_file(state_path) else {}
    except (OSError, ValueError):
        return False
    if not isinstance(goal, dict) or not isinstance(state, dict) or state.get('finished'):
        return False
    budget, started = goal.get('budget_minutes'), state.get('started_at')
    if isinstance(budget, (int, float)) and isinstance(started, (int, float)):
        return (time.time() if now is None else now) - started <= budget * 60
    return True


def turn_verdict(repo, guardrails_dir, registration):
    """Deterministic end-of-turn check: only runs when this turn changed code; never sends the model back.

    During an unattended goal run the external judge records every round, so the turn check stays silent.
    """
    if not isinstance(registration, dict) or not code_changed(repo, registration.get('start')):
        return None
    if goal_run_active(repo):
        return None
    details = read_policy(repo, guardrails_dir)
    if details is None:
        return FAIL_NOTE.format(reason='当前仓库的 .maus/policy.json 缺失、无效，或还是旧配置没迁移。')
    modules = details['modules']
    if 'delivery' in modules:
        message = check_report(repo, details['level'], guardrails_dir)
        if message:
            return FAIL_NOTE.format(reason=message)
    if 'review' in modules:
        head = git(repo, 'rev-parse', '--verify', '-q', 'HEAD').stdout.strip()
        if not review_recorded(repo, head):
            return (PASS_NOTE + NO_REVIEW) if 'delivery' in modules else NO_REVIEW
    return PASS_NOTE if 'delivery' in modules else None


def checks_enabled(repo, guardrails_dir):
    details = read_policy(repo, guardrails_dir)
    return details is not None and bool({'delivery', 'review'} & set(details['modules']))


def git_root(cwd):
    root = git(cwd, 'rev-parse', '--show-toplevel')
    if root.returncode == 0:
        return Path(root.stdout.rstrip('\n')).resolve()
    return None


POLICY_REL = '.maus/policy.json'
OLD_LAYOUT = ('.maus/profile', '.guardrails/profile')
MEDIUM_MODULES = ['gate', 'delivery', 'critique:brief', 'review', 'security:light']


def repo_policy_path(repo):
    cand = repo / POLICY_REL
    return cand if local_file(cand) else None


def read_level(repo, guardrails_dir):
    if repo_policy_path(repo) is None:
        return None
    level = run(repo, ['bash', '-c', 'source "$1" && read_level', '_', guardrails_dir / 'lib.sh'])
    if level.returncode == 0:
        return level.stdout.strip()
    return None


def read_policy(repo, guardrails_dir):
    """The gate's own parse of .maus/policy.json: level, automatic modules, manual modules, high_risk globs."""
    if repo_policy_path(repo) is None:
        return None
    script = ('source "$1" && parse_policy || exit 1; '
              'printf "%s\\n%s\\n%s\\n%s\\n%s\\n" "$POLICY_LEVEL" "$POLICY_AUTO" "$POLICY_HR" "$POLICY_MANUAL" "$POLICY_MODULES"')
    result = run(repo, ['bash', '-c', script, '_', guardrails_dir / 'lib.sh'])
    if result.returncode != 0:
        return None
    level, modules, high_risk, manual, every = (result.stdout.split('\n') + [''] * 5)[:5]
    if level == 'strict':
        tier = 'heavy'
    elif not manual.split() and sorted(every.split()) == sorted(MEDIUM_MODULES):
        tier = 'medium'
    else:
        tier = 'custom'
    return {'level': level, 'tier': tier, 'modules': modules.split(), 'manual': manual.split(),
            'high_risk_paths': high_risk}


def guarded_repo(cwd):
    if cwd is None:
        return None
    repo = git_root(cwd)
    if repo is None:
        return None
    for rel in (POLICY_REL, '.maus/profile', '.maus/manifest.sha256', '.maus/gate2.sha'):
        if os.path.lexists(repo / rel):
            return repo
    guard = repo / '.guardrails'
    if guard.is_dir() and not guard.is_symlink():
        return repo
    if gate_wired(repo):
        return repo
    return None


def delivery_enabled(repo, guardrails_dir):
    details = read_policy(repo, guardrails_dir)
    return details is not None and 'delivery' in details['modules']


def policy_summary(details):
    name = TIER_NAMES[details['tier']]
    text = f"档位={name}（对用户说「{name}」，level={details['level']}）；自动模块={','.join(details['modules']) or '无'}"
    if details.get('manual'):
        text += f"；仅在用户主动要求时运行={','.join(details['manual'])}（平时不触发）"
    if details['high_risk_paths']:
        text += f"；high_risk={details['high_risk_paths']}"
    if 'gate' not in details['modules']:
        text += '（注意：没开 gate，工程门禁已关闭）'
    return text + '。没开的模块不要执行；用户要增减模块时按 onboarding.md 改 .maus/policy.json 并记进 decisions.md。'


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


POLICY_BROKEN = ('MakeAUsefulSlop：本仓库已接入门禁，但 .maus/policy.json 缺失或无效，提交会被门禁拦下；'
                 '先按技能 make-a-useful-slop 的 onboarding.md 修好它。')
POLICY_OLD = ('MakeAUsefulSlop：本仓库还是旧配置（{old}），门禁已不再读取，提交会被拦下；'
              '请用户运行 maus-gate migrate（或 /maus-upgrade）一次性迁移到 .maus/policy.json。')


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


def policy_warning(repo):
    old = next((rel for rel in OLD_LAYOUT if os.path.lexists(repo / rel)), None)
    if old:
        return POLICY_OLD.format(old=old)
    if os.path.lexists(repo / POLICY_REL) or gate_wired(repo):
        return POLICY_BROKEN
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
    if not os.path.lexists(repo / POLICY_REL) and local_file(repo / '.guardrails/VERSION'):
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
    if not report['worktree_clean']:
        return '验证跑完后工作区有改动，报告不算数。'
    if not report['checks_declared'] and not report['overall_pass']:
        return '没有声明检查命令：在 artifacts/brief.json 写 proof，或请用户在 .maus/policy.json 写 verify。'
    failed = [c['command'] for c in report['checks'] if c['exit'] != 0]
    if failed:
        return f'检查命令没通过：{failed[0]}' + (f' 等 {len(failed)} 条。' if len(failed) > 1 else '。')
    if not report['overall_pass']:
        return '当前提交的护栏验证未通过。'
    return None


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
        return {'habits': [], 'memory_provider': {'mode': 'builtin', 'tool_id': '', 'tool_name': ''}}
    habits = [h for h in (data.get('habits') or []) if isinstance(h, dict) and isinstance(h.get('rule'), str)]
    prov = data.get('memory_provider') if isinstance(data.get('memory_provider'), dict) else {}
    return {'habits': habits, 'memory_provider': prov}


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
    return (f"用户在 MAUS Studio 里把这个项目的自动检查档位选成了「{TIER_NAMES[tier]}」（记录在 .maus/requested-tier.json）。"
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
    p = repo_policy_path(Path(repo).resolve())
    if p is None:
        return False
    try:
        if p.stat().st_size > 65536:
            return False
        doc = json.loads(p.read_text(encoding='utf-8', errors='replace'))
    except (OSError, ValueError):
        return False
    if not isinstance(doc, dict) or not isinstance(doc.get('modules'), list):
        return False
    manual = doc.get('manual') if isinstance(doc.get('manual'), list) else []
    return 'critique' not in manual and any(isinstance(m, str) and m.split(':')[0] == 'critique' for m in doc['modules'])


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


def profile_context(repo=None, *, guarded=False):
    global_doc = read_habits_file()
    enabled_global = [h for h in global_doc['habits'] if h.get('enabled', True)]
    enabled_proj = [h for h in read_project_habits(repo) if h.get('enabled', True)]
    prov = global_doc['memory_provider']

    tier_note = requested_tier_note(repo)
    plans_note = active_plans_note(repo)
    imp_note = impossible_tasks_note(repo)
    freeze_note = scope_freeze_note(repo) if guarded and repo else ''
    blocks = [tier_note] if tier_note else []
    if plans_note:
        blocks.append(plans_note)
    if freeze_note:
        blocks.append(freeze_note)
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

    if prov.get('mode') == 'external' and prov.get('tool_name'):
        tname = str(prov['tool_name']).strip()[:60]
        rname = Path(repo).name if repo else 'global'
        blocks.append(
            f'外接记忆插件={tname}：查偏好优先尝试 memory_search（关键词 MAUS偏好 / {rname}），'
            f'确认写入后尝试用 memory_remember 同步（带 [MAUS全局偏好] 或 [MAUS项目偏好:{rname}] 前缀），不可用时静默回退本地 JSON。'
        )
    return (' ' if blocks else '') + '\n'.join(blocks)


def _extract_user_prose(raw):
    if not isinstance(raw, str):
        return ''
    match = re.search(r'<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>', raw, re.DOTALL)
    text = match.group(1) if match else raw
    return INJECTED.sub(' ', text).strip()
