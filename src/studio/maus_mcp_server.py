"""Zero-dependency stdio MCP App server for MAUS Studio, shared by every harness plugin.

Harness-specific behaviour lives in a host_adapter.py installed next to this
file by each plugin (see scripts/<harness>-plugin/mcp/). Without one, the
server falls back to NullHostAdapter.
"""

import argparse
import base64
import copy
import datetime
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import sys
import threading
import subprocess
import time
from pathlib import Path

sys.dont_write_bytecode = True

# Same list as MODULES_KNOWN in src/guardrails/lib.sh; the panel may toggle any of them on an unsealed project.
SUPPORTED_TOOLS = ('gate', 'delivery', 'review', 'structure', 'prompt', 'ui', 'critique:brief', 'critique:full', 'security:light', 'security:full')
TIER_PRESETS = ('light', 'medium', 'heavy', 'custom')
PRESET_MODULES = {
    'light': [],
    'medium': ['gate', 'delivery', 'critique:brief', 'review', 'security:light'],
    'heavy': ['gate', 'delivery', 'critique:full', 'review', 'structure', 'security:full'],
}
TIER_LABELS = dict(zip(TIER_PRESETS, ('轻量', '标准', '严格', '自定义')))
REQUESTED_TIER_FILE = 'requested-tier.json'
CONV_ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$')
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
    'source_ref', 'design_library_ref', 'css_file', 'design_file',
    'specimen_file', 'saved_at', 'imported_at',
)


_BASE = Path(__file__).resolve().parents[1]
_RUNTIME = _BASE if (_BASE / 'manifest.json').is_file() else None
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(_RUNTIME / 'lib' if _RUNTIME else _BASE.parent / 'scripts/lib'))
sessions = importlib.import_module('sessions')


def _find_repo_or_plugin_root():
    if _RUNTIME:
        return None, None
    here = Path(__file__).resolve()
    plugin_root = here.parents[1]
    if (plugin_root / 'skills').is_dir():
        return plugin_root, None
    repo_root = here.parents[2]
    return None, repo_root


def _load_skill_tool(module_name, filename, *, optional=False):
    plugin_root, repo_root = _find_repo_or_plugin_root()
    candidates = [_RUNTIME / 'tools' / filename] if _RUNTIME else []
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
    if optional:
        return None
    raise FileNotFoundError(f'Could not locate skills/make-a-useful-slop/tools/{filename}')


UI_TASTE = _load_skill_tool('maus_ui_taste', 'ui_taste.py')
SPOKESPERSON = _load_skill_tool('maus_spokesperson', 'spokesperson.py')
PROFILE_BUNDLE = _load_skill_tool('maus_profile_bundle', 'profile_bundle.py', optional=True)
MAUS_DEBUG = _load_skill_tool('maus_debug', 'maus_debug.py', optional=True)
PROMPT_AUDIT = _load_skill_tool('maus_prompt_structure_check', 'prompt_structure_check.py', optional=True)
HARNESS_PROBE = _load_skill_tool('maus_harness_probe', 'harness_probe.py', optional=True)


def _resolve_builtin_dir(explicit):
    if explicit:
        return Path(explicit).expanduser().resolve()
    if _RUNTIME:
        return _RUNTIME / 'templates/ui-presets'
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
    candidates = [_RUNTIME / 'VERSION'] if _RUNTIME else []
    if plugin_root is not None:
        for skill_dir in sorted((plugin_root / 'skills').glob('make-a-useful-slop*')):
            candidates.append(skill_dir / 'resources' / 'guardrails' / 'VERSION')
    if repo_root is not None:
        candidates.append(repo_root / 'src' / 'guardrails' / 'VERSION')
    for path in candidates:
        if path.is_file():
            return path.read_text(encoding='utf-8').strip() or '0.8.0-beta'
    return '0.8.0-beta'


def _resolve_project_config_dir(ws):
    for rel, is_legacy in (('.maus', False), ('.guardrails', True)):
        base = ws / rel
        if (base / 'profile').exists() or (base / 'profile').is_symlink() or (base / 'manifest.sha256').exists():
            return base, is_legacy
    return ws / '.maus', False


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


class NullHostAdapter:
    """Fallback when no harness plugin installed a host_adapter.py next to the server."""
    name = 'generic'

    def __init__(self, args=None):
        pass

    def profile(self):
        return {'name': self.name, 'message_meta_key': '', 'supports_new_conversation': False}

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

    def discovery_roots(self):
        return [], []

    def skills_dirs(self):
        return []

    def panel_mode(self):
        # 'inline': the host renders the MCP App resource; 'external': the adapter shows Studio elsewhere.
        return 'inline'

    def default_workspace(self):
        return ''

    def open_hint(self):
        return ''

    def extra_tools(self):
        return []

    def call_tool(self, name, args):
        return None

    def attach(self, server):
        return None


class _GuardedHostAdapter:
    """Run every adapter call defensively: a broken adapter must never take the panel down."""

    _EXPECT = {
        'profile': dict, 'resolve_conversation': dict, 'conversation_id_from_meta': str,
        'quick_chat_backend': str, 'create_conversation': tuple, 'tool_ui_meta': dict,
        'discovery_roots': tuple, 'skills_dirs': list,
        'panel_mode': str, 'default_workspace': str, 'open_hint': str, 'extra_tools': list,
        'call_tool': dict, 'attach': type(None),
    }

    def __init__(self, inner, fallback):
        self._inner = inner
        self._fallback = fallback
        self.name = str(getattr(inner, 'name', '') or fallback.name)

    def __getattr__(self, attr):
        want = self._EXPECT.get(attr)
        if want is None:
            raise AttributeError(attr)
        default = getattr(self._fallback, attr)

        def call(*a, **kw):
            fn = getattr(self._inner, attr, None)
            if not callable(fn):
                return default(*a, **kw)
            try:
                out = fn(*a, **kw)
            except Exception as exc:  # adapter is third-party code; contain any failure
                sys.stderr.write(f'[maus-studio] host adapter {attr} failed: {exc!r}\n')
                return default(*a, **kw)
            if want is tuple and isinstance(out, list):
                out = tuple(out)
            if not isinstance(out, want):
                return default(*a, **kw)
            return out

        return call


def _load_host_adapter(args=None):
    fallback = NullHostAdapter(args)
    explicit = getattr(args, 'host_adapter', None) if args is not None else None
    env_path = os.environ.get('MAUS_HOST_ADAPTER', '').strip()
    raw = explicit or env_path
    cand = Path(raw).expanduser() if raw else Path(os.path.abspath(__file__)).parent / 'host_adapter.py'
    if not cand.is_file() or cand.is_symlink():
        return fallback
    try:
        spec = importlib.util.spec_from_file_location('maus_host_adapter', str(cand))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        cls = getattr(mod, 'HostAdapter', None)
        inner = cls(args) if cls is not None else None
    except Exception as exc:  # broken adapter: fall back instead of refusing to start
        sys.stderr.write(f'[maus-studio] host adapter {cand} failed to load: {exc!r}\n')
        return fallback
    if inner is None:
        return fallback
    return _GuardedHostAdapter(inner, fallback)


def _default_config_dir():
    return SPOKESPERSON.default_config_dir()


def _default_prefs_path():
    return _default_config_dir() / 'prefs.json'


def _default_habits_path():
    return _default_config_dir() / 'habits.json'


def _default_custom_tools_path():
    return _default_config_dir() / 'custom-tools.json'


def _default_projects_path():
    return _default_config_dir() / 'projects.json'


def _default_design_libraries_path():
    return _default_config_dir() / 'design-libraries.json'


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
        'ambition': 'base',
        'preferred_harness': 'auto',
        'branch_policy': 'major',
        'auto_commit_non_main': False,
        'dev_debug': False,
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
    if data.get('ambition') in SPOKESPERSON.AMBITION_MODES:
        out['ambition'] = data['ambition']
    if data.get('preferred_harness') in SPOKESPERSON.HARNESS_CHOICES:
        out['preferred_harness'] = data['preferred_harness']
    if data.get('branch_policy') in SPOKESPERSON.BRANCH_POLICIES:
        out['branch_policy'] = data['branch_policy']
    if isinstance(data.get('auto_commit_non_main'), bool):
        out['auto_commit_non_main'] = data['auto_commit_non_main']
    if isinstance(data.get('dev_debug'), bool):
        out['dev_debug'] = data['dev_debug']
    if isinstance(data.get('lang'), str):
        out['lang'] = data['lang']
    if data.get('lang_auto') is True:
        out['lang_auto'] = True
    if data.get('preference_learning') in SPOKESPERSON.LEARNING_STATES:
        out['preference_learning'] = data['preference_learning']
    if 'reframe' in data:
        rf_val, rf_err = SPOKESPERSON.clean_reframe(data['reframe'])
        if not rf_err:
            out['reframe'] = rf_val
    if data.get('studio_theme') in ('light', 'dark'):
        out['studio_theme'] = data['studio_theme']
    if isinstance(data.get('updated_at'), str):
        out['updated_at'] = data['updated_at']
    return out


def _extract_css_tokens(css_text):
    return UI_TASTE.extract_css_blocks(css_text)


def _strip_local_stylesheet_links(html_text):
    if not isinstance(html_text, str):
        return ''
    def _drop_local(m):
        tag = m.group(0)
        if UI_TASTE.EXTERNAL_URL_RE.search(tag):
            return tag
        if UI_TASTE.STYLESHEET_LINK_RE.search(tag):
            return ''
        return tag
    return re.sub(r'<\s*link\b[^>]*>', _drop_local, html_text, flags=re.IGNORECASE)


def _augment_theme_css_for_studio(theme_css):
    if not isinstance(theme_css, str) or not theme_css.strip():
        return ''
    if UI_TASTE.EXTERNAL_URL_RE.search(theme_css) or UI_TASTE.UNSAFE_CSS_RE.search(theme_css):
        return ''
    _, dark_chunks = UI_TASTE._split_prefers_dark_media(theme_css)
    extra_dark_blocks = []
    for chunk in dark_chunks:
        chunk_vars, explicit_dark = UI_TASTE.extract_css_blocks(chunk)
        merged = {**chunk_vars, **explicit_dark}
        if merged:
            decls = ' '.join(f'{k}: {v};' for k, v in merged.items())
            extra_dark_blocks.append(f'[data-theme="dark"] {{ {decls} }}')
    if extra_dark_blocks:
        return theme_css.rstrip() + '\n' + '\n'.join(extra_dark_blocks)
    return theme_css


def _inline_theme_css_into_specimen(spec_text, theme_css=''):
    cleaned = _strip_local_stylesheet_links(spec_text)
    if not cleaned:
        return ''
    aug_css = _augment_theme_css_for_studio(theme_css)
    if not aug_css:
        return cleaned
    theme_tag = f'<style data-maus-theme="inlined">\n{aug_css}\n</style>'
    if re.search(r'<head\b[^>]*>', cleaned, re.IGNORECASE):
        return re.sub(
            r'(<head\b[^>]*>)',
            lambda m: m.group(1) + '\n' + theme_tag,
            cleaned,
            count=1,
            flags=re.IGNORECASE,
        )
    if re.search(r'<style\b', cleaned, re.IGNORECASE):
        return re.sub(
            r'(<style\b)',
            lambda m: theme_tag + '\n' + m.group(1),
            cleaned,
            count=1,
            flags=re.IGNORECASE,
        )
    return theme_tag + '\n' + cleaned


def _extract_slide_sections(html_text):
    slides = {}
    slide_re = re.compile(r'<section\b[^>]*data-slide=["\']([a-z0-9-]+)["\'][^>]*>', re.IGNORECASE)
    tag_re = re.compile(r'<(/?)section\b[^>]*>', re.IGNORECASE)
    pos = 0
    while True:
        m = slide_re.search(html_text, pos)
        if not m:
            break
        key = m.group(1).lower()
        depth = 1
        end_idx = -1
        for tm in tag_re.finditer(html_text, m.end()):
            depth += -1 if tm.group(1) == '/' else 1
            if depth == 0:
                end_idx = tm.end()
                break
        if end_idx == -1:
            pos = m.end()
            continue
        slides.setdefault(key, html_text[m.start():end_idx])
        pos = end_idx
    return slides


def _build_card_preview_html(spec_text, theme_css=''):
    if not isinstance(spec_text, str) or not spec_text.strip() or len(spec_text) > 65536:
        return ''
    cleaned_spec = _strip_local_stylesheet_links(spec_text)
    if UI_TASTE.validate_specimen_html(cleaned_spec):
        return ''
    aug_css = _augment_theme_css_for_studio(theme_css)
    styles = '\n'.join(
        m.group(1)
        for m in re.finditer(r'<style\b[^>]*>([\s\S]*?)</style>', cleaned_spec, re.IGNORECASE)
    )
    combined_css = f'{aug_css}\n{styles}'.strip() if aug_css else styles
    slides = _extract_slide_sections(cleaned_spec)
    showcase = slides.get('showcase') or next(iter(slides.values()), '')
    if not showcase:
        inlined = _inline_theme_css_into_specimen(cleaned_spec, theme_css)
        box_rule = '<style data-maus-preview="box">html,body{margin:0;width:1024px;height:1024px;overflow:hidden;}</style>'
        if re.search(r'</head>', inlined, re.IGNORECASE):
            inlined = re.sub(
                r'(</head>)',
                lambda m: box_rule + '\n' + m.group(1),
                inlined,
                count=1,
                flags=re.IGNORECASE,
            )
        else:
            inlined = box_rule + '\n' + inlined
        return inlined[:49152]
    snippet = (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
        f'<style>{combined_css}\nhtml,body{{margin:0;width:1024px;height:1024px;overflow:hidden;}}</style>'
        f'</head><body>{showcase}</body></html>'
    )
    return snippet if len(snippet) <= 49152 else ''


def _load_pack_art(item, base_dir, source):
    """Cover art (art.svg) as data: URIs keyed by theme; invalid or missing files are skipped."""
    art = {}
    base_resolved = base_dir.resolve()
    default_light = 'art.svg' if source == 'personal' else ''
    for theme, key, default in (('light', 'art_file', default_light), ('dark', 'art_dark_file', '')):
        rel = item.get(key) or default
        if not isinstance(rel, str) or not rel.strip():
            continue
        path = (base_resolved / rel.strip()).resolve()
        if base_resolved not in path.parents or path.is_symlink() or not path.is_file():
            continue
        try:
            text = path.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        if UI_TASTE.validate_art_svg(text):
            continue
        art[theme] = 'data:image/svg+xml;base64,' + base64.b64encode(text.encode('utf-8')).decode('ascii')
    return art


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
    pack['preview_art'] = _load_pack_art(item, base_dir, source)
    pack['tokens'] = {'light': {}, 'dark': {}}
    pack['contrast_ok'] = True
    pack['contrast_issues'] = []

    css_rel = str(pack.get('css_file') or ('theme.css' if source == 'personal' else f"{pack['id']}.css"))
    base_resolved = base_dir.resolve()
    css_path = (base_resolved / css_rel).resolve()
    css_text = ''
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
            pack['card_preview_html'] = _build_card_preview_html(spec_text, css_text)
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


def _matching_tier(modules, manual):
    if not manual:
        for tier, defaults in PRESET_MODULES.items():
            if sorted(modules) == sorted(defaults):
                return tier
    return 'custom'


def _parse_profile_file(profile_path):
    fields = {}
    for raw in profile_path.read_text(encoding='utf-8', errors='replace').splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        key, _, value = line.partition('=')
        fields[key] = value.strip()
    preset = fields.get('preset', '')
    preset = {'standard': 'medium', 'strict': 'heavy'}.get(preset, preset)
    modules = list(PRESET_MODULES.get(preset, []))
    if 'modules' in fields:
        modules = [m.strip() for m in fields['modules'].split(',') if m.strip()]
        if preset in ('medium', 'heavy') and 'gate' not in modules:
            modules.insert(0, 'gate')
    manual = [m.strip() for m in fields.get('manual', '').split(',') if m.strip()]
    return preset, modules, fields.get('high_risk_paths', ''), manual


def _structure_snapshot(data):
    files = data.get('files', [])
    cycles = data['cycles']
    for edge in data['edges']:
        edge['cycle'] = any(edge['from'] in group and edge['to'] in group for group in cycles)
    districts = []
    for name in data['modules']:
        owned = [f for f in files if f['module'] == name]
        sizes = sorted((f['lines'] for f in owned if f['lines'] is not None), reverse=True)
        districts.append({'name': name, 'count': len(owned), 'lines': sum(sizes), 'preview': sizes[:9]})
    summary = {k: data[k] for k in ('verdict', 'mode', 'cycles', 'edges')}
    summary.update(score=data.get('score'), districts=districts, coverage=data.get('coverage'),
                   unresolved=data.get('unresolved_count', 0), examples=data.get('unresolved', [])[:3],
                   ambiguous=len(data.get('ambiguous', [])), empty=data.get('empty_modules', []),
                   drift=sum(len(items) for items in data.get('drift', {}).values()),
                   checked_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
    return summary, files


def _structure_result(repo, skill_dir):
    if not skill_dir:
        return {'error': '找不到结构检查工具'}, []
    try:
        proc = subprocess.run([sys.executable, '-I', '-B', str(skill_dir / 'tools' / 'structure_check.py'),
                               '--city', '--repo', str(repo)], capture_output=True, text=True, timeout=12)
        data = json.loads(proc.stdout)
        if data.get('verdict') == 'table_error':
            return {'error': ' '.join(data['errors'])}, []
        if proc.returncode or data.get('verdict') not in ('independent', 'ordered', 'tangled', 'incomplete'):
            return {'error': '结构检查未完成'}, []
        return _structure_snapshot(data)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {'error': '结构检查未完成，请重试'}, []


def _change_subscription(modules, manual, module, enabled, mode):
    key = module.split(':')[0]
    notes = []
    mods = [m for m in modules if m.split(':')[0] != key]
    manual = list(manual)
    if enabled:
        mods.append(module)
    if (not enabled or mode == 'auto') and key in manual:
        manual.remove(key)
    if enabled and mode == 'manual' and key not in manual:
        manual.append(key)
    if 'security:full' in mods:
        if key == 'review' and not enabled:
            mods[mods.index('security:full')] = 'security:light'
            notes.append('完整安全检查需要独立评审，已降为基础检查')
        elif 'review' not in mods:
            mods.append('review')
            notes.append('已自动订阅完整安全检查的前置模块「独立评审把关」')
            if 'security' in manual:
                manual.append('review')
        elif 'review' in manual and 'security' not in manual:
            if key == 'security' and mode == 'auto':
                manual.remove('review')
                notes.append('独立评审已同步改为自动')
            else:
                manual.append('security')
                notes.append('独立评审仅手动，完整安全检查也设为仅手动')
    return mods, manual, notes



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


def _normalize_design_library_ref(raw_ref):
    if raw_ref is None:
        return None, ''
    if not isinstance(raw_ref, dict):
        return None, 'design_library_ref 必须是对象。'
    if len(raw_ref) == 0:
        return None, ''
    bad_secret_keys = [k for k in raw_ref if str(k).lower() in SECRET_LIKE_KEYS]
    if bad_secret_keys:
        return None, f'禁止在 design_library_ref 中保存密钥或凭据字段: {", ".join(sorted(bad_secret_keys))}'
    raw_loc = raw_ref.get('location', '')
    if not isinstance(raw_loc, str) or not raw_loc.strip():
        return None, 'design_library_ref 缺少关联画板位置 location。'
    loc_clean = re.sub(r'[\r\n\t]+', ' ', raw_loc).strip()[:400]
    lower_loc = loc_clean.lower()
    if lower_loc.startswith(('http://', 'javascript:', 'data:')) or '<script' in lower_loc or '</style' in lower_loc:
        return None, 'design_library_ref.location 仅允许 https:// 安全链接或项目键名/文件路径。'
    raw_tid = raw_ref.get('tool_id', 'design-board')
    tool_id = re.sub(r'[\r\n\t]+', ' ', str(raw_tid or 'design-board')).strip()[:40] or 'design-board'
    raw_tname = raw_ref.get('tool_name', '')
    tool_name = re.sub(r'[\r\n\t]+', ' ', str(raw_tname or '')).strip()[:80] or tool_id
    vis = str(raw_ref.get('visibility') or 'private').strip().lower()
    if vis not in ('private', 'workspace', 'public'):
        vis = 'private'
    cleaned = {
        'tool_id': tool_id,
        'tool_name': tool_name,
        'location': loc_clean,
        'visibility': vis,
    }
    raw_node = raw_ref.get('node_id', '')
    if isinstance(raw_node, str) and raw_node.strip():
        cleaned['node_id'] = re.sub(r'[\r\n\t]+', ' ', raw_node).strip()[:80]
    return cleaned, ''


def _upsert_design_library_pointer(libraries_path, ref, pack_name, pack_id, tags):
    if not libraries_path or libraries_path.is_symlink() or libraries_path.parent.is_symlink():
        return False
    doc = _read_design_libraries(libraries_path)
    entries = list(doc.get('libraries', []))
    today = datetime.date.today().isoformat()
    clean_tags = _clean_str_list(tags or [], max_items=10, max_len=24) or []
    note_text = '私有画板模板（已联动 MAUS 风格卡）'
    updated = False
    next_entries = []
    for item in entries:
        if item.get('location') == ref['location']:
            merged = dict(item)
            merged['name'] = pack_name[:80]
            merged['tool_id'] = ref['tool_id'][:60]
            merged['tool_name'] = ref['tool_name'][:80]
            merged['tags'] = clean_tags or item.get('tags', [])
            if not merged.get('note'):
                merged['note'] = note_text
            next_entries.append(merged)
            updated = True
        else:
            next_entries.append(item)
    if not updated:
        used_ids = {item.get('id', '') for item in next_entries}
        base_slug = _slugify_tool_id(pack_id, 'board')[:34].rstrip('-') or 'board'
        cand_id = base_slug
        suffix = 2
        while cand_id in used_ids or not UI_TASTE.SLUG_RE.fullmatch(cand_id):
            cand_id = f'{base_slug[:34]}-{suffix}'[:40]
            suffix += 1
        next_entries.append({
            'id': cand_id,
            'name': pack_name[:80],
            'tool_id': ref['tool_id'][:60],
            'tool_name': ref['tool_name'][:80],
            'location': ref['location'][:300],
            'tags': clean_tags,
            'note': note_text,
            'added_at': today,
        })
    payload = {
        'schema': 'maus-design-libraries-1',
        'libraries': next_entries[:30],
        'updated_at': today,
    }
    _atomic_write_text(libraries_path, json.dumps(payload, ensure_ascii=False, indent=2) + '\n')
    return True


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
    base = {
        'schema': 'maus-projects-1',
        'active_workspace': '',
        'active_updated_at': '',
        'auto_follow_session': True,
        'manual_override_conv_id': '',
        'projects': [],
    }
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
    active_ts = data.get('active_updated_at')
    if isinstance(active_ts, str) and active_ts.strip():
        out['active_updated_at'] = active_ts.strip()[:32]
    if data.get('auto_follow_session') is False:
        out['auto_follow_session'] = False
    manual_cid = data.get('manual_override_conv_id')
    if isinstance(manual_cid, str) and manual_cid.strip():
        out['manual_override_conv_id'] = manual_cid.strip()[:128]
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


def _upsert_project(projects_path, workspace_path, manual_conv_id=None):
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
    doc['active_updated_at'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    if manual_conv_id is not None:
        doc['manual_override_conv_id'] = str(manual_conv_id).strip()[:128]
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


def _enrich_saved_projects(entries, active=None):
    out = []
    active = active or {}
    known = {item.get('workspace_path') for item in entries}
    # A running task is visible even before the project has been saved. Never persist it here.
    entries = [*entries, *({'workspace_path': wp, 'name': Path(wp).name} for wp in active if wp not in known)]
    for item in entries:
        wp = item.get('workspace_path', '')
        enriched = dict(item)
        enriched['harnesses'] = active.get(wp, [])
        cand = Path(wp).expanduser()
        if cand.is_dir():
            ps = _read_project_state(wp)
            enriched['exists'] = True
            enriched['profile_exists'] = bool(ps.get('profile_exists'))
            enriched['package_label'] = ps.get('package_label') or '未开启保护'
            enriched['sealed'] = bool(ps.get('sealed'))
            enriched['verify_summary'] = _read_verify_summary(cand.resolve())
        else:
            enriched['exists'] = False
            enriched['profile_exists'] = False
            enriched['package_label'] = '目录不存在'
            enriched['sealed'] = False
            enriched['verify_summary'] = dict(VERIFY_UNKNOWN)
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
    """Read only top-level mcpServers / [mcp_servers.*] names from JSON or TOML without inspecting values or secrets."""
    if not cfg_path or not cfg_path.is_file() or cfg_path.is_symlink():
        return []
    try:
        raw_text = cfg_path.read_text(encoding='utf-8')
    except OSError:
        return []
    if cfg_path.suffix.lower() == '.toml':
        try:
            import tomllib
        except ImportError:
            tomllib = None
        if tomllib is not None:
            try:
                data = tomllib.loads(raw_text)
            except (ValueError, OSError):
                return []
            servers = data.get('mcp_servers') if isinstance(data, dict) else None
            if isinstance(servers, dict):
                return [str(k).strip() for k in servers if str(k).strip()]
            return []
        keys = []
        for match in re.finditer(r'^\s*\[mcp_servers\.([^\].\s]+)\]', raw_text, re.MULTILINE):
            name = match.group(1).strip().strip('"\'')
            if name and name not in keys:
                keys.append(name)
        return keys
    try:
        data = json.loads(raw_text)
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(data, dict):
        return []
    servers = data.get('mcpServers')
    if not isinstance(servers, dict):
        return []
    return [str(k).strip() for k in servers if str(k).strip()]


_DISCOVERY_CACHE = {}
_CATALOG_JSON_CACHE = {}
_SKILL_DIR_CACHE = {}
_BIN_CACHE = {}


def _stat_mtime_ns(path):
    try:
        st = path.stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _discovery_fingerprint(scan_plugin_roots, scan_mcp_files):
    items = []
    for p_root in scan_plugin_roots:
        st = _stat_mtime_ns(p_root)
        items.append(('r', str(p_root), st))
        if st is not None and p_root.is_dir() and not p_root.is_symlink():
            try:
                for entry in sorted(p_root.iterdir()):
                    if entry.is_dir() and not entry.is_symlink():
                        items.append(('d', entry.name, _stat_mtime_ns(entry)))
            except OSError:
                pass
    for cfg_file in scan_mcp_files:
        items.append(('m', str(cfg_file), _stat_mtime_ns(cfg_file)))
    return tuple(items)


def _cached_which(bin_name):
    now = time.monotonic()
    hit = _BIN_CACHE.get(bin_name)
    if hit is not None and now - hit[0] < 30.0:
        return hit[1]
    found = bool(shutil.which(bin_name))
    _BIN_CACHE[bin_name] = (now, found)
    return found


def _cached_skill_subdirs(sdir):
    st = _stat_mtime_ns(sdir)
    if st is None or not sdir.is_dir() or sdir.is_symlink():
        return frozenset()
    key = str(sdir)
    hit = _SKILL_DIR_CACHE.get(key)
    if hit is not None and hit[0] == st:
        return hit[1]
    try:
        names = frozenset(e.name for e in sdir.iterdir() if e.is_dir())
    except OSError:
        names = frozenset()
    _SKILL_DIR_CACHE[key] = (st, names)
    return names


def _discover_host_plugins_and_mcps(plugins_dirs=None, mcp_configs=None, workspace_path='', host_roots_and_mcps=None):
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

        host_roots, host_mcps = host_roots_and_mcps if host_roots_and_mcps else ([], [])
        for p_dir in host_roots:
            _add_plugin_root(p_dir)
        for m_file in host_mcps:
            _add_mcp_file(m_file)

        claude_dir = os.environ.get('CLAUDE_CONFIG_DIR', '').strip()
        claude_cfg = Path(claude_dir).expanduser() if claude_dir else (Path.home() / '.claude')
        _add_mcp_file(Path.home() / '.claude.json')
        _add_mcp_file(claude_cfg / 'settings.json')
        _add_mcp_file(Path.home() / 'Library' / 'Application Support' / 'Claude' / 'claude_desktop_config.json')
        _add_mcp_file(Path.home() / '.config' / 'Claude' / 'claude_desktop_config.json')

        codex_dir = os.environ.get('CODEX_HOME', '').strip()
        codex_cfg = Path(codex_dir).expanduser() if codex_dir else (Path.home() / '.codex')
        _add_mcp_file(codex_cfg / 'config.toml')

    if workspace_path and isinstance(workspace_path, str):
        ws = Path(workspace_path).expanduser().resolve()
        ws_mcp = ws / '.mcp.json'
        if ws.is_dir() and _is_safe_repo_match(ws, ws_mcp):
            scan_mcp_files.append(ws_mcp)

    cache_key = (tuple(str(p) for p in scan_plugin_roots), tuple(str(m) for m in scan_mcp_files))
    fp = _discovery_fingerprint(scan_plugin_roots, scan_mcp_files)
    cached = _DISCOVERY_CACHE.get(cache_key)
    if cached is not None and cached[0] == fp:
        return copy.deepcopy(cached[1])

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
            pj = _plugin_manifest(entry)
            if pj is None:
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
            plugin_rec.update(_plugin_logo(_manifest_root(pj), pdata.get('logo')))
            host_plugins.append(plugin_rec)
            host_tokens.append((dir_id.lower(), f'host-plugin:{dir_id}', dir_id))
            host_tokens.append((disp_name.lower(), f'host-plugin:{dir_id}', dir_id))
            if isinstance(pdata.get('name'), str) and pdata['name'].strip():
                host_tokens.append((pdata['name'].strip().lower(), f'host-plugin:{dir_id}', dir_id))
            proot = _manifest_root(pj)
            for mcp_cand in (pj, proot / '.mcp.json', proot / 'mcp_config.json', proot / 'mcp.json'):
                for skey in _extract_mcp_server_keys(mcp_cand):
                    host_tokens.append((skey.lower(), f'host-plugin:{dir_id}', dir_id))

    for cfg_file in scan_mcp_files:
        for skey in _extract_mcp_server_keys(cfg_file):
            host_tokens.append((skey.lower(), f'host-mcp:{skey}', ''))

    _DISCOVERY_CACHE[cache_key] = (fp, copy.deepcopy((host_tokens, host_plugins)))
    return host_tokens, host_plugins


def _manifest_root(pj):
    return pj.parent.parent if pj.parent.name == '.claude-plugin' else pj.parent


def _plugin_manifest(entry):
    # plugin.json at the top, or in .claude-plugin/; a versioned cache (<plugin>/<version>/...) uses its newest version.
    for cand in (entry / 'plugin.json', entry / '.claude-plugin' / 'plugin.json'):
        if cand.is_file() and not cand.is_symlink() and not cand.parent.is_symlink():
            return cand
    try:
        versions = sorted((d for d in entry.iterdir() if d.is_dir() and not d.is_symlink()),
                          key=lambda d: d.stat().st_mtime, reverse=True)
    except OSError:
        return None
    for ver in versions[:8]:
        for cand in (ver / 'plugin.json', ver / '.claude-plugin' / 'plugin.json'):
            if cand.is_file() and not cand.is_symlink() and not cand.parent.is_symlink():
                return cand
    return None


PLUGIN_LOGO_TYPES = {'.png': 'image/png', '.svg': 'image/svg+xml', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp'}
PLUGIN_LOGO_MAX_BYTES = 96 * 1024
PLUGIN_LOGO_URL_RE = re.compile(r'^https://[A-Za-z0-9.-]+(?::\d+)?/[^\s"\'<>()]*$')


def _plugin_logo(plugin_dir, raw):
    # A plugin's own logo: a small file inside the plugin folder becomes a data URL;
    # an https URL is passed through and its origin is allowed in the panel's CSP.
    if not isinstance(raw, str) or not raw.strip():
        return {}
    raw = raw.strip()
    if raw.startswith('https://'):
        return {'icon_url': raw} if PLUGIN_LOGO_URL_RE.match(raw) and len(raw) <= 300 else {}
    try:
        cand = (plugin_dir / raw)
        if cand.is_symlink():
            return {}
        cand = cand.resolve()
        if plugin_dir.resolve() not in cand.parents or not cand.is_file():
            return {}
        mime = PLUGIN_LOGO_TYPES.get(cand.suffix.lower())
        if not mime or cand.stat().st_size > PLUGIN_LOGO_MAX_BYTES:
            return {}
        return {'icon': f'data:{mime};base64,' + base64.b64encode(cand.read_bytes()).decode('ascii')}
    except OSError:
        return {}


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


def _find_host_skills_dirs(plugins_dirs=None, explicit_skills_dirs=None, host_skills_dirs=None):
    candidates = []
    for d in (explicit_skills_dirs or []):
        if isinstance(d, str) and d.strip():
            candidates.append(Path(d).expanduser())
    env_dirs = os.environ.get('MAUS_SKILLS_DIRS', '').strip()
    if env_dirs:
        for part in env_dirs.split(os.pathsep):
            if part.strip():
                candidates.append(Path(part).expanduser())
    for pdir in (plugins_dirs or []):
        if isinstance(pdir, str) and pdir.strip():
            candidates.append(Path(pdir).expanduser().parent / 'skills')
    candidates.extend(host_skills_dirs or [])
    candidates.append(Path.home() / '.config' / 'skills')
    out = []
    seen = set()
    for cand in candidates:
        key = os.path.abspath(str(cand))
        if key in seen:
            continue
        seen.add(key)
        if cand.is_dir():
            out.append(cand)
    return out


def _load_design_tools_catalog(builtin_dir, workspace_path='', host_tokens=None, plugins_by_id=None, skills_dirs=None):
    if not builtin_dir:
        return []
    cat_path = builtin_dir / 'design-tools.json'
    cat_st = _stat_mtime_ns(cat_path)
    if cat_st is None or not cat_path.is_file():
        return []
    cached_cat = _CATALOG_JSON_CACHE.get(str(cat_path))
    if cached_cat is not None and cached_cat[0] == cat_st:
        data = cached_cat[1]
    else:
        try:
            data = json.loads(cat_path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            return []
        _CATALOG_JSON_CACHE[str(cat_path)] = (cat_st, data)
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
    s_dirs = skills_dirs or []
    out = []
    for t in raw_tools:
        if not isinstance(t, dict) or not t.get('id'):
            continue
        via = _match_keywords_against_tokens(t.get('probe_mcp_keywords', []), tokens, t['id'], p_map)
        if t['id'] == 'host-image-gen' and 'gemini-api' in p_map:
            tag = 'host-plugin:gemini-api'
            if tag not in via:
                via.append(tag)
        for b in t.get('probe_bins', []):
            if b and _cached_which(str(b)):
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
        matched_skills = []
        skill_dir_sets = [(sdir, _cached_skill_subdirs(sdir)) for sdir in s_dirs]
        for sname in t.get('probe_skill_names', []):
            if not isinstance(sname, str) or not sname.strip():
                continue
            clean_s = sname.strip()
            for _sdir, subnames in skill_dir_sets:
                if clean_s in subnames:
                    tag = f'host-skill:{clean_s}'
                    if tag not in via:
                        via.append(tag)
                    if clean_s not in matched_skills:
                        matched_skills.append(clean_s)
                    break
        item = {k: t[k] for k in ('id', 'name', 'role', 'pricing', 'license', 'categories',
                                   'capabilities', 'best_for', 'pitfall', 'install_hint', 'official_url') if k in t}
        item['detected_via'] = via
        if matched_skills:
            item['matched_skills'] = matched_skills
            item['is_pro'] = any(s.endswith('-pro') for s in matched_skills)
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
    if (cwd / '.maus' / 'profile').is_file() or (cwd / '.guardrails' / 'profile').is_file() or (cwd / '.git').exists():
        return str(cwd)
    return ''


_MAUS_GITIGNORE_HEADER = '# MAUS-START (managed by MakeAUsefulSlop)'
_MAUS_GITIGNORE_END = '# MAUS-END'
_BUILTIN_IGNORE_ENTRIES = ('artifacts/', '.maus/preferences.json', 'docs/spec/deferred.md')


def _default_maus_gitignore(local_only=False):
    return {
        'present': False,
        'local_only': bool(local_only),
        'ignore_artifacts': True,
        'ignore_preferences': True,
        'ignore_deferred': False,
        'custom_entries': [],
        'entries': ['artifacts/', '.maus/preferences.json'],
    }


def _is_repo_local_only(ws: Path) -> bool:
    exclude = ws / '.git' / 'info' / 'exclude'
    if not exclude.is_file() or exclude.is_symlink():
        return False
    try:
        lines = exclude.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return False
    in_block = False
    for raw in lines:
        s = raw.strip()
        if s == '# MAUS-LOCAL-ONLY-START':
            in_block = True
            continue
        if s == '# MAUS-LOCAL-ONLY-END':
            in_block = False
            continue
        if in_block and s in ('.maus/profile', '/.maus/profile'):
            return True
    return False


def _read_maus_gitignore(ws: Path) -> dict:
    local_only = _is_repo_local_only(ws)
    gi_path = ws / '.gitignore'
    if not gi_path.is_file() or gi_path.is_symlink():
        return _default_maus_gitignore(local_only=local_only)
    try:
        lines = gi_path.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return _default_maus_gitignore(local_only=local_only)
    start_idx = next((i for i, ln in enumerate(lines) if ln.strip().startswith('# MAUS-START')), None)
    if start_idx is None:
        return _default_maus_gitignore(local_only=local_only)
    end_idx = next((i for i in range(start_idx + 1, len(lines)) if lines[i].strip() == _MAUS_GITIGNORE_END), None)
    if end_idx is None:
        return _default_maus_gitignore(local_only=local_only)
    entries = [ln.strip() for ln in lines[start_idx + 1:end_idx] if ln.strip() and not ln.strip().startswith('#')]
    entry_set = set(entries)
    custom = [e for e in entries if e not in _BUILTIN_IGNORE_ENTRIES and e != 'artifacts']
    return {
        'present': True,
        'local_only': local_only,
        'ignore_artifacts': ('artifacts/' in entry_set) or ('artifacts' in entry_set),
        'ignore_preferences': '.maus/preferences.json' in entry_set,
        'ignore_deferred': 'docs/spec/deferred.md' in entry_set,
        'custom_entries': custom,
        'entries': entries,
    }


def _write_maus_gitignore(ws: Path, ignore_artifacts: bool, ignore_preferences: bool, ignore_deferred: bool, custom_entries) -> None:
    gi_path = ws / '.gitignore'
    if gi_path.is_symlink():
        raise ValueError('.gitignore 是符号链接，拒绝写入。')
    if custom_entries is None:
        custom_entries = []
    if not isinstance(custom_entries, list):
        raise TypeError('custom_entries 必须是列表。')
    sanitized_custom = []
    seen = set()
    for raw in custom_entries:
        if not isinstance(raw, str):
            continue
        pat = raw.strip()
        if not pat:
            continue
        if '\n' in pat or '\r' in pat or '# MAUS-START' in pat or _MAUS_GITIGNORE_END in pat:
            raise ValueError(f'非法忽略条目：{pat}')
        if len(pat) > 120:
            raise ValueError(f'忽略条目过长（最多 120 字符）：{pat[:30]}...')
        if pat in _BUILTIN_IGNORE_ENTRIES or pat == 'artifacts' or pat in seen:
            continue
        seen.add(pat)
        sanitized_custom.append(pat)
        if len(sanitized_custom) >= 30:
            break

    entries = []
    if ignore_artifacts:
        entries.append('artifacts/')
    if ignore_preferences:
        entries.append('.maus/preferences.json')
    if ignore_deferred:
        entries.append('docs/spec/deferred.md')
    entries.extend(sanitized_custom)

    existing_lines = gi_path.read_text(encoding='utf-8').splitlines() if gi_path.is_file() else []
    start_idx = next((i for i, ln in enumerate(existing_lines) if ln.strip().startswith('# MAUS-START')), None)
    end_idx = None
    if start_idx is not None:
        end_idx = next((i for i in range(start_idx + 1, len(existing_lines)) if existing_lines[i].strip() == _MAUS_GITIGNORE_END), None)
        if end_idx is None:
            raise ValueError('.gitignore 中的 # MAUS-START 缺少对应的 # MAUS-END。')

    block = [_MAUS_GITIGNORE_HEADER, *entries, _MAUS_GITIGNORE_END]
    if start_idx is not None:
        new_lines = existing_lines[:start_idx] + block + existing_lines[end_idx + 1:]
    else:
        new_lines = list(existing_lines)
        if new_lines and new_lines[-1].strip():
            new_lines.append('')
        new_lines.extend(block)
    _atomic_write_text(gi_path, '\n'.join(new_lines) + '\n')


_SEAL_HISTORY_CACHE = {}


def _git_head_marker(ws):
    dotgit = ws / '.git'
    git_dir = None
    if dotgit.is_dir():
        git_dir = dotgit
    elif dotgit.is_file():
        try:
            text = dotgit.read_text(encoding='utf-8', errors='replace').strip()
            if text.startswith('gitdir:'):
                cand = Path(text.split(':', 1)[1].strip())
                git_dir = cand if cand.is_absolute() else (ws / cand).resolve()
        except OSError:
            git_dir = None
    if git_dir is not None and git_dir.is_dir():
        try:
            head_raw = (git_dir / 'HEAD').read_text(encoding='utf-8', errors='replace').strip()
            if head_raw.startswith('ref:'):
                ref_name = head_raw.split(':', 1)[1].strip()
                ref_file = git_dir / ref_name
                if ref_file.is_file():
                    return ref_file.read_text(encoding='utf-8', errors='replace').strip()
                packed = git_dir / 'packed-refs'
                if packed.is_file():
                    for line in packed.read_text(encoding='utf-8', errors='replace').splitlines():
                        if not line.startswith('#') and line.endswith(' ' + ref_name):
                            return line.split(' ', 1)[0].strip()
                return f'unborn:{ref_name}'
            if head_raw:
                return head_raw
        except OSError:
            pass
    try:
        res = subprocess.run(['git', '-C', str(ws), 'rev-parse', 'HEAD'], capture_output=True, text=True, timeout=2, check=False)
        return res.stdout.strip() if res.returncode == 0 else ''
    except (OSError, subprocess.SubprocessError):
        return ''


def _sealed_in_git_history(ws):
    marker = _git_head_marker(ws)
    if not marker or marker.startswith('unborn:'):
        return False
    cache_key = (str(ws), marker)
    if cache_key in _SEAL_HISTORY_CACHE:
        return _SEAL_HISTORY_CACHE[cache_key]
    try:
        res = subprocess.run(
            [
                'git', '-C', str(ws), 'log', '-n', '1', '--format=%H', '--',
                '.maus/manifest.sha256', '.maus/gate2.sha', '.maus/gate2-init.sha',
                '.guardrails/manifest.sha256', '.guardrails/gate2.sha', '.guardrails/gate2-init.sha',
            ],
            capture_output=True, text=True, timeout=2, check=False,
        )
        found = res.returncode == 0 and bool(res.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        found = False
    if len(_SEAL_HISTORY_CACHE) >= 64:
        _SEAL_HISTORY_CACHE.clear()
    _SEAL_HISTORY_CACHE[cache_key] = found
    return found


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
            'seal_missing': False,
            'seal_reason': '',
            'editable': False,
            'gitignore': _default_maus_gitignore(),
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
            'seal_missing': False,
            'seal_reason': '',
            'editable': False,
            'gitignore': _default_maus_gitignore(),
            'frontend_pack': {'present': False, 'path': '', 'sections': {}},
            'design_brief': {'present': False, 'path': '', 'title': '', 'sections': {}},
        }
    cfg_dir, legacy_layout = _resolve_project_config_dir(ws)
    profile_path = cfg_dir / 'profile'
    seal_files_present = any(
        (cfg_dir / fname).exists() or (cfg_dir / fname).is_symlink()
        for fname in ('manifest.sha256', 'gate2.sha', 'gate2-init.sha')
    )
    history_sealed = (not seal_files_present) and _sealed_in_git_history(ws)
    gitignore_state = _read_maus_gitignore(ws)
    frontend_pack = _summarize_frontend_pack(ws)
    design_brief = _summarize_design_brief(ws)
    if not profile_path.is_file() or profile_path.is_symlink():
        sealed = seal_files_present or history_sealed
        reason = '检测到安全防篡改清单' if seal_files_present else (
            'Git 历史曾密封（仅删工作区封条不会解封，验收仍会拦截；需执行 maus-gate reseal 重新封存）' if history_sealed else ''
        )
        return {
            'loaded': True,
            'workspace_path': str(ws),
            'profile_exists': False,
            'config_dir': '.guardrails' if legacy_layout else '.maus',
            'legacy_layout': legacy_layout,
            'package_label': '轻量或未初始化',
            'preset': '',
            'modules': [],
            'high_risk_paths': '',
            'sealed': sealed,
            'seal_missing': history_sealed,
            'seal_reason': reason,
            'editable': False,
            'gitignore': gitignore_state,
            'frontend_pack': frontend_pack,
            'design_brief': design_brief,
        }
    preset, modules, high_risk_paths, manual = _parse_profile_file(profile_path)
    sealed = preset in ('heavy', 'strict') or bool(high_risk_paths) or seal_files_present or history_sealed
    reasons = []
    if preset in ('heavy', 'strict'):
        reasons.append('严格档项目')
    if high_risk_paths:
        reasons.append('已配置高风险路径')
    if seal_files_present:
        reasons.append('存在防篡改密封清单')
    if history_sealed:
        reasons.append('Git 历史曾密封（仅删工作区封条不会解封，验收仍会拦截；需执行 maus-gate reseal 重新封存）')
    display_tier = preset
    if not sealed and preset in ('custom', 'medium'):
        match = _matching_tier(modules, manual)
        # Matching strict checks alone does not seal a project.
        display_tier = 'custom' if match == 'heavy' else match
    pkg_label = TIER_LABELS.get(display_tier, '未识别')
    return {
        'loaded': True,
        'workspace_path': str(ws),
        'profile_exists': True,
        'config_dir': '.guardrails' if legacy_layout else '.maus',
        'legacy_layout': legacy_layout,
        'package_label': pkg_label,
        'preset': preset,
        'display_tier': display_tier,
        'modules': modules,
        'manual': manual,
        'high_risk_paths': high_risk_paths,
        'sealed': sealed,
        'seal_missing': history_sealed,
        'seal_reason': ' / '.join(reasons),
        'editable': (not sealed) and (preset in ('medium', 'custom')),
        'gitignore': gitignore_state,
        'frontend_pack': frontend_pack,
        'design_brief': design_brief,
    }


def _read_requested_tier(ws):
    try:
        cfg_dir, _ = _resolve_project_config_dir(Path(ws))
        path = cfg_dir / REQUESTED_TIER_FILE
        if not path.is_file() or path.is_symlink() or path.stat().st_size > 4096:
            return None
        doc = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict) or doc.get('tier') not in TIER_PRESETS:
        return None
    tier = doc['tier']
    mods = PRESET_MODULES.get(tier, doc.get('modules'))
    manual = doc.get('manual', []) if tier == 'custom' else []
    if not isinstance(mods, list) or not isinstance(manual, list) or any(m not in SUPPORTED_TOOLS for m in mods):
        return None
    ids = [m.split(':')[0] for m in mods]
    if len(set(ids)) != len(ids) or any(m not in ids for m in manual):
        return None
    return {'tier': tier, 'modules': mods, 'manual': manual, 'requested_at': str(doc.get('requested_at') or '')[:40]}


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


# =========================================================
# Canvas drafts, annotation basket, project health summary
# (backend plan P0-1 / P0-2 / P0-7)
# =========================================================
CANVAS_ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')
CANVAS_VIEWPORT_RE = re.compile(r'^[0-9]{3,4}x[0-9]{3,4}$')
CANVAS_KINDS = frozenset({'html', 'image'})
DRAFT_STATUSES = ('review', 'ready', 'sent', 'archived')
PROFILE_BACKUP_NAME_RE = re.compile(r'^maus-profile-\d{4}-\d{2}-\d{2}-\d{6}\.json$')


def _profile_backup_dir():
    # MAUS_PROFILE_BACKUP_DIR exists for tests; users get their Downloads folder.
    override = os.environ.get('MAUS_PROFILE_BACKUP_DIR', '').strip()
    if override:
        return Path(override).expanduser()
    downloads = Path.home() / 'Downloads'
    return downloads if downloads.is_dir() else Path.home()


def _reveal_in_file_manager(path):
    import subprocess
    if sys.platform == 'darwin':
        cmd = ['open', '-R', str(path)]
    elif os.name == 'nt':
        cmd = ['explorer', f'/select,{path}']
    else:
        opener = shutil.which('xdg-open')
        if not opener:
            return False
        cmd = [opener, str(path.parent)]
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return False
    return True
DRAFT_TRANSITIONS = {
    'review': frozenset({'ready', 'archived'}),
    'ready': frozenset({'review', 'sent', 'archived'}),
    'sent': frozenset({'archived'}),
    'archived': frozenset({'review'}),
}
ANNOTATION_TYPES = frozenset({'pin', 'box'})
CANVAS_MAX_DRAFTS = 200
CANVAS_MAX_ANNOTATIONS_PER_DRAFT = 60
CANVAS_COMMENT_MAX = 500
REVIEW_HISTORY_LIMIT = 5
CANVAS_PREVIEW_EXTS = {'html': frozenset({'.html', '.htm'}), 'image': frozenset({'.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg'})}
CANVAS_PREVIEW_MAX_BYTES = 2 * 1024 * 1024
HEALTH_FILE_MAX_BYTES = 256 * 1024
VERIFY_UNKNOWN = {'status': 'unknown', 'updated_at': '', 'passed': 0, 'failed': 0, 'top_failure': ''}
CANVAS_TOOL_NAMES = frozenset({
    'push_canvas_draft', 'app_get_canvas_state', 'app_save_canvas_annotations',
    'app_set_draft_status', 'app_list_pending_annotations', 'app_send_annotations',
    'app_read_draft_preview',
})
CANVAS_WRITE_TOOLS = frozenset({'app_save_canvas_annotations', 'app_set_draft_status', 'app_send_annotations'})


def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _canvas_dir(ws):
    cfg_dir, _ = _resolve_project_config_dir(ws)
    return cfg_dir / 'canvas'


def _safe_canvas_dir(ws, create=False):
    """Return <cfg>/canvas, refusing symlinked config or canvas directories."""
    cfg_dir, _ = _resolve_project_config_dir(ws)
    cdir = cfg_dir / 'canvas'
    for p in (cfg_dir, cdir):
        if p.is_symlink():
            raise ValueError('画板目录不能是符号链接。')
    if create:
        cdir.mkdir(parents=True, exist_ok=True)
    return cdir


def _read_canvas_json(path, key, default):
    if not path.is_file() or path.is_symlink():
        return default
    try:
        doc = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return default
    val = doc.get(key) if isinstance(doc, dict) else None
    return val if isinstance(val, type(default)) else default


def _read_canvas(ws):
    try:
        cdir = _safe_canvas_dir(ws)
    except ValueError:
        return [], {}
    drafts, seen = [], set()
    for d in _read_canvas_json(cdir / 'drafts.json', 'drafts', []):
        if not isinstance(d, dict) or not isinstance(d.get('id'), str) or not CANVAS_ID_RE.match(d['id']) or d['id'] in seen:
            continue
        d = dict(d)
        d.pop('invalid', None)
        d.pop('missing', None)
        if d.get('status') not in DRAFT_STATUSES:
            d['status'] = 'review'
        if d.get('kind') not in CANVAS_KINDS:
            d['kind'] = 'html'
        try:
            d['path'] = _validate_draft_path(ws, d.get('path'), d['kind'], must_exist=False)
            d['missing'] = not (ws / d['path']).is_file()
        except ValueError:
            d['path'] = ''
            d['invalid'] = True
        seen.add(d['id'])
        drafts.append(d)
    anns = {}
    for k, rows in _read_canvas_json(cdir / 'annotations.json', 'annotations', {}).items():
        if not CANVAS_ID_RE.match(str(k)) or not isinstance(rows, list):
            continue
        clean = []
        for a in rows:
            try:
                c = _clean_annotation(a, a.get('viewport', '') if isinstance(a, dict) else '')
            except (ValueError, AttributeError, TypeError):
                continue
            c['sent'] = a.get('sent') is True
            for extra in ('sent_at', 'updated_at'):
                if isinstance(a.get(extra), str):
                    c[extra] = a[extra][:32]
            clean.append(c)
        anns[k] = clean
    vp_by_id = {d['id']: d.get('viewport', '') for d in drafts}
    for k, rows in anns.items():
        for a in rows:
            if not CANVAS_VIEWPORT_RE.match(str(a.get('viewport', ''))):
                a['viewport'] = vp_by_id.get(k, '') if CANVAS_VIEWPORT_RE.match(str(vp_by_id.get(k, ''))) else ''
    return drafts, anns


def _write_canvas(ws, drafts=None, annotations=None):
    cdir = _safe_canvas_dir(ws, create=True)
    if drafts is not None:
        drafts = [{k: v for k, v in d.items() if k not in ('missing', 'invalid')} for d in drafts]
        _atomic_write_text(cdir / 'drafts.json', json.dumps({'schema': 'maus.canvas.v1', 'drafts': drafts}, ensure_ascii=False, indent=2) + '\n')
    if annotations is not None:
        _atomic_write_text(cdir / 'annotations.json', json.dumps({'schema': 'maus.canvas.v1', 'annotations': annotations}, ensure_ascii=False, indent=2) + '\n')


def _validate_draft_path(ws, raw_path, kind='html', must_exist=True):
    """Preview files: regular, non-symlinked html/image files inside the workspace, no hidden segments."""
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ValueError('草稿缺少预览文件路径。')
    p = Path(raw_path.strip()).expanduser()
    if not p.is_absolute():
        p = ws / p
    if p.is_symlink():
        raise ValueError(f'预览文件不能是符号链接：{raw_path}')
    resolved = p.resolve()
    try:
        rel = resolved.relative_to(ws)
    except ValueError:
        raise ValueError(f'预览文件必须在项目目录内：{raw_path}') from None
    if any(part.startswith('.') and part not in ('.maus',) for part in rel.parts) or 'node_modules' in rel.parts:
        raise ValueError(f'预览文件不能放在隐藏目录或隐藏文件里：{raw_path}')
    if resolved.suffix.lower() not in CANVAS_PREVIEW_EXTS.get(kind, frozenset()):
        raise ValueError(f'预览文件类型不对：{kind} 草稿只接受 {"、".join(sorted(CANVAS_PREVIEW_EXTS.get(kind, ())))}。')
    if must_exist and not resolved.is_file():
        raise ValueError(f'找不到预览文件：{raw_path}')
    return rel.as_posix()


def _clean_draft(ws, raw, batch_title):
    if not isinstance(raw, dict):
        raise ValueError('每个草稿都必须是对象。')
    did = str(raw.get('id', '')).strip()
    if not CANVAS_ID_RE.match(did):
        raise ValueError(f'草稿 id 无效：{did or "（空）"}')
    kind = raw.get('kind', 'html')
    if kind not in CANVAS_KINDS:
        raise ValueError(f'草稿 {did} 的类型只能是 html 或 image。')
    viewport = str(raw.get('viewport', '1440x900')).strip()
    if not CANVAS_VIEWPORT_RE.match(viewport):
        raise ValueError(f'草稿 {did} 的视口格式应为 宽x高，例如 1440x900。')
    title = str(raw.get('title', '') or did).strip()[:120]
    out = {
        'id': did,
        'title': title,
        'kind': kind,
        'path': _validate_draft_path(ws, raw.get('path'), kind),
        'viewport': viewport,
        'tags': _clean_str_list(raw.get('tags', []), max_items=8, max_len=40),
        'batch_title': batch_title,
    }
    for opt in ('page', 'draw_id', 'slot', 'concept'):
        val = raw.get(opt)
        if isinstance(val, str) and val.strip():
            out[opt] = val.strip()[:120]
        elif isinstance(val, (int, bool)) and opt in ('slot', 'concept'):
            out[opt] = val
    return out


def _clean_annotation(raw, viewport):
    if not isinstance(raw, dict):
        raise ValueError('每条批注都必须是对象。')
    aid = str(raw.get('id', '')).strip()
    if not CANVAS_ID_RE.match(aid):
        raise ValueError(f'批注 id 无效：{aid or "（空）"}')
    atype = raw.get('type', 'pin')
    if atype not in ANNOTATION_TYPES:
        raise ValueError('批注类型只能是 pin 或 box。')
    out = {'id': aid, 'type': atype, 'viewport': viewport}
    fields = ('x_pct', 'y_pct', 'w_pct', 'h_pct') if atype == 'box' else ('x_pct', 'y_pct')
    for f in fields:
        v = raw.get(f)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not (0 <= v <= 100):
            raise ValueError(f'批注 {aid} 的 {f} 必须是 0–100 之间的百分比。')
        out[f] = round(float(v), 2)
    if atype == 'box':
        if out['w_pct'] <= 0 or out['h_pct'] <= 0 or out['x_pct'] + out['w_pct'] > 100.01 or out['y_pct'] + out['h_pct'] > 100.01:
            raise ValueError(f'批注 {aid} 的框选超出了画面。')
    comment = raw.get('comment', '')
    if not isinstance(comment, str) or not comment.strip():
        raise ValueError(f'批注 {aid} 缺少文字。')
    out['comment'] = re.sub(r'\s+', ' ', comment).strip()[:CANVAS_COMMENT_MAX]
    out['sent'] = False
    return out


def _canvas_summary(drafts, annotations):
    by_status = {s: [] for s in DRAFT_STATUSES}
    for d in drafts:
        by_status.get(d.get('status', 'review'), by_status['review']).append(d)
    pending = sum(1 for d in by_status['review'] for a in annotations.get(d['id'], []) if not a.get('sent'))
    brief = lambda d: {k: d.get(k, '') for k in ('id', 'title', 'page', 'viewport', 'batch_title', 'updated_at')}
    return {
        'counts': {s: len(v) for s, v in by_status.items()},
        'review': [brief(d) for d in by_status['review']],
        'ready': [brief(d) for d in by_status['ready']],
        'pending_annotations': pending,
    }


def _pending_annotation_groups(drafts, annotations, draft_ids=None):
    groups = []
    for d in drafts:
        if d.get('status', 'review') != 'review':
            continue
        if draft_ids is not None and d['id'] not in draft_ids:
            continue
        items = [a for a in annotations.get(d['id'], []) if not a.get('sent')]
        if items:
            groups.append({'draft': d, 'annotations': items})
    return groups


def _annotation_message(ws, groups):
    lines = ['[MAUS Studio 画板批注]', f'项目：{ws}', '请按以下画面坐标与批注修改，并把下一版推回画板：']
    for g in groups:
        d = g['draft']
        label = d.get('page') or d.get('title') or d['id']
        lines.append('')
        lines.append(f'## {label}（方案 {d["id"]}，视口 {d.get("viewport", "")}，文件 {d.get("path", "")}）')
        for i, a in enumerate(g['annotations'], 1):
            where = f'({a["x_pct"]:g}%, {a["y_pct"]:g}%)'
            if a.get('type') == 'box':
                where += f' 框选 {a.get("w_pct", 0):g}%×{a.get("h_pct", 0):g}%'
            lines.append(f'{i}. 坐标 {where}：{a["comment"]}')
    return '\n'.join(lines)


def _approved_message(ws, drafts):
    lines = ['[MAUS Studio 方案已通过]', f'项目：{ws}', '以下方案已确认方向，请按方案实现到正式代码：']
    for i, d in enumerate(drafts, 1):
        label = d.get('page') or d.get('title') or d['id']
        lines.append(f'{i}. {label}：方案 {d["id"]}（视口 {d.get("viewport", "")}，文件 {d.get("path", "")}）')
    return '\n'.join(lines)


def _read_health_json(ws, rel_dir, name):
    base = ws / rel_dir
    path = base / name
    if base.is_symlink() or path.is_symlink() or not path.is_file():
        return None, False
    try:
        if path.stat().st_size > HEALTH_FILE_MAX_BYTES:
            return None, True
        return json.loads(path.read_text(encoding='utf-8')), True
    except (OSError, ValueError, UnicodeDecodeError):
        return None, True


def _finite(v, default=None):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return default
    return float(v)


def _read_verify_summary(ws):
    unknown = dict(VERIFY_UNKNOWN)
    cfg_dir, _ = _resolve_project_config_dir(ws)
    for rel_dir in ('artifacts', cfg_dir.name):
        rep, found = _read_health_json(ws, rel_dir, 'verify-report.json')
        if not found:
            continue
        if rep is None:
            return {**unknown, 'top_failure': '验收报告无法读取'}
        if not isinstance(rep, dict):
            return unknown
        checks = [
            ('密钥扫描', rep.get('gitleaks_exit') == 0),
            ('注释检查', rep.get('comment_exit') == 0),
            ('代码规范', rep.get('lint_exit') == 0),
            ('测试', rep.get('test_exit') == 0 and not rep.get('tests_not_run')),
            ('防篡改清单', rep.get('manifest_ok') is True),
            ('工作区干净', rep.get('worktree_clean') is True),
        ]
        if rep.get('gitleaks_exit') == 127 and rep.get('overall_pass') is True:
            checks = checks[1:]
        failed = [name for name, ok in checks if not ok]
        overall = rep.get('overall_pass')
        status = 'pass' if overall is True else ('fail' if overall is False else ('fail' if failed else 'pass'))
        return {
            'status': status,
            'updated_at': rep['timestamp_utc'][:32] if isinstance(rep.get('timestamp_utc'), str) else '',
            'passed': len(checks) - len(failed),
            'failed': len(failed),
            'top_failure': failed[0] if failed else '',
        }
    return unknown


REVIEW_REPORT_MAX_BYTES = 262_144
_PLAN_CLOSED_RE = re.compile(r'(?:状态|status)\s*[:：]\s*(?:已完成|已归档|done|archived|completed)\b', re.IGNORECASE)


def _resolve_safe_artifact_report(repo, raw_rel):
    if not isinstance(raw_rel, str):
        raise ValueError('report_path 必须是字符串。')
    rel = raw_rel.strip().replace('\\', '/')
    if not rel or len(rel) > 240 or rel.startswith('/'):
        raise ValueError('report_path 必须是相对路径。')
    parts = Path(rel).parts
    if not parts or parts[0] != 'artifacts' or '..' in parts or not rel.lower().endswith('.md'):
        raise ValueError('report_path 必须位于 artifacts/ 下且为 .md 文件。')
    art_root = repo / 'artifacts'
    if art_root.is_symlink():
        raise ValueError('artifacts 目录不能是符号链接。')
    cur = repo
    for part in parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError('report_path 不能包含符号链接。')
    if not art_root.exists():
        return Path(*parts).as_posix(), (repo / Path(*parts))
    art_resolved = art_root.resolve()
    target = (repo / Path(*parts)).resolve()
    if art_resolved not in target.parents:
        raise ValueError('report_path 越界，必须位于 artifacts/ 内。')
    return Path(*parts).as_posix(), target


def _clean_dimensions(raw, max_score=10.0):
    if not isinstance(raw, list):
        return []
    out = []
    for item in raw[:12]:
        if not isinstance(item, dict):
            continue
        name = re.sub(r'\s+', ' ', str(item.get('name') or '')).strip()[:40]
        sc = _finite(item.get('score'))
        if not name or sc is None:
            continue
        out.append({'name': name, 'score': round(min(max(sc, 0.0), max_score), 2)})
    return out


def _clean_finding_counts(raw):
    if not isinstance(raw, dict):
        return {}
    out = {}
    for k, v in list(raw.items())[:8]:
        key = re.sub(r'\s+', ' ', str(k or '')).strip()[:24]
        if not key or not isinstance(v, int) or isinstance(v, bool) or v < 0:
            continue
        out[key] = v
    return out


def _read_active_plans(ws):
    if not ws:
        return []
    plans_dir = Path(ws) / 'docs' / 'spec' / 'plans'
    if plans_dir.is_symlink() or not plans_dir.is_dir():
        return []
    out = []
    try:
        files = sorted(plans_dir.glob('*.md'))
    except OSError:
        return []
    for p in files[:10]:
        if p.is_symlink() or not p.is_file():
            continue
        try:
            head = '\n'.join(p.read_text(encoding='utf-8', errors='replace')[:1024].splitlines()[:10])
        except OSError:
            continue
        title = p.stem
        for line in head.splitlines():
            if line.startswith('# '):
                title = line[2:].strip()[:80] or title
                break
        closed = bool(_PLAN_CLOSED_RE.search(head))
        out.append({
            'path': f'docs/spec/plans/{p.name}',
            'title': title,
            'status': 'done' if closed else 'active',
        })
    return out


_ROLLBACK_METRICS_CACHE = {}
_REVERT_SUBJ_RE = re.compile(r'^(?:revert\b|回滚|撤销提交)|\brevert(?:ed|s)?\b', re.IGNORECASE)
_FIXUP_SUBJ_RE = re.compile(
    r'^(?:fixup!|squash!)|^(?:hotfix|fix)(?:\([^)]*\))?:\s*.*(?:regression|broken|rollback|revert|typo)|返工|修回退|热修',
    re.IGNORECASE,
)
_IMP_HEAD_RE = re.compile(r'^##\s+(.+)$', re.MULTILINE)
_IMP_FIELD_RE = re.compile(r'^\s*[-*]?\s*\*{0,2}(status|状态|date|日期|repro|复现|blocker|阻塞)\*{0,2}\s*[:：]\s*(.+)$', re.IGNORECASE | re.MULTILINE)
_IMP_CLOSED_VAL_RE = re.compile(r'^(?:retested-pass|obsolete|done|closed|已通过|已废弃)\b', re.IGNORECASE)
_IMP_EMPTY_ROLLBACK = {
    'total_commits': 0,
    'revert_count': 0,
    'fixup_count': 0,
    'rollback_rate': None,
    'churn_rate': None,
    'status': 'unknown',
    'recent_events': [],
}
_IMP_EMPTY_TASKS = {
    'exists': False,
    'path': 'docs/spec/impossible.md',
    'open_count': 0,
    'resolved_count': 0,
    'items': [],
}


def _read_rollback_metrics(ws):
    if not ws:
        return dict(_IMP_EMPTY_ROLLBACK)
    ws_path = Path(ws)
    marker = _git_head_marker(ws_path)
    if not marker or marker.startswith('unborn:'):
        return dict(_IMP_EMPTY_ROLLBACK)
    cache_key = (str(ws_path), marker)
    if cache_key in _ROLLBACK_METRICS_CACHE:
        return dict(_ROLLBACK_METRICS_CACHE[cache_key])
    try:
        res = subprocess.run(
            ['git', '-C', str(ws_path), 'log', '--no-merges', '-n', '30', '--format=%H%x1f%h%x1f%cI%x1f%s'],
            capture_output=True, text=True, timeout=2, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return dict(_IMP_EMPTY_ROLLBACK)
    if res.returncode != 0 or not res.stdout.strip():
        return dict(_IMP_EMPTY_ROLLBACK)
    rows = [ln.split('\x1f') for ln in res.stdout.splitlines() if '\x1f' in ln]
    total = len(rows)
    if total == 0:
        return dict(_IMP_EMPTY_ROLLBACK)
    revert_n = 0
    fixup_n = 0
    events = []
    for parts in rows:
        if len(parts) < 4:
            continue
        sha, short_sha, date_str, subj = parts[0][:40], parts[1][:12], parts[2][:32], parts[3].strip()[:140]
        kind = ''
        if _REVERT_SUBJ_RE.search(subj):
            kind = 'revert'
            revert_n += 1
        elif _FIXUP_SUBJ_RE.search(subj):
            kind = 'fixup'
            fixup_n += 1
        if kind and len(events) < 5:
            events.append({'sha': sha, 'short': short_sha, 'date': date_str[:10], 'kind': kind, 'subject': subj})
    out = {
        'total_commits': total,
        'revert_count': revert_n,
        'fixup_count': fixup_n,
        'rollback_rate': round(revert_n / total, 4),
        'churn_rate': round((revert_n + fixup_n) / total, 4),
        'status': 'warn' if (revert_n / total) >= 0.1 or (fixup_n + revert_n) >= 5 else 'ok',
        'recent_events': events,
    }
    if len(_ROLLBACK_METRICS_CACHE) >= 64:
        _ROLLBACK_METRICS_CACHE.clear()
    _ROLLBACK_METRICS_CACHE[cache_key] = out
    return dict(out)


def _read_impossible_tasks(ws):
    if not ws:
        return dict(_IMP_EMPTY_TASKS)
    path = Path(ws) / 'docs' / 'spec' / 'impossible.md'
    if path.is_symlink() or not path.is_file():
        return dict(_IMP_EMPTY_TASKS)
    try:
        if path.stat().st_size > 65_536:
            return dict(_IMP_EMPTY_TASKS)
        text = path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return dict(_IMP_EMPTY_TASKS)
    matches = list(_IMP_HEAD_RE.finditer(text))
    items = []
    open_n = 0
    resolved_n = 0
    for idx, m in enumerate(matches):
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        body = text[m.end():end]
        fields = {}
        for fm in _IMP_FIELD_RE.finditer(body):
            fk = fm.group(1).lower()
            fv = fm.group(2).strip()[:200]
            if fk in ('status', '状态'):
                fields['status'] = fv
            elif fk in ('date', '日期'):
                fields['date'] = fv[:32]
            elif fk in ('repro', '复现'):
                fields['repro'] = fv
            elif fk in ('blocker', '阻塞'):
                fields['blocker'] = fv
        raw_status = fields.get('status', 'open')
        is_closed = bool(_IMP_CLOSED_VAL_RE.search(raw_status))
        norm_status = 'resolved' if is_closed else 'open'
        if is_closed:
            resolved_n += 1
        else:
            open_n += 1
        if len(items) < 20:
            items.append({
                'title': m.group(1).strip()[:100],
                'status': norm_status,
                'raw_status': raw_status[:32],
                'date': fields.get('date', ''),
                'repro': fields.get('repro', ''),
                'blocker': fields.get('blocker', ''),
            })
    return {
        'exists': True,
        'path': 'docs/spec/impossible.md',
        'open_count': open_n,
        'resolved_count': resolved_n,
        'items': items,
    }


def _read_review_history(ws):
    cfg_dir, _ = _resolve_project_config_dir(ws)
    doc, _found = _read_health_json(ws, cfg_dir.name, 'review-history.json')
    if doc is None:
        return []
    rows = doc.get('rounds', doc) if isinstance(doc, dict) else doc
    if not isinstance(rows, list):
        return []
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        score = _finite(r.get('score'))
        max_score = _finite(r.get('max_score'), 10.0)
        if score is None or max_score is None or max_score <= 0:
            continue
        score = min(max(score, 0.0), max_score)
        rnd = r.get('round')
        rec = {
            'round': rnd if isinstance(rnd, int) and not isinstance(rnd, bool) else len(out) + 1,
            'track': r.get('track') if r.get('track') in ('fe', 'eng', 'arch') else 'eng',
            'score': score,
            'max_score': max_score,
            'status': r['status'][:16] if isinstance(r.get('status'), str) else '',
            'updated_at': r['updated_at'][:32] if isinstance(r.get('updated_at'), str) else '',
            'summary': r['summary'][:300] if isinstance(r.get('summary'), str) else '',
        }
        if isinstance(r.get('report_path'), str) and r['report_path'].strip():
            try:
                norm_rp, _ = _resolve_safe_artifact_report(Path(ws), r['report_path'])
                rec['report_path'] = norm_rp
            except ValueError:
                pass
        dims = _clean_dimensions(r.get('dimensions'), max_score)
        if dims:
            rec['dimensions'] = dims
        counts = _clean_finding_counts(r.get('finding_counts'))
        if counts:
            rec['finding_counts'] = counts
        out.append(rec)
    return out[-REVIEW_HISTORY_LIMIT:]


class MausStudioServer:
    def __init__(self, args):
        self.browser_request = False
        self.browser_workspace = ''
        self.title = args.title
        self.store_dir = Path(args.store).expanduser().resolve() if args.store else UI_TASTE.default_store_dir()
        self.prefs_path = SPOKESPERSON._resolve_config_arg(args.prefs, _default_prefs_path)
        self.debug_events_path = self.prefs_path.with_name('debug-events.json')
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
        self.skill_dir = _resolve_skill_dir() if not _RUNTIME else None
        if _RUNTIME and getattr(args, 'host_adapter', None):
            root = Path(args.host_adapter).resolve().parents[1] / 'skills'
            self.skill_dir = next(root.glob('make-a-useful-slop*'), None)
        self.structure_cache = {}
        self._harness_probe_cache = None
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
        self.host = _load_host_adapter(args)
        self.skills_dirs = _find_host_skills_dirs(raw_pdirs, getattr(args, 'skills_dir', None), self.host.skills_dirs())
        self.mcp_configs = list(getattr(args, 'mcp_config', None) or [])
        self._current_conv_id = ''
        self.version = _resolve_version()
        self._request_lock = threading.RLock()
        self.host.attach(self)

    def plugin_logo_origins(self):
        try:
            _, plugins = _discover_host_plugins_and_mcps(
                self.plugins_dirs,
                self.mcp_configs,
                '',
                None if (self.plugins_dirs or self.mcp_configs) else self.host.discovery_roots(),
            )
        except OSError:
            return []
        origins = []
        for p in plugins:
            m = re.match(r'^(https://[^/]+)', p.get('icon_url') or '')
            if m and m.group(1) not in origins:
                origins.append(m.group(1))
        return origins[:12]

    def resolve_html_path(self):
        env_html = os.environ.get('MAUS_STUDIO_HTML', '').strip()
        if env_html:
            return Path(env_html).expanduser().resolve()
        if self.html_override is not None:
            return self.html_override
        return Path(__file__).resolve().parent / 'studio.html'

    def _structure(self, repo, *, refresh=False, auto=False):
        cached = self.structure_cache.get(repo)
        if refresh or (auto and (not cached or time.monotonic() - cached[0] > 120)):
            summary, files = _structure_result(repo, _RUNTIME or self.skill_dir)
            self.structure_cache.pop(repo, None)
            if len(self.structure_cache) >= 8:
                self.structure_cache.pop(next(iter(self.structure_cache)))
            cached = self.structure_cache[repo] = (time.monotonic(), summary, files)
        return cached[1:] if cached else (None, [])

    def _probe_harnesses_cached(self, *, refresh=False, check_version=False):
        if HARNESS_PROBE is None:
            return {'harnesses': [], 'active': []}
        cached = self._harness_probe_cache
        if not refresh and cached is not None and (time.monotonic() - cached[0] < 30.0):
            return cached[1]
        data = HARNESS_PROBE.probe_harnesses(self.prefs_path.parent, check_version=check_version)
        self._harness_probe_cache = (time.monotonic(), data)
        return data

    def build_state(self, workspace_path='', persist_explicit=False, allow_cwd_fallback=True, active_conv_id=None):
        eff_conv_id = (self._current_conv_id if active_conv_id is None else active_conv_id) or ''
        projects_doc = _read_projects(self.projects_path)
        live_session, recent_sessions = _read_active_session(self.projects_path.with_name('active-session.json'))
        focused_conv = self.host.resolve_conversation(eff_conv_id) if eff_conv_id else {}
        auto_follow = projects_doc.get('auto_follow_session', True)
        auto_followed = False
        manual_override_cid = projects_doc.get('manual_override_conv_id', '')
        same_conv_override = bool(eff_conv_id and manual_override_cid and eff_conv_id == manual_override_cid)
        fc_scratch_focused = False
        if workspace_path and isinstance(workspace_path, str) and workspace_path.strip():
            eff_ws = workspace_path.strip()
            if persist_explicit and Path(eff_ws).expanduser().is_dir():
                projects_doc = _upsert_project(self.projects_path, eff_ws)
        else:
            eff_ws = ''
            live_ws = live_session.get('workspace_path', '')
            live_ts = live_session.get('updated_at', '')
            live_cid = live_session.get('conversation_id', '')
            manual_ts = projects_doc.get('active_updated_at', '')
            fc_ws = focused_conv.get('workspace_path', '') if focused_conv else ''
            fc_in_index = bool(focused_conv.get('in_index')) if focused_conv else False
            if auto_follow and not same_conv_override and fc_ws and Path(fc_ws).expanduser().is_dir():
                eff_ws = fc_ws
                auto_followed = True
            elif auto_follow and not same_conv_override and focused_conv and fc_in_index and not focused_conv.get('has_project'):
                eff_ws = ''
                auto_followed = True
                fc_scratch_focused = True
            elif (
                auto_follow
                and ((not eff_conv_id) or (not live_cid) or (live_cid == eff_conv_id))
                and live_ws
                and Path(live_ws).expanduser().is_dir()
                and live_ts
                and (not manual_ts or live_ts > manual_ts)
            ):
                eff_ws = live_ws
                auto_followed = True
            if not eff_ws and not fc_scratch_focused:
                active_cand = projects_doc.get('active_workspace', '')
                if active_cand and Path(active_cand).expanduser().is_dir():
                    eff_ws = active_cand
                else:
                    for item in projects_doc.get('projects', []):
                        wp = item.get('workspace_path', '')
                        if wp and Path(wp).expanduser().is_dir():
                            eff_ws = wp
                            break
                if not eff_ws and live_ws and allow_cwd_fallback and (not eff_conv_id or not live_cid or live_cid == eff_conv_id):
                    eff_ws = live_ws
                if not eff_ws and allow_cwd_fallback and not self.projects_path.exists() and not eff_conv_id:
                    eff_ws = self.host.default_workspace() or _resolve_workspace_path('')

        try:
            taste_profile = UI_TASTE.load_profile(self.store_dir)
        except (OSError, json.JSONDecodeError):
            taste_profile = UI_TASTE.empty_profile()
        host_tokens, host_plugins = _discover_host_plugins_and_mcps(
            self.plugins_dirs,
            self.mcp_configs,
            eff_ws,
            None if (self.plugins_dirs or self.mcp_configs) else self.host.discovery_roots(),
        )
        plugins_by_id = {p['id']: p for p in host_plugins}
        design_tools = _load_design_tools_catalog(
            self.builtin_dir,
            eff_ws,
            host_tokens,
            plugins_by_id,
            skills_dirs=self.skills_dirs,
        )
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
        registered_ws = {p.get('workspace_path') for p in projects_doc.get('projects', [])}
        effective_live_session = live_session
        focused_payload = {}
        if focused_conv:
            fc_path = focused_conv.get('workspace_path', '')
            focused_payload = {
                **focused_conv,
                'is_registered': bool(fc_path and fc_path in registered_ws),
            }
            if focused_conv.get('has_project') and fc_path:
                effective_live_session = {
                    'workspace_path': fc_path,
                    'name': focused_conv.get('project_name') or Path(fc_path).name or fc_path,
                    'title': focused_conv.get('title', ''),
                    'conversation_id': focused_conv.get('conversation_id', ''),
                    'project_id': focused_conv.get('project_id', ''),
                    'updated_at': '',
                    'source': 'host_meta',
                }
            elif focused_conv.get('in_index'):
                effective_live_session = {}
        project_state = _read_project_state(eff_ws)
        canvas_summary = _canvas_summary([], {})
        if project_state.get('loaded') and project_state.get('workspace_path'):
            ws_path = Path(project_state['workspace_path'])
            drafts, anns = _read_canvas(ws_path)
            canvas_summary = _canvas_summary(drafts, anns)
            project_state['verify_summary'] = _read_verify_summary(ws_path)
            project_state['review_history'] = _read_review_history(ws_path)
            project_state['requested_tier'] = _read_requested_tier(ws_path)
            project_state['active_plans'] = _read_active_plans(ws_path)
            project_state['rollback_metrics'] = _read_rollback_metrics(ws_path)
            project_state['impossible_tasks'] = _read_impossible_tasks(ws_path)
            has_prompts = PROMPT_AUDIT.has_prompt_files(ws_path)
            prompt_sub = 'prompt' in project_state.get('modules', [])
            project_state['has_prompt_files'] = has_prompts
            project_state['prompt_audit_enabled'] = bool(prompt_sub and has_prompts)
            if 'structure' in project_state['modules']:
                auto = 'structure' not in project_state.get('manual', [])
                project_state['structure'] = self._structure(ws_path, auto=auto)[0]
        else:
            project_state['verify_summary'] = dict(VERIFY_UNKNOWN)
            project_state['review_history'] = []
            project_state['requested_tier'] = None
            project_state['active_plans'] = []
            project_state['rollback_metrics'] = dict(_IMP_EMPTY_ROLLBACK)
            project_state['impossible_tasks'] = dict(_IMP_EMPTY_TASKS)
            project_state['has_prompt_files'] = False
            project_state['prompt_audit_enabled'] = False
        project_state['canvas_summary'] = canvas_summary
        debug_doc = MAUS_DEBUG.read_debug_log(self.debug_events_path) if MAUS_DEBUG is not None else {'events': []}
        habit_rows = habits_doc.get('habits', []) if isinstance(habits_doc, dict) else []
        candidate_rows = habits_doc.get('candidates', []) if isinstance(habits_doc, dict) else []
        summary_counts = {
            'registered_projects': len(projects_doc.get('projects', [])),
            'active_habits': len(habit_rows) if isinstance(habit_rows, list) else 0,
            'pending_habits': len(candidate_rows) if isinstance(candidate_rows, list) else 0,
            'ready_tools': sum(1 for t in list(design_tools.get('tools', []) if isinstance(design_tools, dict) else design_tools or []) + list(custom_tools.get('tools', [])) if isinstance(t, dict) and t.get('detected_via')),
            'pending_drafts': canvas_summary['counts']['review'],
            'ready_drafts': canvas_summary['counts']['ready'],
            'pending_annotations': canvas_summary['pending_annotations'],
        }
        summary_counts['pending_actions'] = summary_counts['pending_habits'] + summary_counts['ready_drafts']
        active_sessions_map = sessions.active(self.projects_path.parent)
        host_prof = self.host.profile()
        host_name = str(host_prof.get('name') or '')
        delivery_route = {
            'launch_host': host_name,
            'panel_mode': self.host.panel_mode(),
            'preferred_harness': prefs_doc.get('preferred_harness', 'auto'),
            'active_harnesses': active_sessions_map.get(eff_ws, []) if eff_ws else [],
            'direct_ready': bool(host_name not in ('', 'standalone') and (not self.browser_request or host_name == 'claude')),
        }
        payload = {
            'version': self.version,
            'title': self.title,
            'prefs': prefs_doc,
            'taste_profile': taste_profile,
            'habits': habits_doc,
            'project_habits': SPOKESPERSON.read_project_doc(eff_ws),
            'spokesperson': {
                'preference_learning': prefs_doc.get('preference_learning', 'unset'),
                'learning_mode': SPOKESPERSON.canonical_learning_mode(prefs_doc.get('preference_learning', 'unset')),
                'memory_provider': habits_doc.get('memory_provider', SPOKESPERSON.default_provider()),
                'candidates': habits_doc.get('candidates', []),
                'detected_memory_tools': _collect_detected_memory_tools(custom_tools, host_plugins),
                'project_prefs_path': str(proj_prefs_file) if proj_prefs_file else '',
            },
            'custom_tools': custom_tools,
            'design_libraries': _read_design_libraries(self.design_libraries_path),
            'config_dir': str(self.prefs_path.parent),
            'tools_registry_dir': str(self.tools_registry_dir),
            'skill_dir': str(self.skill_dir) if self.skill_dir else '',
            'shortcut_prefix': self.shortcut_prefix,
            'quick_chat_backend': self.host.quick_chat_backend(),
            'host': host_prof,
            'delivery_route': delivery_route,
            'design_tools': design_tools,
            'host_plugins': host_plugins,
            'packs': _collect_packs(self.store_dir, self.builtin_dir),
            'saved_projects': _enrich_saved_projects(projects_doc.get('projects', []), active_sessions_map),
            'focused_conversation': focused_payload,
            'live_session': (
                {
                    **effective_live_session,
                    'is_registered': effective_live_session['workspace_path'] in registered_ws,
                }
                if effective_live_session
                else {}
            ),
            'recent_sessions': [
                {
                    **rs,
                    'is_registered': rs['workspace_path'] in registered_ws,
                }
                for rs in recent_sessions
            ],
            'active_workspace': projects_doc.get('active_workspace', ''),
            'auto_follow_session': bool(auto_follow),
            'auto_followed': bool(auto_followed),
            'project': project_state,
            'task_routing': {
                'config': HARNESS_PROBE.read_routing(self.prefs_path.parent, eff_ws) if HARNESS_PROBE is not None else {'enabled': False, 'slots': {}},
                'detected': self._probe_harnesses_cached(),
                'slots_meta': list(HARNESS_PROBE.TASK_SLOTS_META) if HARNESS_PROBE is not None else [],
            },
            'debug_log': {
                'enabled': bool(prefs_doc.get('dev_debug')),
                'open_count': len(debug_doc['events']),
                'entries': debug_doc['events'],
            },
            'summary_counts': summary_counts,
            'capabilities': {'inject_message': False},
        }
        payload['state_rev'] = hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        ).hexdigest()[:16]
        return payload

    def tool_definitions(self):
        defs = self._core_tool_definitions()
        names = {d['name'] for d in defs}
        for extra in self.host.extra_tools():
            if isinstance(extra, dict) and isinstance(extra.get('name'), str) and extra['name'] not in names:
                defs.append(extra)
                names.add(extra['name'])
        return defs

    def _core_tool_definitions(self):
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
                '_meta': (
                    {'ui': {'resourceUri': 'ui://maus/studio.html'}, **self.host.tool_ui_meta(self.title)}
                    if self.host.panel_mode() != 'external' else {}
                ),
            },
            {
                'name': 'app_get_state',
                'description': 'Load current MAUS taste profile, packs, user preferences, and optional project state.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'state_rev': {'type': 'string'},
                    },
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
                        'studio_skin': {'type': 'string', 'enum': ['mineral', 'atelier', 'kinetic', 'editorial', 'workbench']},
                        'extraction_mode': {'type': 'string', 'enum': ['board_first', 'maus_light']},
                        'companion_skill_mode': {'type': 'string', 'enum': ['maus_only', 'collaborate']},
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
                'description': 'Save user prefs.json (report tier, question depth, language, and intent translation).',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'report': {'type': 'string', 'enum': ['plain', 'balanced', 'technical']},
                        'ask': {'type': 'string', 'enum': ['brief', 'thorough']},
                        'ambition': {'type': 'string', 'enum': ['base', 'boost', 'wild']},
                        'preferred_harness': {'type': 'string', 'enum': ['auto', 'claude', 'codex', 'antigravity']},
                        'branch_policy': {'type': 'string', 'enum': ['off', 'major', 'always']},
                        'auto_commit_non_main': {'type': 'boolean'},
                        'dev_debug': {'type': 'boolean'},
                        'lang': {'type': 'string'},
                        'reframe': {
                            'type': 'object',
                            'properties': {
                                'on': {'type': 'boolean'},
                                'when': {'type': 'string', 'enum': ['asked', 'repeat', 'vague', 'always']},
                                'depth': {'type': 'string', 'enum': ['term', 'why', 'near']},
                                'show': {'type': 'string', 'enum': ['tail', 'confirm']},
                            },
                            'additionalProperties': False,
                        },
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
                'name': 'app_request_project_tier',
                'description': 'Apply a preset or queue installation, removal or sealing in requested-tier.json.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'expected_conversation_id': {'type': 'string'},
                        'tier': {'type': 'string', 'enum': list(TIER_PRESETS)},
                        'cancel': {'type': 'boolean'},
                    },
                    'required': ['tier'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_get_structure',
                'description': 'Read cached file paths and sizes for the structure page without running analysis.',
                'inputSchema': {'type': 'object', 'properties': {'workspace_path': {'type': 'string'}},
                                'required': ['workspace_path'], 'additionalProperties': False},
                '_meta': app_only,
            },
            {
                'name': 'app_run_structure',
                'description': 'Refresh the subscribed structure check for this project.',
                'inputSchema': {'type': 'object', 'properties': {'workspace_path': {'type': 'string'}},
                                'required': ['workspace_path'], 'additionalProperties': False},
                '_meta': app_only,
            },
            {
                'name': 'app_run_prompt_audit',
                'description': 'Run static axiomatic structure and transitive-token audit on prompt/skill files.',
                'inputSchema': {'type': 'object', 'properties': {'workspace_path': {'type': 'string'}},
                                'required': ['workspace_path'], 'additionalProperties': False},
                '_meta': app_only,
            },
            {
                'name': 'app_probe_harnesses',
                'description': 'Probe locally installed coding CLIs and active sessions for task-typed routing.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'draft': {'type': 'boolean'},
                    },
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_save_task_routing',
                'description': 'Save zero-secret task-typed multi-harness routing table.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'enabled': {'type': 'boolean'},
                        'slots': {'type': 'object'},
                        'workspace_path': {'type': 'string'},
                        'scope': {'type': 'string', 'enum': ['global', 'project']},
                    },
                    'required': ['enabled', 'slots'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_toggle_project_module',
                'description': 'Toggle a safe module on an unsealed project profile.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'module': {'type': 'string', 'enum': list(SUPPORTED_TOOLS)},
                        'mode': {'type': 'string', 'enum': ['auto', 'manual']},
                        'enabled': {'type': 'boolean'},
                        'expected_conversation_id': {'type': 'string'},
                    },
                    'required': ['workspace_path', 'module', 'enabled'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_sync_gitignore',
                'description': 'Sync the managed # MAUS-START..# MAUS-END section in the project .gitignore.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'ignore_artifacts': {'type': 'boolean'},
                        'ignore_preferences': {'type': 'boolean'},
                        'ignore_deferred': {'type': 'boolean'},
                        'custom_entries': {'type': 'array', 'items': {'type': 'string'}},
                    },
                    'required': ['workspace_path', 'ignore_artifacts', 'ignore_preferences', 'ignore_deferred'],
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
                        'expected_conversation_id': {'type': 'string'},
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
                        'expected_conversation_id': {'type': 'string'},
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
                        'preference_learning': {
                            'type': 'string',
                            'enum': ['unset', 'off', 'ask', 'silent_promote', 'silent_wait', 'enabled', 'declined'],
                        },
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
            {
                'name': 'save_style_pack',
                'title': 'Save Personal Style Pack',
                'description': 'Validate and save a complete personal UI style dossier (manifest fields, DESIGN.md, theme.css with light + dark --ui-* tokens, self-contained specimen.html without external <link>, and art_svg: a square abstract cover drawn only from the style\'s own palette and signature shapes) directly into MAUS Studio personal packs. Works standalone without a project workspace or shell commands. When reproducing a reference case, default name to "<Case Name> Reproducted" unless the user specifies a name.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'id': {'type': 'string', 'maxLength': 40},
                        'name': {'type': 'string', 'maxLength': 80},
                        'mode': {'type': 'string', 'enum': ['standard', 'creative']},
                        'archetype': {'type': 'string', 'maxLength': 60},
                        'summary': {'type': 'string', 'maxLength': 300},
                        'voice': {'type': 'string', 'maxLength': 200},
                        'source_ref': {'type': 'string', 'maxLength': 400},
                        'category': {'type': 'array', 'items': {'type': 'string'}},
                        'surface': {'type': 'array', 'items': {'type': 'string'}},
                        'vibe': {'type': 'array', 'items': {'type': 'string'}},
                        'not_for': {'type': 'array', 'items': {'type': 'string'}},
                        'design_library_ref': {
                            'type': 'object',
                            'properties': {
                                'tool_id': {'type': 'string', 'maxLength': 40},
                                'tool_name': {'type': 'string', 'maxLength': 80},
                                'location': {'type': 'string', 'maxLength': 400},
                                'node_id': {'type': 'string', 'maxLength': 80},
                                'visibility': {'type': 'string', 'enum': ['private', 'workspace', 'public']},
                            },
                            'additionalProperties': False,
                        },
                        'link_to_libraries': {'type': 'boolean'},
                        'design_md': {'type': 'string'},
                        'theme_css': {'type': 'string'},
                        'specimen_html': {'type': 'string'},
                        'art_svg': {'type': 'string', 'maxLength': 40000, 'description': 'Square cover art (<svg viewBox="0 0 400 400">): abstract composition in the style\'s palette; no text, images, links or scripts; keep the top-left and bottom-left corners quiet for the gallery tag and name.'},
                        'art_dark_svg': {'type': 'string', 'maxLength': 40000, 'description': 'Optional dark-theme variant of art_svg.'},
                        'color_rationale': {'type': 'string', 'maxLength': 300},
                        'anti_slop': {'type': 'array', 'items': {'type': 'string'}},
                    },
                    'required': ['id', 'name', 'design_md', 'theme_css', 'specimen_html'],
                    'additionalProperties': False,
                },
            },
            {
                'name': 'app_rename_personal_pack',
                'description': 'Rename a saved personal style pack display name in MAUS Studio.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'pack_id': {'type': 'string'},
                        'name': {'type': 'string', 'maxLength': 80},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['pack_id', 'name'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_set_auto_follow',
                'description': 'Toggle automatic switching to the latest active conversation workspace when opening or focusing MAUS Studio.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'enabled': {'type': 'boolean'},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['enabled'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_resolve_habit_candidate',
                'description': 'Accept or dismiss an observed engineering habit candidate from MAUS Studio.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'action': {'type': 'string', 'enum': ['accept', 'dismiss']},
                        'candidate_id': {'type': 'string', 'maxLength': 40},
                        'scope': {'type': 'string', 'enum': ['global', 'project']},
                        'workspace_path': {'type': 'string'},
                        'rule': {'type': 'string', 'maxLength': 240},
                        'tags': {'type': 'array', 'items': {'type': 'string'}},
                        'scale': {'type': 'string', 'enum': ['any', 'light', 'standard', 'strict']},
                    },
                    'required': ['action', 'candidate_id'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_export_maus_profile',
                'description': 'Export portable MAUS personal profile bundle (prefs, habits, candidates, taste profile, personal packs, design libraries, custom tools). save=true also writes it to the user Downloads folder and returns saved_path.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {'workspace_path': {'type': 'string'}, 'save': {'type': 'boolean'}},
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_reveal_profile_backup',
                'description': 'Show a MAUS profile backup written by app_export_maus_profile in the system file manager.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {'path': {'type': 'string'}},
                    'required': ['path'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_import_maus_profile',
                'description': 'Validate, preview (dry_run), or import a portable MAUS personal profile bundle.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'bundle_json': {'type': 'string'},
                        'mode': {'type': 'string', 'enum': ['merge', 'overwrite']},
                        'dry_run': {'type': 'boolean'},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['bundle_json'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'record_engineering_habit',
                'description': (
                    'Record, silently observe (counting toward 3-hit auto-promotion), or remove a personal or project '
                    'engineering habit for MAUS. Use action="remember" only after explicit user request/confirmation; '
                    'use action="observe" when learning mode is silent_promote or silent_wait.'
                ),
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'action': {'type': 'string', 'enum': ['remember', 'observe', 'forget']},
                        'scope': {'type': 'string', 'enum': ['global', 'project']},
                        'workspace_path': {'type': 'string'},
                        'id': {'type': 'string', 'maxLength': 40},
                        'candidate_id': {'type': 'string', 'maxLength': 40},
                        'rule': {'type': 'string', 'maxLength': 240},
                        'trigger': {'type': 'string', 'enum': ['report', 'ui', 'code', 'scope']},
                        'tags': {'type': 'array', 'items': {'type': 'string'}},
                        'scale': {'type': 'string', 'enum': ['any', 'light', 'standard', 'strict']},
                        'evidence': {'type': 'string', 'maxLength': 120},
                        'user_phrase_hint': {'type': 'string', 'maxLength': 160},
                    },
                    'required': ['action'],
                    'additionalProperties': False,
                },
            },
            {
                'name': 'set_learning_mode',
                'description': 'Save user choice for MAUS habit learning mode: off, ask, silent_promote (3-hit auto-promote), or silent_wait.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'mode': {'type': 'string', 'enum': ['off', 'ask', 'silent_promote', 'silent_wait']},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['mode'],
                    'additionalProperties': False,
                },
            },
            {
                'name': 'record_maus_debug',
                'description': 'Log a verified MAUS hook/tool defect into local debug-events.json when dev_debug is enabled. Never record secrets.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'category': {'type': 'string', 'enum': list(MAUS_DEBUG.CATEGORIES) if MAUS_DEBUG is not None else ['other']},
                        'tool_or_hook': {'type': 'string', 'maxLength': 80},
                        'summary': {'type': 'string', 'maxLength': 200},
                        'evidence': {'type': 'string', 'maxLength': 1200},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['category', 'tool_or_hook', 'summary', 'evidence'],
                    'additionalProperties': False,
                },
            },
            {
                'name': 'app_build_debug_issue',
                'description': 'Build a deterministically sanitized GitHub issue payload and URL for one recorded debug entry.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'entry_id': {'type': 'string'},
                        'workspace_path': {'type': 'string'},
                    },
                    'required': ['entry_id'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_clear_debug_events',
                'description': 'Remove one debug event by entry_id or clear all recorded dev-debug events.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'entry_id': {'type': 'string'},
                        'workspace_path': {'type': 'string'},
                    },
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'push_canvas_draft',
                'description': 'Push newly generated UI drafts (HTML prototypes or screenshots inside the workspace) onto the MAUS Studio canvas for the user to review and annotate. Re-pushing an existing draft id replaces its file and returns it to review.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'batch_title': {'type': 'string'},
                        'drafts': {
                            'type': 'array',
                            'items': {
                                'type': 'object',
                                'properties': {
                                    'id': {'type': 'string'},
                                    'title': {'type': 'string'},
                                    'page': {'type': 'string'},
                                    'kind': {'type': 'string', 'enum': ['html', 'image']},
                                    'path': {'type': 'string', 'description': 'File inside the workspace (relative or absolute).'},
                                    'viewport': {'type': 'string', 'description': 'WIDTHxHEIGHT, e.g. 1440x900 or 390x844.'},
                                    'tags': {'type': 'array', 'items': {'type': 'string'}},
                                    'draw_id': {'type': 'string'},
                                    'slot': {'type': 'integer'},
                                    'concept': {'type': 'boolean'},
                                },
                                'required': ['id', 'path'],
                            },
                        },
                    },
                    'required': ['workspace_path', 'drafts'],
                    'additionalProperties': False,
                },
            },
            {
                'name': 'record_review_score',
                'description': 'After an independent review that ends with a score (e.g. the visual review "STATUS: ... (score X/10)"), append that round to .maus/review-history.json so the MAUS Studio overview can chart it. Record the reviewer\'s real score only; never estimate one.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'track': {'type': 'string', 'enum': ['fe', 'eng', 'arch'], 'description': 'fe = visual/frontend review, eng = engineering review, arch = structure review.'},
                        'score': {'type': 'number'},
                        'max_score': {'type': 'number', 'description': 'Defaults to 10.'},
                        'status': {'type': 'string', 'description': 'Reviewer verdict word, e.g. SHIPPABLE, UNSHIPPABLE, PASS, BLOCK.'},
                        'summary': {'type': 'string', 'description': 'One sentence: the most important finding.'},
                        'report_path': {'type': 'string', 'description': 'Optional repo-relative artifacts/*.md report path.'},
                        'dimensions': {'type': 'array', 'items': {'type': 'object'}},
                        'finding_counts': {'type': 'object'},
                    },
                    'required': ['workspace_path', 'track', 'score'],
                    'additionalProperties': False,
                },
            },
            {
                'name': 'app_get_review_report',
                'description': 'Read full Markdown review report stored under artifacts/ on demand.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'report_path': {'type': 'string'},
                    },
                    'required': ['workspace_path', 'report_path'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_get_canvas_state',
                'description': 'Read canvas drafts and annotations for a project.',
                'inputSchema': {'type': 'object', 'properties': {'workspace_path': {'type': 'string'}}, 'required': ['workspace_path'], 'additionalProperties': False},
                '_meta': app_only,
            },
            {
                'name': 'app_save_canvas_annotations',
                'description': 'Replace the unsent annotations of one draft (percent coordinates 0-100).',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'expected_conversation_id': {'type': 'string'},
                        'draft_id': {'type': 'string'},
                        'viewport': {'type': 'string'},
                        'annotations': {'type': 'array', 'items': {'type': 'object'}},
                    },
                    'required': ['workspace_path', 'draft_id', 'annotations'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_set_draft_status',
                'description': 'Move drafts between review / ready / sent / archived. For sent, call first with dry_run=true to get the approval message, deliver it, then call again without dry_run.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'expected_conversation_id': {'type': 'string'},
                        'draft_ids': {'type': 'array', 'items': {'type': 'string'}},
                        'status': {'type': 'string', 'enum': list(DRAFT_STATUSES)},
                        'dry_run': {'type': 'boolean'},
                    },
                    'required': ['workspace_path', 'draft_ids', 'status'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_read_draft_preview',
                'description': 'Read one draft preview for display: HTML text or an image data URL (max 2 MiB).',
                'inputSchema': {
                    'type': 'object',
                    'properties': {'workspace_path': {'type': 'string'}, 'draft_id': {'type': 'string'}},
                    'required': ['workspace_path', 'draft_id'],
                    'additionalProperties': False,
                },
                '_meta': app_only,
            },
            {
                'name': 'app_list_pending_annotations',
                'description': 'List unsent annotations across all drafts under review (the annotation basket).',
                'inputSchema': {'type': 'object', 'properties': {'workspace_path': {'type': 'string'}}, 'required': ['workspace_path'], 'additionalProperties': False},
                '_meta': app_only,
            },
            {
                'name': 'app_send_annotations',
                'description': 'Two steps. Step 1 (default): pack unsent annotations (optionally only some drafts) into one message grouped by page and return it with annotation_ids; nothing is marked. Step 2: after the message reached the conversation, call again with mark_sent=true and those annotation_ids to mark exactly them sent.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'workspace_path': {'type': 'string'},
                        'expected_conversation_id': {'type': 'string'},
                        'draft_ids': {'type': 'array', 'items': {'type': 'string'}},
                        'mark_sent': {'type': 'boolean'},
                        'annotation_ids': {'type': 'object', 'description': 'Step 2 only: {draft_id: [annotation_id, ...]} exactly as returned by step 1.'},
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

    def _check_expected_conversation(self, args, active_conv_id):
        if 'expected_conversation_id' not in args:
            return None
        expected = args.get('expected_conversation_id')
        if expected is not None and not isinstance(expected, str):
            return self._err('expected_conversation_id 必须是字符串。')
        expected_cid = (expected or '').strip()
        if expected_cid and active_conv_id and expected_cid != active_conv_id:
            return self._err(
                '检测到当前对话已切换，已阻止旧面板对上一个项目的修改，请确认面板切到目标项目后再操作。',
                extra={
                    'stale_conversation': True,
                    'active_conversation_id': active_conv_id,
                    'expected_conversation_id': expected_cid,
                },
            )
        return None

    def call_tool(self, name, args, active_conv_id=''):
        prev_conv_id = self._current_conv_id
        self._current_conv_id = active_conv_id if isinstance(active_conv_id, str) else ''
        try:
            return self._call_tool_inner(name, args)
        finally:
            self._current_conv_id = prev_conv_id

    def _call_tool_inner(self, name, args):
        args = args if isinstance(args, dict) else {}
        ws = args.get('workspace_path', '')
        if not isinstance(ws, str):
            ws = ''

        if name == 'open_maus_studio':
            state = self.build_state(ws, persist_explicit=bool(ws))
            n_packs = len(state['packs'])
            self.browser_workspace = state['project'].get('workspace_path', '')
            hint = '' if self.browser_request else self.host.open_hint()
            return self._ok(
                f"已打开 {self.title}（已加载 {n_packs} 套风格包，汇报档位为 {state['prefs']['report']}）。" + (hint or ''),
                state,
            )

        if name == 'app_get_state':
            req_rev = args.get('state_rev')
            state = self.build_state(ws, persist_explicit=bool(ws))
            if isinstance(req_rev, str) and req_rev and state.get('state_rev') == req_rev:
                return self._ok('状态未变化。', {'ok': True, 'unchanged': True, 'state_rev': req_rev})
            return self._ok('已刷新状态。', {'ok': True, 'state': state})

        if name in CANVAS_TOOL_NAMES:
            return self._call_canvas_tool(name, args, ws)

        if name == 'app_save_taste_profile':
            try:
                profile = UI_TASTE.load_profile(self.store_dir)
            except (OSError, json.JSONDecodeError):
                profile = UI_TASTE.empty_profile()
            mode = args.get('default_mode', profile['default_mode'])
            whitespace = args.get('whitespace_pref', profile['whitespace_pref'])
            skin = args.get('studio_skin', profile.get('studio_skin', 'mineral'))
            ext_mode = args.get('extraction_mode', profile.get('extraction_mode', 'board_first'))
            comp_mode = args.get('companion_skill_mode', profile.get('companion_skill_mode', 'maus_only'))
            if (
                mode not in ('standard', 'creative')
                or whitespace not in ('airy', 'balanced', 'dense')
                or skin not in UI_TASTE.STUDIO_SKINS
                or ext_mode not in UI_TASTE.EXTRACTION_MODES
                or comp_mode not in UI_TASTE.COMPANION_SKILL_MODES
            ):
                return self._err('无效的默认模式、留白偏好、工作室主题、模板提取方式或伴随技能协同选项。')
            voice = args.get('copy_voice', profile.get('copy_voice', ''))
            if not isinstance(voice, str):
                return self._err('文案语气必须是字符串。')
            profile['default_mode'] = mode
            profile['whitespace_pref'] = whitespace
            profile['studio_skin'] = skin
            profile['extraction_mode'] = ext_mode
            profile['companion_skill_mode'] = comp_mode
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
            raw_spec = bundle_obj.get('specimen_html', '')
            theme_css = bundle_obj.get('theme_css', '')
            spec_html = ''
            if raw_spec:
                cleaned_spec = _strip_local_stylesheet_links(raw_spec)
                if not UI_TASTE.validate_specimen_html(cleaned_spec):
                    spec_html = _inline_theme_css_into_specimen(cleaned_spec, theme_css)
            return self._ok(
                f'已加载 {pack_id} 档案详情。',
                {
                    'ok': True,
                    'pack_id': pack_id,
                    'design_md': bundle_obj.get('design_md', ''),
                    'specimen_html': spec_html,
                    'theme_css': theme_css,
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

        if name in ('app_run_structure', 'app_get_structure'):
            if not ws or 'structure' not in _read_project_state(ws)['modules']:
                return self._err('请先订阅模块边界检查。')
            repo = Path(ws).expanduser().resolve()
            if name == 'app_get_structure':
                summary, files = self._structure(repo)
                return self._ok('已读取结构快照', {'ok': True, 'summary': summary, 'files': files})
            self._structure(repo, refresh=True)
            return self._ok('结构检查已更新', {'ok': True, 'state': self.build_state(str(repo))})

        if name == 'app_run_prompt_audit':
            if not ws or not Path(ws).expanduser().is_dir():
                return self._err('请先选择有效的项目目录。')
            repo = Path(ws).expanduser().resolve()
            proj_st = _read_project_state(str(repo))
            if 'prompt' not in proj_st.get('modules', []) or not PROMPT_AUDIT.has_prompt_files(repo):
                return self._err('当前项目未订阅提示词检查（prompt）或不含可审计的提示词资产。')
            audit = PROMPT_AUDIT.analyze_repo(repo)
            md = PROMPT_AUDIT.format_markdown(audit)
            return self._ok('提示词工程公理审计（Beta）已完成。', {'ok': True, 'beta': True, 'audit': audit, 'markdown': md})

        if name in ('app_toggle_project_module', 'app_request_project_tier'):
            stale_err = self._check_expected_conversation(args, self._current_conv_id)
            if stale_err is not None:
                return stale_err
            if not ws or not Path(ws).expanduser().is_dir():
                return self._err('请先选择有效的项目目录。')
            repo = Path(ws).expanduser().resolve()
            cfg, _ = _resolve_project_config_dir(repo)
            profile, request = cfg / 'profile', cfg / REQUESTED_TIER_FILE
            if cfg.is_symlink() or profile.is_symlink() or request.is_symlink():
                return self._err('项目配置路径是符号链接，拒绝写入。')
            current = _read_project_state(str(repo))
            if current['sealed']:
                msg = (
                    '该项目 Git 历史曾密封但工作区封条缺失（删文件不会解封），请先在对话中处理或重新封存。'
                    if current.get('seal_missing')
                    else '该项目已密封，请在对话中调整。'
                )
                return self._err(msg, extra={'sealed': True, 'seal_missing': bool(current.get('seal_missing'))})
            if current['profile_exists'] and not current['editable']:
                return self._err('无法识别当前项目配置。')
            cur = current['preset'] or 'light'
            notes = []
            if name == 'app_toggle_project_module':
                module, enabled, mode = args.get('module'), args.get('enabled'), args.get('mode')
                if module not in SUPPORTED_TOOLS or not isinstance(enabled, bool) or mode not in (None, 'auto', 'manual'):
                    return self._err('不支持的模块或触发方式。')
                base = _read_requested_tier(repo) or current
                mods, manual, notes = _change_subscription(base['modules'], base.get('manual', []), module, enabled, mode)
                tier = _matching_tier(mods, manual)
            else:
                tier = args.get('tier')
                if tier not in TIER_PRESETS:
                    return self._err('无法识别档位。')
                mods, manual = PRESET_MODULES.get(tier, current['modules']), []
                if tier == 'custom':
                    manual = current.get('manual', [])
            # Only install, removal and sealing need an assistant. Keep the entire pending selection.
            unchanged = (tier == cur and sorted(mods) == sorted(current['modules'])
                         and sorted(manual) == sorted(current.get('manual', [])))
            cancel = name == 'app_request_project_tier' and args.get('cancel') is True
            if unchanged or cancel or (tier == 'custom' and not mods):
                request.unlink(missing_ok=True)
            elif cur == 'light' or tier in ('heavy', 'light'):
                cfg.mkdir(parents=True, exist_ok=True)
                doc = {'schema': 'maus-requested-tier-1', 'tier': tier, 'from': cur, 'modules': mods, 'manual': manual,
                       'requested_at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}
                _atomic_write_text(request, json.dumps(doc, ensure_ascii=False, indent=2) + '\n')
            else:
                text = f'preset={tier}\n'
                if tier == 'custom':
                    text += 'modules=' + ','.join(mods) + '\n'
                    if manual:
                        text += 'manual=' + ','.join(manual) + '\n'
                _atomic_write_text(profile, text)
                request.unlink(missing_ok=True)
            return self._ok('已更新检查设置。', {'ok': True, 'notes': notes, 'state': self.build_state(str(repo))})

        if name == 'record_review_score':
            track = args.get('track')
            score = args.get('score')
            max_score = args.get('max_score', 10)
            if track not in ('fe', 'eng', 'arch'):
                return self._err('track 只能是 fe、eng 或 arch。')
            if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (score, max_score)) \
                    or max_score <= 0 or not 0 <= score <= max_score:
                return self._err('score 必须是 0 到 max_score 之间的数字。')
            if not ws:
                return self._err('请提供项目路径 workspace_path。')
            repo = Path(ws).expanduser().resolve()
            if not repo.is_dir():
                return self._err('工作区路径不存在。')
            norm_report = ''
            if args.get('report_path'):
                try:
                    norm_report, _ = _resolve_safe_artifact_report(repo, args.get('report_path'))
                except ValueError as exc:
                    return self._err(str(exc))
            dims = _clean_dimensions(args.get('dimensions'), float(max_score))
            counts = _clean_finding_counts(args.get('finding_counts'))
            cfg_dir, _legacy = _resolve_project_config_dir(repo)
            path = cfg_dir / 'review-history.json'
            if cfg_dir.is_symlink() or path.is_symlink():
                return self._err('评审记录路径是符号链接，拒绝写入。')
            rounds = []
            if path.is_file():
                try:
                    doc = json.loads(path.read_text(encoding='utf-8'))
                    rows = doc.get('rounds', []) if isinstance(doc, dict) else doc
                    rounds = [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
                except (OSError, ValueError):
                    rounds = []
            last = max([r['round'] for r in rounds if isinstance(r.get('round'), int) and not isinstance(r.get('round'), bool)] or [0])
            entry = {
                'round': last + 1,
                'track': track,
                'score': round(float(score), 2),
                'max_score': float(max_score),
                'status': str(args.get('status') or '')[:16],
                'summary': re.sub(r'\s+', ' ', str(args.get('summary') or '')).strip()[:300],
                'updated_at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
            }
            if norm_report:
                entry['report_path'] = norm_report
            if dims:
                entry['dimensions'] = dims
            if counts:
                entry['finding_counts'] = counts
            rounds.append(entry)
            cfg_dir.mkdir(parents=True, exist_ok=True)
            _atomic_write_text(path, json.dumps({'schema': 'maus-review-history-1', 'rounds': rounds[-50:]}, ensure_ascii=False, indent=2) + '\n')
            return self._ok(f'已记下第 {last + 1} 轮评审分数，MAUS Studio 总览会显示。', {'ok': True, 'round': last + 1})

        if name == 'app_get_review_report':
            if not ws:
                return self._err('请提供项目路径 workspace_path。')
            repo = Path(ws).expanduser().resolve()
            if not repo.is_dir():
                return self._err('工作区路径不存在。')
            try:
                norm_rp, target = _resolve_safe_artifact_report(repo, args.get('report_path'))
            except ValueError as exc:
                return self._err(str(exc))
            if not target.is_file():
                return self._err(f'找不到评审报告文件：{norm_rp}')
            try:
                with target.open('rb') as fh:
                    raw_bytes = fh.read(REVIEW_REPORT_MAX_BYTES + 1)
            except OSError as exc:
                return self._err(f'读取评审报告失败：{exc.strerror or exc}')
            truncated = len(raw_bytes) > REVIEW_REPORT_MAX_BYTES
            text = raw_bytes[:REVIEW_REPORT_MAX_BYTES].decode('utf-8', errors='replace')
            return self._ok('已加载评审报告。', {'ok': True, 'report_path': norm_rp, 'content': text, 'truncated': truncated})

        if name in ('record_maus_debug', 'app_build_debug_issue', 'app_clear_debug_events') and MAUS_DEBUG is None:
            return self._err('dev_debug 模块已在 v1.0 精简移除。')

        if name in ('app_probe_harnesses', 'app_save_task_routing') and HARNESS_PROBE is None:
            return self._err('task_routing 模块已在 v1.0 精简移除。')

        if name == 'record_maus_debug':
            prefs_now = _read_prefs(self.prefs_path)
            if prefs_now.get('dev_debug') is not True:
                return self._err('dev_debug 未开启，已跳过记录。')
            host_name = str(self.host.profile().get('name') or '')
            try:
                _doc, entry = MAUS_DEBUG.record_debug_event(
                    self.debug_events_path,
                    category=args.get('category', 'other'),
                    tool_or_hook=args.get('tool_or_hook', 'maus'),
                    summary=args.get('summary', ''),
                    evidence=args.get('evidence', ''),
                    workspace_path=ws,
                    maus_version=self.version,
                    harness=host_name,
                )
            except ValueError as exc:
                return self._err(str(exc))
            return self._ok('已记录本地 MAUS 诊断事件。', {'ok': True, 'entry': entry})

        if name == 'app_build_debug_issue':
            entry_id = str(args.get('entry_id') or '').strip()
            if not entry_id:
                return self._err('请提供 entry_id。')
            doc = MAUS_DEBUG.read_debug_log(self.debug_events_path)
            hit = next((e for e in doc['events'] if e.get('id') == entry_id), None)
            if not hit:
                return self._err(f'找不到诊断记录：{entry_id}')
            issue = MAUS_DEBUG.build_github_issue(hit, maus_version=self.version, workspace_path=ws)
            return self._ok('已生成脱敏 Issue 内容。', {'ok': True, 'entry_id': entry_id, **issue})

        if name == 'app_clear_debug_events':
            entry_id = str(args.get('entry_id') or '').strip()
            try:
                MAUS_DEBUG.clear_debug_events(self.debug_events_path, entry_id)
            except ValueError as exc:
                return self._err(str(exc))
            return self._ok('已清理诊断记录。', {'ok': True, 'state': self.build_state(ws)})

        if name == 'app_probe_harnesses':
            detected = self._probe_harnesses_cached(refresh=True, check_version=True)
            suggested = HARNESS_PROBE.draft_initial_routing(detected) if args.get('draft') else None
            return self._ok(
                '已完成本机工具探测。',
                {'ok': True, 'detected': detected, 'suggested': suggested, 'state': self.build_state(ws)},
            )

        if name == 'app_save_task_routing':
            scope = str(args.get('scope') or 'global').strip()
            target_ws = ws if scope == 'project' else ''
            if scope == 'project' and (not target_ws or not Path(target_ws).expanduser().is_dir()):
                return self._err('保存项目级路由覆写时请先选择有效的项目目录。')
            raw_doc = {'enabled': args.get('enabled'), 'slots': args.get('slots')}
            saved, err = HARNESS_PROBE.save_routing(raw_doc, self.prefs_path.parent, target_ws)
            if err:
                return self._err(err)
            return self._ok('已保存任务分工路由表。', {'ok': True, 'routing': saved, 'state': self.build_state(ws)})

        if name == 'app_sync_gitignore':
            if not ws:
                return self._err('请先填写项目工作区路径。')
            repo = Path(ws).expanduser().resolve()
            if not repo.is_dir():
                return self._err('工作区路径不存在。')
            ignore_artifacts = args.get('ignore_artifacts')
            ignore_preferences = args.get('ignore_preferences')
            ignore_deferred = args.get('ignore_deferred')
            if not all(isinstance(v, bool) for v in (ignore_artifacts, ignore_preferences, ignore_deferred)):
                return self._err('忽略配置参数必须为布尔值。')
            try:
                _write_maus_gitignore(
                    repo,
                    ignore_artifacts,
                    ignore_preferences,
                    ignore_deferred,
                    args.get('custom_entries', []),
                )
            except (TypeError, ValueError, OSError) as exc:
                return self._err(str(exc))
            return self._ok(
                '已同步 .gitignore 中的 MAUS 忽略规则。',
                {'ok': True, 'state': self.build_state(str(repo))},
            )

        if name == 'app_select_project':
            if not ws:
                return self._err('请填写项目文件夹完整路径。')
            repo = Path(ws).expanduser().resolve()
            if not repo.is_dir():
                return self._err('工作区路径不存在，请检查目录是否有效。')
            _upsert_project(self.projects_path, str(repo), manual_conv_id=self._current_conv_id)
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
            stale_err = self._check_expected_conversation(args, self._current_conv_id)
            if stale_err is not None:
                return stale_err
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
            stale_err = self._check_expected_conversation(args, self._current_conv_id)
            if stale_err is not None:
                return stale_err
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
            ok, reason, cid = self.host.create_conversation(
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
            if not target_ws and self._current_conv_id:
                focused = self.host.resolve_conversation(self._current_conv_id)
                if focused.get('has_project') and focused.get('workspace_path'):
                    target_ws = focused['workspace_path']
            if not target_ws:
                live_session, _ = _read_active_session(self.projects_path.with_name('active-session.json'))
                target_ws = live_session.get('workspace_path', '')
            if not target_ws:
                shortcut = '$maus-studio' if self.host.profile().get('name') == 'codex' else '/maus-studio'
                return self._err(f'还没有检测到活跃对话的项目目录，可先在对话里发一条消息或输入 {shortcut}。')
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

        if name == 'save_style_pack':
            pack_id = str(args.get('id', '')).strip()
            if not UI_TASTE.SLUG_RE.fullmatch(pack_id):
                return self._err('风格卡 id 仅允许小写字母、数字和连字符（1–40 位）。')
            raw_name = args.get('name')
            if not isinstance(raw_name, str):
                return self._err('name 必须是字符串。')
            clean_name = re.sub(r'[\r\n\t]+', ' ', raw_name).strip()[:80]
            if not clean_name or UI_TASTE.UNSAFE_CSS_RE.search(clean_name) or UI_TASTE.UNSAFE_SPECIMEN_RE.search(clean_name):
                return self._err('请提供合法的风格卡显示名称（不可为空或包含脚本标签）。')
            mode = args.get('mode', 'standard')
            if mode not in ('standard', 'creative'):
                return self._err('mode 仅支持 standard 或 creative。')
            raw_arch = args.get('archetype', 'compact-workbench')
            archetype = re.sub(r'[\r\n\t]+', ' ', raw_arch).strip()[:60] if isinstance(raw_arch, str) else 'compact-workbench'
            if not archetype:
                archetype = 'compact-workbench'
            raw_summary = args.get('summary', '')
            raw_voice = args.get('voice', '')
            raw_src = args.get('source_ref', '')
            if not all(isinstance(v, str) for v in (raw_summary, raw_voice, raw_src)):
                return self._err('summary、voice 与 source_ref 必须是字符串。')
            src_clean = re.sub(r'[\r\n\t]+', ' ', raw_src).strip()[:400]
            if src_clean:
                if UI_TASTE.UNSAFE_CSS_RE.search(src_clean) or UI_TASTE.UNSAFE_SPECIMEN_RE.search(src_clean):
                    return self._err('source_ref 包含不安全内容。')
                if src_clean.lower().startswith('http://'):
                    return self._err('source_ref 链接仅允许 https:// 或纯文字来源说明。')
            cats = _clean_str_list(args.get('category', []), max_items=8, max_len=32)
            surfs = _clean_str_list(args.get('surface', []), max_items=8, max_len=32)
            vibes = _clean_str_list(args.get('vibe', []), max_items=10, max_len=32)
            not_for = _clean_str_list(args.get('not_for', []), max_items=10, max_len=80)
            if any(x is None for x in (cats, surfs, vibes, not_for)):
                return self._err('category、surface、vibe、not_for 必须是字符串数组。')
            has_board_arg = 'design_library_ref' in args
            board_ref, board_err = _normalize_design_library_ref(args.get('design_library_ref')) if has_board_arg else (None, '')
            if board_err:
                return self._err(board_err)
            link_to_libs = args.get('link_to_libraries', True)
            if not isinstance(link_to_libs, bool):
                return self._err('link_to_libraries 必须是布尔值。')
            design_md = args.get('design_md', '')
            theme_css = args.get('theme_css', '')
            specimen_html = args.get('specimen_html', '')
            if not all(isinstance(v, str) for v in (design_md, theme_css, specimen_html)):
                return self._err('design_md、theme_css、specimen_html 必须是字符串。')
            if len(design_md) > 65536 or len(theme_css) > 65536 or len(specimen_html) > 65536:
                return self._err('design_md / theme_css / specimen_html 单个文件不能超过 65536 字符。')

            errors = UI_TASTE.validate_design_md(design_md) + UI_TASTE.validate_specimen_html(specimen_html)
            art_svg = args.get('art_svg', '')
            art_dark_svg = args.get('art_dark_svg', '')
            raw_rationale = args.get('color_rationale', '')
            if not all(isinstance(v, str) for v in (art_svg, art_dark_svg, raw_rationale)):
                return self._err('art_svg、art_dark_svg 与 color_rationale 必须是字符串。')
            anti_slop = _clean_str_list(args.get('anti_slop', []), max_items=8, max_len=120)
            if anti_slop is None:
                return self._err('anti_slop 必须是字符串数组。')
            if art_svg.strip():
                errors.extend(UI_TASTE.validate_art_svg(art_svg, 'art_svg'))
            if art_dark_svg.strip():
                if not art_svg.strip():
                    errors.append('art_dark_svg needs art_svg')
                errors.extend(UI_TASTE.validate_art_svg(art_dark_svg, 'art_dark_svg'))
            if UI_TASTE.EXTERNAL_URL_RE.search(theme_css):
                errors.append('theme.css contains external http/https URLs')
            if UI_TASTE.UNSAFE_CSS_RE.search(theme_css):
                errors.append('theme.css contains </style> or <script> tags')
            lv, dv = UI_TASTE.extract_css_blocks(theme_css)
            if not lv and not dv:
                errors.append('theme.css has no :root or [data-theme="dark"] custom properties')
            else:
                errors.extend(UI_TASTE.validate_theme_tokens(lv))
            errors.extend(UI_TASTE.check_theme_contrast(lv, dv))
            if errors:
                return self._err('风格卡校验未通过：' + '; '.join(errors))

            packs_root = (self.store_dir / 'packs').resolve()
            if packs_root.is_symlink():
                return self._err('packs 目录不能是符号链接。')
            pack_dir = (packs_root / pack_id).resolve()
            if pack_dir.parent != packs_root:
                return self._err('非法的目标目录。')
            if pack_dir.is_symlink():
                return self._err('拒绝写入符号链接目录。')
            pack_dir.mkdir(parents=True, exist_ok=True)
            for fname in ('DESIGN.md', 'theme.css', 'specimen.html', 'manifest.json', 'art.svg', 'art-dark.svg'):
                if (pack_dir / fname).is_symlink():
                    return self._err(f'拒绝覆盖符号链接文件: {fname}')

            prev_custom = []
            prev_board_ref = None
            prev_mf = pack_dir / 'manifest.json'
            if prev_mf.is_file():
                try:
                    prev_obj = json.loads(prev_mf.read_text(encoding='utf-8'))
                    if isinstance(prev_obj, dict):
                        if isinstance(prev_obj.get('tags'), dict):
                            prev_c = prev_obj['tags'].get('custom')
                            if isinstance(prev_c, list):
                                prev_custom = [str(t).strip()[:24] for t in prev_c if isinstance(t, str) and t.strip()][:12]
                        if not has_board_arg and isinstance(prev_obj.get('design_library_ref'), dict):
                            prev_ref, prev_err = _normalize_design_library_ref(prev_obj['design_library_ref'])
                            if not prev_err and prev_ref:
                                prev_board_ref = prev_ref
                except (OSError, json.JSONDecodeError):
                    prev_custom = []

            tags_obj = {'category': cats, 'surface': surfs, 'vibe': vibes}
            if prev_custom:
                tags_obj['custom'] = prev_custom

            effective_board_ref = board_ref if has_board_arg else prev_board_ref
            manifest = {
                'id': pack_id,
                'name': clean_name,
                'mode': mode,
                'layout_archetype': archetype,
                'plain_summary': re.sub(r'[\r\n\t]+', ' ', raw_summary).strip()[:300] or f'Extracted {mode} dossier ({archetype}).',
                'copy_voice': re.sub(r'[\r\n\t]+', ' ', raw_voice).strip()[:200] or 'Direct and concrete domain prose.',
                'color_rationale': re.sub(r'[\r\n\t]+', ' ', raw_rationale).strip()[:300],
                'anti_slop': anti_slop,
                'tags': tags_obj,
                'not_for': not_for,
                'source_ref': src_clean,
                'css_file': 'theme.css',
                'design_file': 'DESIGN.md',
                'specimen_file': 'specimen.html',
                'saved_at': datetime.date.today().isoformat(),
            }
            if not manifest['color_rationale']:
                del manifest['color_rationale']
            # A re-save without new art keeps the cover already on disk.
            for key, fname, text in (('art_file', 'art.svg', art_svg), ('art_dark_file', 'art-dark.svg', art_dark_svg)):
                if text.strip():
                    _atomic_write_text(pack_dir / fname, text)
                if (pack_dir / fname).is_file():
                    manifest[key] = fname
            if effective_board_ref:
                manifest['design_library_ref'] = effective_board_ref
            _atomic_write_text(pack_dir / 'DESIGN.md', design_md)
            _atomic_write_text(pack_dir / 'theme.css', theme_css)
            _atomic_write_text(pack_dir / 'specimen.html', specimen_html)
            _atomic_write_text(pack_dir / 'manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
            linked_library = False
            if effective_board_ref and link_to_libs:
                linked_library = _upsert_design_library_pointer(
                    self.design_libraries_path,
                    effective_board_ref,
                    clean_name,
                    pack_id,
                    cats + vibes,
                )
            return self._ok(
                f'已保存个人风格卡「{clean_name}」({pack_id})，现在可以直接在 MAUS Studio 查看与选用。',
                {
                    'ok': True,
                    'pack_id': pack_id,
                    'pack_dir': str(pack_dir),
                    'linked_library': linked_library,
                    'manifest': manifest,
                },
            )

        if name == 'app_rename_personal_pack':
            pack_id = str(args.get('pack_id', '')).strip()
            if not UI_TASTE.SLUG_RE.fullmatch(pack_id):
                return self._err(f'非法的风格包 ID "{pack_id}"。')
            raw_name = args.get('name')
            if not isinstance(raw_name, str):
                return self._err('风格卡名称必须是字符串。')
            clean_name = re.sub(r'[\r\n\t]+', ' ', raw_name).strip()[:80]
            if not clean_name:
                return self._err('风格卡名称不能为空。')
            if UI_TASTE.UNSAFE_CSS_RE.search(clean_name) or UI_TASTE.UNSAFE_SPECIMEN_RE.search(clean_name):
                return self._err('风格卡名称包含不安全标签。')
            packs_root = (self.store_dir / 'packs').resolve()
            pack_dir = (packs_root / pack_id).resolve()
            mf_path = pack_dir / 'manifest.json'
            if pack_dir.parent != packs_root or not pack_dir.is_dir() or pack_dir.is_symlink() or mf_path.is_symlink() or not mf_path.is_file():
                return self._err(f'仅支持重命名个人收藏风格卡（未找到个人风格包 "{pack_id}"）。')
            try:
                manifest = json.loads(mf_path.read_text(encoding='utf-8'))
            except (OSError, json.JSONDecodeError) as exc:
                return self._err(f'读取风格清单失败: {exc}')
            if not isinstance(manifest, dict):
                return self._err('风格清单格式异常。')
            manifest['name'] = clean_name
            _atomic_write_text(mf_path, json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
            return self._ok(
                f'已将风格卡重命名为「{clean_name}」。',
                {'ok': True, 'pack_id': pack_id, 'name': clean_name, 'state': self.build_state(ws)},
            )

        if name == 'app_set_auto_follow':
            enabled = args.get('enabled')
            if not isinstance(enabled, bool):
                return self._err('enabled 必须是布尔值。')
            doc = _read_projects(self.projects_path)
            doc['auto_follow_session'] = enabled
            if enabled:
                doc['active_updated_at'] = ''
                doc['manual_override_conv_id'] = ''
            _save_projects(self.projects_path, doc)
            return self._ok(
                '已开启自动跟随当前活跃对话。' if enabled else '已关闭自动跟随，将固定显示当前选中项目。',
                {'ok': True, 'state': self.build_state('' if enabled else ws)},
            )

        if name == 'app_resolve_habit_candidate':
            action_arg = args.get('action')
            cid = str(args.get('candidate_id', '')).strip()
            if action_arg not in ('accept', 'dismiss'):
                return self._err('action 仅支持 accept 或 dismiss。')
            if not cid or not SPOKESPERSON.SLUG_RE.fullmatch(cid):
                return self._err('非法的候选规则 ID。')
            if action_arg == 'dismiss':
                res, err = SPOKESPERSON.dismiss_candidate(self.habits_path, cid)
                if res is None:
                    return self._err(err)
                return self._ok(f'已忽略候选习惯「{cid}」。', {'ok': True, **res, 'state': self.build_state(ws)})
            scope_arg = args.get('scope')
            if scope_arg is not None and scope_arg not in ('global', 'project'):
                return self._err('scope 仅支持 global 或 project。')
            tags_arg = args.get('tags')
            if tags_arg is not None and not isinstance(tags_arg, list):
                return self._err('tags 必须是字符串数组。')
            res, err = SPOKESPERSON.accept_candidate(
                self.habits_path,
                cid,
                scope=scope_arg,
                workspace_path=ws,
                rule=args.get('rule'),
                tags=tags_arg,
                scale=args.get('scale'),
            )
            if res is None:
                return self._err(err)
            return self._ok(
                f'已采纳候选习惯「{res["id"]}」。',
                {'ok': True, 'id': res['id'], 'scope': res['scope'], 'state': self.build_state(ws)},
            )

        if name in ('app_export_maus_profile', 'app_import_maus_profile') and PROFILE_BUNDLE is None:
            return self._err('profile_bundle 模块已在 v1.0 精简移除。')

        if name == 'app_export_maus_profile':
            bundle, summary, err = PROFILE_BUNDLE.export_profile(
                prefs_path=str(self.prefs_path),
                habits_path=str(self.habits_path),
                store_dir=str(self.store_dir),
                design_libraries_path=str(self.design_libraries_path),
                custom_tools_path=str(self.custom_tools_path),
                tools_registry_dir=str(self.tools_registry_dir),
            )
            if bundle is None:
                return self._err(err)
            raw_json = json.dumps(bundle, ensure_ascii=False, indent=2)
            payload = {'ok': True, 'bundle_json': raw_json, 'summary': summary}
            if args.get('save') is True:
                target_dir = _profile_backup_dir()
                try:
                    target_dir.mkdir(parents=True, exist_ok=True)
                    stamp = datetime.datetime.now().strftime('%Y-%m-%d-%H%M%S')
                    out = target_dir / f'maus-profile-{stamp}.json'
                    out.write_text(raw_json + '\n', encoding='utf-8')
                except OSError as exc:
                    return self._err(f'备份写不进 {target_dir}：{exc}')
                payload['saved_path'] = str(out)
            return self._ok(
                f'已导出完整 MAUS 个人档案（{summary["habits"]} 条习惯、{summary["packs"]} 套风格包、{summary["custom_tools"]} 个工具）。',
                payload,
            )

        if name == 'app_reveal_profile_backup':
            raw = args.get('path')
            target = Path(raw).expanduser() if isinstance(raw, str) and raw.strip() else None
            base = _profile_backup_dir()
            if (
                target is None or not PROFILE_BACKUP_NAME_RE.match(target.name)
                or target.parent.resolve() != base.resolve() or not target.is_file()
            ):
                return self._err('只能打开 MAUS 导出的个人配置备份。')
            if not _reveal_in_file_manager(target):
                return self._err(f'这台电脑打不开文件管理器，文件在：{target}')
            return self._ok('已在文件管理器里显示备份。', {'ok': True, 'path': str(target)})

        if name == 'app_import_maus_profile':
            bundle_json = args.get('bundle_json', '')
            if not isinstance(bundle_json, str) or not bundle_json.strip():
                return self._err('请先粘贴或选择要导入的 MAUS 档案 JSON 内容。')
            mode_arg = str(args.get('mode') or 'merge').strip()
            dry_run = args.get('dry_run', False)
            if not isinstance(dry_run, bool):
                return self._err('dry_run 必须是布尔值。')
            summary, err = PROFILE_BUNDLE.import_profile(
                bundle_json,
                mode=mode_arg,
                dry_run=dry_run,
                prefs_path=str(self.prefs_path),
                habits_path=str(self.habits_path),
                store_dir=str(self.store_dir),
                design_libraries_path=str(self.design_libraries_path),
                custom_tools_path=str(self.custom_tools_path),
            )
            if summary is None:
                return self._err(err)
            if dry_run:
                return self._ok(
                    f'预览完成：预计新增 {summary["habits_added"]} 条习惯、{summary["packs_added"]} 套画板。',
                    {'ok': True, 'summary': summary},
                )
            return self._ok(
                f'已完成 MAUS 档案导入（模式：{mode_arg}）。',
                {'ok': True, 'summary': summary, 'state': self.build_state(ws)},
            )

        if name == 'set_learning_mode':
            mode_val = args.get('mode')
            if mode_val not in ('off', 'ask', 'silent_promote', 'silent_wait'):
                return self._err('学习模式仅支持 off、ask、silent_promote 或 silent_wait。')
            err_msg = self._save_prefs_fields({'preference_learning': mode_val})
            if err_msg:
                return self._err(err_msg)
            labels = {
                'off': '完全不学习',
                'ask': '主动提问确认',
                'silent_promote': '静默记录（满 3 次自动生效）',
                'silent_wait': '静默收集到待确认池',
            }
            return self._ok(
                f'已设置「让 MAUS 更了解你」模式为：{labels[mode_val]}。',
                {'ok': True, 'learning_mode': mode_val, 'state': self.build_state(ws)},
            )

        if name == 'record_engineering_habit':
            action_arg = args.get('action')
            if action_arg not in ('remember', 'observe', 'forget'):
                return self._err('action 仅支持 remember、observe 或 forget。')
            scope_arg = str(args.get('scope') or 'global').strip()
            if scope_arg not in ('global', 'project'):
                return self._err('scope 仅支持 global 或 project。')
            eff_ws = ws.strip()
            if scope_arg == 'project' and not eff_ws:
                eff_ws = str(_read_projects(self.projects_path).get('active_workspace', '')).strip()
            if action_arg == 'forget':
                target_id = str(args.get('id') or args.get('candidate_id') or '').strip()
                if scope_arg == 'project' and not eff_ws:
                    return self._err('删除项目专属习惯需要提供有效项目目录。')
                res, err = SPOKESPERSON.remove_habit(
                    self.habits_path,
                    target_id,
                    scope=scope_arg,
                    workspace_path=eff_ws,
                )
                if res is None:
                    return self._err(err)
                return self._ok(f'已删除工程习惯「{target_id}」。', {'ok': True, **res})

            raw_tags = args.get('tags', [])
            if raw_tags is not None and not isinstance(raw_tags, list):
                return self._err('tags 必须是字符串数组。')
            trigger_val = str(args.get('trigger') or 'code').strip()
            scale_val = str(args.get('scale') or 'any').strip()

            if action_arg == 'observe':
                mode_now = SPOKESPERSON.canonical_learning_mode(_read_prefs(self.prefs_path).get('preference_learning', 'unset'))
                if mode_now in ('off', 'unset'):
                    return self._err('当前处于完全不学习或未设置模式，未记录候选观察。')
                res, err = SPOKESPERSON.observe_candidate(
                    self.habits_path,
                    candidate_id=str(args.get('candidate_id') or args.get('id') or '').strip(),
                    rule=str(args.get('rule') or '').strip(),
                    trigger=trigger_val,
                    tags=raw_tags or [],
                    scale=scale_val,
                    scope=scope_arg,
                    workspace_path=eff_ws,
                    evidence=str(args.get('evidence') or '').strip(),
                    auto_promote=(mode_now == 'silent_promote'),
                )
                if res is None:
                    return self._err(err)
                msg = (
                    f'候选习惯「{res["id"]}」已累计命中 {res["seen_count"]} 次并自动转正生效。'
                    if res['status'] == 'promoted'
                    else f'已记录观察候选「{res["id"]}」（当前 {res["seen_count"]}/{res["threshold"]}）。'
                )
                return self._ok(msg, {'ok': True, **{k: v for k, v in res.items() if k != 'global_doc'}})

            rule_val = str(args.get('rule') or '').strip()
            if not rule_val:
                return self._err('写入工程习惯必须提供 rule 内容。')
            if scope_arg == 'project' and SPOKESPERSON.project_prefs_path(eff_ws) is None:
                return self._err('保存项目专属习惯需要提供有效项目工作区路径。')
            res, err = SPOKESPERSON._append_active_habit(
                self.habits_path,
                scope=scope_arg,
                workspace_path=eff_ws,
                raw_id=str(args.get('id') or '').strip(),
                trigger=trigger_val,
                rule=rule_val,
                hint=str(args.get('user_phrase_hint') or '').strip(),
                tags=raw_tags or [],
                scale=scale_val,
                source='learned_in_chat',
            )
            if res is None:
                return self._err(err)
            return self._ok(
                f'已记住{("当前项目" if res["scope"] == "project" else "全局")}工程习惯「{res["id"]}」。',
                {'ok': True, 'id': res['id'], 'scope': res['scope']},
            )

        hosted = self.host.call_tool(name, args)
        if hosted is not None:
            return hosted
        return self._err(f'未知工具: {name}')

    def _call_canvas_tool(self, name, args, ws_raw):
        if not ws_raw.strip():
            return self._err('缺少项目路径 workspace_path。')
        ws = Path(ws_raw.strip()).expanduser().resolve()
        if not ws.is_dir():
            return self._err('项目目录不存在，请检查路径。')
        if name in CANVAS_WRITE_TOOLS:
            stale = self._check_expected_conversation(args, self._current_conv_id)
            if stale:
                return stale
        try:
            drafts, anns = _read_canvas(ws)
            by_id = {d['id']: d for d in drafts}
            now = _now_iso()

            if name == 'app_get_canvas_state':
                return self._ok('已读取画板。', {'ok': True, 'drafts': drafts, 'annotations': anns, 'summary': _canvas_summary(drafts, anns)})

            if name == 'push_canvas_draft':
                raw = args.get('drafts')
                if not isinstance(raw, list) or not raw:
                    return self._err('drafts 至少要有一个草稿。')
                batch = str(args.get('batch_title', '') or '').strip()[:120]
                cleaned = [_clean_draft(ws, d, batch) for d in raw]
                if len({d['id'] for d in cleaned}) != len(cleaned):
                    return self._err('同一批草稿里的 id 不能重复。')
                for d in cleaned:
                    prev = by_id.get(d['id'])
                    if prev and prev.get('status') in ('sent', 'archived'):
                        return self._err(f'草稿 {d["id"]} 已发去开发或已归档，新一版请换一个 id。')
                for d in cleaned:
                    prev = by_id.get(d['id'])
                    if prev:
                        anns[d['id']] = [a for a in anns.get(d['id'], []) if a.get('sent')]
                    d['status'] = 'review'
                    d['created_at'] = prev.get('created_at', now) if prev else now
                    d['updated_at'] = now
                    if prev:
                        drafts[drafts.index(prev)] = d
                    else:
                        drafts.append(d)
                    by_id[d['id']] = d
                if len(drafts) > CANVAS_MAX_DRAFTS:
                    return self._err(f'画板最多保留 {CANVAS_MAX_DRAFTS} 个草稿，请先归档或清理。')
                _write_canvas(ws, drafts=drafts, annotations=anns)
                return self._ok(
                    f'已把 {len(cleaned)} 个草稿推到画板，等用户在 MAUS Studio 里查看和批注。',
                    {'ok': True, 'pushed': [d['id'] for d in cleaned], 'summary': _canvas_summary(drafts, anns)},
                )

            if name == 'app_save_canvas_annotations':
                did = str(args.get('draft_id', '')).strip()
                draft = by_id.get(did)
                if not draft:
                    return self._err('找不到这个草稿。')
                if draft.get('status', 'review') != 'review':
                    return self._err('只有待审的草稿可以批注。')
                viewport = str(args.get('viewport', '') or draft.get('viewport', '')).strip()
                if not CANVAS_VIEWPORT_RE.match(viewport):
                    return self._err('视口格式应为 宽x高。')
                raw = args.get('annotations')
                if not isinstance(raw, list):
                    return self._err('annotations 必须是数组。')
                if len(raw) > CANVAS_MAX_ANNOTATIONS_PER_DRAFT:
                    return self._err(f'每个草稿最多 {CANVAS_MAX_ANNOTATIONS_PER_DRAFT} 条批注。')
                cleaned = [_clean_annotation(a, viewport) for a in raw]
                sent_keep = [a for a in anns.get(did, []) if a.get('sent')]
                ids = [a['id'] for a in cleaned] + [a.get('id') for a in sent_keep]
                if len(set(ids)) != len(ids):
                    return self._err('批注 id 不能重复。')
                for a in cleaned:
                    a['updated_at'] = now
                anns[did] = sent_keep + cleaned
                _write_canvas(ws, annotations=anns)
                return self._ok('批注已保存。', {'ok': True, 'draft_id': did, 'annotations': anns[did], 'summary': _canvas_summary(drafts, anns)})

            if name == 'app_set_draft_status':
                status = args.get('status')
                ids = args.get('draft_ids')
                if status not in DRAFT_STATUSES:
                    return self._err('状态只能是 review / ready / sent / archived。')
                if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
                    return self._err('draft_ids 至少要有一个草稿 id。')
                targets = []
                for did in dict.fromkeys(ids):
                    d = by_id.get(did)
                    if not d:
                        return self._err(f'找不到草稿 {did}。')
                    cur = d.get('status', 'review')
                    if status != cur and status not in DRAFT_TRANSITIONS.get(cur, frozenset()):
                        return self._err(f'草稿 {did} 不能从「{cur}」改成「{status}」。')
                    targets.append(d)
                if args.get('dry_run') is True:
                    if status != 'sent':
                        return self._err('dry_run 只用于 sent：先取消息，送达后再正式标记。')
                    return self._ok('消息已生成，发到对话后再正式标记为发去开发。', {
                        'ok': True, 'status': status, 'draft_ids': [d['id'] for d in targets],
                        'message': _approved_message(str(ws), targets), 'delivered': False, 'dry_run': True,
                    })
                for d in targets:
                    d['status'] = status
                    d['updated_at'] = now
                _write_canvas(ws, drafts=drafts)
                payload = {'ok': True, 'status': status, 'draft_ids': [d['id'] for d in targets], 'summary': _canvas_summary(drafts, anns)}
                if status == 'sent':
                    payload['message'] = _approved_message(str(ws), targets)
                    payload['delivered'] = False
                    return self._ok('方案已标记为发去开发，消息已生成，请发到对话里。', payload)
                return self._ok('草稿状态已更新。', payload)

            if name == 'app_list_pending_annotations':
                groups = _pending_annotation_groups(drafts, anns)
                rows = [{'draft_id': g['draft']['id'], 'title': g['draft'].get('title', ''), 'page': g['draft'].get('page', ''), 'annotations': g['annotations']} for g in groups]
                return self._ok(f'有 {sum(len(r["annotations"]) for r in rows)} 条批注待发送。', {'ok': True, 'groups': rows})

            if name == 'app_send_annotations':
                ids = args.get('draft_ids')
                if ids is not None and (not isinstance(ids, list) or not all(isinstance(i, str) for i in ids)):
                    return self._err('draft_ids 必须是字符串数组。')
                groups = _pending_annotation_groups(drafts, anns, set(ids) if ids is not None else None)
                if not groups:
                    return self._err('没有待发送的批注。')
                if args.get('mark_sent') is not True:
                    count = sum(len(g['annotations']) for g in groups)
                    return self._ok(
                        '批注已打包，发到对话后再确认标记为已发送。',
                        {
                            'ok': True, 'message': _annotation_message(str(ws), groups), 'delivered': False, 'marked_sent': False, 'count': count,
                            'annotation_ids': {g['draft']['id']: [a['id'] for a in g['annotations']] for g in groups},
                        },
                    )
                want = args.get('annotation_ids')
                if not isinstance(want, dict) or not want or not all(isinstance(v, list) for v in want.values()):
                    return self._err('确认已发送时必须带上第一步返回的 annotation_ids。')
                count = 0
                for g in groups:
                    keep = {str(x) for x in want.get(g['draft']['id'], [])}
                    for a in g['annotations']:
                        if a['id'] in keep:
                            a['sent'] = True
                            a['sent_at'] = now
                            count += 1
                if not count:
                    return self._err('这些批注已经发送过，或已被修改。')
                _write_canvas(ws, annotations=anns)
                return self._ok(
                    f'{count} 条批注已标记为已发送。',
                    {'ok': True, 'marked_sent': True, 'count': count, 'summary': _canvas_summary(drafts, anns)},
                )

            if name == 'app_read_draft_preview':
                d = by_id.get(str(args.get('draft_id', '')).strip())
                if not d:
                    return self._err('找不到这个草稿。')
                rel = _validate_draft_path(ws, d.get('path'), d.get('kind', 'html'))
                fp = ws / rel
                size = fp.stat().st_size
                if size > CANVAS_PREVIEW_MAX_BYTES:
                    return self._err('预览文件超过 2 MB，请压缩后再推送。')
                data = fp.read_bytes()
                if d.get('kind') == 'image':
                    ext = fp.suffix.lower().lstrip('.')
                    mime = {'jpg': 'image/jpeg', 'svg': 'image/svg+xml'}.get(ext, f'image/{ext}')
                    return self._ok('已读取预览。', {'ok': True, 'draft_id': d['id'], 'kind': 'image', 'data_url': f'data:{mime};base64,' + base64.b64encode(data).decode('ascii')})
                return self._ok('已读取预览。', {'ok': True, 'draft_id': d['id'], 'kind': 'html', 'html': data.decode('utf-8', errors='replace')})
        except ValueError as exc:
            return self._err(str(exc))
        except OSError as exc:
            return self._err(f'画板文件读写失败：{exc.strerror or exc}')
        return self._err('未知的画板操作。')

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
        if 'ambition' in args:
            amb = args.get('ambition')
            if amb not in SPOKESPERSON.AMBITION_MODES:
                return '能力上限模式仅支持 base、boost 或 wild。'
            raw_existing['ambition'] = amb
        if 'preferred_harness' in args:
            ph = args.get('preferred_harness')
            if ph not in SPOKESPERSON.HARNESS_CHOICES:
                return '默认目标工具仅支持 auto、claude、codex 或 antigravity。'
            raw_existing['preferred_harness'] = ph
        if 'branch_policy' in args:
            bp = args.get('branch_policy')
            if bp not in SPOKESPERSON.BRANCH_POLICIES:
                return '新分支倾向仅支持 off、major 或 always。'
            raw_existing['branch_policy'] = bp
        if 'auto_commit_non_main' in args:
            ac = args.get('auto_commit_non_main')
            if not isinstance(ac, bool):
                return 'auto_commit_non_main 必须是布尔值。'
            raw_existing['auto_commit_non_main'] = ac
        if 'dev_debug' in args:
            dd = args.get('dev_debug')
            if not isinstance(dd, bool):
                return 'dev_debug 必须是布尔值。'
            raw_existing['dev_debug'] = dd
        if 'studio_theme' in args:
            st_theme = args.get('studio_theme')
            if st_theme not in ('light', 'dark'):
                return '界面主题仅支持 light 或 dark。'
            raw_existing['studio_theme'] = st_theme
        if 'reframe' in args:
            rf_val, rf_err = SPOKESPERSON.clean_reframe(args.get('reframe'))
            if rf_err:
                return rf_err
            raw_existing['reframe'] = rf_val
        if 'preference_learning' in args:
            pl_val = args.get('preference_learning')
            if pl_val not in SPOKESPERSON.LEARNING_STATES:
                return '偏好学习模式仅支持 unset、off、ask、silent_promote、silent_wait（兼容 enabled/declined）。'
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

    def handle_request_locked(self, msg):
        with self._request_lock:
            return self.handle_request(msg)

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
            ui_meta = {'prefersBorder': False}
            logo_origins = self.plugin_logo_origins()
            if logo_origins:
                ui_meta['csp'] = {'resourceDomains': logo_origins}
            return {
                'jsonrpc': '2.0',
                'id': req_id,
                'result': {
                    'contents': [
                        {
                            'uri': 'ui://maus/studio.html',
                            'mimeType': 'text/html;profile=mcp-app',
                            'text': html_text,
                            '_meta': {'ui': ui_meta},
                        }
                    ]
                },
            }

        if method == 'tools/list':
            return {'jsonrpc': '2.0', 'id': req_id, 'result': {'tools': self.tool_definitions()}}

        if method == 'tools/call':
            t_name = params.get('name', '')
            t_args = params.get('arguments') or {}
            meta = params.get('_meta')
            active_conv_id = ''
            if isinstance(meta, dict):
                raw_cid = self.host.conversation_id_from_meta(meta)
                if isinstance(raw_cid, str) and raw_cid.strip():
                    active_conv_id = raw_cid.strip()
            return {'jsonrpc': '2.0', 'id': req_id, 'result': self.call_tool(t_name, t_args, active_conv_id=active_conv_id)}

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
                resp = self.handle_request_locked(msg)
            except (OSError, ValueError, RuntimeError, KeyError, TypeError, LookupError) as exc:
                sys.stderr.write(f'[maus-mcp] unhandled error: {exc}\n')
                sys.stderr.flush()
                req_id = msg.get('id')
                resp = {'jsonrpc': '2.0', 'id': req_id, 'error': {'code': -32603, 'message': str(exc)}} if req_id is not None else None
            if resp is not None:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + '\n')
                sys.stdout.flush()


def create_server(argv=None):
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
    parser.add_argument('--skills-dir', action='append', default=[], help='Override host skills directory to probe')
    parser.add_argument('--mcp-config', action='append', default=[], help='Additional MCP config JSON file to probe server keys from')
    parser.add_argument('--app-data-dir', default=None, help='Host app data directory, passed to the host adapter')
    parser.add_argument('--host-adapter', default=None, help='Path to a harness host_adapter.py (default: next to this file)')
    args = parser.parse_args(argv)
    return MausStudioServer(args)


def main(argv=None):
    create_server(argv).serve()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
