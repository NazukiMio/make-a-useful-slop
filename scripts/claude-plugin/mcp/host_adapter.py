"""Claude-specific pane lease, discovery and reply routing."""
import hmac
import json
import os
import re
import threading
import time
from pathlib import Path

from messages import MESSAGES, msg, ui_lang
from web_server import BrowserHost, _open_in_browser

def tier_name(tier):
    return msg(f'tier.{tier}') if f'tier.{tier}' in MESSAGES else ''


PANE_TOOL = 'maus_side_pane'
PANE_KEY_RE = re.compile(r'[A-Za-z0-9-]{16,64}')
PANE_LEASE_SECONDS = 6

def _claude_config_dir():
    raw = os.environ.get('CLAUDE_CONFIG_DIR', '').strip()
    return Path(raw).expanduser() if raw else Path.home() / '.claude'


class HostAdapter(BrowserHost):
    name = 'claude'

    def __init__(self, args=None):
        super().__init__(args)
        self._outbox_lock = threading.Lock()
        self._pane_key = None
        self._pane_seen = 0.0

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
            return self._text({'ok': False, 'error': msg('pane.only_pane')}, error=True)
        with self._outbox_lock:
            now = time.monotonic()
            # The pane polls every 2 s while open; a reloaded pane comes back with a new key and takes over
            # once the old one has been quiet for PANE_LEASE_SECONDS.
            taken = self._pane_key is not None and now - self._pane_seen < PANE_LEASE_SECONDS
            if taken and not hmac.compare_digest(self._pane_key, key):
                return self._text({'ok': False, 'error': msg('pane.only_pane')}, error=True)
            self._pane_key = key
            self._pane_seen = now
        action = args.get('action')
        if action == 'web':
            # The shared browser host serves every harness; without a workspace it would fall back to whichever
            # project was active last, so the pane pins this Claude Code session's project.
            if self.server is not None and not self.server.browser_workspace:
                self.server.browser_workspace = self.default_workspace()
            url = self.web_url()
            if not url:
                return self._text({'ok': False, 'lang': ui_lang(), 'error': msg('pane.web_failed')}, error=True)
            opened = bool(args.get('open')) and not self.server.browser_request and _open_in_browser(url)
            return self._text({'ok': True, 'lang': ui_lang(), 'url': url, 'opened': opened})
        if action == 'take_outbox':
            items = self.drain()
            return self._text({'ok': True, 'messages': items})
        if action == 'summary':
            return self._text(self.pane_summary())
        return self._text({'ok': False, 'error': msg('pane.unknown_action', action=action)}, error=True)

    # --- helpers --------------------------------------------------------------
    def pane_summary(self):
        if self.server is None:
            return {'ok': False}
        state = self.server.build_state(self.default_workspace())
        proj = state.get('project') or {}
        canvas = proj.get('canvas_summary') or {}
        reviews = proj.get('review_history') or []
        last = next((r for r in reversed(reviews) if r.get('track') == 'prod'), reviews[-1] if reviews else None)
        ws = proj.get('workspace_path') or ''
        return {
            'ok': True,
            'lang': ui_lang(),
            'project': {
                'loaded': bool(proj.get('loaded')),
                'name': Path(ws).name if ws else '',
                'tier': tier_name(proj.get('display_tier')) or proj.get('package_label') or '',
                'sealed': bool(proj.get('sealed')),
                'requested_tier': tier_name((proj.get('requested_tier') or {}).get('tier')),
            },
            'canvas': {
                'review': (canvas.get('counts') or {}).get('review', 0),
                'ready': (canvas.get('counts') or {}).get('ready', 0),
                'unsent_annotations': canvas.get('pending_annotations', 0),
            },
            'last_review': ({'score': last['score'], 'max_score': last['max_score'], 'status': last.get('status', '')}
                            if last else None),
            'web_url': self.url or '',
        }

    @staticmethod
    def _text(obj, error=False):
        out = {'content': [{'type': 'text', 'text': json.dumps(obj, ensure_ascii=False)}], 'structuredContent': obj}
        if error:
            out['isError'] = True
        return out
