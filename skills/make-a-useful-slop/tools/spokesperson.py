#!/usr/bin/env python3
"""Decoupled preference memory ("My Spokesperson") & memory-provider store for MAUS."""

import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path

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
})
LEARNING_STATES = frozenset({'unset', 'enabled', 'declined'})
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
    'lang',
    'lang_auto',
    'preference_learning',
    'studio_theme',
    'updated_at',
})
MAX_PREFS_BYTES = 4096


def default_config_dir():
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
        return None, '记忆后端配置必须是对象。'
    bad_keys = [
        k for k in raw
        if str(k).lower() in SECRET_LIKE_KEYS or str(k).lower() in FORBIDDEN_PREF_KEYS
    ]
    if bad_keys:
        return None, f'禁止在记忆后端配置中保存敏感或会话控制字段: {", ".join(sorted(bad_keys))}'
    mode = str(raw.get('mode', 'builtin')).strip()
    if mode not in MEMORY_PROVIDER_MODES:
        return None, '记忆后端模式仅支持 builtin 或 external。'
    raw_tid = raw.get('tool_id', '')
    if not isinstance(raw_tid, str):
        return None, '记忆工具 ID 必须是字符串。'
    tool_id = raw_tid.strip()
    if mode == 'external':
        if not tool_id or not SLUG_RE.fullmatch(tool_id):
            return None, '外接记忆插件需要先选择或登记一个有效的记忆工具 ID。'
    elif tool_id and not SLUG_RE.fullmatch(tool_id):
        return None, '非法的记忆工具 ID。'
    raw_tname = raw.get('tool_name', '')
    if not isinstance(raw_tname, str):
        return None, '记忆工具名称必须是字符串。'
    tool_name = re.sub(r'[\r\n\t]+', ' ', raw_tname).strip()[:80]
    if mode == 'builtin':
        return default_provider(), ''
    return {'mode': 'external', 'tool_id': tool_id, 'tool_name': tool_name or tool_id}, ''


def validate_entries(raw_habits):
    if not isinstance(raw_habits, list):
        return None, '个人偏好规则必须是数组。'
    if len(raw_habits) > 40:
        return None, '个人偏好规则最多保存 40 条。'
    cleaned = []
    seen_ids = set()
    for item in raw_habits:
        if not isinstance(item, dict):
            return None, '每条个人偏好规则必须是对象。'
        bad_pref = [k for k in item if str(k).lower() in FORBIDDEN_PREF_KEYS]
        if bad_pref:
            return None, f'禁止在个人偏好中持久化会话中断字段: {", ".join(sorted(bad_pref))}'
        bad_secret = [k for k in item if str(k).lower() in SECRET_LIKE_KEYS]
        if bad_secret:
            return None, f'禁止在个人偏好中保存密钥或凭据字段: {", ".join(sorted(bad_secret))}'
        hid = str(item.get('id', '')).strip()
        if not SLUG_RE.fullmatch(hid):
            return None, f'非法的偏好规则 ID "{hid}"（仅允许小写字母、数字和连字符）。'
        if hid in seen_ids:
            return None, f'重复的偏好规则 ID "{hid}"。'
        seen_ids.add(hid)
        trigger = str(item.get('trigger', '')).strip()
        if trigger not in HABIT_TRIGGERS:
            return None, f'无效的检查阶段 "{trigger}"（允许 report/ui/code/scope）。'
        rule = item.get('rule')
        if not isinstance(rule, str) or not rule.strip():
            return None, f'规则 "{hid}" 缺少具体规则说明。'
        rule_clean = re.sub(r'[\r\n\t]+', ' ', rule).strip()[:240]
        hint = item.get('user_phrase_hint', '')
        if not isinstance(hint, str):
            return None, f'规则 "{hid}" 的补充说明必须是字符串。'
        hint_clean = re.sub(r'[\r\n\t]+', ' ', hint).strip()[:160]
        action = str(item.get('action', 'auto_precheck_rework')).strip()
        if action != 'auto_precheck_rework':
            return None, f'规则 "{hid}" 只支持 action=auto_precheck_rework。'
        enabled = item.get('enabled', True)
        if not isinstance(enabled, bool):
            return None, f'规则 "{hid}" 的 enabled 必须是布尔值。'
        source = str(item.get('source', 'manual')).strip()
        if source not in HABIT_SOURCES:
            return None, f'规则 "{hid}" 的 source 无效。'
        cleaned.append({
            'id': hid,
            'trigger': trigger,
            'rule': rule_clean,
            'user_phrase_hint': hint_clean,
            'action': action,
            'enabled': enabled,
            'source': source,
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
        return None, '拒绝写入符号链接配置文件。'
    cleaned, err = validate_entries(habits)
    if cleaned is None:
        return None, err
    if memory_provider is None:
        existing = read_global_doc(habits_path)
        prov = existing['memory_provider']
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
        return None, '项目路径无效或包含不安全的符号链接，无法写入项目偏好。'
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
    for candidate in sorted(candidates, key=len, reverse=True):
        clean = clean.replace(candidate + '/', '')
        clean = clean.replace(candidate + '\\', '')
        clean = clean.replace(candidate, '当前项目')
    repo_name = Path(resolved_ws or raw_ws).name.strip()
    if repo_name and len(repo_name) >= 3:
        escaped = re.escape(repo_name)
        clean = re.sub(rf'([「『"\'`]\s*){escaped}(\s*[」』"\'`])', '当前项目', clean, flags=re.IGNORECASE)
        clean = re.sub(rf'(?<![A-Za-z0-9_.-]){escaped}(?![A-Za-z0-9_.-])', '当前项目', clean, flags=re.IGNORECASE)
    clean = re.sub(r'(当前项目){2,}', '当前项目', clean)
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


def promote_to_global(
    habits_path,
    workspace_path,
    habit_id,
    rule=None,
    user_phrase_hint=None,
    remove_from_project=False,
):
    proj_doc = read_project_doc(workspace_path)
    target = next((h for h in proj_doc['habits'] if h.get('id') == habit_id), None)
    if target is None:
        return None, f'未在当前项目中找到偏好规则 "{habit_id}"。'
    next_rule = strip_project_specifics(target['rule'], workspace_path) if rule is None else str(rule).strip()
    if not next_rule:
        return None, '升级为全局通用时，规则内容不能为空。'
    if user_phrase_hint is None:
        next_hint = strip_project_specifics(target.get('user_phrase_hint', ''), workspace_path)
    else:
        next_hint = str(user_phrase_hint).strip()

    global_doc = read_global_doc(habits_path)
    existing_ids = {h['id'] for h in global_doc['habits']}
    new_id = _next_unique_id(target['id'], existing_ids)
    promoted = {
        'id': new_id,
        'trigger': target['trigger'],
        'rule': next_rule[:240],
        'user_phrase_hint': next_hint[:160],
        'action': 'auto_precheck_rework',
        'enabled': bool(target.get('enabled', True)),
        'source': 'promoted_from_project',
    }
    saved_global, err = write_global_doc(habits_path, [*global_doc['habits'], promoted])
    if saved_global is None:
        return None, err
    if remove_from_project:
        remaining = [h for h in proj_doc['habits'] if h.get('id') != habit_id]
        saved_proj, p_err = write_project_doc(workspace_path, remaining)
        if saved_proj is None:
            return None, p_err
    return {'promoted_id': new_id, 'global_doc': saved_global}, ''


def _resolve_config_arg(raw_path, default_fn):
    """Resolve parent directory while keeping the leaf filename un-resolved so is_symlink() stays intact."""
    if not raw_path:
        return default_fn()
    p = Path(raw_path).expanduser()
    return p.parent.resolve() / p.name


def _read_prefs_learning(prefs_path):
    if not prefs_path.is_file() or prefs_path.is_symlink():
        return 'unset'
    try:
        if prefs_path.stat().st_size > MAX_PREFS_BYTES:
            return 'unset'
        data = json.loads(prefs_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return 'unset'
    val = data.get('preference_learning', 'unset') if isinstance(data, dict) else 'unset'
    return val if val in LEARNING_STATES else 'unset'


def _write_prefs_learning(prefs_path, status):
    if status not in LEARNING_STATES:
        return 'preference_learning 仅支持 unset / enabled / declined。'
    if prefs_path.is_symlink():
        return '拒绝写入符号链接 prefs.json。'
    data = {}
    if prefs_path.is_file() and not prefs_path.is_symlink():
        try:
            if prefs_path.stat().st_size <= MAX_PREFS_BYTES:
                loaded = json.loads(prefs_path.read_text(encoding='utf-8'))
                if isinstance(loaded, dict):
                    data = {k: v for k, v in loaded.items() if k in ALLOWED_PREFS_KEYS}
        except (OSError, json.JSONDecodeError):
            data = {}
    data['preference_learning'] = status
    data['updated_at'] = datetime.date.today().isoformat()
    raw_text = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    if len(raw_text.encode('utf-8')) > MAX_PREFS_BYTES:
        return 'prefs.json 超出 4096 字节上限，请精简字段。'
    _atomic_write_text(prefs_path, raw_text)
    return ''


def main(argv=None):
    parser = argparse.ArgumentParser(description='MAUS Spokesperson preference memory store')
    parser.add_argument('--habits', default=None, help='Override global habits.json path')
    parser.add_argument('--prefs', default=None, help='Override prefs.json path')
    parser.add_argument('--workspace', default='', help='Workspace repository path')
    sub = parser.add_subparsers(dest='cmd', required=True)

    sub.add_parser('show', help='Print global + project preferences and config JSON')

    p_add = sub.add_parser('add', help='Add a global or project preference rule')
    p_add.add_argument('--scope', choices=('global', 'project'), required=True)
    p_add.add_argument('--id', default='')
    p_add.add_argument('--trigger', choices=sorted(HABIT_TRIGGERS), default='report')
    p_add.add_argument('--rule', required=True)
    p_add.add_argument('--hint', default='')
    p_add.add_argument('--source', choices=sorted(HABIT_SOURCES), default='learned_in_chat')

    p_prom = sub.add_parser('promote', help='Promote a project preference into global habits.json')
    p_prom.add_argument('--id', required=True)
    p_prom.add_argument('--rule', default=None)
    p_prom.add_argument('--hint', default=None)
    p_prom.add_argument('--remove', action='store_true')

    p_learn = sub.add_parser('set-learning', help='Set preference_learning in prefs.json')
    p_learn.add_argument('status', choices=sorted(LEARNING_STATES))

    p_prov = sub.add_parser('set-provider', help='Set memory_provider in habits.json')
    p_prov.add_argument('--mode', choices=sorted(MEMORY_PROVIDER_MODES), required=True)
    p_prov.add_argument('--tool-id', default='')
    p_prov.add_argument('--tool-name', default='')

    args = parser.parse_args(argv)
    habits_path = _resolve_config_arg(args.habits, default_habits_path)
    prefs_path = _resolve_config_arg(args.prefs, default_prefs_path)

    if args.cmd == 'show':
        out = {
            'preference_learning': _read_prefs_learning(prefs_path),
            'global': read_global_doc(habits_path),
            'project': read_project_doc(args.workspace),
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == 'add':
        raw_slug = re.sub(r'[^a-z0-9-]+', '-', (args.id or f'{args.trigger}-pref').lower()).strip('-')[:36] or 'pref'
        doc = read_global_doc(habits_path) if args.scope == 'global' else read_project_doc(args.workspace)
        existing_ids = {h['id'] for h in doc['habits']}
        next_id = _next_unique_id(raw_slug, existing_ids)
        rule_text = strip_project_specifics(args.rule, args.workspace) if args.scope == 'global' else args.rule
        entry = {
            'id': next_id,
            'trigger': args.trigger,
            'rule': rule_text,
            'user_phrase_hint': args.hint,
            'action': 'auto_precheck_rework',
            'enabled': True,
            'source': args.source,
        }
        if args.scope == 'global':
            saved, err = write_global_doc(habits_path, [*doc['habits'], entry])
        else:
            saved, err = write_project_doc(args.workspace, [*doc['habits'], entry])
        if err:
            print(err, file=sys.stderr)
            return 1
        print(json.dumps({'ok': True, 'id': next_id, 'doc': saved}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == 'promote':
        res, err = promote_to_global(
            habits_path,
            args.workspace,
            args.id,
            rule=args.rule,
            user_phrase_hint=args.hint,
            remove_from_project=args.remove,
        )
        if err:
            print(err, file=sys.stderr)
            return 1
        print(json.dumps({'ok': True, **res}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == 'set-learning':
        err = _write_prefs_learning(prefs_path, args.status)
        if err:
            print(err, file=sys.stderr)
            return 1
        print(json.dumps({'ok': True, 'preference_learning': args.status}, ensure_ascii=False))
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
