#!/usr/bin/env python3
"""Decoupled preference memory ("My Spokesperson") & memory-provider store for MAUS."""

import argparse
import datetime
import importlib
import json
import os
import re
import sys
from pathlib import Path

_SKILL = Path(__file__).resolve().parent.parent
sys.path += [str(_SKILL / 'guardrails'), str(_SKILL / 'resources/guardrails')]
msg = importlib.import_module('messages').msg


sys.dont_write_bytecode = True

GLOBAL_SCHEMA = 'maus-habits-1'
PROJECT_SCHEMA = 'maus-project-prefs-1'
SLUG_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,39}$')
HABIT_TRIGGERS = frozenset({'report', 'ui', 'code', 'scope'})
HABIT_SOURCES = frozenset({
    'manual',
    'captured_from_rejection',
    'learned_in_chat',
    'promoted_from_project',
    'auto_promoted',
})
HABIT_SCALES = frozenset({'any', 'light', 'standard', 'strict'})
HABIT_TAG_RE = re.compile(r'^[a-z0-9][a-z0-9_-]{0,23}$')
MEMORY_PROVIDER_MODES = frozenset({'builtin', 'external'})
FORBIDDEN_PREF_KEYS = frozenset({
    'interruption',
    'interrupt',
    'interrupt_mode',
    'cadence',
    'sleep_mode',
    'unattended',
    'quiet_mode',
})
SECRET_LIKE_KEYS = frozenset({
    'api_key', 'apikey', 'token', 'secret', 'password',
    'authorization', 'cookie', 'access_token', 'private_key',
})
ALLOWED_PREFS_KEYS = frozenset({
    'report',
    'ask',
    'ambition',
    'preferred_harness',
    'branch_policy',
    'auto_commit_non_main',
    'lang',
    'lang_auto',
    'studio_theme',
    'reframe',
    'updated_at',
})
AMBITION_MODES = frozenset({'base', 'boost', 'wild'})
HARNESS_CHOICES = frozenset({'auto', 'claude', 'codex', 'antigravity'})
BRANCH_POLICIES = frozenset({'off', 'major', 'always'})
REFRAME_SHOWS = ('hidden', 'line', 'confirm')


def clean_reframe(raw):
    """Validate the intent-translation setting; return (value, error)."""
    if not isinstance(raw, dict):
        return None, msg('prefs.reframe_object')
    # Saved prefs and exported profiles may still hold the retired when/depth knobs and show=tail.
    if set(raw) - {'on', 'show', 'when', 'depth'}:
        return None, msg('prefs.reframe_unknown')
    on, show = raw.get('on', False), raw.get('show', 'line')
    if not isinstance(on, bool):
        return None, msg('prefs.reframe_bool')
    if show == 'tail':
        show = 'line'
    if show not in REFRAME_SHOWS:
        return None, msg('prefs.reframe_show', options=' / '.join(REFRAME_SHOWS))
    return {'on': on, 'show': show}, ''


MAX_PREFS_BYTES = 4096


def default_config_dir():
    """Return MAUS global config dir, honoring MAUS_CONFIG_DIR when absolute."""
    override = os.environ.get('MAUS_CONFIG_DIR', '').strip()
    if override and os.path.isabs(override):
        return Path(override)
    cfg_home = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(cfg_home) / 'make-a-useful-slop'


def default_habits_path():
    return default_config_dir() / 'habits.json'


def default_prefs_path():
    return default_config_dir() / 'prefs.json'


def default_provider():
    return {'mode': 'builtin', 'tool_id': '', 'tool_name': ''}


def _atomic_write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'.{path.name}.{os.getpid()}.tmp')
    try:
        tmp.write_text(text, encoding='utf-8')
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def damaged(path):
    """True when a saved file exists but is not JSON. Writing over it would lose what the user may still repair."""
    if not path.is_file():
        return False
    try:
        json.loads(path.read_text(encoding='utf-8'))
    except ValueError:
        return True
    return False


def project_prefs_path(workspace_path):
    """Return safe `<repo>/.maus/preferences.json` path or None if workspace/path is invalid or symlinked."""
    if not workspace_path or not isinstance(workspace_path, str) or not workspace_path.strip():
        return None
    raw_ws = Path(workspace_path).expanduser()
    if raw_ws.is_symlink() or not raw_ws.is_dir():
        return None
    ws_resolved = raw_ws.resolve()
    maus_dir = ws_resolved / '.maus'
    if maus_dir.is_symlink():
        return None
    if maus_dir.exists() and not maus_dir.is_dir():
        return None
    prefs_file = maus_dir / 'preferences.json'
    if prefs_file.is_symlink():
        return None
    try:
        maus_dir.resolve().relative_to(ws_resolved)
    except (OSError, ValueError):
        return None
    return prefs_file


def normalize_memory_provider(raw):
    if raw is None:
        return default_provider(), ''
    if not isinstance(raw, dict):
        return None, msg('prefs.memory_object')
    bad_keys = [
        k for k in raw
        if str(k).lower() in SECRET_LIKE_KEYS or str(k).lower() in FORBIDDEN_PREF_KEYS
    ]
    if bad_keys:
        return None, msg('prefs.memory_forbidden', keys=", ".join(sorted(bad_keys)))
    mode = str(raw.get('mode', 'builtin')).strip()
    if mode not in MEMORY_PROVIDER_MODES:
        return None, msg('prefs.memory_mode')
    raw_tid = raw.get('tool_id', '')
    if not isinstance(raw_tid, str):
        return None, msg('prefs.memory_id_string')
    tool_id = raw_tid.strip()
    if mode == 'external':
        if not tool_id or not SLUG_RE.fullmatch(tool_id):
            return None, msg('prefs.memory_id_needed')
    elif tool_id and not SLUG_RE.fullmatch(tool_id):
        return None, msg('prefs.memory_id_invalid')
    raw_tname = raw.get('tool_name', '')
    if not isinstance(raw_tname, str):
        return None, msg('prefs.memory_name_string')
    tool_name = re.sub(r'[\r\n\t]+', ' ', raw_tname).strip()[:80]
    if mode == 'builtin':
        return default_provider(), ''
    return {'mode': 'external', 'tool_id': tool_id, 'tool_name': tool_name or tool_id}, ''


def _reject_forbidden_item_keys(item, label=None):
    bad_pref = [k for k in item if str(k).lower() in FORBIDDEN_PREF_KEYS]
    if bad_pref:
        return msg('prefs.session_keys', label=label or msg('prefs.label'), keys=", ".join(sorted(bad_pref)))
    bad_secret = [k for k in item if str(k).lower() in SECRET_LIKE_KEYS]
    if bad_secret:
        return msg('prefs.secret_keys', label=label or msg('prefs.label'), keys=", ".join(sorted(bad_secret)))
    return ''


def _normalize_tags(raw_tags, owner_id=''):
    if raw_tags is None:
        return [], ''
    if not isinstance(raw_tags, list):
        return None, msg('prefs.tags_array', id=owner_id)
    out = []
    seen = set()
    for raw in raw_tags:
        if not isinstance(raw, str):
            return None, msg('prefs.tag_string', id=owner_id)
        tag = raw.strip().lower()
        if not tag:
            continue
        if not HABIT_TAG_RE.fullmatch(tag):
            return None, msg('prefs.tag_invalid', id=owner_id, tag=raw)
        if tag not in seen:
            seen.add(tag)
            out.append(tag)
        if len(out) >= 6:
            break
    return out, ''


def _normalize_scale(raw_scale, owner_id=''):
    if raw_scale is None or raw_scale == '':
        return 'any', ''
    scale = str(raw_scale).strip()
    if scale not in HABIT_SCALES:
        return None, msg('prefs.scale_invalid', id=owner_id, scale=scale)
    return scale, ''


def validate_entries(raw_habits):
    if not isinstance(raw_habits, list):
        return None, msg('prefs.rules_array')
    if len(raw_habits) > 40:
        return None, msg('prefs.rules_limit')
    cleaned = []
    seen_ids = set()
    for item in raw_habits:
        if not isinstance(item, dict):
            return None, msg('prefs.rule_object')
        key_err = _reject_forbidden_item_keys(item)
        if key_err:
            return None, key_err
        hid = str(item.get('id', '')).strip()
        if not SLUG_RE.fullmatch(hid):
            return None, msg('prefs.rule_id', id=hid)
        if hid in seen_ids:
            return None, msg('prefs.rule_twice', id=hid)
        seen_ids.add(hid)
        trigger = str(item.get('trigger', '')).strip()
        if trigger not in HABIT_TRIGGERS:
            return None, msg('prefs.trigger', trigger=trigger)
        rule = item.get('rule')
        if not isinstance(rule, str) or not rule.strip():
            return None, msg('prefs.rule_empty', id=hid)
        rule_clean = re.sub(r'[\r\n\t]+', ' ', rule).strip()[:240]
        hint = item.get('user_phrase_hint', '')
        if not isinstance(hint, str):
            return None, msg('prefs.rule_note', id=hid)
        hint_clean = re.sub(r'[\r\n\t]+', ' ', hint).strip()[:160]
        action = str(item.get('action', 'auto_precheck_rework')).strip()
        if action != 'auto_precheck_rework':
            return None, msg('prefs.rule_action', id=hid)
        enabled = item.get('enabled', True)
        if not isinstance(enabled, bool):
            return None, msg('prefs.rule_enabled', id=hid)
        source = str(item.get('source', 'manual')).strip()
        if source not in HABIT_SOURCES:
            return None, msg('prefs.rule_source', id=hid)
        tags, tag_err = _normalize_tags(item.get('tags'), hid)
        if tags is None:
            return None, tag_err
        scale, scale_err = _normalize_scale(item.get('scale'), hid)
        if scale is None:
            return None, scale_err
        cleaned.append({
            'id': hid,
            'trigger': trigger,
            'rule': rule_clean,
            'user_phrase_hint': hint_clean,
            'action': action,
            'enabled': enabled,
            'source': source,
            'tags': tags,
            'scale': scale,
        })
    return cleaned, ''


def read_global_doc(habits_path):
    base = {
        'schema': GLOBAL_SCHEMA,
        'habits': [],
        'memory_provider': default_provider(),
        'updated_at': '',
    }
    if not habits_path or not habits_path.is_file() or habits_path.is_symlink():
        return base
    try:
        data = json.loads(habits_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return base
    if not isinstance(data, dict):
        return base
    valid, _err = validate_entries(data.get('habits', []))
    if valid is None:
        return base
    prov, p_err = normalize_memory_provider(data.get('memory_provider'))
    out = dict(base)
    out['habits'] = valid
    if prov is not None and not p_err:
        out['memory_provider'] = prov
    if isinstance(data.get('updated_at'), str):
        out['updated_at'] = data['updated_at']
    return out


def write_global_doc(habits_path, habits, memory_provider=None):
    if habits_path.is_symlink():
        return None, msg('prefs.symlink')
    if damaged(habits_path):
        return None, msg('prefs.damaged', file=habits_path.name)
    cleaned, err = validate_entries(habits)
    if cleaned is None:
        return None, err
    if memory_provider is None:
        prov = read_global_doc(habits_path)['memory_provider']
    else:
        prov, p_err = normalize_memory_provider(memory_provider)
        if prov is None:
            return None, p_err
    payload = {
        'schema': GLOBAL_SCHEMA,
        'memory_provider': prov,
        'habits': cleaned,
        'updated_at': datetime.date.today().isoformat(),
    }
    _atomic_write_text(habits_path, json.dumps(payload, ensure_ascii=False, indent=2) + '\n')
    return payload, ''


def read_project_doc(workspace_path):
    base = {'schema': PROJECT_SCHEMA, 'habits': [], 'updated_at': ''}
    prefs_file = project_prefs_path(workspace_path)
    if not prefs_file or not prefs_file.is_file() or prefs_file.is_symlink():
        return base
    try:
        data = json.loads(prefs_file.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return base
    if not isinstance(data, dict):
        return base
    valid, _err = validate_entries(data.get('habits', []))
    if valid is None:
        return base
    out = dict(base)
    out['habits'] = valid
    if isinstance(data.get('updated_at'), str):
        out['updated_at'] = data['updated_at']
    return out


def write_project_doc(workspace_path, habits):
    prefs_file = project_prefs_path(workspace_path)
    if prefs_file is None:
        return None, msg('prefs.project_path')
    if damaged(prefs_file):
        return None, msg('prefs.damaged', file=prefs_file.name)
    cleaned, err = validate_entries(habits)
    if cleaned is None:
        return None, err
    payload = {
        'schema': PROJECT_SCHEMA,
        'habits': cleaned,
        'updated_at': datetime.date.today().isoformat(),
    }
    _atomic_write_text(prefs_file, json.dumps(payload, ensure_ascii=False, indent=2) + '\n')
    return payload, ''


def strip_project_specifics(text, workspace_path=''):
    """Strip workspace path (including macOS /var <-> /private/var aliases) and repo name when promoting to global."""
    clean = re.sub(r'[\r\n\t]+', ' ', str(text or '')).strip()
    if not clean or not workspace_path:
        return clean[:240]
    raw_ws = str(workspace_path).strip().rstrip('/\\')
    resolved_ws = str(Path(workspace_path).expanduser().resolve()).rstrip('/\\')
    candidates = set()
    for base in (resolved_ws, raw_ws):
        if not base:
            continue
        candidates.add(base)
        for prefix in ('/private/var/', '/private/tmp/', '/private/etc/'):
            if base.startswith(prefix) or base == prefix.rstrip('/'):
                candidates.add(base[len('/private'):])
        for prefix in ('/var/', '/tmp/', '/etc/'):
            if base.startswith(prefix) or base == prefix.rstrip('/'):
                candidates.add('/private' + base)
    here = msg('prefs.this_project')
    for candidate in sorted(candidates, key=len, reverse=True):
        clean = clean.replace(candidate + '/', '')
        clean = clean.replace(candidate + '\\', '')
        clean = clean.replace(candidate, here)
    repo_name = Path(resolved_ws or raw_ws).name.strip()
    if repo_name and len(repo_name) >= 3:
        escaped = re.escape(repo_name)
        clean = re.sub(rf'([「『"\'`]\s*){escaped}(\s*[」』"\'`])', here, clean, flags=re.IGNORECASE)
        clean = re.sub(rf'(?<![A-Za-z0-9_.-]){escaped}(?![A-Za-z0-9_.-])', here, clean, flags=re.IGNORECASE)
    clean = re.sub(rf'{re.escape(here)}(?:\s*{re.escape(here)})+', here, clean)
    clean = re.sub(r'\s{2,}', ' ', clean).strip()
    return clean[:240]


def _next_unique_id(base_id, existing_ids):
    cand = base_id if SLUG_RE.fullmatch(base_id) else 'pref'
    if cand not in existing_ids:
        return cand
    prefix = cand[:34].rstrip('-') or 'pref'
    idx = 2
    while True:
        attempt = f'{prefix}-{idx}'[:40]
        if attempt not in existing_ids:
            return attempt
        idx += 1


def _append_active_habit(
    habits_path,
    *,
    scope='global',
    workspace_path='',
    raw_id='',
    trigger='code',
    rule='',
    hint='',
    tags=None,
    scale='any',
    source='learned_in_chat',
):
    """Append a validated habit entry to global habits.json or project .maus/preferences.json."""
    if trigger not in HABIT_TRIGGERS:
        return None, msg('prefs.trigger', trigger=trigger)
    clean_tags, tag_err = _normalize_tags(tags, raw_id or trigger)
    if clean_tags is None:
        return None, tag_err
    clean_scale, scale_err = _normalize_scale(scale, raw_id or trigger)
    if clean_scale is None:
        return None, scale_err
    target_scope = 'project' if scope == 'project' and project_prefs_path(workspace_path) is not None else 'global'
    doc = read_global_doc(habits_path) if target_scope == 'global' else read_project_doc(workspace_path)
    existing_ids = {h['id'] for h in doc['habits']}
    raw_slug = re.sub(r'[^a-z0-9-]+', '-', (raw_id or f'{trigger}-pref').lower()).strip('-')[:36] or 'pref'
    next_id = _next_unique_id(raw_slug, existing_ids)
    rule_text = strip_project_specifics(rule, workspace_path) if target_scope == 'global' else str(rule or '').strip()
    hint_text = strip_project_specifics(hint, workspace_path) if target_scope == 'global' else str(hint or '').strip()
    entry = {
        'id': next_id,
        'trigger': trigger,
        'rule': rule_text,
        'user_phrase_hint': hint_text,
        'action': 'auto_precheck_rework',
        'enabled': True,
        'source': source,
        'tags': clean_tags,
        'scale': clean_scale,
    }
    if target_scope == 'global':
        saved, err = write_global_doc(habits_path, [*doc['habits'], entry])
    else:
        saved, err = write_project_doc(workspace_path, [*doc['habits'], entry])
    if saved is None:
        return None, err
    return {'id': next_id, 'scope': target_scope, 'doc': saved}, ''


def remove_habit(habits_path, habit_id, *, scope='global', workspace_path=''):
    """Delete an active habit by id."""
    hid = str(habit_id or '').strip()
    if not hid:
        return None, msg('prefs.delete_which')
    if scope == 'project':
        proj_doc = read_project_doc(workspace_path)
        remaining = [h for h in proj_doc['habits'] if h.get('id') != hid]
        if len(remaining) == len(proj_doc['habits']):
            return None, msg('prefs.not_in_project', id=hid)
        saved, err = write_project_doc(workspace_path, remaining)
        return ({'removed_id': hid, 'removed_from': 'project', 'doc': saved}, '') if saved else (None, err)
    if habits_path.is_symlink():
        return None, msg('prefs.symlink')
    global_doc = read_global_doc(habits_path)
    rem_habits = [h for h in global_doc['habits'] if h.get('id') != hid]
    if len(rem_habits) == len(global_doc['habits']):
        return None, msg('prefs.not_in_global', id=hid)
    saved, err = write_global_doc(habits_path, rem_habits)
    return ({'removed_id': hid, 'removed_from': 'global', 'doc': saved}, '') if saved else (None, err)


def _resolve_config_arg(raw_path, default_fn):
    """Resolve parent directory while keeping the leaf filename un-resolved so is_symlink() stays intact."""
    if not raw_path:
        return default_fn()
    p = Path(raw_path).expanduser()
    return p.parent.resolve() / p.name


def main(argv=None):
    parser = argparse.ArgumentParser(description='MAUS Spokesperson preference memory store')
    parser.add_argument('--habits', default=None, help='Override global habits.json path')
    parser.add_argument('--workspace', default='', help='Workspace repository path')
    sub = parser.add_subparsers(dest='cmd', required=True)

    sub.add_parser('show', help='Print global + project preferences and config JSON')

    p_add = sub.add_parser('add', help='Add a global or project preference rule')
    p_add.add_argument('--scope', choices=('global', 'project'), required=True)
    p_add.add_argument('--id', default='')
    p_add.add_argument('--trigger', choices=sorted(HABIT_TRIGGERS), default='report')
    p_add.add_argument('--rule', required=True)
    p_add.add_argument('--hint', default='')
    p_add.add_argument('--tags', default='', help='Comma-separated tags, e.g. docs,frontend')
    p_add.add_argument('--scale', choices=sorted(HABIT_SCALES), default='any')
    p_add.add_argument('--source', choices=sorted(HABIT_SOURCES), default='learned_in_chat')

    p_prov = sub.add_parser('set-provider', help='Set memory_provider in habits.json')
    p_prov.add_argument('--mode', choices=sorted(MEMORY_PROVIDER_MODES), required=True)
    p_prov.add_argument('--tool-id', default='')
    p_prov.add_argument('--tool-name', default='')

    p_rm = sub.add_parser('remove', help='Remove an active habit by ID')
    p_rm.add_argument('--id', required=True)
    p_rm.add_argument('--scope', choices=('global', 'project'), default='global')

    args = parser.parse_args(argv)
    habits_path = _resolve_config_arg(args.habits, default_habits_path)

    if args.cmd == 'show':
        out = {
            'global': read_global_doc(habits_path),
            'project': read_project_doc(args.workspace),
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == 'add':
        tag_list = [t.strip() for t in args.tags.split(',') if t.strip()] if args.tags else []
        res, err = _append_active_habit(
            habits_path,
            scope=args.scope,
            workspace_path=args.workspace,
            raw_id=args.id,
            trigger=args.trigger,
            rule=args.rule,
            hint=args.hint,
            tags=tag_list,
            scale=args.scale,
            source=args.source,
        )
        if err:
            print(err, file=sys.stderr)
            return 1
        print(json.dumps({'ok': True, **res}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == 'remove':
        res, err = remove_habit(habits_path, args.id, scope=args.scope, workspace_path=args.workspace)
        if err:
            print(err, file=sys.stderr)
            return 1
        print(json.dumps({'ok': True, **res}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == 'set-provider':
        doc = read_global_doc(habits_path)
        saved, err = write_global_doc(
            habits_path,
            doc['habits'],
            memory_provider={'mode': args.mode, 'tool_id': args.tool_id, 'tool_name': args.tool_name},
        )
        if err:
            print(err, file=sys.stderr)
            return 1
        print(json.dumps({'ok': True, 'memory_provider': saved['memory_provider']}, ensure_ascii=False))
        return 0

    return 2


if __name__ == '__main__':
    raise SystemExit(main())
