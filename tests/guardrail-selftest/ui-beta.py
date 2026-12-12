import base64
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
sandbox = Path(sys.argv[2]).resolve() / 'ui-beta'
if sandbox.exists():
    shutil.rmtree(sandbox)
sandbox.mkdir(parents=True, exist_ok=True)

guardrails_src = repo / 'src' / 'guardrails'
maus_gate = guardrails_src / 'maus-gate'
audit_tool = repo / 'skills' / 'make-a-useful-slop' / 'tools' / 'ui_audit_board.py'
hook_env = {**os.environ, 'MAUS_GATE_HOME': str(guardrails_src)}


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, env=hook_env, capture_output=True, text=True, check=False)


def init_gate_repo(name, profile_text):
    r = sandbox / name
    (r / '.maus').mkdir(parents=True, exist_ok=True)
    (r / '.git' / 'hooks').mkdir(parents=True, exist_ok=True)
    subprocess.run(['git', 'init', '-q'], cwd=r, check=True)
    subprocess.run(['git', 'config', 'user.email', 't@t.local'], cwd=r, check=True)
    subprocess.run(['git', 'config', 'user.name', 'Test'], cwd=r, check=True)
    subprocess.run(['git', 'config', 'commit.gpgsign', 'false'], cwd=r, check=True)
    shutil.copy(guardrails_src / 'pre-commit', r / '.git' / 'hooks' / 'pre-commit')
    (r / '.git' / 'hooks' / 'pre-commit').chmod(0o755)
    (r / '.maus' / 'profile').write_text(profile_text, encoding='utf-8')
    (r / '.gitignore').write_text('artifacts/\n', encoding='utf-8')
    return r


# 1. `ui` enabled: commit-gate blocks raw-color, no-zoom-disable, missing reduced-motion, and accepts clean code
r_on = init_gate_repo('ui-on', 'preset=medium\nmodules=delivery,ui\n')
(r_on / 'docs' / 'spec').mkdir(parents=True, exist_ok=True)
(r_on / 'docs' / 'spec' / '03-frontend-pack.md').write_text(
    '# Pack\n## Aesthetic Dials\n- 4/5/2\n## Preset Anchor\n- editorial-paper\n'
    '## Token Boundaries\n- var(--ui-accent)\n## Anti-Slop List\n- none\n## Controlled Tension\n- hero\n',
    encoding='utf-8',
)
(r_on / 'index.html').write_text(
    '<!DOCTYPE html><html lang="en"><head><meta name="viewport" content="width=device-width, initial-scale=1">'
    '<title>Clean UI</title>'
    '<style>:root{--ui-accent:#1d4ed8;} .btn{color:var(--ui-accent);}</style></head>'
    '<body><button class="btn">OK</button></body></html>\n',
    encoding='utf-8',
)
subprocess.run(['git', 'add', '-A'], cwd=r_on, check=True)
res = run(['git', 'commit', '-qm', 'clean ui'], cwd=r_on)
assert res.returncode == 0, res.stderr

# Inject raw hex color in component CSS
(r_on / 'card.css').write_text('.card { color: #ff00aa; }\n', encoding='utf-8')
subprocess.run(['git', 'add', 'card.css'], cwd=r_on, check=True)
res = run(['git', 'commit', '-qm', 'raw hex'], cwd=r_on)
assert res.returncode != 0 and '[raw-color]' in res.stderr, (res.returncode, res.stderr)
subprocess.run(['git', 'reset', '-q', 'HEAD', '--', 'card.css'], cwd=r_on, check=True)
(r_on / 'card.css').unlink()

# Inject user-scalable=no
(r_on / 'bad-zoom.html').write_text(
    '<!DOCTYPE html><html lang="en"><head><title>Zoom</title><meta name="viewport" content="width=device-width, user-scalable=no"></head><body></body></html>\n',
    encoding='utf-8',
)
subprocess.run(['git', 'add', 'bad-zoom.html'], cwd=r_on, check=True)
res = run(['git', 'commit', '-qm', 'bad zoom'], cwd=r_on)
assert res.returncode != 0 and '[no-zoom-disable]' in res.stderr, (res.returncode, res.stderr)
subprocess.run(['git', 'reset', '-q', 'HEAD', '--', 'bad-zoom.html'], cwd=r_on, check=True)
(r_on / 'bad-zoom.html').unlink()

# Inject transition without prefers-reduced-motion
(r_on / 'anim.css').write_text('.box { transition: opacity 160ms ease; }\n', encoding='utf-8')
subprocess.run(['git', 'add', 'anim.css'], cwd=r_on, check=True)
res = run(['git', 'commit', '-qm', 'missing reduced motion'], cwd=r_on)
assert res.returncode != 0 and '[reduced-motion]' in res.stderr, (res.returncode, res.stderr)

# Fix anim.css with prefers-reduced-motion -> commits cleanly
(r_on / 'anim.css').write_text(
    '.box { transition: opacity 160ms ease; }\n'
    '@media (prefers-reduced-motion: reduce) { .box { transition: none; } }\n',
    encoding='utf-8',
)
subprocess.run(['git', 'add', 'anim.css'], cwd=r_on, check=True)
res = run(['git', 'commit', '-qm', 'fixed reduced motion'], cwd=r_on)
assert res.returncode == 0, res.stderr


# 2. verify writes ui-verify.json and preserves verify-report.json schema 0.5
if shutil.which('jq'):
    res = run([str(maus_gate), 'verify'], cwd=r_on)
    assert res.returncode == 0, res.stdout + res.stderr
    ui_json = json.loads((r_on / 'artifacts' / 'ui-verify.json').read_text(encoding='utf-8'))
    rep_json = json.loads((r_on / 'artifacts' / 'verify-report.json').read_text(encoding='utf-8'))
    assert ui_json['schema'] == 'ui-verify-1' and ui_json['static_pass'] is True, ui_json
    assert rep_json['schema_version'] == '0.5' and rep_json['overall_pass'] is True, rep_json


# 3. `ui` disabled: raw-color HTML commits without blocking (strict module isolation)
r_off = init_gate_repo('ui-off', 'preset=medium\nmodules=delivery\n')
(r_off / 'index.html').write_text(
    '<!DOCTYPE html><html><body><div style="color:#ff00aa">hi</div></body></html>\n',
    encoding='utf-8',
)
subprocess.run(['git', 'add', '-A'], cwd=r_off, check=True)
res = run(['git', 'commit', '-qm', 'ui off passes'], cwd=r_off)
assert res.returncode == 0, res.stderr


# 4. ui_audit_board.py embeds base64 screenshots, escapes XSS, zero external URLs
shots = sandbox / 'shots'
shots.mkdir()
# 1x1 transparent PNG
png_1x1 = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII='
)
(shots / 'desktop-1440.png').write_bytes(png_1x1)
notes_file = sandbox / 'notes.json'
notes_file.write_text(
    json.dumps([{'title': '<script>alert(1)</script>', 'severity': 'style', 'detail': 'Drift sample'}]),
    encoding='utf-8',
)
copy_file = sandbox / 'copy-audit.json'
copy_file.write_text(
    json.dumps([{
        'location': 'chart-title',
        'original': '<b>30天扣费脉冲轨</b>',
        'suggested': '未来 30 天扣费',
        'reason': 'Coined sci-fi label',
    }]),
    encoding='utf-8',
)
novice_file = sandbox / 'novice-audit.json'
novice_file.write_text(
    json.dumps([
        {
            'surface': 'tools-tab / 390px',
            'task': 'Copy onboarding command',
            'expected': 'Visible feedback or usable copy inside viewport',
            'actual': '<script>alert(2)</script> Silent failure in sandboxed iframe',
            'severity': 'block',
        },
        'malformed-non-dict-ignored',
    ]),
    encoding='utf-8',
)
verify_meta_file = sandbox / 'ui-verify-meta.json'
verify_meta_file.write_text(
    json.dumps({
        'schema': 'ui-verify-1',
        'static_pass': True,
        'runtime_status': 'passed',
        'files_scanned': 3,
        'static_findings': [],
        'cold_start_checked': True,
        'host_constraints': ['sandboxed-iframe', '390x844'],
    }),
    encoding='utf-8',
)
audit_out = sandbox / 'audit-board.html'
res = run(
    [
        sys.executable, '-I', '-B', str(audit_tool),
        '--pack', str(r_on / 'docs' / 'spec' / '03-frontend-pack.md'),
        '--verify-json', str(verify_meta_file),
        '--screenshots', str(shots),
        '--notes', str(notes_file),
        '--copy-audit', str(copy_file),
        '--novice-audit', str(novice_file),
        '--out', str(audit_out),
    ],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
audit_html = audit_out.read_text(encoding='utf-8')
assert 'data:image/png;base64,' in audit_html
assert '<script>alert(1)</script>' not in audit_html
assert '&lt;script&gt;alert(1)&lt;/script&gt;' in audit_html
assert '<script>alert(2)</script>' not in audit_html
assert '&lt;script&gt;alert(2)&lt;/script&gt;' in audit_html
assert 'Unscripted Novice Walkthrough' in audit_html
assert 'Silent failure in sandboxed iframe' in audit_html
assert 'Cold-start checked:' in audit_html and 'sandboxed-iframe, 390x844' in audit_html
assert '<b>30天扣费脉冲轨</b>' not in audit_html
assert '&lt;b&gt;30天扣费脉冲轨&lt;/b&gt;' in audit_html
assert '未来 30 天扣费' in audit_html
assert 'http://' not in audit_html.lower() and 'https://' not in audit_html.lower()


# 5. Beta v2: structural presets, distinct artboard archetypes, and ui_taste.py personal library
artboard_tool = repo / 'skills' / 'make-a-useful-slop' / 'tools' / 'ui_artboard.py'
taste_tool = repo / 'skills' / 'make-a-useful-slop' / 'tools' / 'ui_taste.py'
presets_dir = repo / 'templates' / 'ui-presets'

manifest = json.loads((presets_dir / 'manifest.json').read_text(encoding='utf-8'))
for p in manifest['presets']:
    assert p.get('layout_archetype'), p
    assert isinstance(p.get('whitespace_budget'), dict) and p['whitespace_budget'].get('must_fold'), p
    assert p.get('copy_voice'), p

taste_store = sandbox / 'taste-store'
res = run([sys.executable, '-I', '-B', str(taste_tool), '--store', str(taste_store), 'show'], cwd=repo)
assert res.returncode == 0, res.stderr
empty_taste = json.loads(res.stdout)
assert empty_taste['profile']['schema'] == 'ui-taste-1' and empty_taste['packs'] == []

res = run(
    [
        sys.executable, '-I', '-B', str(taste_tool), '--store', str(taste_store), 'update',
        '--default-mode', 'creative', '--whitespace', 'airy',
        '--like', 'Wide paper margins', '--like', 'Wide paper margins',
        '--dislike', 'Four equal KPI boxes',
    ],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
updated_profile = json.loads(res.stdout)
assert updated_profile['default_mode'] == 'creative'
assert updated_profile['whitespace_pref'] == 'airy'
assert updated_profile['liked_traits'] == ['Wide paper margins']
assert updated_profile['disliked_traits'] == ['Four equal KPI boxes']

bad_save = run(
    [
        sys.executable, '-I', '-B', str(taste_tool), '--store', str(taste_store), 'save-pack',
        '--id', '../evil', '--css', str(presets_dir / 'maus-soft-plane.css'),
    ],
    cwd=repo,
)
assert bad_save.returncode != 0, 'path traversal slug must be rejected'

good_save = run(
    [
        sys.executable, '-I', '-B', str(taste_tool), '--store', str(taste_store), 'save-pack',
        '--id', 'my-paper', '--name', 'My Paper', '--pack', str(r_on / 'docs' / 'spec' / '03-frontend-pack.md'),
        '--css', str(presets_dir / 'maus-soft-plane.css'), '--mode', 'standard', '--archetype', 'single-column-ledger',
    ],
    cwd=repo,
)
assert good_save.returncode == 0, good_save.stderr

merged = run(
    [sys.executable, '-I', '-B', str(taste_tool), '--store', str(taste_store), 'list-packs', '--builtin-dir', str(presets_dir)],
    cwd=repo,
)
assert merged.returncode == 0, merged.stderr
merged_packs = json.loads(merged.stdout)['packs']
assert any(p.get('source') == 'builtin' for p in merged_packs)
assert any(p.get('source') == 'personal' and p['id'] == 'my-paper' for p in merged_packs)

v2_board = sandbox / 'v2-artboard.html'
res = run(
    [
        sys.executable, '-I', '-B', str(artboard_tool),
        '--presets-dir', str(presets_dir),
        '--extra-presets-dir', str(taste_store),
        '--out', str(v2_board),
        '--title', 'SubCut',
    ],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
board_html = v2_board.read_text(encoding='utf-8')
for arch in ('archetype-single-column-ledger', 'archetype-spotlight-cards'):
    assert arch in board_html, arch
assert 'data-preset="my-paper"' in board_html


# 6. Beta v3: WCAG contrast, static a11y checks, font-family cap, and runtime scaffold
ui_check_bin = repo / 'src' / 'guardrails' / 'ui-check.py'
runtime_tool = repo / 'skills' / 'make-a-useful-slop' / 'tools' / 'ui_runtime_check.py'

# All built-in presets pass WCAG token-contrast
res = run([sys.executable, '-I', '-B', str(ui_check_bin), '--target', 'templates/ui-presets'], cwd=repo)
assert res.returncode == 0, res.stderr

# Git-ignored files inside a scanned folder are skipped
scan_dir = r_on / 'scan'
(scan_dir / 'proto').mkdir(parents=True)
(scan_dir / 'proto' / 'raw.css').write_text('.x { color: #ff0; }\n', encoding='utf-8')
(scan_dir / '.gitignore').write_text('proto/\n', encoding='utf-8')
res = run([sys.executable, '-I', '-B', str(ui_check_bin), '--target', 'scan'], cwd=r_on)
assert res.returncode == 0, res.stderr
(scan_dir / '.gitignore').unlink()
res = run([sys.executable, '-I', '-B', str(ui_check_bin), '--target', 'scan'], cwd=r_on)
assert res.returncode != 0 and '[raw-color]' in res.stderr, res.stderr
shutil.rmtree(scan_dir)

# Low contrast token block is rejected
(r_on / 'low-contrast.css').write_text(':root { --ui-bg: #999999; --ui-text: #888888; }\n', encoding='utf-8')
subprocess.run(['git', 'add', 'low-contrast.css'], cwd=r_on, check=True)
res = run(['git', 'commit', '-qm', 'low contrast'], cwd=r_on)
assert res.returncode != 0 and '[token-contrast]' in res.stderr, res.stderr
subprocess.run(['git', 'reset', '-q', 'HEAD', '--', 'low-contrast.css'], cwd=r_on, check=True)
(r_on / 'low-contrast.css').unlink()

# Missing alt, unlabeled icon button, missing html lang/title, >2 font families
(r_on / 'bad-a11y.html').write_text(
    '<!DOCTYPE html><html><body><img src="a.png"><button><svg></svg></button></body></html>\n',
    encoding='utf-8',
)
subprocess.run(['git', 'add', 'bad-a11y.html'], cwd=r_on, check=True)
res = run(['git', 'commit', '-qm', 'bad a11y'], cwd=r_on)
assert res.returncode != 0, res.stderr
for tag in ('[a11y-doc-meta]', '[a11y-img-alt]', '[a11y-icon-button]'):
    assert tag in res.stderr, (tag, res.stderr)
subprocess.run(['git', 'reset', '-q', 'HEAD', '--', 'bad-a11y.html'], cwd=r_on, check=True)
(r_on / 'bad-a11y.html').unlink()

(r_on / 'too-many-fonts.css').write_text(
    '.a{font-family:Arial;}.b{font-family:Georgia;}.c{font-family:Courier;}\n',
    encoding='utf-8',
)
subprocess.run(['git', 'add', 'too-many-fonts.css'], cwd=r_on, check=True)
res = run(['git', 'commit', '-qm', 'many fonts'], cwd=r_on)
assert res.returncode != 0 and '[font-family-cap]' in res.stderr, res.stderr
subprocess.run(['git', 'reset', '-q', 'HEAD', '--', 'too-many-fonts.css'], cwd=r_on, check=True)
(r_on / 'too-many-fonts.css').unlink()

# Runtime scaffold writes valid JSON without false-passing when browser is unavailable/missing
rt_dir = sandbox / 'rt-site'
rt_dir.mkdir()
(rt_dir / 'index.html').write_text('<!DOCTYPE html><html lang="en"><head><title>RT</title></head><body>Hi</body></html>\n', encoding='utf-8')
rt_json = sandbox / 'rt-verify.json'
res = run(
    [
        sys.executable, '-I', '-B', str(runtime_tool),
        '--dir', str(rt_dir),
        '--shots-dir', str(sandbox / 'rt-shots'),
        '--json', str(rt_json),
        '--allow-missing-browser',
        '--timeout', '5',
    ],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
rt_data = json.loads(rt_json.read_text(encoding='utf-8'))
assert rt_data['schema'] == 'ui-verify-1'
assert rt_data['runtime_status'] in {'passed', 'skipped_missing_browser', 'skipped_browser_unavailable'}, rt_data


# 7. Beta v3: ui_taste.py project extraction & portable bundle import/export
ext_proj = sandbox / 'extract-proj'
ext_proj.mkdir()
(ext_proj / 'styles.css').write_text(
    ':root { --ui-bg: #f7f3eb; --ui-surface: #fffdf8; --ui-text: #1c1917; --ui-accent: #9f2d20; --ui-accent-contrast: #fffdf8; }\n'
    '[data-theme="dark"] { --ui-bg: #171513; --ui-surface: #201d1a; --ui-text: #f3ede2; --ui-accent: #e06d58; --ui-accent-contrast: #171513; }\n',
    encoding='utf-8',
)
res = run(
    [
        sys.executable, '-I', '-B', str(taste_tool), '--store', str(taste_store), 'extract',
        '--from-dir', str(ext_proj), '--id', 'extracted-paper', '--name', 'Extracted Paper', '--save',
    ],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
ext_res = json.loads(res.stdout)
assert ext_res['saved'] is True and ext_res['contrast_ok'] is True, ext_res

bundle_path = sandbox / 'extracted-paper.bundle.json'
res = run(
    [sys.executable, '-I', '-B', str(taste_tool), '--store', str(taste_store), 'export-bundle', '--id', 'extracted-paper', '--out', str(bundle_path)],
    cwd=repo,
)
assert res.returncode == 0, res.stderr

import_store = sandbox / 'taste-import'
res = run(
    [sys.executable, '-I', '-B', str(taste_tool), '--store', str(import_store), 'import-bundle', '--file', str(bundle_path)],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
assert (import_store / 'packs' / 'extracted-paper' / 'theme.css').is_file()

bad_bundle = sandbox / 'bad-url.bundle.json'
bad_bundle.write_text(
    json.dumps({
        'schema': 'ui-pack-bundle-1',
        'manifest': {'id': 'bad-pack', 'name': 'Bad'},
        'theme_css': ':root { --bg: url(https://evil.example/x.png); }',
    }),
    encoding='utf-8',
)
res = run(
    [sys.executable, '-I', '-B', str(taste_tool), '--store', str(import_store), 'import-bundle', '--file', str(bad_bundle)],
    cwd=repo,
)
assert res.returncode != 0, 'bundle with external URL must be rejected'

# 8. Regression checks for independent review fixes
# (a) verify with .maus/ui-runtime.sh preserves screenshots and skipped_missing_browser status
if shutil.which('jq'):
    rt_hook = r_on / '.maus' / 'ui-runtime.sh'
    rt_hook.write_text(
        '#!/usr/bin/env bash\n'
        'mkdir -p artifacts/ui-shots\n'
        'printf "x" > artifacts/ui-shots/desktop-1440.png\n'
        'cat > artifacts/ui-verify.json <<\'EOF\'\n'
        '{"schema":"ui-verify-1","runtime_status":"skipped_missing_browser","runtime_exit":0,'
        '"runtime_notes":"sim skip","screenshots":["artifacts/ui-shots/desktop-1440.png"]}\n'
        'EOF\n',
        encoding='utf-8',
    )
    rt_hook.chmod(0o755)
    subprocess.run(['git', 'add', '.maus/ui-runtime.sh'], cwd=r_on, check=True)
    subprocess.run(['git', 'commit', '-qm', 'add ui-runtime hook'], cwd=r_on, env=hook_env, check=True)
    res = run([str(maus_gate), 'verify'], cwd=r_on)
    assert res.returncode == 0, res.stdout + res.stderr
    rt_merged = json.loads((r_on / 'artifacts' / 'ui-verify.json').read_text(encoding='utf-8'))
    assert rt_merged['runtime_status'] == 'skipped_missing_browser', rt_merged
    assert rt_merged.get('screenshots') == ['artifacts/ui-shots/desktop-1440.png'], rt_merged
    subprocess.run(['git', 'rm', '-qf', '.maus/ui-runtime.sh'], cwd=r_on, check=True)
    subprocess.run(['git', 'commit', '-qm', 'remove ui-runtime hook'], cwd=r_on, env=hook_env, check=True)

# (b) JSX arrow handlers, url(#fade), and CSS comments in ui-check.py
jsx_dir = sandbox / 'jsx-edge'
jsx_dir.mkdir()
(jsx_dir / 'App.tsx').write_text(
    'export function App() {\n'
    '  return (\n'
    '    <div>\n'
    '      <img src="a.png" onClick={() => openModal()} alt="Preview" />\n'
    '      <button type="button" onClick={() => save()} aria-label="Save"><svg /></button>\n'
    '    </div>\n'
    '  );\n'
    '}\n',
    encoding='utf-8',
)
(jsx_dir / 'ok.css').write_text(
    '/* transition: opacity 200ms; */\n'
    '.icon { background: url(#fade); }\n',
    encoding='utf-8',
)
res = run([sys.executable, '-I', '-B', str(ui_check_bin), '--target', 'jsx-edge', '--root', str(sandbox)], cwd=repo)
assert res.returncode == 0, res.stderr

(jsx_dir / 'BadBtn.tsx').write_text(
    'export const BadBtn = () => <button onClick={() => save()}><svg /></button>;\n',
    encoding='utf-8',
)
res = run([sys.executable, '-I', '-B', str(ui_check_bin), '--target', 'jsx-edge', '--root', str(sandbox)], cwd=repo)
assert res.returncode != 0 and '[a11y-icon-button]' in res.stderr, res.stderr

# (c) </style> breakout and css_file path traversal blocked in ui_taste.py / ui_artboard.py
xss_css_bundle = sandbox / 'xss-style.bundle.json'
xss_css_bundle.write_text(
    json.dumps({
        'schema': 'ui-pack-bundle-1',
        'manifest': {'id': 'xss-pack', 'name': 'XSS'},
        'theme_css': ':root { --a: 1; } </style><script>alert(1)</script><style>',
    }),
    encoding='utf-8',
)
res = run(
    [sys.executable, '-I', '-B', str(taste_tool), '--store', str(import_store), 'import-bundle', '--file', str(xss_css_bundle)],
    cwd=repo,
)
assert res.returncode != 0, '</style> breakout must be rejected in bundle'

trav_root = sandbox / 'trav-extra'
trav_pack = trav_root / 'packs' / 'evil'
trav_pack.mkdir(parents=True)
(trav_root / 'secret.css').write_text(':root { --secret: #123456; }\n', encoding='utf-8')
(trav_pack / 'manifest.json').write_text(
    json.dumps({'id': 'evil', 'name': 'Evil', 'css_file': '../../secret.css'}),
    encoding='utf-8',
)
res = run(
    [
        sys.executable, '-I', '-B', str(artboard_tool),
        '--presets-dir', str(presets_dir),
        '--extra-presets-dir', str(trav_root),
        '--out', str(sandbox / 'trav-board.html'),
    ],
    cwd=repo,
)
assert res.returncode != 0, 'css_file traversal outside pack dir must be rejected'

# 9. Style Dossier save/validate, tag filtering, specimen security, and --drafts-dir assembly
dossier_src = sandbox / 'dossier-src'
dossier_src.mkdir()
(dossier_src / 'DESIGN.md').write_text(
    '# Workbench Dossier\n'
    '## Category Fit\nworkbench / side-pane-390\n'
    '## Spatial & Grid Ratios\n240px rail + fluid right grid\n'
    '## Typography Scale\n20px display / 14px body / 12px meta\n'
    '## Color Area & Surface\n60% neutral slate, 30% white card, 10% cobalt\n'
    '## Component Grammar\n2px sharp buttons; ban rounded gray card nesting\n'
    '## Signature Anchors\nSticky calibration rail + live contrast readout\n',
    encoding='utf-8',
)
(dossier_src / 'theme.css').write_text(
    ':root { --ui-bg: #f1f3f5; --ui-surface: #ffffff; --ui-text: #111827; --ui-accent: #1648b8; --ui-accent-contrast: #ffffff; --ui-text-muted: #4b5563; }\n'
    '[data-theme="dark"] { --ui-bg: #0f1318; --ui-surface: #161b22; --ui-text: #e6edf3; --ui-accent: #5ea0ff; --ui-accent-contrast: #0f1318; --ui-text-muted: #9aa6b4; }\n',
    encoding='utf-8',
)
(dossier_src / 'specimen.html').write_text(
    '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1">'
    '<title>Spec</title></head>'
    '<body style="background:#f1f3f5;color:#111827;"><h1>Specimen</h1>'
    '<input type="text" readonly="true" value="font-check"></body></html>\n',
    encoding='utf-8',
)
res = run(
    [
        sys.executable, '-I', '-B', str(taste_tool), '--store', str(taste_store), 'save-dossier',
        '--id', 'swiss-bench', '--name', 'Swiss Bench', '--mode', 'standard', '--archetype', 'compact-workbench',
        '--category', 'workbench', '--surface', 'desktop-wide,side-pane-390', '--vibe', 'precision',
        '--not-for', 'Storytelling blogs', '--source-ref', 'https://linear.app/?content=1&font=sans',
        '--design', str(dossier_src / 'DESIGN.md'), '--css', str(dossier_src / 'theme.css'),
        '--specimen', str(dossier_src / 'specimen.html'),
    ],
    cwd=repo,
)
assert res.returncode == 0, res.stderr

res = run([sys.executable, '-I', '-B', str(taste_tool), 'validate-dossier', str(taste_store / 'packs' / 'swiss-bench')], cwd=repo)
assert res.returncode == 0 and json.loads(res.stdout)['valid'] is True, res.stdout
assert any('art.svg' in w for w in json.loads(res.stdout)['warnings']), res.stdout

# Cover art: --art is validated and stored; an unsafe cover blocks the save; validate-dossier checks the stored file.
(dossier_src / 'art.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400"><rect width="400" height="400" fill="#f1f3f5"/><rect x="200" y="80" width="120" height="160" fill="#1648b8"/></svg>', encoding='utf-8')
(dossier_src / 'bad-art.svg').write_text('<svg viewBox="0 0 400 400"><use href="https://example.com/a.svg#x"/></svg>', encoding='utf-8')
dossier_args = ['--design', str(dossier_src / 'DESIGN.md'), '--css', str(dossier_src / 'theme.css'), '--specimen', str(dossier_src / 'specimen.html')]
res = run([sys.executable, '-I', '-B', str(taste_tool), '--store', str(taste_store), 'save-dossier', '--id', 'swiss-art', '--name', 'Swiss Art', *dossier_args, '--art', str(dossier_src / 'bad-art.svg')], cwd=repo)
assert res.returncode == 1 and 'art.svg' in res.stderr and not (taste_store / 'packs' / 'swiss-art').exists(), res.stderr
res = run([sys.executable, '-I', '-B', str(taste_tool), '--store', str(taste_store), 'save-dossier', '--id', 'swiss-art', '--name', 'Swiss Art', *dossier_args, '--art', str(dossier_src / 'art.svg'), '--rationale', 'Cobalt marks the one action.', '--anti-slop', 'No gradients,No pills'], cwd=repo)
assert res.returncode == 0, res.stderr
art_manifest = json.loads(res.stdout)
assert art_manifest['art_file'] == 'art.svg' and art_manifest['anti_slop'] == ['No gradients', 'No pills'] and art_manifest['color_rationale'], art_manifest
res = run([sys.executable, '-I', '-B', str(taste_tool), 'validate-dossier', str(taste_store / 'packs' / 'swiss-art')], cwd=repo)
assert res.returncode == 0 and json.loads(res.stdout)['warnings'] == [], res.stdout
(taste_store / 'packs' / 'swiss-art' / 'art.svg').write_text('<svg viewBox="0 0 4 4" onload="x()"></svg>', encoding='utf-8')
res = run([sys.executable, '-I', '-B', str(taste_tool), 'validate-dossier', str(taste_store / 'packs' / 'swiss-art')], cwd=repo)
assert res.returncode == 1 and json.loads(res.stdout)['valid'] is False, res.stdout
shutil.rmtree(taste_store / 'packs' / 'swiss-art')

res = run(
    [sys.executable, '-I', '-B', str(taste_tool), '--store', str(taste_store), 'list-packs', '--builtin-dir', str(presets_dir), '--category', 'workbench'],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
wb_ids = {p['id'] for p in json.loads(res.stdout)['packs']}
assert 'maus-soft-plane' in wb_ids and 'swiss-bench' in wb_ids, wb_ids

dossier_bundle = sandbox / 'swiss-bench.bundle.json'
res = run(
    [sys.executable, '-I', '-B', str(taste_tool), '--store', str(taste_store), 'export-bundle', '--id', 'swiss-bench', '--out', str(dossier_bundle)],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
res = run(
    [sys.executable, '-I', '-B', str(taste_tool), '--store', str(import_store), 'import-bundle', '--file', str(dossier_bundle)],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
assert (import_store / 'packs' / 'swiss-bench' / 'DESIGN.md').is_file()
assert (import_store / 'packs' / 'swiss-bench' / 'specimen.html').is_file()

unsafe_spec_bundle = sandbox / 'unsafe-spec.bundle.json'
unsafe_spec_bundle.write_text(
    json.dumps({
        'schema': 'ui-pack-bundle-1',
        'manifest': {'id': 'bad-spec', 'name': 'Bad Spec'},
        'theme_css': ':root { --ui-bg: #fff; }',
        'specimen_html': '<div onclick="alert(1)">bad</div>',
    }),
    encoding='utf-8',
)
res = run(
    [sys.executable, '-I', '-B', str(taste_tool), '--store', str(import_store), 'import-bundle', '--file', str(unsafe_spec_bundle)],
    cwd=repo,
)
assert res.returncode != 0, 'unsafe specimen_html must be rejected'

drafts_dir = sandbox / 'isolated-drafts'
drafts_dir.mkdir()
(drafts_dir / '01-editorial.html').write_text('<!DOCTYPE html><html><body><h1>Draft One</h1></body></html>', encoding='utf-8')
(drafts_dir / '02-workbench.html').write_text('<!DOCTYPE html><html><body><h1>Draft Two</h1></body></html>', encoding='utf-8')
multi_out = sandbox / 'multi-artboard.html'
res = run(
    [sys.executable, '-I', '-B', str(artboard_tool), '--drafts-dir', str(drafts_dir), '--out', str(multi_out), '--title', 'Compare 2'],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
multi_html = multi_out.read_text(encoding='utf-8')
assert 'sandbox=""' in multi_html and 'Draft One' in multi_html and 'Draft Two' in multi_html
assert 'http://' not in multi_html.lower() and 'https://' not in multi_html.lower()


# 8. Frontend Last-Mile Toolkit (ui_brief.py + design-tools.json)
brief_tool = repo / 'skills' / 'make-a-useful-slop' / 'tools' / 'ui_brief.py'
catalog_file = repo / 'templates' / 'ui-presets' / 'design-tools.json'

# (a) Catalog schema, 6 categories, 3-round taste tournament, zero vendor leakage
catalog_raw = catalog_file.read_text(encoding='utf-8')
assert not re.search(r'(?i)\b(?:claude|codex|gemini|swarm)\b|gpt[- ]?[0-9]|\.(?:claude|gemini|codex)/', catalog_raw), 'vendor leak in design-tools.json'
res = run([sys.executable, '-I', '-B', str(brief_tool), 'catalog', '--catalog', str(catalog_file)], cwd=repo)
assert res.returncode == 0, res.stderr
cat_data = json.loads(res.stdout)
assert cat_data['schema'] == 'ui-design-tools-1'
assert set(cat_data['reference_sources'].keys()) == {'workbench', 'ledger', 'reading', 'landing', 'portfolio', 'experimental'}
assert len(cat_data['taste_tournament']) == 3

# (b) Probe detects connected host MCPs and recommends <= 2 missing tools without duplication
probe_repo = init_gate_repo('brief-probe', 'preset=medium\nmodules=delivery,ui\n')
res = run(
    [
        sys.executable, '-I', '-B', str(brief_tool),
        'probe', '--category', 'workbench', '--host-mcps', 'figma,shadcn',
        '--repo', str(probe_repo), '--catalog', str(catalog_file),
    ],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
probe_ok = json.loads(res.stdout)
det_ids = {t['id'] for t in probe_ok['detected_tools']}
rec_ids = {t['id'] for t in probe_ok['recommended_tools']}
assert {'figma-mcp', 'shadcn-mcp'} <= det_ids, det_ids
assert not (det_ids & rec_ids), (det_ids, rec_ids)
assert len(probe_ok['recommended_tools']) <= 2
assert all(t.get('requires_confirmation') is True for t in probe_ok['recommended_tools'])
assert 'recommended_sources' in probe_ok['reference_guide'] and len(probe_ok['taste_tournament']) == 3

# (c) Probe with empty host MCPs recommends <= 2 category-fit tools with pricing and install_hint
res = run(
    [
        sys.executable, '-I', '-B', str(brief_tool),
        'probe', '--category', 'landing', '--repo', str(probe_repo), '--catalog', str(catalog_file),
    ],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
probe_empty = json.loads(res.stdout)
assert 1 <= len(probe_empty['recommended_tools']) <= 2
assert all(t.get('pricing') and t.get('install_hint') and t.get('requires_confirmation') is True for t in probe_empty['recommended_tools'])

# (d) Init scaffolds docs/design/{brief.md,references/,assets/}, matches personal store, and notes >10 drafts
res = run(
    [
        sys.executable, '-I', '-B', str(brief_tool),
        'init', '--repo', str(probe_repo), '--title', 'Ops Console',
        '--category', 'workbench', '--surface', 'desktop-wide', '--mode', 'standard',
        '--styles', 'maus-soft-plane,swiss-bench', '--draft-count', '12',
        '--refs', 'https://example.org/ref', '--anti-refs', 'purple-glow-kpi-cards',
        '--host-mcps', 'figma', '--store', str(taste_store), '--catalog', str(catalog_file),
    ],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
init_out = json.loads(res.stdout)
brief_md = probe_repo / 'docs' / 'design' / 'brief.md'
assert brief_md.is_file()
assert (probe_repo / 'docs' / 'design' / 'references').is_dir()
assert (probe_repo / 'docs' / 'design' / 'assets').is_dir()
assert 'swiss-bench' in init_out['personal_packs']
assert init_out['diminishing_returns_note'], 'expected diminishing returns note above 10 drafts'
brief_text = brief_md.read_text(encoding='utf-8')
assert 'medium (delivery,ui)' in brief_text and 'purple-glow-kpi-cards' in brief_text and 'swiss-bench' in brief_text

# (e) Re-running init without --force refuses to overwrite; --force succeeds
sentinel = brief_text + '\n<!-- keep -->\n'
brief_md.write_text(sentinel, encoding='utf-8')
res = run(
    [sys.executable, '-I', '-B', str(brief_tool), 'init', '--repo', str(probe_repo), '--catalog', str(catalog_file)],
    cwd=repo,
)
assert res.returncode != 0
assert brief_md.read_text(encoding='utf-8') == sentinel
res = run(
    [sys.executable, '-I', '-B', str(brief_tool), 'init', '--repo', str(probe_repo), '--catalog', str(catalog_file), '--force'],
    cwd=repo,
)
assert res.returncode == 0, res.stderr

# (f) validate-brief passes on generated brief and fails on missing section or TODO
res = run([sys.executable, '-I', '-B', str(brief_tool), 'validate-brief', str(brief_md)], cwd=repo)
assert res.returncode == 0 and json.loads(res.stdout)['valid'] is True, res.stdout
bad_todo = sandbox / 'bad-todo-brief.md'
bad_todo.write_text(brief_md.read_text(encoding='utf-8') + '\n- TODO: fill later\n', encoding='utf-8')
res = run([sys.executable, '-I', '-B', str(brief_tool), 'validate-brief', str(bad_todo)], cwd=repo)
assert res.returncode != 0
bad_missing = sandbox / 'bad-missing-brief.md'
bad_missing.write_text('# Brief\n## Project & Package\n- ok\n', encoding='utf-8')
res = run([sys.executable, '-I', '-B', str(brief_tool), 'validate-brief', str(bad_missing)], cwd=repo)
assert res.returncode != 0

# (g) Installed-package smoke test (needs synced resources/templates/ui-presets/design-tools.json)
sync_res = run(['bash', str(repo / 'scripts' / 'install-skill.sh'), '--sync'], cwd=repo)
assert sync_res.returncode == 0, sync_res.stderr
installed_dest = sandbox / 'brief-install'
inst_res = run(['bash', str(repo / 'scripts' / 'install-skill.sh'), '--target', 'custom', '--dest', str(installed_dest)], cwd=repo)
assert inst_res.returncode == 0, inst_res.stderr
res = run([sys.executable, '-I', '-B', str(Path(os.environ['MAUS_RUNTIME_HOME']) / 'tools' / 'ui_brief.py'), 'probe', '--category', 'workbench', '--repo', str(probe_repo)], cwd=repo)
assert res.returncode == 0 and json.loads(res.stdout)['category'] == 'workbench', res.stderr

# (h) Regression checks: symlink escape blocked, malformed personal manifest skipped, default XDG store resolved
sym_repo = init_gate_repo('brief-symlink', 'preset=medium\nmodules=delivery,ui\n')
outside_new = sandbox / 'outside-new.txt'
outside_existing = sandbox / 'outside-existing.txt'
outside_existing.write_text('KEEP_ME', encoding='utf-8')
(sym_repo / 'docs' / 'design').mkdir(parents=True)
(sym_repo / 'docs' / 'design' / 'brief.md').symlink_to(outside_new)
res = run([sys.executable, '-I', '-B', str(brief_tool), 'init', '--repo', str(sym_repo), '--catalog', str(catalog_file)], cwd=repo)
assert res.returncode != 0 and not outside_new.exists(), 'dangling symlink write outside repo must be blocked'
(sym_repo / 'docs' / 'design' / 'brief.md').unlink()
(sym_repo / 'docs' / 'design' / 'brief.md').symlink_to(outside_existing)
res = run([sys.executable, '-I', '-B', str(brief_tool), 'init', '--repo', str(sym_repo), '--catalog', str(catalog_file), '--force'], cwd=repo)
assert res.returncode != 0 and outside_existing.read_text(encoding='utf-8') == 'KEEP_ME', 'symlink overwrite outside repo must be blocked'

xdg_cfg = sandbox / 'xdg-cfg'
xdg_packs = xdg_cfg / 'make-a-useful-slop' / 'ui-taste' / 'packs'
(xdg_packs / 'null-tags').mkdir(parents=True)
(xdg_packs / 'null-tags' / 'manifest.json').write_text('{"id":"null-tags","tags":null}', encoding='utf-8')
(xdg_packs / 'list-root').mkdir(parents=True)
(xdg_packs / 'list-root' / 'manifest.json').write_text('[]', encoding='utf-8')
(xdg_packs / 'valid-wb').mkdir(parents=True)
(xdg_packs / 'valid-wb' / 'manifest.json').write_text(
    '{"id":"valid-wb","name":"Valid Workbench","tags":{"category":["workbench"]}}',
    encoding='utf-8',
)
xdg_repo = init_gate_repo('brief-xdg', 'preset=medium\nmodules=delivery,ui\n')
env_xdg = dict(os.environ, XDG_CONFIG_HOME=str(xdg_cfg))
res = subprocess.run(
    [sys.executable, '-I', '-B', str(brief_tool), 'init', '--repo', str(xdg_repo), '--category', 'workbench', '--catalog', str(catalog_file)],
    cwd=repo,
    env=env_xdg,
    capture_output=True,
    text=True,
    check=False,
)
assert res.returncode == 0, res.stderr
xdg_out = json.loads(res.stdout)
assert xdg_out['personal_packs'] == ['valid-wb'] and 'null-tags' not in xdg_out['personal_packs'], xdg_out

# (i) Probe merges optional custom-tools.json cleanly without inflating official recommendations
custom_tools_path = sandbox / 'custom-tools.json'
custom_tools_path.write_text(
    json.dumps({
        'schema': 'maus-custom-tools-1',
        'tools': [{
            'id': 'valise-memo',
            'name': 'ValiseMemo',
            'category': 'memory',
            'pricing': 'self-hosted',
            'probe_mcp_keywords': ['valise'],
            'probe_bins': [],
            'capabilities': ['long-term-memory'],
            'quick_prompts': ['Sync lesson'],
            'onboarding_hint': 'Personal memory tool',
            'official_url': 'https://example.org',
        }],
    }),
    encoding='utf-8',
)
res = run(
    [
        sys.executable, '-I', '-B', str(brief_tool),
        'probe', '--category', 'workbench', '--host-mcps', 'valise',
        '--repo', str(probe_repo), '--catalog', str(catalog_file), '--custom-tools', str(custom_tools_path),
    ],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
probe_custom = json.loads(res.stdout)
assert any(t['id'] == 'valise-memo' and 'host-mcp' in t['detected_via'] for t in probe_custom['detected_tools'])
assert len(probe_custom['custom_tools']) == 1 and len(probe_custom['recommended_tools']) <= 2

# 9. Asset Catalog Extensions, Companion Skill Probing, ui_ref_measure.py & --strict-visual CDP Gate
tool_ids = {t['id'] for t in cat_data['tools']}
assert {'open-assets-cc0', 'host-image-gen', 'google-flow', 'oil-ui', 'oil-motion-effect'} <= tool_ids, tool_ids

mock_skills_dir = sandbox / 'mock-skills'
(mock_skills_dir / 'oil-ui-pro').mkdir(parents=True)
(mock_skills_dir / 'oil-motion-effect').mkdir(parents=True)
res = run(
    [
        sys.executable, '-I', '-B', str(brief_tool),
        'probe', '--category', 'landing', '--repo', str(probe_repo),
        '--catalog', str(catalog_file), '--skills-dir', str(mock_skills_dir),
    ],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
probe_skills = json.loads(res.stdout)
skill_map = {s['id']: s for s in probe_skills.get('detected_skills', [])}
assert 'oil-ui' in skill_map and skill_map['oil-ui']['is_pro'] is True, probe_skills
assert 'oil-motion-effect' in skill_map, probe_skills

brief_asset_repo = init_gate_repo('brief-assets', 'preset=medium\nmodules=delivery,ui\n')
res = run(
    [
        sys.executable, '-I', '-B', str(brief_tool),
        'init', '--repo', str(brief_asset_repo), '--title', 'Atelier Site',
        '--category', 'landing', '--surface', 'desktop-wide', '--mode', 'creative',
        '--catalog', str(catalog_file), '--skills-dir', str(mock_skills_dir),
    ],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
asset_brief_path = brief_asset_repo / 'docs' / 'design' / 'brief.md'
assert '| Visual Slot |' in asset_brief_path.read_text(encoding='utf-8')
res = run([sys.executable, '-I', '-B', str(brief_tool), 'validate-brief', str(asset_brief_path)], cwd=repo)
assert res.returncode == 0, res.stdout + res.stderr

# 10. ui_ref_measure.py pixel sampling, contrast pairs, box scaling, and PNG downscaler
measure_tool = repo / 'skills' / 'make-a-useful-slop' / 'tools' / 'ui_ref_measure.py'
sys.path.insert(0, str(measure_tool.parent))
import ui_ref_measure as _ref_mod

ref_png = sandbox / 'ref-sample.png'
ref_rgba = bytearray(200 * 100 * 4)
for yy in range(100):
    for xx in range(200):
        idx = (yy * 200 + xx) * 4
        ref_rgba[idx:idx + 4] = bytes([20, 20, 20, 255] if xx < 100 else [250, 248, 241, 255])
_ref_mod.write_png(ref_png, 200, 100, bytes(ref_rgba))
thumb_png = sandbox / 'ref-thumb-80.png'
res = run(
    [
        sys.executable, '-I', '-B', str(measure_tool), str(ref_png),
        '--palette', '4',
        '--sample', 'ink=10,10,40,40',
        '--sample', 'paper=120,10,40,40',
        '--box', 'left_col=0,0,100,100',
        '--css-width', '1440',
        '--thumb-width', '80',
        '--out-thumb', str(thumb_png),
    ],
    cwd=repo,
)
assert res.returncode == 0, res.stderr
measured = json.loads(res.stdout)
assert measured['samples']['ink']['hex'] == '#141414'
assert measured['samples']['paper']['hex'] == '#faf8f1'
assert measured['contrast_pairs']['ink/paper'] > 15.0
assert measured['boxes']['left_col']['css']['w'] == 720.0
assert {sw['hex'] for sw in measured['palette']} >= {'#141414', '#faf8f1'}
tw, th, _ = _ref_mod.read_png(thumb_png)
assert (tw, th) == (80, 40), (tw, th)

# 11. ui_runtime_check.py --strict-visual gate (runs full CDP checks when Chrome is present and loopback CDP is allowed)
sys.path.insert(0, str(runtime_tool.parent))
import ui_runtime_check as _rt_mod

if _rt_mod.find_browser():
    broken_dir = sandbox / 'visual-broken'
    broken_dir.mkdir(parents=True)
    (broken_dir / 'index.html').write_text(
        '<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"></head>'
        '<body style="margin:0"><div style="width:2400px;height:40px">wide</div>'
        '<div style="opacity:0;width:80px;height:80px">hidden</div>'
        '<img src="missing.png" width="80" height="80">'
        '<p>Lorem ipsum placeholder image</p>'
        '<input type="text" style="font-size:12px" value="x"></body></html>',
        encoding='utf-8',
    )
    broken_json = sandbox / 'visual-broken.json'
    broken_res = run(
        [
            sys.executable, '-I', '-B', str(runtime_tool),
            '--dir', str(broken_dir),
            '--shots-dir', str(sandbox / 'visual-broken-shots'),
            '--json', str(broken_json),
            '--strict-visual',
            '--allow-missing-browser',
        ],
        cwd=repo,
    )
    broken_rep = json.loads(broken_json.read_text(encoding='utf-8'))
    va = broken_rep.get('visual_audit') or {}
    if va.get('status') not in (None, 'skipped_cdp_unavailable') and broken_rep.get('runtime_status') != 'skipped_browser_unavailable':
        assert broken_res.returncode == 1, broken_rep
        assert broken_rep['runtime_status'] == 'failed_visual_audit'
        rules = {f['rule'] for f in va.get('hard_failures', [])}
        assert {'horizontal-overflow', 'broken-image', 'stuck-invisible', 'mobile-input-zoom', 'placeholder-hero'} <= rules, rules

        clean_dir = sandbox / 'visual-clean'
        clean_dir.mkdir(parents=True)
        (clean_dir / 'index.html').write_text(
            '<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"></head>'
            '<body style="margin:0;font-size:16px;background:#faf8f1;color:#141413"><h1>Studio Craft</h1><p>Calm layout</p>'
            '<input type="text" style="font-size:16px" value="ok"></body></html>',
            encoding='utf-8',
        )
        clean_json = sandbox / 'visual-clean.json'
        clean_res = run(
            [
                sys.executable, '-I', '-B', str(runtime_tool),
                '--dir', str(clean_dir),
                '--shots-dir', str(sandbox / 'visual-clean-shots'),
                '--json', str(clean_json),
                '--strict-visual',
                '--allow-missing-browser',
            ],
            cwd=repo,
        )
        assert clean_res.returncode == 0, clean_res.stderr
        clean_rep = json.loads(clean_json.read_text(encoding='utf-8'))
        assert clean_rep['runtime_status'] == 'passed'
        assert clean_rep['visual_audit']['hard_failures'] == []
        td_w, _, _ = _ref_mod.read_png(sandbox / 'visual-clean-shots' / 'thumb-desktop-480.png')
        tm_w, _, _ = _ref_mod.read_png(sandbox / 'visual-clean-shots' / 'thumb-mobile-180.png')
        assert td_w == 480 and tm_w == 180, (td_w, tm_w)

print('ui-beta: all cases passed')
