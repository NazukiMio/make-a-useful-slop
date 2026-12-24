import argparse
import html
import importlib
import json
import re
import sys
from pathlib import Path

_SKILL = Path(__file__).resolve().parent.parent
sys.path += [str(_SKILL / 'guardrails'), str(_SKILL / 'resources/guardrails')]
_messages = importlib.import_module('messages')
msg, MESSAGES = _messages.msg, _messages.MESSAGES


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
    root = script_dir.parent
    if not (root / 'manifest.json').is_file():
        root = root / 'resources'
    installed = root / 'templates' / 'ui-presets'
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


def build_drafts_board_html(drafts_dir, title='', domain=''):
    """Assemble isolated HTML drafts into an interactive multi-draft annotation canvas."""
    root = Path(drafts_dir).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f'Drafts directory not found: {root}')
    draft_files = []
    for cand in sorted(root.iterdir()):
        resolved = cand.resolve()
        if resolved.parent != root or not resolved.is_file() or cand.suffix.lower() not in {'.html', '.htm'}:
            continue
        draft_files.append(resolved)
    draft_files = draft_files[:12]
    if not draft_files:
        raise ValueError(f'No .html draft files found in {root}')

    draft_meta = []
    slots_html = []
    for idx, df in enumerate(draft_files, start=1):
        raw_html = df.read_text(encoding='utf-8')
        if EXTERNAL_URL_RE.search(raw_html):
            raise ValueError(f'Draft {df.name} contains external http/https URLs')
        stem = df.stem.replace('-', ' ').replace('_', ' ').strip() or f'Draft {idx}'
        label = f'#{idx} {stem}'
        draft_meta.append({'id': str(idx), 'label': label, 'file': df.name})
        slots_html.append(
            f'<section class="draft-slot" data-draft="{idx}">'
            f'<div class="slot-head"><h2>{esc(label)}</h2>'
            f'<span class="slot-file">{esc(df.name)}</span></div>'
            f'<div class="viewport-frame" data-frame="{idx}">'
            f'<iframe class="draft-frame" sandbox="" title="{esc(label)}" srcdoc="{esc(raw_html)}"></iframe>'
            f'<div class="annot-layer" data-layer="{idx}" data-label="{esc(label)}"></div>'
            f'</div></section>'
        )

    page_title = esc(title or 'Multi-Draft Review Board')
    page_domain = esc(domain or 'Compare isolated drafts, box areas you like or want blended, and export one brief.')
    draft_meta_json = json.dumps(draft_meta, ensure_ascii=False).replace('</', '<\\/')
    view_buttons = ''.join(
        f'<button type="button" class="ctrl-btn" data-view="{d["id"]}">#{esc(d["id"])}</button>'
        for d in draft_meta
    )
    words = {code.split('.')[1]: msg(code) for code in MESSAGES if code.startswith('board.')}
    blend_options = ''.join(
        f'<option value="{esc(d["id"])}">{esc(d["label"])}</option>'
        for d in draft_meta
    )

    return f"""<!DOCTYPE html>
<html lang="{_messages.ui_lang()}" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title} — Draft Comparison &amp; Annotation</title>
<style>
:root {{
  --bg: #eceae4; --bar: #161618; --bar-surf: #252529; --bar-bd: #3b3b42;
  --fg: #18181b; --muted: #52525b; --card: #ffffff; --bd: #d4d4d8; --acc: #d9481e;
}}
[data-theme="dark"] {{
  --bg: #0e0f12; --fg: #f4f4f5; --muted: #a1a1aa; --card: #18191d; --bd: #2e3038;
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg); color: var(--fg); font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif; font-size: 14px; }}
.studio-bar {{ position: sticky; top: 0; z-index: 40; background: var(--bar); color: #f4f4f6; border-bottom: 1px solid var(--bar-bd); padding: 10px 16px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; }}
.bar-title strong {{ display: block; font-size: 14px; }}
.bar-title span {{ font-size: 12px; color: #a1a1aa; }}
.bar-controls {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
.ctrl-group {{ display: inline-flex; flex-wrap: wrap; background: var(--bar-surf); border: 1px solid var(--bar-bd); border-radius: 6px; padding: 2px; gap: 2px; }}
.ctrl-btn {{ border: 0; background: transparent; color: #b4b4bd; padding: 5px 9px; border-radius: 4px; font-size: 12px; font-weight: 600; cursor: pointer; }}
.ctrl-btn.active {{ background: #ffffff; color: #111827; }}
.ctrl-btn.is-annot.active {{ background: var(--acc); color: #ffffff; }}
.stage {{ max-width: 1440px; margin: 0 auto; padding: 16px; }}
.stage-grid {{ display: grid; grid-template-columns: 1fr; gap: 18px; }}
@media (min-width: 1080px) {{ .stage-grid.is-all {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
.stage-grid.is-narrow {{ display: flex; flex-wrap: wrap; justify-content: center; gap: 20px; }}
.stage-grid.is-narrow .draft-slot {{ width: 390px; max-width: 100%; }}
.draft-slot {{ min-width: 0; display: flex; flex-direction: column; gap: 6px; }}
.draft-slot.is-hidden {{ display: none; }}
.slot-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }}
.slot-head h2 {{ margin: 0; font-size: 13px; }}
.slot-file {{ font-family: ui-monospace, monospace; font-size: 11px; color: var(--muted); }}
.viewport-frame {{ position: relative; width: 100%; height: 520px; border: 1px solid var(--bd); border-radius: 6px; background: var(--card); overflow: hidden; }}
.draft-frame {{ width: 100%; height: 100%; border: 0; display: block; }}
.annot-layer {{ position: absolute; inset: 0; z-index: 10; pointer-events: none; }}
body.annot-mode .annot-layer {{ pointer-events: auto; cursor: crosshair; background: rgba(217, 72, 30, 0.04); }}
.annot-marquee {{ position: absolute; border: 2px dashed var(--acc); background: rgba(217, 72, 30, 0.14); pointer-events: none; }}
.annot-box {{ position: absolute; border: 2px solid var(--acc); background: rgba(217, 72, 30, 0.12); pointer-events: auto; cursor: pointer; }}
.annot-box[data-intent="like"] {{ border-color: #16a34a; background: rgba(22, 163, 74, 0.12); }}
.annot-box[data-intent="meh"] {{ border-color: #d97706; background: rgba(217, 119, 6, 0.12); }}
.annot-box[data-intent="blend"] {{ border-color: #7c3aed; background: rgba(124, 58, 237, 0.12); }}
.annot-pin {{ position: absolute; top: -11px; left: -2px; padding: 1px 6px; border-radius: 3px; background: var(--acc); color: #fff; font-size: 10px; font-weight: 700; white-space: nowrap; }}
.annot-box[data-intent="like"] .annot-pin {{ background: #15803d; }}
.annot-box[data-intent="meh"] .annot-pin {{ background: #b45309; }}
.annot-box[data-intent="blend"] .annot-pin {{ background: #6d28d9; }}
.modal-bg {{ position: fixed; inset: 0; z-index: 60; background: rgba(0, 0, 0, 0.45); display: flex; align-items: center; justify-content: center; padding: 16px; }}
.hidden {{ display: none !important; }}
.modal-card {{ width: min(540px, 100%); max-height: 88vh; overflow-y: auto; background: #1c1d21; color: #f4f4f6; border: 1px solid #3f3f46; border-radius: 8px; padding: 16px; display: flex; flex-direction: column; gap: 10px; }}
.intent-row {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }}
.i-btn {{ border: 1px solid #3f3f46; background: #27272d; color: #d4d4d8; padding: 6px; border-radius: 4px; font-size: 12px; cursor: pointer; }}
.i-btn.active {{ background: #ffffff; color: #111827; font-weight: 700; }}
.dark-in {{ width: 100%; padding: 8px; background: #111216; color: #f4f4f6; border: 1px solid #3f3f46; border-radius: 4px; }}
.m-acts {{ display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px; }}
.m-btn {{ border: 1px solid #3f3f46; background: #27272d; color: #f4f4f6; padding: 6px 12px; border-radius: 4px; cursor: pointer; font-size: 12px; }}
.m-btn.prim {{ background: var(--acc); border-color: var(--acc); color: #fff; font-weight: 600; }}
@media (prefers-reduced-motion: reduce) {{ *, *::before, *::after {{ transition-duration: 0.01ms !important; animation-duration: 0.01ms !important; }} }}
</style>
</head>
<body>
<header class="studio-bar">
  <div class="bar-title"><strong>{page_title}</strong><span>{page_domain}</span></div>
  <div class="bar-controls">
    <div class="ctrl-group"><button type="button" class="ctrl-btn active" data-view="all">{words["all"]}</button>{view_buttons}</div>
    <div class="ctrl-group"><button type="button" class="ctrl-btn active" data-theme="light">{words["light"]}</button><button type="button" class="ctrl-btn" data-theme="dark">{words["dark"]}</button></div>
    <div class="ctrl-group"><button type="button" class="ctrl-btn active" data-width="global">{words["wide"]}</button><button type="button" class="ctrl-btn" data-width="narrow">390px</button></div>
    <div class="ctrl-group"><button type="button" class="ctrl-btn is-annot" id="toggleAnnot">{words["annotate"]}</button><button type="button" class="ctrl-btn" id="openList">{words["list"]} (0)</button></div>
  </div>
</header>
<main class="stage"><div id="stageGrid" class="stage-grid is-all">{''.join(slots_html)}</div></main>
<div id="annotModal" class="modal-bg hidden"><div class="modal-card">
  <h3 id="modalTitle" style="margin:0;font-size:15px;">{words["new"]}</h3>
  <div id="modalMeta" style="font-family:monospace;font-size:11px;color:#a1a1aa;"></div>
  <div class="intent-row">
    <button type="button" class="i-btn active" data-intent="like">{words["like"]}</button>
    <button type="button" class="i-btn" data-intent="tweak">{words["tweak"]}</button>
    <button type="button" class="i-btn" data-intent="blend">{words["blend"]}</button>
    <button type="button" class="i-btn" data-intent="meh">{words["meh"]}</button>
  </div>
  <div id="blendWrap" class="hidden"><select id="blendSelect" class="dark-in">{blend_options}</select></div>
  <input id="noteIn" type="text" class="dark-in" placeholder="{words["placeholder"]}">
  <div class="m-acts">
    <button type="button" class="m-btn hidden" id="delBtn" style="margin-right:auto;color:#fca5a5;">{words["delete"]}</button>
    <button type="button" class="m-btn" id="cancelBtn">{words["cancel"]}</button>
    <button type="button" class="m-btn prim" id="saveBtn">{words["save"]}</button>
  </div>
</div></div>
<div id="listModal" class="modal-bg hidden"><div class="modal-card">
  <div style="display:flex;justify-content:space-between;align-items:center;"><strong id="listTitle">{words["list"]}</strong><button type="button" class="m-btn" id="closeListBtn">{words["close"]}</button></div>
  <div id="listItems" style="display:flex;flex-direction:column;gap:6px;font-size:12px;"></div>
  <textarea id="exportBox" class="dark-in" style="min-height:110px;font-family:monospace;font-size:11px;" readonly></textarea>
  <div class="m-acts"><button type="button" class="m-btn" id="clearAllBtn" style="margin-right:auto;">{words["clear"]}</button><button type="button" class="m-btn prim" id="copyBtn">{words["copy"]}</button></div>
</div></div>
<script>
(function () {{
  var DRAFTS = {draft_meta_json};
  var T = {json.dumps(words, ensure_ascii=False)};
  var LABELS = {{ like: T.like, tweak: T.tweak, blend: T.blend, meh: T.meh }};
  var KEY = 'maus_drafts_annotations_v1';
  var annots = [];
  try {{ annots = JSON.parse(sessionStorage.getItem(KEY) || '[]'); if (!Array.isArray(annots)) annots = []; }} catch (e) {{ annots = []; }}
  var annotMode = false, pending = null, editId = null, drag = null, selIntent = 'like';
  function el(t, attrs, txt) {{
    var n = document.createElement(t);
    if (attrs) Object.keys(attrs).forEach(function (k) {{ n.setAttribute(k, attrs[k]); }});
    if (txt) n.textContent = txt;
    return n;
  }}
  function draftName(id) {{ var f = DRAFTS.find(function (d) {{ return d.id === id; }}); return f ? f.label : ('#' + id); }}
  function saveStore() {{
    try {{ sessionStorage.setItem(KEY, JSON.stringify(annots)); }} catch (e) {{}}
    document.getElementById('openList').textContent = T.list + ' (' + annots.length + ')';
    renderBoxes();
  }}
  function renderBoxes() {{
    document.querySelectorAll('.annot-layer').forEach(function (layer) {{
      var did = layer.dataset.layer;
      layer.replaceChildren();
      annots.filter(function (a) {{ return a.draft === did; }}).forEach(function (a) {{
        var box = el('div', {{ class: 'annot-box', 'data-intent': a.intent, style: 'left:' + a.x + '%;top:' + a.y + '%;width:' + a.w + '%;height:' + a.h + '%;' }});
        box.appendChild(el('span', {{ class: 'annot-pin' }}, '#' + a.seq + ' ' + LABELS[a.intent]));
        box.addEventListener('click', function (ev) {{ ev.stopPropagation(); openEdit(a.id); }});
        layer.appendChild(box);
      }});
    }});
  }}
  function setIntent(v) {{
    selIntent = v;
    document.querySelectorAll('.i-btn').forEach(function (b) {{ b.classList.toggle('active', b.dataset.intent === v); }});
    document.getElementById('blendWrap').classList.toggle('hidden', v !== 'blend');
  }}
  function openNew(p) {{
    editId = null; pending = p;
    document.getElementById('modalTitle').textContent = T.new + ' · ' + draftName(p.draft);
    document.getElementById('modalMeta').textContent = T.at + ' x=' + p.x + '%, y=' + p.y + '%, ' + p.w + '%x' + p.h + '%';
    setIntent('like'); document.getElementById('noteIn').value = '';
    document.getElementById('delBtn').classList.add('hidden');
    document.getElementById('annotModal').classList.remove('hidden');
  }}
  function openEdit(id) {{
    var f = annots.find(function (a) {{ return a.id === id; }}); if (!f) return;
    editId = id; pending = null;
    document.getElementById('modalTitle').textContent = T.edit + ' #' + f.seq + ' · ' + draftName(f.draft);
    document.getElementById('modalMeta').textContent = T.at + ' x=' + f.x + '%, y=' + f.y + '%, ' + f.w + '%x' + f.h + '%';
    setIntent(f.intent); if (f.blendTarget) document.getElementById('blendSelect').value = f.blendTarget;
    document.getElementById('noteIn').value = f.note || '';
    document.getElementById('delBtn').classList.remove('hidden');
    document.getElementById('annotModal').classList.remove('hidden');
  }}
  document.querySelectorAll('.i-btn').forEach(function (b) {{ b.addEventListener('click', function () {{ setIntent(b.dataset.intent); }}); }});
  document.getElementById('cancelBtn').addEventListener('click', function () {{ document.getElementById('annotModal').classList.add('hidden'); }});
  document.getElementById('delBtn').addEventListener('click', function () {{ annots = annots.filter(function (a) {{ return a.id !== editId; }}); document.getElementById('annotModal').classList.add('hidden'); saveStore(); }});
  document.getElementById('saveBtn').addEventListener('click', function () {{
    var tgt = selIntent === 'blend' ? document.getElementById('blendSelect').value : '';
    var note = document.getElementById('noteIn').value.trim();
    if (editId) {{
      annots = annots.map(function (a) {{ return a.id === editId ? Object.assign({{}}, a, {{ intent: selIntent, blendTarget: tgt, note: note }}) : a; }});
    }} else if (pending) {{
      var seq = annots.reduce(function (m, x) {{ return Math.max(m, x.seq); }}, 0) + 1;
      annots.push(Object.assign({{ id: 'a-' + Date.now() + '-' + seq, seq: seq, intent: selIntent, blendTarget: tgt, note: note }}, pending));
    }}
    document.getElementById('annotModal').classList.add('hidden'); saveStore();
  }});
  window.addEventListener('pointermove', function (ev) {{
    if (!drag) return;
    drag.cx = Math.max(0, Math.min(drag.r.width, ev.clientX - drag.r.left));
    drag.cy = Math.max(0, Math.min(drag.r.height, ev.clientY - drag.r.top));
    drag.mq.style.left = Math.min(drag.sx, drag.cx) + 'px'; drag.mq.style.top = Math.min(drag.sy, drag.cy) + 'px';
    drag.mq.style.width = Math.abs(drag.cx - drag.sx) + 'px'; drag.mq.style.height = Math.abs(drag.cy - drag.sy) + 'px';
  }});
  window.addEventListener('pointerup', function () {{
    if (!drag) return;
    var layer = drag.layer, r = drag.r, sx = drag.sx, sy = drag.sy, cx = drag.cx, cy = drag.cy; drag.mq.remove(); drag = null;
    var l = Math.min(sx, cx), t = Math.min(sy, cy), w = Math.abs(cx - sx), h = Math.abs(cy - sy);
    if (w < 14 || h < 14) {{ w = Math.min(r.width * 0.4, 150); h = Math.min(r.height * 0.24, 72); l = Math.max(4, Math.min(r.width - w - 4, cx - w / 2)); t = Math.max(4, Math.min(r.height - h - 4, cy - h / 2)); }}
    openNew({{ draft: layer.dataset.layer, x: Math.round((l / r.width) * 100), y: Math.round((t / r.height) * 100), w: Math.max(6, Math.round((w / r.width) * 100)), h: Math.max(6, Math.round((h / r.height) * 100)) }});
  }});
  document.querySelectorAll('.annot-layer').forEach(function (layer) {{
    layer.addEventListener('pointerdown', function (ev) {{
      if (!annotMode || ev.target !== layer) return;
      var r = layer.getBoundingClientRect();
      var sx = Math.max(0, Math.min(r.width, ev.clientX - r.left)), sy = Math.max(0, Math.min(r.height, ev.clientY - r.top));
      var mq = el('div', {{ class: 'annot-marquee', style: 'left:' + sx + 'px;top:' + sy + 'px;width:0;height:0;' }});
      layer.appendChild(mq); drag = {{ layer: layer, r: r, sx: sx, sy: sy, cx: sx, cy: sy, mq: mq }};
    }});
  }});
  function renderList() {{
    var list = document.getElementById('listItems'); list.replaceChildren();
    document.getElementById('listTitle').textContent = T.list + ' (' + annots.length + ')';
    var lines = ['### ' + T.export_title, ''];
    annots.forEach(function (a) {{
      var bt = a.blendTarget ? (' -> ' + T.blend_with + draftName(a.blendTarget)) : '';
      list.appendChild(el('div', {{ style: 'border:1px solid #3f3f46;padding:6px 8px;border-radius:4px;' }}, '#' + a.seq + ' ' + draftName(a.draft) + ' | ' + LABELS[a.intent] + bt + ' | ' + (a.note || T.no_note)));
      lines.push('- **[#' + a.seq + ' · ' + draftName(a.draft) + ']** (x=' + a.x + '%, y=' + a.y + '%, ' + a.w + '%x' + a.h + '%) | **' + LABELS[a.intent] + '**' + bt + ' | ' + (a.note || T.no_note));
    }});
    document.getElementById('exportBox').value = annots.length ? lines.join('\\n') : T.empty;
  }}
  document.getElementById('toggleAnnot').addEventListener('click', function () {{ annotMode = !annotMode; this.classList.toggle('active', annotMode); document.body.classList.toggle('annot-mode', annotMode); }});
  document.getElementById('openList').addEventListener('click', function () {{ renderList(); document.getElementById('listModal').classList.remove('hidden'); }});
  document.getElementById('closeListBtn').addEventListener('click', function () {{ document.getElementById('listModal').classList.add('hidden'); }});
  document.getElementById('clearAllBtn').addEventListener('click', function () {{ annots = []; saveStore(); renderList(); }});
  document.getElementById('copyBtn').addEventListener('click', function () {{ var b = document.getElementById('exportBox'); b.select(); try {{ navigator.clipboard.writeText(b.value); }} catch (e) {{}} }});
  document.querySelectorAll('[data-view]').forEach(function (btn) {{ btn.addEventListener('click', function () {{
    var v = btn.dataset.view;
    document.querySelectorAll('[data-view]').forEach(function (x) {{ x.classList.toggle('active', x === btn); }});
    document.getElementById('stageGrid').classList.toggle('is-all', v === 'all');
    document.querySelectorAll('.draft-slot').forEach(function (s) {{ s.classList.toggle('is-hidden', v !== 'all' && s.dataset.draft !== v); }});
  }}); }});
  document.querySelectorAll('[data-theme]').forEach(function (btn) {{ btn.addEventListener('click', function () {{
    var t = btn.dataset.theme;
    document.querySelectorAll('[data-theme]').forEach(function (x) {{ x.classList.toggle('active', x === btn); }});
    document.documentElement.setAttribute('data-theme', t);
  }}); }});
  document.querySelectorAll('[data-width]').forEach(function (btn) {{ btn.addEventListener('click', function () {{
    var w = btn.dataset.width;
    document.querySelectorAll('[data-width]').forEach(function (x) {{ x.classList.toggle('active', x === btn); }});
    document.getElementById('stageGrid').classList.toggle('is-narrow', w === 'narrow');
  }}); }});
  saveStore();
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
    parser.add_argument('--drafts-dir', default=None, help='Assemble multiple isolated HTML drafts into an annotation board')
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

    if args.out and args.drafts_dir:
        rendered = build_drafts_board_html(args.drafts_dir, title=args.title, domain=args.domain)
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding='utf-8')
        print(str(out_path))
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
