"""People see one language. The table is complete, no text for people is hard-coded, and English shows no Chinese."""
import ast
import importlib.util
import json
import os
import re
import string
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1]).resolve()
CJK = re.compile('[\u3000-\u303f\u4e00-\u9fff\uff00-\uffef]')
TOOLS = REPO / 'skills/make-a-useful-slop/tools'
GUARDRAILS = REPO / 'src/guardrails'
# Patterns that recognise Chinese input, keys already stored in external memory, and the reply-language line.
READS_CHINESE = {
    'spokesperson.py': {'[「『', '」』'},
    'handoff_core.py': {'状态', '(?:新增|加)', '大改架构', '冻结', '始终用中文回复', 'MAUS偏好', 'MAUS全局偏好', '日本語'},
    'structure_check.py': {'无', '（共用）', '(共用)', '共用', '[,，、]', '｜', '主模块', '模块', '目录'},
}
FILES = [
    *(REPO / 'scripts/lib' / name for name in ('handoff_core.py', 'policy.py', 'commit_guard.py', 'sessions.py', 'launcher.py', 'runtime_bridge.py')),
    REPO / 'scripts/claude-plugin/hooks/maus_hook.py', REPO / 'scripts/claude-plugin/mcp/host_adapter.py',
    REPO / 'scripts/codex-plugin/hooks/handoff.py', REPO / 'scripts/antigravity-plugin/hooks/maus_hook.py',
    *(TOOLS / f'{name}.py' for name in ('spokesperson', 'profile_bundle', 'issue_report', 'prompt_structure_check',
                                       'structure_check', 'review_pack', 'ui_artboard')),
    GUARDRAILS / 'freeze.py',
]


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def fields(text):
    return sorted({name for _, name, _, _ in string.Formatter().parse(text) if name})


messages = load(GUARDRAILS / 'messages.py', 'messages')
for code, pair in messages.MESSAGES.items():
    zh, en = pair
    assert zh.strip() and en.strip() and not CJK.search(en), code
    assert fields(zh) == fields(en), (code, fields(zh), fields(en))

groups = '|'.join({c.split('.')[0] for c in messages.MESSAGES})
used = set()
for path in FILES:
    source = path.read_text(encoding='utf-8')
    used |= set(re.findall(rf"'((?:{groups})\.\w+)'", source))
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and CJK.search(node.value):
            assert any(part in node.value for part in READS_CHINESE.get(path.name, ())), (path.name, node.lineno, node.value[:80])
for path in ('maus-gate', 'reseal.sh'):
    used |= set(re.findall(r'\bsay ((?:gate|reseal)\.(?!sh\b)\w+)', (GUARDRAILS / path).read_text(encoding='utf-8')))
unknown = used - {'prefs.json', 'reseal.sh'} - set(messages.MESSAGES)
assert not unknown, sorted(unknown)

pane = (REPO / 'scripts/claude-plugin/hooks/register.jsx').read_text(encoding='utf-8')
start = pane.index('const WORDS = {')
words, rest = pane[start:pane.index('\n}\n', start)], pane[:start] + pane[pane.index('\n}\n', start):]
rows = re.findall(r"^  (\w+): \['(.+?)', '(.+?)'\],$", words, re.MULTILINE)
assert len(rows) == len(words.splitlines()) - 1 and all(not CJK.search(en) for _, _, en in rows), rows
assert set(re.findall(r"\bw\('(\w+)'\)", rest)) == {key for key, _, _ in rows}
code = re.sub(r'^\s*//.*$', '', rest, flags=re.MULTILINE).replace('未知工具|', '')
assert not CJK.search(code), CJK.search(code)

with tempfile.TemporaryDirectory() as tmp:
    prefs = Path(tmp) / 'prefs.json'
    os.environ['MAUS_CONFIG_DIR'] = tmp
    for lang, want in (('zh', 'zh'), ('zh-TW', 'zh'), ('ZH-cn', 'zh'), ('en', 'en'), ('ja', 'en'), ('', 'en'), (5, 'en')):
        prefs.write_text(json.dumps({'lang': lang}), encoding='utf-8')
        assert messages.ui_lang() == want, (lang, messages.ui_lang())
    prefs.unlink()
    assert messages.ui_lang() == 'en'
    prefs.write_text('{broken', encoding='utf-8')
    assert messages.ui_lang() == 'en'

    sys.path.insert(0, str(REPO / 'scripts/lib'))
    policy = load(REPO / 'scripts/lib/policy.py', 'policy')
    commands = ('git commit --no-verify -m x', 'git commit -n -m x', 'maus-gate reseal', 'maus-gate uninstall', 'cat .env',
                'maus-gate grant secret', 'maus-gate thaw', 'cat docs/spec/deferred.md', 'echo x > ruff.toml',
                'git config core.hooksPath x', 'git -c core.hooksPath=x commit -m x')
    board = load(TOOLS / 'ui_artboard.py', 'ui_artboard')
    drafts = Path(tmp) / 'drafts'
    drafts.mkdir()
    (drafts / 'draft-1.html').write_text('<!doctype html><title>One</title><p>x</p>', encoding='utf-8')
    core = load(REPO / 'scripts/lib/handoff_core.py', 'handoff_core')
    details = {'tier': 'heavy', 'level': 'strict', 'modules': ['delivery'], 'manual': ['review'], 'high_risk_paths': 'src/**'}
    everything = {'report': 'plain', 'ask': 'thorough', 'reframe': {'on': True, 'show': 'confirm'}, 'ambition': 'boost',
                  'branch_policy': 'off', 'auto_commit_non_main': True}
    for lang, native in (('zh', '始终用中文'), ('ja', '日本語'), ('en', '')):
        prefs.write_text(json.dumps({**everything, 'lang': lang}), encoding='utf-8')
        line = core.language_line()
        assert native in line and f'Always reply to the user in {core.LANG_NAMES[lang]}' in line, line
        assert lang == 'zh' or not re.search('始终|用户', line), line
        injected = core.report_context() + core.policy_summary(details).replace('"严格"', '')
        assert not CJK.search(injected) and 'gate is off' in injected, injected
    for lang, chinese in (('en', False), ('zh', True)):
        prefs.write_text(json.dumps({'lang': lang}), encoding='utf-8')
        for command in commands:
            decision = policy.shell_decision(command, set())
            assert decision, command
            said = policy.without_dialog(decision)[1]
            assert bool(CJK.search(said)) is chinese, (lang, command, said)
        shown = subprocess.run([sys.executable, '-I', '-B', str(GUARDRAILS / 'messages.py'), 'gate.granted', 'scope=secret',
                                'until=12:00'], capture_output=True, text=True, check=True).stdout
        assert 'secret' in shown and bool(CJK.search(shown)) is chinese, shown
        page = board.build_drafts_board_html(drafts, title='Shop', domain='Orders')
        assert bool(CJK.search(page)) is chinese and f'<html lang="{lang}"' in page, CJK.search(page)
        repo = Path(tmp) / f'repo-{lang}'
        repo.mkdir()
        (repo / 'a.html').write_text('<p>x</p>', encoding='utf-8')
        subprocess.run(['git', 'init', '-q', str(repo)], check=True)
        arch = subprocess.run([sys.executable, '-I', '-B', str(TOOLS / 'structure_check.py'), '--repo', str(repo)],
                              capture_output=True, text=True, check=False)
        assert arch.returncode == 2 and bool(CJK.search(arch.stdout)) is chinese, arch.stdout + arch.stderr
print('ok')
