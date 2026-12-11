"""Claude Code host adapter for MAUS Studio.

The installer copies this file next to the shared Studio server
(src/studio/maus_mcp_server.py), which loads it at startup.

Claude Code shows an MCP App inline in the transcript, where it scrolls away,
so this adapter turns the inline panel off and serves the same studio.html as
a local web page instead: http://127.0.0.1:<random port>/studio?t=<token>.
The page is a tiny MCP App host. Its tool calls go through this process, and
"send to the conversation" messages wait in an outbox that the plugin's mod
(hooks/register.jsx) drains and submits as a prompt.

Only this machine can reach the page; every request needs the session's
random token, the Host header must be the loopback address, and the server
lives exactly as long as the Claude Code session that started it.
"""
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

OUTBOX_LIMIT = 20
MESSAGE_MAX_CHARS = 20000
RPC_MAX_BYTES = 4 * 1024 * 1024
# The mod polls about every 2 s; without a poll this recent nobody would deliver a message.
DRAIN_FRESH_SECONDS = 12
PANE_TOOL = 'maus_side_pane'
PANE_KEY_RE = re.compile(r'[A-Za-z0-9-]{16,64}')
PANE_LEASE_SECONDS = 6

HOST_PAGE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>MAUS Studio</title>
<style>html,body{margin:0;height:100%;background:#e6ebf2}@media (prefers-color-scheme:dark){html,body{background:#16171b}}
iframe{display:block;border:0;width:100%;height:100%}</style></head>
<body><iframe id="f" title="MAUS Studio" src="/studio.html?t=__TOKEN__"></iframe>
<script>
(() => {
  const TOKEN = __TOKEN_JSON__;
  const f = document.getElementById('f');
  const dark = matchMedia('(prefers-color-scheme: dark)');
  const post = (msg) => f.contentWindow.postMessage({ jsonrpc: '2.0', ...msg }, location.origin);
  const call = (path, body) => fetch(path, {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Maus-Token': TOKEN }, body: JSON.stringify(body),
  }).then(async (r) => ({ ok: r.ok, data: await r.json().catch(() => ({})) }));
  const rpc = (method, params) => call('/rpc', { method, params }).then((r) => r.data);
  dark.addEventListener('change', () => post({ method: 'ui/notifications/host-context-changed', params: { theme: dark.matches ? 'dark' : 'light' } }));
  window.addEventListener('message', async (e) => {
    if (e.source !== f.contentWindow || e.origin !== location.origin) return;
    const m = e.data || {};
    if (m.method === 'ui/initialize') {
      post({ id: m.id, result: {
        protocolVersion: m.params?.protocolVersion || '2026-01-26',
        hostInfo: { name: 'MAUS Studio for Claude Code', version: '1' },
        hostCapabilities: { serverTools: {}, message: {}, openLinks: {} },
        hostContext: { theme: dark.matches ? 'dark' : 'light', displayMode: 'fullscreen' },
      } });
    } else if (m.method === 'ui/notifications/initialized') {
      const r = await rpc('tools/call', { name: 'open_maus_studio', arguments: {} });
      if (r.result) post({ method: 'ui/notifications/tool-result', params: r.result });
    } else if (m.method === 'tools/call') {
      const r = await rpc('tools/call', m.params);
      post(r.error ? { id: m.id, error: r.error } : { id: m.id, result: r.result });
    } else if (m.method === 'ui/message') {
      const text = (m.params?.content || []).filter((c) => c && c.type === 'text').map((c) => c.text).join('\\n');
      const r = await call('/outbox', { text });
      post(r.ok ? { id: m.id, result: {} } : { id: m.id, error: { code: -32000, message: r.data.error || 'not delivered' } });
    } else if (m.method === 'ui/open-link') {
      const url = String(m.params?.url || '');
      if (/^https?:\\/\\//.test(url)) window.open(url, '_blank', 'noopener,noreferrer');
      post({ id: m.id, result: {} });
    } else if (m.id !== undefined && m.method) {
      post({ id: m.id, result: {} });
    }
  });
})();
</script></body></html>
"""


def _claude_config_dir():
    raw = os.environ.get('CLAUDE_CONFIG_DIR', '').strip()
    return Path(raw).expanduser() if raw else Path.home() / '.claude'


def _open_in_browser(url):
    if os.environ.get('MAUS_NO_BROWSER') == '1':
        return False
    if sys.platform == 'darwin':
        argv = ['open', url]
    elif os.name == 'nt':
        argv = ['cmd', '/c', 'start', '', url]
    else:
        argv = ['xdg-open', url]
    try:
        subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return False
    return True


class _WebStudio:
    def __init__(self, adapter):
        self.adapter = adapter
        self.token = secrets.token_urlsafe(24)
        handler = type('MausStudioHandler', (_Handler,), {'web': self})
        self.httpd = ThreadingHTTPServer(('127.0.0.1', 0), handler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, name='maus-web-studio', daemon=True)
        self.thread.start()

    @property
    def url(self):
        return f'http://127.0.0.1:{self.port}/studio?t={self.token}'

    def token_ok(self, value):
        return isinstance(value, str) and hmac.compare_digest(value, self.token)


class _Handler(BaseHTTPRequestHandler):
    web = None
    server_version = 'MausStudio'
    sys_version = ''

    def log_message(self, *args):
        pass

    def _host_ok(self):
        port = self.web.port
        if self.headers.get('Host', '') not in (f'127.0.0.1:{port}', f'localhost:{port}'):
            return False
        origin = self.headers.get('Origin')
        return origin is None or origin in (f'http://127.0.0.1:{port}', f'http://localhost:{port}')

    def _send(self, code, body, ctype, extra=None):
        data = body.encode('utf-8') if isinstance(body, str) else body
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "frame-ancestors 'self'")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False), 'application/json; charset=utf-8')

    def do_GET(self):
        parts = urlsplit(self.path)
        token = (parse_qs(parts.query).get('t') or [''])[0]
        if not self._host_ok() or not self.web.token_ok(token):
            self._send(403, 'Forbidden', 'text/plain; charset=utf-8')
            return
        if parts.path == '/studio':
            page = HOST_PAGE.replace('__TOKEN_JSON__', json.dumps(self.web.token)).replace('__TOKEN__', self.web.token)
            self._send(200, page, 'text/html; charset=utf-8')
        elif parts.path == '/studio.html':
            server = self.web.adapter.server
            path = server.resolve_html_path() if server is not None else None
            if path is None or not path.is_file():
                self._send(404, 'studio.html missing', 'text/plain; charset=utf-8')
                return
            self._send(200, path.read_bytes(), 'text/html; charset=utf-8')
        else:
            self._send(404, 'Not found', 'text/plain; charset=utf-8')

    def do_POST(self):
        if not self._host_ok() or not self.web.token_ok(self.headers.get('X-Maus-Token', '')):
            self._json(403, {'error': 'forbidden'})
            return
        if 'application/json' not in self.headers.get('Content-Type', ''):
            self._json(415, {'error': 'json only'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
        except ValueError:
            length = -1
        if length < 0 or length > RPC_MAX_BYTES:
            self._json(413, {'error': 'too large'})
            return
        try:
            body = json.loads(self.rfile.read(length) or b'{}')
        except ValueError:
            self._json(400, {'error': 'bad json'})
            return
        if not isinstance(body, dict):
            self._json(400, {'error': 'bad json'})
            return
        path = urlsplit(self.path).path
        if path == '/rpc':
            self._rpc(body)
        elif path == '/outbox':
            ok, err = self.web.adapter.enqueue(body.get('text'))
            self._json(200 if ok else 409, {'ok': ok, 'error': err})
        else:
            self._json(404, {'error': 'not found'})

    def _rpc(self, body):
        server = self.web.adapter.server
        if server is None or body.get('method') != 'tools/call' or not isinstance(body.get('params'), dict):
            self._json(400, {'error': 'only tools/call'})
            return
        name = body['params'].get('name')
        if name not in {t['name'] for t in server.tool_definitions()}:
            self._json(400, {'error': 'unknown tool'})
            return
        tls = self.web.adapter._tls
        tls.from_web = True
        try:
            resp = server.handle_request_locked({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': body['params']})
        finally:
            tls.from_web = False
        self._json(200, resp or {})


class HostAdapter:
    name = 'claude'

    def __init__(self, args=None):
        self.server = None
        self._web = None
        self._web_lock = threading.Lock()
        self._outbox = deque()
        self._outbox_lock = threading.Lock()
        self._last_drain = 0.0
        self._pane_key = None
        self._pane_seen = 0.0
        self._tls = threading.local()

    # --- contract used by the shared server ---------------------------------
    def profile(self):
        return {'name': self.name, 'message_meta_key': '', 'supports_new_conversation': False, 'panel': 'web'}

    def resolve_conversation(self, conv_id):
        return {}

    def conversation_id_from_meta(self, meta):
        return ''

    def quick_chat_backend(self):
        return ''

    def create_conversation(self, prompt_text, title='', tags=None, model='flash'):
        return False, 'host-unsupported', ''

    def tool_ui_meta(self, title):
        return {}

    def panel_mode(self):
        return 'external'

    def default_workspace(self):
        raw = os.environ.get('CLAUDE_PROJECT_DIR', '').strip()
        if raw and Path(raw).expanduser().is_dir():
            return str(Path(raw).expanduser().resolve())
        return ''

    def discovery_roots(self):
        """Claude Code keeps installed plugins under plugins/cache/<marketplace>/<plugin>/<version>/."""
        roots = []
        cache = _claude_config_dir() / 'plugins' / 'cache'
        try:
            roots = [d for d in sorted(cache.iterdir()) if d.is_dir() and not d.is_symlink()]
        except OSError:
            roots = []
        return roots, []

    def skills_dirs(self):
        return [_claude_config_dir() / 'skills']

    def attach(self, server):
        self.server = server

    def open_hint(self):
        if getattr(self._tls, 'from_web', False):
            return ''
        url = self.web_url()
        if not url:
            return ''
        opened = _open_in_browser(url)
        lead = '已在浏览器打开网页版：' if opened else '网页版地址：'
        return f' {lead}{url}（只有本机能打开，这次对话结束后失效）。'

    def extra_tools(self):
        # Claude Code keeps app-only tools (_meta.ui.visibility ["app"]) away from plugin mods too, so the side
        # pane's channel is a normal tool. The model sees it but cannot use it while the pane holds the key.
        return [{
            'name': PANE_TOOL,
            'description': ('Internal channel of the MAUS side pane in Claude Code. Do not call it: only the pane '
                            'holds its key, and a call with another key is refused while the pane is in use. '
                            'To open Studio, use open_maus_studio.'),
            'inputSchema': {
                'type': 'object',
                'properties': {
                    'key': {'type': 'string'},
                    'action': {'type': 'string', 'enum': ['web', 'take_outbox', 'summary']},
                    'open': {'type': 'boolean'},
                },
                'required': ['key', 'action'],
                'additionalProperties': False,
            },
        }]

    def call_tool(self, name, args):
        if name != PANE_TOOL:
            return None
        key = args.get('key')
        if not isinstance(key, str) or not PANE_KEY_RE.fullmatch(key):
            return self._text({'ok': False, 'error': '只有 MAUS 侧栏能用这个工具。'}, error=True)
        with self._outbox_lock:
            now = time.monotonic()
            # The pane polls every 2 s while open; a reloaded pane comes back with a new key and takes over
            # once the old one has been quiet for PANE_LEASE_SECONDS.
            taken = self._pane_key is not None and now - self._pane_seen < PANE_LEASE_SECONDS
            if taken and not hmac.compare_digest(self._pane_key, key):
                return self._text({'ok': False, 'error': '只有 MAUS 侧栏能用这个工具。'}, error=True)
            self._pane_key = key
            self._pane_seen = now
        action = args.get('action')
        if action == 'web':
            url = self.web_url()
            if not url:
                return self._text({'ok': False, 'error': '网页版启动失败。'}, error=True)
            opened = bool(args.get('open')) and not getattr(self._tls, 'from_web', False) and _open_in_browser(url)
            return self._text({'ok': True, 'url': url, 'opened': opened})
        if action == 'take_outbox':
            with self._outbox_lock:
                items = list(self._outbox)
                self._outbox.clear()
                self._last_drain = time.monotonic()
            return self._text({'ok': True, 'messages': items})
        if action == 'summary':
            return self._text(self.pane_summary())
        return self._text({'ok': False, 'error': f'未知操作: {action}'}, error=True)

    # --- helpers --------------------------------------------------------------
    def web_url(self):
        with self._web_lock:
            if self._web is None:
                try:
                    self._web = _WebStudio(self)
                except OSError as exc:
                    sys.stderr.write(f'[maus-studio] web studio failed to start: {exc!r}\n')
                    return ''
            return self._web.url

    def enqueue(self, text):
        if not isinstance(text, str) or not text.strip():
            return False, '消息是空的。'
        if len(text) > MESSAGE_MAX_CHARS:
            return False, '消息太长。'
        with self._outbox_lock:
            if time.monotonic() - self._last_drain > DRAIN_FRESH_SECONDS:
                return False, 'Claude Code 里的 MAUS 侧栏没有在运行，消息没法自动发回对话。'
            if len(self._outbox) >= OUTBOX_LIMIT:
                return False, '待发消息太多，请稍后再试。'
            self._outbox.append(text)
        return True, ''

    def pane_summary(self):
        if self.server is None:
            return {'ok': False}
        state = self.server.build_state(self.default_workspace())
        proj = state.get('project') or {}
        canvas = proj.get('canvas_summary') or {}
        reviews = proj.get('review_history') or []
        last = reviews[-1] if reviews else None
        ws = proj.get('workspace_path') or ''
        return {
            'ok': True,
            'project': {
                'loaded': bool(proj.get('loaded')),
                'name': Path(ws).name if ws else '',
                'tier': proj.get('package_label') or '',
                'sealed': bool(proj.get('sealed')),
                'requested_tier': (proj.get('requested_tier') or {}).get('tier', ''),
            },
            'canvas': {
                'review': (canvas.get('counts') or {}).get('review', 0),
                'ready': (canvas.get('counts') or {}).get('ready', 0),
                'unsent_annotations': canvas.get('pending_annotations', 0),
            },
            'last_review': ({'score': last['score'], 'max_score': last['max_score'], 'status': last.get('status', '')}
                            if last else None),
            'web_url': self._web.url if self._web is not None else '',
        }

    @staticmethod
    def _text(obj, error=False):
        out = {'content': [{'type': 'text', 'text': json.dumps(obj, ensure_ascii=False)}], 'structuredContent': obj}
        if error:
            out['isError'] = True
        return out
