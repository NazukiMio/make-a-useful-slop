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
    'auto_promoted',
})
CANONICAL_LEARNING_MODES = frozenset({'unset', 'off', 'ask', 'silent_promote', 'silent_wait'})
LEARNING_STATES = CANONICAL_LEARNING_MODES | frozenset({'enabled', 'declined'})
HABIT_SCALES = frozenset({'any', 'light', 'standard', 'strict'})
HABIT_TAG_RE = re.compile(r'^[a-z0-9][a-z0-9_-]{0,23}$')
DEFAULT_PROMOTE_THRESHOLD = 3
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
    'dev_debug',
    'lang',
    'lang_auto',
    'preference_learning',
    'studio_theme',
    'reframe',
    'updated_at',
})
AMBITION_MODES = frozenset({'base', 'boost', 'wild'})
HARNESS_CHOICES = frozenset({'auto', 'claude', 'codex', 'antigravity'})
BRANCH_POLICIES = frozenset({'off', 'major', 'always'})
REFRAME_CHOICES = {
    'when': ('asked', 'repeat', 'vague', 'always'),
    'depth': ('term', 'why', 'near'),
    'show': ('tail', 'confirm'),
}


def clean_reframe(raw):
    """Validate the intent-translation setting; return (value, error)."""
    if not isinstance(raw, dict):
        return None, '意图转译设置必须是对象。'
    if set(raw) - {'on', 'when', 'depth', 'show'}:
        return None, '意图转译设置含未知字段。'
    out = {'on': raw.get('on', False)}
    if not isinstance(out['on'], bool):
        return None, '意图转译开关必须是布尔值。'
    for key, choices in REFRAME_CHOICES.items():
        val = raw.get(key, choices[1] if key != 'show' else 'tail')
        if val not in choices:
            return None, f'意图转译的 {key} 只能是 ' + ' / '.join(choices) + '。'
        out[key] = val
    return out, ''
MAX_PREFS_BYTES = 4096


def default_config_dir():
    """Return MAUS global config dir, honoring MAUS_CONFIG_DIR when absolute."""
    override = os.environ.get('MAUS_CONFIG_DIR', '').strip()
    if override and os.path.isabs(override):
        return Path(override)
    cfg_home = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(cfg_home) / 'make-a-useful-slop'


def canonical_learning_mode(raw):
    """Map raw prefs.json preference_learning (including legacy values) to canonical mode."""
    val = str(raw or 'unset').strip()
    if val == 'enabled':
        return 'ask'
    if val == 'declined':
        return 'off'
    return val if val in CANONICAL_LEARNING_MODES else 'unset'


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


def _reject_forbidden_item_keys(item, label='个人偏好'):
    bad_pref = [k for k in item if str(k).lower() in FORBIDDEN_PREF_KEYS]
    if bad_pref:
        return f'禁止在{label}中持久化会话中断字段: {", ".join(sorted(bad_pref))}'
    bad_secret = [k for k in item if str(k).lower() in SECRET_LIKE_KEYS]
    if bad_secret:
        return f'禁止在{label}中保存密钥或凭据字段: {", ".join(sorted(bad_secret))}'
    return ''


def _normalize_tags(raw_tags, owner_id=''):
    if raw_tags is None:
        return [], ''
    if not isinstance(raw_tags, list):
        return None, f'条目 "{owner_id}" 的 tags 必须是数组。'
    out = []
    seen = set()
    for raw in raw_tags:
        if not isinstance(raw, str):
            return None, f'条目 "{owner_id}" 的标签必须是字符串。'
        tag = raw.strip().lower()
        if not tag:
            continue
        if not HABIT_TAG_RE.fullmatch(tag):
            return None, f'条目 "{owner_id}" 的标签 "{raw}" 格式无效（仅允许小写字母、数字、- 和 _）。'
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
        return None, f'条目 "{owner_id}" 的适用量级 "{scale}" 无效（允许 any/light/standard/strict）。'
    return scale, ''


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
        key_err = _reject_forbidden_item_keys(item, '个人偏好')
        if key_err:
            return None, key_err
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


def validate_candidates(raw_candidates):
    """Validate silent-observation candidate entries stored alongside habits."""
    if raw_candidates is None:
        return [], ''
    if not isinstance(raw_candidates, list):
        return None, '待确认候选规则必须是数组。'
    if len(raw_candidates) > 30:
        return None, '待确认候选规则最多保存 30 条。'
    cleaned = []
    seen_ids = set()
    today = datetime.date.today().isoformat()
    for item in raw_candidates:
        if not isinstance(item, dict):
            return None, '每条候选规则必须是对象。'
        key_err = _reject_forbidden_item_keys(item, '候选规则')
        if key_err:
            return None, key_err
        cid = str(item.get('id', '')).strip()
        if not SLUG_RE.fullmatch(cid):
            return None, f'非法的候选规则 ID "{cid}"。'
        if cid in seen_ids:
            return None, f'重复的候选规则 ID "{cid}"。'
        seen_ids.add(cid)
        trigger = str(item.get('trigger', 'code') or 'code').strip()
        if trigger not in HABIT_TRIGGERS:
            return None, f'无效的检查阶段 "{trigger}"（允许 report/ui/code/scope）。'
        rule = item.get('rule')
        if not isinstance(rule, str) or not rule.strip():
            return None, f'候选规则 "{cid}" 缺少具体规则说明。'
        rule_clean = re.sub(r'[\r\n\t]+', ' ', rule).strip()[:240]
        tags, tag_err = _normalize_tags(item.get('tags'), cid)
        if tags is None:
            return None, tag_err
        scale, scale_err = _normalize_scale(item.get('scale'), cid)
        if scale is None:
            return None, scale_err
        scope = str(item.get('scope', 'global') or 'global').strip()
        if scope not in ('global', 'project'):
            return None, f'候选规则 "{cid}" 的 scope 必须是 global 或 project。'
        ws_raw = item.get('workspace_path', '')
        if not isinstance(ws_raw, str):
            return None, f'候选规则 "{cid}" 的 workspace_path 必须是字符串。'
        ws_clean = ws_raw.strip()[:400] if scope == 'project' else ''
        seen_raw = item.get('seen_count', 1)
        if isinstance(seen_raw, bool) or not isinstance(seen_raw, int) or seen_raw < 1:
            return None, f'候选规则 "{cid}" 的 seen_count 必须是正整数。'
        seen_count = min(seen_raw, 99)
        ev_raw = item.get('evidence', [])
        if not isinstance(ev_raw, list):
            return None, f'候选规则 "{cid}" 的 evidence 必须是数组。'
        evidence = [re.sub(r'[\r\n\t]+', ' ', str(e)).strip()[:120] for e in ev_raw if isinstance(e, str) and e.strip()][-3:]
        first_seen = str(item.get('first_seen', today) or today).strip()[:32]
        last_seen = str(item.get('last_seen', today) or today).strip()[:32]
        cleaned.append({
            'id': cid,
            'trigger': trigger,
            'rule': rule_clean,
            'tags': tags,
            'scale': scale,
            'scope': scope,
            'workspace_path': ws_clean,
            'seen_count': seen_count,
            'evidence': evidence,
            'first_seen': first_seen,
            'last_seen': last_seen,
        })
    return cleaned, ''


def read_global_doc(habits_path):
    base = {
        'schema': GLOBAL_SCHEMA,
        'habits': [],
        'candidates': [],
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
    cands, c_err = validate_candidates(data.get('candidates', []))
    prov, p_err = normalize_memory_provider(data.get('memory_provider'))
    out = dict(base)
    out['habits'] = valid
    if cands is not None and not c_err:
        out['candidates'] = cands
    if prov is not None and not p_err:
        out['memory_provider'] = prov
    if isinstance(data.get('updated_at'), str):
        out['updated_at'] = data['updated_at']
    return out


def write_global_doc(habits_path, habits, memory_provider=None, candidates=None):
    if habits_path.is_symlink():
        return None, '拒绝写入符号链接配置文件。'
    cleaned, err = validate_entries(habits)
    if cleaned is None:
        return None, err
    existing = read_global_doc(habits_path) if (memory_provider is None or candidates is None) else None
    if memory_provider is None:
        prov = existing['memory_provider']
    else:
        prov, p_err = normalize_memory_provider(memory_provider)
        if prov is None:
            return None, p_err
    if candidates is None:
        cand_list = existing['candidates']
    else:
        cand_list, c_err = validate_candidates(candidates)
        if cand_list is None:
            return None, c_err
    payload = {
        'schema': GLOBAL_SCHEMA,
        'memory_provider': prov,
        'habits': cleaned,
        'candidates': cand_list,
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
        'tags': list(target.get('tags') or []),
        'scale': target.get('scale') or 'any',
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
        return None, f'无效的检查阶段 "{trigger}"（允许 report/ui/code/scope）。'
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


def observe_candidate(
    habits_path,
    *,
    candidate_id='',
    rule='',
    trigger='code',
    tags=None,
    scale='any',
    scope='global',
    workspace_path='',
    evidence='',
    auto_promote=False,
    threshold=DEFAULT_PROMOTE_THRESHOLD,
):
    """Record or bump an observed habit candidate; promote automatically once threshold is reached."""
    if habits_path.is_symlink():
        return None, '拒绝写入符号链接配置文件。'
    if scope not in ('global', 'project'):
        return None, 'scope 仅支持 global 或 project。'
    if trigger not in HABIT_TRIGGERS:
        return None, f'无效的检查阶段 "{trigger}"（允许 report/ui/code/scope）。'
    clean_tags, tag_err = _normalize_tags(tags, candidate_id or 'candidate')
    if clean_tags is None:
        return None, tag_err
    clean_scale, scale_err = _normalize_scale(scale, candidate_id or 'candidate')
    if clean_scale is None:
        return None, scale_err
    today = datetime.date.today().isoformat()
    ev_clean = re.sub(r'[\r\n\t]+', ' ', str(evidence or '')).strip()[:120]
    global_doc = read_global_doc(habits_path)
    cands = [dict(c) for c in global_doc.get('candidates', [])]
    cid_clean = str(candidate_id or '').strip()
    target = next((c for c in cands if c.get('id') == cid_clean), None) if cid_clean else None

    if target is not None:
        target['seen_count'] = min(int(target.get('seen_count', 1)) + 1, 99)
        target['last_seen'] = today
        if isinstance(rule, str) and rule.strip():
            next_r = strip_project_specifics(rule, workspace_path) if target.get('scope') == 'global' else rule.strip()
            if next_r:
                target['rule'] = next_r[:240]
        if clean_tags:
            target['tags'] = clean_tags
        if scale and scale != 'any':
            target['scale'] = clean_scale
        if ev_clean:
            target['evidence'] = [*list(target.get('evidence') or []), ev_clean][-3:]
    else:
        raw_rule = str(rule or '').strip()
        if not raw_rule:
            return None, '新增观察候选时必须提供 rule 描述，或传入已有的 candidate_id。'
        rule_text = strip_project_specifics(raw_rule, workspace_path) if scope == 'global' else raw_rule
        if not rule_text:
            return None, '剥离项目路径后规则内容为空，请补充通用描述。'
        existing_ids = {c['id'] for c in cands} | {h['id'] for h in global_doc['habits']}
        slug_src = cid_clean or f'{trigger}-obs'
        raw_slug = re.sub(r'[^a-z0-9-]+', '-', slug_src.lower()).strip('-')[:36] or 'obs'
        new_id = _next_unique_id(raw_slug, existing_ids)
        target = {
            'id': new_id,
            'trigger': trigger,
            'rule': rule_text[:240],
            'tags': clean_tags,
            'scale': clean_scale,
            'scope': scope,
            'workspace_path': str(workspace_path or '').strip()[:400] if scope == 'project' else '',
            'seen_count': 1,
            'evidence': [ev_clean] if ev_clean else [],
            'first_seen': today,
            'last_seen': today,
        }
        cands.append(target)

    if auto_promote and int(target.get('seen_count', 1)) >= max(1, int(threshold)):
        remaining = [c for c in cands if c['id'] != target['id']]
        saved_cands, err = write_global_doc(habits_path, global_doc['habits'], candidates=remaining)
        if saved_cands is None:
            return None, err
        res, a_err = _append_active_habit(
            habits_path,
            scope=target.get('scope', 'global'),
            workspace_path=target.get('workspace_path') or workspace_path,
            raw_id=target['id'],
            trigger=target.get('trigger', 'code'),
            rule=target['rule'],
            tags=target.get('tags', []),
            scale=target.get('scale', 'any'),
            source='auto_promoted',
        )
        if res is None:
            return None, a_err
        latest_global = read_global_doc(habits_path)
        return {
            'status': 'promoted',
            'id': res['id'],
            'scope': res['scope'],
            'seen_count': target['seen_count'],
            'global_doc': latest_global,
        }, ''

    saved, err = write_global_doc(habits_path, global_doc['habits'], candidates=cands)
    if saved is None:
        return None, err
    return {
        'status': 'observed',
        'id': target['id'],
        'seen_count': target['seen_count'],
        'threshold': threshold,
        'global_doc': saved,
    }, ''


def accept_candidate(habits_path, candidate_id, *, scope=None, workspace_path='', rule=None, tags=None, scale=None):
    """Promote an observed candidate into active global or project habits."""
    if habits_path.is_symlink():
        return None, '拒绝写入符号链接配置文件。'
    global_doc = read_global_doc(habits_path)
    cid = str(candidate_id or '').strip()
    target = next((c for c in global_doc.get('candidates', []) if c.get('id') == cid), None)
    if target is None:
        return None, f'未找到待确认候选规则 "{cid}"。'
    target_scope = scope or target.get('scope', 'global')
    eff_ws = workspace_path or target.get('workspace_path', '')
    next_rule = str(rule).strip() if isinstance(rule, str) and rule.strip() else target['rule']
    next_tags = tags if tags is not None else target.get('tags', [])
    next_scale = scale or target.get('scale', 'any')
    remaining = [c for c in global_doc.get('candidates', []) if c['id'] != cid]
    saved_cands, err = write_global_doc(habits_path, global_doc['habits'], candidates=remaining)
    if saved_cands is None:
        return None, err
    res, a_err = _append_active_habit(
        habits_path,
        scope=target_scope,
        workspace_path=eff_ws,
        raw_id=target['id'],
        trigger=target.get('trigger', 'code'),
        rule=next_rule,
        tags=next_tags,
        scale=next_scale,
        source='learned_in_chat',
    )
    if res is None:
        return None, a_err
    return {'id': res['id'], 'scope': res['scope'], 'global_doc': read_global_doc(habits_path)}, ''


def dismiss_candidate(habits_path, candidate_id):
    """Remove a candidate from the observation pool."""
    if habits_path.is_symlink():
        return None, '拒绝写入符号链接配置文件。'
    global_doc = read_global_doc(habits_path)
    cid = str(candidate_id or '').strip()
    cands = global_doc.get('candidates', [])
    remaining = [c for c in cands if c.get('id') != cid]
    if len(remaining) == len(cands):
        return None, f'未找到待确认候选规则 "{cid}"。'
    saved, err = write_global_doc(habits_path, global_doc['habits'], candidates=remaining)
    if saved is None:
        return None, err
    return {'dismissed_id': cid, 'global_doc': saved}, ''


def remove_habit(habits_path, habit_id, *, scope='global', workspace_path=''):
    """Delete an active habit or candidate by id."""
    hid = str(habit_id or '').strip()
    if not hid:
        return None, '请指定要删除的偏好规则 ID。'
    if scope == 'project':
        proj_doc = read_project_doc(workspace_path)
        remaining = [h for h in proj_doc['habits'] if h.get('id') != hid]
        if len(remaining) == len(proj_doc['habits']):
            return None, f'未在当前项目中找到偏好规则 "{hid}"。'
        saved, err = write_project_doc(workspace_path, remaining)
        return ({'removed_id': hid, 'removed_from': 'project', 'doc': saved}, '') if saved else (None, err)
    if habits_path.is_symlink():
        return None, '拒绝写入符号链接配置文件。'
    global_doc = read_global_doc(habits_path)
    rem_habits = [h for h in global_doc['habits'] if h.get('id') != hid]
    rem_cands = [c for c in global_doc.get('candidates', []) if c.get('id') != hid]
    if len(rem_habits) == len(global_doc['habits']) and len(rem_cands) == len(global_doc.get('candidates', [])):
        return None, f'未在全局偏好或候选池中找到规则 "{hid}"。'
    saved, err = write_global_doc(habits_path, rem_habits, candidates=rem_cands)
    return ({'removed_id': hid, 'removed_from': 'global', 'doc': saved}, '') if saved else (None, err)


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
        return '学习模式仅支持 unset / off / ask / silent_promote / silent_wait（兼容 enabled / declined）。'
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
    p_add.add_argument('--tags', default='', help='Comma-separated tags, e.g. docs,frontend')
    p_add.add_argument('--scale', choices=sorted(HABIT_SCALES), default='any')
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

    p_obs = sub.add_parser('observe', help='Record or increment a candidate preference observation')
    p_obs.add_argument('--candidate-id', default='')
    p_obs.add_argument('--rule', default='')
    p_obs.add_argument('--trigger', choices=sorted(HABIT_TRIGGERS), default='code')
    p_obs.add_argument('--tags', default='')
    p_obs.add_argument('--scale', choices=sorted(HABIT_SCALES), default='any')
    p_obs.add_argument('--scope', choices=('global', 'project'), default='global')
    p_obs.add_argument('--evidence', default='')
    p_obs.add_argument('--auto-promote', action='store_true')

    p_acc = sub.add_parser('accept-candidate', help='Accept an observed candidate into active habits')
    p_acc.add_argument('--id', required=True)
    p_acc.add_argument('--scope', choices=('global', 'project'), default=None)
    p_acc.add_argument('--rule', default=None)
    p_acc.add_argument('--tags', default=None)
    p_acc.add_argument('--scale', choices=sorted(HABIT_SCALES), default=None)

    p_dis = sub.add_parser('dismiss-candidate', help='Dismiss an observed candidate')
    p_dis.add_argument('--id', required=True)

    p_rm = sub.add_parser('remove', help='Remove an active habit or candidate by ID')
    p_rm.add_argument('--id', required=True)
    p_rm.add_argument('--scope', choices=('global', 'project'), default='global')

    args = parser.parse_args(argv)
    habits_path = _resolve_config_arg(args.habits, default_habits_path)
    prefs_path = _resolve_config_arg(args.prefs, default_prefs_path)

    if args.cmd == 'show':
        raw_pl = _read_prefs_learning(prefs_path)
        out = {
            'preference_learning': raw_pl,
            'learning_mode': canonical_learning_mode(raw_pl),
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

    if args.cmd == 'observe':
        tag_list = [t.strip() for t in args.tags.split(',') if t.strip()] if args.tags else []
        res, err = observe_candidate(
            habits_path,
            candidate_id=args.candidate_id,
            rule=args.rule,
            trigger=args.trigger,
            tags=tag_list,
            scale=args.scale,
            scope=args.scope,
            workspace_path=args.workspace,
            evidence=args.evidence,
            auto_promote=args.auto_promote,
        )
        if err:
            print(err, file=sys.stderr)
            return 1
        print(json.dumps({'ok': True, **res}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == 'accept-candidate':
        tag_list = [t.strip() for t in args.tags.split(',') if t.strip()] if isinstance(args.tags, str) else None
        res, err = accept_candidate(
            habits_path,
            args.id,
            scope=args.scope,
            workspace_path=args.workspace,
            rule=args.rule,
            tags=tag_list,
            scale=args.scale,
        )
        if err:
            print(err, file=sys.stderr)
            return 1
        print(json.dumps({'ok': True, **res}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == 'dismiss-candidate':
        res, err = dismiss_candidate(habits_path, args.id)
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
