import argparse
import html
import json
import re
import sys
from pathlib import Path

REQUIRED_SECTIONS = (
    ('Aesthetic Dials', re.compile(r'^#{1,6}\s+.*\baesthetic\s+dials\b', re.IGNORECASE)),
    ('Preset / Reference Anchor', re.compile(r'^#{1,6}\s+.*\b(preset|reference)\b', re.IGNORECASE)),
    ('Token Boundaries', re.compile(r'^#{1,6}\s+.*\btoken\s+boundaries\b', re.IGNORECASE)),
    ('Anti-Slop List', re.compile(r'^#{1,6}\s+.*\banti-slop\b', re.IGNORECASE)),
    ('Controlled Tension', re.compile(r'^#{1,6}\s+.*\bcontrolled\s+tension\b', re.IGNORECASE)),
)
MAX_PACK_LINES = 60
OPTION_LETTERS = ('A', 'B', 'C', 'D', 'E', 'F', 'G', 'H')
ROOT_RE = re.compile(r'(?<![\w-]):root\s*\{')
DARK_RE = re.compile(r'\[data-theme=["\']dark["\']\]\s*\{')
EXTERNAL_URL_RE = re.compile(r'https?://', re.IGNORECASE)
UNSAFE_CSS_RE = re.compile(r'</\s*style\b|<\s*script\b', re.IGNORECASE)


def default_presets_dir():
    """Locate presets under installed resources/ or source repo templates/."""
    script_dir = Path(__file__).resolve().parent
    installed = script_dir.parent / 'resources' / 'templates' / 'ui-presets'
    if (installed / 'manifest.json').is_file():
        return installed
    repo_fallback = script_dir.parents[2] / 'templates' / 'ui-presets'
    if (repo_fallback / 'manifest.json').is_file():
        return repo_fallback
    return installed


def load_presets(presets_dir):
    """Load preset metadata from presets_dir."""
    base = Path(presets_dir)
    manifest_path = base / 'manifest.json'
    if not manifest_path.is_file():
        raise FileNotFoundError(f'Missing preset manifest: {manifest_path}')
    data = json.loads(manifest_path.read_text(encoding='utf-8'))
    presets = data.get('presets')
    if not isinstance(presets, list) or not presets:
        raise ValueError(f'Invalid preset manifest: {manifest_path}')
    for p in presets:
        p['_dir'] = str(base)
    return data


def load_extra_presets(extra_dir):
    """Load personal style packs from <extra_dir>/packs/*/manifest.json or <extra_dir>/manifest.json."""
    if not extra_dir:
        return []
    root = Path(extra_dir)
    if not root.exists():
        return []
    out = []
    packs_dir = root / 'packs' if (root / 'packs').is_dir() else root
    if (packs_dir / 'manifest.json').is_file():
        candidates = [packs_dir]
    else:
        candidates = sorted(p for p in packs_dir.iterdir() if p.is_dir())
    for folder in candidates:
        mf = folder / 'manifest.json'
        if not mf.is_file():
            continue
        item = json.loads(mf.read_text(encoding='utf-8'))
        if isinstance(item, dict) and isinstance(item.get('presets'), list):
            for p in item['presets']:
                p['_dir'] = str(folder)
                out.append(p)
        elif isinstance(item, dict) and item.get('id'):
            item['_dir'] = str(folder)
            out.append(item)
    return out


def scope_preset_css(css_text, preset_id):
    """Scope :root and [data-theme="dark"] rules to a specific .preset-scope container."""
    safe_id = re.sub(r'[^a-zA-Z0-9_-]', '', preset_id)
    if EXTERNAL_URL_RE.search(css_text):
        raise ValueError(f'Preset {preset_id} contains disallowed external URL')
    if UNSAFE_CSS_RE.search(css_text):
        raise ValueError(f'Preset {preset_id} contains disallowed HTML tag breakout')
    scoped = ROOT_RE.sub(f'.preset-scope[data-preset="{safe_id}"] {{', css_text)
    scoped = DARK_RE.sub(f'[data-theme="dark"] .preset-scope[data-preset="{safe_id}"] {{', scoped)
    return scoped


def load_spec(spec_path, title, domain):
    """Merge optional spec JSON with CLI title/domain and safe defaults."""
    spec = {
        'app_name': title or 'Workspace Overview',
        'domain': domain or 'Core workflow preview before page coding',
        'nav_items': ['Overview', 'Items', 'Activity'],
        'primary_cta': 'Create Item',
        'cards': [
            {'label': 'Active Queue', 'value': '18', 'note': 'Ready for review'},
            {'label': 'Completion', 'value': '94%', 'note': 'Last 7 days'},
        ],
        'form_label': 'Quick Entry',
        'form_placeholder': 'Enter item title...',
        'error_sample': 'Title is required — your typed notes stay intact.',
    }
    if spec_path:
        raw = json.loads(Path(spec_path).read_text(encoding='utf-8'))
        if isinstance(raw, dict):
            for k in ('app_name', 'domain', 'nav_items', 'primary_cta', 'cards',
                      'form_label', 'form_placeholder', 'error_sample'):
                if k in raw and raw[k]:
                    spec[k] = raw[k]
    if title:
        spec['app_name'] = title
    if domain:
        spec['domain'] = domain
    return spec


def esc(value):
    return html.escape(str(value), quote=True)


def render_archetype_body(archetype, spec):
    """Render genuinely distinct structural skeletons per layout_archetype."""
    app_name = esc(spec['app_name'])
    cta = esc(spec['primary_cta'])
    nav_html = ''.join(f'<span class="nav-item">{esc(item)}</span>' for item in spec['nav_items'][:3])
    cards = spec['cards'][:2]
    c0 = cards[0] if cards else {'label': 'Items', 'value': '12', 'note': 'Active'}
    c1 = cards[1] if len(cards) > 1 else {'label': 'Focus', 'value': '94%', 'note': 'On track'}
    form_block = (
        f'<div class="slice-form">'
        f'<label class="slice-label">{esc(spec["form_label"])}</label>'
        f'<input class="slice-input" type="text" readonly value="" placeholder="{esc(spec["form_placeholder"])}">'
        f'<div class="slice-error">{esc(spec["error_sample"])}</div>'
        f'</div>'
    )

    if archetype == 'single-column-ledger':
        return (
            f'<div class="slice-shell archetype-single-column-ledger">'
            f'<div class="slice-nav"><span class="slice-brand">{app_name}</span>'
            f'<button type="button" class="slice-btn">{cta}</button></div>'
            f'<div class="ledger-strip"><span>{esc(c0["label"])}: <strong>{esc(c0["value"])}</strong></span>'
            f'<span>{esc(c1["label"])}: <strong>{esc(c1["value"])}</strong></span></div>'
            f'<div class="ledger-rows">'
            f'<div class="ledger-row"><strong>Primary Item A</strong><span>{esc(c0["note"])}</span></div>'
            f'<div class="ledger-row"><strong>Primary Item B</strong><span>{esc(c1["note"])}</span></div>'
            f'</div>'
            f'<div class="folded-pill">+ Folded secondary filters &amp; quick form</div>'
            f'</div>'
        )

    if archetype == 'compact-workbench':
        return (
            f'<div class="slice-shell archetype-compact-workbench">'
            f'<div class="slice-nav"><span class="slice-brand">{app_name}</span>'
            f'<button type="button" class="slice-btn">{cta}</button></div>'
            f'<div class="wb-split">'
            f'<aside class="wb-rail"><div class="wb-rail-item active">All</div>'
            f'<div class="wb-rail-item">Due</div><div class="wb-rail-item">Folded</div></aside>'
            f'<div class="wb-main">'
            f'<div class="wb-stat"><span>{esc(c0["label"])}</span><strong>{esc(c0["value"])}</strong></div>'
            f'{form_block}'
            f'</div></div></div>'
        )

    if archetype == 'asymmetric-poster':
        return (
            f'<div class="slice-shell archetype-asymmetric-poster">'
            f'<div class="poster-head"><span class="poster-kicker">ISSUE · 01</span>'
            f'<div class="poster-title">{app_name}</div>'
            f'<button type="button" class="slice-btn">{cta}</button></div>'
            f'<div class="poster-split">'
            f'<div class="poster-col">'
            f'<div class="metric-card"><div class="metric-label">{esc(c0["label"])}</div>'
            f'<div class="metric-value">{esc(c0["value"])}</div></div>'
            f'{form_block}</div>'
            f'<div class="poster-gauge"><div class="gauge-label">Domain Visual</div>'
            f'<div class="gauge-bar"><span style="width:74%"></span></div>'
            f'<div class="metric-note">{esc(c1["label"])}: {esc(c1["value"])}</div></div>'
            f'</div></div>'
        )

    # spotlight-cards (and custom fallback)
    return (
        f'<div class="slice-shell archetype-spotlight-cards">'
        f'<div class="slice-nav"><span class="slice-brand">{app_name}</span>'
        f'<div class="slice-links">{nav_html}</div>'
        f'<button type="button" class="slice-btn">{cta}</button></div>'
        f'<div class="spotlight-band"><span>{esc(c0["label"])}</span>'
        f'<strong>{esc(c0["value"])}</strong><small>{esc(c0["note"])}</small></div>'
        f'{form_block}'
        f'</div>'
    )


def render_slice(letter, preset, spec):
    """Render one isolated visual direction card."""
    pid = esc(preset['id'])
    name = esc(preset['name'])
    mode = esc(preset.get('mode', 'standard'))
    archetype = preset.get('layout_archetype', 'spotlight-cards')
    summary = esc(preset.get('plain_summary', ''))
    tension = esc(preset.get('tension_hint', ''))
    voice = esc(preset.get('copy_voice', ''))
    wb = preset.get('whitespace_budget') or {}
    must_fold = ', '.join(wb.get('must_fold', [])[:2])
    anti_items = ''.join(f'<li>{esc(a)}</li>' for a in preset.get('anti_slop', [])[:3])
    body_html = render_archetype_body(archetype, spec)

    return (
        f'<section class="board-col">'
        f'<header class="col-head">'
        f'<span class="option-tag">[{esc(letter)}]</span> '
        f'<strong>{name}</strong> <span class="mode-pill">{mode} · {esc(archetype)}</span>'
        f'<p class="col-summary">{summary}</p>'
        f'</header>'
        f'<div class="preset-scope" data-preset="{pid}">'
        f'{body_html}'
        f'</div>'
        f'<footer class="col-foot">'
        f'<div class="foot-note"><strong>Focal break:</strong> {tension}</div>'
        + (f'<div class="foot-note"><strong>Folded:</strong> {esc(must_fold)}</div>' if must_fold else '')
        + (f'<div class="foot-note"><strong>Copy voice:</strong> {voice}</div>' if voice else '')
        + f'<ul class="anti-list">{anti_items}</ul>'
        f'</footer>'
        f'</section>'
    )


def build_artboard_html(presets_dir, spec, extra_dir=None):
    """Build a self-contained offline HTML artboard comparing preset slices."""
    manifest = load_presets(presets_dir)
    presets = list(manifest['presets']) + load_extra_presets(extra_dir)
    presets = presets[:len(OPTION_LETTERS)]
    scoped_css_blocks = []
    slice_blocks = []
    for idx, preset in enumerate(presets):
        base_dir = Path(preset.get('_dir') or presets_dir).resolve()
        css_path = (base_dir / preset['css_file']).resolve()
        if base_dir not in css_path.parents or not css_path.is_file():
            raise ValueError(f'Invalid or escaping preset CSS path: {preset.get("css_file")}')
        scoped_css_blocks.append(scope_preset_css(css_path.read_text(encoding='utf-8'), preset['id']))
        slice_blocks.append(render_slice(OPTION_LETTERS[idx], preset, spec))

    scoped_css = '\n'.join(scoped_css_blocks)
    slices_html = '\n'.join(slice_blocks)
    page_title = esc(spec['app_name'])
    page_domain = esc(spec['domain'])
    option_codes = ' / '.join(f'<code>{OPTION_LETTERS[i]}</code>' for i in range(len(presets)))

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title} — Visual Direction Artboard</title>
<style>
:root {{
  --page-bg: #f6f6f4;
  --page-fg: #18181b;
  --page-muted: #52525b;
  --page-card: #ffffff;
  --page-border: #d4d4d8;
}}
[data-theme="dark"] {{
  --page-bg: #111214;
  --page-fg: #f4f4f5;
  --page-muted: #a1a1aa;
  --page-card: #18191c;
  --page-border: #2e3035;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  padding: 24px;
  background: var(--page-bg);
  color: var(--page-fg);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif;
  line-height: 1.45;
}}
.topbar {{
  max-width: 1380px;
  margin: 0 auto 20px;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--page-border);
}}
.topbar h1 {{ margin: 0 0 4px; font-size: 20px; }}
.topbar p {{ margin: 0; color: var(--page-muted); font-size: 14px; }}
.theme-toggle {{
  padding: 8px 14px;
  border-radius: 6px;
  border: 1px solid var(--page-border);
  background: var(--page-card);
  color: var(--page-fg);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}}
.board-grid {{
  max-width: 1380px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(360px, 1fr));
  gap: 18px;
}}
.board-col {{
  background: var(--page-card);
  border: 1px solid var(--page-border);
  border-radius: 10px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}}
.col-head {{ font-size: 15px; }}
.option-tag {{
  display: inline-block;
  font-weight: 700;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}}
.mode-pill {{
  display: inline-block;
  margin-left: 6px;
  padding: 1px 6px;
  font-size: 11px;
  border-radius: 4px;
  background: rgba(128, 128, 128, 0.14);
  color: var(--page-muted);
}}
.col-summary {{ margin: 4px 0 0; font-size: 13px; color: var(--page-muted); }}
{scoped_css}
.preset-scope {{
  background: var(--ui-bg);
  color: var(--ui-text);
  font-family: var(--ui-font-body);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius);
  padding: 14px;
  transition: background var(--ui-motion-ms) ease, color var(--ui-motion-ms) ease;
}}
.slice-shell {{ display: flex; flex-direction: column; gap: 10px; }}
.slice-nav {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--ui-border);
}}
.slice-brand {{
  font-family: var(--ui-font-display);
  font-weight: 700;
  font-size: 15px;
}}
.slice-links {{ display: flex; gap: 10px; font-size: 12px; color: var(--ui-text-muted); }}
.slice-btn {{
  border: 0;
  background: var(--ui-accent);
  color: var(--ui-accent-contrast);
  border-radius: var(--ui-radius);
  padding: 6px 10px;
  font-size: 12px;
  font-weight: 600;
}}
.archetype-single-column-ledger {{ padding: 6px 16px; }}
.ledger-strip {{
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  padding: 6px 8px;
  background: var(--ui-surface-muted);
  border-radius: var(--ui-radius);
}}
.ledger-rows {{ display: flex; flex-direction: column; gap: 6px; }}
.ledger-row {{
  display: flex;
  justify-content: space-between;
  padding: 8px 10px;
  background: var(--ui-surface);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius);
  font-size: 12px;
}}
.folded-pill {{ font-size: 11px; color: var(--ui-text-muted); border-top: 1px dashed var(--ui-border); padding-top: 6px; }}
.wb-split {{ display: grid; grid-template-columns: 84px 1fr; gap: 10px; }}
.wb-rail {{
  background: var(--ui-surface-muted);
  border: 1px solid var(--ui-border);
  padding: 6px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 11px;
}}
.wb-rail-item {{ padding: 4px 6px; border-radius: var(--ui-radius); color: var(--ui-text-muted); }}
.wb-rail-item.active {{ background: var(--ui-accent); color: var(--ui-accent-contrast); font-weight: 600; }}
.wb-main {{ display: flex; flex-direction: column; gap: 8px; }}
.wb-stat {{
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  background: var(--ui-surface);
  border: 1px solid var(--ui-border);
  padding: 6px 10px;
  font-size: 12px;
}}
.wb-stat strong {{ font-family: var(--ui-font-mono); font-size: 18px; }}
.poster-head {{
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px;
  border-bottom: 2px solid var(--ui-border);
  padding-bottom: 8px;
}}
.poster-kicker {{ font-family: var(--ui-font-mono); font-size: 10px; color: var(--ui-text-muted); }}
.poster-title {{ font-family: var(--ui-font-display); font-size: 20px; font-weight: 900; flex: 1 1 auto; }}
.poster-split {{ display: grid; grid-template-columns: 1.2fr 0.8fr; gap: 10px; }}
.poster-col {{ display: flex; flex-direction: column; gap: 8px; }}
.poster-gauge {{
  background: var(--ui-surface);
  border: 1px solid var(--ui-border);
  box-shadow: var(--ui-shadow);
  padding: 10px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 8px;
}}
.gauge-label {{ font-size: 11px; font-weight: 700; }}
.gauge-bar {{ height: 10px; background: var(--ui-surface-muted); border: 1px solid var(--ui-border); }}
.gauge-bar span {{ display: block; height: 100%; background: var(--ui-accent); }}
.spotlight-band {{
  background: var(--ui-surface);
  border-left: 4px solid var(--ui-accent);
  border-radius: var(--ui-radius);
  box-shadow: var(--ui-shadow);
  padding: 12px;
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}}
.spotlight-band strong {{ font-size: 22px; font-family: var(--ui-font-display); }}
.metric-card {{
  background: var(--ui-surface);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius);
  box-shadow: var(--ui-shadow);
  padding: 10px;
}}
.metric-label {{ font-size: 11px; color: var(--ui-text-muted); }}
.metric-value {{
  font-family: var(--ui-font-display);
  font-variant-numeric: tabular-nums;
  font-size: 22px;
  font-weight: 700;
  margin: 2px 0;
}}
.metric-note {{ font-size: 11px; color: var(--ui-text-muted); }}
.slice-form {{
  background: var(--ui-surface-muted);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius);
  padding: 10px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}}
.slice-label {{ font-size: 12px; font-weight: 600; }}
.slice-input {{
  width: 100%;
  padding: 7px 9px;
  background: var(--ui-surface);
  color: var(--ui-text);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius);
  font-size: 12px;
}}
.slice-error {{ font-size: 11px; color: var(--ui-danger); font-weight: 600; }}
.col-foot {{ font-size: 12px; color: var(--page-muted); }}
.foot-note {{ margin-bottom: 5px; }}
.anti-list {{ margin: 0; padding-left: 18px; }}
.decision-bar {{
  max-width: 1380px;
  margin: 20px auto 0;
  padding: 14px 16px;
  background: var(--page-card);
  border: 1px solid var(--page-border);
  border-radius: 10px;
  font-size: 13px;
}}
</style>
</head>
<body>
<header class="topbar">
  <div>
    <h1>{page_title}</h1>
    <p>{page_domain}</p>
  </div>
  <button type="button" class="theme-toggle" id="themeToggle">Switch to Dark Theme</button>
</header>
<main class="board-grid">
{slices_html}
</main>
<footer class="decision-bar">
  <strong>Next step:</strong> Reply in chat with {option_codes} (or describe one adjustment).
</footer>
<script>
(function () {{
  var root = document.documentElement;
  var btn = document.getElementById('themeToggle');
  btn.addEventListener('click', function () {{
    var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    btn.textContent = next === 'dark' ? 'Switch to Light Theme' : 'Switch to Dark Theme';
  }});
}})();
</script>
</body>
</html>
"""


def validate_pack(pack_path):
    """Validate docs/spec/03-frontend-pack.md line cap and required sections."""
    path = Path(pack_path)
    if not path.is_file():
        return [f'File not found: {path}']
    content = path.read_text(encoding='utf-8')
    lines = content.splitlines()
    if not lines or not content.strip():
        return [f'Frontend pack is empty: {path}']
    errors = []
    if len(lines) > MAX_PACK_LINES:
        errors.append(f'Line count {len(lines)} exceeds limit {MAX_PACK_LINES}: {path}')
    for label, pattern in REQUIRED_SECTIONS:
        if not any(pattern.search(line) for line in lines):
            errors.append(f'Missing required section heading matching "{label}"')
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description='Generate offline UI artboard or validate 03-frontend-pack.md')
    parser.add_argument('--presets-dir', default=None, help='Directory containing manifest.json and CSS presets')
    parser.add_argument('--extra-presets-dir', default=None, help='Optional personal taste/packs directory')
    parser.add_argument('--list-presets', action='store_true', help='Print available preset metadata as JSON')
    parser.add_argument('--out', default=None, help='Output path for self-contained artboard HTML')
    parser.add_argument('--title', default='', help='Project title for artboard preview')
    parser.add_argument('--domain', default='', help='One-line domain summary for artboard preview')
    parser.add_argument('--spec', default=None, help='Optional JSON file overriding sample slice labels')
    parser.add_argument('--validate-pack', default=None, help='Validate a 03-frontend-pack.md contract file')
    args = parser.parse_args(argv)

    if args.validate_pack:
        errors = validate_pack(args.validate_pack)
        if errors:
            for err in errors:
                print(f'[ui-artboard] {err}', file=sys.stderr)
            return 1
        print(f'[ui-artboard] valid: {args.validate_pack}')
        return 0

    presets_dir = Path(args.presets_dir) if args.presets_dir else default_presets_dir()

    if args.list_presets:
        data = load_presets(presets_dir)
        clean = [{k: v for k, v in p.items() if k != '_dir'} for p in data['presets']]
        if args.extra_presets_dir:
            for p in load_extra_presets(args.extra_presets_dir):
                clean.append({k: v for k, v in p.items() if k != '_dir'})
        print(json.dumps({'presets': clean}, ensure_ascii=False, indent=2))
        return 0

    if args.out:
        spec = load_spec(args.spec, args.title, args.domain)
        rendered = build_artboard_html(presets_dir, spec, extra_dir=args.extra_presets_dir)
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding='utf-8')
        print(str(out_path))
        return 0

    parser.print_help(sys.stderr)
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
