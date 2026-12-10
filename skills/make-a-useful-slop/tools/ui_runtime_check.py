#!/usr/bin/env python3
"""Zero-dependency runtime UI screenshot & availability checker for MAUS module `ui`."""

import argparse
import functools
import http.server
import json
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

AUDIT_EXTS = {'.js', '.jsx', '.ts', '.tsx', '.html', '.htm', '.vue', '.svelte', '.astro'}
EXCUSE_COPY_RE = re.compile(
    r'(?:（[^）]{4,80}(?:只记|不代管|不复制|自动入|会自动|跨项目记住|写入 |切换对话后仍|同步记住)[^）]*）|'
    r'\([^)]{4,80}(?:stores? links? only|does not host|auto-added|persisted across|writes? to )[^)]*\))',
    re.IGNORECASE,
)
REDUNDANT_CARD_CTA_RE = re.compile(
    r'["\'\`](?:看图与详情|查看详情|点击查看详情|View Details?)["\'\`]',
    re.IGNORECASE,
)
SPECIMEN_RULE_LEAK_RE = re.compile(r'(?:校验出错时不清空|输入示例|已填内容示例)')


def audit_ui_copy_dir(audit_dir):
    root = Path(audit_dir).resolve()
    if not root.exists():
        return [{'file': str(root), 'line': 1, 'rule': 'audit-dir-missing', 'message': 'Audit directory not found'}]
    files = [root] if root.is_file() else sorted(p for p in root.rglob('*') if p.is_file() and p.suffix.lower() in AUDIT_EXTS)
    findings = []
    for path in files:
        rel = path.name if root.is_file() else path.relative_to(root).as_posix()
        lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
        for idx, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith('//') or stripped.startswith('/*'):
                continue
            m_excuse = EXCUSE_COPY_RE.search(line)
            if m_excuse:
                findings.append({
                    'file': rel,
                    'line': idx,
                    'rule': 'defensive-excuse-copy',
                    'message': f'Defensive parenthetical explanation in UI copy: {m_excuse.group(0)}',
                })
            m_cta = REDUNDANT_CARD_CTA_RE.search(line)
            if m_cta:
                findings.append({
                    'file': rel,
                    'line': idx,
                    'rule': 'redundant-card-cta',
                    'message': f'Redundant card detail button {m_cta.group(0)}; make thumbnail directly clickable',
                })
            m_leak = SPECIMEN_RULE_LEAK_RE.search(line)
            if m_leak:
                findings.append({
                    'file': rel,
                    'line': idx,
                    'rule': 'specimen-rule-leak',
                    'message': f'Engineering rule or placeholder text inside preview: {m_leak.group(0)}',
                })
    return findings

CHROME_CANDIDATES = (
    'google-chrome',
    'chromium',
    'chromium-browser',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def find_browser():
    for candidate in CHROME_CANDIDATES:
        if '/' in candidate:
            if Path(candidate).is_file():
                return candidate
        else:
            found = shutil.which(candidate)
            if found:
                return found
    return None


def write_report(json_path, status, exit_code, notes, shots, copy_audit=None):
    path = Path(json_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {}
    if path.is_file():
        try:
            payload = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            payload = {}
    payload.setdefault('schema', 'ui-verify-1')
    payload['runtime_status'] = status
    payload['runtime_exit'] = exit_code
    payload['runtime_notes'] = notes
    payload['screenshots'] = shots
    if copy_audit is not None:
        payload['copy_audit'] = copy_audit
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def _with_query_param(url, query_param):
    if not query_param:
        return url
    sep = '&' if '?' in url else '?'
    return f'{url}{sep}{query_param}'


def capture_with_chrome(browser_bin, url, shots_dir, timeout_sec, capture_dark=False, dark_query=''):
    shots_dir.mkdir(parents=True, exist_ok=True)
    targets = [
        ('desktop-1440.png', '1440,900', url, False),
        ('mobile-390.png', '390,844', url, False),
    ]
    if capture_dark:
        targets.append(('desktop-dark-1440.png', '1440,900', _with_query_param(url, dark_query), True))
    captured = []
    for fname, size, target_url, force_dark in targets:
        out_img = shots_dir / fname
        if out_img.exists():
            out_img.unlink()
        cmd = [
            browser_bin,
            '--headless=new',
            '--disable-gpu',
            '--no-sandbox',
            '--hide-scrollbars',
            f'--window-size={size}',
            f'--screenshot={out_img}',
        ]
        if force_dark:
            cmd.append('--force-dark-mode')
        cmd.append(target_url)
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_sec, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return None, f'Headless browser launch failed ({exc})'
        if res.returncode != 0 or not out_img.is_file() or out_img.stat().st_size == 0:
            err = (res.stderr or res.stdout or f'exit {res.returncode}').strip().splitlines()[:2]
            return None, f'Headless capture unavailable: {" | ".join(err)}'
        captured.append(str(out_img))
    return captured, ''


def main(argv=None):
    parser = argparse.ArgumentParser(description='Run headless runtime UI capture and write ui-verify.json')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--dir', default=None, help='Static directory to serve over loopback 127.0.0.1')
    group.add_argument('--url', default=None, help='Live URL to capture')
    parser.add_argument('--shots-dir', default='artifacts/ui-shots', help='Output directory for viewport screenshots')
    parser.add_argument('--json', default='artifacts/ui-verify.json', help='Path to ui-verify.json')
    parser.add_argument('--allow-missing-browser', action='store_true', help='Exit 0 with skipped_* status if browser is absent/blocked')
    parser.add_argument('--capture-dark', action='store_true', help='Also capture desktop-dark-1440.png in headless browser')
    parser.add_argument('--dark-query', default='', help='Optional query parameter appended for dark capture (e.g. theme=dark)')
    parser.add_argument('--audit-dir', default='', help='Optional UI source directory to scan for defensive copy and redundant card CTAs')
    parser.add_argument('--strict-copy', action='store_true', help='Fail non-zero when --audit-dir reports any copy/CTA findings')
    parser.add_argument('--timeout', type=int, default=20, help='Per-viewport capture timeout in seconds')
    args = parser.parse_args(argv)

    copy_findings = audit_ui_copy_dir(args.audit_dir) if args.audit_dir else None
    if copy_findings:
        for f in copy_findings:
            print(f'[ui-copy] {f["file"]}:{f["line"]}: [{f["rule"]}] {f["message"]}', file=sys.stderr)
        if args.strict_copy:
            write_report(args.json, 'failed_copy_audit', 1, f'{len(copy_findings)} copy audit findings', [], copy_audit=copy_findings)
            return 1

    browser_bin = find_browser()
    if not browser_bin:
        note = 'No Playwright/Chrome/Chromium binary detected; runtime capture skipped.'
        write_report(args.json, 'skipped_missing_browser', 0 if args.allow_missing_browser else 2, note, [], copy_audit=copy_findings)
        print(f'[ui-runtime] {note}', file=sys.stderr)
        return 0 if args.allow_missing_browser else 2

    shots_dir = Path(args.shots_dir)
    server = None
    try:
        url = args.url
        if args.dir:
            serve_root = Path(args.dir).resolve()
            if not serve_root.is_dir():
                note = f'Static directory not found: {serve_root}'
                write_report(args.json, 'failed', 1, note, [], copy_audit=copy_findings)
                print(f'[ui-runtime] {note}', file=sys.stderr)
                return 1
            handler = functools.partial(QuietHandler, directory=str(serve_root))
            try:
                server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
            except OSError as exc:
                note = f'Loopback server unavailable in sandbox ({exc})'
                write_report(args.json, 'skipped_browser_unavailable', 0 if args.allow_missing_browser else 2, note, [], copy_audit=copy_findings)
                print(f'[ui-runtime] {note}', file=sys.stderr)
                return 0 if args.allow_missing_browser else 2
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            url = f'http://127.0.0.1:{port}/'

        captured, err = capture_with_chrome(
            browser_bin,
            url,
            shots_dir,
            args.timeout,
            capture_dark=args.capture_dark,
            dark_query=args.dark_query,
        )
        if not captured:
            write_report(args.json, 'skipped_browser_unavailable', 0 if args.allow_missing_browser else 2, err, [], copy_audit=copy_findings)
            print(f'[ui-runtime] {err}', file=sys.stderr)
            return 0 if args.allow_missing_browser else 2

        note = f'Captured {len(captured)} viewports via headless browser.'
        write_report(args.json, 'passed', 0, note, captured, copy_audit=copy_findings)
        print(f'[ui-runtime] {note}')
        return 0
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    raise SystemExit(main())
