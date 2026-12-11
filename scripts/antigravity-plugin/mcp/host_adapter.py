"""Antigravity host adapter for MAUS Studio.

The installer copies this file next to the shared Studio server
(src/studio/maus_mcp_server.py). The server loads it at startup and calls
the HostAdapter methods for everything that depends on Antigravity:
conversation lookup, the background conversation service, host plugin/skill
locations, panel entrypoints and the new-conversation message marker.

Path-derived roots (profile dir, sibling plugins) are computed from this
file's own location, which matches the server only when both sit in the
same installed mcp/ folder. Pointing --host-adapter elsewhere changes them.
"""
import json
import os
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from contextlib import closing
from pathlib import Path

CONV_ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$')
MESSAGE_META_KEY = 'com.google.antigravity/message'
HOST_SOURCE = 'host_meta'


LOCAL_LS_ADDR_RE = re.compile(r'^(localhost|127\.0\.0\.1|\[::1\]):([0-9]{1,5})$')


def _is_local_ls_address(addr):
    if not isinstance(addr, str):
        return False
    m = LOCAL_LS_ADDR_RE.fullmatch(addr.strip())
    if not m:
        return False
    port = int(m.group(2))
    return 1 <= port <= 65535


def _call_conversation_create(prompt_text, title='', tags=None, model='flash'):
    addr = os.environ.get('ANTIGRAVITY_LS_ADDRESS', '').strip()
    csrf = os.environ.get('ANTIGRAVITY_CSRF_TOKEN', '').strip()
    if not addr or not csrf:
        return False, 'env-unavailable', ''
    if not _is_local_ls_address(addr):
        return False, 'non-local-address', ''
    payload = {
        'model': model if model in ('flash', 'flash_lite', 'pro') else 'flash',
        'prompt': [{'text': prompt_text}],
    }
    if title:
        payload['title'] = title
    if tags:
        payload['tags'] = tags
    req = urllib.request.Request(
        f'http://{addr}/product.v1.ConversationService/CreateConversation',
        data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
        headers={
            'Content-Type': 'application/json',
            'Connect-Protocol-Version': '1',
            'x-antigravity-csrf-token': csrf,
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read().decode('utf-8', errors='replace')
            data = json.loads(raw) if raw.strip() else {}
    except (urllib.error.URLError, OSError, ValueError):
        return False, 'request-failed', ''
    conv = data.get('conversation') if isinstance(data, dict) else None
    cid = str(conv.get('id', '')).strip() if isinstance(conv, dict) else ''
    return True, 'ok', cid


def _find_antigravity_app_data_dirs(explicit_dir=None):
    candidates = []
    if isinstance(explicit_dir, str) and explicit_dir.strip():
        candidates.append(Path(explicit_dir).expanduser())
    env_app = os.environ.get('ANTIGRAVITY_APP_DATA_DIR', '').strip()
    if env_app:
        candidates.append(Path(env_app).expanduser())
    env_gem = os.environ.get('ANTIGRAVITY_GEMINI_DIR', '').strip()
    if env_gem:
        candidates.append(Path(env_gem).expanduser() / 'antigravity')
    abs_self = Path(os.path.abspath(__file__))
    if len(abs_self.parents) >= 4:
        # Preserve profile symlink hierarchy via abspath rather than .resolve()
        candidates.append(abs_self.parents[3] / 'antigravity')
    candidates.append(Path.home() / '.gemini' / 'antigravity')

    out = []
    seen = set()
    for cand in candidates:
        key = os.path.abspath(str(cand))
        if key in seen:
            continue
        seen.add(key)
        if cand.is_dir() and not cand.is_symlink():
            out.append(cand)
    return out


def _file_uri_to_local_dir(uri_text):
    if not isinstance(uri_text, str):
        return ''
    raw = uri_text.strip()
    if not raw:
        return ''
    if raw.startswith('file://'):
        parsed = urllib.parse.urlparse(raw)
        if parsed.scheme != 'file':
            return ''
        local_path = urllib.parse.unquote(parsed.path or '')
    elif raw.startswith('/'):
        local_path = raw
    else:
        return ''
    if not local_path:
        return ''
    try:
        cand = Path(local_path).expanduser().resolve()
    except OSError:
        return ''
    if not cand.is_dir() or cand == cand.parent:
        return ''
    return str(cand)


def _extract_workspace_from_project_json(projects_dir, project_id):
    if not isinstance(project_id, str):
        return '', ''
    pid = project_id.strip()
    if not pid or pid in ('.', '..') or '/' in pid or '\\' in pid or not CONV_ID_RE.fullmatch(pid):
        return '', ''
    if not projects_dir.is_dir() or projects_dir.is_symlink():
        return '', ''
    pfile = projects_dir / f'{pid}.json'
    if not pfile.is_file() or pfile.is_symlink():
        return '', ''
    try:
        if pfile.stat().st_size > 1048576:
            return '', ''
        data = json.loads(pfile.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return '', ''
    if not isinstance(data, dict):
        return '', ''
    proj_name = re.sub(r'[\r\n\t]+', ' ', str(data.get('name') or '')).strip()[:80]
    resources = (data.get('projectResources') or {}).get('resources') or []
    workspace_path = ''
    if isinstance(resources, list):
        for item in resources:
            if not isinstance(item, dict):
                continue
            cand_uri = (
                (item.get('gitFolder') or {}).get('folderUri')
                if isinstance(item.get('gitFolder'), dict)
                else ''
            ) or item.get('folderUri') or item.get('uri') or ''
            workspace_path = _file_uri_to_local_dir(cand_uri)
            if workspace_path:
                break
    return proj_name, workspace_path


def _resolve_antigravity_conversation(conv_id, app_data_dirs):
    if not isinstance(conv_id, str):
        return {}
    cid = conv_id.strip()
    if not cid or cid in ('.', '..') or not CONV_ID_RE.fullmatch(cid):
        return {}
    for adir in app_data_dirs:
        db_path = adir / 'conversation_summaries.db'
        if not db_path.is_file() or db_path.is_symlink():
            continue
        wal_exists = (adir / 'conversation_summaries.db-wal').exists() and (adir / 'conversation_summaries.db-shm').exists()
        db_uri = db_path.resolve().as_uri() + ('?mode=ro' if wal_exists else '?mode=ro&immutable=1')
        try:
            with closing(sqlite3.connect(db_uri, uri=True, timeout=0.1)) as conn:
                row = conn.execute(
                    'SELECT title, project_id FROM conversation_summaries WHERE conversation_id = ?',
                    (cid,),
                ).fetchone()
        except sqlite3.Error:
            continue
        if row is not None:
            title = re.sub(r'[\r\n\t]+', ' ', str(row[0] or '')).strip()[:120]
            project_id = str(row[1] or '').strip()[:128]
            proj_name = ''
            workspace_path = ''
            if project_id:
                proj_name, workspace_path = _extract_workspace_from_project_json(
                    adir.parent / 'config' / 'projects',
                    project_id,
                )
                if not proj_name and workspace_path:
                    proj_name = Path(workspace_path).name or workspace_path
            return {
                'conversation_id': cid,
                'title': title,
                'project_id': project_id,
                'project_name': proj_name,
                'workspace_path': workspace_path,
                'has_project': bool(workspace_path),
                'in_index': True,
                'source': HOST_SOURCE,
            }
    return {
        'conversation_id': cid,
        'title': '',
        'project_id': '',
        'project_name': '',
        'workspace_path': '',
        'has_project': False,
        'in_index': False,
        'source': HOST_SOURCE,
    }


def _add_unique(out, seen, cand, want_dir):
    if cand is None or cand.is_symlink():
        return
    if want_dir and not cand.is_dir():
        return
    if not want_dir and not cand.is_file():
        return
    key = str(cand.resolve())
    if key not in seen:
        seen.add(key)
        out.append(cand)


class HostAdapter:
    name = 'antigravity'

    def __init__(self, args=None):
        self.app_data_dirs = _find_antigravity_app_data_dirs(getattr(args, 'app_data_dir', None))

    def profile(self):
        return {
            'name': self.name,
            'message_meta_key': MESSAGE_META_KEY,
            'supports_new_conversation': True,
        }

    def resolve_conversation(self, conv_id):
        return _resolve_antigravity_conversation(conv_id, self.app_data_dirs)

    def conversation_id_from_meta(self, meta):
        return meta.get('antigravity.google/conversation_id', '') if isinstance(meta, dict) else ''

    def quick_chat_backend(self):
        if (
            _is_local_ls_address(os.environ.get('ANTIGRAVITY_LS_ADDRESS', ''))
            and os.environ.get('ANTIGRAVITY_CSRF_TOKEN', '').strip()
        ):
            return 'conversation_service'
        return ''

    def create_conversation(self, prompt_text, title='', tags=None, model='flash'):
        return _call_conversation_create(prompt_text, title=title, tags=tags, model=model)

    def tool_ui_meta(self, title):
        return {
            'com.google.antigravity/ui': {
                'entrypoints': [
                    {'type': 'aux_pane', 'title': title},
                    {'type': 'global', 'title': title},
                ],
            },
        }

    def discovery_roots(self):
        """Return (plugin_roots, mcp_config_files) Antigravity keeps on disk."""
        roots, mcps, seen_r, seen_m = [], [], set(), set()
        gemini_dir = os.environ.get('ANTIGRAVITY_GEMINI_DIR', '').strip()
        if gemini_dir:
            gd = Path(gemini_dir).expanduser()
            _add_unique(roots, seen_r, gd / 'config' / 'plugins', True)
            _add_unique(mcps, seen_m, gd / 'antigravity' / 'mcp_config.json', False)
        app_data_dir = os.environ.get('ANTIGRAVITY_APP_DATA_DIR', '').strip()
        if app_data_dir:
            ad = Path(app_data_dir).expanduser()
            _add_unique(roots, seen_r, ad.parent / 'config' / 'plugins', True)
            _add_unique(mcps, seen_m, ad / 'mcp_config.json', False)
        raw_here = Path(os.path.abspath(__file__))
        if raw_here.parent.name == 'mcp' and raw_here.parent.parent.parent.name == 'plugins':
            raw_plugins = raw_here.parent.parent.parent
            _add_unique(roots, seen_r, raw_plugins, True)
            _add_unique(mcps, seen_m, raw_plugins.parent.parent / 'antigravity' / 'mcp_config.json', False)
        home_gemini = Path.home() / '.gemini'
        _add_unique(roots, seen_r, home_gemini / 'config' / 'plugins', True)
        _add_unique(mcps, seen_m, home_gemini / 'antigravity' / 'mcp_config.json', False)
        here = Path(__file__).resolve()
        if here.parent.name == 'mcp' and here.parent.parent.parent.name == 'plugins':
            sibling_plugins = here.parent.parent.parent
            _add_unique(roots, seen_r, sibling_plugins, True)
            _add_unique(mcps, seen_m, sibling_plugins.parent.parent / 'antigravity' / 'mcp_config.json', False)
        return roots, mcps

    def skills_dirs(self):
        out = []
        abs_self = Path(os.path.abspath(__file__))
        if len(abs_self.parents) >= 4:
            # Preserve profile symlink hierarchy to locate <profile>/.gemini/config/skills
            out.append(abs_self.parents[3] / 'skills')
        out.append(Path.home() / '.gemini' / 'config' / 'skills')
        return out
