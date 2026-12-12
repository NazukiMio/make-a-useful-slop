#!/usr/bin/env python3
"""Local-first UI taste profile & reusable style-pack library for MAUS module `ui`."""

import argparse
import datetime
import json
import os
import re
import shutil
import sys
from pathlib import Path

SLUG_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,39}$')
EXTERNAL_URL_RE = re.compile(r'https?://', re.IGNORECASE)
UNSAFE_CSS_RE = re.compile(r'</\s*style\b|<\s*script\b', re.IGNORECASE)
THEME_BLOCK_RE = re.compile(r'(:root|\[data-theme\s*=\s*["\']?dark["\']?\])\s*\{([^}]*)\}', re.IGNORECASE | re.DOTALL)
PROP_RE = re.compile(r'(--[A-Za-z0-9_-]+)\s*:\s*([^;]+);')
HEX_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?$')
SKIP_DIRS = {'node_modules', 'artifacts', 'dist', 'build', '.git'}
STUDIO_SKINS = ('mineral', 'atelier', 'kinetic', 'editorial', 'workbench')
EXTRACTION_MODES = ('board_first', 'maus_light')
COMPANION_SKILL_MODES = ('maus_only', 'collaborate')
UNSAFE_SPECIMEN_RE = re.compile(
    r'<\s*(?:script|iframe|object|embed)\b|(?<![A-Za-z0-9_-])on[a-z]+\s*=|javascript\s*:',
    re.IGNORECASE,
)
STYLESHEET_LINK_RE = re.compile(
    r'<\s*link\b[^>]*(?:rel\s*=\s*["\']?stylesheet|href\s*=\s*["\'][^"\']*\.css)',
    re.IGNORECASE,
)
PREFERS_DARK_MEDIA_RE = re.compile(
    r'@media\s*\(\s*prefers-color-scheme\s*:\s*dark\s*\)\s*\{',
    re.IGNORECASE,
)
REQUIRED_THEME_TOKENS = ('--ui-bg', '--ui-text', '--ui-accent')
DESIGN_REQUIRED_SECTIONS = (
    ('Category Fit', re.compile(r'^#{1,6}\s+.*\bcategory\b', re.IGNORECASE)),
    ('Spatial & Grid Ratios', re.compile(r'^#{1,6}\s+.*\b(?:spatial|grid)\b', re.IGNORECASE)),
    ('Typography Scale', re.compile(r'^#{1,6}\s+.*\b(?:typography|type)\b', re.IGNORECASE)),
    ('Color Area & Surface', re.compile(r'^#{1,6}\s+.*\bcolor\b', re.IGNORECASE)),
    ('Component Grammar', re.compile(r'^#{1,6}\s+.*\bcomponent\b', re.IGNORECASE)),
    ('Signature Anchors', re.compile(r'^#{1,6}\s+.*\b(?:signature|anchor)\b', re.IGNORECASE)),
)
CONTRAST_PAIRS = (
    ('--ui-text', '--ui-bg', 4.5),
    ('--ui-text', '--ui-surface', 4.5),
    ('--ui-accent-contrast', '--ui-accent', 4.5),
    ('--ui-text-muted', '--ui-bg', 3.0),
)


def default_store_dir():
    override = os.environ.get('MAUS_CONFIG_DIR', '').strip()
    if override and os.path.isabs(override):
        return Path(override) / 'ui-taste'
    cfg_home = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(cfg_home) / 'make-a-useful-slop' / 'ui-taste'


def default_builtin_dir():
    script_dir = Path(__file__).resolve().parent
    root = script_dir.parent
    if not (root / 'manifest.json').is_file():
        root = root / 'resources'
    installed = root / 'templates' / 'ui-presets'
    if (installed / 'manifest.json').is_file():
        return installed
    return script_dir.parents[2] / 'templates' / 'ui-presets'


def empty_profile():
    return {
        'schema': 'ui-taste-1',
        'default_mode': 'standard',
        'whitespace_pref': 'balanced',
        'studio_skin': 'mineral',
        'extraction_mode': 'board_first',
        'companion_skill_mode': 'maus_only',
        'liked_traits': [],
        'disliked_traits': [],
        'copy_voice': '',
        'updated_at': '',
    }


def load_profile(store):
    pf = store / 'profile.json'
    if not pf.is_file():
        return empty_profile()
    data = json.loads(pf.read_text(encoding='utf-8'))
    base = empty_profile()
    base.update({k: v for k, v in data.items() if k in base})
    if base.get('studio_skin') not in STUDIO_SKINS:
        base['studio_skin'] = 'mineral'
    if base.get('extraction_mode') not in EXTRACTION_MODES:
        base['extraction_mode'] = 'board_first'
    if base.get('companion_skill_mode') not in COMPANION_SKILL_MODES:
        base['companion_skill_mode'] = 'maus_only'
    return base


def list_personal_packs(store):
    packs_dir = store / 'packs'
    if not packs_dir.is_dir():
        return []
    out = []
    for d in sorted(packs_dir.iterdir()):
        mf = d / 'manifest.json'
        if d.is_dir() and mf.is_file():
            item = json.loads(mf.read_text(encoding='utf-8'))
            item['source'] = 'personal'
            item['has_design'] = (d / 'DESIGN.md').is_file()
            item['has_specimen'] = (d / 'specimen.html').is_file()
            out.append(item)
    return out


def dedup_extend(existing, additions):
    seen = set(existing)
    merged = list(existing)
    for item in additions:
        val = item.strip()
        if val and val not in seen:
            seen.add(val)
            merged.append(val)
    return merged


def parse_hex_rgb(hex_str):
    h = hex_str.lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def contrast_ratio(hex1, hex2):
    def lum(rgb):
        def chan(c):
            return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        r, g, b = (chan(x) for x in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    l1, l2 = lum(parse_hex_rgb(hex1)), lum(parse_hex_rgb(hex2))
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def parse_csv_tags(raw_values):
    out, seen = [], set()
    for raw in raw_values or ():
        for part in str(raw).split(','):
            clean = part.strip()
            if clean and clean not in seen:
                seen.add(clean)
                out.append(clean)
    return out


def _split_prefers_dark_media(css_text):
    """Separate `@media (prefers-color-scheme: dark)` blocks from light/explicit theme blocks."""
    kept = []
    dark_chunks = []
    pos = 0
    n = len(css_text)
    for m in PREFERS_DARK_MEDIA_RE.finditer(css_text):
        start = m.start()
        if start < pos:
            continue
        kept.append(css_text[pos:start])
        idx = m.end()
        depth = 1
        while idx < n and depth > 0:
            ch = css_text[idx]
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
            idx += 1
        if depth == 0:
            dark_chunks.append(css_text[m.end():idx - 1])
            pos = idx
        else:
            dark_chunks.append(css_text[m.end():])
            pos = n
            break
    kept.append(css_text[pos:])
    return ''.join(kept), dark_chunks


def extract_css_blocks(css_text):
    light_vars, dark_vars = {}, {}
    non_dark_css, dark_chunks = _split_prefers_dark_media(css_text)
    for match in THEME_BLOCK_RE.finditer(non_dark_css):
        target = dark_vars if 'dark' in match.group(1).lower() else light_vars
        for k, v in PROP_RE.findall(match.group(2)):
            val = v.strip()
            if not EXTERNAL_URL_RE.search(val) and not UNSAFE_CSS_RE.search(val):
                target[k.strip()] = val
    for chunk in dark_chunks:
        for match in THEME_BLOCK_RE.finditer(chunk):
            for k, v in PROP_RE.findall(match.group(2)):
                val = v.strip()
                if not EXTERNAL_URL_RE.search(val) and not UNSAFE_CSS_RE.search(val):
                    dark_vars[k.strip()] = val
    return light_vars, dark_vars


def validate_theme_tokens(light_vars):
    missing = [tok for tok in REQUIRED_THEME_TOKENS if not str(light_vars.get(tok, '')).strip()]
    if missing:
        return [
            f'theme.css :root is missing required Studio token(s): {", ".join(missing)}'
        ]
    return []


def validate_design_md(md_text):
    if not isinstance(md_text, str) or not md_text.strip():
        return ['DESIGN.md is empty']
    lines = md_text.splitlines()
    errors = []
    for label, pattern in DESIGN_REQUIRED_SECTIONS:
        if not any(pattern.search(line) for line in lines):
            errors.append(f'DESIGN.md missing section heading matching "{label}"')
    return errors


def validate_specimen_html(html_text):
    if not isinstance(html_text, str) or not html_text.strip():
        return ['specimen.html is empty']
    errors = []
    if EXTERNAL_URL_RE.search(html_text):
        errors.append('specimen.html contains external http/https URLs')
    if UNSAFE_SPECIMEN_RE.search(html_text):
        errors.append('specimen.html contains disallowed script, inline event handler, iframe, or javascript: URI')
    if STYLESHEET_LINK_RE.search(html_text):
        errors.append('specimen.html must be self-contained (inline CSS in <style>; do not use <link rel="stylesheet">)')
    return errors


ART_MAX_CHARS = 40000
ART_ROOT_RE = re.compile(r'^\s*(?:<\?xml[^>]*\?>\s*)?<svg\b[^>]*\bviewBox\s*=', re.IGNORECASE)
ART_UNSAFE_RE = re.compile(
    r'<\s*(?:script|foreignObject|iframe|object|embed|image|use|a|animate|set)\b'
    r'|(?<![A-Za-z0-9_-])on[a-z]+\s*='
    r'|javascript\s*:|<!\s*(?:DOCTYPE|ENTITY)|@import'
    r'|(?:xlink:)?href\s*=\s*["\'](?!#)'
    r'|url\(\s*["\']?(?!#)',
    re.IGNORECASE,
)


def validate_art_svg(svg_text, label='art.svg'):
    """Cover art: a self-contained abstract square SVG (no scripts, links, images or external refs)."""
    if not isinstance(svg_text, str) or not svg_text.strip():
        return [f'{label} is empty']
    errors = []
    if len(svg_text) > ART_MAX_CHARS:
        errors.append(f'{label} exceeds {ART_MAX_CHARS} characters')
    if not ART_ROOT_RE.search(svg_text):
        errors.append(f'{label} must start with an <svg> element that has a viewBox')
    if EXTERNAL_URL_RE.search(re.sub(r'xmlns(?::\w+)?\s*=\s*["\'][^"\']*["\']', '', svg_text)):
        errors.append(f'{label} contains external http/https URLs')
    if ART_UNSAFE_RE.search(svg_text):
        errors.append(f'{label} contains scripts, event handlers, embedded images, links or external references')
    return errors


def check_theme_contrast(light_vars, dark_vars):
    issues = []
    for theme_name, vmap in (('light', light_vars), ('dark', dark_vars)):
        if not vmap:
            continue
        for fg, bg, min_r in CONTRAST_PAIRS:
            c1, c2 = vmap.get(fg, '').strip(), vmap.get(bg, '').strip()
            if HEX_COLOR_RE.fullmatch(c1) and HEX_COLOR_RE.fullmatch(c2):
                ratio = contrast_ratio(c1, c2)
                if ratio < min_r:
                    issues.append(f'{theme_name} {fg} ({c1}) vs {bg} ({c2}): {ratio:.2f}:1 < {min_r:.1f}:1')
    return issues


def cmd_show(store):
    profile = load_profile(store)
    packs = list_personal_packs(store)
    print(json.dumps({'profile': profile, 'packs': packs}, ensure_ascii=False, indent=2))
    return 0


def cmd_update(store, args):
    profile = load_profile(store)
    if args.default_mode:
        profile['default_mode'] = args.default_mode
    if args.whitespace:
        profile['whitespace_pref'] = args.whitespace
    if getattr(args, 'studio_skin', None):
        profile['studio_skin'] = args.studio_skin
    if getattr(args, 'extraction_mode', None):
        profile['extraction_mode'] = args.extraction_mode
    if getattr(args, 'companion_skill_mode', None):
        profile['companion_skill_mode'] = args.companion_skill_mode
    if args.voice is not None:
        profile['copy_voice'] = args.voice.strip()
    if args.like:
        profile['liked_traits'] = dedup_extend(profile['liked_traits'], args.like)
    if args.dislike:
        profile['disliked_traits'] = dedup_extend(profile['disliked_traits'], args.dislike)
    profile['updated_at'] = datetime.date.today().isoformat()
    store.mkdir(parents=True, exist_ok=True)
    (store / 'profile.json').write_text(json.dumps(profile, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(profile, ensure_ascii=False, indent=2))
    return 0


def extract_pack_bullets(pack_path):
    """Extract compact metadata from 03-frontend-pack.md if provided."""
    info = {'plain_summary': '', 'copy_voice': '', 'anti_slop': []}
    if not pack_path:
        return info
    p = Path(pack_path)
    if not p.is_file():
        return info
    section = ''
    for raw in p.read_text(encoding='utf-8', errors='replace').splitlines():
        line = raw.strip()
        if line.startswith('#'):
            section = line.lower()
            continue
        if not line:
            continue
        clean = line.lstrip('-*0123456789. ').strip()
        if 'anti-slop' in section and len(info['anti_slop']) < 3:
            info['anti_slop'].append(clean)
        elif ('copy' in section or 'voice' in section) and not info['copy_voice']:
            info['copy_voice'] = clean
        elif 'aesthetic dials' in section and not info['plain_summary']:
            info['plain_summary'] = clean
    return info


def write_saved_pack(store, pack_id, name, mode, archetype, css_text, pack_md_path=None):
    if not SLUG_RE.fullmatch(pack_id):
        raise ValueError(f'Invalid pack id "{pack_id}". Use lowercase a-z, 0-9, and hyphens (max 40 chars).')
    if EXTERNAL_URL_RE.search(css_text):
        raise ValueError('Refusing CSS with external http/https URLs.')
    if UNSAFE_CSS_RE.search(css_text):
        raise ValueError('Refusing CSS containing </style> or <script> tags.')
    pack_dir = store / 'packs' / pack_id
    pack_dir.mkdir(parents=True, exist_ok=True)
    (pack_dir / 'theme.css').write_text(css_text, encoding='utf-8')
    extracted = extract_pack_bullets(pack_md_path)
    manifest = {
        'id': pack_id,
        'name': name or pack_id,
        'mode': mode,
        'layout_archetype': archetype,
        'plain_summary': extracted['plain_summary'] or f'Saved personal {mode} pack ({archetype}).',
        'copy_voice': extracted['copy_voice'] or 'Direct and plain domain prose.',
        'anti_slop': extracted['anti_slop'],
        'css_file': 'theme.css',
        'saved_at': datetime.date.today().isoformat(),
    }
    (pack_dir / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return manifest


def cmd_save_pack(store, args):
    css_src = Path(args.css)
    if not css_src.is_file():
        print(f'[ui-taste] CSS file not found: {css_src}', file=sys.stderr)
        return 1
    try:
        manifest = write_saved_pack(
            store, args.id, args.name, args.mode, args.archetype,
            css_src.read_text(encoding='utf-8'), pack_md_path=args.pack,
        )
    except ValueError as exc:
        print(f'[ui-taste] {exc}', file=sys.stderr)
        return 1
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


def cmd_extract(store, args):
    proj = Path(args.from_dir).resolve()
    if not proj.is_dir():
        print(f'[ui-taste] Directory not found: {proj}', file=sys.stderr)
        return 1
    light_vars = {}
    dark_vars = {}
    for p in sorted(proj.rglob('*')):
        if not p.is_file() or p.suffix.lower() not in {'.css', '.html', '.htm'}:
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(proj).parts):
            continue
        text = p.read_text(encoding='utf-8', errors='replace')
        for m in THEME_BLOCK_RE.finditer(text):
            target = dark_vars if 'dark' in m.group(1).lower() else light_vars
            for k, v in PROP_RE.findall(m.group(2)):
                val = v.strip()
                if not EXTERNAL_URL_RE.search(val) and not UNSAFE_CSS_RE.search(val):
                    target[k.strip()] = val

    if not light_vars and not dark_vars:
        print(f'[ui-taste] No :root or [data-theme="dark"] CSS custom properties found under {proj}', file=sys.stderr)
        return 1

    blocks = []
    if light_vars:
        lines = '\n'.join(f'  {k}: {v};' for k, v in light_vars.items())
        blocks.append(f':root {{\n{lines}\n}}')
    if dark_vars:
        lines = '\n'.join(f'  {k}: {v};' for k, v in dark_vars.items())
        blocks.append(f'[data-theme="dark"] {{\n{lines}\n}}')
    theme_css = '\n\n'.join(blocks) + '\n'

    contrast_issues = check_theme_contrast(light_vars, dark_vars)
    pack_md = None
    for cand in (proj / '03-frontend-pack.md', proj / 'docs' / 'spec' / '03-frontend-pack.md'):
        if cand.is_file():
            pack_md = cand
            break

    result = {
        'id': args.id,
        'light_var_count': len(light_vars),
        'dark_var_count': len(dark_vars),
        'contrast_ok': len(contrast_issues) == 0,
        'contrast_issues': contrast_issues,
        'saved': False,
    }
    if args.save:
        try:
            manifest = write_saved_pack(
                store, args.id, args.name, args.mode, args.archetype, theme_css, pack_md_path=pack_md,
            )
            result['saved'] = True
            result['manifest'] = manifest
        except ValueError as exc:
            print(f'[ui-taste] {exc}', file=sys.stderr)
            return 1
    else:
        result['theme_css'] = theme_css

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_export_bundle(store, args):
    if not SLUG_RE.fullmatch(args.id):
        print(f'[ui-taste] Invalid pack id "{args.id}".', file=sys.stderr)
        return 1
    pack_dir = store / 'packs' / args.id
    mf = pack_dir / 'manifest.json'
    cf = pack_dir / 'theme.css'
    if not mf.is_file() or not cf.is_file():
        print(f'[ui-taste] Pack "{args.id}" not found in {store}', file=sys.stderr)
        return 1
    bundle = {
        'schema': 'ui-pack-bundle-1',
        'manifest': json.loads(mf.read_text(encoding='utf-8')),
        'theme_css': cf.read_text(encoding='utf-8'),
    }
    df = pack_dir / 'DESIGN.md'
    sf = pack_dir / 'specimen.html'
    if df.is_file():
        bundle['design_md'] = df.read_text(encoding='utf-8')
    if sf.is_file():
        bundle['specimen_html'] = sf.read_text(encoding='utf-8')
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(str(out_path))
    return 0


def cmd_import_bundle(store, args):
    src = Path(args.file)
    if not src.is_file():
        print(f'[ui-taste] Bundle file not found: {src}', file=sys.stderr)
        return 1
    try:
        bundle = json.loads(src.read_text(encoding='utf-8'))
    except json.JSONDecodeError as exc:
        print(f'[ui-taste] Invalid JSON bundle: {exc}', file=sys.stderr)
        return 1
    if not isinstance(bundle, dict) or bundle.get('schema') != 'ui-pack-bundle-1':
        print('[ui-taste] Invalid bundle schema (expected ui-pack-bundle-1).', file=sys.stderr)
        return 1
    manifest = bundle.get('manifest')
    theme_css = bundle.get('theme_css')
    if not isinstance(manifest, dict) or not isinstance(theme_css, str):
        print('[ui-taste] Bundle missing manifest object or theme_css string.', file=sys.stderr)
        return 1
    pack_id = str(manifest.get('id', ''))
    if not SLUG_RE.fullmatch(pack_id):
        print(f'[ui-taste] Invalid pack id "{pack_id}" in bundle.', file=sys.stderr)
        return 1
    manifest_no_ref = {k: v for k, v in manifest.items() if k != 'source_ref'}
    if EXTERNAL_URL_RE.search(theme_css) or EXTERNAL_URL_RE.search(json.dumps(manifest_no_ref, ensure_ascii=False)):
        print('[ui-taste] Refusing bundle containing external http/https URLs.', file=sys.stderr)
        return 1
    if UNSAFE_SPECIMEN_RE.search(json.dumps(manifest_no_ref, ensure_ascii=False)):
        print('[ui-taste] Refusing unsafe script/event markup inside manifest.', file=sys.stderr)
        return 1
    if UNSAFE_CSS_RE.search(theme_css):
        print('[ui-taste] Refusing bundle containing </style> or <script> tags in CSS.', file=sys.stderr)
        return 1
    design_md = bundle.get('design_md')
    specimen_html = bundle.get('specimen_html')
    if specimen_html is not None:
        spec_errs = validate_specimen_html(specimen_html)
        if spec_errs:
            print(f'[ui-taste] Refusing unsafe specimen_html: {"; ".join(spec_errs)}', file=sys.stderr)
            return 1

    pack_dir = store / 'packs' / pack_id
    pack_dir.mkdir(parents=True, exist_ok=True)
    clean_manifest = dict(manifest)
    clean_manifest['css_file'] = 'theme.css'
    clean_manifest['imported_at'] = datetime.date.today().isoformat()
    (pack_dir / 'theme.css').write_text(theme_css, encoding='utf-8')
    if isinstance(design_md, str) and design_md.strip():
        (pack_dir / 'DESIGN.md').write_text(design_md, encoding='utf-8')
        clean_manifest['design_file'] = 'DESIGN.md'
    if isinstance(specimen_html, str) and specimen_html.strip():
        (pack_dir / 'specimen.html').write_text(specimen_html, encoding='utf-8')
        clean_manifest['specimen_file'] = 'specimen.html'
    (pack_dir / 'manifest.json').write_text(json.dumps(clean_manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(clean_manifest, ensure_ascii=False, indent=2))
    return 0


def cmd_save_dossier(store, args):
    if not SLUG_RE.fullmatch(args.id):
        print(f'[ui-taste] Invalid pack id "{args.id}". Use lowercase a-z, 0-9, and hyphens.', file=sys.stderr)
        return 1
    for label, pstr in (('DESIGN.md', args.design), ('theme.css', args.css), ('specimen.html', args.specimen)):
        if not Path(pstr).is_file():
            print(f'[ui-taste] {label} not found: {pstr}', file=sys.stderr)
            return 1
    design_text = Path(args.design).read_text(encoding='utf-8')
    css_text = Path(args.css).read_text(encoding='utf-8')
    specimen_text = Path(args.specimen).read_text(encoding='utf-8')

    errors = validate_design_md(design_text) + validate_specimen_html(specimen_text)
    art_texts = {}
    for fname, apath in (('art.svg', getattr(args, 'art', None)), ('art-dark.svg', getattr(args, 'art_dark', None))):
        if not apath:
            continue
        if not Path(apath).is_file():
            errors.append(f'{fname} not found: {apath}')
            continue
        art_texts[fname] = Path(apath).read_text(encoding='utf-8')
        errors.extend(validate_art_svg(art_texts[fname], fname))
    if EXTERNAL_URL_RE.search(css_text):
        errors.append('theme.css contains external http/https URLs')
    if UNSAFE_CSS_RE.search(css_text):
        errors.append('theme.css contains </style> or <script> tags')
    light_vars, dark_vars = extract_css_blocks(css_text)
    contrast_issues = check_theme_contrast(light_vars, dark_vars)
    if not light_vars and not dark_vars:
        errors.append('theme.css has no :root or [data-theme="dark"] custom properties')
    else:
        errors.extend(validate_theme_tokens(light_vars))
    errors.extend(contrast_issues)
    board_loc = re.sub(r'[\r\n\t]+', ' ', str(getattr(args, 'board_location', '') or '')).strip()[:400]
    if board_loc:
        lower_loc = board_loc.lower()
        if lower_loc.startswith(('http://', 'javascript:', 'data:')) or '<script' in lower_loc or '</style' in lower_loc:
            errors.append('board-location only allows https:// links or non-URL project/file IDs')
    if errors:
        for err in errors:
            print(f'[ui-taste] {err}', file=sys.stderr)
        return 1

    pack_dir = store / 'packs' / args.id
    pack_dir.mkdir(parents=True, exist_ok=True)
    (pack_dir / 'DESIGN.md').write_text(design_text, encoding='utf-8')
    (pack_dir / 'theme.css').write_text(css_text, encoding='utf-8')
    (pack_dir / 'specimen.html').write_text(specimen_text, encoding='utf-8')
    for fname, text in art_texts.items():
        (pack_dir / fname).write_text(text, encoding='utf-8')

    manifest = {
        'id': args.id,
        'name': args.name or args.id,
        'mode': args.mode,
        'layout_archetype': args.archetype,
        'plain_summary': args.summary or f'Extracted {args.mode} dossier ({args.archetype}).',
        'copy_voice': args.voice or 'Direct and concrete domain prose.',
        'anti_slop': [],
        'tags': {
            'category': parse_csv_tags(args.category),
            'surface': parse_csv_tags(args.surface),
            'vibe': parse_csv_tags(args.vibe),
        },
        'not_for': parse_csv_tags(args.not_for),
        'source_ref': args.source_ref or '',
        'css_file': 'theme.css',
        'design_file': 'DESIGN.md',
        'specimen_file': 'specimen.html',
        'saved_at': datetime.date.today().isoformat(),
    }
    if 'art.svg' in art_texts:
        manifest['art_file'] = 'art.svg'
    if 'art-dark.svg' in art_texts:
        manifest['art_dark_file'] = 'art-dark.svg'
    if getattr(args, 'rationale', ''):
        manifest['color_rationale'] = re.sub(r'[\r\n\t]+', ' ', args.rationale).strip()[:300]
    if getattr(args, 'anti_slop', ''):
        manifest['anti_slop'] = parse_csv_tags([args.anti_slop])
    if board_loc:
        board_tool = re.sub(r'[\r\n\t]+', ' ', str(getattr(args, 'board_tool', '') or 'design-board')).strip()[:40] or 'design-board'
        board_tool_name = re.sub(r'[\r\n\t]+', ' ', str(getattr(args, 'board_tool_name', '') or '')).strip()[:80] or board_tool
        board_vis = getattr(args, 'board_visibility', 'private')
        if board_vis not in ('private', 'workspace', 'public'):
            board_vis = 'private'
        board_ref = {
            'tool_id': board_tool,
            'tool_name': board_tool_name,
            'location': board_loc,
            'visibility': board_vis,
        }
        board_node = re.sub(r'[\r\n\t]+', ' ', str(getattr(args, 'board_node_id', '') or '')).strip()[:80]
        if board_node:
            board_ref['node_id'] = board_node
        manifest['design_library_ref'] = board_ref
    (pack_dir / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


def cmd_validate_dossier(args):
    pdir = Path(args.pack_dir).resolve()
    errors = []
    warnings = []
    pack_id = ''
    contrast_issues = []
    if not pdir.is_dir():
        errors.append(f'Dossier directory not found: {pdir}')
    else:
        mf = pdir / 'manifest.json'
        df = pdir / 'DESIGN.md'
        cf = pdir / 'theme.css'
        sf = pdir / 'specimen.html'
        if not mf.is_file():
            errors.append('Missing manifest.json')
        else:
            try:
                mdata = json.loads(mf.read_text(encoding='utf-8'))
                pack_id = str(mdata.get('id', ''))
                if not SLUG_RE.fullmatch(pack_id):
                    errors.append(f'Invalid pack id "{pack_id}" in manifest.json')
                art_rel = mdata.get('art_file') or ('art.svg' if (pdir / 'art.svg').is_file() else '')
                if not art_rel:
                    warnings.append('No art.svg cover: the Studio gallery card falls back to the specimen render')
                for key, rel in (('art_file', art_rel), ('art_dark_file', mdata.get('art_dark_file') or '')):
                    if not rel:
                        continue
                    apath = (pdir / str(rel)).resolve()
                    if pdir not in apath.parents or not apath.is_file():
                        errors.append(f'{key} "{rel}" not found inside the dossier')
                    else:
                        errors.extend(validate_art_svg(apath.read_text(encoding='utf-8'), str(rel)))
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f'Invalid manifest.json: {exc}')
        if not df.is_file():
            errors.append('Missing DESIGN.md')
        else:
            errors.extend(validate_design_md(df.read_text(encoding='utf-8')))
        if not cf.is_file():
            errors.append('Missing theme.css')
        else:
            css_text = cf.read_text(encoding='utf-8')
            if EXTERNAL_URL_RE.search(css_text):
                errors.append('theme.css contains external http/https URLs')
            if UNSAFE_CSS_RE.search(css_text):
                errors.append('theme.css contains </style> or <script> tags')
            lv, dv = extract_css_blocks(css_text)
            errors.extend(validate_theme_tokens(lv))
            contrast_issues = check_theme_contrast(lv, dv)
            errors.extend(contrast_issues)
        if not sf.is_file():
            errors.append('Missing specimen.html')
        else:
            errors.extend(validate_specimen_html(sf.read_text(encoding='utf-8')))

    result = {
        'valid': len(errors) == 0,
        'pack_id': pack_id,
        'contrast_issues': contrast_issues,
        'errors': errors,
        'warnings': warnings,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['valid'] else 1


def _matches_tags(pack, category='', surface='', vibe=''):
    tags = pack.get('tags') or {}
    checks = ((category, 'category'), (surface, 'surface'), (vibe, 'vibe'))
    return all(val in (tags.get(key) or []) for val, key in checks if val)


def cmd_list_packs(store, builtin_dir, category='', surface='', vibe=''):
    out = []
    bdir = Path(builtin_dir) if builtin_dir else default_builtin_dir()
    mf = bdir / 'manifest.json'
    if mf.is_file():
        data = json.loads(mf.read_text(encoding='utf-8'))
        for p in data.get('presets', []):
            item = dict(p)
            item['source'] = 'builtin'
            item.setdefault('has_design', False)
            item.setdefault('has_specimen', False)
            out.append(item)
    out.extend(list_personal_packs(store))
    filtered = [p for p in out if _matches_tags(p, category=category, surface=surface, vibe=vibe)]
    print(json.dumps({'packs': filtered}, ensure_ascii=False, indent=2))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description='Manage local MAUS UI taste profile and saved style packs')
    parser.add_argument('--store', default=None, help='Override taste directory (default: XDG config ui-taste)')
    sub = parser.add_subparsers(dest='cmd', required=True)

    sub.add_parser('show', help='Show current personal taste profile and saved packs')

    p_upd = sub.add_parser('update', help='Update personal UI taste traits')
    p_upd.add_argument('--default-mode', choices=('standard', 'creative'), default=None)
    p_upd.add_argument('--whitespace', choices=('airy', 'balanced', 'dense'), default=None)
    p_upd.add_argument('--studio-skin', choices=STUDIO_SKINS, default=None)
    p_upd.add_argument('--extraction-mode', choices=EXTRACTION_MODES, default=None)
    p_upd.add_argument('--companion-skill-mode', choices=COMPANION_SKILL_MODES, default=None)
    p_upd.add_argument('--voice', default=None)
    p_upd.add_argument('--like', action='append', default=[])
    p_upd.add_argument('--dislike', action='append', default=[])

    p_save = sub.add_parser('save-pack', help='Save a confirmed UI direction into personal packs')
    p_save.add_argument('--id', required=True, help='Slug identifier (a-z, 0-9, hyphen)')
    p_save.add_argument('--name', default='', help='Display name')
    p_save.add_argument('--pack', default=None, help='Optional 03-frontend-pack.md path')
    p_save.add_argument('--css', required=True, help='CSS token/theme file to copy')
    p_save.add_argument('--mode', choices=('standard', 'creative'), default='standard')
    p_save.add_argument('--archetype', default='single-column-ledger')

    p_ext = sub.add_parser('extract', help='Extract CSS theme tokens & contrast health from an existing project')
    p_ext.add_argument('--from-dir', required=True, help='Project directory containing .css/.html files')
    p_ext.add_argument('--id', required=True, help='Target slug identifier')
    p_ext.add_argument('--name', default='', help='Display name')
    p_ext.add_argument('--mode', choices=('standard', 'creative'), default='standard')
    p_ext.add_argument('--archetype', default='single-column-ledger')
    p_ext.add_argument('--save', action='store_true', help='Persist extracted pack into personal store')

    p_exp = sub.add_parser('export-bundle', help='Export a personal pack as a portable single-file JSON bundle')
    p_exp.add_argument('--id', required=True)
    p_exp.add_argument('--out', required=True)

    p_imp = sub.add_parser('import-bundle', help='Import a portable JSON style-pack bundle safely')
    p_imp.add_argument('--file', required=True)

    p_dos = sub.add_parser('save-dossier', help='Save a validated 4-piece style dossier into personal packs')
    p_dos.add_argument('--id', required=True)
    p_dos.add_argument('--name', default='')
    p_dos.add_argument('--mode', choices=('standard', 'creative'), default='standard')
    p_dos.add_argument('--archetype', default='compact-workbench')
    p_dos.add_argument('--summary', default='')
    p_dos.add_argument('--voice', default='')
    p_dos.add_argument('--source-ref', default='')
    p_dos.add_argument('--category', action='append', default=[])
    p_dos.add_argument('--surface', action='append', default=[])
    p_dos.add_argument('--vibe', action='append', default=[])
    p_dos.add_argument('--not-for', action='append', default=[])
    p_dos.add_argument('--design', required=True, help='Path to DESIGN.md')
    p_dos.add_argument('--css', required=True, help='Path to theme.css')
    p_dos.add_argument('--specimen', required=True, help='Path to specimen.html')
    p_dos.add_argument('--art', default=None, help='Path to art.svg (square abstract cover for the Studio gallery)')
    p_dos.add_argument('--art-dark', dest='art_dark', default=None, help='Optional dark-theme art.svg')
    p_dos.add_argument('--rationale', default='', help='color_rationale: why this palette fits the category')
    p_dos.add_argument('--anti-slop', dest='anti_slop', default='', help='Comma-separated patterns this style refuses')
    p_dos.add_argument('--board-tool', default='')
    p_dos.add_argument('--board-tool-name', default='')
    p_dos.add_argument('--board-location', default='')
    p_dos.add_argument('--board-node-id', default='')
    p_dos.add_argument('--board-visibility', choices=('private', 'workspace', 'public'), default='private')

    p_vd = sub.add_parser('validate-dossier', help='Validate an extracted 4-piece style dossier directory')
    p_vd.add_argument('pack_dir', help='Path to dossier directory')

    p_list = sub.add_parser('list-packs', help='List built-in and personal style packs')
    p_list.add_argument('--builtin-dir', default=None, help='Override built-in ui-presets directory')
    p_list.add_argument('--category', default='', help='Filter packs by category tag')
    p_list.add_argument('--surface', default='', help='Filter packs by surface tag')
    p_list.add_argument('--vibe', default='', help='Filter packs by vibe tag')

    args = parser.parse_args(argv)
    store = Path(args.store) if args.store else default_store_dir()

    if args.cmd == 'show':
        return cmd_show(store)
    if args.cmd == 'update':
        return cmd_update(store, args)
    if args.cmd == 'save-pack':
        return cmd_save_pack(store, args)
    if args.cmd == 'extract':
        return cmd_extract(store, args)
    if args.cmd == 'export-bundle':
        return cmd_export_bundle(store, args)
    if args.cmd == 'import-bundle':
        return cmd_import_bundle(store, args)
    if args.cmd == 'save-dossier':
        return cmd_save_dossier(store, args)
    if args.cmd == 'validate-dossier':
        return cmd_validate_dossier(args)
    if args.cmd == 'list-packs':
        return cmd_list_packs(store, args.builtin_dir, category=args.category, surface=args.surface, vibe=args.vibe)
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
