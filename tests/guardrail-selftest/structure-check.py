import json
import os
import subprocess
import sys
import time
from pathlib import Path

script = Path(sys.argv[1]).resolve()
sandbox = Path(sys.argv[2]).resolve() / 'structure-check'
sandbox.mkdir(parents=True, exist_ok=True)
os.environ['MAUS_CONFIG_DIR'] = str(sandbox / 'config')
(sandbox / 'config').mkdir(exist_ok=True)
(sandbox / 'config/prefs.json').write_text('{"lang": "zh"}')
counter = [0]


def table(features, dirs):
    rows = '\n'.join(f'| {f} | {m} | {u} |' for f, m, u in features)
    drows = '\n'.join(f'| {m} | {d} |' for m, d in dirs)
    return (f'# 02-arch\n\n## 功能—模块表\n| 功能 | 主模块 | 也会用到 |\n| :--- | :--- | :--- |\n{rows}\n\n'
            f'## 模块—目录\n| 模块 | 目录 |\n| :--- | :--- |\n{drows}\n')


def repo(arch, files=None):
    counter[0] += 1
    root = sandbox / f'r{counter[0]}'
    root.mkdir()
    subprocess.run(['git', 'init', '-q', str(root)], check=True)
    (root / 'docs/spec').mkdir(parents=True)
    (root / 'docs/spec/02-arch.md').write_text(arch, encoding='utf-8')
    for rel, text in (files or {}).items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding='utf-8')
    return root


def run(root, *args, code=0):
    result = subprocess.run([sys.executable, str(script), '--repo', str(root), *args],
                            capture_output=True, text=True, check=False)
    assert result.returncode == code, (result.returncode, result.stdout, result.stderr)
    return json.loads(result.stdout)


TWO = [('记一笔账', '录入', '—'), ('数据能保存下来', '存储', '—')]
TWO_DIRS = [('录入', 'src/app/entry/**'), ('存储', 'src/app/store/**')]

out = run(repo(table(TWO, TWO_DIRS)))
assert out['mode'] == 'design' and out['verdict'] == 'independent', out

out = run(repo(table([('记一笔账', '录入', '存储'), ('数据能保存下来', '存储', '—')], TWO_DIRS)))
assert out['verdict'] == 'ordered' and out['order'] == ['存储', '录入'], out

out = run(repo(table([('记一笔账', '录入', '存储'), ('数据能保存下来', '存储', '录入')], TWO_DIRS)))
assert out['verdict'] == 'tangled' and out['cycles'] == [['存储', '录入']], out

py_cycle = repo(table(TWO, TWO_DIRS), {
    'src/app/__init__.py': '',
    'src/app/entry/__init__.py': '',
    'src/app/entry/form.py': 'import os\nfrom app.store import save\n',
    'src/app/store/__init__.py': 'from ..entry import form\n\n\ndef save():\n    return form\n',
    'tests/test_form.py': 'from app.entry import form\n',
})
out = run(py_cycle)
assert out['mode'] == 'code' and out['verdict'] == 'tangled' and out['cycles'] == [['存储', '录入']], out
assert {(d['from'], d['to']) for d in out['drift']['code_only']} == {('录入', '存储'), ('存储', '录入')}, out
assert out['coverage']['source_files'] == 4 and not out['unresolved'], out

FOUR = [('看月报', '报表', '—'), ('导出 CSV', '导出', '—')]
js_cycle = repo(table(FOUR, [('报表', 'src/report/**'), ('导出', 'src/export/**')]), {
    'tsconfig.json': '{\n  // Next.js style\n  "compilerOptions": {"paths": {"@/*": ["./src/*"]},},\n}\n',
    'src/report/index.ts': "import { run } from '@/export/run'\nimport './report.css'\nexport const r = run\n",
    'src/export/run.ts': "import { r } from '../report'\nimport { fmt } from './fmt.js'\nexport const run = () => r\n",
    'src/export/fmt.ts': "import React from 'react'\nexport const fmt = 1\n",
})
out = run(js_cycle)
assert out['verdict'] == 'tangled' and out['cycles'] == [['导出', '报表']], out
assert not out['unresolved'], out

js_alias_missing = repo(table(FOUR, [('报表', 'src/report/**'), ('导出', 'src/export/**')]), {
    'src/report/index.ts': "import { run } from '@/export/run'\n",
    'src/export/run.ts': 'export const run = 1\n',
})
out = run(js_alias_missing)
assert out['verdict'] == 'incomplete' and out['unresolved'][0]['import'] == '@/export/run', out

transitive = repo(table([('记一笔账', '录入', '—'), ('数据能保存下来', '存储', '—')],
                        [('录入', 'src/app/entry/**'), ('存储', 'src/app/store/**'), ('（共用）', 'src/app/utils/**')]), {
    'src/app/__init__.py': '',
    'src/app/entry/form.py': 'from app.utils import fmt\n',
    'src/app/utils/fmt.py': 'from app.store import db\n',
    'src/app/store/db.py': 'X = 1\n',
})
out = run(transitive)
assert out['verdict'] == 'incomplete' and out['coverage']['unmapped'] == 1, out
edge = out['edges'][0]
assert (edge['from'], edge['to']) == ('录入', '存储') and '经由 src/app/utils/fmt.py' in edge['evidence'], out
(transitive / 'src/app/__init__.py').unlink()
out = run(transitive)
assert out['verdict'] == 'ordered' and out['order'] == ['存储', '录入'], out

nested = repo(table([('记一笔账', '录入', '—'), ('数据能保存下来', '存储', '—')],
                    [('录入', 'src/**'), ('存储', 'src/store/**')]), {
    'src/form.py': 'from store import db\n',
    'src/store/db.py': 'X = 1\n',
})
out = run(nested)
assert out['verdict'] == 'ordered' and not out['ambiguous'] and out['coverage']['mapped'] == 2, out

sparse_files = {f'scripts/s{i}.py': 'X = 1\n' for i in range(4)}
sparse_files['src/app/entry/a.py'] = 'X = 1\n'
out = run(repo(table(TWO, TWO_DIRS), sparse_files))
assert out['verdict'] == 'incomplete' and out['coverage']['unmapped_ratio'] > 0.3, out

stale = repo(table([('记一笔账', '录入', '存储'), ('数据能保存下来', '存储', '录入')], TWO_DIRS), {
    'src/app/entry/a.py': 'X = 1\n', 'src/app/store/b.py': 'Y = 2\n',
})
out = run(stale)
assert out['verdict'] == 'independent' and len(out['drift']['table_only']) == 2, out

go_cycle = repo(table([('下单', '订单', '—'), ('付款', '支付', '—')], [('订单', 'order/**'), ('支付', 'pay/**')]), {
    'go.mod': 'module example.com/shop\n\ngo 1.22\n',
    'order/order.go': 'package order\n\nimport (\n\t"fmt"\n\tp "example.com/shop/pay"\n)\n\nvar _ = fmt.Sprint(p.X)\n',
    'pay/pay.go': 'package pay\n\nimport "example.com/shop/order"\n\nvar X = order.Y\n',
    'pay/pay_test.go': 'package pay\n',
})
out = run(go_cycle)
assert out['verdict'] == 'tangled' and out['cycles'] == [sorted(['订单', '支付'])] and out['coverage']['source_files'] == 2, out

py_local_missing = repo(table(TWO, TWO_DIRS), {
    'src/app/entry/a.py': 'from app.store import nope\nfrom . import gone\n',
    'src/app/store/__init__.py': '',
})
out = run(py_local_missing)
assert out['verdict'] == 'incomplete' and out['unresolved_count'] >= 1, out

for features, dirs, needle in (
    ([(f'功能{i}', f'模块{i}', '—') for i in range(8)], [(f'模块{i}', f'm{i}/**') for i in range(8)], '最多 7 行'),
    ([('甲', '录入', '—'), ('乙', '录入', '—')], [('录入', 'a/**')], '只能当一个功能'),
    ([('甲', '录入', '报表')], [('录入', 'a/**')], '不是表里任何功能的主模块'),
    (TWO, [*TWO_DIRS, ('工具', 'src/utils/**')], '共用目录'),
    (TWO, [('录入', './src/**'), ('存储', 'src/store/**')], '仓库相对路径'),
    (TWO, [('录入', 'src/**')], '没有在模块—目录表里写目录'),
):
    out = run(repo(table(features, dirs)), code=2)
    assert out['verdict'] == 'table_error' and any(needle in e for e in out['errors']), (needle, out)
out = run(repo('# 02-arch\n没有表\n'), code=2)
assert '功能—模块表' in out['errors'][0], out

AB = [('甲', 'A', '—'), ('乙', 'B', '—')]


def ab(dirs, files):
    return run(repo(table(AB, dirs), files))


out = ab([('A', 'a'), ('B', 'b')], {'a/x.py': 'from b import y\n', 'b/y.py': 'from a import x\n'})
assert out['verdict'] == 'tangled', ('plain directory globs', out)

out = ab([('A', 'backend/app/a/**'), ('B', 'backend/app/b/**')], {
    'backend/app/a/x.py': 'from app.b import y\n', 'backend/app/b/y.py': 'from app.a.x import f\n'})
assert out['verdict'] == 'tangled', ('python root outside src', out)

out = ab([('A', 'svc/a/**'), ('B', 'svc/b/**')], {
    'svc/go.mod': 'module example.com/svc\n',
    'svc/a/a.go': 'package a\n\nimport (\n\t// fallback (old)\n\t"example.com/svc/b"\n)\n\nvar _ = b.X\n',
    'svc/b/b.go': 'package b\n\nimport "example.com/svc/a"\n\nvar X = a.Y\n'})
assert out['verdict'] == 'tangled', ('nested go.mod and comment with paren', out)

for alias in ('@app', '@'):
    tsconfig = ('{\n  "$schema": "https://json.schemastore.org/tsconfig",\n  /* base */\n'
                f'  "compilerOptions": {{"baseUrl": ".", "paths": {{"{alias}/*": ["src/*"]}}}},\n'
                '  "include": ["src/**/*.ts"],\n}\n')
    out = ab([('A', 'src/a/**'), ('B', 'src/b/**')], {
        'tsconfig.json': tsconfig,
        'src/a/x.ts': f"import {{ y }} from '{alias}/b/y'\n",
        'src/b/y.ts': f"import {{ x }} from '{alias}/a/x'\nexport const y = x\n"})
    assert out['verdict'] == 'tangled' and not out['unresolved'], (f'tsconfig with $schema and include ({alias})', out)

out = ab([('A', 'apps/web/src/a/**'), ('B', 'apps/web/src/b/**')], {
    'tsconfig.base.json': '{"compilerOptions": {"paths": {"~/*": ["./apps/web/src/*"]}}}',
    'apps/web/tsconfig.json': '{"extends": "../../tsconfig.base.json"}',
    'apps/web/src/a/x.ts': "import { y } from '~/b/y'\n",
    'apps/web/src/b/y.ts': "import { x } from '~/a/x'\n"})
assert out['verdict'] == 'tangled', ('nearest tsconfig with extends', out)

out = ab([('A', 'src/spec/**'), ('B', 'src/b/**')], {
    'src/spec/x.py': 'from src.b import y\n', 'src/b/y.py': 'from src.spec import x\n'})
assert out['verdict'] == 'tangled', ('module folder named like a skipped dir', out)

out = ab([('A', 'packages/a/**'), ('B', 'packages/b/**')], {
    'packages/a/package.json': '{"name": "@me/a", "main": "src/index.js"}',
    'packages/a/src/index.ts': "import { y } from '@me/b'\nexport const x = 1\n",
    'packages/b/package.json': '{"name": "@me/b"}',
    'packages/b/index.ts': "import { x } from '@me/a'\nexport const y = x\n"})
assert out['verdict'] == 'tangled', ('workspace packages', out)

out = ab([('A', 'a/**'), ('B', 'b/**')], {
    'a/x.ts': "// old: import { y } from '../b/y'\n/* import '../b/y' */\nexport const s = 'http://x//y'\n",
    'b/y.ts': "import { s } from '../a/x'\nimport logo from './logo.svg?url'\nimport V from './V.vue'\n"})
assert out['verdict'] == 'ordered' and not out['unresolved'], ('comments and assets', out)

out = ab([('A', 'a/**'), ('B', 'b/**')], {
    'a/x.ts': "import type { Y } from '../b/y'\nexport type X = Y\n",
    'b/y.ts': "import { x } from '../a/x'\nexport type Y = 1\n",
    'a/p.py': 'from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from b import q\n',
    'b/q.py': 'from a import p\n'})
assert out['verdict'] == 'ordered' and [(e['from'], e['to']) for e in out['type_only_edges']] == [('A', 'B')], (
    'type-only imports', out)

out = ab([('A', 'a/**'), ('B', 'b/**')], {'a/x.py': 'X = 1\n'})
assert out['verdict'] == 'incomplete' and out['empty_modules'] == ['B'], ('module matching no files', out)

blocked = repo(table(AB, [('A', 'a/**'), ('B', 'b/**')]), {'a/x.py': 'X = 1\n', 'b/y.py': 'Y = 1\n'})
(blocked / 'b/y.py').chmod(0)
out = run(blocked)
(blocked / 'b/y.py').chmod(0o644)
assert out['verdict'] == 'incomplete' and '无法读取' in out['unresolved'][0]['import'], ('unreadable file', out)

fenced = ('# 02-arch\n\n## 功能—模块表与模块—目录表\n```\n| 功能 | 主模块 | 也会用到 |\n| :- | :- | :- |\n| 甲 | A | B |\n'
          '| 乙 | B | — |\n```\n\n｜ 模块 ｜ 目录 ｜\n｜ --- ｜ --- ｜\n｜ A ｜ a/** ｜\n｜ B ｜ b/** ｜\n')
out = run(repo(fenced))
assert out['verdict'] == 'ordered' and out['order'] == ['B', 'A'], ('fenced tables, one heading, full-width bars', out)

# Repeated rows merge. Explicit ignores win even over mappings and default skips.
mapped = table(AB, [('A', 'a/**'), ('A', 'more/**, a/**'), ('B', 'b/**'), ('B', 'examples/**')])
sample = repo(mapped, {
    'a/main.js': 'import "../b/model.js";',
    'more/other.js': 'import "../a/main.js";',
    'b/model.js': '', 'examples/kept.js': '',
    'benchmarks/a.go': 'package main', 'templates/x.js': 'import "./missing";',
    'fixtures/y.js': 'import "./missing";', 'a/unit/fixtures/z.js': 'import "./missing";',
    'more/mock1.js': 'import "./missing";', 'more/temp.js': 'import "./missing";',
    'a/fixturestest/keep.js': '', 'benchmarks2/keep.js': '',
    '.maus/mitignore': '# project rules\n\nbenchmarks/\ntemplates/\n**/fixtures/**\nmore/mock?.js\nmore/temp.js\n',
})
out = run(sample, '--city')
assert out['verdict'] == 'ordered' and out['score'] >= 8 and out['unresolved_count'] == 0, out
assert out['coverage']['ignored'] == 6 and out['coverage']['source_files'] == 6, out
assert out['coverage']['mapped'] == 5 and out['coverage']['skipped_by_default_dirs'] == 0, out
assert out['coverage']['top_unmapped_dirs'] == [{'path': 'benchmarks2/', 'count': 1}], out
assert {f['path'] for f in out['files'] if f['module'] == 'A'} == {
    'a/main.js', 'a/fixturestest/keep.js', 'more/other.js'}, out

base = table(AB, [('A', 'a/**'), ('B', 'b/**')])
sample = repo(base, {
    'go.mod': 'module example.org/app',
    'a/main.go': 'package main\nimport "example.org/app/templates"\n',
    'b/data.go': 'package data',
    'templates/testdata.go': 'package templates\nimport "example.org/app/missing"\n',
    '.maus/mitignore': 'templates/\n',
})
out = run(sample, '--city')
assert out['coverage']['ignored'] == 1 and out['unresolved_count'] == 0 and out['score'] == 10, out

sample = repo(base, {'a/x.js': '', 'b/y.js': '', 'examples/a.js': '', 'benchmarks/b.js': '', 'fixtures/c.js': ''})
outside = sandbox / 'external.js'
outside.write_text('import "./missing.js";')
(sample / 'a/link.js').symlink_to(outside)
(sample / '.maus').mkdir()
(sample / '.maus/mitignore').symlink_to(outside)
out = run(sample, '--city')
assert out['coverage']['skipped_by_default_dirs'] == 3 and out['coverage']['ignored'] == 0, out
assert out['coverage']['source_files'] == 2 and out['score'] == 10, out

sample = repo(base, {'a/x.js': '', 'b/y.js': '', **{f'other/{i}.js': '' for i in range(25)}})
out = run(sample, '--city')
assert out['score'] is None and out['verdict'] == 'incomplete', out
assert out['coverage']['top_unmapped_dirs'] == [{'path': 'other/', 'count': 25}], out

# Exercise package.json exports resolution in a JS/TS monorepo (root, exact subpath, wildcard, and mitignore).
mono = repo(table([('底层能力', '核心', '—'), ('上层应用', '应用', '核心')],
                  [('核心', 'packages/core/**'), ('应用', 'packages/app/**')]), {
    'packages/core/package.json': json.dumps({
        'name': '@demo/core',
        'exports': {
            '.': {'types': './dist/index.d.ts', 'import': './dist/index.js'},
            './utils': {'default': './src/helpers/utils.ts'},
            './*': {'import': './dist/*.js'},
        },
    }),
    'packages/core/src/index.ts': 'export const ok = 1;\n',
    'packages/core/src/helpers/utils.ts': 'export const util = 2;\n',
    'packages/core/src/sub/extra.ts': 'export const extra = 3;\n',
    'packages/app/package.json': json.dumps({'name': '@demo/app'}),
    'packages/app/src/main.ts': (
        "import { ok } from '@demo/core';\n"
        "import { util } from '@demo/core/utils';\n"
        "import { extra } from '@demo/core/sub/extra';\n"
        "import { fixture } from './fixtures/mock';\n"
        "export const out = ok + util + extra + fixture;\n"
    ),
    'packages/app/src/fixtures/mock.ts': 'export const fixture = 0;\n',
    '.maus/mitignore': '**/fixtures/**\n',
})
out = run(mono, '--city')
assert out['verdict'] == 'ordered' and out['order'] == ['核心', '应用'], out
assert out['unresolved'] == [] and isinstance(out['score'], (int, float)), out

# Exercise the maintained architecture table and project rules, including in a clean checkout.
project = Path(__file__).resolve().parents[2]
out = run(project, '--city')
assert out['verdict'] == 'ordered' and 8 <= out['score'] < 10, (out['verdict'], out['coverage'], out['unresolved'])
assert out['coverage']['ignored'] > 0 and not out['unresolved_count'], out['coverage']

big = {f'src/app/entry/m{i}.py': f'from app.store import s{i % 50}\n' for i in range(450)}
big.update({f'src/app/store/s{i}.py': 'import os\n' for i in range(50)})
big['src/app/__init__.py'] = ''
big['src/app/store/__init__.py'] = ''
started = time.monotonic()
out = run(repo(table(TWO, TWO_DIRS), big))
elapsed = time.monotonic() - started
assert out['verdict'] == 'ordered' and elapsed < 2.0, (elapsed, out['verdict'])
print(f'structure-check: all cases passed ({elapsed:.2f}s for 502 files)')
