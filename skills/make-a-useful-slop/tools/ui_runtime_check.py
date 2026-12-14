#!/usr/bin/env python3
"""Zero-dependency runtime UI screenshot, CDP DOM visual gate, and thumbnail generator."""

import argparse
import base64
import functools
import hashlib
import http.server
import json
import os
from pathlib import Path
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ui_ref_measure import resize_png_to_width
except ImportError:
    resize_png_to_width = None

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

CHROME_CANDIDATES = (
    'google-chrome',
    'chromium',
    'chromium-browser',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
)

VISUAL_AUDIT_JS = r'''(() => {
  const vw = window.innerWidth || document.documentElement.clientWidth || 0;
  const vh = window.innerHeight || document.documentElement.clientHeight || 0;
  const docEl = document.documentElement;
  const scrollW = Math.max(docEl ? docEl.scrollWidth : 0, document.body ? document.body.scrollWidth : 0);
  const clientW = docEl ? docEl.clientWidth : vw;
  const horizontalOverflow = scrollW > clientW + 1;

  const isVisible = (el) => {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return false;
    const r = el.getBoundingClientRect();
    return r.width > 0.5 && r.height > 0.5;
  };
  const labelOf = (el) => {
    const id = el.id ? '#' + el.id : '';
    const cls = typeof el.className === 'string' && el.className.trim()
      ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.')
      : '';
    return el.tagName.toLowerCase() + id + cls;
  };
  const hasVisibleBorder = (cs) => {
    const sides = [
      [cs.borderTopWidth, cs.borderTopColor, cs.borderTopStyle],
      [cs.borderRightWidth, cs.borderRightColor, cs.borderRightStyle],
      [cs.borderBottomWidth, cs.borderBottomColor, cs.borderBottomStyle],
      [cs.borderLeftWidth, cs.borderLeftColor, cs.borderLeftStyle],
    ];
    return sides.some(([w, c, s]) => parseFloat(w) >= 1 && s !== 'none' && c !== 'transparent' && !c.endsWith(', 0)'));
  };

  const brokenImages = [];
  for (const img of document.querySelectorAll('img')) {
    const cs = getComputedStyle(img);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = img.getBoundingClientRect();
    const src = img.getAttribute('src') || '';
    if (!src || !img.complete || img.naturalWidth === 0) {
      if (r.width > 0 || r.height > 0 || src) {
        brokenImages.push({ selector: labelOf(img), src: src.slice(0, 120) });
      }
    }
  }

  const stuckInvisible = [];
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('[aria-hidden="true"]')) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    if (parseFloat(cs.opacity) !== 0) continue;
    const r = el.getBoundingClientRect();
    if (r.top < vh && r.bottom > 0 && r.width >= 40 && r.height >= 40) {
      stuckInvisible.push(labelOf(el));
      if (stuckInvisible.length >= 8) break;
    }
  }

  const mobileInputZoom = [];
  if (__IS_MOBILE__) {
    for (const inp of document.querySelectorAll('input, textarea, select')) {
      const t = (inp.getAttribute('type') || '').toLowerCase();
      if (['hidden', 'checkbox', 'radio', 'range', 'file'].includes(t)) continue;
      if (!isVisible(inp)) continue;
      const fs = parseFloat(getComputedStyle(inp).fontSize) || 0;
      if (fs < 16) mobileInputZoom.push({ selector: labelOf(inp), fontSize: fs });
    }
  }

  const tinyText = [];
  const walker = document.createTreeWalker(document.body || docEl, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    if (!node.nodeValue || !node.nodeValue.trim()) continue;
    const parent = node.parentElement;
    if (!parent || ['SCRIPT', 'STYLE', 'SVG', 'NOSCRIPT', 'CODE', 'PRE'].includes(parent.tagName)) continue;
    if (!isVisible(parent)) continue;
    const fs = parseFloat(getComputedStyle(parent).fontSize) || 14;
    if (fs < 11.5) {
      tinyText.push({ selector: labelOf(parent), fontSize: fs, text: node.nodeValue.trim().slice(0, 32) });
      if (tinyText.length >= 8) break;
    }
  }

  const crampedHeadings = [];
  for (const h of document.querySelectorAll('h1, h2, h3, h4')) {
    if (!isVisible(h)) continue;
    const cs = getComputedStyle(h);
    const fs = parseFloat(cs.fontSize) || 16;
    const lh = parseFloat(cs.lineHeight);
    const r = h.getBoundingClientRect();
    if (!Number.isNaN(lh) && r.height > fs * 1.65 && (lh / fs) < 1.15) {
      crampedHeadings.push({ selector: labelOf(h), ratio: Number((lh / fs).toFixed(2)) });
    }
  }

  let nestedBorderedCards = 0;
  for (const el of document.querySelectorAll('section, article, div, aside, nav, ul')) {
    if (!isVisible(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 120 || r.height < 48) continue;
    if (!hasVisibleBorder(getComputedStyle(el))) continue;
    let cur = el.parentElement;
    while (cur && cur !== document.body && cur !== docEl) {
      const pr = cur.getBoundingClientRect();
      if (pr.width >= 160 && pr.height >= 80 && hasVisibleBorder(getComputedStyle(cur))) {
        nestedBorderedCards += 1;
        break;
      }
      cur = cur.parentElement;
    }
  }

  const placeholderRe = /(?:\blorem\s+ipsum\b|\bplaceholder\s+image\b|\bcoming\s+soon\b|待替换|占位图|示例图片)/i;
  const placeholderHero = [];
  const tw2 = document.createTreeWalker(document.body || docEl, NodeFilter.SHOW_TEXT);
  let tn;
  while ((tn = tw2.nextNode())) {
    const val = (tn.nodeValue || '').trim();
    if (!val || !placeholderRe.test(val)) continue;
    const p = tn.parentElement;
    if (!p || ['SCRIPT', 'STYLE'].includes(p.tagName) || !isVisible(p)) continue;
    const r = p.getBoundingClientRect();
    if (r.top < vh) placeholderHero.push(val.slice(0, 60));
  }

  const anchorBuckets = new Set();
  for (const el of document.querySelectorAll('h1, h2, h3, p, article, section, table')) {
    if (!isVisible(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width >= 160 && r.height >= 16 && r.top < vh * 2) {
      anchorBuckets.add(Math.round(r.left / 8) * 8);
    }
  }

  const geoEls = [];
  for (const el of document.querySelectorAll('h1, h2, button, a[href], input:not([type="hidden"]), select')) {
    if (!isVisible(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) continue;
    geoEls.push([el, r]);
    if (geoEls.length >= 60) break;
  }
  const overlaps = [];
  for (let i = 0; i < geoEls.length && overlaps.length < 6; i++) {
    const [a, ra] = geoEls[i];
    for (let j = i + 1; j < geoEls.length && overlaps.length < 6; j++) {
      const [b, rb] = geoEls[j];
      if (a.contains(b) || b.contains(a)) continue;
      const ix = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
      const iy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
      if (ix >= 6 && iy >= 6) {
        overlaps.push({ a: labelOf(a), b: labelOf(b), w: Math.round(ix), h: Math.round(iy) });
      }
    }
  }

  const parseRgb = (s) => {
    const m = /rgba?\(\s*([\d.]+)\s*[,\s]\s*([\d.]+)\s*[,\s]\s*([\d.]+)(?:\s*[,/]\s*([\d.]+))?\s*\)/i.exec(s || '');
    if (!m) return null;
    return [Number(m[1]), Number(m[2]), Number(m[3]), m[4] === undefined ? 1 : Number(m[4])];
  };
  const relLum = ([r, g, b]) => {
    const lin = [r, g, b].map((v) => {
      const c = v / 255;
      return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
  };
  const resolveBg = (el) => {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const parsed = parseRgb(getComputedStyle(cur).backgroundColor);
      if (parsed && parsed[3] >= 0.85) return parsed;
      cur = cur.parentElement;
    }
    const rootBg = docEl ? parseRgb(getComputedStyle(docEl).backgroundColor) : null;
    return (rootBg && rootBg[3] >= 0.85) ? rootBg : [255, 255, 255, 1];
  };

  const lowContrast = [];
  const seenContrast = new Set();
  const twC = document.createTreeWalker(document.body || docEl, NodeFilter.SHOW_TEXT);
  let tc;
  while ((tc = twC.nextNode()) && lowContrast.length < 8) {
    if (!tc.nodeValue || !tc.nodeValue.trim()) continue;
    const parent = tc.parentElement;
    if (!parent || ['SCRIPT', 'STYLE', 'SVG', 'NOSCRIPT'].includes(parent.tagName) || !isVisible(parent)) continue;
    const cs = getComputedStyle(parent);
    const fg = parseRgb(cs.color);
    if (!fg || fg[3] < 0.2) continue;
    const bg = resolveBg(parent);
    const l1 = relLum(fg), l2 = relLum(bg);
    const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
    const fs = parseFloat(cs.fontSize) || 14;
    const bold = (parseInt(cs.fontWeight, 10) || 400) >= 700;
    const need = (fs >= 24 || (bold && fs >= 18.66)) ? 3.0 : 4.5;
    if (ratio < need) {
      const key = labelOf(parent) + ':' + tc.nodeValue.trim().slice(0, 16);
      if (!seenContrast.has(key)) {
        seenContrast.add(key);
        lowContrast.push({ selector: labelOf(parent), ratio: Number(ratio.toFixed(2)), need });
      }
    }
  }

  const smallTargets = [];
  const unlabeledControls = [];
  for (const el of document.querySelectorAll('button, a[href], input:not([type="hidden"]), select, [role="button"]')) {
    if (!isVisible(el)) continue;
    const r = el.getBoundingClientRect();
    if ((r.width < 44 || r.height < 44) && smallTargets.length < 8) {
      smallTargets.push({ selector: labelOf(el), w: Math.round(r.width), h: Math.round(r.height) });
    }
    if ((el.tagName === 'BUTTON' || el.getAttribute('role') === 'button' || el.tagName === 'INPUT') && unlabeledControls.length < 8) {
      const hasAria = Boolean(el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.getAttribute('title'));
      const hasForLabel = Boolean(el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`)) || Boolean(el.closest('label'));
      const txt = (el.innerText || el.value || el.getAttribute('placeholder') || '').trim();
      if (!hasAria && !hasForLabel && !txt) {
        unlabeledControls.push(labelOf(el));
      }
    }
  }

  const primaryCand = document.querySelector('button.is-primary, .btn-primary, button[type="submit"], [data-primary], main button, h1');
  let primaryActionY = null;
  let primaryActionAboveFold = null;
  if (primaryCand && isVisible(primaryCand)) {
    const pr = primaryCand.getBoundingClientRect();
    primaryActionY = Math.round(pr.bottom);
    primaryActionAboveFold = pr.bottom <= vh;
  }

  return {
    viewport: { width: vw, height: vh },
    scrollWidth: scrollW,
    clientWidth: clientW,
    horizontalOverflow,
    brokenImages,
    stuckInvisible,
    mobileInputZoom,
    tinyText,
    crampedHeadings,
    nestedBorderedCards,
    placeholderHero,
    anchorXCount: anchorBuckets.size,
    overlaps,
    lowContrast,
    smallTargets,
    unlabeledControls,
    primaryActionY,
    primaryActionAboveFold,
  };
})()'''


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


def write_report(json_path, status, exit_code, notes, shots, copy_audit=None, visual_audit=None, thumbnails=None):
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
    if visual_audit is not None:
        payload['visual_audit'] = visual_audit
    if thumbnails is not None:
        payload['thumbnails'] = thumbnails
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def _with_query_param(url, query_param):
    if not query_param:
        return url
    sep = '&' if '?' in url else '?'
    return f'{url}{sep}{query_param}'


class _LoopbackCdpClient:
    """Minimal RFC6455 JSON-RPC client over loopback 127.0.0.1 for headless Chrome."""

    def __init__(self, ws_url, timeout_sec=15):
        parsed = urllib.parse.urlsplit(ws_url)
        if parsed.scheme != 'ws' or parsed.hostname not in ('127.0.0.1', 'localhost', '::1') or not parsed.port:
            raise ValueError(f'Refusing non-loopback CDP URL: {ws_url}')
        path = parsed.path or '/'
        if parsed.query:
            path += f'?{parsed.query}'
        self.sock = socket.create_connection((parsed.hostname, parsed.port), timeout=timeout_sec)
        self.sock.settimeout(timeout_sec)
        key = base64.b64encode(os.urandom(16)).decode('ascii')
        req = (
            f'GET {path} HTTP/1.1\r\n'
            f'Host: {parsed.hostname}:{parsed.port}\r\n'
            'Upgrade: websocket\r\n'
            'Connection: Upgrade\r\n'
            f'Sec-WebSocket-Key: {key}\r\n'
            'Sec-WebSocket-Version: 13\r\n\r\n'
        ).encode('ascii')
        self.sock.sendall(req)
        raw = bytearray()
        while b'\r\n\r\n' not in raw:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ValueError('CDP WebSocket handshake closed')
            raw.extend(chunk)
        head, rest = raw.split(b'\r\n\r\n', 1)
        status_line = head.decode('latin-1', errors='replace').splitlines()[0]
        if '101' not in status_line:
            raise ValueError(f'CDP handshake rejected: {status_line}')
        self._buf = bytearray(rest)
        self._next_id = 0

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

    def _read_exact(self, n):
        while len(self._buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ValueError('CDP socket closed early')
            self._buf.extend(chunk)
        data = bytes(self._buf[:n])
        del self._buf[:n]
        return data

    def _send_frame(self, payload_bytes, opcode=0x1):
        mask = os.urandom(4)
        length = len(payload_bytes)
        header = bytearray([0x80 | opcode])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack('>H', length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack('>Q', length))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload_bytes))
        self.sock.sendall(bytes(header) + masked)

    def _recv_message(self):
        fragments = bytearray()
        msg_opcode = None
        while True:
            b1, b2 = self._read_exact(2)
            fin = (b1 & 0x80) != 0
            opcode = b1 & 0x0F
            masked = (b2 & 0x80) != 0
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack('>H', self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack('>Q', self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else b''
            payload = self._read_exact(length)
            if masked:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x8:
                raise ValueError('CDP WebSocket closed')
            if opcode == 0x9:
                self._send_frame(payload, opcode=0xA)
                continue
            if opcode == 0xA:
                continue
            if opcode != 0x0:
                msg_opcode = opcode
            fragments.extend(payload)
            if fin:
                break
        if msg_opcode == 0x1:
            return json.loads(fragments.decode('utf-8'))
        return {}

    def call(self, method, params=None, errors_out=None):
        self._next_id += 1
        cid = self._next_id
        msg = {'id': cid, 'method': method, 'params': params or {}}
        self._send_frame(json.dumps(msg).encode('utf-8'))
        while True:
            ev = self._recv_message()
            if not isinstance(ev, dict):
                continue
            if errors_out is not None and 'method' in ev:
                em = ev.get('method', '')
                ep = ev.get('params') or {}
                if em == 'Runtime.exceptionThrown':
                    det = ep.get('exceptionDetails') or {}
                    exc = det.get('exception') or {}
                    errors_out.append((exc.get('description') or det.get('text') or 'Uncaught JS error')[:180])
                elif em == 'Log.entryAdded':
                    entry = ep.get('entry') or {}
                    if entry.get('level') == 'error':
                        eurl = str(entry.get('url') or '')
                        if eurl.rstrip('/').endswith('/favicon.ico'):
                            continue
                        errors_out.append(str(entry.get('text') or 'Console error')[:180])
                elif em == 'Runtime.consoleAPICalled' and ep.get('type') == 'error':
                    parts = [str(a.get('value') or a.get('description') or '') for a in ep.get('args') or []]
                    txt = ' '.join(p for p in parts if p).strip() or 'console.error'
                    errors_out.append(txt[:180])
            if ev.get('id') == cid:
                if 'error' in ev:
                    raise ValueError(f"CDP {method} failed: {ev['error'].get('message', ev['error'])}")
                return ev.get('result') or {}


def _cdp_capture_and_audit(browser_bin, url, width, height, out_img, timeout_sec, force_dark=False):
    profile_dir = tempfile.mkdtemp(prefix='maus-cdp-')
    cmd = [
        browser_bin,
        '--headless=new',
        '--disable-gpu',
        '--no-sandbox',
        '--disable-background-networking',
        '--no-first-run',
        '--no-default-browser-check',
        '--remote-debugging-port=0',
        f'--user-data-dir={profile_dir}',
        f'--window-size={width},{height}',
    ]
    if force_dark:
        cmd.append('--force-dark-mode')
    cmd.append('about:blank')

    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    client = None
    try:
        port_file = Path(profile_dir) / 'DevToolsActivePort'
        deadline = time.monotonic() + min(10.0, float(timeout_sec))
        port = 0
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise ValueError(f'Chrome exited early with {proc.returncode}')
            if port_file.is_file():
                lines = port_file.read_text(encoding='utf-8', errors='replace').splitlines()
                if lines and lines[0].strip().isdigit():
                    port = int(lines[0].strip())
                    break
            time.sleep(0.05)
        if not port:
            raise TimeoutError('Timed out waiting for Chrome DevToolsActivePort')

        list_url = f'http://127.0.0.1:{port}/json/list'
        ws_url = ''
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(list_url, timeout=2.0) as resp:
                    targets = json.loads(resp.read().decode('utf-8'))
                page_t = next((t for t in targets if isinstance(t, dict) and t.get('type') == 'page' and t.get('webSocketDebuggerUrl')), None)
                if page_t:
                    ws_url = page_t['webSocketDebuggerUrl']
                    break
            except (OSError, ValueError, urllib.error.URLError):
                pass
            time.sleep(0.05)
        if not ws_url:
            raise TimeoutError('No CDP page target found')

        client = _LoopbackCdpClient(ws_url, timeout_sec=timeout_sec)
        console_errors = []
        client.call('Page.enable', errors_out=console_errors)
        client.call('Runtime.enable', errors_out=console_errors)
        client.call('Log.enable', errors_out=console_errors)
        client.call(
            'Emulation.setDeviceMetricsOverride',
            {'width': width, 'height': height, 'deviceScaleFactor': 1, 'mobile': width <= 480},
            errors_out=console_errors,
        )
        if force_dark:
            client.call(
                'Emulation.setEmulatedMedia',
                {'features': [{'name': 'prefers-color-scheme', 'value': 'dark'}]},
                errors_out=console_errors,
            )
        client.call('Page.navigate', {'url': url}, errors_out=console_errors)
        load_deadline = time.monotonic() + float(timeout_sec)
        while time.monotonic() < load_deadline:
            ready = client.call(
                'Runtime.evaluate',
                {'expression': 'document.readyState', 'returnByValue': True},
                errors_out=console_errors,
            )
            if (ready.get('result') or {}).get('value') == 'complete':
                break
            time.sleep(0.05)
        time.sleep(0.25)

        eval_js = VISUAL_AUDIT_JS.replace('__IS_MOBILE__', 'true' if width <= 480 else 'false')
        eval_res = client.call(
            'Runtime.evaluate',
            {'expression': eval_js, 'returnByValue': True},
            errors_out=console_errors,
        )
        metrics = (eval_res.get('result') or {}).get('value')
        if not isinstance(metrics, dict):
            raise ValueError('CDP visual audit returned non-dict result')
        metrics['consoleErrors'] = console_errors[:10]

        shot = client.call('Page.captureScreenshot', {'format': 'png'}, errors_out=console_errors)
        png_b64 = shot.get('data', '')
        if not png_b64:
            raise ValueError('CDP Page.captureScreenshot returned empty payload')
        out_img.write_bytes(base64.b64decode(png_b64))
        return metrics
    finally:
        if client is not None:
            client.close()
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
        shutil.rmtree(profile_dir, ignore_errors=True)


def _summarize_visual_metrics(metrics_by_vp):
    hard_failures = []
    warnings = []
    for vp_name, m in metrics_by_vp.items():
        if m.get('horizontalOverflow'):
            hard_failures.append({
                'viewport': vp_name,
                'rule': 'horizontal-overflow',
                'message': f"Horizontal overflow on {vp_name}: scrollWidth {m.get('scrollWidth')} > clientWidth {m.get('clientWidth')}",
            })
        if m.get('brokenImages'):
            hard_failures.append({
                'viewport': vp_name,
                'rule': 'broken-image',
                'message': f"Broken image(s) on {vp_name}: {m['brokenImages'][:3]}",
            })
        if m.get('consoleErrors'):
            hard_failures.append({
                'viewport': vp_name,
                'rule': 'console-error',
                'message': f"Runtime/console error(s) on {vp_name}: {m['consoleErrors'][:3]}",
            })
        if m.get('stuckInvisible'):
            hard_failures.append({
                'viewport': vp_name,
                'rule': 'stuck-invisible',
                'message': f"Above-the-fold element stuck at opacity:0 on {vp_name}: {m['stuckInvisible'][:3]}",
            })
        if m.get('mobileInputZoom'):
            hard_failures.append({
                'viewport': vp_name,
                'rule': 'mobile-input-zoom',
                'message': f"Input font-size < 16px triggers mobile focus zoom on {vp_name}: {m['mobileInputZoom'][:3]}",
            })
        if m.get('placeholderHero'):
            hard_failures.append({
                'viewport': vp_name,
                'rule': 'placeholder-hero',
                'message': f"Placeholder copy detected on {vp_name}: {m['placeholderHero'][:3]}",
            })
        if m.get('tinyText'):
            warnings.append({
                'viewport': vp_name,
                'rule': 'tiny-text',
                'message': f"Text smaller than 11.5px on {vp_name}: {m['tinyText'][:3]}",
            })
        if m.get('crampedHeadings'):
            warnings.append({
                'viewport': vp_name,
                'rule': 'cramped-heading',
                'message': f"Multi-line heading line-height < 1.15 on {vp_name}: {m['crampedHeadings'][:3]}",
            })
        if (m.get('nestedBorderedCards') or 0) >= 4:
            warnings.append({
                'viewport': vp_name,
                'rule': 'border-clutter',
                'message': f"Too many nested bordered containers ({m['nestedBorderedCards']}) on {vp_name}; prefer spacing over nested boxes",
            })
        if (m.get('anchorXCount') or 0) >= 6:
            warnings.append({
                'viewport': vp_name,
                'rule': 'scattered-anchors',
                'message': f"Detected {m['anchorXCount']} distinct left X-alignment anchors on {vp_name} (target <= 3)",
            })
        if m.get('overlaps'):
            hard_failures.append({
                'viewport': vp_name,
                'rule': 'element-overlap',
                'message': f"Overlapping interactive/heading elements on {vp_name}: {m['overlaps'][:3]}",
            })
        if m.get('unlabeledControls'):
            warnings.append({
                'viewport': vp_name,
                'rule': 'a11y-unlabeled-control',
                'message': f"Controls missing accessible label on {vp_name}: {m['unlabeledControls'][:3]}",
            })
        if m.get('lowContrast'):
            warnings.append({
                'viewport': vp_name,
                'rule': 'a11y-low-contrast',
                'message': f"Low text contrast on {vp_name}: {m['lowContrast'][:3]}",
            })
        if 'mobile' in vp_name and m.get('smallTargets'):
            warnings.append({
                'viewport': vp_name,
                'rule': 'a11y-small-target',
                'message': f"Touch targets smaller than 44x44px on {vp_name}: {m['smallTargets'][:3]}",
            })
        if m.get('primaryActionAboveFold') is False:
            warnings.append({
                'viewport': vp_name,
                'rule': 'primary-action-below-fold',
                'message': f"Primary action bottom ({m.get('primaryActionY')}px) sits below the fold on {vp_name}",
            })
    return hard_failures, warnings


def capture_with_chrome(browser_bin, url, shots_dir, timeout_sec, capture_dark=False, dark_query='', make_thumbs=True):
    shots_dir.mkdir(parents=True, exist_ok=True)
    targets = [
        ('desktop-1440', 'desktop-1440.png', 1440, 900, url, False, 480),
        ('mobile-390', 'mobile-390.png', 390, 844, url, False, 180),
    ]
    if capture_dark:
        targets.append(('desktop-dark-1440', 'desktop-dark-1440.png', 1440, 900, _with_query_param(url, dark_query), True, 0))

    captured = []
    thumbs = []
    metrics_by_vp = {}
    cdp_failed = False

    for vp_name, fname, w, h, target_url, force_dark, thumb_w in targets:
        out_img = shots_dir / fname
        if out_img.exists():
            out_img.unlink()
        try:
            metrics = _cdp_capture_and_audit(browser_bin, target_url, w, h, out_img, timeout_sec, force_dark=force_dark)
            metrics_by_vp[vp_name] = metrics
        except (OSError, ValueError, TimeoutError, struct.error, urllib.error.URLError):
            cdp_failed = True
            cmd = [
                browser_bin,
                '--headless=new',
                '--disable-gpu',
                '--no-sandbox',
                '--hide-scrollbars',
                f'--window-size={w},{h}',
                f'--screenshot={out_img}',
            ]
            if force_dark:
                cmd.append('--force-dark-mode')
            cmd.append(target_url)
            try:
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_sec, check=False)
            except (OSError, subprocess.TimeoutExpired) as exc:
                return None, f'Headless browser launch failed ({exc})', None, []
            if res.returncode != 0 or not out_img.is_file() or out_img.stat().st_size == 0:
                err = (res.stderr or res.stdout or f'exit {res.returncode}').strip().splitlines()[:2]
                return None, f'Headless capture unavailable: {" | ".join(err)}', None, []
        captured.append(str(out_img))
        if make_thumbs and thumb_w > 0 and resize_png_to_width is not None and out_img.is_file():
            thumb_path = shots_dir / f'thumb-{vp_name.split("-")[0]}-{thumb_w}.png'
            try:
                resize_png_to_width(out_img, thumb_path, thumb_w)
                thumbs.append(str(thumb_path))
            except (OSError, ValueError):
                pass

    if cdp_failed and not metrics_by_vp:
        visual_audit = {'status': 'skipped_cdp_unavailable', 'viewports': {}, 'hard_failures': [], 'warnings': []}
    else:
        hard_failures, warnings = _summarize_visual_metrics(metrics_by_vp)
        visual_audit = {
            'status': 'failed' if hard_failures else 'passed',
            'viewports': metrics_by_vp,
            'hard_failures': hard_failures,
            'warnings': warnings,
        }
    return captured, '', visual_audit, thumbs


def main(argv=None):
    parser = argparse.ArgumentParser(description='Run headless runtime UI capture, DOM visual gate, and thumbnails')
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
    parser.add_argument('--strict-visual', action='store_true', help='Fail non-zero when CDP visual audit reports hard visual failures')
    parser.add_argument('--no-thumbs', action='store_true', help='Disable 480px desktop and 180px mobile thumbnail outputs')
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

        captured, err, visual_audit, thumbs = capture_with_chrome(
            browser_bin,
            url,
            shots_dir,
            args.timeout,
            capture_dark=args.capture_dark,
            dark_query=args.dark_query,
            make_thumbs=not args.no_thumbs,
        )
        if not captured:
            write_report(args.json, 'skipped_browser_unavailable', 0 if args.allow_missing_browser else 2, err, [], copy_audit=copy_findings)
            print(f'[ui-runtime] {err}', file=sys.stderr)
            return 0 if args.allow_missing_browser else 2

        hard_failures = (visual_audit or {}).get('hard_failures') or []
        warnings = (visual_audit or {}).get('warnings') or []
        for w in warnings:
            print(f'[ui-visual-warn] {w["message"]}', file=sys.stderr)
        for hf in hard_failures:
            print(f'[ui-visual] {hf["message"]}', file=sys.stderr)

        if args.strict_visual and hard_failures:
            note = f'{len(hard_failures)} hard visual failure(s) detected across captured viewports.'
            write_report(
                args.json,
                'failed_visual_audit',
                1,
                note,
                captured,
                copy_audit=copy_findings,
                visual_audit=visual_audit,
                thumbnails=thumbs,
            )
            return 1

        note = f'Captured {len(captured)} viewports via headless browser.'
        write_report(
            args.json,
            'passed',
            0,
            note,
            captured,
            copy_audit=copy_findings,
            visual_audit=visual_audit,
            thumbnails=thumbs,
        )
        print(f'[ui-runtime] {note}')
        return 0
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    raise SystemExit(main())
