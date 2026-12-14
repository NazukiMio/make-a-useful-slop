#!/usr/bin/env python3
"""Zero-dependency static UI guardrail scanner for MAUS module `ui`."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

UI_EXTS = {'.html', '.htm', '.css', '.scss', '.less', '.jsx', '.tsx', '.vue', '.svelte', '.astro'}
STYLE_EXTS = {'.css', '.scss', '.less'}
MARKUP_EXTS = {'.html', '.htm', '.jsx', '.tsx', '.vue', '.svelte', '.astro'}
TOKEN_NAME_HINTS = ('token', 'theme', 'preset', 'variable')
SKIP_DIRS = {'node_modules', 'artifacts', 'dist', 'build', '.git'}

CUSTOM_PROP_RE = re.compile(r'^\s*--[A-Za-z0-9_-]+\s*:')
INLINE_PROP_RE = re.compile(r'--[A-Za-z0-9_-]+\s*:[^;}"\']+')
BLOCK_EXEMPT_OPEN_RE = re.compile(r'(?:^|<style[^>]*>)\s*(?::root|\[data-theme\s*=|@theme)\b[^{]*\{', re.IGNORECASE)
SVG_LINE_RE = re.compile(r'(?:<svg\b|<path\b|<circle\b|<rect\b|<polygon\b|<polyline\b|<line\b|\bfill=|\bstroke=|\bstop-color=)', re.IGNORECASE)
NEUTRAL_RGBA_RE = re.compile(r'rgba\(\s*(?:0|255)\s*,\s*(?:0|255)\s*,\s*(?:0|255)\s*,\s*[0-9.]+\s*\)', re.IGNORECASE)
RAW_HEX_RE = re.compile(r'(?:[:(,]\s*|style=["\'][^"\']*)(#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})\b)')
URL_FRAG_RE = re.compile(r'url\s*\([^)]*\)', re.IGNORECASE)
CSS_COMMENT_RE = re.compile(r'/\*.*?\*/', re.DOTALL)
RAW_FUNC_COLOR_RE = re.compile(r'\b(?:rgba?|hsla?|oklch)\s*\([^)]+\)', re.IGNORECASE)
TW_ARBITRARY_RE = re.compile(
    r'\b(?:bg|text|border|ring|fill|stroke|from|via|to|w|h|min-w|max-w|p|px|py|pt|pb|pl|pr|m|mx|my|gap|rounded|shadow)-\[[^\]]+\]'
)
VIEWPORT_NO_ZOOM_RE = re.compile(r'<meta[^>]*name=["\']viewport["\'][^>]*content=["\'][^"\']*(?:user-scalable\s*=\s*no|maximum-scale\s*=\s*1(?:\.0+)?(?:\D|$))', re.IGNORECASE)
MOTION_DECL_RE = re.compile(r'(?:@keyframes\b|\b(?:transition|animation)\s*:\s*(?!none\b))', re.IGNORECASE)

THEME_BLOCK_RE = re.compile(r'(:root|\[data-theme\s*=\s*["\']?dark["\']?\])\s*\{([^}]*)\}', re.IGNORECASE | re.DOTALL)
HEX_VAR_RE = re.compile(r'(--ui-[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?)\b')
HTML_TAG_RE = re.compile(r'<html\b([^>]*)>', re.IGNORECASE | re.DOTALL)
TITLE_TAG_RE = re.compile(r'<title\b[^>]*>(.*?)</title>', re.IGNORECASE | re.DOTALL)
FONT_FAMILY_RE = re.compile(r'\bfont-family\s*:\s*([^;}{]+)', re.IGNORECASE)

CONTRAST_PAIRS = (
    ('--ui-text', '--ui-bg', 4.5),
    ('--ui-text', '--ui-surface', 4.5),
    ('--ui-accent-contrast', '--ui-accent', 4.5),
    ('--ui-text-muted', '--ui-bg', 3.0),
)

REQUIRED_PACK_SECTIONS = (
    ('Aesthetic Dials', re.compile(r'^#{1,6}\s+.*\baesthetic\s+dials\b', re.IGNORECASE)),
    ('Preset / Reference Anchor', re.compile(r'^#{1,6}\s+.*\b(preset|reference)\b', re.IGNORECASE)),
    ('Token Boundaries', re.compile(r'^#{1,6}\s+.*\btoken\s+boundaries\b', re.IGNORECASE)),
    ('Anti-Slop List', re.compile(r'^#{1,6}\s+.*\banti-slop\b', re.IGNORECASE)),
    ('Controlled Tension', re.compile(r'^#{1,6}\s+.*\bcontrolled\s+tension\b', re.IGNORECASE)),
)


def parse_hex_rgb(hex_str):
    h = hex_str.lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def relative_luminance(rgb):
    def chan(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (chan(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(hex1, hex2):
    l1 = relative_luminance(parse_hex_rgb(hex1))
    l2 = relative_luminance(parse_hex_rgb(hex2))
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def check_token_contrast(text, rel_path, rules):
    findings = []
    for m in THEME_BLOCK_RE.finditer(text):
        selector = m.group(1).lower()
        theme = 'dark' if 'dark' in selector else 'light'
        block_line = text[:m.start()].count('\n') + 1
        vars_map = dict(HEX_VAR_RE.findall(m.group(2)))
        for fg_var, bg_var, min_ratio in CONTRAST_PAIRS:
            if fg_var in vars_map and bg_var in vars_map:
                ratio = contrast_ratio(vars_map[fg_var], vars_map[bg_var])
                if ratio < min_ratio:
                    msg = f'{theme} theme {fg_var} ({vars_map[fg_var]}) vs {bg_var} ({vars_map[bg_var]}) contrast {ratio:.2f}:1 < {min_ratio:.1f}:1'
                    if not is_suppressed(rel_path, block_line, msg, rules):
                        findings.append({'file': rel_path, 'line': block_line, 'rule': 'token-contrast', 'message': msg})
    return findings


def is_skipped_path(rel_posix, explicit_target):
    parts = Path(rel_posix).parts
    if any(p in SKIP_DIRS for p in parts):
        return True
    name = Path(rel_posix).name.lower()
    if name.endswith('.min.css') or name.endswith('.min.js'):
        return True
    if not explicit_target:
        if rel_posix.startswith('templates/ui-presets/') or rel_posix.startswith('lab/'):
            return True
        if '/templates/ui-presets/' in rel_posix or '/lab/' in rel_posix:
            return True
    return False


def load_suppressions(root):
    rules = []
    for rel in ('.maus', '.guardrails'):
        sup_file = root / rel / 'approved-suppressions.txt'
        if not sup_file.is_file() or sup_file.is_symlink():
            continue
        for raw in sup_file.read_text(encoding='utf-8', errors='replace').splitlines():
            line = raw.strip()
            if not line or line.startswith('#'):
                continue
            rules.append(line)
    return rules


def is_suppressed(rel_path, lineno, line_text, rules):
    if not rules:
        return False
    loc = f'{rel_path}:{lineno}'
    for r in rules:
        if r == rel_path or r == loc or r in line_text:
            return True
    return False


def staged_ui_files(root):
    res = subprocess.run(
        ['git', '-c', 'core.quotePath=false', 'diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z'],
        cwd=root, capture_output=True, check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.decode('utf-8', errors='replace') or 'git diff --cached failed')
    out = []
    for raw in res.stdout.split(b'\x00'):
        if not raw:
            continue
        rel = raw.decode('utf-8', errors='replace')
        p = Path(rel)
        if p.suffix.lower() in UI_EXTS and not is_skipped_path(p.as_posix(), False):
            if (root / p).is_file():
                out.append(p.as_posix())
    return out


def walk_ui_files(scan_dir, root, explicit_target):
    out = []
    for p in sorted(scan_dir.rglob('*')):
        if not p.is_file():
            continue
        if p.suffix.lower() not in UI_EXTS:
            continue
        rel = p.relative_to(root).as_posix()
        if is_skipped_path(rel, explicit_target):
            continue
        out.append(rel)
    if not out:
        return out
    ignored = git_ignored(root, out)
    return [rel for rel in out if rel not in ignored]


def git_generated(root, rels):
    """Files marked linguist-generated in .gitattributes: build output whose source is checked instead."""
    if not rels:
        return set()
    res = subprocess.run(
        ['git', '-c', 'core.quotePath=false', 'check-attr', '-z', '--stdin', 'linguist-generated'],
        cwd=root, input='\x00'.join(rels).encode('utf-8') + b'\x00', capture_output=True, check=False,
    )
    if res.returncode != 0:
        return set()
    parts = res.stdout.decode('utf-8', errors='replace').split('\x00')
    out = set()
    for i in range(0, len(parts) - 2, 3):
        if parts[i + 2] in ('set', 'true'):
            out.add(parts[i])
    return out


def drop_generated(root, rels):
    generated = git_generated(root, rels)
    for rel in sorted(generated):
        print(f'[ui-check] Note: skipped {rel} (linguist-generated in .gitattributes; its source is checked instead).',
              file=sys.stderr)
    return [rel for rel in rels if rel not in generated]


def git_ignored(root, rels):
    res = subprocess.run(
        ['git', '-c', 'core.quotePath=false', 'check-ignore', '-z', '--stdin'],
        cwd=root, input='\x00'.join(rels).encode('utf-8') + b'\x00', capture_output=True, check=False,
    )
    if res.returncode not in (0, 1):
        return set()
    return {raw.decode('utf-8', errors='replace') for raw in res.stdout.split(b'\x00') if raw}


def validate_pack(pack_path, rel_label):
    findings = []
    content = pack_path.read_text(encoding='utf-8', errors='replace')
    lines = content.splitlines()
    if not content.strip():
        findings.append({'file': rel_label, 'line': 1, 'rule': 'pack-contract', 'message': '03-frontend-pack.md is empty'})
        return findings
    if len(lines) > 60:
        findings.append({'file': rel_label, 'line': 60, 'rule': 'pack-contract', 'message': f'Line count {len(lines)} exceeds limit 60'})
    for label, pattern in REQUIRED_PACK_SECTIONS:
        if not any(pattern.search(ln) for ln in lines):
            findings.append({'file': rel_label, 'line': 1, 'rule': 'pack-contract', 'message': f'Missing required section matching "{label}"'})
    return findings


def iter_open_tags(text, tag_name):
    """Yield (start_idx, end_idx, attrs_text) for <tag ...> respecting quotes and balanced {braces}."""
    pattern = re.compile(rf'<{tag_name}\b', re.IGNORECASE)
    n = len(text)
    pos = 0
    while True:
        m = pattern.search(text, pos)
        if not m:
            break
        i = m.end()
        quote = None
        brace_depth = 0
        while i < n:
            ch = text[i]
            if quote:
                if ch == '\\' and i + 1 < n:
                    i += 2
                    continue
                if ch == quote:
                    quote = None
            else:
                if ch in ('"', "'", '`'):
                    quote = ch
                elif ch == '{':
                    brace_depth += 1
                elif ch == '}' and brace_depth > 0:
                    brace_depth -= 1
                elif ch == '>' and brace_depth == 0:
                    yield m.start(), i + 1, text[m.end():i]
                    pos = i + 1
                    break
            i += 1
        else:
            break


def check_markup_a11y(text, ext, rel_path, rules):
    findings = []
    if ext in {'.html', '.htm'}:
        html_match = HTML_TAG_RE.search(text)
        if html_match:
            ln = text[:html_match.start()].count('\n') + 1
            if not re.search(r'\blang\s*=', html_match.group(1), re.IGNORECASE):
                if not is_suppressed(rel_path, ln, html_match.group(0), rules):
                    findings.append({'file': rel_path, 'line': ln, 'rule': 'a11y-doc-meta', 'message': 'HTML document missing lang attribute on <html>'})
            title_m = TITLE_TAG_RE.search(text)
            if not title_m or not title_m.group(1).strip():
                if not is_suppressed(rel_path, ln, '<title>', rules):
                    findings.append({'file': rel_path, 'line': ln, 'rule': 'a11y-doc-meta', 'message': 'HTML document missing non-empty <title>'})

    for start, end, attrs in iter_open_tags(text, 'img'):
        if not re.search(r'\balt\s*=', attrs, re.IGNORECASE):
            ln = text[:start].count('\n') + 1
            if not is_suppressed(rel_path, ln, text[start:end], rules):
                findings.append({'file': rel_path, 'line': ln, 'rule': 'a11y-img-alt', 'message': '<img> element missing alt attribute'})

    close_btn_re = re.compile(r'</button\s*>', re.IGNORECASE)
    for start, end, attrs in iter_open_tags(text, 'button'):
        if attrs.rstrip().endswith('/'):
            continue
        cm = close_btn_re.search(text, end)
        if not cm:
            continue
        inner = text[end:cm.start()]
        if re.search(r'\b(?:aria-label|aria-labelledby|title)\s*=', attrs, re.IGNORECASE):
            continue
        if '{' in inner:
            continue
        plain = re.sub(r'<svg\b.*?</svg>', '', inner, flags=re.IGNORECASE | re.DOTALL)
        plain = re.sub(r'<[^>]+>', '', plain)
        plain = re.sub(r'&[A-Za-z0-9#]+;', '', plain).strip()
        if not plain or (len(plain) == 1 and not plain.isalnum()):
            ln = text[:start].count('\n') + 1
            if not is_suppressed(rel_path, ln, text[start:cm.end()], rules):
                findings.append({'file': rel_path, 'line': ln, 'rule': 'a11y-icon-button', 'message': 'Icon/symbol-only <button> missing aria-label or title'})
    return findings


def scan_file(root, rel_path, rules):
    path = root / rel_path
    text = path.read_text(encoding='utf-8', errors='replace')
    lines = text.splitlines()
    ext = path.suffix.lower()
    stem = path.stem.lower()
    token_file = any(hint in stem for hint in TOKEN_NAME_HINTS)
    findings = []

    if ext in MARKUP_EXTS:
        for idx, line in enumerate(lines, 1):
            if VIEWPORT_NO_ZOOM_RE.search(line) and not is_suppressed(rel_path, idx, line, rules):
                findings.append({
                    'file': rel_path, 'line': idx, 'rule': 'no-zoom-disable',
                    'message': 'Viewport meta disables user zoom (user-scalable=no or maximum-scale=1)',
                })
        findings.extend(check_markup_a11y(text, ext, rel_path, rules))

    has_style_block = ext in STYLE_EXTS or '<style' in text.lower()
    if has_style_block:
        findings.extend(check_token_contrast(text, rel_path, rules))
        no_comments = CSS_COMMENT_RE.sub('', text)
        if MOTION_DECL_RE.search(no_comments) and 'prefers-reduced-motion' not in no_comments:
            if not is_suppressed(rel_path, 1, text, rules):
                findings.append({
                    'file': rel_path, 'line': 1, 'rule': 'reduced-motion',
                    'message': 'Transitions/animations found without @media (prefers-reduced-motion: reduce) fallback',
                })

    if token_file:
        return findings

    in_exempt_block = False
    exempt_depth = 0
    in_script = False
    in_comment = False
    font_families = set()

    for idx, line in enumerate(lines, 1):
        stripped = line.strip()

        if ext in {'.html', '.htm'}:
            lower = line.lower()
            if '<script' in lower and '</script>' not in lower:
                in_script = True
                continue
            if in_script:
                if '</script>' in lower:
                    in_script = False
                if TW_ARBITRARY_RE.search(line) and not is_suppressed(rel_path, idx, line, rules):
                    findings.append({
                        'file': rel_path, 'line': idx, 'rule': 'raw-color',
                        'message': 'Tailwind arbitrary bracket value bypasses token scale',
                    })
                continue

        if '/*' in stripped and '*/' not in stripped:
            in_comment = True
            continue
        if in_comment:
            if '*/' in stripped:
                in_comment = False
            continue
        if stripped.startswith('//') or stripped.startswith('<!--') or (stripped.startswith('/*') and stripped.endswith('*/')):
            continue

        m_open = BLOCK_EXEMPT_OPEN_RE.search(line)
        if m_open:
            tail = line[m_open.start():]
            depth_delta = tail.count('{') - tail.count('}')
            if depth_delta > 0:
                in_exempt_block = True
                exempt_depth = depth_delta
                continue
            line = INLINE_PROP_RE.sub('', line)
        elif in_exempt_block:
            exempt_depth += line.count('{') - line.count('}')
            if exempt_depth <= 0:
                in_exempt_block = False
                exempt_depth = 0
            continue

        if TW_ARBITRARY_RE.search(line) and not is_suppressed(rel_path, idx, line, rules):
            findings.append({
                'file': rel_path, 'line': idx, 'rule': 'raw-color',
                'message': 'Tailwind arbitrary bracket value bypasses token scale',
            })
            continue

        if CUSTOM_PROP_RE.search(line) or SVG_LINE_RE.search(line):
            continue

        if is_suppressed(rel_path, idx, line, rules):
            continue

        for ff_match in FONT_FAMILY_RE.finditer(line):
            val = ff_match.group(1).strip().rstrip(';').lower()
            if val and 'var(' not in val and val not in {'inherit', 'initial', 'unset'}:
                font_families.add(val)

        check_line = URL_FRAG_RE.sub('', INLINE_PROP_RE.sub('', line))
        seen = set()
        for hex_match in RAW_HEX_RE.finditer(check_line):
            value = hex_match.group(1)
            if value not in seen:
                seen.add(value)
                findings.append({
                    'file': rel_path, 'line': idx, 'rule': 'raw-color',
                    'message': f'Hardcoded hex color {value} outside token definitions (use var(--...))',
                })

        cleaned = NEUTRAL_RGBA_RE.sub('', RAW_HEX_RE.sub('', check_line))
        for func_match in RAW_FUNC_COLOR_RE.finditer(cleaned):
            value = func_match.group(0)
            if value not in seen:
                seen.add(value)
                findings.append({
                    'file': rel_path, 'line': idx, 'rule': 'raw-color',
                    'message': f'Hardcoded color function {value} outside token definitions (use var(--...))',
                })

    if len(font_families) > 2:
        findings.append({
            'file': rel_path, 'line': 1, 'rule': 'font-family-cap',
            'message': f'Found {len(font_families)} distinct hardcoded font-family declarations (cap <= 2; use var(--ui-font-*))',
        })

    return findings


def main(argv=None):
    parser = argparse.ArgumentParser(description='Static UI drift & accessibility guardrail check')
    parser.add_argument('--staged', action='store_true', help='Scan staged frontend files only')
    parser.add_argument('--root', default='.', help='Repository root')
    parser.add_argument('--target', default=None, help='Explicit target subdirectory to scan')
    parser.add_argument('--pack', default=None, help='Explicit 03-frontend-pack.md path')
    parser.add_argument('--json', default=None, help='Write structured ui-verify JSON output')
    parser.add_argument('--runtime-status', default='not_run', help='Runtime browser check status for JSON report')
    parser.add_argument('--runtime-exit', type=int, default=0, help='Runtime exit code for JSON report')
    parser.add_argument('--runtime-notes', default='', help='Runtime notes for JSON report')
    parser.add_argument('--preserve-runtime', action='store_true', help='Preserve existing runtime fields/screenshots in --json file')
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    explicit_target = bool(args.target)
    scan_root = (root / args.target).resolve() if args.target else root
    if args.staged:
        files = staged_ui_files(root)
    else:
        files = walk_ui_files(scan_root, root, explicit_target)
    files = drop_generated(root, files)

    rules = load_suppressions(root)
    findings = []
    for rel in files:
        findings.extend(scan_file(root, rel, rules))

    pack_candidates = []
    if args.pack:
        pack_candidates.append(Path(args.pack) if Path(args.pack).is_absolute() else (root / args.pack))
    elif explicit_target:
        pack_candidates.extend([scan_root / '03-frontend-pack.md', scan_root / 'docs' / 'spec' / '03-frontend-pack.md'])
    else:
        pack_candidates.append(root / 'docs' / 'spec' / '03-frontend-pack.md')

    for p in pack_candidates:
        if p.is_file():
            try:
                rel_label = p.relative_to(root).as_posix()
            except ValueError:
                rel_label = str(p)
            findings.extend(validate_pack(p, rel_label))
            break

    static_pass = len(findings) == 0
    if args.json:
        out_path = Path(args.json) if Path(args.json).is_absolute() else (root / args.json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        existing = {}
        if args.preserve_runtime and out_path.is_file():
            try:
                existing = json.loads(out_path.read_text(encoding='utf-8'))
            except (OSError, json.JSONDecodeError):
                existing = {}
        rt_status = existing.get('runtime_status', args.runtime_status) if args.preserve_runtime else args.runtime_status
        rt_exit = existing.get('runtime_exit', args.runtime_exit) if args.preserve_runtime else args.runtime_exit
        rt_notes = existing.get('runtime_notes', args.runtime_notes) if args.preserve_runtime else args.runtime_notes
        if args.preserve_runtime and args.runtime_exit != 0:
            if rt_exit == 0:
                rt_exit = args.runtime_exit
            if rt_status == 'passed':
                rt_status = args.runtime_status
        payload = {
            'schema': 'ui-verify-1',
            'files_scanned': len(files),
            'static_pass': static_pass,
            'static_findings': findings,
            'runtime_status': rt_status,
            'runtime_exit': rt_exit,
            'runtime_notes': rt_notes,
        }
        if 'screenshots' in existing:
            payload['screenshots'] = existing['screenshots']
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    if findings:
        for f in findings:
            print(f"[ui-check] {f['file']}:{f['line']}: [{f['rule']}] {f['message']}", file=sys.stderr)
        print(
            '[ui-check] Fix hardcoded styles/a11y rules per procedures/frontend-craft.md, '
            'mark single-file build outputs with linguist-generated=true in .gitattributes (ask human first), '
            'or register unavoidable exceptions in .maus/approved-suppressions.txt.',
            file=sys.stderr,
        )
        return 1

    return 0


if __name__ == '__main__':
    raise SystemExit(main())
