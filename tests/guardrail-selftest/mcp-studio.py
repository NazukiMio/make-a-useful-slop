"""Self-test for packaged MAUS Studio MCP App server & bundled studio.html."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

agy_dir = Path(sys.argv[1])
agy_off_dir = Path(sys.argv[2])
sandbox = Path(sys.argv[3])
repo_root = Path(sys.argv[4])

for pdir, expected_title in ((agy_dir, 'MAUS Studio'), (agy_off_dir, 'MAUS Studio (Official)')):
    mcp_cfg_file = pdir / 'mcp_config.json'
    assert mcp_cfg_file.is_file(), f'missing {mcp_cfg_file}'
    cfg = json.loads(mcp_cfg_file.read_text(encoding='utf-8'))
    studio = cfg['mcpServers']['studio']
    assert studio['command'] == 'python3'
    assert '${PLUGIN_ROOT}/mcp/maus_mcp_server.py' in studio['args']
    assert expected_title in studio['args'], (pdir, studio['args'])
    assert (pdir / 'mcp' / 'maus_mcp_server.py').is_file()
    html_file = pdir / 'mcp' / 'studio.html'
    assert html_file.is_file()
    html_text = html_file.read_text(encoding='utf-8')
    assert len(html_text.encode('utf-8')) < 1024 * 1024, 'studio.html exceeds 1 MiB'
    assert 'ui/initialize' in html_text
    assert not re.search(r'<link\b|<script\s+src\s*=', html_text, re.IGNORECASE)
    assert not re.search(r'url\(\s*["\']?https?://', html_text)
    assert 'fetch(' not in html_text

xdg_home = sandbox / 'mcp-xdg'
xdg_home.mkdir(parents=True, exist_ok=True)
env = {**os.environ, 'XDG_CONFIG_HOME': str(xdg_home)}

reqs = [
    {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}}},
    {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
    {'jsonrpc': '2.0', 'id': 2, 'method': 'ping'},
    {'jsonrpc': '2.0', 'id': 3, 'method': 'resources/list'},
    {'jsonrpc': '2.0', 'id': 4, 'method': 'resources/read', 'params': {'uri': 'ui://maus/studio.html'}},
    {'jsonrpc': '2.0', 'id': 5, 'method': 'tools/list'},
    {'jsonrpc': '2.0', 'id': 6, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}},
]

proc = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in reqs) + '\n',
    text=True,
    capture_output=True,
    env=env,
    check=True,
)
lines = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
assert [r['id'] for r in lines] == [1, 2, 3, 4, 5, 6], f'notification should not emit response: {lines}'

init_res = lines[0]['result']
assert init_res['protocolVersion'] == '2025-06-18'
assert 'tools' in init_res['capabilities'] and 'resources' in init_res['capabilities']

res_list = lines[2]['result']['resources']
assert res_list[0]['uri'] == 'ui://maus/studio.html'
assert res_list[0]['mimeType'] == 'text/html;profile=mcp-app'

res_read = lines[3]['result']['contents'][0]
assert res_read['mimeType'] == 'text/html;profile=mcp-app' and len(res_read['text']) > 5000

tools = {t['name']: t for t in lines[4]['result']['tools']}
open_meta = tools['open_maus_studio']['_meta']
assert open_meta['ui']['resourceUri'] == 'ui://maus/studio.html'
eps = open_meta['com.google.antigravity/ui']['entrypoints']
assert {(e['type'], e['title']) for e in eps} == {('aux_pane', 'MAUS Studio'), ('global', 'MAUS Studio')}

for app_tool in (
    'app_get_state', 'app_save_taste_profile', 'app_save_prefs',
    'app_save_habits', 'app_save_custom_tools',
    'app_import_pack_bundle', 'app_export_pack_bundle',
    'app_delete_personal_pack', 'app_toggle_project_module',
    'app_select_project', 'app_remove_project', 'app_remove_registry_tool',
    'app_save_design_libraries', 'app_update_pack_tags',
):
    assert tools[app_tool]['_meta']['ui']['visibility'] == ['app'], app_tool

open_sc = lines[5]['result']['structuredContent']
assert len(open_sc['packs']) == 4
assert open_sc['prefs']['report'] == 'plain'
assert open_sc['taste_profile']['schema'] == 'ui-taste-1'
assert open_sc['taste_profile']['studio_skin'] == 'editorial'
assert open_sc['habits']['schema'] == 'maus-habits-1'
assert open_sc['custom_tools']['schema'] == 'maus-custom-tools-1'
assert len(open_sc['design_tools']) >= 5
assert all(isinstance(p.get('tags'), dict) and isinstance(p.get('not_for'), list) for p in open_sc['packs'])

# Prepare two test workspaces: unsealed medium vs sealed heavy vs broken-symlink manifest
ws_med = sandbox / 'mcp-ws-medium'
(ws_med / '.guardrails').mkdir(parents=True)
(ws_med / '.guardrails' / 'profile').write_text('preset=medium\n', encoding='utf-8')
(ws_med / 'docs' / 'spec').mkdir(parents=True)
(ws_med / 'docs' / 'spec' / '03-frontend-pack.md').write_text('# Pack\n## Aesthetic Dials & Memorability\nQuiet ledger\n', encoding='utf-8')
(ws_med / 'docs' / 'design').mkdir(parents=True)
(ws_med / 'docs' / 'design' / 'brief.md').write_text('# Design Kickoff Brief — Demo\n## Project & Package\n- MAUS\n', encoding='utf-8')

ws_heavy = sandbox / 'mcp-ws-heavy'
(ws_heavy / '.guardrails').mkdir(parents=True)
(ws_heavy / '.guardrails' / 'profile').write_text('preset=heavy\nhigh_risk_paths=src/auth/**\n', encoding='utf-8')
(ws_heavy / '.guardrails' / 'manifest.sha256').write_text('deadbeef  .guardrails/profile\n', encoding='utf-8')

ws_sym = sandbox / 'mcp-ws-symlink'
(ws_sym / '.guardrails').mkdir(parents=True)
(ws_sym / '.guardrails' / 'profile').write_text('preset=medium\n', encoding='utf-8')
os.symlink('/nonexistent/target/manifest.sha256', ws_sym / '.guardrails' / 'manifest.sha256')

prefs_file = xdg_home / 'make-a-useful-slop' / 'prefs.json'
prefs_file.parent.mkdir(parents=True, exist_ok=True)
prefs_file.write_text(json.dumps({'report': 'plain', 'lang': 'en', 'lang_auto': True}), encoding='utf-8')

valid_bundle = json.dumps({
    'schema': 'ui-pack-bundle-1',
    'manifest': {
        'id': 'clean-ink',
        'name': 'Clean Ink',
        'mode': 'standard',
        'layout_archetype': 'single-column-ledger',
        'plain_summary': 'Crisp minimal ledger',
        'anti_slop': ['No gradients'],
        'source_ref': 'https://bear.app/?content=1&font=serif',
    },
    'theme_css': ':root { --ui-bg: #ffffff; --ui-surface: #fafafa; --ui-text: #111111; --ui-accent: #1d4ed8; --ui-accent-contrast: #ffffff; --ui-text-muted: #555555; }\n',
    'design_md': '## Category Fit\nledger\n## Spatial & Grid Ratios\nsingle column\n',
    'specimen_html': '<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><div>Clean Ink Specimen</div></body></html>\n',
})

bad_specimen_bundle = json.dumps({
    'schema': 'ui-pack-bundle-1',
    'manifest': {'id': 'evil-spec', 'name': 'Evil Spec'},
    'theme_css': ':root { --ui-bg: #fff; }',
    'specimen_html': '<img src=x onerror="alert(1)">',
})

bad_xss_bundle = json.dumps({
    'schema': 'ui-pack-bundle-1',
    'manifest': {'id': 'evil-pack', 'name': 'Evil'},
    'theme_css': ':root { --ui-bg: #fff; } </style><script>alert(1)</script>',
})

bad_url_bundle = json.dumps({
    'schema': 'ui-pack-bundle-1',
    'manifest': {'id': 'url-pack', 'name': 'Remote'},
    'theme_css': ':root { --bg: url(https://evil.example/a.png); }',
})

bad_slug_bundle = json.dumps({
    'schema': 'ui-pack-bundle-1',
    'manifest': {'id': '../escape', 'name': 'Escape'},
    'theme_css': ':root { --ui-bg: #fff; }',
})

round2 = [
    {'jsonrpc': '2.0', 'id': 10, 'method': 'tools/call', 'params': {'name': 'app_save_taste_profile', 'arguments': {
        'default_mode': 'creative', 'whitespace_pref': 'airy', 'studio_skin': 'workbench', 'copy_voice': 'Direct prose only',
        'liked_traits': ['wide margins', 'wide margins'], 'disliked_traits': ['promo slogans'],
    }}},
    {'jsonrpc': '2.0', 'id': 11, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {
        'report': 'balanced', 'ask': 'thorough', 'lang': 'zh', 'interruption': 'never',
    }}},
    {'jsonrpc': '2.0', 'id': 12, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {
        'report': 'balanced', 'ask': 'thorough', 'lang': 'zh',
    }}},
    {'jsonrpc': '2.0', 'id': 13, 'method': 'tools/call', 'params': {'name': 'app_import_pack_bundle', 'arguments': {'bundle_json': valid_bundle}}},
    {'jsonrpc': '2.0', 'id': 32, 'method': 'tools/call', 'params': {'name': 'app_update_pack_tags', 'arguments': {'pack_id': 'clean-ink', 'custom_tags': ['Landing Page', 'SaaS']}}},
    {'jsonrpc': '2.0', 'id': 33, 'method': 'tools/call', 'params': {'name': 'app_update_pack_tags', 'arguments': {'pack_id': 'editorial-paper', 'custom_tags': ['nope']}}},
    {'jsonrpc': '2.0', 'id': 14, 'method': 'tools/call', 'params': {'name': 'app_export_pack_bundle', 'arguments': {'pack_id': 'clean-ink', 'source': 'personal'}}},
    {'jsonrpc': '2.0', 'id': 23, 'method': 'tools/call', 'params': {'name': 'app_get_pack_detail', 'arguments': {'pack_id': 'clean-ink', 'source': 'personal'}}},
    {'jsonrpc': '2.0', 'id': 24, 'method': 'tools/call', 'params': {'name': 'app_import_pack_bundle', 'arguments': {'bundle_json': bad_specimen_bundle}}},
    {'jsonrpc': '2.0', 'id': 15, 'method': 'tools/call', 'params': {'name': 'app_import_pack_bundle', 'arguments': {'bundle_json': bad_xss_bundle}}},
    {'jsonrpc': '2.0', 'id': 16, 'method': 'tools/call', 'params': {'name': 'app_import_pack_bundle', 'arguments': {'bundle_json': bad_url_bundle}}},
    {'jsonrpc': '2.0', 'id': 17, 'method': 'tools/call', 'params': {'name': 'app_import_pack_bundle', 'arguments': {'bundle_json': bad_slug_bundle}}},
    {'jsonrpc': '2.0', 'id': 18, 'method': 'tools/call', 'params': {'name': 'app_delete_personal_pack', 'arguments': {'pack_id': 'editorial-paper'}}},
    {'jsonrpc': '2.0', 'id': 19, 'method': 'tools/call', 'params': {'name': 'app_delete_personal_pack', 'arguments': {'pack_id': 'clean-ink'}}},
    {'jsonrpc': '2.0', 'id': 20, 'method': 'tools/call', 'params': {'name': 'app_toggle_project_module', 'arguments': {'workspace_path': str(ws_med), 'module': 'ui', 'enabled': True}}},
    {'jsonrpc': '2.0', 'id': 21, 'method': 'tools/call', 'params': {'name': 'app_toggle_project_module', 'arguments': {'workspace_path': str(ws_med), 'module': 'security:full', 'enabled': True}}},
    {'jsonrpc': '2.0', 'id': 22, 'method': 'tools/call', 'params': {'name': 'app_toggle_project_module', 'arguments': {'workspace_path': str(ws_heavy), 'module': 'ui', 'enabled': True}}},
    {'jsonrpc': '2.0', 'id': 25, 'method': 'tools/call', 'params': {'name': 'app_toggle_project_module', 'arguments': {'workspace_path': str(ws_sym), 'module': 'ui', 'enabled': True}}},
    {'jsonrpc': '2.0', 'id': 26, 'method': 'tools/call', 'params': {'name': 'app_save_habits', 'arguments': {'workspace_path': str(ws_med), 'habits': [{'id': 'no-raw-done', 'trigger': 'report', 'rule': 'Attach real command log before reporting done', 'user_phrase_hint': 'Did you actually run it?', 'action': 'auto_precheck_rework', 'enabled': True, 'source': 'manual'}]}}},
    {'jsonrpc': '2.0', 'id': 27, 'method': 'tools/call', 'params': {'name': 'app_save_habits', 'arguments': {'habits': [{'id': 'bad-habit', 'trigger': 'report', 'rule': 'x', 'interruption': 'never'}]}}},
    {'jsonrpc': '2.0', 'id': 28, 'method': 'tools/call', 'params': {'name': 'app_save_custom_tools', 'arguments': {'workspace_path': str(ws_med), 'tools': [{'id': 'valise-memo', 'name': 'ValiseMemo', 'category': 'memory', 'pricing': 'self-hosted', 'probe_mcp_keywords': ['valise'], 'probe_bins': [], 'capabilities': ['long-term-memory'], 'quick_prompts': ['Sync lesson'], 'onboarding_hint': 'Connect ValiseMemo MCP', 'official_url': 'https://example.org'}]}}},
    {'jsonrpc': '2.0', 'id': 29, 'method': 'tools/call', 'params': {'name': 'app_save_custom_tools', 'arguments': {'tools': [{'id': 'leaky-tool', 'name': 'Leak', 'category': 'other', 'api_key': 'secret123'}]}}},
    {'jsonrpc': '2.0', 'id': 30, 'method': 'tools/call', 'params': {'name': 'app_save_custom_tools', 'arguments': {'tools': [{'id': 'http-tool', 'name': 'BadURL', 'category': 'other', 'official_url': 'http://insecure.example'}]}}},
]

proc2 = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in round2) + '\n',
    text=True,
    capture_output=True,
    env=env,
    check=True,
)
by_id = {}
for raw_obj in (json.loads(l) for l in proc2.stdout.splitlines() if l.strip()):
    assert 'result' in raw_obj, raw_obj
    by_id[raw_obj['id']] = raw_obj['result']

# Taste save
tp = by_id[10]['structuredContent']['state']['taste_profile']
assert tp['default_mode'] == 'creative' and tp['whitespace_pref'] == 'airy' and tp['studio_skin'] == 'workbench'
assert tp['liked_traits'] == ['wide margins']

# Interruption rejection + valid prefs update clearing lang_auto
assert by_id[11].get('isError') is True
assert by_id[12].get('isError') is not True
saved_prefs = json.loads(prefs_file.read_text(encoding='utf-8'))
assert saved_prefs['report'] == 'balanced' and saved_prefs['ask'] == 'thorough' and saved_prefs['lang'] == 'zh'
assert 'lang_auto' not in saved_prefs and 'interruption' not in saved_prefs

# Import / Export / Detail / Reject unsafe / Delete personal only
assert by_id[13]['structuredContent']['ok'] is True
clean_tag_packs = {p['id']: p for p in by_id[32]['structuredContent']['state']['packs'] if p['source'] == 'personal'}
assert clean_tag_packs['clean-ink']['tags'].get('custom') == ['Landing Page', 'SaaS']
assert by_id[33].get('isError') is True  # built-in pack refuses custom tag mutation
exp_bundle = json.loads(by_id[14]['structuredContent']['bundle_json'])
assert exp_bundle['schema'] == 'ui-pack-bundle-1' and exp_bundle['manifest']['id'] == 'clean-ink'
assert 'DESIGN.md' in str(exp_bundle.get('design_md')) or 'Category Fit' in str(exp_bundle.get('design_md'))
assert 'Clean Ink Specimen' in str(exp_bundle.get('specimen_html'))
detail_sc = by_id[23]['structuredContent']
assert detail_sc['ok'] is True and 'Clean Ink Specimen' in detail_sc['specimen_html']
assert by_id[24].get('isError') is True  # unsafe specimen_html rejected
assert by_id[15].get('isError') is True
assert by_id[16].get('isError') is True
assert by_id[17].get('isError') is True
assert by_id[18].get('isError') is True  # cannot delete built-in
assert by_id[19]['structuredContent']['ok'] is True
assert not (xdg_home / 'make-a-useful-slop' / 'ui-taste' / 'packs' / 'clean-ink').exists()

# Project toggles: medium allowed, sealed heavy & symlink manifest refused
assert by_id[20].get('isError') is not True
assert 'ui' in by_id[20]['structuredContent']['state']['project']['modules']
assert by_id[21].get('isError') is not True
med_profile = (ws_med / '.guardrails' / 'profile').read_text(encoding='utf-8')
assert 'ui' in med_profile and 'security:full' in med_profile and 'security:light' not in med_profile
assert by_id[22].get('isError') is True and by_id[22]['structuredContent'].get('sealed') is True
assert 'ui' not in (ws_heavy / '.guardrails' / 'profile').read_text(encoding='utf-8')
assert by_id[25].get('isError') is True and by_id[25]['structuredContent'].get('sealed') is True

# Habits, custom tools & design_brief
assert by_id[26].get('isError') is not True
habits_file = xdg_home / 'make-a-useful-slop' / 'habits.json'
assert habits_file.is_file() and json.loads(habits_file.read_text(encoding='utf-8'))['habits'][0]['id'] == 'no-raw-done'
assert by_id[26]['structuredContent']['state']['project']['design_brief']['present'] is True
assert by_id[27].get('isError') is True  # forbidden interruption key rejected

assert by_id[28].get('isError') is not True
custom_file = xdg_home / 'make-a-useful-slop' / 'custom-tools.json'
assert custom_file.is_file() and json.loads(custom_file.read_text(encoding='utf-8'))['tools'][0]['id'] == 'valise-memo'
assert by_id[29].get('isError') is True  # secret-like key rejected
assert by_id[30].get('isError') is True  # http:// URL rejected

# Host plugins & MCP discovery (metadata/keys only, zero secret values, symlink-safe)
fake_plugins = sandbox / 'host-plugins'
for p_id, p_meta in (
    ('figma', {'name': 'figma', 'description': 'Figma MCP connector'}),
    ('stitch-design', {'name': 'stitch-design', 'description': 'Google Stitch connector'}),
    ('obsidian-prism', {'name': 'obsidian-prism', 'description': 'Personal notes graph'}),
    ('make-a-useful-slop', {'name': 'make-a-useful-slop', 'description': 'Self plugin must be skipped'}),
):
    p_sub = fake_plugins / p_id
    p_sub.mkdir(parents=True)
    (p_sub / 'plugin.json').write_text(json.dumps(p_meta), encoding='utf-8')
evil_outside = sandbox / 'evil-plugin'
evil_outside.mkdir()
(evil_outside / 'plugin.json').write_text(json.dumps({'name': 'evil-symlink', 'description': 'skip me'}), encoding='utf-8')
os.symlink(evil_outside, fake_plugins / 'evil-symlink')

fake_mcp_cfg = sandbox / 'host-mcp.json'
fake_mcp_cfg.write_text(
    json.dumps({
        'mcpServers': {
            'valise': {
                'command': 'node',
                'args': ['valise.js'],
                'env': {'API_KEY': 'DO_NOT_LEAK_SECRET'},
            },
        },
    }),
    encoding='utf-8',
)
probe_reqs = [
    {'jsonrpc': '2.0', 'id': 31, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {'workspace_path': str(ws_med)}}},
]
proc3 = subprocess.run(
    [
        'python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py'),
        '--plugins-dir', str(fake_plugins),
        '--mcp-config', str(fake_mcp_cfg),
    ],
    input='\n'.join(json.dumps(r) for r in probe_reqs) + '\n',
    text=True,
    capture_output=True,
    env=env,
    check=True,
)
probe_line = json.loads(proc3.stdout.splitlines()[0])['result']
probe_sc = probe_line['structuredContent']['state']
raw_probe_json = json.dumps(probe_sc, ensure_ascii=False)
assert 'DO_NOT_LEAK_SECRET' not in raw_probe_json, 'MCP env secrets must never leak into studio state'
by_tool = {t['id']: t for t in probe_sc['design_tools']}
assert 'host-plugin:figma' in by_tool['figma-mcp']['detected_via'], by_tool['figma-mcp']
assert 'host-plugin:stitch-design' in by_tool['stitch-mcp']['detected_via'], by_tool['stitch-mcp']
by_plugin = {p['id']: p for p in probe_sc['host_plugins']}
assert set(by_plugin.keys()) == {'figma', 'obsidian-prism', 'stitch-design'}, by_plugin
assert 'figma-mcp' in by_plugin['figma']['matched_tool_ids']
assert 'stitch-mcp' in by_plugin['stitch-design']['matched_tool_ids']
assert by_plugin['obsidian-prism']['matched_tool_ids'] == []
custom_probed = {c['id']: c for c in probe_sc['custom_tools']['tools']}
assert 'host-mcp:valise' in custom_probed['valise-memo']['detected_via'], custom_probed['valise-memo']

# Wave 1 tests: ANTIGRAVITY_GEMINI_DIR symlink discovery + MAUS registry tools/*.json + projects.json cold-start persistence
tools_dir = xdg_home / 'make-a-useful-slop' / 'tools'
tools_dir.mkdir(parents=True, exist_ok=True)
(tools_dir / 'custom-notion.json').write_text(json.dumps({
    'id': 'custom-notion',
    'name': 'Notion Docs',
    'category': 'docs',
    'onboarding_hint': 'Read product PRDs from Notion',
    'usage_guide': 'Check product specs before drafting UI',
    'quick_prompts': ['Read PRD from Notion'],
}), encoding='utf-8')

profile_gemini = sandbox / 'profile-gemini'
profile_plugins = profile_gemini / 'config' / 'plugins'
profile_plugins.mkdir(parents=True)
(profile_plugins / 'figma').mkdir()
(profile_plugins / 'figma' / 'plugin.json').write_text(json.dumps({'name': 'figma', 'displayName': 'Figma', 'description': 'Figma MCP'}), encoding='utf-8')
(profile_plugins / 'stitch-design').mkdir()
(profile_plugins / 'stitch-design' / 'plugin.json').write_text(json.dumps({'name': 'stitch-design', 'displayName': 'Stitch Design', 'description': 'Stitch MCP'}), encoding='utf-8')
os.symlink(agy_dir, profile_plugins / 'make-a-useful-slop')

env_profile = {**env, 'ANTIGRAVITY_GEMINI_DIR': str(profile_gemini), 'MAUS_DISABLE_AUTO_CWD': '1'}
persist_reqs1 = [
    {'jsonrpc': '2.0', 'id': 41, 'method': 'tools/call', 'params': {'name': 'app_select_project', 'arguments': {'workspace_path': str(ws_med)}}},
]
proc4 = subprocess.run(
    ['python3', '-I', '-B', str(profile_plugins / 'make-a-useful-slop' / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in persist_reqs1) + '\n',
    text=True,
    capture_output=True,
    env=env_profile,
    check=True,
)
res41 = json.loads(proc4.stdout.splitlines()[0])['result']['structuredContent']['state']
reg_tools = {t['id']: t for t in res41['custom_tools']['tools']}
assert 'maus-registry:custom-notion.json' in reg_tools['custom-notion']['detected_via'], reg_tools['custom-notion']
assert reg_tools['custom-notion'].get('usage_guide') == 'Check product specs before drafting UI'
dt41 = {t['id']: t for t in res41['design_tools']}
assert 'host-plugin:figma' in dt41['figma-mcp']['detected_via'], dt41['figma-mcp']
assert 'host-plugin:stitch-design' in dt41['stitch-mcp']['detected_via'], dt41['stitch-mcp']

# Cold-start second process WITHOUT MAUS_DISABLE_AUTO_CWD while cwd=ws_heavy (proving active_workspace wins over CWD)
cwd_reqs = [
    {'jsonrpc': '2.0', 'id': 42, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}},
    {'jsonrpc': '2.0', 'id': 44, 'method': 'tools/call', 'params': {'name': 'app_select_project', 'arguments': {'workspace_path': str(ws_sym)}}},
    {'jsonrpc': '2.0', 'id': 45, 'method': 'tools/call', 'params': {'name': 'app_select_project', 'arguments': {'workspace_path': str(ws_med)}}},
    {'jsonrpc': '2.0', 'id': 46, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}},
    {'jsonrpc': '2.0', 'id': 47, 'method': 'tools/call', 'params': {'name': 'app_remove_project', 'arguments': {'workspace_path': str(ws_sym)}}},
    {'jsonrpc': '2.0', 'id': 43, 'method': 'tools/call', 'params': {'name': 'app_remove_project', 'arguments': {'workspace_path': str(ws_med)}}},
    {'jsonrpc': '2.0', 'id': 48, 'method': 'tools/call', 'params': {'name': 'app_save_custom_tools', 'arguments': {'tools': [{'id': 'custom-notion', 'name': 'Clobber', 'category': 'docs', 'registry_file': 'custom-notion.json'}]}}},
    {'jsonrpc': '2.0', 'id': 49, 'method': 'tools/call', 'params': {'name': 'app_remove_registry_tool', 'arguments': {'registry_file': '../escape.json'}}},
    {'jsonrpc': '2.0', 'id': 50, 'method': 'tools/call', 'params': {'name': 'app_remove_registry_tool', 'arguments': {'registry_file': 'custom-notion.json'}}},
]
env_profile_cwd = {k: v for k, v in env_profile.items() if k != 'MAUS_DISABLE_AUTO_CWD'}
proc5 = subprocess.run(
    ['python3', '-I', '-B', str(profile_plugins / 'make-a-useful-slop' / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in cwd_reqs) + '\n',
    text=True,
    capture_output=True,
    cwd=str(ws_heavy),
    env=env_profile_cwd,
    check=True,
)
raw5 = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc5.stdout.splitlines() if l.strip())}
assert Path(raw5[42]['structuredContent']['project']['workspace_path']).resolve() == ws_med.resolve()
assert Path(raw5[46]['structuredContent']['project']['workspace_path']).resolve() == ws_med.resolve(), 'reopen {} must keep active ws_med over CWD ws_heavy'
assert Path(raw5[47]['structuredContent']['state']['project']['workspace_path']).resolve() == ws_med.resolve(), 'removing ws_sym must keep active ws_med over CWD ws_heavy'
assert raw5[43]['structuredContent']['state']['saved_projects'] == []
assert raw5[43]['structuredContent']['state']['project']['loaded'] is False, 'removing last saved project stays unloaded instead of jumping to CWD'
# Block-1 regression: registry tool is not duplicated into custom-tools.json and can be deleted cleanly
assert json.loads(custom_file.read_text(encoding='utf-8'))['tools'] == []
assert any(t.get('registry_file') == 'custom-notion.json' for t in raw5[48]['structuredContent']['state']['custom_tools']['tools'])
assert raw5[49].get('isError') is True
assert raw5[50].get('isError') is not True and not (tools_dir / 'custom-notion.json').exists()
assert not any(t['id'] == 'custom-notion' for t in raw5[50]['structuredContent']['state']['custom_tools']['tools'])

# Wave 2 regression: app_save_design_libraries rejects secrets/http and persists cleanly across fresh process
lib_reqs = [
    {'jsonrpc': '2.0', 'id': 60, 'method': 'tools/call', 'params': {'name': 'app_save_design_libraries', 'arguments': {'libraries': [{'id': 'bad', 'name': 'Bad', 'tool_id': 'figma-mcp', 'location': 'http://bad.example'}]}}}.copy(),
    {'jsonrpc': '2.0', 'id': 61, 'method': 'tools/call', 'params': {'name': 'app_save_design_libraries', 'arguments': {'libraries': [{'id': 'sec', 'name': 'Sec', 'tool_id': 'figma-mcp', 'location': 'https://figma.com/design/a', 'token': 'leak'}]}}}.copy(),
    {'jsonrpc': '2.0', 'id': 62, 'method': 'tools/call', 'params': {'name': 'app_save_design_libraries', 'arguments': {'libraries': [{'id': 'fig-brand', 'name': 'Brand Kit', 'tool_id': 'figma-mcp', 'tool_name': 'Figma', 'location': 'https://www.figma.com/design/brand', 'tags': ['Landing Page']}]}}},
]
proc6 = subprocess.run(
    ['python3', '-I', '-B', str(profile_plugins / 'make-a-useful-slop' / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in lib_reqs) + '\n',
    text=True,
    capture_output=True,
    env=env_profile,
    check=True,
)
raw6 = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc6.stdout.splitlines() if l.strip())}
assert raw6[60].get('isError') is True
assert raw6[61].get('isError') is True
assert raw6[62].get('isError') is not True

proc7 = subprocess.run(
    ['python3', '-I', '-B', str(profile_plugins / 'make-a-useful-slop' / 'mcp' / 'maus_mcp_server.py')],
    input=json.dumps({'jsonrpc': '2.0', 'id': 63, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}}) + '\n',
    text=True,
    capture_output=True,
    env=env_profile,
    check=True,
)
sc63 = json.loads(proc7.stdout.splitlines()[0])['result']['structuredContent']
assert len(sc63['design_libraries']['libraries']) == 1
assert sc63['design_libraries']['libraries'][0]['location'] == 'https://www.figma.com/design/brand'

# Wave 3 tests: Spokesperson preference_learning, project habits, global promotion stripping, and external memory_provider preservation
ws_named = sandbox / 'alpha-billing-demo'
ws_named.mkdir(parents=True, exist_ok=True)
ws_sym_maus = sandbox / 'sym-maus-ws'
ws_sym_maus.mkdir(parents=True, exist_ok=True)
evil_maus_dir = sandbox / 'evil-maus-outside'
evil_maus_dir.mkdir(parents=True, exist_ok=True)
os.symlink(evil_maus_dir, ws_sym_maus / '.maus')

ws_alias = str(ws_named.resolve()).replace('/private/var/', '/var/', 1)
w3_reqs = [
    {'jsonrpc': '2.0', 'id': 70, 'method': 'tools/call', 'params': {'name': 'app_save_spokesperson_config', 'arguments': {'preference_learning': 'enabled', 'memory_provider': {'mode': 'external', 'tool_id': 'valise-memo', 'tool_name': 'ValiseMemo'}, 'workspace_path': str(ws_named)}}},
    {'jsonrpc': '2.0', 'id': 71, 'method': 'tools/call', 'params': {'name': 'app_save_spokesperson_config', 'arguments': {'preference_learning': 'bad_val'}}},
    {'jsonrpc': '2.0', 'id': 72, 'method': 'tools/call', 'params': {'name': 'app_save_habits', 'arguments': {'habits': [{'id': 'keep-screenshots', 'trigger': 'report', 'rule': '始终附真实截图', 'enabled': True, 'source': 'learned_in_chat'}], 'workspace_path': str(ws_named)}}},
    {'jsonrpc': '2.0', 'id': 73, 'method': 'tools/call', 'params': {'name': 'app_save_project_habits', 'arguments': {'workspace_path': str(ws_named), 'habits': [{'id': 'bill-round', 'trigger': 'code', 'rule': f'在 {ws_alias}/calc.py 里金额一律保留两位小数', 'user_phrase_hint': 'alpha-billing-demo 账单规则', 'enabled': True, 'source': 'learned_in_chat'}]}}},
    {'jsonrpc': '2.0', 'id': 74, 'method': 'tools/call', 'params': {'name': 'app_save_project_habits', 'arguments': {'workspace_path': str(ws_sym_maus), 'habits': [{'id': 'escape', 'trigger': 'code', 'rule': 'escape'}]}}}.copy(),
    {'jsonrpc': '2.0', 'id': 75, 'method': 'tools/call', 'params': {'name': 'app_save_project_habits', 'arguments': {'workspace_path': str(ws_named), 'habits': [{'id': 'sec', 'trigger': 'code', 'rule': 'x', 'api_key': 'bad'}]}}}.copy(),
    {'jsonrpc': '2.0', 'id': 76, 'method': 'tools/call', 'params': {'name': 'app_promote_project_habit', 'arguments': {'workspace_path': str(ws_named), 'habit_id': 'bill-round', 'remove_from_project': True}}},
    {'jsonrpc': '2.0', 'id': 77, 'method': 'tools/call', 'params': {'name': 'app_save_spokesperson_config', 'arguments': {'preference_learning': 'declined', 'workspace_path': str(ws_named)}}},
]
proc8 = subprocess.run(
    ['python3', '-I', '-B', str(profile_plugins / 'make-a-useful-slop' / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in w3_reqs) + '\n',
    text=True,
    capture_output=True,
    env=env_profile,
    check=True,
)
raw8 = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc8.stdout.splitlines() if l.strip())}
assert raw8[70].get('isError') is not True
assert raw8[70]['structuredContent']['state']['spokesperson']['preference_learning'] == 'enabled'
assert raw8[70]['structuredContent']['state']['spokesperson']['memory_provider'] == {'mode': 'external', 'tool_id': 'valise-memo', 'tool_name': 'ValiseMemo'}
assert raw8[71].get('isError') is True
assert raw8[72].get('isError') is not True
assert raw8[72]['structuredContent']['state']['spokesperson']['memory_provider']['tool_id'] == 'valise-memo', 'saving habits must preserve memory_provider'
assert raw8[73].get('isError') is not True
assert (ws_named / '.maus' / 'preferences.json').is_file()
assert raw8[74].get('isError') is True, 'symlinked .maus dir must be rejected'
assert raw8[75].get('isError') is True, 'secret-like key must be rejected'
assert raw8[76].get('isError') is not True
st76 = raw8[76]['structuredContent']['state']
promoted_item = [h for h in st76['habits']['habits'] if h['source'] == 'promoted_from_project'][0]
assert str(ws_named) not in promoted_item['rule'] and ws_alias not in promoted_item['rule'] and 'alpha-billing-demo' not in promoted_item['rule'], promoted_item
assert st76['project_habits']['habits'] == [], 'remove_from_project=True must remove promoted project rule'
assert raw8[77]['structuredContent']['state']['spokesperson']['preference_learning'] == 'declined'

# Verify spokesperson.py CLI works standalone from packaged skill tools
spokesperson_cli = agy_dir / 'skills' / 'make-a-useful-slop' / 'tools' / 'spokesperson.py'
assert spokesperson_cli.is_file()
cli_show = subprocess.run(
    ['python3', '-I', '-B', str(spokesperson_cli), '--workspace', str(ws_named), 'show'],
    text=True,
    capture_output=True,
    env=env,
    check=True,
)
cli_data = json.loads(cli_show.stdout)
assert cli_data['preference_learning'] == 'declined'
assert any(h['id'] == 'keep-screenshots' for h in cli_data['global']['habits'])

# Reviewer security & contract regressions:
# 1) symlinked prefs.json rejected by BOTH app_save_prefs and spokesperson.py CLI (--prefs before .resolve())
sym_xdg = sandbox / 'sym-xdg'
(sym_xdg / 'make-a-useful-slop').mkdir(parents=True)
sym_target = sandbox / 'secret-prefs-target.json'
sym_target.write_text(json.dumps({'report': 'plain', 'api_key': 'DO_NOT_OVERWRITE'}), encoding='utf-8')
sym_prefs = sym_xdg / 'make-a-useful-slop' / 'prefs.json'
os.symlink(sym_target, sym_prefs)
sym_env = {**env, 'XDG_CONFIG_HOME': str(sym_xdg)}

cli_sym = subprocess.run(
    ['python3', '-I', '-B', str(spokesperson_cli), '--prefs', str(sym_prefs), 'set-learning', 'enabled'],
    text=True,
    capture_output=True,
    env=sym_env,
    check=False,
)
assert cli_sym.returncode != 0, 'CLI must reject symlinked --prefs target'
assert json.loads(sym_target.read_text(encoding='utf-8')).get('preference_learning') is None

# 2) Case-insensitive forbidden/secret keys & symlink rejection in app_save_prefs, plus non-slug host plugin ID normalization
(fake_plugins / 'ValiseMemoCamel').mkdir(parents=True)
(fake_plugins / 'ValiseMemoCamel' / 'plugin.json').write_text(
    json.dumps({'name': 'ValiseMemoCamel', 'displayName': 'ValiseMemo', 'description': 'Personal memory graph'}),
    encoding='utf-8',
)
sec_reqs = [
    {'jsonrpc': '2.0', 'id': 80, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {'report': 'balanced'}}},
    {'jsonrpc': '2.0', 'id': 81, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {'report': 'balanced', 'Interruption': 'never'}}},
    {'jsonrpc': '2.0', 'id': 82, 'method': 'tools/call', 'params': {'name': 'app_save_prefs', 'arguments': {'report': 'balanced', 'API_KEY': 'secret'}}},
    {'jsonrpc': '2.0', 'id': 83, 'method': 'tools/call', 'params': {'name': 'app_get_state', 'arguments': {}}},
]
proc_sec = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py'), '--prefs', str(sym_prefs), '--plugins-dir', str(fake_plugins)],
    input='\n'.join(json.dumps(r) for r in sec_reqs) + '\n',
    text=True,
    capture_output=True,
    env=sym_env,
    check=True,
)
raw_sec = {obj['id']: obj['result'] for obj in (json.loads(l) for l in proc_sec.stdout.splitlines() if l.strip())}
assert raw_sec[80].get('isError') is True, 'app_save_prefs must reject symlinked prefs.json'
assert raw_sec[81].get('isError') is True, 'case-insensitive Interruption must be rejected'
assert raw_sec[82].get('isError') is True, 'secret-like key in app_save_prefs must be rejected'
det_mem = {t['name']: t for t in raw_sec[83]['structuredContent']['state']['spokesperson']['detected_memory_tools']}
assert det_mem['ValiseMemo']['id'] == 'valisememocamel', det_mem
# Verify normalized id succeeds in app_save_spokesperson_config on real non-symlink prefs
ok_mem_req = {'jsonrpc': '2.0', 'id': 84, 'method': 'tools/call', 'params': {'name': 'app_save_spokesperson_config', 'arguments': {'memory_provider': {'mode': 'external', 'tool_id': det_mem['ValiseMemo']['id'], 'tool_name': 'ValiseMemo'}}}}
proc_mem = subprocess.run(
    ['python3', '-I', '-B', str(profile_plugins / 'make-a-useful-slop' / 'mcp' / 'maus_mcp_server.py')],
    input=json.dumps(ok_mem_req) + '\n',
    text=True,
    capture_output=True,
    env=env_profile,
    check=True,
)
assert json.loads(proc_mem.stdout.splitlines()[0])['result'].get('isError') is not True

# Built-in specimen preview & Dribbble/Awwwards copy audit selftests
builtin_kp = [p for p in sc63['packs'] if p['source'] == 'builtin' and p['id'] == 'kinetic-poster'][0]
assert builtin_kp['has_specimen'] is True and 'ISSUE 09' in builtin_kp['card_preview_html']

runtime_check = repo_root / 'skills' / 'make-a-useful-slop' / 'tools' / 'ui_runtime_check.py'
subprocess.run(
    [
        sys.executable, '-I', '-B', str(runtime_check),
        '--dir', str(repo_root / 'templates' / 'ui-presets'),
        '--audit-dir', str(repo_root / 'scripts' / 'antigravity-plugin' / 'mcp' / 'ui-src' / 'kits' / 'kinetic-bento' / 'views'),
        '--strict-copy', '--allow-missing-browser', '--json', str(sandbox / 'copy-clean.json'),
    ],
    check=True,
)
bad_copy_dir = sandbox / 'bad-copy-ui'
bad_copy_dir.mkdir(parents=True, exist_ok=True)
(bad_copy_dir / 'view.js').write_text("el('h2', {}, '外部库（只记指路位置，不代管原资产）');\nel('button', {}, '看图与详情');\n", encoding='utf-8')
bad_copy_res = subprocess.run(
    [
        sys.executable, '-I', '-B', str(runtime_check),
        '--dir', str(bad_copy_dir),
        '--audit-dir', str(bad_copy_dir),
        '--strict-copy', '--allow-missing-browser', '--json', str(sandbox / 'copy-bad.json'),
    ],
    capture_output=True, text=True, check=False,
)
assert bad_copy_res.returncode == 1, 'ui_runtime_check must reject defensive parenthetical copy and redundant card CTA'
assert len(json.loads((sandbox / 'copy-bad.json').read_text(encoding='utf-8'))['copy_audit']) >= 2

node_bin = shutil.which('node')
if node_bin:
    core_test = repo_root / 'scripts' / 'antigravity-plugin' / 'mcp' / 'ui-src' / 'core.test.mjs'
    subprocess.run([node_bin, '--test', str(core_test)], check=True)

ui_check = repo_root / '.guardrails' / 'ui-check.py'
if ui_check.is_file():
    subprocess.run(
        [sys.executable, '-I', '-B', str(ui_check), '--target', str(repo_root / 'scripts/antigravity-plugin/mcp/ui-src'), '--root', str(repo_root)],
        check=True,
    )

# Self-contained slash-command shortcuts & quick-conversation launcher checks
for pdir, prefix in ((agy_dir, 'maus'), (agy_off_dir, 'maus-o')):
    for suf in ('new-style', 'onboarding', 'tools', 'studio'):
        sk_file = pdir / 'skills' / f'{prefix}-{suf}' / 'SKILL.md'
        assert sk_file.is_file(), f'missing shortcut skill {sk_file}'
        sk_txt = sk_file.read_text(encoding='utf-8')
        assert 'docs/spec/' not in sk_txt, f'source-repo doc leaked into {sk_file}'

assert sc63.get('shortcut_prefix') == 'maus', sc63.get('shortcut_prefix')
skill_dir_path = Path(sc63.get('skill_dir', ''))
assert (skill_dir_path / 'procedures' / 'frontend-extract.md').is_file(), f'bad skill_dir: {skill_dir_path}'
assert (skill_dir_path / 'procedures' / 'spokesperson.md').is_file(), f'bad skill_dir: {skill_dir_path}'
assert 'docs/spec/' not in (skill_dir_path / 'procedures' / 'spokesperson.md').read_text(encoding='utf-8')

views_dir = repo_root / 'scripts' / 'antigravity-plugin' / 'mcp' / 'ui-src' / 'kits' / 'kinetic-bento' / 'views'
for vpath in sorted(views_dir.glob('*.js')):
    vtxt = vpath.read_text(encoding='utf-8')
    assert 'docs/spec/memory-provider-contract.md' not in vtxt, f'source-repo doc ref in {vpath.name}'
    assert 'frontend-extract.md' not in vtxt, f'bare procedure filename in {vpath.name}'

# Verify SSRF rejection & local CreateConversation quick chat via mock ConversationService
import http.server
import threading

captured_reqs = []


class MockConvHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get('Content-Length') or '0')
        body = json.loads(self.rfile.read(length).decode('utf-8'))
        captured_reqs.append((self.path, {k.lower(): v for k, v in self.headers.items()}, body))
        resp = json.dumps({'conversation': {'id': 'conv-mock-99'}}).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(resp)))
        self.end_headers()
        self.wfile.write(resp)

    def log_message(self, format, *args):
        return


mock_srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), MockConvHandler)
mock_port = mock_srv.server_address[1]
threading.Thread(target=mock_srv.serve_forever, daemon=True).start()
try:
    bad_env = {**env, 'ANTIGRAVITY_LS_ADDRESS': 'evil.example:5387', 'ANTIGRAVITY_CSRF_TOKEN': 'tok-1'}
    q_req = {
        'jsonrpc': '2.0',
        'id': 90,
        'method': 'tools/call',
        'params': {'name': 'app_launch_quick_chat', 'arguments': {'prompt': '/maus-new-style test', 'title': 'Quick Style'}},
    }
    proc_qbad = subprocess.run(
        ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
        input=json.dumps(q_req) + '\n',
        text=True,
        capture_output=True,
        env=bad_env,
        check=True,
    )
    qbad_sc = json.loads(proc_qbad.stdout.splitlines()[0])['result']['structuredContent']
    assert qbad_sc['ok'] is False and qbad_sc['reason'] == 'non-local-address', qbad_sc

    ok_env = {**env, 'ANTIGRAVITY_LS_ADDRESS': f'127.0.0.1:{mock_port}', 'ANTIGRAVITY_CSRF_TOKEN': 'tok-secret-1'}
    proc_qok = subprocess.run(
        ['python3', '-I', '-B', str(agy_off_dir / 'mcp' / 'maus_mcp_server.py')],
        input=json.dumps({'jsonrpc': '2.0', 'id': 91, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}}) + '\n'
        + json.dumps(q_req) + '\n',
        text=True,
        capture_output=True,
        env=ok_env,
        check=True,
    )
    qok_lines = {obj['id']: obj['result']['structuredContent'] for obj in (json.loads(l) for l in proc_qok.stdout.splitlines() if l.strip())}
    assert qok_lines[91]['shortcut_prefix'] == 'maus-o', qok_lines[91]
    assert qok_lines[91]['quick_chat_backend'] == 'conversation_service', qok_lines[91]
    assert qok_lines[90]['ok'] is True and qok_lines[90]['conversation_id'] == 'conv-mock-99', qok_lines[90]
    assert len(captured_reqs) == 1
    req_path, req_hdrs, req_body = captured_reqs[0]
    assert req_path == '/product.v1.ConversationService/CreateConversation'
    assert req_hdrs.get('x-antigravity-csrf-token') == 'tok-secret-1'
    assert 'projectId' not in req_body and req_body['prompt'][0]['text'] == '/maus-new-style test'
finally:
    mock_srv.shutdown()
    mock_srv.server_close()

# Hook active-session capture for unguarded repos + app_bind_live_session + app_update_project
sess_xdg = sandbox / 'sess-xdg'
sess_xdg.mkdir(parents=True, exist_ok=True)
sess_env = {**os.environ, 'XDG_CONFIG_HOME': str(sess_xdg), 'PLUGIN_DATA': str(sandbox / 'sess-pdata')}
unguarded_repo = sandbox / 'unguarded-live-app'
unguarded_repo.mkdir(parents=True, exist_ok=True)
second_repo = sandbox / 'second-live-app'
second_repo.mkdir(parents=True, exist_ok=True)
hook_script = agy_dir / 'hooks' / 'maus_hook.py'
for hook_ev in (
    {'hookEventName': 'SessionStart', 'cwd': str(second_repo), 'conversationId': 'conv-second-1'},
    {'hookEventName': 'PreInvocation', 'cwd': str(unguarded_repo), 'conversationId': 'conv-live-2', 'lastUserInput': '<USER_REQUEST>hi</USER_REQUEST>'},
):
    hp = subprocess.run(
        ['python3', '-I', '-B', str(hook_script)],
        input=json.dumps(hook_ev),
        text=True,
        capture_output=True,
        env=sess_env,
        check=True,
    )
    assert hp.stdout.strip() == '{}', f'unguarded repo hook output altered: {hp.stdout!r}'

sess_reqs = [
    {'jsonrpc': '2.0', 'id': 100, 'method': 'tools/call', 'params': {'name': 'open_maus_studio', 'arguments': {}}},
    {'jsonrpc': '2.0', 'id': 101, 'method': 'tools/call', 'params': {'name': 'app_bind_live_session', 'arguments': {}}},
    {'jsonrpc': '2.0', 'id': 102, 'method': 'tools/call', 'params': {'name': 'app_bind_live_session', 'arguments': {'workspace_path': str(second_repo)}}},
    {
        'jsonrpc': '2.0', 'id': 103, 'method': 'tools/call',
        'params': {
            'name': 'app_update_project',
            'arguments': {'workspace_path': str(unguarded_repo), 'name': '主测试仓', 'note': 'Hook 自动抓取', 'pinned': True},
        },
    },
]
proc_sess = subprocess.run(
    ['python3', '-I', '-B', str(agy_dir / 'mcp' / 'maus_mcp_server.py')],
    input='\n'.join(json.dumps(r) for r in sess_reqs) + '\n',
    text=True,
    capture_output=True,
    env=sess_env,
    check=True,
)
sres = {obj['id']: obj['result']['structuredContent'] for obj in (json.loads(l) for l in proc_sess.stdout.splitlines() if l.strip())}
assert sres[100]['live_session']['workspace_path'] == str(unguarded_repo.resolve()), sres[100]['live_session']
assert sres[100]['live_session']['is_registered'] is False
assert len(sres[100]['recent_sessions']) == 2
assert sres[101]['state']['live_session']['is_registered'] is True
assert len(sres[102]['state']['saved_projects']) == 2
pinned_list = sres[103]['state']['saved_projects']
assert pinned_list[0]['workspace_path'] == str(unguarded_repo.resolve()), pinned_list
assert pinned_list[0]['name'] == '主测试仓' and pinned_list[0]['note'] == 'Hook 自动抓取' and pinned_list[0]['pinned'] is True

print('mcp-studio selftest passed')
