"""Zero-dependency stdio MCP App server for MAUS Studio (Antigravity plugin)."""

import argparse
import datetime
import importlib.util
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True

SUPPORTED_TOOLS = ('ui', 'prompt', 'security:light', 'security:full')
HABIT_TRIGGERS = frozenset({'report', 'ui', 'code', 'scope'})
HABIT_SOURCES = frozenset({
    'manual',
    'captured_from_rejection',
    'learned_in_chat',
    'promoted_from_project',
})
CUSTOM_TOOL_CATEGORIES = frozenset({'design', 'memory', 'docs', 'testing', 'other'})
SECRET_LIKE_KEYS = frozenset({
    'api_key', 'apikey', 'token', 'secret', 'password',
    'authorization', 'cookie', 'access_token', 'private_key',
})
FORBIDDEN_PREF_KEYS = frozenset({
    'interruption',
    'interrupt',
    'interrupt_mode',
    'cadence',
    'sleep_mode',
    'unattended',
    'quiet_mode',
})
LANG_RE = re.compile(r'^[a-zA-Z]{2,8}(?:-[a-zA-Z0-9]{2,8})?$')
PACK_META_KEYS = (
    'id', 'name', 'mode', 'layout_archetype', 'plain_summary',
    'color_rationale', 'copy_voice', 'anti_slop', 'tension_hint',
    'whitespace_budget', 'dials', 'craft_limits', 'tags', 'not_for',
    'source_ref', 'css_file', 'design_file', 'specimen_file',
    'saved_at', 'imported_at',
)


def _find_repo_or_plugin_root():
    here = Path(__file__).resolve()
    plugin_root = here.parents[1]
    if (plugin_root / 'skills').is_dir():
        return plugin_root, None
    repo_root = here.parents[3]
    return None, repo_root


def _load_skill_tool(module_name, filename):
    plugin_root, repo_root = _find_repo_or_plugin_root()
    candidates = []
    if plugin_root is not None:
        for skill_dir in sorted((plugin_root / 'skills').glob('make-a-useful-slop*')):
            candidates.append(skill_dir / 'tools' / filename)
    if repo_root is not None:
        candidates.append(repo_root / 'skills' / 'make-a-useful-slop' / 'tools' / filename)
    for path in candidates:
        if path.is_file():
            spec = importlib.util.spec_from_file_location(module_name, str(path))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise FileNotFoundError(f'Could not locate skills/make-a-useful-slop/tools/{filename}')


UI_TASTE = _load_skill_tool('maus_ui_taste', 'ui_taste.py')
SPOKESPERSON = _load_skill_tool('maus_spokesperson', 'spokesperson.py')


def _resolve_builtin_dir(explicit):
    if explicit:
        return Path(explicit).expanduser().resolve()
    plugin_root, repo_root = _find_repo_or_plugin_root()
    if plugin_root is not None:
        for skill_dir in sorted((plugin_root / 'skills').glob('make-a-useful-slop*')):
            cand = skill_dir / 'resources' / 'templates' / 'ui-presets'
            if (cand / 'manifest.json').is_file():
                return cand
    if repo_root is not None:
        for cand in (
            repo_root / 'templates' / 'ui-presets',
            repo_root / 'skills' / 'make-a-useful-slop' / 'resources' / 'templates' / 'ui-presets',
        ):
            if (cand / 'manifest.json').is_file():
                return cand
    return UI_TASTE.default_builtin_dir()


def _resolve_version():
    plugin_root, repo_root = _find_repo_or_plugin_root()
    candidates = []
    if plugin_root is not None:
        for skill_dir in sorted((plugin_root / 'skills').glob('make-a-useful-slop*')):
            candidates.append(skill_dir / 'resources' / '.guardrails' / 'VERSION')
    if repo_root is not None:
        candidates.append(repo_root / '.guardrails' / 'VERSION')
    for path in candidates:
        if path.is_file():
            return path.read_text(encoding='utf-8').strip() or '0.8.0-beta'
    return '0.8.0-beta'


def _resolve_skill_dir():
    plugin_root, repo_root = _find_repo_or_plugin_root()
    if plugin_root is not None:
        for skill_dir in sorted((plugin_root / 'skills').glob('make-a-useful-slop*')):
            if (skill_dir / 'SKILL.md').is_file():
                return skill_dir
    if repo_root is not None:
        cand = repo_root / 'skills' / 'make-a-useful-slop'
        if (cand / 'SKILL.md').is_file():
            return cand
    return None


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


def _default_prefs_path():
    cfg_home = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(cfg_home) / 'make-a-useful-slop' / 'prefs.json'


def _default_habits_path():
    cfg_home = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(cfg_home) / 'make-a-useful-slop' / 'habits.json'


def _default_custom_tools_path():
    cfg_home = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(cfg_home) / 'make-a-useful-slop' / 'custom-tools.json'


def _default_projects_path():
    cfg_home = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(cfg_home) / 'make-a-useful-slop' / 'projects.json'


def _default_design_libraries_path():
    cfg_home = os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')
    return Path(cfg_home) / 'make-a-useful-slop' / 'design-libraries.json'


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


def _read_prefs(prefs_path):
    base = {
        'report': 'plain',
        'ask': 'brief',
        'lang': '',
        'lang_auto': False,
        'preference_learning': 'unset',
        'updated_at': '',
    }
    if not prefs_path or not prefs_path.is_file() or prefs_path.is_symlink():
        return base
    try:
        if prefs_path.stat().st_size > SPOKESPERSON.MAX_PREFS_BYTES:
            return base
        data = json.loads(prefs_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return base
    if not isinstance(data, dict):
        return base
    out = dict(base)
    if data.get('report') in ('plain', 'balanced', 'technical'):
        out['report'] = data['report']
    if data.get('ask') in ('brief', 'thorough'):
        out['ask'] = data['ask']
    if isinstance(data.get('lang'), str):
        out['lang'] = data['lang']
    if data.get('lang_auto') is True:
        out['lang_auto'] = True
    if data.get('preference_learning') in SPOKESPERSON.LEARNING_STATES:
        out['preference_learning'] = data['preference_learning']
    if data.get('studio_theme') in ('light', 'dark'):
        out['studio_theme'] = data['studio_theme']
    if isinstance(data.get('updated_at'), str):
        out['updated_at'] = data['updated_at']
    return out


def _extract_css_tokens(css_text):
    light_vars, dark_vars = {}, {}
    for match in UI_TASTE.THEME_BLOCK_RE.finditer(css_text):
        target = dark_vars if 'dark' in match.group(1).lower() else light_vars
        for key, val in UI_TASTE.PROP_RE.findall(match.group(2)):
            clean_val = val.strip()
            if not UI_TASTE.EXTERNAL_URL_RE.search(clean_val) and not UI_TASTE.UNSAFE_CSS_RE.search(clean_val):
                target[key.strip()] = clean_val
    return light_vars, dark_vars


def _build_card_preview_html(spec_text):
    if not isinstance(spec_text, str) or not spec_text.strip() or len(spec_text) > 65536:
        return ''
    if UI_TASTE.validate_specimen_html(spec_text):
        return ''
    styles = '\n'.join(
        m.group(1)
        for m in re.finditer(r'<style\b[^>]*>([\s\S]*?)</style>', spec_text, re.IGNORECASE)
    )
    showcase = ''
    for sec in re.finditer(
        r'<section\b[^>]*data-slide=["\']showcase["\'][^>]*>([\s\S]*?)</section>',
        spec_text,
        re.IGNORECASE,
    ):
        showcase = sec.group(0)
        break
    if not showcase:
        for sec in re.finditer(
            r'<section\b[^>]*data-slide=["\'][^"\']+["\'][^>]*>([\s\S]*?)</section>',
            spec_text,
            re.IGNORECASE,
        ):
            showcase = sec.group(0)
            break
    if not showcase:
        return spec_text[:48000]
    snippet = (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
        f'<style>{styles}\nhtml,body{{margin:0;width:1024px;height:768px;overflow:hidden;}}</style>'
        f'</head><body>{showcase}</body></html>'
    )
    return snippet if len(snippet) <= 49152 else ''


def _enrich_pack(item, base_dir, source):
    pack = {k: item[k] for k in PACK_META_KEYS if k in item}
    pack['id'] = str(pack.get('id', ''))
    pack['name'] = str(pack.get('name') or pack['id'])
    pack['mode'] = pack.get('mode') if pack.get('mode') in ('standard', 'creative') else 'standard'
    pack['source'] = source
    pack['tags'] = pack.get('tags') if isinstance(pack.get('tags'), dict) else {}
    pack['not_for'] = pack.get('not_for') if isinstance(pack.get('not_for'), list) else []
    raw_imgs = item.get('preview_images') if isinstance(item.get('preview_images'), list) else []
    pack['preview_images'] = [
        img.strip()
        for img in raw_imgs[:4]
        if isinstance(img, str)
        and len(img) <= 360000
        and re.match(r'^data:image/(png|jpeg|webp|svg\+xml);base64,[A-Za-z0-9+/=]+$', img.strip())
    ]
    pack['tokens'] = {'light': {}, 'dark': {}}
    pack['contrast_ok'] = True
    pack['contrast_issues'] = []

    css_rel = str(pack.get('css_file') or ('theme.css' if source == 'personal' else f"{pack['id']}.css"))
    base_resolved = base_dir.resolve()
    css_path = (base_resolved / css_rel).resolve()
    if base_resolved in css_path.parents and css_path.is_file():
        css_text = css_path.read_text(encoding='utf-8', errors='replace')
        light_vars, dark_vars = _extract_css_tokens(css_text)
        issues = UI_TASTE.check_theme_contrast(light_vars, dark_vars)
        pack['tokens'] = {'light': light_vars, 'dark': dark_vars}
        pack['contrast_ok'] = len(issues) == 0
        pack['contrast_issues'] = issues

    design_rel = str(pack.get('design_file') or 'DESIGN.md')
    specimen_rel = str(pack.get('specimen_file') or 'specimen.html')
    design_path = (base_resolved / design_rel).resolve()
    specimen_path = (base_resolved / specimen_rel).resolve()
    pack['has_design'] = (base_resolved in design_path.parents and not design_path.is_symlink() and design_path.is_file())
    has_spec = (base_resolved in specimen_path.parents and not specimen_path.is_symlink() and specimen_path.is_file())
    pack['has_specimen'] = has_spec
    pack['card_preview_html'] = ''
    if has_spec:
        try:
            spec_text = specimen_path.read_text(encoding='utf-8', errors='replace')
            pack['card_preview_html'] = _build_card_preview_html(spec_text)
        except OSError:
            pack['card_preview_html'] = ''
    return pack


def _collect_packs(store_dir, builtin_dir):
    packs = []
    if builtin_dir and (builtin_dir / 'manifest.json').is_file():
        try:
            data = json.loads((builtin_dir / 'manifest.json').read_text(encoding='utf-8'))
            for item in data.get('presets', []):
                if isinstance(item, dict) and UI_TASTE.SLUG_RE.fullmatch(str(item.get('id', ''))):
                    packs.append(_enrich_pack(item, builtin_dir, 'builtin'))
        except (OSError, json.JSONDecodeError):
            pass

    packs_dir = store_dir / 'packs'
    if packs_dir.is_dir():
        for entry in sorted(packs_dir.iterdir()):
            mf = entry / 'manifest.json'
            if not entry.is_dir() or not mf.is_file():
                continue
            if not UI_TASTE.SLUG_RE.fullmatch(entry.name):
                continue
            try:
                item = json.loads(mf.read_text(encoding='utf-8'))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(item, dict):
                item.setdefault('id', entry.name)
                packs.append(_enrich_pack(item, entry, 'personal'))
    return packs


def _parse_profile_file(profile_path):
    preset = ''
    modules_raw = None
    high_risk_paths = ''
    for raw in profile_path.read_text(encoding='utf-8', errors='replace').splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('preset='):
            preset = line.split('=', 1)[1].strip()
        elif line.startswith('modules='):
            modules_raw = line.split('=', 1)[1].strip()
        elif line.startswith('high_risk_paths='):
            high_risk_paths = line.split('=', 1)[1].strip()
    if modules_raw is None:
        if preset in ('heavy', 'strict'):
            modules = ['delivery', 'critique:full', 'review', 'structure', 'security:full']
        elif preset in ('medium', 'standard'):
            modules = ['delivery', 'critique:brief', 'review', 'security:light']
        else:
            modules = []
    else:
        modules = [m.strip() for m in modules_raw.split(',') if m.strip()]
    return preset, modules, high_risk_paths, (modules_raw is not None)


def _summarize_frontend_pack(repo_root):
    pack_path = repo_root / 'docs' / 'spec' / '03-frontend-pack.md'
    if not pack_path.is_file():
        return {'present': False, 'path': str(pack_path), 'sections': {}}
    sections = {}
    current = ''
    for raw in pack_path.read_text(encoding='utf-8', errors='replace').splitlines():
        line = raw.strip()
        if line.startswith('#'):
            current = line.lstrip('# ').strip()
            continue
        if current and line and current not in sections:
            sections[current] = line.lstrip('-*0123456789. ').strip()[:180]
    return {'present': True, 'path': str(pack_path), 'sections': sections}


def _summarize_design_brief(repo_root):
    brief_path = repo_root / 'docs' / 'design' / 'brief.md'
    if not brief_path.is_file() or brief_path.is_symlink():
        return {'present': False, 'path': str(brief_path), 'title': '', 'sections': {}}
    title = ''
    sections = {}
    current = ''
    for raw in brief_path.read_text(encoding='utf-8', errors='replace').splitlines():
        line = raw.strip()
        if line.startswith('# ') and not title:
            title = line[2:].strip()[:120]
            continue
        if line.startswith('##'):
            current = line.lstrip('# ').strip()
            continue
        if current and line and current not in sections:
            sections[current] = line.lstrip('-*0123456789. ').strip()[:180]
    return {'present': True, 'path': str(brief_path), 'title': title, 'sections': sections}


def _read_habits(habits_path):
    return SPOKESPERSON.read_global_doc(habits_path)


def _validate_habits_list(raw_habits):
    return SPOKESPERSON.validate_entries(raw_habits)


def _slugify_tool_id(raw_id, fallback='host-plugin'):
    cleaned = re.sub(r'[^a-z0-9-]+', '-', str(raw_id or '').lower()).strip('-')[:36]
    return cleaned or fallback


def _collect_detected_memory_tools(custom_tools_doc, host_plugins):
    tools = []
    seen = set()
    for t in (custom_tools_doc or {}).get('tools', []):
        if t.get('category') != 'memory' or not t.get('id'):
            continue
        seen.add(t['id'])
        tools.append({
            'id': t['id'],
            'name': t.get('name') or t['id'],
            'source': 'custom',
            'detected_via': list(t.get('detected_via') or []),
        })
    for p in host_plugins or []:
        pid = str(p.get('id', '')).strip()
        if not pid:
            continue
        slug_id = _slugify_tool_id(pid, 'host-plugin')
        if slug_id in seen or pid in seen:
            continue
        hay = f"{pid} {p.get('name', '')} {p.get('description', '')}".lower()
        if 'valise' in hay or 'memory' in hay or re.search(r'(?:^|[-_ ])memo(?:$|[-_ ])', hay):
            seen.add(slug_id)
            seen.add(pid)
            tools.append({
                'id': slug_id,
                'name': p.get('name') or pid,
                'source': 'host-plugin',
                'detected_via': [f'host-plugin:{pid}'],
            })
    return tools


def _clean_str_list(raw, max_items=12, max_len=200):
    if raw is None:
        return []
    if not isinstance(raw, list):
        return None
    out = []
    seen = set()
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


def _validate_custom_tools_list(raw_tools):
    if not isinstance(raw_tools, list):
        return None, 'tools 必须是数组。'
    if len(raw_tools) > 40:
        return None, '自定义工具最多保存 40 项。'
    cleaned = []
    seen_ids = set()
    for item in raw_tools:
        if not isinstance(item, dict):
            return None, '每个自定义工具必须是对象。'
        bad_secret_keys = [k for k in item if str(k).lower() in SECRET_LIKE_KEYS]
        if bad_secret_keys:
            return None, f'禁止在自定义工具配置中保存密钥或凭据字段: {", ".join(sorted(bad_secret_keys))}'
        tid = str(item.get('id', '')).strip()
        if not UI_TASTE.SLUG_RE.fullmatch(tid):
            return None, f'非法的工具 ID "{tid}"（仅允许小写字母、数字和连字符）。'
        if tid in seen_ids:
            return None, f'重复的工具 ID "{tid}"。'
        seen_ids.add(tid)
        tname = item.get('name')
        if not isinstance(tname, str) or not tname.strip():
            return None, f'工具 "{tid}" 缺少名称。'
        name_clean = re.sub(r'[\r\n\t]+', ' ', tname).strip()[:80]
        cat = str(item.get('category', 'other')).strip()
        if cat not in CUSTOM_TOOL_CATEGORIES:
            return None, f'工具 "{tid}" 分类 "{cat}" 无效。'
        pricing = str(item.get('pricing', 'custom')).strip()[:40] or 'custom'
        mcp_kws = _clean_str_list(item.get('probe_mcp_keywords', []), max_items=10, max_len=60)
        bins = _clean_str_list(item.get('probe_bins', []), max_items=8, max_len=60)
        caps = _clean_str_list(item.get('capabilities', []), max_items=12, max_len=80)
        prompts = _clean_str_list(item.get('quick_prompts', []), max_items=6, max_len=200)
        if any(v is None for v in (mcp_kws, bins, caps, prompts)):
            return None, f'工具 "{tid}" 的关键词/命令行/能力/快捷指令列表必须为字符串数组。'
        hint = item.get('onboarding_hint', '')
        if not isinstance(hint, str):
            return None, f'工具 "{tid}" 的接入说明必须是字符串。'
        hint_clean = re.sub(r'[\r\n\t]+', ' ', hint).strip()[:240]
        usage_guide = item.get('usage_guide', '')
        if not isinstance(usage_guide, str):
            return None, f'工具 "{tid}" 的调用说明(usage_guide)必须是字符串。'
        usage_clean = re.sub(r'[\r\n\t]+', ' ', usage_guide).strip()[:400]
        url = item.get('official_url', '')
        if not isinstance(url, str):
            return None, f'工具 "{tid}" 的官方链接必须是字符串。'
        url_clean = url.strip()[:240]
        if url_clean and not re.fullmatch(r'https://[^\s<>"\']+', url_clean, re.IGNORECASE):
            return None, f'工具 "{tid}" 的 official_url 仅允许 https:// 链接或留空。'
        detected_via = [f'cli-bin:{b}' for b in bins if b and shutil.which(b)]
        tool_rec = {
            'id': tid,
            'name': name_clean,
            'category': cat,
            'pricing': pricing,
            'probe_mcp_keywords': mcp_kws,
            'probe_bins': bins,
            'capabilities': caps,
            'quick_prompts': prompts,
            'onboarding_hint': hint_clean,
            'official_url': url_clean,
            'detected_via': detected_via,
        }
        if usage_clean:
            tool_rec['usage_guide'] = usage_clean
        cleaned.append(tool_rec)
    return cleaned, ''


def _read_custom_tools(custom_path):
    base = {'schema': 'maus-custom-tools-1', 'tools': [], 'updated_at': ''}
    if not custom_path.is_file() or custom_path.is_symlink():
        return base
    try:
        data = json.loads(custom_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return base
    if not isinstance(data, dict):
        return base
    valid, _err = _validate_custom_tools_list(data.get('tools', []))
    if valid is None:
        return base
    out = dict(base)
    out['tools'] = valid
    if isinstance(data.get('updated_at'), str):
        out['updated_at'] = data['updated_at']
    return out


def _validate_design_libraries_list(raw_libs):
    if not isinstance(raw_libs, list):
        return None, 'libraries 必须是数组。'
    if len(raw_libs) > 40:
        return None, '外部设计库最多保存 40 条。'
    cleaned = []
    seen_ids = set()
    today = datetime.date.today().isoformat()
    for item in raw_libs:
        if not isinstance(item, dict):
            return None, '每个外部设计库条目必须是对象。'
        bad_secret_keys = [k for k in item if str(k).lower() in SECRET_LIKE_KEYS]
        if bad_secret_keys:
            return None, f'禁止在设计库配置中保存密钥或凭据字段: {", ".join(sorted(bad_secret_keys))}'
        lid = str(item.get('id', '')).strip()
        if not UI_TASTE.SLUG_RE.fullmatch(lid):
            return None, f'非法的设计库 ID "{lid}"（仅允许小写字母、数字和连字符）。'
        if lid in seen_ids:
            return None, f'重复的设计库 ID "{lid}"。'
        seen_ids.add(lid)
        lname = item.get('name')
        if not isinstance(lname, str) or not lname.strip():
            return None, f'设计库 "{lid}" 缺少名称。'
        name_clean = re.sub(r'[\r\n\t]+', ' ', lname).strip()[:80]
        raw_tool_id = item.get('tool_id')
        if not isinstance(raw_tool_id, str) or not raw_tool_id.strip():
            return None, f'设计库 "{lid}" 缺少所属工具 ID。'
        tool_id = raw_tool_id.strip()[:60]
        raw_tool_name = item.get('tool_name')
        tool_name = (raw_tool_name.strip()[:80] if isinstance(raw_tool_name, str) and raw_tool_name.strip() else tool_id)
        loc = item.get('location')
        if not isinstance(loc, str) or not loc.strip():
            return None, f'设计库 "{lid}" 缺少链接或项目路径。'
        loc_clean = re.sub(r'[\r\n\t]+', ' ', loc).strip()[:300]
        lower_loc = loc_clean.lower()
        if lower_loc.startswith(('http://', 'javascript:', 'data:')) or '<script' in lower_loc or '</style' in lower_loc:
            return None, f'设计库 "{lid}" 的位置仅允许 https:// 安全链接或项目键名/路径。'
        tags = _clean_str_list(item.get('tags', []), max_items=10, max_len=24)
        if tags is None:
            return None, f'设计库 "{lid}" 的 tags 必须是字符串数组。'
        note = item.get('note', '')
        if not isinstance(note, str):
            return None, f'设计库 "{lid}" 的备注必须是字符串。'
        note_clean = re.sub(r'[\r\n\t]+', ' ', note).strip()[:200]
        added_at = str(item.get('added_at') or today).strip()[:20]
        cleaned.append({
            'id': lid,
            'name': name_clean,
            'tool_id': tool_id,
            'tool_name': tool_name,
            'location': loc_clean,
            'tags': tags,
            'note': note_clean,
            'added_at': added_at,
        })
    return cleaned, ''


def _read_design_libraries(lib_path):
    base = {'schema': 'maus-design-libraries-1', 'libraries': [], 'updated_at': ''}
    if not lib_path or not lib_path.is_file() or lib_path.is_symlink():
        return base
    try:
        data = json.loads(lib_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return base
    if not isinstance(data, dict):
        return base
    valid, _err = _validate_design_libraries_list(data.get('libraries', []))
    if valid is None:
        return base
    out = dict(base)
    out['libraries'] = valid
    if isinstance(data.get('updated_at'), str):
        out['updated_at'] = data['updated_at']
    return out


def _load_registry_dir_tools(registry_dir):
    if not registry_dir or not registry_dir.is_dir() or registry_dir.is_symlink():
        return []
    found = []
    for entry in sorted(registry_dir.glob('*.json'))[:50]:
        if not entry.is_file() or entry.is_symlink():
            continue
        try:
            raw = json.loads(entry.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(raw, dict):
            continue
        cand = dict(raw)
        if not cand.get('id'):
            cand['id'] = entry.stem.lower().replace('_', '-')
        valid, _err = _validate_custom_tools_list([cand])
        if not valid:
            continue
        rec = dict(valid[0])
        rec['registry_file'] = entry.name
        via = list(rec.get('detected_via') or [])
        tag = f'maus-registry:{entry.name}'
        if tag not in via:
            via.append(tag)
        rec['detected_via'] = via
        found.append(rec)
    return found


def _sort_projects(entries):
    return sorted(entries, key=lambda item: (0 if item.get('pinned') else 1))


def _read_projects(projects_path):
    base = {'schema': 'maus-projects-1', 'active_workspace': '', 'projects': []}
    if not projects_path or not projects_path.is_file() or projects_path.is_symlink():
        return base
    try:
        data = json.loads(projects_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return base
    if not isinstance(data, dict):
        return base
    out = dict(base)
    active = data.get('active_workspace')
    if isinstance(active, str) and active.strip():
        out['active_workspace'] = active.strip()
    seen = set()
    entries = []
    for item in data.get('projects', []):
        if not isinstance(item, dict):
            continue
        wp = item.get('workspace_path')
        if not isinstance(wp, str) or not wp.strip():
            continue
        norm_wp = wp.strip()
        if norm_wp in seen:
            continue
        seen.add(norm_wp)
        name = item.get('name') if isinstance(item.get('name'), str) and item.get('name').strip() else Path(norm_wp).name or norm_wp
        last_used = item.get('last_used') if isinstance(item.get('last_used'), str) else ''
        note = re.sub(r'[\r\n\t]+', ' ', str(item.get('note') or '')).strip()[:160]
        pinned = item.get('pinned') is True
        entries.append({
            'workspace_path': norm_wp,
            'name': name.strip()[:80],
            'last_used': last_used[:20],
            'pinned': pinned,
            'note': note,
        })
        if len(entries) >= 20:
            break
    out['projects'] = _sort_projects(entries)
    return out


def _save_projects(projects_path, doc):
    if projects_path.is_symlink():
        return
    _atomic_write_text(projects_path, json.dumps(doc, ensure_ascii=False, indent=2) + '\n')


def _upsert_project(projects_path, workspace_path):
    ws = Path(workspace_path).expanduser().resolve()
    if not ws.is_dir():
        return _read_projects(projects_path)
    ws_str = str(ws)
    doc = _read_projects(projects_path)
    today = datetime.date.today().isoformat()
    existing = next((p for p in doc['projects'] if p.get('workspace_path') == ws_str), None)
    filtered = [p for p in doc['projects'] if p.get('workspace_path') != ws_str]
    entry = {
        'workspace_path': ws_str,
        'name': (existing.get('name') if existing else '') or (ws.name or ws_str),
        'last_used': today,
        'pinned': bool(existing.get('pinned')) if existing else False,
        'note': (existing.get('note') or '') if existing else '',
    }
    doc['projects'] = _sort_projects(([entry] + filtered)[:20])
    doc['active_workspace'] = ws_str
    _save_projects(projects_path, doc)
    return doc


def _update_project(projects_path, workspace_path, name=None, note=None, pinned=None):
    ws_str = str(Path(workspace_path).expanduser().resolve()) if workspace_path else ''
    raw_str = str(workspace_path or '').strip()
    doc = _read_projects(projects_path)
    found = False
    next_entries = []
    for item in doc['projects']:
        if item.get('workspace_path') in (ws_str, raw_str):
            found = True
            updated = dict(item)
            if name is not None:
                clean_name = re.sub(r'[\r\n\t]+', ' ', name).strip()[:80]
                if not clean_name:
                    return None, '项目名称不能为空。'
                updated['name'] = clean_name
            if note is not None:
                updated['note'] = re.sub(r'[\r\n\t]+', ' ', note).strip()[:160]
            if pinned is not None:
                updated['pinned'] = bool(pinned)
            next_entries.append(updated)
        else:
            next_entries.append(item)
    if not found:
        return None, '未在已登记列表里找到该项目。'
    doc['projects'] = _sort_projects(next_entries)
    _save_projects(projects_path, doc)
    return doc, None


def _remove_project(projects_path, workspace_path):
    ws_str = str(Path(workspace_path).expanduser().resolve()) if workspace_path else ''
    raw_str = str(workspace_path or '').strip()
    doc = _read_projects(projects_path)
    doc['projects'] = [p for p in doc['projects'] if p.get('workspace_path') not in (ws_str, raw_str)]
    if doc['active_workspace'] in (ws_str, raw_str):
        doc['active_workspace'] = ''
        for p in doc['projects']:
            cand = Path(p['workspace_path'])
            if cand.is_dir():
                doc['active_workspace'] = p['workspace_path']
                break
    _save_projects(projects_path, doc)
    return doc


def _read_active_session(session_path):
    if not session_path or session_path.is_symlink() or session_path.parent.is_symlink() or not session_path.is_file():
        return {}, []
    try:
        if session_path.stat().st_size > 32768:
            return {}, []
        data = json.loads(session_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return {}, []
    if not isinstance(data, dict):
        return {}, []
    live = {}
    wp = str(data.get('workspace_path') or '').strip()
    if wp:
        cand = Path(wp).expanduser().resolve()
        if cand.is_dir() and cand != cand.parent:
            live = {
                'workspace_path': str(cand),
                'name': (str(data.get('name') or cand.name or cand)).strip()[:80],
                'conversation_id': str(data.get('conversation_id') or '')[:120],
                'updated_at': str(data.get('updated_at') or '')[:32],
            }
    recents = []
    seen = set()
    for item in (data.get('recent_sessions') or []):
        if not isinstance(item, dict):
            continue
        rwp = str(item.get('workspace_path') or '').strip()
        if not rwp:
            continue
        rcand = Path(rwp).expanduser().resolve()
        rstr = str(rcand)
        if not rcand.is_dir() or rcand == rcand.parent or rstr in seen:
            continue
        seen.add(rstr)
        recents.append({
            'workspace_path': rstr,
            'name': (str(item.get('name') or rcand.name or rstr)).strip()[:80],
            'conversation_id': str(item.get('conversation_id') or '')[:120],
            'updated_at': str(item.get('updated_at') or '')[:32],
        })
        if len(recents) >= 8:
            break
    return live, recents


def _enrich_saved_projects(entries):
    out = []
    for item in entries:
        wp = item.get('workspace_path', '')
        enriched = dict(item)
        cand = Path(wp).expanduser()
        if cand.is_dir():
            ps = _read_project_state(wp)
            enriched['exists'] = True
            enriched['profile_exists'] = bool(ps.get('profile_exists'))
            enriched['package_label'] = ps.get('package_label') or '未开启保护'
            enriched['sealed'] = bool(ps.get('sealed'))
        else:
            enriched['exists'] = False
            enriched['profile_exists'] = False
            enriched['package_label'] = '目录不存在'
            enriched['sealed'] = False
        out.append(enriched)
    return out


def _is_safe_repo_match(ws, match):
    try:
        rel = match.relative_to(ws)
    except ValueError:
        return False
    cur = ws
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            return False
    try:
        match.resolve().relative_to(ws.resolve())
    except (OSError, ValueError):
        return False
    return match.exists()


def _extract_mcp_server_keys(cfg_path):
    """Read only top-level mcpServers names from a JSON config without inspecting values or secrets."""
    if not cfg_path or not cfg_path.is_file() or cfg_path.is_symlink():
        return []
    try:
        data = json.loads(cfg_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(data, dict):
        return []
    servers = data.get('mcpServers')
    if not isinstance(servers, dict):
        return []
    return [str(k).strip() for k in servers if str(k).strip()]


def _discover_host_plugins_and_mcps(plugins_dirs=None, mcp_configs=None, workspace_path=''):
    """Discover installed host plugins and MCP server names safely (metadata/keys only, zero secrets)."""
    explicit_plugins = []
    for raw_p in (plugins_dirs or []):
        if str(raw_p).strip():
            cand = Path(raw_p).expanduser()
            if not cand.is_symlink():
                explicit_plugins.append(cand.resolve())
    explicit_mcps = []
    for raw_m in (mcp_configs or []):
        if str(raw_m).strip():
            cand = Path(raw_m).expanduser()
            if not cand.is_symlink():
                explicit_mcps.append(cand.resolve())

    scan_plugin_roots = list(explicit_plugins)
    scan_mcp_files = list(explicit_mcps)

    if not explicit_plugins and not explicit_mcps:
        seen_roots = set()
        seen_mcps = set()

        def _add_plugin_root(p_dir):
            if not p_dir or not p_dir.is_dir() or p_dir.is_symlink():
                return
            rp = str(p_dir.resolve())
            if rp not in seen_roots:
                seen_roots.add(rp)
                scan_plugin_roots.append(p_dir)

        def _add_mcp_file(m_file):
            if not m_file or not m_file.is_file() or m_file.is_symlink():
                return
            rm = str(m_file.resolve())
            if rm not in seen_mcps:
                seen_mcps.add(rm)
                scan_mcp_files.append(m_file)

        gemini_dir = os.environ.get('ANTIGRAVITY_GEMINI_DIR', '').strip()
        if gemini_dir:
            gd = Path(gemini_dir).expanduser()
            _add_plugin_root(gd / 'config' / 'plugins')
            _add_mcp_file(gd / 'antigravity' / 'mcp_config.json')

        app_data_dir = os.environ.get('ANTIGRAVITY_APP_DATA_DIR', '').strip()
        if app_data_dir:
            ad = Path(app_data_dir).expanduser()
            _add_plugin_root(ad.parent / 'config' / 'plugins')
            _add_mcp_file(ad / 'mcp_config.json')

        raw_here = Path(os.path.abspath(__file__))
        if raw_here.parent.name == 'mcp' and raw_here.parent.parent.parent.name == 'plugins':
            raw_plugins = raw_here.parent.parent.parent
            _add_plugin_root(raw_plugins)
            _add_mcp_file(raw_plugins.parent.parent / 'antigravity' / 'mcp_config.json')

        home_gemini = Path.home() / '.gemini'
        _add_plugin_root(home_gemini / 'config' / 'plugins')
        _add_mcp_file(home_gemini / 'antigravity' / 'mcp_config.json')

        here = Path(__file__).resolve()
        if here.parent.name == 'mcp' and here.parent.parent.parent.name == 'plugins':
            sibling_plugins = here.parent.parent.parent
            _add_plugin_root(sibling_plugins)
            _add_mcp_file(sibling_plugins.parent.parent / 'antigravity' / 'mcp_config.json')

    if workspace_path and isinstance(workspace_path, str):
        ws = Path(workspace_path).expanduser().resolve()
        ws_mcp = ws / '.mcp.json'
        if ws.is_dir() and _is_safe_repo_match(ws, ws_mcp):
            scan_mcp_files.append(ws_mcp)

    self_ids = {'make-a-useful-slop', 'make-a-useful-slop-official'}
    host_tokens = []
    host_plugins = []
    seen_plugin_ids = set()

    for p_root in scan_plugin_roots:
        if not p_root.is_dir() or p_root.is_symlink():
            continue
        for entry in sorted(p_root.iterdir()):
            if not entry.is_dir() or entry.is_symlink():
                continue
            dir_id = entry.name.strip()
            if not dir_id or dir_id in self_ids or dir_id in seen_plugin_ids:
                continue
            pj = entry / 'plugin.json'
            if not pj.is_file() or pj.is_symlink():
                continue
            try:
                pdata = json.loads(pj.read_text(encoding='utf-8'))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(pdata, dict):
                continue
            seen_plugin_ids.add(dir_id)
            raw_disp = pdata.get('displayName') or pdata.get('name') or dir_id
            disp_name = raw_disp.strip() if isinstance(raw_disp, str) and raw_disp.strip() else dir_id
            desc = pdata.get('description') if isinstance(pdata.get('description'), str) else ''
            desc = re.sub(r'[\r\n\t]+', ' ', desc).strip()[:140]
            plugin_rec = {
                'id': dir_id,
                'name': disp_name[:80],
                'source': 'host-plugin',
                'description': desc,
                'matched_tool_ids': [],
            }
            host_plugins.append(plugin_rec)
            host_tokens.append((dir_id.lower(), f'host-plugin:{dir_id}', dir_id))
            host_tokens.append((disp_name.lower(), f'host-plugin:{dir_id}', dir_id))
            if isinstance(pdata.get('name'), str) and pdata['name'].strip():
                host_tokens.append((pdata['name'].strip().lower(), f'host-plugin:{dir_id}', dir_id))
            for mcp_cand in (pj, entry / '.mcp.json', entry / 'mcp_config.json', entry / 'mcp.json'):
                for skey in _extract_mcp_server_keys(mcp_cand):
                    host_tokens.append((skey.lower(), f'host-plugin:{dir_id}', dir_id))

    for cfg_file in scan_mcp_files:
        for skey in _extract_mcp_server_keys(cfg_file):
            host_tokens.append((skey.lower(), f'host-mcp:{skey}', ''))

    return host_tokens, host_plugins


def _match_keywords_against_tokens(keywords, host_tokens, tool_id, plugins_by_id):
    via = []
    seen_via = set()
    for raw_kw in keywords or []:
        kw = str(raw_kw).strip().lower()
        if len(kw) < 2:
            continue
        for tok, source_tag, plugin_id in host_tokens:
            if kw in tok:
                if source_tag not in seen_via:
                    seen_via.add(source_tag)
                    via.append(source_tag)
                if plugin_id and plugin_id in plugins_by_id:
                    matched = plugins_by_id[plugin_id]['matched_tool_ids']
                    if tool_id not in matched:
                        matched.append(tool_id)
    return via


def _enrich_custom_tools_detection(custom_doc, host_tokens, plugins_by_id):
    tools = custom_doc.get('tools') or []
    out = []
    for raw in tools:
        item = dict(raw)
        via = list(item.get('detected_via') or [])
        seen_tags = set(via)
        matched_via = _match_keywords_against_tokens(
            item.get('probe_mcp_keywords', []),
            host_tokens,
            item.get('id', ''),
            plugins_by_id,
        )
        for tag in matched_via:
            if tag not in seen_tags:
                seen_tags.add(tag)
                via.append(tag)
        for b in item.get('probe_bins', []):
            if b and shutil.which(str(b)):
                tag = f'cli-bin:{b}'
                if tag not in seen_tags:
                    seen_tags.add(tag)
                    via.append(tag)
        item['detected_via'] = via
        out.append(item)
    res = dict(custom_doc)
    res['tools'] = out
    return res


def _load_design_tools_catalog(builtin_dir, workspace_path='', host_tokens=None, plugins_by_id=None):
    if not builtin_dir:
        return []
    cat_path = builtin_dir / 'design-tools.json'
    if not cat_path.is_file():
        return []
    try:
        data = json.loads(cat_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return []
    raw_tools = data.get('tools')
    if not isinstance(raw_tools, list):
        return []
    ws = None
    if workspace_path and isinstance(workspace_path, str):
        cand = Path(workspace_path).expanduser().resolve()
        if cand.is_dir():
            ws = cand
    tokens = host_tokens or []
    p_map = plugins_by_id or {}
    out = []
    for t in raw_tools:
        if not isinstance(t, dict) or not t.get('id'):
            continue
        via = _match_keywords_against_tokens(t.get('probe_mcp_keywords', []), tokens, t['id'], p_map)
        for b in t.get('probe_bins', []):
            if b and shutil.which(str(b)):
                tag = f'cli-bin:{b}'
                if tag not in via:
                    via.append(tag)
        if ws is not None:
            for pat in t.get('probe_repo_globs', []):
                if not pat or Path(str(pat)).is_absolute() or '..' in Path(str(pat)).parts:
                    continue
                try:
                    if any(_is_safe_repo_match(ws, m) for m in ws.glob(str(pat))):
                        tag = f'repo-file:{pat}'
                        if tag not in via:
                            via.append(tag)
                except OSError:
                    continue
        item = {k: t[k] for k in ('id', 'name', 'role', 'pricing', 'license', 'categories',
                                   'capabilities', 'best_for', 'pitfall', 'install_hint', 'official_url') if k in t}
        item['detected_via'] = via
        out.append(item)
    return out


def _resolve_workspace_path(workspace_path):
    if workspace_path and isinstance(workspace_path, str) and workspace_path.strip():
        return workspace_path.strip()
    if os.environ.get('MAUS_DISABLE_AUTO_CWD') == '1':
        return ''
    try:
        cwd = Path.cwd().resolve()
    except OSError:
        return ''
    if (cwd / '.guardrails' / 'profile').is_file() or (cwd / '.git').exists():
        return str(cwd)
    return ''


def _read_project_state(workspace_path):
    if not workspace_path or not isinstance(workspace_path, str):
        return {
            'loaded': False,
            'workspace_path': '',
            'profile_exists': False,
            'package_label': '未加载项目',
            'preset': '',
            'modules': [],
            'high_risk_paths': '',
            'sealed': False,
            'seal_reason': '',
            'editable': False,
            'frontend_pack': {'present': False, 'path': '', 'sections': {}},
            'design_brief': {'present': False, 'path': '', 'title': '', 'sections': {}},
        }
    ws = Path(workspace_path).expanduser().resolve()
    if not ws.is_dir():
        return {
            'loaded': False,
            'workspace_path': str(ws),
            'error': '目录不存在，请检查工作区路径。',
            'profile_exists': False,
            'package_label': '路径无效',
            'preset': '',
            'modules': [],
            'high_risk_paths': '',
            'sealed': False,
            'seal_reason': '',
            'editable': False,
            'frontend_pack': {'present': False, 'path': '', 'sections': {}},
            'design_brief': {'present': False, 'path': '', 'title': '', 'sections': {}},
        }
    profile_path = ws / '.guardrails' / 'profile'
    manifest_path = ws / '.guardrails' / 'manifest.sha256'
    manifest_exists = manifest_path.exists() or manifest_path.is_symlink()
    frontend_pack = _summarize_frontend_pack(ws)
    design_brief = _summarize_design_brief(ws)
    if not profile_path.is_file() or profile_path.is_symlink():
        return {
            'loaded': True,
            'workspace_path': str(ws),
            'profile_exists': False,
            'package_label': '轻量或未初始化',
            'preset': '',
            'modules': [],
            'high_risk_paths': '',
            'sealed': manifest_exists,
            'seal_reason': '检测到安全防篡改清单' if manifest_exists else '',
            'editable': False,
            'frontend_pack': frontend_pack,
            'design_brief': design_brief,
        }
    preset, modules, high_risk_paths, _ = _parse_profile_file(profile_path)
    sealed = preset in ('heavy', 'strict') or bool(high_risk_paths) or manifest_exists
    reasons = []
    if preset in ('heavy', 'strict'):
        reasons.append('严格档项目')
    if high_risk_paths:
        reasons.append('已配置高风险路径')
    if manifest_exists:
        reasons.append('存在防篡改密封清单')
    pkg_label = '严格' if preset in ('heavy', 'strict') else ('标准' if preset in ('medium', 'standard') else '未识别')
    return {
        'loaded': True,
        'workspace_path': str(ws),
        'profile_exists': True,
        'package_label': pkg_label,
        'preset': preset,
        'modules': modules,
        'high_risk_paths': high_risk_paths,
        'sealed': sealed,
        'seal_reason': ' / '.join(reasons),
        'editable': (not sealed) and (preset in ('medium', 'standard')),
        'frontend_pack': frontend_pack,
        'design_brief': design_brief,
    }


def _clean_traits(values):
    if not isinstance(values, list):
        return []
    out, seen = [], set()
    for raw in values:
        if not isinstance(raw, str):
            continue
        item = re.sub(r'[\r\n\t]+', ' ', raw).strip()[:80]
        if item and item not in seen:
            seen.add(item)
            out.append(item)
        if len(out) >= 30:
            break
    return out


class MausStudioServer:
    def __init__(self, args):
        self.title = args.title
        self.store_dir = Path(args.store).expanduser().resolve() if args.store else UI_TASTE.default_store_dir()
        self.prefs_path = SPOKESPERSON._resolve_config_arg(args.prefs, _default_prefs_path)
        self.habits_path = SPOKESPERSON._resolve_config_arg(args.habits, _default_habits_path)
        self.custom_tools_path = (
            Path(args.custom_tools).expanduser().resolve() if args.custom_tools else _default_custom_tools_path()
        )
        self.tools_registry_dir = self.custom_tools_path.parent / 'tools'
        self.projects_path = Path(args.projects).expanduser().resolve() if getattr(args, 'projects', None) else _default_projects_path()
        self.design_libraries_path = (
            Path(args.design_libraries).expanduser().resolve()
            if getattr(args, 'design_libraries', None)
            else _default_design_libraries_path()
        )
        self.builtin_dir = _resolve_builtin_dir(args.builtin_dir)
        self.skill_dir = _resolve_skill_dir()
        self.shortcut_prefix = (
            'maus-o'
            if (self.skill_dir is not None and self.skill_dir.name == 'make-a-useful-slop-official')
            else 'maus'
        )
        self.html_override = Path(args.html).expanduser().resolve() if args.html else None
        raw_pdirs = list(getattr(args, 'plugins_dir', None) or [])
        env_pdirs = os.environ.get('MAUS_HOST_PLUGINS_DIR', '').strip()
        if env_pdirs and not raw_pdirs:
            raw_pdirs = [p for p in env_pdirs.split(os.pathsep) if p.strip()]
        self.plugins_dirs = raw_pdirs
        self.mcp_configs = list(getattr(args, 'mcp_config', None) or [])
        self.version = _resolve_version()

    def resolve_html_path(self):
        env_html = os.environ.get('MAUS_STUDIO_HTML', '').strip()
        if env_html:
            return Path(env_html).expanduser().resolve()
        if self.html_override is not None:
            return self.html_override
        return Path(__file__).resolve().parent / 'studio.html'

    def build_state(self, workspace_path='', persist_explicit=False, allow_cwd_fallback=True):
        projects_doc = _read_projects(self.projects_path)
        live_session, recent_sessions = _read_active_session(self.projects_path.with_name('active-session.json'))
        if workspace_path and isinstance(workspace_path, str) and workspace_path.strip():
            eff_ws = workspace_path.strip()
            if persist_explicit and Path(eff_ws).expanduser().is_dir():
                projects_doc = _upsert_project(self.projects_path, eff_ws)
        else:
            eff_ws = ''
            active_cand = projects_doc.get('active_workspace', '')
            if active_cand and Path(active_cand).expanduser().is_dir():
                eff_ws = active_cand
            else:
                for item in projects_doc.get('projects', []):
                    wp = item.get('workspace_path', '')
                    if wp and Path(wp).expanduser().is_dir():
                        eff_ws = wp
                        break
            if not eff_ws and live_session.get('workspace_path') and allow_cwd_fallback:
                eff_ws = live_session['workspace_path']
            if not eff_ws and allow_cwd_fallback and not self.projects_path.exists():
                eff_ws = _resolve_workspace_path('')

        try:
            taste_profile = UI_TASTE.load_profile(self.store_dir)
        except (OSError, json.JSONDecodeError):
            taste_profile = UI_TASTE.empty_profile()
        host_tokens, host_plugins = _discover_host_plugins_and_mcps(
            self.plugins_dirs,
            self.mcp_configs,
            eff_ws,
        )
        plugins_by_id = {p['id']: p for p in host_plugins}
        design_tools = _load_design_tools_catalog(self.builtin_dir, eff_ws, host_tokens, plugins_by_id)
        custom_doc = _read_custom_tools(self.custom_tools_path)
        seen_cids = {t['id'] for t in custom_doc.get('tools', [])}
        merged_custom = list(custom_doc.get('tools', []))
        for reg_tool in _load_registry_dir_tools(self.tools_registry_dir):
            if reg_tool['id'] not in seen_cids:
                seen_cids.add(reg_tool['id'])
                merged_custom.append(reg_tool)
        custom_doc['tools'] = merged_custom
        custom_tools = _enrich_custom_tools_detection(custom_doc, host_tokens, plugins_by_id)
        prefs_doc = _read_prefs(self.prefs_path)
        habits_doc = _read_habits(self.habits_path)
        proj_prefs_file = SPOKESPERSON.project_prefs_path(eff_ws)
        return {
            'version': self.version,
            'title': self.title,
            'prefs': prefs_doc,
            'taste_profile': taste_profile,
            'habits': habits_doc,
            'project_habits': SPOKESPERSON.read_project_doc(eff_ws),
            'spokesperson': {
                'preference_learning': prefs_doc.get('preference_learning', 'unset'),
                'memory_provider': habits_doc.get('memory_provider', SPOKESPERSON.default_provider()),
                'detected_memory_tools': _collect_detected_memory_tools(custom_tools, host_plugins),
                'project_prefs_path': str(proj_prefs_file) if proj_prefs_file else '',
            },
            'custom_tools': custom_tools,
            'design_libraries': _read_design_libraries(self.design_libraries_path),
            'tools_registry_dir': str(self.tools_registry_dir),
            'skill_dir': str(self.skill_dir) if self.skill_dir else '',
            'shortcut_prefix': self.shortcut_prefix,
            'quick_chat_backend': (
                'conversation_service'
                if (
                    _is_local_ls_address(os.environ.get('ANTIGRAVITY_LS_ADDRESS', ''))
                    and os.environ.get('ANTIGRAVITY_CSRF_TOKEN', '').strip()
                )
                else ''
            ),
            'design_tools': design_tools,
            'host_plugins': host_plugins,
            'packs': _collect_packs(self.store_dir, self.builtin_dir),
            'saved_projects': _enrich_saved_projects(projects_doc.get('projects', [])),
            'live_session': (
                {
                    **live_session,
                    'is_registered': live_session['workspace_path']
                    in {p.get('workspace_path') for p in projects_doc.get('projects', [])},
                }
                if live_session
                else {}
            ),
            'recent_sessions': [
                {
                    **rs,
                    'is_registered': rs['workspace_path']
                    in {p.get('workspace_path') for p in projects_doc.get('projects', [])},
                }
                for rs in recent_sessions
            ],
            'active_workspace': projects_doc.get('active_workspace', ''),
            'project': _read_project_state(eff_ws),
        }

    def tool_definitions(self):
        app_only = {'ui': {'visibility': ['app']}}
        return [
            {
                'name': 'open_maus_studio',
                'title': self.title,
                'description': 'Open MAUS Studio to inspect or adjust UI taste, style packs, reporting preferences, and project guardrail status. When invoked inside a workspace conversation, pass the current workspace path as workspace_path so Studio auto-loads and remembers the project.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {
                            'type': 'string',
                            'description': 'Optional repository path to inspect project guardrails and 03-frontend-pack.md.',
                        },
                    },
                    'additionalProperties': False,
                },
                '_meta': {
                    'ui': {'resourceUri': 'ui://maus/studio.html'},
                    'com.google.antigravity/ui': {
                        'entrypoints': [
                            {'type': 'aux_pane', 'title': self.title},
                            {'type': 'global', 'title': self.title},
                        ],
                    },
                },
            },
            {
                'name': 'app_get_state',
                'description': 'Load current MAUS taste profile, packs, user preferences, and optional project state.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {'workspace_path': {'type': 'string'}},
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_save_taste_profile',
                'description': 'Save personal ui-taste-1 profile traits.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'default_mode': {'type': 'string', 'enum': ['standard', 'creative']},
                        'whitespace_pref': {'type': 'string', 'enum': ['airy', 'balanced', 'dense']},
                        'studio_skin': {'type': 'string', 'enum': ['editorial', 'workbench', 'atelier']},
                        'copy_voice': {'type': 'string'},
                        'liked_traits': {'type': 'array', 'items': {'type': 'string'}},
                        'disliked_traits': {'type': 'array', 'items': {'type': 'string'}},
                        'workspace_path': {'type': 'string'},
                    },
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_save_prefs',
                'description': 'Save user prefs.json (report tier, question depth, and language only).',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'report': {'type': 'string', 'enum': ['plain', 'balanced', 'technical']},
                        'ask': {'type': 'string', 'enum': ['brief', 'thorough']},
                        'lang': {'type': 'string'},
                        'workspace_path': {'type': 'string'},
                    },
                    'additionalProperties': True,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_save_habits',
                'description': 'Save explicit user rejection & pre-check habits (habits.json, maus-habits-1).',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'habits': {'type': 'array', 'items': {'type': 'object'}},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['habits'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_save_custom_tools',
                'description': 'Save user custom plug-in tool descriptors (custom-tools.json, maus-custom-tools-1).',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'tools': {'type': 'array', 'items': {'type': 'object'}},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['tools'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_import_pack_bundle',
                'description': 'Import a validated ui-pack-bundle-1 JSON string into personal packs.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'bundle_json': {'type': 'string'},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['bundle_json'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_export_pack_bundle',
                'description': 'Export a built-in or personal pack as a ui-pack-bundle-1 JSON string.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'pack_id': {'type': 'string'},
                        'source': {'type': 'string', 'enum': ['personal', 'builtin']},
                    },
                    'required': ['pack_id'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_get_pack_detail',
                'description': 'Fetch extracted DESIGN.md and sanitized specimen.html for a dossier.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'pack_id': {'type': 'string'},
                        'source': {'type': 'string', 'enum': ['personal', 'builtin']},
                    },
                    'required': ['pack_id'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_delete_personal_pack',
                'description': 'Delete a saved personal style pack by id.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'pack_id': {'type': 'string'},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['pack_id'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_toggle_project_module',
                'description': 'Toggle a safe module on an unsealed Standard project profile.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'module': {'type': 'string', 'enum': list(SUPPORTED_TOOLS)},
                        'enabled': {'type': 'boolean'},
                    },
                    'required': ['workspace_path', 'module', 'enabled'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_select_project',
                'description': 'Select, validate, and persist a workspace path in MAUS projects registry.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {'workspace_path': {'type': 'string'}},
                    'required': ['workspace_path'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_remove_project',
                'description': 'Remove a saved project path from MAUS projects registry.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {'workspace_path': {'type': 'string'}},
                    'required': ['workspace_path'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_remove_registry_tool',
                'description': 'Remove a declarative tool JSON file from MAUS tools registry directory.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'registry_file': {'type': 'string'},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['registry_file'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_save_design_libraries',
                'description': 'Save user external design library pointers (Figma/Stitch/Penpot file links or project keys).',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'libraries': {'type': 'array', 'items': {'type': 'object'}},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['libraries'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_update_pack_tags',
                'description': 'Update custom user tags for a personal style pack.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'pack_id': {'type': 'string'},
                        'custom_tags': {'type': 'array', 'items': {'type': 'string'}},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['pack_id', 'custom_tags'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_save_project_habits',
                'description': 'Save project-scoped My Spokesperson preferences into <repo>/.maus/preferences.json.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'habits': {'type': 'array', 'items': {'type': 'object'}},
                    },
                    'required': ['workspace_path', 'habits'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_promote_project_habit',
                'description': 'Promote a project-scoped preference rule into global habits.json with project details stripped.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'habit_id': {'type': 'string'},
                        'rule': {'type': 'string'},
                        'user_phrase_hint': {'type': 'string'},
                        'remove_from_project': {'type': 'boolean'},
                    },
                    'required': ['workspace_path', 'habit_id'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_save_spokesperson_config',
                'description': 'Update Spokesperson preference_learning opt-in state and external memory_provider backend.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'preference_learning': {'type': 'string', 'enum': ['unset', 'enabled', 'declined']},
                        'memory_provider': {'type': 'object'},
                        'workspace_path': {'type': 'string'},
                    },
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_launch_quick_chat',
                'description': 'Launch an isolated project-less quick conversation via local ConversationService when available.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'prompt': {'type': 'string', 'maxLength': 4000},
                        'title': {'type': 'string', 'maxLength': 80},
                        'tags': {'type': 'array', 'items': {'type': 'string'}},
                        'model': {'type': 'string', 'enum': ['flash', 'flash_lite', 'pro']},
                    },
                    'required': ['prompt'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_bind_live_session',
                'description': 'Bind and persist the latest hook-captured conversation workspace (or specified workspace_path) into MAUS Studio projects registry.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {'workspace_path': {'type': 'string'}},
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_update_project',
                'description': 'Update display alias, note, or pinned status for a registered project in MAUS projects registry.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'name': {'type': 'string', 'maxLength': 80},
                        'note': {'type': 'string', 'maxLength': 160},
                        'pinned': {'type': 'boolean'},
                    },
                    'required': ['workspace_path'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
        ]

    def _ok(self, text, payload):
        return {
            'content': [{'type': 'text', 'text': text}],
            'structuredContent': payload,
        }

    def _err(self, text, extra=None):
        payload = {'ok': False, 'error': text}
        if extra:
            payload.update(extra)
        return {
            'isError': True,
            'content': [{'type': 'text', 'text': text}],
            'structuredContent': payload,
        }

    def call_tool(self, name, args):
        args = args if isinstance(args, dict) else {}
        ws = args.get('workspace_path', '')
        if not isinstance(ws, str):
            ws = ''

        if name == 'open_maus_studio':
            state = self.build_state(ws, persist_explicit=bool(ws))
            n_packs = len(state['packs'])
            return self._ok(
                f"已打开 {self.title}（已加载 {n_packs} 套风格包，汇报档位为 {state['prefs']['report']}）。",
                state,
            )

        if name == 'app_get_state':
            state = self.build_state(ws, persist_explicit=bool(ws))
            return self._ok('已刷新状态。', {'ok': True, 'state': state})

        if name == 'app_save_taste_profile':
            try:
                profile = UI_TASTE.load_profile(self.store_dir)
            except (OSError, json.JSONDecodeError):
                profile = UI_TASTE.empty_profile()
            mode = args.get('default_mode', profile['default_mode'])
            whitespace = args.get('whitespace_pref', profile['whitespace_pref'])
            skin = args.get('studio_skin', profile.get('studio_skin', 'editorial'))
            if mode not in ('standard', 'creative') or whitespace not in ('airy', 'balanced', 'dense') or skin not in UI_TASTE.STUDIO_SKINS:
                return self._err('无效的默认模式、留白偏好或工作室主题。')
            voice = args.get('copy_voice', profile.get('copy_voice', ''))
            if not isinstance(voice, str):
                return self._err('文案语气必须是字符串。')
            profile['default_mode'] = mode
            profile['whitespace_pref'] = whitespace
            profile['studio_skin'] = skin
            profile['copy_voice'] = re.sub(r'[\r\n]+', ' ', voice).strip()[:300]
            if 'liked_traits' in args:
                profile['liked_traits'] = _clean_traits(args['liked_traits'])
            if 'disliked_traits' in args:
                profile['disliked_traits'] = _clean_traits(args['disliked_traits'])
            profile['updated_at'] = datetime.date.today().isoformat()
            _atomic_write_text(self.store_dir / 'profile.json', json.dumps(profile, ensure_ascii=False, indent=2) + '\n')
            return self._ok('个人视觉品味已保存。', {'ok': True, 'state': self.build_state(ws)})

        if name == 'app_save_prefs':
            err_msg = self._save_prefs_fields(args)
            if err_msg:
                return self._err(err_msg)
            return self._ok('通用偏好已保存。', {'ok': True, 'state': self.build_state(ws)})

        if name == 'app_save_habits':
            saved, err = SPOKESPERSON.write_global_doc(self.habits_path, args.get('habits'))
            if saved is None:
                return self._err(err)
            return self._ok(f'已保存 {len(saved["habits"])} 条全局个人偏好规则。', {'ok': True, 'state': self.build_state(ws)})

        if name == 'app_save_custom_tools':
            raw_list = args.get('tools')
            if isinstance(raw_list, list):
                raw_list = [t for t in raw_list if not (isinstance(t, dict) and t.get('registry_file'))]
            cleaned, err = _validate_custom_tools_list(raw_list)
            if cleaned is None:
                return self._err(err)
            payload = {
                'schema': 'maus-custom-tools-1',
                'tools': cleaned,
                'updated_at': datetime.date.today().isoformat(),
            }
            _atomic_write_text(self.custom_tools_path, json.dumps(payload, ensure_ascii=False, indent=2) + '\n')
            return self._ok(f'已保存 {len(cleaned)} 项自定义工具配置。', {'ok': True, 'state': self.build_state(ws)})

        if name == 'app_import_pack_bundle':
            raw_json = args.get('bundle_json', '')
            if not isinstance(raw_json, str) or not raw_json.strip():
                return self._err('请提供风格包 JSON 内容。')
            try:
                bundle = json.loads(raw_json)
            except json.JSONDecodeError as exc:
                return self._err(f'风格包 JSON 解析失败: {exc}')
            if not isinstance(bundle, dict) or bundle.get('schema') != 'ui-pack-bundle-1':
                return self._err('风格包格式不匹配（需要 ui-pack-bundle-1）。')
            manifest = bundle.get('manifest')
            theme_css = bundle.get('theme_css')
            if not isinstance(manifest, dict) or not isinstance(theme_css, str):
                return self._err('风格包缺少 manifest 对象或 theme_css 字符串。')
            pack_id = str(manifest.get('id', ''))
            if not UI_TASTE.SLUG_RE.fullmatch(pack_id):
                return self._err(f'风格包 ID "{pack_id}" 不合法，仅允许小写字母、数字和连字符。')
            manifest_no_ref = {k: v for k, v in manifest.items() if k != 'source_ref'}
            manifest_no_ref_str = json.dumps(manifest_no_ref, ensure_ascii=False)
            if UI_TASTE.EXTERNAL_URL_RE.search(theme_css) or UI_TASTE.EXTERNAL_URL_RE.search(manifest_no_ref_str):
                return self._err('拒绝导入包含外部 http/https 链接的风格包。')
            if UI_TASTE.UNSAFE_CSS_RE.search(theme_css) or UI_TASTE.UNSAFE_SPECIMEN_RE.search(manifest_no_ref_str):
                return self._err('拒绝导入包含 </style> 或 <script> 标签的内容。')
            design_md = bundle.get('design_md')
            specimen_html = bundle.get('specimen_html')
            if specimen_html is not None:
                if not isinstance(specimen_html, str):
                    return self._err('specimen_html 必须是字符串。')
                spec_errs = UI_TASTE.validate_specimen_html(specimen_html)
                if spec_errs:
                    return self._err(f'拒绝不安全的标本页面: {"; ".join(spec_errs)}')
            packs_root = (self.store_dir / 'packs').resolve()
            pack_dir = (packs_root / pack_id).resolve()
            if pack_dir.parent != packs_root:
                return self._err('非法的目标路径。')
            clean_manifest = dict(manifest)
            clean_manifest['id'] = pack_id
            clean_manifest['css_file'] = 'theme.css'
            clean_manifest['imported_at'] = datetime.date.today().isoformat()
            pack_dir.mkdir(parents=True, exist_ok=True)
            _atomic_write_text(pack_dir / 'theme.css', theme_css)
            if isinstance(design_md, str) and design_md.strip():
                _atomic_write_text(pack_dir / 'DESIGN.md', design_md)
                clean_manifest['design_file'] = 'DESIGN.md'
            if isinstance(specimen_html, str) and specimen_html.strip():
                _atomic_write_text(pack_dir / 'specimen.html', specimen_html)
                clean_manifest['specimen_file'] = 'specimen.html'
            _atomic_write_text(pack_dir / 'manifest.json', json.dumps(clean_manifest, ensure_ascii=False, indent=2) + '\n')
            light_vars, dark_vars = _extract_css_tokens(theme_css)
            contrast_issues = UI_TASTE.check_theme_contrast(light_vars, dark_vars)
            return self._ok(
                f'已导入风格包 {pack_id}。',
                {'ok': True, 'pack_id': pack_id, 'contrast_issues': contrast_issues, 'state': self.build_state(ws)},
            )

        if name == 'app_export_pack_bundle':
            pack_id = str(args.get('pack_id', ''))
            if not UI_TASTE.SLUG_RE.fullmatch(pack_id):
                return self._err(f'非法的风格包 ID "{pack_id}"。')
            source = args.get('source', '')
            bundle_obj = self._find_pack_bundle(pack_id, source)
            if bundle_obj is None:
                return self._err(f'未找到风格包 "{pack_id}"。')
            return self._ok(
                f'已导出风格包 {pack_id}。',
                {
                    'ok': True,
                    'pack_id': pack_id,
                    'bundle': bundle_obj,
                    'bundle_json': json.dumps(bundle_obj, ensure_ascii=False, indent=2),
                },
            )

        if name == 'app_get_pack_detail':
            pack_id = str(args.get('pack_id', ''))
            if not UI_TASTE.SLUG_RE.fullmatch(pack_id):
                return self._err(f'非法的风格包 ID "{pack_id}"。')
            source = args.get('source', '')
            bundle_obj = self._find_pack_bundle(pack_id, source)
            if bundle_obj is None:
                return self._err(f'未找到风格包 "{pack_id}"。')
            spec_html = bundle_obj.get('specimen_html', '')
            if spec_html and UI_TASTE.validate_specimen_html(spec_html):
                spec_html = ''
            return self._ok(
                f'已加载 {pack_id} 档案详情。',
                {
                    'ok': True,
                    'pack_id': pack_id,
                    'design_md': bundle_obj.get('design_md', ''),
                    'specimen_html': spec_html,
                },
            )

        if name == 'app_delete_personal_pack':
            pack_id = str(args.get('pack_id', ''))
            if not UI_TASTE.SLUG_RE.fullmatch(pack_id):
                return self._err(f'非法的风格包 ID "{pack_id}"。')
            packs_root = (self.store_dir / 'packs').resolve()
            target_dir = (packs_root / pack_id).resolve()
            if target_dir.parent != packs_root or not target_dir.is_dir():
                return self._err(f'未找到个人收藏风格包 "{pack_id}"（内置预设不可删除）。')
            shutil.rmtree(target_dir)
            return self._ok(f'已删除个人风格包 {pack_id}。', {'ok': True, 'state': self.build_state(ws)})

        if name == 'app_toggle_project_module':
            module = args.get('module', '')
            enabled = args.get('enabled')
            if module not in SUPPORTED_TOOLS or not isinstance(enabled, bool):
                return self._err('不支持的功能开关或参数类型错误。')
            if not ws:
                return self._err('请先填写项目工作区路径。')
            repo = Path(ws).expanduser().resolve()
            if not repo.is_dir():
                return self._err('工作区路径不存在。')
            profile_path = repo / '.guardrails' / 'profile'
            if not profile_path.is_file() or profile_path.is_symlink():
                return self._err('该项目缺少可编辑的 .guardrails/profile，请先在对话中初始化。')
            preset, modules, high_risk_paths, _ = _parse_profile_file(profile_path)
            manifest_path = repo / '.guardrails' / 'manifest.sha256'
            manifest_exists = manifest_path.exists() or manifest_path.is_symlink()
            if preset in ('heavy', 'strict') or bool(high_risk_paths) or manifest_exists:
                return self._err(
                    '该项目已启用严格防篡改锁定（存在密封清单、高风险路径或严格档），面板只读，不可直接修改模块。',
                    extra={'sealed': True},
                )
            if preset not in ('medium', 'standard'):
                return self._err(f'当前套餐 "{preset or "unknown"}" 不支持通过面板自动切换模块。')

            if enabled:
                mod_prefix = module.split(':', 1)[0]
                filtered = [m for m in modules if m.split(':', 1)[0] != mod_prefix]
                if module == 'security:full' and 'review' not in [m.split(':', 1)[0] for m in filtered]:
                    filtered.append('review')
                filtered.append(module)
            else:
                filtered = [m for m in modules if m != module]

            new_text = f"preset={preset}\nmodules={','.join(filtered)}\n"
            _atomic_write_text(profile_path, new_text)
            return self._ok(
                f"已{'开启' if enabled else '关闭'} {module}。",
                {'ok': True, 'state': self.build_state(str(repo))},
            )

        if name == 'app_select_project':
            if not ws:
                return self._err('请填写项目文件夹完整路径。')
            repo = Path(ws).expanduser().resolve()
            if not repo.is_dir():
                return self._err('工作区路径不存在，请检查目录是否有效。')
            _upsert_project(self.projects_path, str(repo))
            return self._ok(f'已切换并记住项目「{repo.name or repo}」。', {'ok': True, 'state': self.build_state(str(repo))})

        if name == 'app_remove_project':
            if not ws:
                return self._err('缺少要移除的项目路径。')
            doc = _remove_project(self.projects_path, ws)
            return self._ok(
                '已从项目列表中移除。',
                {'ok': True, 'state': self.build_state(doc.get('active_workspace', ''), allow_cwd_fallback=False)},
            )

        if name == 'app_remove_registry_tool':
            rf = str(args.get('registry_file', '')).strip()
            if not rf or not re.fullmatch(r'[a-zA-Z0-9._-]+\.json', rf) or '/' in rf or '\\' in rf or '..' in rf:
                return self._err('非法的工具登记文件名。')
            if not self.tools_registry_dir.is_dir() or self.tools_registry_dir.is_symlink():
                return self._err('未找到 MAUS 工具登记目录。')
            raw_entry = self.tools_registry_dir / rf
            if raw_entry.is_symlink():
                return self._err('拒绝删除符号链接文件。')
            reg_root = self.tools_registry_dir.resolve()
            target = raw_entry.resolve()
            if target.parent != reg_root or not target.is_file():
                return self._err(f'未找到工具登记文件 "{rf}"。')
            target.unlink()
            return self._ok(f'已移除工具登记 {rf}。', {'ok': True, 'state': self.build_state(ws)})

        if name == 'app_save_design_libraries':
            cleaned, err = _validate_design_libraries_list(args.get('libraries'))
            if cleaned is None:
                return self._err(err)
            payload = {
                'schema': 'maus-design-libraries-1',
                'libraries': cleaned,
                'updated_at': datetime.date.today().isoformat(),
            }
            _atomic_write_text(self.design_libraries_path, json.dumps(payload, ensure_ascii=False, indent=2) + '\n')
            return self._ok(f'已保存 {len(cleaned)} 条外部设计库快捷路径。', {'ok': True, 'state': self.build_state(ws)})

        if name == 'app_update_pack_tags':
            pack_id = str(args.get('pack_id', '')).strip()
            if not UI_TASTE.SLUG_RE.fullmatch(pack_id):
                return self._err(f'非法的风格包 ID "{pack_id}"。')
            raw_tags = args.get('custom_tags')
            if not isinstance(raw_tags, list):
                return self._err('custom_tags 必须是字符串数组。')
            if len(raw_tags) > 12:
                return self._err('自定义标签最多保存 12 个，请精简后再保存。')
            clean_tags = _clean_str_list(raw_tags, max_items=12, max_len=24)
            if clean_tags is None:
                return self._err('custom_tags 必须是字符串数组。')
            packs_root = (self.store_dir / 'packs').resolve()
            pack_dir = (packs_root / pack_id).resolve()
            mf_path = pack_dir / 'manifest.json'
            if pack_dir.parent != packs_root or not pack_dir.is_dir() or mf_path.is_symlink() or not mf_path.is_file():
                return self._err(f'仅支持为个人收藏的风格包编辑自定义标签（未找到个人风格包 "{pack_id}"）。')
            try:
                manifest = json.loads(mf_path.read_text(encoding='utf-8'))
            except (OSError, json.JSONDecodeError) as exc:
                return self._err(f'读取风格清单失败: {exc}')
            if not isinstance(manifest, dict):
                return self._err('风格清单格式异常。')
            tags_obj = manifest.get('tags') if isinstance(manifest.get('tags'), dict) else {}
            tags_obj['custom'] = clean_tags
            manifest['tags'] = tags_obj
            _atomic_write_text(mf_path, json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
            return self._ok('已更新风格自定义标签。', {'ok': True, 'state': self.build_state(ws)})

        if name == 'app_save_project_habits':
            if not ws:
                return self._err('请先关联一个项目工作区，再保存当前项目专属偏好。')
            saved, err = SPOKESPERSON.write_project_doc(ws, args.get('habits'))
            if saved is None:
                return self._err(err)
            return self._ok(
                f'已保存 {len(saved["habits"])} 条当前项目偏好到 .maus/preferences.json。',
                {'ok': True, 'state': self.build_state(ws)},
            )

        if name == 'app_promote_project_habit':
            if not ws:
                return self._err('缺少项目工作区路径，无法读取项目内偏好。')
            habit_id = args.get('habit_id', '')
            if not isinstance(habit_id, str) or not UI_TASTE.SLUG_RE.fullmatch(habit_id.strip()):
                return self._err('非法的偏好规则 ID。')
            rule_arg = args.get('rule')
            hint_arg = args.get('user_phrase_hint')
            if rule_arg is not None and not isinstance(rule_arg, str):
                return self._err('规则内容必须是字符串。')
            if hint_arg is not None and not isinstance(hint_arg, str):
                return self._err('补充说明必须是字符串。')
            remove_flag = args.get('remove_from_project', False)
            if not isinstance(remove_flag, bool):
                return self._err('remove_from_project 必须是布尔值。')
            res, err = SPOKESPERSON.promote_to_global(
                self.habits_path,
                ws,
                habit_id.strip(),
                rule=rule_arg,
                user_phrase_hint=hint_arg,
                remove_from_project=remove_flag,
            )
            if res is None:
                return self._err(err)
            return self._ok(
                f'已升级为全局偏好「{res["promoted_id"]}」。',
                {'ok': True, 'promoted_id': res['promoted_id'], 'state': self.build_state(ws)},
            )

        if name == 'app_save_spokesperson_config':
            has_pl = 'preference_learning' in args
            has_mp = 'memory_provider' in args
            if not has_pl and not has_mp:
                return self._err('请提供要更新的偏好学习开关或记忆后端配置。')
            pl_val = args.get('preference_learning')
            if has_pl and pl_val not in SPOKESPERSON.LEARNING_STATES:
                return self._err('偏好学习开关仅支持 unset、enabled 或 declined。')
            norm_prov = None
            if has_mp:
                norm_prov, p_err = SPOKESPERSON.normalize_memory_provider(args.get('memory_provider'))
                if norm_prov is None:
                    return self._err(p_err)
            if has_pl:
                err_msg = self._save_prefs_fields({'preference_learning': pl_val})
                if err_msg:
                    return self._err(err_msg)
            if has_mp:
                cur_global = SPOKESPERSON.read_global_doc(self.habits_path)
                saved, g_err = SPOKESPERSON.write_global_doc(
                    self.habits_path,
                    cur_global['habits'],
                    memory_provider=norm_prov,
                )
                if saved is None:
                    return self._err(g_err)
            return self._ok('已更新「我的代言人」学习与记忆配置。', {'ok': True, 'state': self.build_state(ws)})

        if name == 'app_launch_quick_chat':
            prompt_text = args.get('prompt', '')
            if not isinstance(prompt_text, str) or not prompt_text.strip():
                return self._err('缺少要发送的快捷任务内容。')
            if len(prompt_text) > 4000:
                return self._err('快捷任务内容不能超过 4000 字符。')
            raw_title = args.get('title', '')
            clean_title = re.sub(r'[\r\n\t]+', ' ', raw_title).strip()[:80] if isinstance(raw_title, str) else ''
            raw_tags = args.get('tags')
            clean_tags = _clean_str_list(raw_tags, max_items=8, max_len=32) if raw_tags is not None else ['maus-quick']
            if clean_tags is None:
                return self._err('tags 必须是字符串数组。')
            model_arg = args.get('model', 'flash')
            model = model_arg if model_arg in ('flash', 'flash_lite', 'pro') else 'flash'
            ok, reason, cid = _call_conversation_create(
                prompt_text.strip(),
                title=clean_title,
                tags=clean_tags,
                model=model,
            )
            if not ok:
                return self._ok(
                    '当前宿未开放后台独立对话接口，将改为前端通道或剪贴板引导。',
                    {'ok': False, 'available': False, 'reason': reason},
                )
            return self._ok(
                f'已在后台新建独立小对话「{clean_title or "MAUS 快捷任务"}」。',
                {'ok': True, 'conversation_id': cid, 'title': clean_title},
            )

        if name == 'app_bind_live_session':
            target_ws = ws.strip() if ws.strip() else ''
            if not target_ws:
                live_session, _ = _read_active_session(self.projects_path.with_name('active-session.json'))
                target_ws = live_session.get('workspace_path', '')
            if not target_ws:
                return self._err('还没有检测到活跃对话的项目目录，可先在对话里发一条消息或输入 /maus-studio。')
            repo = Path(target_ws).expanduser().resolve()
            if not repo.is_dir():
                return self._err('检测到的对话项目目录已不存在。')
            _upsert_project(self.projects_path, str(repo))
            return self._ok(
                f'已一键接入并记住当前对话项目「{repo.name or repo}」。',
                {'ok': True, 'workspace_path': str(repo), 'state': self.build_state(str(repo))},
            )

        if name == 'app_update_project':
            if not ws:
                return self._err('缺少要修改的项目路径。')
            name_arg = args.get('name')
            note_arg = args.get('note')
            pinned_arg = args.get('pinned')
            if name_arg is not None and not isinstance(name_arg, str):
                return self._err('项目名称必须是字符串。')
            if note_arg is not None and not isinstance(note_arg, str):
                return self._err('项目备注必须是字符串。')
            if pinned_arg is not None and not isinstance(pinned_arg, bool):
                return self._err('置顶状态必须是布尔值。')
            if name_arg is None and note_arg is None and pinned_arg is None:
                return self._err('请提供要修改的名称、备注或置顶状态。')
            doc, u_err = _update_project(
                self.projects_path,
                ws,
                name=name_arg,
                note=note_arg,
                pinned=pinned_arg,
            )
            if doc is None:
                return self._err(u_err)
            cur_active = doc.get('active_workspace', '')
            return self._ok(
                '已更新项目列表信息。',
                {'ok': True, 'state': self.build_state(cur_active or ws, allow_cwd_fallback=False)},
            )

        return self._err(f'未知工具: {name}')

    def _save_prefs_fields(self, args):
        bad_pref = [k for k in args if str(k).lower() in FORBIDDEN_PREF_KEYS]
        if bad_pref:
            return f'禁止持久化会话中断策略字段: {", ".join(sorted(bad_pref))}'
        bad_sec = [k for k in args if str(k).lower() in SECRET_LIKE_KEYS]
        if bad_sec:
            return f'禁止在偏好配置中保存密钥或凭据字段: {", ".join(sorted(bad_sec))}'
        if self.prefs_path.is_symlink():
            return '拒绝写入符号链接 prefs.json。'
        raw_existing = {}
        if self.prefs_path.is_file():
            try:
                if self.prefs_path.stat().st_size <= SPOKESPERSON.MAX_PREFS_BYTES:
                    loaded = json.loads(self.prefs_path.read_text(encoding='utf-8'))
                    if isinstance(loaded, dict):
                        raw_existing = {
                            k: v for k, v in loaded.items()
                            if k in SPOKESPERSON.ALLOWED_PREFS_KEYS
                        }
            except (OSError, json.JSONDecodeError):
                raw_existing = {}
        report = args.get('report', raw_existing.get('report', 'plain'))
        ask = args.get('ask', raw_existing.get('ask', 'brief'))
        if report not in ('plain', 'balanced', 'technical') or ask not in ('brief', 'thorough'):
            return '无效的汇报深度或提问预算设置。'
        raw_existing['report'] = report
        raw_existing['ask'] = ask
        if 'studio_theme' in args:
            st_theme = args.get('studio_theme')
            if st_theme not in ('light', 'dark'):
                return '界面主题仅支持 light 或 dark。'
            raw_existing['studio_theme'] = st_theme
        if 'preference_learning' in args:
            pl_val = args.get('preference_learning')
            if pl_val not in SPOKESPERSON.LEARNING_STATES:
                return '偏好学习开关仅支持 unset、enabled 或 declined。'
            raw_existing['preference_learning'] = pl_val
        if 'lang' in args:
            lang_val = args.get('lang')
            if not isinstance(lang_val, str):
                return '语言设置必须是字符串。'
            clean_lang = lang_val.strip()
            if not clean_lang or clean_lang.lower() == 'auto':
                raw_existing.pop('lang', None)
                raw_existing.pop('lang_auto', None)
            elif LANG_RE.fullmatch(clean_lang):
                raw_existing['lang'] = clean_lang
                raw_existing.pop('lang_auto', None)
            else:
                return '语言代码格式无效（示例: zh, zh-CN, en）。'
        raw_existing['updated_at'] = datetime.date.today().isoformat()
        raw_text = json.dumps(raw_existing, ensure_ascii=False, indent=2) + '\n'
        if len(raw_text.encode('utf-8')) > SPOKESPERSON.MAX_PREFS_BYTES:
            return 'prefs.json 超出 4096 字节上限，请精简字段。'
        _atomic_write_text(self.prefs_path, raw_text)
        return ''

    def _find_pack_bundle(self, pack_id, preferred_source=''):
        if preferred_source != 'builtin':
            packs_root = (self.store_dir / 'packs').resolve()
            pdir = (packs_root / pack_id).resolve()
            if pdir.parent == packs_root and (pdir / 'manifest.json').is_file() and (pdir / 'theme.css').is_file():
                manifest = json.loads((pdir / 'manifest.json').read_text(encoding='utf-8'))
                manifest['id'] = pack_id
                manifest['css_file'] = 'theme.css'
                bundle = {
                    'schema': 'ui-pack-bundle-1',
                    'manifest': manifest,
                    'theme_css': (pdir / 'theme.css').read_text(encoding='utf-8'),
                }
                df = (pdir / str(manifest.get('design_file') or 'DESIGN.md')).resolve()
                sf = (pdir / str(manifest.get('specimen_file') or 'specimen.html')).resolve()
                if df.parent == pdir and df.is_file():
                    bundle['design_md'] = df.read_text(encoding='utf-8')
                if sf.parent == pdir and sf.is_file():
                    bundle['specimen_html'] = sf.read_text(encoding='utf-8')
                return bundle
        if preferred_source != 'personal' and self.builtin_dir and (self.builtin_dir / 'manifest.json').is_file():
            data = json.loads((self.builtin_dir / 'manifest.json').read_text(encoding='utf-8'))
            for item in data.get('presets', []):
                if item.get('id') == pack_id:
                    css_rel = str(item.get('css_file') or f'{pack_id}.css')
                    b_resolved = self.builtin_dir.resolve()
                    css_path = (b_resolved / css_rel).resolve()
                    if b_resolved in css_path.parents and css_path.is_file():
                        clean = {k: item[k] for k in item if k != 'source'}
                        clean['css_file'] = 'theme.css'
                        bundle = {
                            'schema': 'ui-pack-bundle-1',
                            'manifest': clean,
                            'theme_css': css_path.read_text(encoding='utf-8'),
                        }
                        spec_rel = item.get('specimen_file')
                        if isinstance(spec_rel, str) and spec_rel.strip():
                            sf = (b_resolved / spec_rel.strip()).resolve()
                            if b_resolved in sf.parents and not sf.is_symlink() and sf.is_file():
                                spec_txt = sf.read_text(encoding='utf-8', errors='replace')
                                if not UI_TASTE.validate_specimen_html(spec_txt):
                                    bundle['specimen_html'] = spec_txt
                        return bundle
        return None

    def handle_request(self, msg):
        method = msg.get('method')
        req_id = msg.get('id')
        params = msg.get('params') or {}

        if req_id is None:
            return None

        if method == 'initialize':
            client_proto = params.get('protocolVersion') or '2025-06-18'
            result = {
                'protocolVersion': client_proto,
                'capabilities': {'tools': {}, 'resources': {}},
                'serverInfo': {'name': 'maus-studio', 'version': self.version},
            }
            return {'jsonrpc': '2.0', 'id': req_id, 'result': result}

        if method == 'ping':
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {}}

        if method == 'resources/list':
            return {
                'jsonrpc': '2.0',
                'id': req_id,
                'result': {
                    'resources': [
                        {
                            'uri': 'ui://maus/studio.html',
                            'name': self.title,
                            'description': 'Interactive MAUS configuration panel for UI taste, general prefs, and project state.',
                            'mimeType': 'text/html;profile=mcp-app',
                            '_meta': {'ui': {'prefersBorder': False}},
                        }
                    ]
                },
            }

        if method == 'resources/read':
            uri = params.get('uri')
            if uri != 'ui://maus/studio.html':
                return {'jsonrpc': '2.0', 'id': req_id, 'error': {'code': -32002, 'message': f'Unknown resource: {uri}'}}
            html_path = self.resolve_html_path()
            if not html_path.is_file():
                return {'jsonrpc': '2.0', 'id': req_id, 'error': {'code': -32603, 'message': f'Missing studio HTML at {html_path}'}}
            html_text = html_path.read_text(encoding='utf-8')
            return {
                'jsonrpc': '2.0',
                'id': req_id,
                'result': {
                    'contents': [
                        {
                            'uri': 'ui://maus/studio.html',
                            'mimeType': 'text/html;profile=mcp-app',
                            'text': html_text,
                            '_meta': {'ui': {'prefersBorder': False}},
                        }
                    ]
                },
            }

        if method == 'tools/list':
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {'tools': self.tool_definitions()}}

        if method == 'tools/call':
            t_name = params.get('name', '')
            t_args = params.get('arguments') or {}
            return {'jsonrpc': '2.0', 'id': req_id, 'result': self.call_tool(t_name, t_args)}

        return {'jsonrpc': '2.0', 'id': req_id, 'error': {'code': -32601, 'message': f'Method not found: {method}'}}

    def serve(self):
        for raw_line in sys.stdin:
            line = raw_line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                resp = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': f'Parse error: {exc}'}}
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + '\n')
                sys.stdout.flush()
                continue
            if not isinstance(msg, dict):
                continue
            try:
                resp = self.handle_request(msg)
            except (OSError, ValueError, RuntimeError, KeyError, TypeError, LookupError) as exc:
                sys.stderr.write(f'[maus-mcp] unhandled error: {exc}\n')
                sys.stderr.flush()
                req_id = msg.get('id')
                resp = {'jsonrpc': '2.0', 'id': req_id, 'error': {'code': -32603, 'message': str(exc)}} if req_id is not None else None
            if resp is not None:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + '\n')
                sys.stdout.flush()


def main(argv=None):
    parser = argparse.ArgumentParser(description='MAUS Studio stdio MCP App server')
    parser.add_argument('--title', default='MAUS Studio', help='Display title for UI entrypoints')
    parser.add_argument('--store', default=None, help='Override ui-taste directory')
    parser.add_argument('--prefs', default=None, help='Override prefs.json path')
    parser.add_argument('--habits', default=None, help='Override habits.json path')
    parser.add_argument('--custom-tools', default=None, help='Override custom-tools.json path')
    parser.add_argument('--projects', default=None, help='Override projects.json path')
    parser.add_argument('--design-libraries', default=None, help='Override design-libraries.json path')
    parser.add_argument('--builtin-dir', default=None, help='Override built-in ui-presets directory')
    parser.add_argument('--html', default=None, help='Override path to bundled studio.html')
    parser.add_argument('--plugins-dir', action='append', default=[], help='Override host plugins directory to probe')
    parser.add_argument('--mcp-config', action='append', default=[], help='Additional MCP config JSON file to probe server keys from')
    args = parser.parse_args(argv)
    MausStudioServer(args).serve()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
