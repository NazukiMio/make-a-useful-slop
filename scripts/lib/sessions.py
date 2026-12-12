"""Small, per-conversation activity records. Never store messages or tool arguments."""
import hashlib
import json
import os
import tempfile
import time
from pathlib import Path

LABELS = {'claude': 'Claude Code', 'codex': 'Codex', 'antigravity': 'Antigravity',
          'antigravity-official': 'Antigravity Official'}
TTL = 30 * 60


def record(core, harness, event, cwd):
    name = event.get('hook_event_name') or event.get('hookEventName')
    sid = event.get('conversationId') or event.get('session_id')
    if not isinstance(sid, str) or not sid or name not in (
            'SessionStart', 'PreInvocation', 'PreToolUse', 'UserPromptSubmit', 'Stop'):
        return
    try:
        folder = core.config_dir() / 'sessions'
        if folder.is_symlink():
            return
        key = hashlib.sha256(sid.encode()).hexdigest()[:32]
        dest = folder / f'{harness}-{key}.json'
        if name == 'Stop':
            dest.unlink(missing_ok=True)
            return
        if not cwd or not Path(cwd).is_dir():
            return
        path = core.git_root(Path(cwd)) or Path(cwd).resolve()
        if path == path.parent or path == Path.home().resolve():
            return
        data = {'workspace_path': str(path), 'harness': harness, 'session_id': key,
                'phase': 'started' if name == 'SessionStart' else 'running', 'updated_at': time.time()}
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.NamedTemporaryFile('w', dir=folder, delete=False) as tmp:
            json.dump(data, tmp)
        os.replace(tmp.name, dest)
    except (OSError, ValueError, TypeError):
        return  # Activity reporting must not change hook decisions.


def active(config):
    folder = config / 'sessions'
    result = {}
    if folder.is_symlink():
        return result
    now = time.time()
    for path in folder.glob('*.json'):
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 16384:
                continue
            data = json.loads(path.read_text())
            if not isinstance(data, dict) or not 0 <= now - data['updated_at'] < TTL:
                continue
            if isinstance(data.get('workspace_path'), str) and data.get('phase') in ('running', 'started'):
                result.setdefault(data['workspace_path'], set()).add(LABELS[data['harness']])
        except (OSError, ValueError, TypeError, KeyError):
            continue
    return {path: sorted(labels) for path, labels in result.items()}
