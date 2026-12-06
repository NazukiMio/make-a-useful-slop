#!/usr/bin/env python3
"""Zero-token offline HTML audit board assembler for MAUS module `ui`."""

import argparse
import base64
import html
import json
from pathlib import Path

IMAGE_MIME = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
}


def esc(value):
    return html.escape(str(value), quote=True)


def encode_screenshots(shots_dir):
    """Read and base64-encode viewport screenshots from a directory."""
    if not shots_dir:
        return []
    root = Path(shots_dir)
    if not root.is_dir():
        return []
    encoded = []
    for p in sorted(root.iterdir()):
        if not p.is_file():
            continue
        mime = IMAGE_MIME.get(p.suffix.lower())
        if not mime:
            continue
        raw = p.read_bytes()
        b64 = base64.b64encode(raw).decode('ascii')
        encoded.append({
            'name': p.name,
            'data_uri': f'data:{mime};base64,{b64}',
        })
    return encoded


def build_audit_html(pack_text, verify_data, screenshots, notes, copy_audit=None, novice_audit=None):
    pack_block = esc(pack_text.strip() if pack_text else 'No 03-frontend-pack.md provided.')

    if verify_data:
        static_ok = verify_data.get('static_pass')
        rt_status = verify_data.get('runtime_status', 'unknown')
        scanned = verify_data.get('files_scanned', 0)
        findings = verify_data.get('static_findings', [])
        cold_start = verify_data.get('cold_start_checked')
        host_constraints = verify_data.get('host_constraints')
        findings_html = ''.join(
            f'<li><code>{esc(f.get("file", ""))}:{esc(f.get("line", ""))}</code> — {esc(f.get("message", ""))}</li>'
            for f in findings
        ) or '<li>No static UI findings.</li>'
        extra_cells = ''
        if cold_start is not None:
            extra_cells += f'<div><strong>Cold-start checked:</strong> {esc("YES" if cold_start else "NO")}</div>'
        if host_constraints:
            constraints_val = ', '.join(str(x) for x in host_constraints) if isinstance(host_constraints, list) else str(host_constraints)
            extra_cells += f'<div><strong>Host constraints:</strong> {esc(constraints_val)}</div>'
        verify_html = (
            f'<div class="status-grid">'
            f'<div><strong>Files scanned:</strong> {esc(scanned)}</div>'
            f'<div><strong>Static check:</strong> {"PASS" if static_ok else "FAIL"}</div>'
            f'<div><strong>Runtime check:</strong> {esc(rt_status)}</div>'
            f'{extra_cells}'
            f'</div>'
            f'<ul class="finding-list">{findings_html}</ul>'
        )
    else:
        verify_html = '<p class="muted">No ui-verify.json provided.</p>'

    if notes:
        notes_html = ''.join(
            f'<li class="note-item note-{esc(n.get("severity", "style"))}">'
            f'<span class="badge">{esc(n.get("severity", "style").upper())}</span> '
            f'<strong>{esc(n.get("title", ""))}</strong>: {esc(n.get("detail", ""))}'
            f'</li>'
            for n in notes
        )
    else:
        notes_html = '<li class="muted">No review notes attached.</li>'

    if screenshots:
        shots_html = ''.join(
            f'<figure class="shot-card">'
            f'<figcaption>{esc(s["name"])}</figcaption>'
            f'<img src="{s["data_uri"]}" alt="{esc(s["name"])}">'
            f'</figure>'
            for s in screenshots
        )
    else:
        shots_html = '<p class="muted">No screenshots attached.</p>'

    if copy_audit:
        copy_rows = ''.join(
            f'<tr>'
            f'<td><code>{esc(c.get("location", ""))}</code></td>'
            f'<td><del>{esc(c.get("original", ""))}</del></td>'
            f'<td><strong>{esc(c.get("suggested", ""))}</strong></td>'
            f'<td>{esc(c.get("reason", ""))}</td>'
            f'</tr>'
            for c in copy_audit
        )
        copy_html = (
            '<table class="copy-table"><thead><tr>'
            '<th>Where</th><th>Current UI Copy</th><th>Plain Rewrite</th><th>Why</th>'
            f'</tr></thead><tbody>{copy_rows}</tbody></table>'
        )
    else:
        copy_html = '<p class="muted">No copy audit entries attached.</p>'

    if novice_audit:
        novice_rows = ''.join(
            f'<tr>'
            f'<td><code>{esc(item.get("surface", ""))}</code></td>'
            f'<td>{esc(item.get("task", ""))}</td>'
            f'<td>{esc(item.get("expected", ""))}</td>'
            f'<td>{esc(item.get("actual", ""))}</td>'
            f'<td><span class="badge">{esc(str(item.get("severity", "friction")).upper())}</span></td>'
            f'</tr>'
            for item in novice_audit
            if isinstance(item, dict)
        )
        novice_html = (
            '<table class="copy-table"><thead><tr>'
            '<th>Surface</th><th>Task</th><th>Expected</th><th>Actual</th><th>Severity</th>'
            f'</tr></thead><tbody>{novice_rows}</tbody></table>'
        ) if novice_rows else '<p class="muted">No novice walkthrough blockers attached.</p>'
    else:
        novice_html = '<p class="muted">No novice walkthrough blockers attached.</p>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>UI Audit Board</title>
<style>
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  padding: 24px;
  background: #f5f4f0;
  color: #18181b;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif;
  line-height: 1.5;
}}
.header {{
  max-width: 1400px;
  margin: 0 auto 18px;
  padding-bottom: 12px;
  border-bottom: 1px solid #d4d4d8;
}}
.header h1 {{ margin: 0 0 4px; font-size: 20px; }}
.header p {{ margin: 0; color: #52525b; font-size: 13px; }}
.layout {{
  max-width: 1400px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: minmax(320px, 420px) 1fr;
  gap: 18px;
}}
@media (max-width: 900px) {{
  .layout {{ grid-template-columns: 1fr; }}
}}
.panel {{
  background: #ffffff;
  border: 1px solid #d4d4d8;
  border-radius: 8px;
  padding: 16px;
}}
.panel h2 {{ margin: 0 0 10px; font-size: 15px; }}
.pack-pre {{
  margin: 0;
  padding: 12px;
  background: #f8f7f4;
  border: 1px solid #e4e4e7;
  border-radius: 6px;
  font-size: 12px;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}}
.status-grid {{
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 13px;
  margin-bottom: 8px;
}}
.finding-list, .note-list {{ margin: 8px 0 0; padding-left: 18px; font-size: 13px; }}
.note-item {{ margin-bottom: 8px; }}
.badge {{
  display: inline-block;
  padding: 1px 6px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 700;
  background: #e4e4e7;
}}
.note-ux .badge {{ background: #fee2e2; color: #991b1b; }}
.note-style .badge {{ background: #fef3c7; color: #92400e; }}
.shots-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 14px;
  margin-top: 12px;
}}
.shot-card {{
  margin: 0;
  border: 1px solid #d4d4d8;
  border-radius: 6px;
  padding: 8px;
  background: #fafafa;
}}
.shot-card figcaption {{ font-size: 12px; font-weight: 600; margin-bottom: 6px; }}
.shot-card img {{ display: block; width: 100%; height: auto; border-radius: 4px; }}
.copy-table {{
  width: 100%;
  border-collapse: collapse;
  margin-top: 10px;
  font-size: 12px;
}}
.copy-table th, .copy-table td {{
  border: 1px solid #e4e4e7;
  padding: 6px 8px;
  text-align: left;
  vertical-align: top;
}}
.copy-table th {{ background: #f8f7f4; }}
.copy-table del {{ color: #991b1b; }}
.muted {{ color: #71717a; font-size: 13px; }}
.decision-bar {{
  max-width: 1400px;
  margin: 18px auto 0;
  background: #ffffff;
  border: 1px solid #d4d4d8;
  border-radius: 8px;
  padding: 14px 16px;
  font-size: 13px;
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
}}
</style>
</head>
<body>
<header class="header">
  <h1>UI Audit Board</h1>
  <p>Offline side-by-side comparison of your agreed design contract, verification checks, and captured screenshots.</p>
</header>
<main class="layout">
  <section class="panel">
    <h2>1. Design Contract &amp; Gate Status</h2>
    {verify_html}
    <h2 style="margin-top:16px;">Agreed Pack</h2>
    <pre class="pack-pre">{pack_block}</pre>
  </section>
  <section class="panel">
    <h2>2. Review Notes, Copy Audit &amp; Viewport Captures</h2>
    <ul class="note-list">{notes_html}</ul>
    <h2 style="margin-top:16px;">Interface Copy Audit (De-AI)</h2>
    {copy_html}
    <h2 style="margin-top:16px;">Unscripted Novice Walkthrough</h2>
    {novice_html}
    <div class="shots-grid">{shots_html}</div>
  </section>
</main>
<footer class="decision-bar">
  <span><strong>[A]</strong> Keep current UI</span>
  <span><strong>[B]</strong> Fix noted style drift</span>
  <span><strong>[C]</strong> Re-run frontend style discovery</span>
</footer>
</body>
</html>
"""


def main(argv=None):
    parser = argparse.ArgumentParser(description='Assemble offline audit-board.html from contract, checks, and screenshots')
    parser.add_argument('--pack', default=None, help='Path to 03-frontend-pack.md')
    parser.add_argument('--verify-json', default=None, help='Path to artifacts/ui-verify.json')
    parser.add_argument('--screenshots', default=None, help='Directory containing .png/.jpg/.webp screenshots')
    parser.add_argument('--notes', default=None, help='JSON file with [{"title", "severity", "detail"}] entries')
    parser.add_argument('--copy-audit', default=None, help='JSON file with [{"location", "original", "suggested", "reason"}] entries')
    parser.add_argument(
        '--novice-audit',
        default=None,
        help='JSON file with [{"surface", "task", "expected", "actual", "severity"}] entries',
    )
    parser.add_argument('--out', default='artifacts/audit-board.html', help='Output HTML path')
    args = parser.parse_args(argv)

    pack_text = ''
    if args.pack and Path(args.pack).is_file():
        pack_text = Path(args.pack).read_text(encoding='utf-8', errors='replace')

    verify_data = None
    if args.verify_json and Path(args.verify_json).is_file():
        verify_data = json.loads(Path(args.verify_json).read_text(encoding='utf-8'))

    notes = []
    if args.notes and Path(args.notes).is_file():
        raw_notes = json.loads(Path(args.notes).read_text(encoding='utf-8'))
        if isinstance(raw_notes, list):
            notes = raw_notes

    copy_audit = []
    if args.copy_audit and Path(args.copy_audit).is_file():
        raw_copy = json.loads(Path(args.copy_audit).read_text(encoding='utf-8'))
        if isinstance(raw_copy, list):
            copy_audit = raw_copy

    novice_audit = []
    if args.novice_audit and Path(args.novice_audit).is_file():
        try:
            raw_novice = json.loads(Path(args.novice_audit).read_text(encoding='utf-8'))
            if isinstance(raw_novice, list):
                novice_audit = [item for item in raw_novice if isinstance(item, dict)]
        except (OSError, json.JSONDecodeError):
            novice_audit = []

    screenshots = encode_screenshots(args.screenshots)
    out_html = build_audit_html(
        pack_text,
        verify_data,
        screenshots,
        notes,
        copy_audit=copy_audit,
        novice_audit=novice_audit,
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(out_html, encoding='utf-8')
    print(str(out_path))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
