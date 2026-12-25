"""On-demand local browser host shared by all external MCP clients."""
import fcntl
import hmac
import http.client
import importlib
import json
import os
import secrets
import subprocess
import sys
import tempfile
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
  // 403 is also what a page gets once its own channel is gone.
  const lost = () => ({ ok: false, lost: true, data: { error: { code: -32001, message: 'Studio has closed. Open it again from the chat.' } } });
  const read = async (r) => (r.status === 403 ? lost() : { ok: r.ok, data: await r.json().catch(() => ({ error: { code: -32000, message: 'No answer from Studio.' } })) });
  const call = (path, body) => fetch(path, {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Maus-Token': TOKEN }, body: JSON.stringify(body),
  }).then(read).catch(lost);
  const getJson = (path) => fetch(path, { headers: { 'X-Maus-Token': TOKEN } }).then(read).catch(lost);
  const rpc = (method, params) => call('/rpc', { method, params }).then((r) => r.data);
  const syncChannels = async () => {
    const r = await getJson('/channels');
    if (r.ok && Array.isArray(r.data.channels)) post({ method: 'ui/notifications/host-context-changed', params: { targetChannels: r.data.channels } });
  };
  dark.addEventListener('change', () => post({ method: 'ui/notifications/host-context-changed', params: { theme: dark.matches ? 'dark' : 'light' } }));
  window.addEventListener('message', async (e) => {
    if (e.source !== f.contentWindow || e.origin !== location.origin) return;
    const m = e.data || {};
    if (m.method === 'ui/initialize') {
      post({ id: m.id, result: {
        protocolVersion: m.params?.protocolVersion || '2026-01-26',
        hostInfo: { name: 'MAUS Studio', version: '1' },
        hostCapabilities: { serverTools: {}, message: {}, openLinks: {} },
        hostContext: { theme: dark.matches ? 'dark' : 'light', displayMode: 'fullscreen' },
      } });
    } else if (m.method === 'ui/notifications/initialized') {
      const r = await rpc('tools/call', { name: 'open_maus_studio', arguments: {} });
      if (r.result) post({ method: 'ui/notifications/tool-result', params: r.result });
      syncChannels();
      setInterval(syncChannels, 5000);  // Also while hidden: this keeps the server up for as long as the tab is open.
    } else if (m.method === 'tools/call') {
      const r = await rpc('tools/call', m.params);
      post(r.error ? { id: m.id, error: r.error } : { id: m.id, result: r.result });
    } else if (m.method === 'ui/message') {
      const text = (m.params?.content || []).filter((c) => c && c.type === 'text').map((c) => c.text).join('\\n');
      const targetChannelId = String(m.params?._meta?.targetChannelId || '');
      const r = await call('/outbox', targetChannelId ? { text, target_channel_id: targetChannelId } : { text });
      post(r.ok ? { id: m.id, result: {} } : { id: m.id, error: r.lost ? r.data.error : { code: -32000, message: r.data.error || 'not delivered' } });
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



class Channel:
    """One private page capability per MCP connection. Never share a reply queue."""

    def __init__(self, data, channel_id='ch-1'):
        studio = importlib.import_module('maus_mcp_server')
        self.channel_id = channel_id
        self.server = studio.create_server(data['args'])
        self.server.browser_request = True
        self.last = time.monotonic()
        self.workspace = data['workspace']
        self.init_workspace = data['workspace']
        self._last_drain = 0.0
        self._outbox = deque()
        self._outbox_lock = threading.Lock()

    def is_drain_ready(self):
        with self._outbox_lock:
            return time.monotonic() - self._last_drain <= DRAIN_FRESH_SECONDS

    def summary(self, is_self=False):
        host_name = str(self.server.host.profile().get('name') or '') if self.server else ''
        return {
            'id': self.channel_id,
            'host': host_name or 'standalone',
            'workspace': self.workspace or self.init_workspace,
            'drain_ready': self.is_drain_ready(),
            'is_self': bool(is_self),
        }

    def drain(self):
        with self._outbox_lock:
            self._last_drain = time.monotonic()
            items = list(self._outbox)
            self._outbox.clear()
            return items

    def enqueue(self, text):
        if not isinstance(text, str) or not text.strip():
            return False, 'The message is empty.'
        if len(text) > MESSAGE_MAX_CHARS:
            return False, 'The message is too long.'
        host_name = str(self.server.host.profile().get('name') or '') if self.server else ''
        with self._outbox_lock:
            if time.monotonic() - self._last_drain > DRAIN_FRESH_SECONDS:
                if host_name == 'claude':
                    return False, 'The MAUS side pane in Claude Code is not running, so the message could not be sent back to the chat.'
                return False, 'No chat is connected to receive this message. Choose an online channel at the top, or copy it to the chat.'
            if len(self._outbox) >= OUTBOX_LIMIT:
                return False, 'Too many messages are waiting. Try again later.'
            self._outbox.append(text)
        return True, ''

class _Handler(BaseHTTPRequestHandler):
    web = None
    server_version = 'MausStudio'
    sys_version = ''

    def log_message(self, *args):
        pass

    def _host_ok(self):
        port = self.server.server_port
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

    def authorize(self, token):
        if self.path in ('/attach', '/drain', '/ping', '/retire'):
            return token.isascii() and hmac.compare_digest(token, self.server.secret)
        self.channel = self.server.channels.get(token)
        if self.channel is None:
            return False
        self.channel.last = self.server.last = time.monotonic()
        return True

    def do_GET(self):
        parts = urlsplit(self.path)
        token = self.headers.get('X-Maus-Token', '') or (parse_qs(parts.query).get('t') or [''])[0]
        if not self._host_ok() or not self.authorize(token):
            self._send(403, 'Forbidden', 'text/plain; charset=utf-8')
            return
        if parts.path == '/channels':
            with self.server.mutex:
                items = [ch.summary(is_self=(ch is self.channel)) for ch in self.server.channels.values()]
            self._json(200, {'channels': items})
        elif parts.path == '/studio':
            page = HOST_PAGE.replace('__TOKEN_JSON__', json.dumps(token)).replace('__TOKEN__', token)
            self._send(200, page, 'text/html; charset=utf-8')
        elif parts.path == '/studio.html':
            server = self.channel.server
            path = server.resolve_html_path() if server is not None else None
            if path is None or not path.is_file():
                self._send(404, 'studio.html missing', 'text/plain; charset=utf-8')
                return
            self._send(200, path.read_bytes(), 'text/html; charset=utf-8')
        else:
            self._send(404, 'Not found', 'text/plain; charset=utf-8')

    def do_POST(self):
        if not self._host_ok() or not self.authorize(self.headers.get('X-Maus-Token', '')):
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
        if self.path == '/retire':
            self.server.retired = True
            self._json(200, {'ok': True})
        elif self.path == '/ping':
            self._json(200, {'ok': True})
        elif self.path == '/attach':
            key = body['key']
            with self.server.mutex:
                if key not in self.server.channels:
                    self.server.channel_seq += 1
                    self.server.channels[key] = Channel(body, channel_id=f'ch-{self.server.channel_seq}')
                channel = self.server.channels[key]
                channel.workspace = body['workspace']
                if body['workspace']:
                    channel.init_workspace = body['workspace']
                channel.last = self.server.last = time.monotonic()
            self._json(200, {'ok': True, 'channel_id': channel.channel_id})
        elif self.path == '/drain':
            with self.server.mutex:
                channel = self.server.channels.get(body['key'])
                messages = channel.drain() if channel else []
                if channel:
                    channel.last = self.server.last = time.monotonic()
            self._json(200, {'messages': messages})
        elif path == '/rpc':
            self._rpc(body)
        elif path == '/outbox':
            target_id = body.get('target_channel_id')
            if isinstance(target_id, str) and target_id.strip():
                with self.server.mutex:
                    target_ch = next((c for c in self.server.channels.values() if c.channel_id == target_id.strip()), None)
                if target_ch is None:
                    self._json(404, {'ok': False, 'error': 'The target chat is offline.'})
                    return
                ok, err = target_ch.enqueue(body.get('text'))
            else:
                ok, err = self.channel.enqueue(body.get('text'))
            self._json(200 if ok else 409, {'ok': ok, 'error': err})
        else:
            self._json(404, {'error': 'not found'})

    def _rpc(self, body):
        server = self.channel.server
        if server is None or body.get('method') != 'tools/call' or not isinstance(body.get('params'), dict):
            self._json(400, {'error': 'only tools/call'})
            return
        name = body['params'].get('name')
        if name not in {t['name'] for t in server.tool_definitions()}:
            self._json(400, {'error': 'unknown tool'})
            return
        params = body['params']
        with self.server.mutex:
            if name == 'open_maus_studio' and self.channel.workspace:
                params['arguments'] = {'workspace_path': self.channel.workspace}
                self.channel.workspace = ''
            resp = server.handle_request_locked({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': params})
        self._json(200, resp or {})


def control(instance, path, body):
    connection = http.client.HTTPConnection('127.0.0.1', instance['port'], timeout=5)
    try:
        connection.request('POST', path, json.dumps(body),
                           {'X-Maus-Token': instance['secret'], 'Content-Type': 'application/json'})
        response = connection.getresponse()
        if response.status != 200:
            raise OSError('Studio did not accept the request')
        return json.loads(response.read())
    finally:
        connection.close()


def build_id():
    manifest = Path(__file__).resolve().parents[1] / 'manifest.json'
    return json.loads(manifest.read_text())['build'] if manifest.is_file() else 'development'


def instance(folder):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    state = folder / 'instance.json'
    with (folder / 'instance.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            current = json.loads(state.read_text())
            if control(current, '/ping', {}).get('ok'):
                if current.get('build') == build_id():
                    return current
                control(current, '/retire', {})
        except (OSError, ValueError, TypeError, KeyError, http.client.HTTPException):
            pass  # The last browser session closed or the host was interrupted.
        child = subprocess.Popen([sys.executable, '-IB', __file__, '--serve', str(state)], start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 cwd=Path.home())
        for _ in range(100):
            time.sleep(.04)
            if child.poll() is not None:
                break
            if state.exists():
                try:
                    current = json.loads(state.read_text())
                except ValueError:
                    continue
                if isinstance(current, dict) and current.get('pid') == child.pid:
                    return current
        raise OSError('Studio failed to start')


class BrowserHost:
    def __init__(self, args):
        self.server = None
        self.key = secrets.token_urlsafe(24)
        self.url = ''
        self.instance = None

    def attach(self, server):
        self.server = server

    def panel_mode(self):
        return 'external'

    def web_url(self):
        if self.server.browser_request:
            return ''
        self.instance = instance(self.server.prefs_path.parent / 'studio')
        control(self.instance, '/attach', {'key': self.key, 'args': sys.argv[1:],
                                           'workspace': self.server.browser_workspace})
        self.url = f"http://127.0.0.1:{self.instance['port']}/studio?t={self.key}"
        return self.url

    def drain(self):
        if not self.instance:
            return []
        try:
            return control(self.instance, '/drain', {'key': self.key})['messages']
        except (OSError, http.client.HTTPException):
            self.instance = None
            self.url = ''
            return []

    def open_hint(self):
        url = self.web_url()
        lead = 'Opened the web page in your browser:' if _open_in_browser(url) else 'Web page address:'
        return f' {lead}{url} (only this computer can open it; it closes by itself when idle).'


def serve(state):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    with ThreadingHTTPServer(('127.0.0.1', 0), _Handler) as server:
        server.secret = secrets.token_urlsafe(32)
        server.channels = {}
        server.channel_seq = 0
        server.retired = False
        server.mutex = threading.RLock()
        server.timeout = 1
        server.last = time.monotonic()
        with tempfile.NamedTemporaryFile('w', dir=state.parent, delete=False) as tmp:
            json.dump({'port': server.server_port, 'secret': server.secret, 'pid': os.getpid(), 'build': build_id()}, tmp)
        os.replace(tmp.name, state)
        while not server.retired and state.exists() and time.monotonic() - server.last < 600:
            server.handle_request()
            with server.mutex:
                for key, channel in list(server.channels.items()):
                    if time.monotonic() - channel.last > 600:
                        del server.channels[key]


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--serve':
        serve(Path(sys.argv[2]))
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        server = importlib.import_module('maus_mcp_server').create_server(sys.argv[1:])
        standalone = BrowserHost(None)
        standalone.attach(server)
        print(standalone.open_hint())
