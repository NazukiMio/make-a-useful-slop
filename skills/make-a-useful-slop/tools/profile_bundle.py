#!/usr/bin/env python3
"""Portable MAUS personal profile bundle export/import (zero secrets, zero machine-local paths).

Carries only what the user set on purpose: language, report taste, Reframe,
global principles (habits), UI taste and personal style packs. Learning
candidates, memory-provider wiring, design libraries and registered tools stay
on the machine (they hold local paths or machine-specific state); older bundles
that still contain them import fine and those sections are ignored.
"""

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

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

import spokesperson as SPOKESPERSON
import ui_taste as UI_TASTE

BUNDLE_SCHEMA = 'maus-profile-bundle-1'
MAX_BUNDLE_BYTES = 2 * 1024 * 1024
MAX_PERSONAL_PACKS = 20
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


def _resolve_paths(prefs_path=None, habits_path=None, store_dir=None):
    cfg = SPOKESPERSON.default_config_dir()
    return {
        'prefs': SPOKESPERSON._resolve_config_arg(prefs_path, lambda: cfg / 'prefs.json'),
        'habits': SPOKESPERSON._resolve_config_arg(habits_path, lambda: cfg / 'habits.json'),
        'store': Path(store_dir).expanduser() if store_dir else (cfg / 'ui-taste'),
    }


def _scan_forbidden(obj, path=''):
    """Fail-closed recursive scan against secrets, tokens, or session-interruption keys."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            here = f'{path}.{k}' if path else str(k)
            if kl in SPOKESPERSON.SECRET_LIKE_KEYS:
                return msg('bundle.secret_field', path=here)
            if kl in SPOKESPERSON.FORBIDDEN_PREF_KEYS:
                return msg('bundle.session_field', path=here)
            err = _scan_forbidden(v, here)
            if err:
                return err
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            err = _scan_forbidden(item, f'{path}[{idx}]')
            if err:
                return err
    elif isinstance(obj, str) and SECRET_VALUE_RE.search(obj):
        return msg('bundle.secret_value', path=path or "root")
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
        return None, msg('bundle.prefs_object')
    out = {}
    if 'report' in raw:
        if raw['report'] not in ('plain', 'balanced', 'technical'):
            return None, msg('bundle.prefs_report')
        out['report'] = raw['report']
    if 'ask' in raw:
        if raw['ask'] not in ('brief', 'thorough'):
            return None, msg('bundle.prefs_ask')
        out['ask'] = raw['ask']
    if 'studio_theme' in raw and raw['studio_theme'] in ('light', 'dark'):
        out['studio_theme'] = raw['studio_theme']
    if 'lang' in raw and isinstance(raw['lang'], str) and raw['lang'].strip():
        out['lang'] = raw['lang'].strip()[:24]
    if 'lang_auto' in raw and isinstance(raw['lang_auto'], bool):
        out['lang_auto'] = raw['lang_auto']
    if 'reframe' in raw:
        rf_val, rf_err = SPOKESPERSON.clean_reframe(raw['reframe'])
        if rf_val is None:
            return None, f'prefs.reframe: {rf_err}'
        out['reframe'] = rf_val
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
    """Export language, report taste, Reframe, global principles, UI taste and personal style packs."""
    paths = _resolve_paths(**path_kwargs)
    raw_prefs = _read_safe_json(paths['prefs'], max_bytes=SPOKESPERSON.MAX_PREFS_BYTES) or {}
    prefs_clean, p_err = _clean_prefs_dict(raw_prefs)
    if prefs_clean is None:
        return None, None, p_err

    habits_doc = SPOKESPERSON.read_global_doc(paths['habits'])
    taste = UI_TASTE.load_profile(paths['store']) if not paths['store'].is_symlink() else UI_TASTE.empty_profile()
    packs = _export_personal_packs(paths['store'])

    bundle = {
        'schema': BUNDLE_SCHEMA,
        'exported_at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'prefs': prefs_clean,
        'habits': {'habits': habits_doc.get('habits', [])},
        'taste_profile': taste,
        'personal_packs': packs,
    }
    sec_err = _scan_forbidden(bundle)
    if sec_err:
        return None, None, sec_err

    summary = {
        'prefs': sorted(prefs_clean),
        'habits': len(bundle['habits']['habits']),
        'packs': len(packs),
    }
    return bundle, summary, ''


def _validate_pack_entry(pack):
    if not isinstance(pack, dict):
        return None, msg('bundle.pack_object')
    pid = str(pack.get('id', '')).strip()
    if not UI_TASTE.SLUG_RE.fullmatch(pid):
        return None, msg('bundle.pack_id', id=pid)
    manifest = pack.get('manifest')
    if not isinstance(manifest, dict) or not str(manifest.get('name', '')).strip():
        return None, msg('bundle.pack_name', id=pid)
    theme_css = pack.get('theme_css', '')
    if not isinstance(theme_css, str) or not theme_css.strip() or UI_TASTE.UNSAFE_CSS_RE.search(theme_css):
        return None, msg('bundle.pack_css', id=pid)
    light_vars, _ = UI_TASTE.extract_css_blocks(theme_css)
    css_errs = UI_TASTE.validate_theme_tokens(light_vars)
    if css_errs:
        return None, msg('bundle.pack_error', id=pid, error=css_errs[0])
    spec_html = pack.get('specimen_html', '')
    if not isinstance(spec_html, str):
        return None, msg('bundle.pack_string', id=pid, field='specimen_html')
    if spec_html.strip():
        spec_errs = UI_TASTE.validate_specimen_html(spec_html)
        if spec_errs:
            return None, msg('bundle.pack_error', id=pid, error=spec_errs[0])
    design_md = pack.get('design_md', '')
    if not isinstance(design_md, str):
        return None, msg('bundle.pack_string', id=pid, field='design_md')
    arts = {}
    for key in ('art_svg', 'art_dark_svg'):
        raw_art = pack.get(key, '')
        if raw_art in (None, ''):
            continue
        art_errs = UI_TASTE.validate_art_svg(raw_art, key)
        if art_errs:
            return None, msg('bundle.pack_error', id=pid, error=art_errs[0])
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
            if by_id[iid] != item:
                updated += 1
        else:
            order.append(iid)
            added += 1
        by_id[iid] = dict(item)
    return [by_id[iid] for iid in order], added, updated


def _validate_bundle_payload(raw_bundle):
    if isinstance(raw_bundle, str):
        if len(raw_bundle.encode('utf-8')) > MAX_BUNDLE_BYTES:
            return None, msg('bundle.too_big')
        try:
            data = json.loads(raw_bundle)
        except json.JSONDecodeError as exc:
            return None, msg('bundle.bad_json', error=exc)
    elif isinstance(raw_bundle, dict):
        data = raw_bundle
    else:
        return None, msg('bundle.bad_type')

    if not isinstance(data, dict) or data.get('schema') != BUNDLE_SCHEMA:
        return None, msg('bundle.bad_schema', schema=BUNDLE_SCHEMA)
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
        return None, msg('bundle.habits_object')
    in_habits, h_err = SPOKESPERSON.validate_entries(habits_block.get('habits', []))
    if in_habits is None:
        return None, h_err

    taste_in = None
    if isinstance(data.get('taste_profile'), dict):
        tp = data['taste_profile']
        taste_in = {k: v for k, v in tp.items() if k in UI_TASTE.empty_profile()}

    raw_packs = data.get('personal_packs', [])
    if not isinstance(raw_packs, list) or len(raw_packs) > MAX_PERSONAL_PACKS:
        return None, msg('bundle.packs_array', limit=MAX_PERSONAL_PACKS)
    packs_in = []
    for p in raw_packs:
        valid_p, pk_err = _validate_pack_entry(p)
        if valid_p is None:
            return None, pk_err
        packs_in.append(valid_p)

    return {'prefs': prefs_in, 'habits': in_habits, 'taste_profile': taste_in, 'packs': packs_in}, ''


def import_profile(raw_bundle, *, mode='merge', dry_run=False, **path_kwargs):
    """Validate and import (merge or overwrite) a portable MAUS profile bundle, supporting dry-run preview."""
    if mode not in ('merge', 'overwrite'):
        return None, msg('bundle.mode')
    parsed, err = _validate_bundle_payload(raw_bundle)
    if parsed is None:
        return None, err

    paths = _resolve_paths(**path_kwargs)
    for key in ('prefs', 'habits', 'store'):
        if paths[key].is_symlink() or paths[key].parent.is_symlink():
            return None, msg('bundle.symlink_path', path=key)

    cur_prefs = _read_safe_json(paths['prefs'], max_bytes=SPOKESPERSON.MAX_PREFS_BYTES) or {}
    cur_habits_doc = SPOKESPERSON.read_global_doc(paths['habits'])
    cur_taste = UI_TASTE.load_profile(paths['store'])
    packs_root = paths['store'] / 'packs'
    existing_pack_ids = (
        {d.name for d in packs_root.iterdir() if d.is_dir() and not d.is_symlink()}
        if packs_root.is_dir() and not packs_root.is_symlink()
        else set()
    )

    if mode == 'merge':
        next_habits, h_add, h_upd = _merge_by_id(cur_habits_doc['habits'], parsed['habits'])
    else:
        cur_by_id = {h['id']: h for h in cur_habits_doc['habits']}
        next_habits = parsed['habits']
        h_add = sum(1 for h in next_habits if h['id'] not in cur_by_id)
        h_upd = sum(1 for h in next_habits if h['id'] in cur_by_id and cur_by_id[h['id']] != h)

    if len(next_habits) > 40:
        return None, msg('bundle.too_many_rules')

    p_add = sum(1 for pk in parsed['packs'] if pk['id'] not in existing_pack_ids)
    p_upd = len(parsed['packs']) - p_add
    # Compare in the cleaned form, so a setting saved in an older shape is not reported as changed.
    cur_clean, _ = _clean_prefs_dict(cur_prefs)
    prefs_updated = [k for k in parsed['prefs'] if parsed['prefs'][k] != (cur_clean or cur_prefs).get(k)]

    summary = {
        'mode': mode,
        'dry_run': bool(dry_run),
        'prefs_updated': prefs_updated,
        'habits_added': h_add,
        'habits_updated': h_upd,
        'packs_added': p_add,
        'packs_updated': p_upd,
    }
    if dry_run:
        return summary, ''

    today = datetime.date.today().isoformat()
    # Overwrite replaces only what the bundle carries; machine-local prefs stay.
    next_prefs = {k: v for k, v in cur_prefs.items() if k in SPOKESPERSON.ALLOWED_PREFS_KEYS}
    next_prefs.update(parsed['prefs'])
    next_prefs['updated_at'] = today
    next_prefs.setdefault('report', 'plain')
    next_prefs.setdefault('ask', 'brief')
    _atomic_write_text(paths['prefs'], json.dumps(next_prefs, ensure_ascii=False, indent=2) + '\n')

    saved_h, w_err = SPOKESPERSON.write_global_doc(paths['habits'], next_habits)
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
            return None, msg('bundle.symlink_profile')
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
            return None, msg('bundle.symlink_pack', id=pk["id"])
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
    return summary, ''


def main(argv=None):
    parser = argparse.ArgumentParser(description='Export or import portable MAUS personal profile bundle')
    parser.add_argument('--prefs', default=None)
    parser.add_argument('--habits', default=None)
    parser.add_argument('--store', default=None)
    sub = parser.add_subparsers(dest='cmd', required=True)

    p_exp = sub.add_parser('export', help='Export portable MAUS profile JSON')
    p_exp.add_argument('--out', default='', help='Write output to file instead of stdout')

    p_imp = sub.add_parser('import', help='Import portable MAUS profile JSON')
    p_imp.add_argument('path', help='Path to profile bundle JSON')
    p_imp.add_argument('--mode', choices=('merge', 'overwrite'), default='merge')
    p_imp.add_argument('--dry-run', action='store_true')

    args = parser.parse_args(argv)
    pkw = {'prefs_path': args.prefs, 'habits_path': args.habits, 'store_dir': args.store}
    if args.cmd == 'export':
        bundle, summary, err = export_profile(**pkw)
        if err:
            print(err, file=sys.stderr)
            return 1
        raw_out = json.dumps(bundle, ensure_ascii=False, indent=2) + '\n'
        if args.out:
            out_path = SPOKESPERSON._resolve_config_arg(args.out, lambda: Path(args.out))
            if out_path.is_symlink():
                print(msg('bundle.symlink_export'), file=sys.stderr)
                return 1
            _atomic_write_text(out_path, raw_out)
            print(json.dumps({'ok': True, 'out': str(out_path), 'summary': summary}, ensure_ascii=False))
        else:
            print(raw_out, end='')
        return 0

    src = Path(args.path).expanduser()
    if src.is_symlink() or not src.is_file():
        print(msg('bundle.import_missing'), file=sys.stderr)
        return 1
    summary, err = import_profile(src.read_text(encoding='utf-8'), mode=args.mode, dry_run=args.dry_run, **pkw)
    if err:
        print(err, file=sys.stderr)
        return 1
    print(json.dumps({'ok': True, 'summary': summary}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
