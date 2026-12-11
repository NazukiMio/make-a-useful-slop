#!/usr/bin/env python3
"""Portable MAUS personal profile bundle export/import (zero secrets, zero machine-local paths)."""

import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

import spokesperson as SPOKESPERSON
import ui_taste as UI_TASTE

BUNDLE_SCHEMA = 'maus-profile-bundle-1'
MAX_BUNDLE_BYTES = 2 * 1024 * 1024
MAX_PERSONAL_PACKS = 20
CUSTOM_TOOL_CATEGORIES = frozenset({'design', 'memory', 'docs', 'testing', 'other'})
SECRET_VALUE_RE = re.compile(
    r'(?:sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|glpat-[A-Za-z0-9_-]{16,}|'
    r'AIza[0-9A-Za-z_-]{20,}|-----BEGIN [A-Z ]+PRIVATE KEY-----)',
)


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


def _resolve_paths(
    prefs_path=None,
    habits_path=None,
    store_dir=None,
    design_libraries_path=None,
    custom_tools_path=None,
    tools_registry_dir=None,
):
    cfg = SPOKESPERSON.default_config_dir()
    resolved_custom = (
        SPOKESPERSON._resolve_config_arg(custom_tools_path, lambda: cfg / 'custom-tools.json')
    )
    resolved_reg = (
        Path(tools_registry_dir).expanduser() if tools_registry_dir else resolved_custom.parent / 'tools'
    )
    return {
        'prefs': SPOKESPERSON._resolve_config_arg(prefs_path, lambda: cfg / 'prefs.json'),
        'habits': SPOKESPERSON._resolve_config_arg(habits_path, lambda: cfg / 'habits.json'),
        'store': Path(store_dir).expanduser() if store_dir else (cfg / 'ui-taste'),
        'libs': SPOKESPERSON._resolve_config_arg(design_libraries_path, lambda: cfg / 'design-libraries.json'),
        'tools': resolved_custom,
        'reg_dir': resolved_reg,
    }


def _scan_forbidden(obj, path=''):
    """Fail-closed recursive scan against secrets, tokens, or session-interruption keys."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            here = f'{path}.{k}' if path else str(k)
            if kl in SPOKESPERSON.SECRET_LIKE_KEYS:
                return f'禁止导出或导入包含敏感密钥字段 "{here}" 的配置包。'
            if kl in SPOKESPERSON.FORBIDDEN_PREF_KEYS:
                return f'禁止导出或导入会话中断控制字段 "{here}"。'
            err = _scan_forbidden(v, here)
            if err:
                return err
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            err = _scan_forbidden(item, f'{path}[{idx}]')
            if err:
                return err
    elif isinstance(obj, str) and SECRET_VALUE_RE.search(obj):
        return f'检测到疑似真实密钥或私钥内容（位于 "{path or "root"}"），已拦截以防泄露。'
    return ''


def _read_safe_json(path, max_bytes=524_288):
    if not path or not path.is_file() or path.is_symlink():
        return None
    try:
        if path.stat().st_size > max_bytes:
            return None
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _clean_prefs_dict(raw):
    if not isinstance(raw, dict):
        return None, 'prefs 必须是对象。'
    out = {}
    if 'report' in raw:
        if raw['report'] not in ('plain', 'balanced', 'technical'):
            return None, 'prefs.report 仅支持 plain / balanced / technical。'
        out['report'] = raw['report']
    if 'ask' in raw:
        if raw['ask'] not in ('brief', 'thorough'):
            return None, 'prefs.ask 仅支持 brief / thorough。'
        out['ask'] = raw['ask']
    if 'preference_learning' in raw:
        if raw['preference_learning'] not in SPOKESPERSON.LEARNING_STATES:
            return None, 'prefs.preference_learning 无效。'
        out['preference_learning'] = raw['preference_learning']
    if 'studio_theme' in raw and raw['studio_theme'] in ('light', 'dark'):
        out['studio_theme'] = raw['studio_theme']
    if 'lang' in raw and isinstance(raw['lang'], str) and raw['lang'].strip():
        out['lang'] = raw['lang'].strip()[:24]
    if 'lang_auto' in raw and isinstance(raw['lang_auto'], bool):
        out['lang_auto'] = raw['lang_auto']
    return out, ''


def _clean_str_list(raw, max_items=12, max_len=200):
    if raw is None:
        return []
    if not isinstance(raw, list):
        return None
    out, seen = [], set()
    for val in raw:
        if not isinstance(val, str):
            return None
        clean = re.sub(r'[\r\n\t]+', ' ', val).strip()[:max_len]
        if clean and clean not in seen:
            seen.add(clean)
            out.append(clean)
        if len(out) >= max_items:
            break
    return out


def _validate_simple_list_items(raw_list, kind_label):
    if not isinstance(raw_list, list):
        return None, f'{kind_label} 必须是数组。'
    if len(raw_list) > 40:
        return None, f'{kind_label} 最多支持 40 条。'
    out, seen = [], set()
    for item in raw_list:
        if not isinstance(item, dict):
            return None, f'{kind_label} 每条必须是对象。'
        tid = str(item.get('id', '')).strip()
        if not UI_TASTE.SLUG_RE.fullmatch(tid):
            return None, f'{kind_label} ID "{tid}" 非法。'
        if tid in seen:
            return None, f'{kind_label} 存在重复 ID "{tid}"。'
        seen.add(tid)
        tname = item.get('name')
        if not isinstance(tname, str) or not tname.strip():
            return None, f'{kind_label} "{tid}" 缺少名称。'
        cleaned = dict(item)
        cleaned.pop('registry_file', None)
        cleaned.pop('detected_via', None)
        if kind_label == 'custom_tools':
            cat = str(cleaned.get('category', 'other')).strip()
            if cat not in CUSTOM_TOOL_CATEGORIES:
                return None, f'工具 "{tid}" 分类无效。'
            cleaned['category'] = cat
            url = str(cleaned.get('official_url', '') or '').strip()
            if url and not re.fullmatch(r'https://[^\s<>"\']+', url, re.IGNORECASE):
                return None, f'工具 "{tid}" official_url 仅允许 https://。'
        else:
            loc = str(cleaned.get('location', '') or '').strip().lower()
            if not loc or loc.startswith(('http://', 'javascript:', 'data:')) or '<script' in loc or '</style' in loc:
                return None, f'设计库 "{tid}" 的 location 缺失或不安全。'
        out.append(cleaned)
    return out, ''


def _export_personal_packs(store_dir):
    packs_root = store_dir / 'packs'
    if not packs_root.is_dir() or packs_root.is_symlink():
        return []
    out = []
    for pdir in sorted(packs_root.iterdir()):
        if len(out) >= MAX_PERSONAL_PACKS:
            break
        if not pdir.is_dir() or pdir.is_symlink():
            continue
        pid = pdir.name
        if not UI_TASTE.SLUG_RE.fullmatch(pid):
            continue
        mf_path = pdir / 'manifest.json'
        css_path = pdir / 'theme.css'
        if mf_path.is_symlink() or css_path.is_symlink() or not mf_path.is_file() or not css_path.is_file():
            continue
        mf = _read_safe_json(mf_path)
        if not mf:
            continue
        try:
            theme_css = css_path.read_text(encoding='utf-8')
        except OSError:
            continue
        if len(theme_css.encode('utf-8')) > 262_144 or UI_TASTE.UNSAFE_CSS_RE.search(theme_css):
            continue
        df_name = str(mf.get('design_file') or 'DESIGN.md')
        sf_name = str(mf.get('specimen_file') or 'specimen.html')
        design_md = ''
        specimen_html = ''
        df = pdir / df_name
        if df.is_file() and not df.is_symlink() and df.resolve().parent == pdir.resolve():
            design_md = df.read_text(encoding='utf-8', errors='replace')[:200_000]
        sf = pdir / sf_name
        if sf.is_file() and not sf.is_symlink() and sf.resolve().parent == pdir.resolve():
            raw_spec = sf.read_text(encoding='utf-8', errors='replace')[:300_000]
            if not UI_TASTE.validate_specimen_html(raw_spec):
                specimen_html = raw_spec
        arts = {}
        for key, default in (('art_file', 'art.svg'), ('art_dark_file', '')):
            af_name = str(mf.get(key) or default)
            af = pdir / af_name if af_name else None
            if af is not None and af.is_file() and not af.is_symlink() and af.resolve().parent == pdir.resolve():
                raw_art = af.read_text(encoding='utf-8', errors='replace')
                if not UI_TASTE.validate_art_svg(raw_art):
                    arts[key] = raw_art
        clean_mf = {k: v for k, v in mf.items() if k not in ('source', 'art_file', 'art_dark_file')}
        clean_mf['id'] = pid
        entry = {
            'id': pid,
            'manifest': clean_mf,
            'theme_css': theme_css,
            'design_md': design_md,
            'specimen_html': specimen_html,
        }
        if 'art_file' in arts:
            entry['art_svg'] = arts['art_file']
        if 'art_dark_file' in arts:
            entry['art_dark_svg'] = arts['art_dark_file']
        out.append(entry)
    return out


def export_profile(**path_kwargs):
    """Export portable MAUS configuration, tagged habits, global candidates, style packs, libs, and custom tools."""
    paths = _resolve_paths(**path_kwargs)
    raw_prefs = _read_safe_json(paths['prefs'], max_bytes=SPOKESPERSON.MAX_PREFS_BYTES) or {}
    prefs_clean, p_err = _clean_prefs_dict(raw_prefs)
    if prefs_clean is None:
        return None, None, p_err

    habits_doc = SPOKESPERSON.read_global_doc(paths['habits'])
    global_cands = [
        {**c, 'workspace_path': ''}
        for c in habits_doc.get('candidates', [])
        if c.get('scope', 'global') == 'global'
    ]
    taste = UI_TASTE.load_profile(paths['store']) if not paths['store'].is_symlink() else UI_TASTE.empty_profile()
    packs = _export_personal_packs(paths['store'])

    libs_doc = _read_safe_json(paths['libs']) or {}
    libs, _ = _validate_simple_list_items(libs_doc.get('libraries', []), 'design_libraries')
    libs = libs if libs is not None else []

    tools_doc = _read_safe_json(paths['tools']) or {}
    tools_base, _ = _validate_simple_list_items(tools_doc.get('tools', []), 'custom_tools')
    tools_list = list(tools_base or [])
    seen_tids = {t['id'] for t in tools_list}
    if paths['reg_dir'].is_dir() and not paths['reg_dir'].is_symlink():
        for rfile in sorted(paths['reg_dir'].glob('*.json')):
            if rfile.is_symlink():
                continue
            item = _read_safe_json(rfile, max_bytes=65_536)
            if not item or not item.get('id') or item['id'] in seen_tids:
                continue
            valid_one, _ = _validate_simple_list_items([item], 'custom_tools')
            if valid_one:
                seen_tids.add(valid_one[0]['id'])
                tools_list.append(valid_one[0])

    bundle = {
        'schema': BUNDLE_SCHEMA,
        'exported_at': datetime.datetime.now(datetime.UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'prefs': prefs_clean,
        'habits': {
            'memory_provider': habits_doc.get('memory_provider', SPOKESPERSON.default_provider()),
            'habits': habits_doc.get('habits', []),
            'candidates': global_cands,
        },
        'taste_profile': taste,
        'personal_packs': packs,
        'design_libraries': libs,
        'custom_tools': tools_list,
    }
    sec_err = _scan_forbidden(bundle)
    if sec_err:
        return None, None, sec_err

    summary = {
        'habits': len(bundle['habits']['habits']),
        'candidates': len(global_cands),
        'packs': len(packs),
        'design_libraries': len(libs),
        'custom_tools': len(tools_list),
    }
    return bundle, summary, ''


def _validate_pack_entry(pack):
    if not isinstance(pack, dict):
        return None, '风格卡条目必须是对象。'
    pid = str(pack.get('id', '')).strip()
    if not UI_TASTE.SLUG_RE.fullmatch(pid):
        return None, f'非法的风格卡 ID "{pid}"。'
    manifest = pack.get('manifest')
    if not isinstance(manifest, dict) or not str(manifest.get('name', '')).strip():
        return None, f'风格卡 "{pid}" 缺少有效的 manifest.name。'
    theme_css = pack.get('theme_css', '')
    if not isinstance(theme_css, str) or not theme_css.strip() or UI_TASTE.UNSAFE_CSS_RE.search(theme_css):
        return None, f'风格卡 "{pid}" 的 theme.css 缺失或包含不安全脚本。'
    light_vars, _ = UI_TASTE.extract_css_blocks(theme_css)
    css_errs = UI_TASTE.validate_theme_tokens(light_vars)
    if css_errs:
        return None, f'风格卡 "{pid}": {css_errs[0]}'
    spec_html = pack.get('specimen_html', '')
    if not isinstance(spec_html, str):
        return None, f'风格卡 "{pid}" 的 specimen_html 必须是字符串。'
    if spec_html.strip():
        spec_errs = UI_TASTE.validate_specimen_html(spec_html)
        if spec_errs:
            return None, f'风格卡 "{pid}": {spec_errs[0]}'
    design_md = pack.get('design_md', '')
    if not isinstance(design_md, str):
        return None, f'风格卡 "{pid}" 的 design_md 必须是字符串。'
    arts = {}
    for key in ('art_svg', 'art_dark_svg'):
        raw_art = pack.get(key, '')
        if raw_art in (None, ''):
            continue
        art_errs = UI_TASTE.validate_art_svg(raw_art, key)
        if art_errs:
            return None, f'风格卡 "{pid}": {art_errs[0]}'
        arts[key] = raw_art
    clean_mf = {k: v for k, v in manifest.items() if k not in ('art_file', 'art_dark_file')}
    clean_mf['id'] = pid
    clean_mf['source'] = 'personal'
    if 'art_svg' in arts:
        clean_mf['art_file'] = 'art.svg'
    if 'art_dark_svg' in arts:
        clean_mf['art_dark_file'] = 'art-dark.svg'
    return {
        'id': pid,
        'manifest': clean_mf,
        'theme_css': theme_css,
        'design_md': design_md,
        'specimen_html': spec_html,
        'art_svg': arts.get('art_svg', ''),
        'art_dark_svg': arts.get('art_dark_svg', ''),
    }, ''


def _merge_by_id(existing_list, incoming_list):
    by_id = {item['id']: dict(item) for item in existing_list}
    order = [item['id'] for item in existing_list]
    added, updated = 0, 0
    for item in incoming_list:
        iid = item['id']
        if iid in by_id:
            updated += 1
        else:
            order.append(iid)
            added += 1
        by_id[iid] = dict(item)
    return [by_id[iid] for iid in order], added, updated


def _validate_bundle_payload(raw_bundle):
    if isinstance(raw_bundle, str):
        if len(raw_bundle.encode('utf-8')) > MAX_BUNDLE_BYTES:
            return None, '配置包体积超过 2 MiB 上限。'
        try:
            data = json.loads(raw_bundle)
        except json.JSONDecodeError as exc:
            return None, f'配置包 JSON 解析失败: {exc}'
    elif isinstance(raw_bundle, dict):
        data = raw_bundle
    else:
        return None, '配置包必须是 JSON 字符串或对象。'

    if not isinstance(data, dict) or data.get('schema') != BUNDLE_SCHEMA:
        return None, f'不支持的配置包格式（需要 schema={BUNDLE_SCHEMA}）。'
    sec_err = _scan_forbidden(data)
    if sec_err:
        return None, sec_err

    prefs_in = {}
    if 'prefs' in data:
        prefs_in, p_err = _clean_prefs_dict(data['prefs'])
        if prefs_in is None:
            return None, p_err

    habits_block = data.get('habits') or {}
    if not isinstance(habits_block, dict):
        return None, 'habits 节点必须是对象。'
    in_habits, h_err = SPOKESPERSON.validate_entries(habits_block.get('habits', []))
    if in_habits is None:
        return None, h_err
    in_cands, c_err = SPOKESPERSON.validate_candidates(habits_block.get('candidates', []))
    if in_cands is None:
        return None, c_err
    in_cands = [{**c, 'scope': 'global', 'workspace_path': ''} for c in in_cands]
    in_prov = None
    if 'memory_provider' in habits_block:
        in_prov, mp_err = SPOKESPERSON.normalize_memory_provider(habits_block['memory_provider'])
        if in_prov is None:
            return None, mp_err

    taste_in = None
    if isinstance(data.get('taste_profile'), dict):
        tp = data['taste_profile']
        taste_in = {k: v for k, v in tp.items() if k in UI_TASTE.empty_profile()}

    raw_packs = data.get('personal_packs', [])
    if not isinstance(raw_packs, list) or len(raw_packs) > MAX_PERSONAL_PACKS:
        return None, f'personal_packs 必须是数组且最多 {MAX_PERSONAL_PACKS} 套。'
    packs_in = []
    for p in raw_packs:
        valid_p, pk_err = _validate_pack_entry(p)
        if valid_p is None:
            return None, pk_err
        packs_in.append(valid_p)

    libs_in, l_err = _validate_simple_list_items(data.get('design_libraries', []), 'design_libraries')
    if libs_in is None:
        return None, l_err
    tools_in, t_err = _validate_simple_list_items(data.get('custom_tools', []), 'custom_tools')
    if tools_in is None:
        return None, t_err

    return {
        'prefs': prefs_in,
        'habits': in_habits,
        'candidates': in_cands,
        'memory_provider': in_prov,
        'taste_profile': taste_in,
        'packs': packs_in,
        'design_libraries': libs_in,
        'custom_tools': tools_in,
    }, ''


def import_profile(raw_bundle, *, mode='merge', dry_run=False, **path_kwargs):
    """Validate and import (merge or overwrite) a portable MAUS profile bundle, supporting dry-run preview."""
    if mode not in ('merge', 'overwrite'):
        return None, '导入模式仅支持 merge 或 overwrite。'
    parsed, err = _validate_bundle_payload(raw_bundle)
    if parsed is None:
        return None, err

    paths = _resolve_paths(**path_kwargs)
    for key in ('prefs', 'habits', 'store', 'libs', 'tools'):
        if paths[key].is_symlink() or paths[key].parent.is_symlink():
            return None, f'拒绝写入符号链接路径: {key}'

    cur_prefs = _read_safe_json(paths['prefs'], max_bytes=SPOKESPERSON.MAX_PREFS_BYTES) or {}
    cur_habits_doc = SPOKESPERSON.read_global_doc(paths['habits'])
    cur_taste = UI_TASTE.load_profile(paths['store'])
    packs_root = paths['store'] / 'packs'
    existing_pack_ids = (
        {d.name for d in packs_root.iterdir() if d.is_dir() and not d.is_symlink()}
        if packs_root.is_dir() and not packs_root.is_symlink()
        else set()
    )
    cur_libs_doc = _read_safe_json(paths['libs']) or {'schema': 'maus-design-libraries-1', 'libraries': []}
    cur_tools_doc = _read_safe_json(paths['tools']) or {'schema': 'maus-custom-tools-1', 'tools': []}

    if mode == 'merge':
        next_habits, h_add, h_upd = _merge_by_id(cur_habits_doc['habits'], parsed['habits'])
        next_cands, c_add, _ = _merge_by_id(cur_habits_doc.get('candidates', []), parsed['candidates'])
        next_libs, l_add, _ = _merge_by_id(cur_libs_doc.get('libraries', []), parsed['design_libraries'])
        next_tools, t_add, _ = _merge_by_id(cur_tools_doc.get('tools', []), parsed['custom_tools'])
        next_prov = parsed['memory_provider'] if (parsed['memory_provider'] and parsed['memory_provider'].get('mode') == 'external') else cur_habits_doc['memory_provider']
    else:
        cur_ids = {h['id'] for h in cur_habits_doc['habits']}
        next_habits = parsed['habits']
        h_add = sum(1 for h in next_habits if h['id'] not in cur_ids)
        h_upd = len(next_habits) - h_add
        next_cands = parsed['candidates']
        c_add = len(next_cands)
        next_libs = parsed['design_libraries']
        l_add = len(next_libs)
        next_tools = parsed['custom_tools']
        t_add = len(next_tools)
        next_prov = parsed['memory_provider'] or SPOKESPERSON.default_provider()

    if len(next_habits) > 40:
        return None, '合并后习惯规则超过 40 条上限，请精简后再导入。'
    if len(next_cands) > 30:
        next_cands = next_cands[-30:]

    p_add = sum(1 for pk in parsed['packs'] if pk['id'] not in existing_pack_ids)
    p_upd = len(parsed['packs']) - p_add
    prefs_updated = [k for k in parsed['prefs'] if parsed['prefs'][k] != cur_prefs.get(k)]

    summary = {
        'mode': mode,
        'dry_run': bool(dry_run),
        'prefs_updated': prefs_updated,
        'habits_added': h_add,
        'habits_updated': h_upd,
        'candidates_added': c_add,
        'packs_added': p_add,
        'packs_updated': p_upd,
        'libraries_added': l_add,
        'tools_added': t_add,
    }
    if dry_run:
        return summary, ''

    today = datetime.date.today().isoformat()
    next_prefs = {k: v for k, v in cur_prefs.items() if k in SPOKESPERSON.ALLOWED_PREFS_KEYS} if mode == 'merge' else {}
    next_prefs.update(parsed['prefs'])
    next_prefs['updated_at'] = today
    if not next_prefs.get('report'):
        next_prefs['report'] = 'plain'
    if not next_prefs.get('ask'):
        next_prefs['ask'] = 'brief'
    _atomic_write_text(paths['prefs'], json.dumps(next_prefs, ensure_ascii=False, indent=2) + '\n')

    saved_h, w_err = SPOKESPERSON.write_global_doc(
        paths['habits'],
        next_habits,
        memory_provider=next_prov,
        candidates=next_cands,
    )
    if saved_h is None:
        return None, w_err

    if parsed['taste_profile'] is not None:
        tp_in = parsed['taste_profile']
        if mode == 'merge':
            merged_taste = dict(cur_taste)
            for k in ('default_mode', 'whitespace_pref', 'studio_skin', 'extraction_mode', 'companion_skill_mode'):
                if tp_in.get(k):
                    merged_taste[k] = tp_in[k]
            if tp_in.get('copy_voice'):
                merged_taste['copy_voice'] = tp_in['copy_voice']
            merged_taste['liked_traits'] = UI_TASTE.dedup_extend(cur_taste.get('liked_traits', []), tp_in.get('liked_traits', []))[:30]
            merged_taste['disliked_traits'] = UI_TASTE.dedup_extend(cur_taste.get('disliked_traits', []), tp_in.get('disliked_traits', []))[:30]
            next_taste = merged_taste
        else:
            next_taste = {**UI_TASTE.empty_profile(), **tp_in}
        next_taste['updated_at'] = today
        pf = paths['store'] / 'profile.json'
        if pf.is_symlink():
            return None, '拒绝写入符号链接 profile.json。'
        _atomic_write_text(pf, json.dumps(next_taste, ensure_ascii=False, indent=2) + '\n')

    if mode == 'overwrite' and packs_root.is_dir() and not packs_root.is_symlink():
        incoming_pids = {pk['id'] for pk in parsed['packs']}
        for old_dir in list(packs_root.iterdir()):
            if old_dir.is_dir() and not old_dir.is_symlink() and old_dir.name not in incoming_pids:
                for sub in old_dir.rglob('*'):
                    if sub.is_file() and not sub.is_symlink():
                        sub.unlink()
                try:
                    old_dir.rmdir()
                except OSError:
                    pass

    for pk in parsed['packs']:
        pdir = packs_root / pk['id']
        if pdir.is_symlink():
            return None, f'风格卡目录 {pk["id"]} 为符号链接，已拒绝写入。'
        pdir.mkdir(parents=True, exist_ok=True)
        _atomic_write_text(pdir / 'manifest.json', json.dumps(pk['manifest'], ensure_ascii=False, indent=2) + '\n')
        _atomic_write_text(pdir / 'theme.css', pk['theme_css'])
        if pk['design_md']:
            _atomic_write_text(pdir / 'DESIGN.md', pk['design_md'])
        if pk['specimen_html']:
            _atomic_write_text(pdir / 'specimen.html', pk['specimen_html'])
        for key, fname in (('art_svg', 'art.svg'), ('art_dark_svg', 'art-dark.svg')):
            if pk.get(key) and not (pdir / fname).is_symlink():
                _atomic_write_text(pdir / fname, pk[key])

    _atomic_write_text(
        paths['libs'],
        json.dumps({'schema': 'maus-design-libraries-1', 'libraries': next_libs, 'updated_at': today}, ensure_ascii=False, indent=2) + '\n',
    )
    _atomic_write_text(
        paths['tools'],
        json.dumps({'schema': 'maus-custom-tools-1', 'tools': next_tools, 'updated_at': today}, ensure_ascii=False, indent=2) + '\n',
    )
    return summary, ''


def main(argv=None):
    parser = argparse.ArgumentParser(description='Export or import portable MAUS personal profile bundle')
    parser.add_argument('--prefs', default=None)
    parser.add_argument('--habits', default=None)
    parser.add_argument('--store', default=None)
    parser.add_argument('--libs', default=None)
    parser.add_argument('--tools', default=None)
    sub = parser.add_subparsers(dest='cmd', required=True)

    p_exp = sub.add_parser('export', help='Export portable MAUS profile JSON')
    p_exp.add_argument('--out', default='', help='Write output to file instead of stdout')

    p_imp = sub.add_parser('import', help='Import portable MAUS profile JSON')
    p_imp.add_argument('path', help='Path to profile bundle JSON')
    p_imp.add_argument('--mode', choices=('merge', 'overwrite'), default='merge')
    p_imp.add_argument('--dry-run', action='store_true')

    args = parser.parse_args(argv)
    pkw = {
        'prefs_path': args.prefs,
        'habits_path': args.habits,
        'store_dir': args.store,
        'design_libraries_path': args.libs,
        'custom_tools_path': args.tools,
    }
    if args.cmd == 'export':
        bundle, summary, err = export_profile(**pkw)
        if err:
            print(err, file=sys.stderr)
            return 1
        raw_out = json.dumps(bundle, ensure_ascii=False, indent=2) + '\n'
        if args.out:
            out_path = SPOKESPERSON._resolve_config_arg(args.out, lambda: Path(args.out))
            if out_path.is_symlink():
                print('拒绝写入符号链接导出目标。', file=sys.stderr)
                return 1
            _atomic_write_text(out_path, raw_out)
            print(json.dumps({'ok': True, 'out': str(out_path), 'summary': summary}, ensure_ascii=False))
        else:
            print(raw_out, end='')
        return 0

    src = Path(args.path).expanduser()
    if src.is_symlink() or not src.is_file():
        print('导入文件不存在或为不安全的符号链接。', file=sys.stderr)
        return 1
    summary, err = import_profile(src.read_text(encoding='utf-8'), mode=args.mode, dry_run=args.dry_run, **pkw)
    if err:
        print(err, file=sys.stderr)
        return 1
    print(json.dumps({'ok': True, 'summary': summary}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
