import json
import subprocess
import sys
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
sandbox = Path(sys.argv[2]).resolve() / 'ui-phase1'
sandbox.mkdir(parents=True, exist_ok=True)

lib_sh = repo / 'src' / 'guardrails' / 'lib.sh'
tool = repo / 'skills' / 'make-a-useful-slop' / 'tools' / 'ui_artboard.py'
presets_dir = repo / 'templates' / 'ui-presets'


def run_bash(script, cwd):
    return subprocess.run(['bash', '-c', script], cwd=cwd, capture_output=True, text=True, check=False)


# 1. Policy parsing for optional `ui` module
case_dir = sandbox / 'policy-repo'
(case_dir / '.maus').mkdir(parents=True, exist_ok=True)

(case_dir / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["gate", "delivery", "ui", "security:light"]}\n', encoding='utf-8')
res = run_bash(f'source "{lib_sh}" && parse_policy && printf "%s" "$POLICY_MODULES"', case_dir)
assert res.returncode == 0, res.stderr
assert 'ui' in res.stdout.split(), res.stdout

(case_dir / '.maus' / 'policy.json').write_text('{"level": "standard", "modules": ["ui", "ui"]}\n', encoding='utf-8')
res = run_bash(f'source "{lib_sh}" && parse_policy', case_dir)
assert res.returncode != 0, 'duplicate ui module should fail'

for preset, doc in (('standard', ["gate", "delivery", "critique:brief", "review", "security:light"]),
                    ('strict', ["gate", "delivery", "critique:full", "review", "structure", "security:full"])):
    (case_dir / '.maus' / 'policy.json').write_text(json.dumps({'level': preset, 'modules': doc}), encoding='utf-8')
    res = run_bash(f'source "{lib_sh}" && parse_policy && printf "%s" "$POLICY_MODULES"', case_dir)
    assert res.returncode == 0, res.stderr
    assert 'ui' not in res.stdout.split(), f'default preset {preset} must not enable ui: {res.stdout}'


# 2. Presets listing & CSS theme coverage
res = subprocess.run(
    [sys.executable, '-I', '-B', str(tool), '--presets-dir', str(presets_dir), '--list-presets'],
    capture_output=True, text=True, check=False,
)
assert res.returncode == 0, res.stderr
data = json.loads(res.stdout)
presets = data['presets']
assert [p['id'] for p in presets] == ['maus-soft-plane'], presets
modes = {p.get('mode') for p in presets}
assert modes <= {'standard', 'creative'}, modes
for p in presets:
    css = (presets_dir / p['css_file']).read_text(encoding='utf-8')
    assert ':root' in css and '[data-theme="dark"]' in css, p['css_file']


# 3. Offline artboard XSS escaping, zero external URLs, scoped presets & theme toggle
artboard = sandbox / 'artboard.html'
xss_title = '<script>alert(1)</script>'
res = subprocess.run(
    [
        sys.executable, '-I', '-B', str(tool),
        '--presets-dir', str(presets_dir),
        '--out', str(artboard),
        '--title', xss_title,
        '--domain', 'Billing & Ops',
    ],
    capture_output=True, text=True, check=False,
)
assert res.returncode == 0, res.stderr
html_text = artboard.read_text(encoding='utf-8')
assert xss_title not in html_text, 'unescaped script tag leaked'
assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html_text
assert 'http://' not in html_text.lower() and 'https://' not in html_text.lower()
assert 'themeToggle' in html_text
for p in presets:
    assert f'.preset-scope[data-preset="{p["id"]}"]' in html_text


# 4. Pack contract validation
valid_pack = sandbox / 'valid-pack.md'
valid_pack.write_text(
    '# Frontend Pack\n\n'
    '## Aesthetic Dials & Memorability\n'
    '- Density: 4, Variance: 7, Motion: 2; paper-ruled summary header.\n\n'
    '## Preset / Reference Anchor\n'
    '- editorial-paper\n\n'
    '## Token Boundaries\n'
    '- Use CSS variables from preset; no raw hex in components.\n\n'
    '## Anti-Slop List\n'
    '- No purple gradients.\n\n'
    '## Controlled Tension (80/20 Rule)\n'
    '- Asymmetric header metric card.\n',
    encoding='utf-8',
)
res = subprocess.run(
    [sys.executable, '-I', '-B', str(tool), '--validate-pack', str(valid_pack)],
    capture_output=True, text=True, check=False,
)
assert res.returncode == 0, res.stderr

missing_pack = sandbox / 'missing-pack.md'
missing_pack.write_text(
    '# Frontend Pack\n'
    '## Aesthetic Dials & Memorability\n- x\n'
    '## Preset Anchor\n- x\n'
    '## Token Boundaries\n- x\n'
    '## Controlled Tension (80/20 Rule)\n- x\n',
    encoding='utf-8',
)
res = subprocess.run(
    [sys.executable, '-I', '-B', str(tool), '--validate-pack', str(missing_pack)],
    capture_output=True, text=True, check=False,
)
assert res.returncode == 1, 'missing Anti-Slop section should fail'

long_pack = sandbox / 'long-pack.md'
long_pack.write_text(valid_pack.read_text(encoding='utf-8') + ('\n- extra' * 55), encoding='utf-8')
res = subprocess.run(
    [sys.executable, '-I', '-B', str(tool), '--validate-pack', str(long_pack)],
    capture_output=True, text=True, check=False,
)
assert res.returncode == 1, 'pack over 60 lines should fail'

print('ui-phase1: all cases passed')
