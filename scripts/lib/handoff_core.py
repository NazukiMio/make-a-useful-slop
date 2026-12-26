import hashlib
import importlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

_LIB = Path(__file__).resolve().parent
sys.path += [str(_LIB.parent / 'guardrails'), str(_LIB.parents[1] / 'src/guardrails')]
_messages = importlib.import_module('messages')
snapshot = importlib.import_module('snapshot')
config_dir, read_prefs, msg = _messages.config_dir, _messages.read_prefs, _messages.msg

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
WITHOUT_RECORDS = snapshot.WITHOUT_RECORDS
GOAL_STATE_FILE = 'artifacts/goal-state.json'
ONE_SHOT_FILES, ONE_SHOT_LINES = 5, 150
ONE_SHOT = ('First decide whether the request is a one-shot job: you can finish it and see it work in this turn (a small fix, a small '
            'script or tool, a small feature in a small project), and it does not touch logins, permissions, payments, other people\'s '
            'data, public writes, or deleting or converting stored data. If so, do it directly without MAUS: do not load the skill, ask no setup '
            'questions, write no MAUS files, run no maus-gate verify and no independent review. Otherwise, or when the user asks for MAUS, a review or an audit, ')



def run(cwd, args, *, input_text=None):
    return subprocess.run(
        args, cwd=cwd, input=input_text, capture_output=True, text=True, timeout=4, check=False,
    )


def git(cwd, *args):
    return run(cwd, ['git', '--no-optional-locks', *args])


def local_file(path):
    return path.is_file() and path.resolve() == path


def prefs_path():
    return config_dir() / 'prefs.json'


def habits_path():
    return config_dir() / 'habits.json'


LANG_NAMES = {'zh': 'Chinese', 'en': 'English', 'ja': 'Japanese', 'ko': 'Korean'}
# The language line is said twice, in the target language and in English: English alone let replies drift after compaction.
LANG_NATIVE = {
    'zh': ('始终用中文回复用户，包括对话被压缩之后、用户只发了按钮上的英文字（如 Commit）的时候；'
           '用户明确要求换语言时照做，并把 prefs.json 的 lang 改成新语言。'),
    'ja': '会話が圧縮された後も、常に日本語で返信してください。',
    'ko': '대화가 압축된 뒤에도 항상 한국어로 답변하세요. ',
}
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
        base = lang.split('-')[0].lower()
        return (f'Reply language={lang}: {LANG_NATIVE.get(base, "")}'
                f'Always reply to the user in {LANG_NAMES.get(base, lang)}, even after compaction or when their message is only '
                'an English button label, unless they ask to switch; then update `lang` in prefs.json. ')
    return ''


REFRAME_LINE = 'open the reply with it in one line ("Understood as: ...", in the reply language), without explaining the terms'
REFRAME_SHOW = {
    'hidden': 'keep the restatement to yourself, out of the reply',
    'line': REFRAME_LINE,
    'confirm': (REFRAME_LINE + '; if the request is vague and different readings would give different results, stop and wait for '
                'the user to confirm that line before acting'),
}


def reframe_context(prefs):
    rf = prefs.get('reframe')
    if not isinstance(rf, dict) or rf.get('on') is not True:
        return ''
    show = REFRAME_SHOW.get(rf.get('show'), REFRAME_SHOW['line'])
    return (' Reframe is on: before acting on a new request, restate it in the smallest, most accurate technical terms, '
            f'then plan, build and verify against that; {show}. '
            'No inflated terms, no change of scope, and still challenge wrong premises.')



def ambition_context(prefs):
    mode = str((prefs or {}).get('ambition') or 'base').strip().lower()
    if mode in ('boost', 'wild'):
        return (' Ambition operators are on: pick concrete, verifiable ones from procedures/ambition-boost.md (delete half the code, '
                'attack invariants, single-metric loop, worktree race). A read-only hard verifier must exist first; safety and gates stay as they are.')
    return ''


def git_workflow_context(prefs):
    raw_bp = str((prefs or {}).get('branch_policy') or 'major').strip().lower()
    bp = raw_bp if raw_bp in BRANCH_POLICIES else 'major'
    # Knobs inject only when the user moved them off the default ('major' = the model's own judgment).
    parts = []
    if bp == 'always':
        parts.append(' Branching=always: switch to a new branch before changing code, except for one-line copy edits.')
    elif bp == 'off':
        parts.append(' Branching=off: do not open branches on your own, except for core architecture changes: say so and branch first, '
                     'unless the user explicitly wants the current branch.')
    if (prefs or {}).get('auto_commit_non_main') is True:
        parts.append(' Auto-commit off main is on: when the branch is not main/master, verification passed and no unrelated files are mixed in, '
                     'commit this turn\'s changes before delivery (never skip pre-commit, never push).')
    return ''.join(parts)


def report_context():
    prefs = read_prefs()
    tier, ask = prefs.get('report'), prefs.get('ask')
    ask_note = '; asking=thorough' if ask == 'thorough' else ''
    rf = reframe_context(prefs)
    amb = ambition_context(prefs)
    git_wf = git_workflow_context(prefs)
    self_ev = 'Text for the user must stand on its own: name the object, the action and the result, with no need to look back.'
    if tier in REPORT_TIERS:
        return f' Report style={tier}{ask_note} (see onboarding.md). {self_ev}' + rf + amb + git_wf
    return f' Report style not chosen: settle it per onboarding.md; until then use plain words{ask_note}. {self_ev}' + rf + amb + git_wf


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


def same_work(repo, old, new):
    """True when two commits differ at most in MAUS's own records, so a result for one still holds for the other."""
    if not old or not new:
        return False
    return old == new or git(repo, 'diff', '--quiet', old, new, '--', *WITHOUT_RECORDS).returncode == 0


def review_recorded(repo, content, clean):
    """A review counts for the exact files it saw. One that only names a commit counts once nothing is left uncommitted."""
    path = repo / REVIEW_FILE
    if not local_file(path):
        return False
    try:
        data = json.loads(path.read_text(encoding='utf-8')[:65_536])
    except (OSError, ValueError):
        return False
    if not isinstance(data, dict):
        return False
    if data.get('content_id'):
        return data['content_id'] == content
    reviewed = data.get('head_sha')
    return clean and isinstance(reviewed, str) and re.fullmatch(r'[0-9a-f]{7,64}', reviewed) is not None \
        and same_work(repo, reviewed, git(repo, 'rev-parse', '--verify', '-q', 'HEAD').stdout.strip())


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


def failed(code):
    return msg('turn.fail', reason=msg(f'turn.{code}'))


def load_line(details, skill):
    """Session-start pointer to the skill. Strict projects chose full checks for every change, so they get no one-shot exit."""
    rest = f"load skill {skill} for planning, coding, or review"
    return rest[0].upper() + rest[1:] if details['level'] == 'strict' else ONE_SHOT + rest


def one_shot_sized(repo, start, high_risk):
    """Everything not yet verified is small: counted from the last verified commit, so small turns cannot pile up unseen."""
    base = start.get('head') if isinstance(start, dict) else ''
    try:
        report = json.loads((repo / REPORT).read_text(encoding='utf-8')) if local_file(repo / REPORT) else {}
        verified = report.get('head_sha') if report.get('overall_pass') is True else ''
        if not verified and report.get('checks_passed') is True:
            verified = snapshot.commit_with(repo, report.get('content_id'), report.get('head_sha'))
    except (OSError, ValueError, AttributeError):
        return False
    if isinstance(verified, str) and re.fullmatch(r'[0-9a-f]{40,64}', verified) \
            and git(repo, 'merge-base', '--is-ancestor', verified, 'HEAD').returncode == 0:
        base = verified
    if not base:
        base = git(repo, 'hash-object', '-t', 'tree', '/dev/null').stdout.strip()
    diff = git(repo, 'diff', '--numstat', '--no-renames', '--no-ext-diff', '-z', base, '--', *CODE_PATHSPECS)
    others = git(repo, 'ls-files', '-o', '--exclude-standard', '-z', '--', *CODE_PATHSPECS)
    if diff.returncode != 0 or others.returncode != 0:
        return False
    names, lines = [], 0
    for row in filter(None, diff.stdout.split('\0')):
        added, removed, name = row.split('\t', 2)
        if not (added.isdigit() and removed.isdigit()):
            return False
        names.append(name)
        lines += int(added) + int(removed)
    for name in filter(None, others.stdout.split('\0')):
        names.append(name)
        if len(names) > ONE_SHOT_FILES:
            return False
        try:
            path = repo / name
            if path.is_symlink() or path.stat().st_size > 100_000:
                return False
            lines += path.read_bytes().count(b'\n') + 1
        except OSError:
            return False
    return len(names) <= ONE_SHOT_FILES and lines <= ONE_SHOT_LINES \
        and not any(high_risk and high_risk_rule(high_risk, name) for name in names)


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
        return failed('policy')
    modules = details['modules']
    if 'delivery' in modules:
        state, message = check_report(repo, details['level'], guardrails_dir)
        if state == 'unverified' and details['level'] != 'strict' \
                and one_shot_sized(repo, registration.get('start'), details['high_risk_paths']):
            return None
        if state in ('unverified', 'failed'):
            return msg('turn.fail', reason=message)
    if 'review' in modules:
        if 'delivery' not in modules and details['level'] != 'strict' \
                and one_shot_sized(repo, registration.get('start'), details['high_risk_paths']):
            return None
        clean = not git(repo, 'status', '--porcelain', '--', *WITHOUT_RECORDS).stdout
        if not review_recorded(repo, snapshot.content_id(repo, timeout=20), clean):
            missing = msg('turn.no_review' if clean else 'turn.no_review_yet', file=REVIEW_FILE)
            return _messages.sentences(message, missing) if 'delivery' in modules else missing
    return message if 'delivery' in modules else None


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


GUARDED_MARKS = (POLICY_REL, '.maus/profile', '.maus/manifest.sha256', '.maus/gate2.sha')


def guarded_without_git(cwd):
    """guarded_repo from files alone, for when git does not answer in time."""
    for folder in [Path(cwd).resolve(), *Path(cwd).resolve().parents]:
        if (folder / '.git').exists():
            return any(os.path.lexists(folder / rel) for rel in (*GUARDED_MARKS, '.guardrails'))
    return False


def guarded_repo(cwd):
    if cwd is None:
        return None
    repo = git_root(cwd)
    if repo is None:
        return None
    for rel in GUARDED_MARKS:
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
    name = msg(f"tier.{details['tier']}")
    text = f"tier={details['tier']} (call it \"{name}\" to the user, level={details['level']}); automatic modules={','.join(details['modules']) or 'none'}"
    if details.get('manual'):
        text += f"; only when the user asks={','.join(details['manual'])}"
    if details['high_risk_paths']:
        text += f"; high_risk={details['high_risk_paths']}"
    if 'gate' not in details['modules']:
        text += ' (note: gate is off, so commits are not checked)'
    return text + '. Skip modules that are off. If the user wants a change, edit .maus/policy.json per onboarding.md and log it in decisions.md.'


HIGH_RISK_NOTE = ('MakeAUsefulSlop: {rel} is on a high-risk path ({rule}). Make the smallest change, run maus-gate verify after it, and get an '
                  'independent review before delivery. Use only the vendor\'s own model connection for this step, not a third-party endpoint.')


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


POLICY_BROKEN = ('MakeAUsefulSlop: this repository uses the gate, but .maus/policy.json is missing or invalid, so commits will be blocked. '
                 'Fix it first, per onboarding.md in the make-a-useful-slop skill.')
POLICY_OLD = ('MakeAUsefulSlop: this repository still has the old config ({old}), which the gate no longer reads, so commits will be blocked. '
              'Ask the user to run maus-gate migrate (or /maus-upgrade) once to move to .maus/policy.json.')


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
            return msg('turn.gate_older', ours=ours, need=req)
        return ''
    if not os.path.lexists(repo / POLICY_REL) and local_file(repo / '.guardrails/VERSION'):
        theirs = gate_version(repo / '.guardrails')
        if ours != theirs:
            return msg('turn.gate_differs', theirs=theirs, ours=ours)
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
    """(state, text): passed = checked and committed, ready = checked but not committed, unverified = no result for
    these files, failed = the result says no."""
    status = git(repo, 'status', '--porcelain', '--untracked-files=normal', '--', *WITHOUT_RECORDS)
    if status.returncode != 0:
        return 'failed', msg('turn.git_status')
    clean = not status.stdout
    head = git(repo, 'rev-parse', '--verify', 'HEAD')
    if head.returncode != 0:
        return 'unverified', msg('turn.no_commit')
    report_path = repo / REPORT
    if not report_path.exists() and not report_path.is_symlink():
        return 'unverified', msg('turn.report_missing', file=REPORT)
    if not local_file(report_path):
        return 'failed', msg('turn.report_not_file', file=REPORT)
    with report_path.open(encoding='utf-8') as report_file:
        contents = report_file.read(1_048_577)
    if len(contents) > 1_048_576:
        return 'failed', msg('turn.report_too_big', file=REPORT)
    schema = guardrails_dir / 'verify-report.schema.json'
    contents = accept_legacy_schema(contents, schema_version(schema))
    validation = run(
        repo,
        ['bash', '-c', 'source "$1" && validate_report_schema "$2" /dev/fd/3 3<&0', '_',
         guardrails_dir / 'lib.sh', schema],
        input_text=contents,
    )
    if validation.returncode != 0:
        return 'failed', _messages.sentences(msg('turn.report_schema', file=REPORT, version=schema_version(schema)),
                                             version_drift(repo, guardrails_dir))
    report = json.loads(contents)
    checked = report.get('content_id')
    now = snapshot.content_id(repo, timeout=20) if checked else ''
    if now and now != checked:
        changed = snapshot.changed_since(repo, checked, timeout=20)
        return 'unverified', msg('turn.changed', files=_messages.listed(changed)) if changed else msg('turn.report_old')
    if not now and not (clean and report['worktree_clean'] and same_work(repo, report['head_sha'], head.stdout.strip())):
        return 'unverified', msg('turn.report_old')
    if report['profile_level'] != profile:
        return 'failed', msg('turn.report_level')
    passed = report.get('checks_passed', report['overall_pass'])
    if not report['checks_declared'] and not passed:
        return 'failed', msg('turn.no_checks')
    broken = [c['command'] for c in report['checks'] if c['exit'] != 0]
    if broken:
        return 'failed', msg('turn.checks_failed' if len(broken) > 1 else 'turn.check_failed', command=broken[0], count=len(broken))
    if not passed:
        return 'failed', msg('turn.not_passed')
    if not clean:
        return 'ready', msg('turn.ready', count=len(snapshot.uncommitted(repo)))
    if not report['overall_pass'] and (report['gate2_sha'] or profile == 'strict'):
        return 'unverified', msg('turn.sealed_commit')
    return 'passed', msg('turn.pass')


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
    parts = ['this project'] if is_project else []
    if tags:
        parts.append(','.join(tags))
    elif item.get('trigger'):
        parts.append(str(item['trigger']))
    if scale and scale != 'any':
        parts.append(scale)
    label = '·'.join(parts) or 'general'
    rule = re.sub(r'\s+', ' ', str(item.get('rule') or '')).strip()[:200]
    return f'- [{label}] {rule}'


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
    if not isinstance(tier, str) or f'tier.{tier}' not in _messages.MESSAGES:
        return ''
    return (f'The user picked tier={tier} ("{msg(f"tier.{tier}")}") for this project in MAUS Studio (recorded in .maus/requested-tier.json). '
            'Before other work, tell them per onboarding.md which files will change and get their confirmation; delete that file once '
            'it is applied or the user cancels.')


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
    return (f"Plans in progress: {', '.join(active)} (read first, update status as "
            'stages finish, keep docs/INDEX.md current).')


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
    return (f'Waiting for a stronger model: docs/spec/impossible.md ({open_n} open; read or write it only when the user asks for a retest '
            'or you hit the same limit).')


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
    joined = '; '.join(items)[:180]
    return (f'Out of scope (docs/spec/01-scope.md): {joined} (check this before adding features or panels; /maus-critique does a full review).')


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
        'MakeAUsefulSlop scope reminder (ignore it for a one-shot job): this turn adds a feature or expands the UI. Before writing code, check the real need per '
        'procedures/product-critique.md and the frozen scope in docs/spec/01-scope.md (/maus-critique does a full review).'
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
        blocks.append('<maus-profile>\nThe user\'s standing habits, global and for this project. Follow them where their tags and scale fit:\n' + joined + '\n</maus-profile>')

    if prov.get('mode') == 'external' and prov.get('tool_name'):
        tname = str(prov['tool_name']).strip()[:60]
        rname = Path(repo).name if repo else 'global'
        blocks.append(
            f'External memory={tname}: look preferences up with memory_search first (keywords MAUS偏好 / {rname}). '
            f'After a confirmed save, also sync it with memory_remember (prefix [MAUS全局偏好] or [MAUS项目偏好:{rname}]); if unavailable, '
            'fall back to the local JSON silently.'
        )
    return (' ' if blocks else '') + '\n'.join(blocks)


def _extract_user_prose(raw):
    if not isinstance(raw, str):
        return ''
    match = re.search(r'<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>', raw, re.DOTALL)
    text = match.group(1) if match else raw
    return INJECTED.sub(' ', text).strip()
