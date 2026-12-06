const SAMPLE_DOSSIER_SPECIMEN = `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>
:root{--ui-bg:#f6f4ec;--ui-surface:#ffffff;--ui-surface-muted:#ebe6d7;--ui-border:#141413;--ui-text:#141413;--ui-text-muted:#4b4942;--ui-accent:#d9381e;--ui-accent-contrast:#fffdf7}
*{box-sizing:border-box}
body{margin:0;padding:24px;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:var(--ui-bg);color:var(--ui-text)}
.demo-wrap{border:2px solid var(--ui-border);background:var(--ui-surface);padding:20px;display:flex;flex-direction:column;gap:14px}
.demo-bar{display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid var(--ui-border);padding-bottom:10px}
.demo-split{display:grid;grid-template-columns:1.3fr 1fr;gap:14px}
.demo-panel{border:1.5px solid var(--ui-border);background:var(--ui-surface-muted);padding:14px}
.demo-btn{display:inline-block;background:var(--ui-accent);color:var(--ui-accent-contrast);padding:8px 14px;font-weight:800;font-size:13px}
</style></head><body>
<section data-slide="showcase"><div class="demo-wrap"><div class="demo-bar"><strong>ISSUE 09 · EXHIBITION</strong><span>12.14 — 01.08</span></div><div class="demo-split"><div><h1 style="margin:0 0 8px;font-size:30px;line-height:1.1">活字、纸张与非对称版面</h1><p style="margin:0;color:var(--ui-text-muted)">三十位独立字体排印师的实验样张展</p></div><div class="demo-panel"><div style="font-size:28px;font-weight:800">142</div><div style="color:var(--ui-text-muted);font-size:12px">展出样张原件</div><div style="margin-top:10px"><span class="demo-btn">预约观展 →</span></div></div></div></div></section>
<section data-slide="workbench"><div class="demo-wrap"><strong>选择展票档位</strong><div style="display:grid;grid-template-columns:1fr 1fr;gap:10px"><div class="demo-panel"><strong>常规展票 · ¥68</strong></div><div class="demo-panel"><strong>工坊套票 · ¥128</strong></div></div><span class="demo-btn">确认席位</span></div></section>
<section data-slide="mobile"><div class="demo-wrap" style="max-width:360px;margin:0 auto"><strong>ISSUE 09 · GALLERY 04</strong><p style="margin:0;color:var(--ui-text-muted)">142 件展品 · 每日 10:00 开馆</p><span class="demo-btn" style="text-align:center">预约观展 →</span></div></section>
</body></html>`;

function buildMiniSpecimenDoc(title, sub, rowA, rowB, lightVars) {
  const vars = Object.entries(lightVars || {}).map(([k, v]) => `${k}:${v};`).join('');
  return `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>:root{${vars}}*{box-sizing:border-box}html,body{margin:0;width:1024px;height:768px;overflow:hidden;background:var(--ui-bg);color:var(--ui-text);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}.w{padding:44px 48px;display:flex;flex-direction:column;gap:24px}.top{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:2px solid var(--ui-border);padding-bottom:16px}.btn{background:var(--ui-accent);color:var(--ui-accent-contrast);padding:10px 18px;font-weight:800;border-radius:var(--ui-radius,4px)}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}.card{border:1.5px solid var(--ui-border);background:var(--ui-surface);padding:22px;border-radius:var(--ui-radius,4px)}</style></head><body><section data-slide="showcase"><div class="w"><div class="top"><div><div style="font-size:14px;color:var(--ui-text-muted)">${sub}</div><h1 style="margin:6px 0 0;font-size:38px">${title}</h1></div><span class="btn">开始记录</span></div><div class="grid"><div class="card"><strong style="font-size:20px">${rowA}</strong><p style="color:var(--ui-text-muted);margin:8px 0 0">本月已归档 14 条记录</p></div><div class="card"><strong style="font-size:20px">${rowB}</strong><p style="color:var(--ui-text-muted);margin:8px 0 0">对比度与字阶已校准</p></div></div></div></section></body></html>`;
}

export function createStandaloneAdapter() {
  const fixture = {
    version: '0.8.0-beta',
    title: 'MAUS Studio (独立预览)',
    prefs: { report: 'plain', ask: 'brief', lang: 'zh', lang_auto: false, preference_learning: 'unset', updated_at: '2026-12-05' },
    taste_profile: {
      schema: 'ui-taste-1',
      default_mode: 'creative',
      whitespace_pref: 'balanced',
      studio_skin: 'editorial',
      liked_traits: ['暖纸底配黑墨线', '390px 首屏不拥挤'],
      disliked_traits: ['四宫格假数据', '马卡龙渐变聊天风'],
      copy_voice: '大白话交代事实和原因，不讲空洞口号',
      updated_at: '2026-12-05',
    },
    habits: {
      schema: 'maus-habits-1',
      memory_provider: { mode: 'builtin', tool_id: '', tool_name: '' },
      habits: [
        {
          id: 'require-real-verify',
          trigger: 'report',
          rule: '没附实机截图或真实命令输出，不准汇报完成',
          user_phrase_hint: '我说「你真的跑过了吗」时立刻先补验证',
          action: 'auto_precheck_rework',
          enabled: true,
          source: 'captured_from_rejection',
        },
        {
          id: 'ban-scifi-copy',
          trigger: 'ui',
          rule: 'UI 标题与标签禁用「脉冲轨/矩阵/生态」等 AI 自造词',
          user_phrase_hint: '我说「文案像AI写的」时重写成日常人话',
          action: 'auto_precheck_rework',
          enabled: true,
          source: 'manual',
        },
      ],
      updated_at: '2026-12-05',
    },
    project_habits: {
      schema: 'maus-project-prefs-1',
      habits: [
        {
          id: 'keep-billing-decimal',
          trigger: 'code',
          rule: '账单金额在 my-app 结算模块一律保留两位小数，不做四舍五入偷懒',
          user_phrase_hint: '账单页计算规则',
          action: 'auto_precheck_rework',
          enabled: true,
          source: 'learned_in_chat',
        },
      ],
      updated_at: '2026-12-06',
    },
    spokesperson: {
      preference_learning: 'unset',
      memory_provider: { mode: 'builtin', tool_id: '', tool_name: '' },
      detected_memory_tools: [
        { id: 'valise-memo', name: 'ValiseMemo', source: 'custom', detected_via: ['custom-config'] },
      ],
      project_prefs_path: '/workspace/MakeAUsefulSlop/.maus/preferences.json',
    },
    custom_tools: {
      schema: 'maus-custom-tools-1',
      tools: [
        {
          id: 'valise-memo',
          name: 'ValiseMemo',
          category: 'memory',
          pricing: 'self-hosted',
          probe_mcp_keywords: ['valise'],
          probe_bins: [],
          capabilities: ['long-term-memory', 'cross-session-recall'],
          quick_prompts: ['把本次打回教训同步记入长期记忆'],
          onboarding_hint: '接入你的个人记忆 MCP 后，跨会话偏好交由 ValiseMemo 长期检索',
          official_url: 'https://github.com',
          detected_via: ['custom-config'],
        },
      ],
      updated_at: '2026-12-05',
    },
    host_plugins: [],
    design_libraries: { schema: 'maus-design-libraries-1', libraries: [], updated_at: '' },
    tools_registry_dir: '~/.config/make-a-useful-slop/tools',
    skill_dir: '',
    shortcut_prefix: 'maus',
    quick_chat_backend: '',
    saved_projects: [
      {
        workspace_path: '/workspace/MakeAUsefulSlop',
        name: 'MakeAUsefulSlop',
        last_used: '2026-12-06',
        pinned: false,
        note: '',
        exists: true,
        profile_exists: true,
        package_label: '标准',
        sealed: false,
      },
    ],
    live_session: {
      workspace_path: '/workspace/demo-next-app',
      name: 'demo-next-app',
      conversation_id: 'conv-demo-live',
      updated_at: '2026-12-06T22:00:00Z',
      is_registered: false,
    },
    recent_sessions: [
      {
        workspace_path: '/workspace/demo-next-app',
        name: 'demo-next-app',
        conversation_id: 'conv-demo-live',
        updated_at: '2026-12-06T22:00:00Z',
        is_registered: false,
      },
    ],
    active_workspace: '/workspace/MakeAUsefulSlop',
    design_tools: [
      {
        id: 'figma-mcp',
        name: 'Figma Official MCP',
        role: 'design_reader',
        pricing: 'freemium-quota-or-paid-seat',
        categories: ['workbench', 'ledger', 'landing', 'portfolio', 'reading'],
        capabilities: ['read-exact-tokens', 'read-layers', 'code-connect', 'community-kits'],
        best_for: '直读现有 Figma 文件或社区免费 UI Kit 的精准 Token 与图层结构',
        pitfall: '不要把截图强行画进 Figma 再读回代码',
        install_hint: '在插件市场启用官方 Figma 插件并登录账号',
        official_url: 'https://www.figma.com',
        detected_via: ['host-mcp'],
      },
      {
        id: 'penpot-mcp',
        name: 'Penpot Official MCP',
        role: 'canvas_open',
        pricing: 'open-source-free',
        license: 'MPL-2.0',
        categories: ['workbench', 'ledger', 'reading', 'landing', 'portfolio'],
        capabilities: ['read-tokens', 'write-canvas', 'self-host'],
        best_for: '100% 开源免费的 Web 画板，人与 AI 可双向协同读写布局',
        pitfall: '需先连接一个 Penpot 工作区实例',
        install_hint: '连接官方 Penpot MCP 服务并挂载工作区插件',
        official_url: 'https://penpot.app',
        detected_via: [],
      },
      {
        id: 'shadcn-mcp',
        name: 'shadcn/ui Official MCP',
        role: 'components_open',
        pricing: 'open-source-free',
        license: 'MIT',
        categories: ['workbench', 'ledger', 'reading', 'landing'],
        capabilities: ['accessible-primitives', 'component-registry', 'install-blocks'],
        best_for: '用成熟无障碍开源原语替代脆弱的手搓弹窗与表单',
        pitfall: '零框架纯 HTML 单文件项目可跳过',
        install_hint: 'npx shadcn@latest mcp',
        official_url: 'https://ui.shadcn.com',
        detected_via: [],
      },
    ],
    packs: [
      {
        id: 'kinetic-poster',
        name: 'Kinetic Poster',
        mode: 'creative',
        source: 'builtin',
        layout_archetype: 'asymmetric-poster',
        plain_summary: '未漂白纸底配锐利印刷黑墨与高对比强调色，0px 直角高辨识度。',
        color_rationale: '暖纸与炭黑让规则和数字极易扫读，朱红/青柠精准锁住主动作。',
        copy_voice: '直白交代事实和动作，禁空洞形容词。',
        tags: { category: ['landing', 'workbench'], surface: ['desktop-wide', 'side-pane-390'], vibe: ['expressive'] },
        not_for: ['温柔治愈系长篇阅读'],
        anti_slop: ['禁止四宫格平均分配 KPI', '禁止磨砂渐变卡片'],
        dials: { density: 5, variance: 9, motion: 5 },
        contrast_ok: true,
        contrast_issues: [],
        has_design: true,
        has_specimen: true,
        card_preview_html: SAMPLE_DOSSIER_SPECIMEN,
        tokens: {
          light: { '--ui-bg': '#f6f4ec', '--ui-surface': '#ffffff', '--ui-surface-muted': '#ebe6d7', '--ui-border': '#141413', '--ui-text': '#141413', '--ui-text-muted': '#4b4942', '--ui-accent': '#d9381e', '--ui-accent-contrast': '#fffdf7', '--ui-radius': '0px' },
          dark: { '--ui-bg': '#111110', '--ui-surface': '#1b1b18', '--ui-surface-muted': '#262520', '--ui-border': '#e8e3d3', '--ui-text': '#f6f4ec', '--ui-text-muted': '#beb8a6', '--ui-accent': '#c8f135', '--ui-accent-contrast': '#111110', '--ui-radius': '0px' },
        },
      },
      {
        id: 'editorial-paper',
        name: 'Editorial Paper',
        mode: 'standard',
        source: 'builtin',
        layout_archetype: 'single-column-ledger',
        plain_summary: '偏纸张阅读感的单栏记录页，宽边距配克制朱红重点。',
        color_rationale: '暖米纸底减少长看刺眼，朱红留给核心确认按钮。',
        copy_voice: '直白交代数字与动作，不用口号。',
        tags: { category: ['ledger', 'reading'], surface: ['desktop-wide', 'side-pane-390'], vibe: ['editorial'] },
        not_for: ['多栏监控墙', '夸张促销着陆页'],
        anti_slop: ['禁止 4 格堆砌', '禁止紫蓝渐变'],
        dials: { density: 4, variance: 7, motion: 2 },
        contrast_ok: true,
        contrast_issues: [],
        has_design: false,
        has_specimen: true,
        card_preview_html: buildMiniSpecimenDoc('十二月日常手账', 'VOL. 14 · 刊物账本', '本月结余 ¥12,480', '南山书店 · ¥168.00', { '--ui-bg': '#f7f3eb', '--ui-surface': '#fffdf8', '--ui-border': '#d5cbb8', '--ui-text': '#1c1917', '--ui-text-muted': '#57534e', '--ui-accent': '#9f2d20', '--ui-accent-contrast': '#fffdf8', '--ui-radius': '4px' }),
        tokens: {
          light: { '--ui-bg': '#f7f3eb', '--ui-surface': '#fffdf8', '--ui-surface-muted': '#efe8da', '--ui-border': '#d5cbb8', '--ui-text': '#1c1917', '--ui-text-muted': '#57534e', '--ui-accent': '#9f2d20', '--ui-accent-contrast': '#fffdf8', '--ui-radius': '4px' },
          dark: { '--ui-bg': '#171513', '--ui-surface': '#201d1a', '--ui-surface-muted': '#2a2621', '--ui-border': '#3d362f', '--ui-text': '#f3ede2', '--ui-text-muted': '#beb8a6', '--ui-accent': '#e06d58', '--ui-accent-contrast': '#171513', '--ui-radius': '4px' },
        },
      },
      {
        id: 'utilitarian-grid',
        name: 'Utilitarian Grid',
        mode: 'standard',
        source: 'builtin',
        layout_archetype: 'compact-workbench',
        plain_summary: '左索引条 + 宽表格工作台，为快速扫读与高频操作设计。',
        color_rationale: '冷灰底稳定衬托表格行，高对比钴蓝标出关键按钮。',
        copy_voice: '短动词按钮与精确报错。',
        tags: { category: ['workbench', 'ledger'], surface: ['desktop-wide', 'side-pane-390'], vibe: ['precision'] },
        not_for: ['长篇叙事文章', '纯品牌情绪展示'],
        anti_slop: ['禁止巨型欢迎横幅'],
        dials: { density: 8, variance: 3, motion: 1 },
        contrast_ok: true,
        contrast_issues: [],
        has_design: false,
        has_specimen: true,
        card_preview_html: buildMiniSpecimenDoc('构建与发布控制台', 'RELEASE OPS · v2.14', '健康度 99.4%', '待验收工单 14 项', { '--ui-bg': '#f1f3f5', '--ui-surface': '#ffffff', '--ui-border': '#b8c2ce', '--ui-text': '#111827', '--ui-text-muted': '#4b5563', '--ui-accent': '#1d4ed8', '--ui-accent-contrast': '#ffffff', '--ui-radius': '2px' }),
        tokens: {
          light: { '--ui-bg': '#f1f3f5', '--ui-surface': '#ffffff', '--ui-surface-muted': '#e5e9ef', '--ui-border': '#b8c2ce', '--ui-text': '#111827', '--ui-text-muted': '#4b5563', '--ui-accent': '#1d4ed8', '--ui-accent-contrast': '#ffffff', '--ui-radius': '2px' },
          dark: { '--ui-bg': '#0f1318', '--ui-surface': '#161b22', '--ui-surface-muted': '#1f2630', '--ui-border': '#303947', '--ui-text': '#e6edf3', '--ui-text-muted': '#9ca3af', '--ui-accent': '#60a5fa', '--ui-accent-contrast': '#0f1318', '--ui-radius': '2px' },
        },
      },
      {
        id: 'studio-bento-sample',
        name: 'Studio Bento Sample',
        mode: 'creative',
        source: 'personal',
        layout_archetype: 'functional-bento',
        plain_summary: '功能型 Bento 入口搭配 Editorial 与 Workbench 子页的个人提取样本。',
        color_rationale: '继承暖纸与墨线材料语言，主次通过字号落差和细边框区分。',
        copy_voice: '事实与操作直出，少修饰词。',
        tags: { category: ['workbench'], surface: ['desktop-wide', 'side-pane-390'], vibe: ['bento', 'editorial'] },
        not_for: ['纯全屏视觉大片'],
        anti_slop: ['禁止空洞 4 宫格假数字'],
        dials: { density: 6, variance: 7, motion: 4 },
        contrast_ok: true,
        contrast_issues: [],
        has_design: true,
        has_specimen: true,
        card_preview_html: SAMPLE_DOSSIER_SPECIMEN,
        tokens: {
          light: { '--ui-bg': '#f6f4ec', '--ui-surface': '#ffffff', '--ui-surface-muted': '#ebe6d7', '--ui-border': '#141413', '--ui-text': '#141413', '--ui-text-muted': '#4b4942', '--ui-accent': '#d9381e', '--ui-accent-contrast': '#fffdf7', '--ui-radius': '0px' },
          dark: { '--ui-bg': '#111110', '--ui-surface': '#1b1b18', '--ui-surface-muted': '#262520', '--ui-border': '#e8e3d3', '--ui-text': '#f6f4ec', '--ui-text-muted': '#beb8a6', '--ui-accent': '#c8f135', '--ui-accent-contrast': '#111110', '--ui-radius': '0px' },
        },
      },
    ],
    project: {
      loaded: true,
      workspace_path: '/workspace/MakeAUsefulSlop',
      profile_exists: true,
      package_label: '标准',
      preset: 'medium',
      modules: ['delivery', 'review', 'security:light', 'ui', 'prompt'],
      high_risk_paths: '',
      sealed: false,
      seal_reason: '',
      editable: true,
      frontend_pack: {
        present: true,
        path: 'docs/spec/03-frontend-pack.md',
        sections: {
          'Aesthetic Dials & Memorability': 'Creative mode · kinetic-poster ink-and-paper across 4 archetypes',
        },
      },
      design_brief: {
        present: true,
        path: 'docs/design/brief.md',
        title: 'Design Kickoff Brief — MAUS Studio',
        sections: {
          'Project & Package': 'MAUS Studio — harness-embedded centralized control center',
        },
      },
    },
  };

  function clone() {
    return JSON.parse(JSON.stringify(fixture));
  }

  return {
    isStandalone: true,
    async connect() {
      return clone();
    },
    async getState(workspacePath = '') {
      if (workspacePath && workspacePath !== fixture.project.workspace_path) {
        fixture.project.workspace_path = workspacePath;
      }
      return { ok: true, state: clone() };
    },
    async savePrefs(payload) {
      fixture.prefs = { ...fixture.prefs, ...payload, updated_at: '2026-12-05' };
      return { ok: true, state: clone() };
    },
    async saveTasteProfile(payload) {
      fixture.taste_profile = { ...fixture.taste_profile, ...payload, updated_at: '2026-12-05' };
      return { ok: true, state: clone() };
    },
    async saveHabits(habits) {
      fixture.habits = {
        schema: 'maus-habits-1',
        memory_provider: fixture.habits.memory_provider || { mode: 'builtin', tool_id: '', tool_name: '' },
        habits,
        updated_at: '2026-12-06',
      };
      return { ok: true, state: clone() };
    },
    async saveProjectHabits(workspacePath, habits) {
      if (!workspacePath) throw new Error('请先关联项目工作区');
      fixture.project_habits = {
        schema: 'maus-project-prefs-1',
        habits,
        updated_at: '2026-12-06',
      };
      return { ok: true, state: clone() };
    },
    async promoteProjectHabit({ habit_id, rule, user_phrase_hint, remove_from_project = false }) {
      const target = (fixture.project_habits?.habits || []).find((h) => h.id === habit_id);
      if (!target) throw new Error(`未找到项目偏好 "${habit_id}"`);
      const used = new Set((fixture.habits?.habits || []).map((h) => h.id));
      let newId = target.id;
      let idx = 2;
      while (used.has(newId)) {
        newId = `${target.id.slice(0, 34)}-${idx}`;
        idx += 1;
      }
      const nextRule = typeof rule === 'string' && rule.trim() ? rule.trim() : target.rule;
      const nextHint = typeof user_phrase_hint === 'string' ? user_phrase_hint.trim() : (target.user_phrase_hint || '');
      fixture.habits.habits = [
        ...(fixture.habits?.habits || []),
        { ...target, id: newId, rule: nextRule, user_phrase_hint: nextHint, source: 'promoted_from_project' },
      ];
      if (remove_from_project) {
        fixture.project_habits.habits = fixture.project_habits.habits.filter((h) => h.id !== habit_id);
      }
      return { ok: true, promoted_id: newId, state: clone() };
    },
    async saveSpokespersonConfig({ preference_learning, memory_provider }) {
      if (preference_learning) {
        fixture.prefs.preference_learning = preference_learning;
        fixture.spokesperson.preference_learning = preference_learning;
      }
      if (memory_provider) {
        const prov = memory_provider.mode === 'external'
          ? { mode: 'external', tool_id: memory_provider.tool_id || '', tool_name: memory_provider.tool_name || memory_provider.tool_id || '' }
          : { mode: 'builtin', tool_id: '', tool_name: '' };
        fixture.habits.memory_provider = prov;
        fixture.spokesperson.memory_provider = prov;
      }
      return { ok: true, state: clone() };
    },
    async saveCustomTools(tools) {
      fixture.custom_tools = { schema: 'maus-custom-tools-1', tools, updated_at: '2026-12-05' };
      return { ok: true, state: clone() };
    },
    async toggleProjectModule(_ws, mod, enabled) {
      const mods = fixture.project.modules;
      if (enabled) {
        const prefix = mod.split(':', 1)[0];
        fixture.project.modules = mods.filter((m) => m.split(':', 1)[0] !== prefix);
        if (mod === 'security:full' && !fixture.project.modules.includes('review')) {
          fixture.project.modules.push('review');
        }
        fixture.project.modules.push(mod);
      } else {
        fixture.project.modules = mods.filter((m) => m !== mod);
      }
      return { ok: true, state: clone() };
    },
    async getPackDetail(packId, source) {
      const matched = (fixture.packs || []).find((x) => x.id === packId && (!source || x.source === source))
        || (fixture.packs || []).find((x) => x.id === packId);
      if (matched?._detail) return { ok: true, pack_id: packId, ...matched._detail };
      if (packId === 'studio-bento-sample' || packId === 'kinetic-poster' || packId === 'editorial-paper' || packId === 'utilitarian-grid' || packId === 'warm-studio') {
        return {
          ok: true,
          pack_id: packId,
          design_md: '## Category Fit\nworkbench / side-pane-390\n## Spatial & Grid Ratios\nFunctional Bento hub + 780px Editorial prefs + compact Workbench rows\n## Signature Anchors\nWarm paper #f6f4ec + ink border #141413 + 0px corners',
          specimen_html: SAMPLE_DOSSIER_SPECIMEN,
        };
      }
      return { ok: true, pack_id: packId, design_md: '', specimen_html: '' };
    },
    async exportPackBundle(packId, source) {
      const p = fixture.packs.find((x) => x.id === packId && (!source || x.source === source)) || fixture.packs.find((x) => x.id === packId);
      return {
        ok: true,
        bundle_json: JSON.stringify({
          schema: 'ui-pack-bundle-1',
          manifest: p || { id: packId },
          design_md: p?._detail?.design_md || '## Category Fit\nworkbench\n',
          specimen_html: p?._detail?.specimen_html || SAMPLE_DOSSIER_SPECIMEN,
        }, null, 2),
      };
    },
    async importPackBundle(bundleJson) {
      const parsed = JSON.parse(bundleJson);
      const id = parsed?.manifest?.id || 'imported-pack';
      const detail = {
        design_md: parsed?.design_md || '',
        specimen_html: parsed?.specimen_html || '',
      };
      fixture.packs = fixture.packs.filter((p) => !(p.id === id && p.source === 'personal'));
      fixture.packs.push({
        ...parsed.manifest,
        id,
        source: 'personal',
        has_design: Boolean(detail.design_md),
        has_specimen: Boolean(detail.specimen_html),
        contrast_ok: true,
        contrast_issues: [],
        _detail: detail,
      });
      return { ok: true, pack_id: id, state: clone() };
    },
    async deletePersonalPack(packId) {
      fixture.packs = fixture.packs.filter((p) => !(p.id === packId && p.source === 'personal'));
      return { ok: true, state: clone() };
    },
    async selectProject(workspacePath) {
      const wp = String(workspacePath || '').trim() || '/Users/demo/my-app';
      const name = wp.split('/').filter(Boolean).pop() || wp;
      fixture.active_workspace = wp;
      const existing = (fixture.saved_projects || []).find((p) => p.workspace_path === wp);
      fixture.saved_projects = [
        {
          workspace_path: wp,
          name: existing?.name || name,
          last_used: '2026-12-06',
          pinned: Boolean(existing?.pinned),
          note: existing?.note || '',
          exists: true,
          profile_exists: Boolean(existing?.profile_exists ?? true),
          package_label: existing?.package_label || '标准',
          sealed: Boolean(existing?.sealed),
        },
        ...(fixture.saved_projects || []).filter((p) => p.workspace_path !== wp),
      ].sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)));
      if (fixture.live_session?.workspace_path === wp) fixture.live_session.is_registered = true;
      fixture.recent_sessions = (fixture.recent_sessions || []).map((s) => (
        s.workspace_path === wp ? { ...s, is_registered: true } : s
      ));
      fixture.project = { ...fixture.project, loaded: true, workspace_path: wp };
      return { ok: true, state: JSON.parse(JSON.stringify(fixture)) };
    },
    async bindLiveSession(workspacePath = '') {
      const target = String(workspacePath || fixture.live_session?.workspace_path || '').trim();
      if (!target) throw new Error('未检测到活跃对话项目');
      return this.selectProject(target);
    },
    async updateProject({ workspace_path, name, note, pinned }) {
      const idx = (fixture.saved_projects || []).findIndex((p) => p.workspace_path === workspace_path);
      if (idx === -1) throw new Error('未在项目列表找到该路径');
      const cur = fixture.saved_projects[idx];
      fixture.saved_projects[idx] = {
        ...cur,
        ...(name !== undefined ? { name } : {}),
        ...(note !== undefined ? { note } : {}),
        ...(pinned !== undefined ? { pinned: Boolean(pinned) } : {}),
      };
      fixture.saved_projects.sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)));
      return { ok: true, state: JSON.parse(JSON.stringify(fixture)) };
    },
    async removeProject(workspacePath) {
      fixture.saved_projects = (fixture.saved_projects || []).filter((p) => p.workspace_path !== workspacePath);
      if (fixture.live_session?.workspace_path === workspacePath) fixture.live_session.is_registered = false;
      fixture.recent_sessions = (fixture.recent_sessions || []).map((s) => (
        s.workspace_path === workspacePath ? { ...s, is_registered: false } : s
      ));
      if (fixture.active_workspace === workspacePath) {
        fixture.active_workspace = fixture.saved_projects[0]?.workspace_path || '';
        fixture.project = fixture.active_workspace
          ? { ...fixture.project, loaded: true, workspace_path: fixture.active_workspace }
          : { ...fixture.project, loaded: false, workspace_path: '', profile_exists: false, modules: [] };
      }
      return { ok: true, state: JSON.parse(JSON.stringify(fixture)) };
    },
    getCapabilities: () => ({ message: false, openLinks: false }),
    async removeRegistryTool(registryFile) {
      fixture.custom_tools.tools = (fixture.custom_tools.tools || []).filter((t) => t.registry_file !== registryFile);
      return { ok: true, state: JSON.parse(JSON.stringify(fixture)) };
    },
    async saveDesignLibraries(libraries) {
      fixture.design_libraries = {
        schema: 'maus-design-libraries-1',
        libraries,
        updated_at: '2026-12-06',
      };
      return { ok: true, state: JSON.parse(JSON.stringify(fixture)) };
    },
    async updatePackTags(packId, customTags) {
      fixture.packs = (fixture.packs || []).map((p) => {
        if (p.id === packId && p.source === 'personal') {
          return { ...p, tags: { ...(p.tags || {}), custom: customTags } };
        }
        return p;
      });
      return { ok: true, state: JSON.parse(JSON.stringify(fixture)) };
    },
    async launchQuickChat() {
      return { ok: false, available: false, reason: 'standalone' };
    },
    async sendMessage() {
      return { ok: false, reason: 'standalone' };
    },
    async copyText(text) {
      try {
        if (typeof navigator !== 'undefined' && navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
          await navigator.clipboard.writeText(String(text || ''));
          return true;
        }
      } catch {
        // Fallback below
      }
      return false;
    },
    async openLink() {
      return { ok: false, reason: 'standalone' };
    },
  };
}
