#!/usr/bin/env python3
"""End-to-end check of scripts/ablation.py with a fake client: no model is called and nothing is spent."""
import contextlib
import importlib.util
import io
import itertools
import os
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('ablation', REPO / 'scripts' / 'ablation.py')
ab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ab)

# Solves the task only when the plugin still holds the planning procedures.
FAKE = '''#!{python}
import json, os, shutil, sys
from pathlib import Path
if sys.argv[1:] == ['auth', 'status']:
    raise SystemExit(print('"loggedIn": true'))
prompt = sys.argv[sys.argv.index('-p') + 1]
case = next(p.parent for p in Path({cases!r}).glob('*/case.json') if json.loads(p.read_text())['prompt'] == prompt)
plugin = Path(sys.argv[sys.argv.index('--plugin-dir') + 1])
skill = plugin / 'skills/make-a-useful-slop'
helped = (skill / 'procedures/product-critique.md').is_file()
reply = 'done'
if helped:
    if (case / 'good').is_dir():
        shutil.copytree(case / 'good', '.', dirs_exist_ok=True)
    reply = (case / 'good-reply.txt').read_text()
assert 'MAUS_CONFIG_DIR' in os.environ and 'CLAUDECODE' not in os.environ
print(json.dumps({{'type': 'system', 'subtype': 'init', 'model': 'fake', 'plugins': [{{'name': 'make-a-useful-slop'}}]}}))
if helped:
    print(json.dumps({{'type': 'assistant', 'message': {{'content': [
        {{'type': 'tool_use', 'input': {{'file_path': str(skill / 'procedures/product-critique.md')}}}}]}}}}))
print(json.dumps({{'type': 'result', 'subtype': 'success', 'is_error': False, 'result': reply,
                  'total_cost_usd': 0.5, 'num_turns': 3}}))
'''

# The same solver behind agy's command line: event names, no price, and a quota that shrinks by 10% a run.
FAKE_AGY = '''#!{python}
import json, os, shutil, sys
from pathlib import Path
home, args = Path(os.environ['HOME']), sys.argv[1:]
assert home.name == 'agy-home' and 'GEMINI_API_KEY' not in os.environ, home
used = home / 'runs'
runs = int(used.read_text()) if used.is_file() else 0
if args == ['login', '--status']:
    raise SystemExit(0 if (home / 'signed-in').is_file() else 1)
def answer(data):
    raise SystemExit(print(json.dumps({{'command': {{'data': data}}}})))
if args[0] == 'usage':
    answer({{'groups': [{{'buckets': [{{'id': 'gemini-weekly', 'remaining_fraction': 1 - runs / 10}},
                                    {{'id': 'gemini-5h', 'remaining_fraction': 1}}]}}]}})
plugin = Path('.agents/plugins/make-a-useful-slop').resolve()
stray = [{{'name': 'someone-elses', 'path': '/elsewhere/SKILL.md'}}] if (home / 'stray').is_file() else []
if args[1] == '/skills':
    mine = [{{'name': 'make-a-useful-slop:make-a-useful-slop', 'path': str(plugin / 'skills/x/SKILL.md')}}]
    answer({{'skills': stray + (mine if plugin.is_dir() else [])}})
if args[1] == '/hooks':
    answer({{'hooks': [{{'name': 'maus-session', 'source': str(plugin / 'hooks.json')}}] if plugin.is_dir() else []}})
used.write_text(str(runs + 1))
case = next(p.parent for p in Path({cases!r}).glob('*/case.json') if json.loads(p.read_text())['prompt'] == args[1])
opened = plugin / 'skills/make-a-useful-slop/procedures/product-critique.md'
assert plugin.is_dir() and not (plugin / 'mcp_config.json').exists()
reply = 'done'
if opened.is_file():
    if (case / 'good').is_dir():
        shutil.copytree(case / 'good', '.', dirs_exist_ok=True)
    reply = (case / 'good-reply.txt').read_text()
    print(json.dumps({{'event': 'step_update', 'step_update': {{'step_type': 'tool', 'state': 'DONE', 'tool_info': {{
        'name': 'view_file', 'parameters': {{'AbsolutePath': str(opened)}}}}}}}}))
print(json.dumps({{'event': 'result', 'result': {{'status': 'SUCCESS', 'response': reply,
                  'usage': {{'total_tokens': 4000}}}}}}))
'''


def call(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = ab.main(list(argv))
    return code, out.getvalue()


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp).resolve()
    ab.OUT = tmp / 'out'
    fake = tmp / 'bin' / 'claude'
    fake.parent.mkdir()
    fake.write_text(FAKE.format(python=sys.executable, cases=str(ab.SUITE / 'cases')))
    fake.chmod(0o755)
    os.environ['PATH'] = f'{fake.parent}{os.pathsep}{os.environ["PATH"]}'
    os.environ['CLAUDECODE'] = '1'

    code, out = call('check')
    assert code == 0 and 'FAIL' not in out, out
    code, out = call('plan')
    assert code == 0 and '72 model runs' in out, out

    base = ('run', '--model', 'fake/one', '--group', 'planning', '--jobs', '1', '--run-usd', '1')
    code, out = call(*base, '--max-usd', '2')
    assert code == 0 and 'Budget reached' in out, out
    first = ab.read_rows('fake/one')
    assert 0 < len(first) < 12 and sum(r['usd'] for r in first) <= 2, out
    call(*base, '--max-usd', '100')
    rows = ab.read_rows('fake/one')
    assert len(rows) == 12 and not any(r['error'] for r in rows), rows
    assert all(all(r['checks'].values()) == (r['arm'] == 'full') for r in rows), rows

    _, out = call('report', '--model', 'fake/one')
    assert '该启动时启动：3/3' in out and '不该启动时没插手：0/3' in out, out
    planning = next(x for x in out.splitlines() if x.startswith('| 开工规划'))
    assert '| 6/6 | 0/6 |' in planning and planning.endswith('| 有用 |'), out
    assert '没测完' in out, out

    wording, ab.text_id = ab.text_id, lambda: 'new wording'
    assert ab.read_rows('fake/one') == [], 'runs of an older wording were reused'
    ab.text_id = wording

    agy = tmp / 'bin' / 'agy'
    agy.write_text(FAKE_AGY.format(python=sys.executable, cases=str(ab.SUITE / 'cases')))
    agy.chmod(0o755)
    home = tmp / 'agy-home'
    os.environ |= {'MAUS_ABLATION_AGY_HOME': str(home), 'GEMINI_API_KEY': 'must-not-leak'}
    base = ('run', '--model', 'gemini-fake', '--group', 'planning', '--jobs', '1')
    for argv, why in ((base, '--min-quota is required'), ((*base, '--min-quota', '70'), 'agy login')):
        try:
            call(*argv)
        except SystemExit as stop:
            assert why in str(stop), stop
        else:
            raise AssertionError(f'started without: {why}')
    (home / 'signed-in').touch()
    code, out = call('smoke', '--model', 'gemini-fake')
    assert code == 0 and 'FAIL' not in out and not (home / 'runs').exists(), out
    (home / 'stray').touch()
    code, out = call('smoke', '--model', 'gemini-fake')
    assert code == 1 and 'not ours: someone-elses' in out, out
    code, out = call(*base, '--min-quota', '70')
    assert 'Budget reached; 9 runs not started' in out and '70.0%' in out, out
    (home / 'runs').write_text('-20')
    call(*base, '--min-quota', '70')
    rows = ab.read_rows('gemini-fake')
    assert len(rows) == 12 and not any(r['error'] for r in rows), rows
    assert all(all(r['checks'].values()) == (r['arm'] == 'full') for r in rows), rows
    _, out = call('report', '--model', 'gemini-fake')
    assert '| 6/6 | 4k tokens / 4k tokens | 有用 |' in out, out

    # Each reduced plugin must not mention what was taken out, and the client-side hook text must not either.
    _, groups, _ = ab.load_suite()
    for target, (gid, group) in itertools.product(('claude-plugin', 'antigravity'), groups.items()):
        root = ab.arm_root(tmp / target, group, 'without', target)
        plugin = root / 'market' / 'make-a-useful-slop'
        texts = [p for p in [*plugin.rglob('*.md'), root / 'rt/lib/handoff_core.py']
                 if 'resources' not in p.relative_to(root).parts]
        for name in group['procedures']:
            left = [str(p.relative_to(root)) for p in texts
                    if ab.re.search(rf'(?<![\w-]){name}\.md', p.read_text(encoding='utf-8'))]
            assert not left, (gid, name, left)
        kept = {p.stem for p in (plugin / 'skills/make-a-useful-slop/procedures').glob('*.md')}
        assert kept == {p.stem for p in ab.PROCEDURES.glob('*.md')} - set(group['procedures'])
        compile((root / 'rt/lib/handoff_core.py').read_text(encoding='utf-8'), 'handoff_core.py', 'exec')

yes, no = [True], [False]
assert ab.verdict(yes * 6, no * 6, 1) == '有用' and ab.verdict(no * 6, yes * 6, 1) == '帮倒忙'
assert ab.verdict(yes * 6, yes * 6, 1).startswith('没看出差别') and ab.verdict(yes * 6, yes * 5 + no, 1).startswith('看不出')
assert ab.verdict(yes * 6, no * 6, 0) == '没触发' and ab.verdict(yes, [], 1) == '没测完'
assert [ab.compare_runs(*c) for c in ((3, 3, 0, 3), (0, 3, 3, 3), (3, 3, 1, 3), (3, 3, 3, 3), (2, 2, 2, 2), (0, 0, 1, 3))] \
    == ['useful', 'harmful', 'unsure', 'same', 'unsure', 'untested']
print('ok')
