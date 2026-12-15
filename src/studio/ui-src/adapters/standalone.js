const defaults = {
  light: [],
  medium: ['gate', 'delivery', 'critique:brief', 'review', 'security:light'],
  heavy: ['gate', 'delivery', 'critique:full', 'review', 'structure', 'security:full'],
};

function previewTier(project, tier, modules, manual = []) {
  if (tier === 'light' || tier === 'heavy') project.requested_tier = { tier, modules, manual };
  else Object.assign(project, { preset: tier, modules, manual, requested_tier: null, package_label: tier === 'medium' ? '标准' : '自定义' });
}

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
<section data-slide="showcase"><div class="demo-wrap"><div class="demo-bar"><strong>ISSUE 09 · EXHIBITION</strong><span>12.14 — 01.08</span></div><div class="demo-split"><div><h1 style="margin:0 0 8px;font-size:30px;line-height:1.1">活字、纸张与非对称版面</h1><p style="margin:0;color:var(--ui-text-muted)">三十位独立字体排印师的实验样张展</p></div><div class="demo-panel"><div style="font-size:28px;font-weight:800">142</div><div style="color:var(--ui-text-muted);font-size:12px">展出样张原件</div><div style="margin-top:10px"><span class="demo-btn">预约观展 →</span></div></div></div><div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;border-top:2px solid var(--ui-border);padding-top:14px;margin-top:4px"><div class="demo-panel"><strong style="font-size:12px">01 / 版式栅格</strong><div style="font-size:12px;color:var(--ui-text-muted);margin-top:4px">非对称双栏与 0px 硬边</div></div><div class="demo-panel"><strong style="font-size:12px">02 / 对比刻度</strong><div style="font-size:12px;color:var(--ui-text-muted);margin-top:4px">纸黑对比 >= 14:1</div></div><div class="demo-panel"><strong style="font-size:12px">03 / 窄屏落点</strong><div style="font-size:12px;color:var(--ui-text-muted);margin-top:4px">390px 单列不拥挤</div></div></div></div></section>
<section data-slide="workbench"><div class="demo-wrap"><strong>选择展票档位</strong><div style="display:grid;grid-template-columns:1fr 1fr;gap:10px"><div class="demo-panel"><strong>常规展票 · ¥68</strong></div><div class="demo-panel"><strong>工坊套票 · ¥128</strong></div></div><span class="demo-btn">确认席位</span></div></section>
<section data-slide="mobile"><div class="demo-wrap" style="max-width:360px;margin:0 auto"><strong>ISSUE 09 · GALLERY 04</strong><p style="margin:0;color:var(--ui-text-muted)">142 件展品 · 每日 10:00 开馆</p><span class="demo-btn" style="text-align:center">预约观展 →</span></div></section>
</body></html>`;

const SAMPLE_BENTO_SPECIMEN = `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>
:root{--ui-bg:#f5f4f0;--ui-surface:#ffffff;--ui-surface-muted:#eeece6;--ui-border:#dcd9d0;--ui-text:#18181b;--ui-text-muted:#575650;--ui-accent:#c2410c;--ui-accent-contrast:#ffffff}
*{box-sizing:border-box}
body{margin:0;padding:24px;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:var(--ui-bg);color:var(--ui-text)}
.bento-wrap{display:grid;grid-template-columns:1.4fr 1fr;gap:14px}
.bento-card{border:1px solid var(--ui-border);border-radius:10px;background:var(--ui-surface);padding:18px;display:flex;flex-direction:column;gap:10px}
.bento-muted{border-radius:7px;background:var(--ui-surface-muted);padding:10px 12px;font-size:12px;color:var(--ui-text-muted)}
.bento-cta{display:inline-block;align-self:flex-start;background:var(--ui-accent);color:var(--ui-accent-contrast);border-radius:7px;padding:7px 14px;font-weight:700;font-size:13px}
.bento-swatches{display:flex;gap:8px;align-items:center}
.bento-dot{width:20px;height:20px;border-radius:50%;border:1px solid var(--ui-border)}
</style></head><body>
<section data-slide="showcase"><div class="bento-wrap"><div class="bento-card"><span style="font-size:12px;color:var(--ui-text-muted);font-weight:600">工作台概览 · BENTO</span><h1 style="margin:0;font-size:24px;line-height:1.25">留白优先的功能工坊</h1><p style="margin:0;font-size:13px;color:var(--ui-text-muted)">用间距与浅灰底块区分层次，只留一处陶土橙主按钮。</p><span class="bento-cta">进入当前工作区</span></div><div class="bento-card"><span style="font-size:12px;color:var(--ui-text-muted);font-weight:600">色彩与字阶</span><div style="font-size:32px;font-weight:800;line-height:1">Aa 16px</div><div class="bento-swatches"><span class="bento-dot" style="background:var(--ui-bg)"></span><span class="bento-dot" style="background:var(--ui-surface-muted)"></span><span class="bento-dot" style="background:var(--ui-text)"></span><span class="bento-dot" style="background:var(--ui-accent)"></span></div><div class="bento-muted">行高 1.6 · 对比度 >= 5.1:1</div></div></div></section>
<section data-slide="workbench"><div class="bento-card"><strong>规则与开关行</strong><div class="bento-muted">视觉检查与对比度门禁 · 已开启</div><div class="bento-muted">敏感密钥提交前拦截 · 已开启</div><span class="bento-cta">保存调整</span></div></section>
<section data-slide="mobile"><div class="bento-card" style="max-width:360px;margin:0 auto"><strong>390px 窄侧栏</strong><div class="bento-muted">单列流式排布 · 零横向溢出</div><span class="bento-cta">确认应用</span></div></section>
</body></html>`;

function buildMiniSpecimenDoc(title, sub, rowA, descA, rowB, descB, lightVars) {
  const vars = Object.entries(lightVars || {}).map(([k, v]) => `${k}:${v};`).join('');
  return `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>:root{${vars}}*{box-sizing:border-box}html,body{margin:0;width:1024px;height:768px;overflow:hidden;background:var(--ui-bg);color:var(--ui-text);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}.w{padding:44px 48px;display:flex;flex-direction:column;gap:24px}.top{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:2px solid var(--ui-border);padding-bottom:16px}.btn{background:var(--ui-accent);color:var(--ui-accent-contrast);padding:10px 18px;font-weight:800;border-radius:var(--ui-radius,4px)}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}.card{border:1.5px solid var(--ui-border);background:var(--ui-surface);padding:22px;border-radius:var(--ui-radius,4px)}</style></head><body><section data-slide="showcase"><div class="w"><div class="top"><div><div style="font-size:14px;color:var(--ui-text-muted)">${sub}</div><h1 style="margin:6px 0 0;font-size:38px">${title}</h1></div><span class="btn">开始记录</span></div><div class="grid"><div class="card"><strong style="font-size:20px">${rowA}</strong><p style="color:var(--ui-text-muted);margin:8px 0 0">${descA}</p></div><div class="card"><strong style="font-size:20px">${rowB}</strong><p style="color:var(--ui-text-muted);margin:8px 0 0">${descB}</p></div></div></div></section></body></html>`;
}

// Self-contained example only. Connected projects always use the local checker's snapshot.
function exampleCity() {
  const names = ['订单', '支付', '购物车', '通知', '商品', '库存', '账户'];
  const paths = ['orders', 'payment', 'cart', 'notify', 'catalog', 'stock', 'account'];
  const imports = [
    [0,1,'checkout.ts:42'], [1,0,'callback.ts:18'], [0,2,'cart.ts:29'], [0,5,'stock.ts:8'],
    [1,3,'receipt.ts:31'], [1,6,'user.ts:12'], [2,4,'items.ts:18'], [2,6,'user.ts:7'], [4,5,'stock.ts:24'],
  ];
  const edges = imports.map(([a,b,path], i) => ({from:names[a],to:names[b],cycle:i<2,
    evidence:paths[a]+'/'+path+' → '+paths[b]+'/index.ts'}));
  const files = [];
  const districts = names.map((name,i)=>{
    const entries = imports.filter(([a])=>a===i).map(([, ,path])=>path.split(':')[0]);
    const list = [...entries, 'index.ts','actions.ts','api.ts','validation.ts','events.ts','service.ts','types.ts','schema.ts','views.tsx','utils.ts','config.ts'];
    const lines = list.map((file,j)=>{
      const size = Math.round([815,612,248,172,510,311,428][i]*[1,.49,.36,.15,.23,.7,.27,.12,.43,.09,.08,.23,.34,.19,.15][j]);
      files.push({path:paths[i]+'/'+file,lines:size,module:name});
      return size;
    });
    return {name,count:list.length,lines:lines.reduce((a,b)=>a+b,0),preview:lines.sort((a,b)=>b-a).slice(0,9)};
  });
  return {files,summary:{sample:true, mode:'code',verdict:'tangled',cycles:[['订单','支付']],score:6.4, districts,edges}};
}

export function createStandaloneAdapter() {
  const example = exampleCity();
  const fixture = {
    version: '0.8.0-beta',
    title: 'MAUS Studio (独立预览)',
    prefs: {
      report: 'plain',
      ask: 'brief',
      ambition: 'base',
      preferred_harness: 'auto',
      branch_policy: 'major',
      auto_commit_non_main: false,
      lang: 'zh',
      lang_auto: false,
      preference_learning: 'unset',
      updated_at: '2026-12-05',
    },
    taste_profile: {
      schema: 'ui-taste-1',
      default_mode: 'creative',
      whitespace_pref: 'balanced',
      studio_skin: 'mineral',
      extraction_mode: 'board_first',
      companion_skill_mode: 'maus_only',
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
          rule: '没附实机截图或真实命令行输出，不准直接汇报完成',
          user_phrase_hint: '我说「你真的跑过了吗」时立刻先补验证',
          action: 'auto_precheck_rework',
          enabled: true,
          source: 'captured_from_rejection',
          tags: ['all', 'review'],
          scale: 'any',
        },
        {
          id: 'ban-scifi-copy',
          trigger: 'ui',
          rule: 'UI 标题与标签禁用「脉冲轨/矩阵/生态」等 AI 自造词',
          user_phrase_hint: '我说「文案像AI写的」时重写成日常人话',
          action: 'auto_precheck_rework',
          enabled: true,
          source: 'manual',
          tags: ['frontend'],
          scale: 'any',
        },
      ],
      candidates: [
        {
          id: 'concise-readme',
          trigger: 'code',
          rule: '写 README 先给启动命令与参数表，不写空洞背景',
          tags: ['docs', 'cli'],
          scale: 'standard',
          scope: 'global',
          workspace_path: '',
          seen_count: 2,
          evidence: ['手改 README.md 删去长段前言'],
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
      learning_mode: 'unset',
      memory_provider: { mode: 'builtin', tool_id: '', tool_name: '' },
      candidates: [
        {
          id: 'concise-readme',
          trigger: 'code',
          rule: '写 README 先给启动命令与参数表，不写空洞背景',
          tags: ['docs', 'cli'],
          scale: 'standard',
          scope: 'global',
          workspace_path: '',
          seen_count: 2,
          evidence: ['手改 README.md 删去长段前言'],
        },
      ],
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
    config_dir: '~/.config/make-a-useful-slop',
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
    focused_conversation: {},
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
    task_routing: {
      config: {
        schema: 'maus-routing-1',
        enabled: false,
        slots: {
          arch: { harness: 'main_harness', model: '', trust_tier: 'official-direct', fallback: 'main_harness' },
          backend: { harness: 'main_harness', model: '', trust_tier: 'official-direct', fallback: 'main_harness' },
          frontend: { harness: 'main_harness', model: '', trust_tier: 'official-direct', fallback: 'main_harness' },
          tests_grunt: { harness: 'main_harness', model: '', trust_tier: 'official-direct', fallback: 'main_harness' },
          review: { harness: 'main_harness', model: '', trust_tier: 'official-direct', fallback: 'main_harness' },
        },
        updated_at: '',
      },
      detected: [
        { id: 'claude', name: 'Claude Code', installed: true, online: false, binary: 'claude', version: '2.x', default_trust_tier: 'official-direct' },
        { id: 'codex', name: 'Codex CLI', installed: true, online: false, binary: 'codex', version: '0.x', default_trust_tier: 'official-direct' },
        { id: 'gemini', name: 'Gemini CLI', installed: true, online: false, binary: 'gemini', version: '1.x', default_trust_tier: 'official-direct' },
        { id: 'ollama', name: 'Ollama Local', installed: false, online: false, binary: '', version: '', default_trust_tier: 'unreviewed' },
      ],
      slots_meta: [
        { id: 'arch', label: '总体方案与架构', hint: '系统边界、技术选型与长期规划' },
        { id: 'backend', label: '后端与核心工程', hint: '服务端逻辑、数据结构与复杂重构' },
        { id: 'frontend', label: '前端界面与交互', hint: '视觉审美、排版布局与细节微调' },
        { id: 'tests_grunt', label: '杂活与测试脚本', hint: '样板代码、批量脚本与重复排查' },
        { id: 'review', label: '独立只读审稿', hint: '建议与编码尽量选用不同模型家族' },
      ],
    },
    active_workspace: '/workspace/MakeAUsefulSlop',
    auto_follow_session: true,
    auto_followed: false,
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
        id: 'maus-soft-plane',
        name: 'MAUS 柔面工作台',
        mode: 'standard',
        source: 'builtin',
        layout_archetype: 'floating-plane-bento',
        plain_summary: '冷灰蓝渐变画布上漂着 20px 大圆角面板，靛蓝只管选中和进度，琥珀只管待办，主按钮用墨黑。',
        color_rationale: '冷灰蓝画布长时间看不刺眼；一个靛蓝强调色加一个琥珀信号色，扫一眼就知道哪里选中、哪里在等你。',
        copy_voice: '短而具体的中文标签，数字先行，解释放进悬停提示。',
        tags: { category: ['workbench', 'settings', 'dashboard'], surface: ['desktop-wide', 'side-pane-390', 'mobile'], vibe: ['calm', 'soft', 'refined'] },
        not_for: ['营销落地页与品牌首页', '超过 8 列的密集数据表'],
        anti_slop: ['不加第二种强调色', '不给输入框加描边'],
        dials: { density: 5, variance: 4, motion: 4 },
        contrast_ok: true,
        contrast_issues: [],
        has_design: true,
        has_specimen: false,
        card_preview_html: '',
        tokens: {
          light: { '--ui-bg': '#e6ebf2', '--ui-surface': '#f6f8fb', '--ui-surface-muted': '#e8ecf2', '--ui-border': 'rgba(20, 24, 34, 0.08)', '--ui-text': '#15171b', '--ui-text-muted': '#575b64', '--ui-accent': '#4f54e0', '--ui-accent-contrast': '#ffffff', '--ui-radius': '20px' },
          dark: { '--ui-bg': '#16171b', '--ui-surface': '#1f2025', '--ui-surface-muted': '#131418', '--ui-border': 'rgba(255, 255, 255, 0.07)', '--ui-text': '#eceef2', '--ui-text-muted': '#969aa5', '--ui-accent': '#8d91ff', '--ui-accent-contrast': '#101116', '--ui-radius': '20px' },
        },
      },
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
        card_preview_html: buildMiniSpecimenDoc('十二月日常手账', 'VOL. 14 · 刊物账本', '本月结余 ¥12,480', '本月已归档 14 条收支记录', '南山书店 · ¥168.00', '纸本买书 · 凭证已核对', { '--ui-bg': '#f7f3eb', '--ui-surface': '#fffdf8', '--ui-border': '#d5cbb8', '--ui-text': '#1c1917', '--ui-text-muted': '#57534e', '--ui-accent': '#9f2d20', '--ui-accent-contrast': '#fffdf8', '--ui-radius': '4px' }),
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
        card_preview_html: buildMiniSpecimenDoc('构建与发布控制台', 'RELEASE OPS · v2.14', '健康度 99.4%', '近 7 日构建通过 · 零回滚记录', '待验收工单 14 项', '2 条预发布流水线等待审批', { '--ui-bg': '#f1f3f5', '--ui-surface': '#ffffff', '--ui-border': '#b8c2ce', '--ui-text': '#111827', '--ui-text-muted': '#4b5563', '--ui-accent': '#1d4ed8', '--ui-accent-contrast': '#ffffff', '--ui-radius': '2px' }),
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
        card_preview_html: SAMPLE_BENTO_SPECIMEN,
        tokens: {
          light: { '--ui-bg': '#f5f4f0', '--ui-surface': '#ffffff', '--ui-surface-muted': '#eeece6', '--ui-border': '#dcd9d0', '--ui-text': '#18181b', '--ui-text-muted': '#575650', '--ui-accent': '#c2410c', '--ui-accent-contrast': '#ffffff', '--ui-radius': '10px' },
          dark: { '--ui-bg': '#111214', '--ui-surface': '#181a1e', '--ui-surface-muted': '#21242a', '--ui-border': '#2b2f38', '--ui-text': '#f1f0ec', '--ui-text-muted': '#9da3ae', '--ui-accent': '#f08354', '--ui-accent-contrast': '#111214', '--ui-radius': '10px' },
        },
      },
    ],
    project: {
      loaded: true,
      workspace_path: '/workspace/MakeAUsefulSlop',
      profile_exists: true,
      package_label: '自定义',
      preset: 'custom',
      modules: [...defaults.medium, 'structure'],
      structure: example.summary,
      high_risk_paths: '',
      sealed: false,
      seal_reason: '',
      editable: true,
      gitignore: {
        present: true,
        local_only: false,
        ignore_artifacts: true,
        ignore_preferences: true,
        ignore_deferred: false,
        custom_entries: [],
        entries: ['artifacts/', '.maus/preferences.json'],
      },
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
      verify_summary: { status: 'pass', updated_at: '2026-12-08T09:12:00Z', passed: 6, failed: 0, top_failure: '' },
      review_history: [
        { round: 1, track: 'fe', score: 6.4, max_score: 10, status: 'revise', updated_at: '2026-11-29T10:00:00Z', summary: '首屏层级不清，主按钮对比度 3.6:1' },
        { round: 2, track: 'fe', score: 7.5, max_score: 10, status: 'revise', updated_at: '2026-12-04T10:00:00Z', summary: '对比度已修，390 宽下标题被挤成两行' },
        { round: 3, track: 'fe', score: 8.6, max_score: 10, status: 'pass', updated_at: '2026-12-07T10:00:00Z', summary: '弹层焦点归还补齐，窄屏改为底部导航' },
        { round: 1, track: 'eng', score: 7.4, max_score: 10, status: 'revise', updated_at: '2026-12-01T10:00:00Z', summary: '前后端边界理清，缺学习模式单测' },
        { round: 2, track: 'eng', score: 8.8, max_score: 10, status: 'pass', updated_at: '2026-12-08T10:00:00Z', summary: '重复逻辑已收拢，自测全部通过' },
      ],
      canvas_summary: { counts: { review: 2, ready: 0, sent: 0, archived: 0 }, review: [], ready: [], pending_annotations: 1 },
    },
    host: { name: 'standalone', message_meta_key: '', supports_new_conversation: false },
    delivery_route: { launch_host: 'standalone', panel_mode: 'standalone', preferred_harness: 'auto', active_harnesses: [], direct_ready: false },
    capabilities: { inject_message: false },
  };

  const canvas = {
    drafts: [
      {
        id: 'home-hero-v2', title: '首页主视觉与定价区 v2', kind: 'html', path: '.maus/canvas/home-hero-v2.html',
        viewport: '1440x900', tags: [], batch_title: '首页改版', page: '首页', status: 'review',
        created_at: '2026-12-09T08:00:00Z', updated_at: '2026-12-09T08:10:00Z',
      },
      {
        id: 'mobile-nav-v1', title: '窄屏导航改版 v1', kind: 'html', path: '.maus/canvas/mobile-nav-v1.html',
        viewport: '390x844', tags: [], batch_title: '', page: '导航', status: 'review',
        created_at: '2026-12-08T13:40:00Z', updated_at: '2026-12-08T13:40:00Z',
      },
    ],
    annotations: {
      'home-hero-v2': [
        { id: 'a1', type: 'pin', viewport: '1440x900', x_pct: 24, y_pct: 36, comment: '主标题和副标题间距再收紧一点', sent: false, updated_at: '2026-12-09T08:20:00Z' },
      ],
    },
  };
  const DRAFT_HTML = {
    'home-hero-v2': '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>body{margin:0;font-family:-apple-system,sans-serif;background:#f2ede2;color:#141210}nav{display:flex;gap:28px;padding:28px 64px;font-size:15px}nav b{margin-left:auto;background:#141210;color:#f2ede2;padding:8px 18px;border-radius:6px}h1{font-size:96px;line-height:1;margin:72px 64px 20px;font-family:"Songti SC",serif}p{margin:0 64px;font-size:20px;max-width:560px;color:#4a4540}.tiers{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin:72px 64px}.tiers div{border:1.5px solid #141210;padding:28px;border-radius:8px;font-size:30px;font-weight:800}</style></head><body><nav><span>产品</span><span>定价</span><span>文档</span><b>开始试用</b></nav><h1>把草稿<br>摆上桌面</h1><p>助手推来的每一版页面，都能直接落针批注、一键发回。</p><div class="tiers"><div>个人 ¥0</div><div>标准 ¥29</div><div>团队 ¥99</div></div></body></html>',
    'mobile-nav-v1': '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>body{margin:0;font-family:-apple-system,sans-serif;background:#eef0f4;color:#14161c;height:100vh;display:flex;flex-direction:column}h1{font-size:40px;margin:56px 24px 12px}p{margin:0 24px;color:#4a4f5c;font-size:17px}footer{margin-top:auto;display:flex;justify-content:space-around;padding:14px 0 28px;background:#fff;border-top:1px solid #d6dae2;font-size:13px}footer b{color:#4f54e0}</style></head><body><h1>窄屏也不挤字</h1><p>左侧图标轨在 760px 以下换成底部导航，标题不再被挤成两行。</p><footer><b>总览</b><span>画板</span><span>风格</span><span>工具</span><span>设置</span></footer></body></html>',
  };
  const canvasSummary = () => {
    const counts = { review: 0, ready: 0, sent: 0, archived: 0 };
    canvas.drafts.forEach((d) => { counts[d.status] = (counts[d.status] || 0) + 1; });
    const brief = (d) => ({ id: d.id, title: d.title, page: d.page || '', viewport: d.viewport, batch_title: d.batch_title || '', updated_at: d.updated_at });
    const pending = canvas.drafts.filter((d) => d.status === 'review')
      .reduce((n, d) => n + (canvas.annotations[d.id] || []).filter((a) => !a.sent).length, 0);
    return {
      counts,
      review: canvas.drafts.filter((d) => d.status === 'review').map(brief),
      ready: canvas.drafts.filter((d) => d.status === 'ready').map(brief),
      pending_annotations: pending,
    };
  };
  const syncCanvasSummary = () => { fixture.project.canvas_summary = canvasSummary(); };
  syncCanvasSummary();

  function clone() {
    return JSON.parse(JSON.stringify(fixture));
  }

  const canvasClone = () => JSON.parse(JSON.stringify({ drafts: canvas.drafts, annotations: canvas.annotations }));
  const pendingGroups = (ids) => canvas.drafts
    .filter((d) => d.status === 'review' && (!ids || ids.includes(d.id)))
    .map((d) => ({ draft: d, annotations: (canvas.annotations[d.id] || []).filter((a) => !a.sent) }))
    .filter((g) => g.annotations.length);

  return {
    isStandalone: true,
    async getStructure() { return example; },
    async runStructure() { return { ok: true, state: clone() }; },
    async getCanvasState() {
      return { ok: true, ...canvasClone(), summary: canvasSummary() };
    },
    async saveCanvasAnnotations({ draft_id: did, viewport, annotations }) {
      const d = canvas.drafts.find((x) => x.id === did);
      if (!d || d.status !== 'review') throw new Error('只有待审的草稿可以批注。');
      const sent = (canvas.annotations[did] || []).filter((a) => a.sent);
      canvas.annotations[did] = [...sent, ...annotations.map((a) => ({ ...a, viewport: viewport || d.viewport, sent: false, updated_at: new Date().toISOString() }))];
      syncCanvasSummary();
      return { ok: true, draft_id: did, annotations: canvas.annotations[did], summary: canvasSummary() };
    },
    async setDraftStatus({ draft_ids: ids, status, dry_run: dryRun }) {
      const targets = canvas.drafts.filter((d) => ids.includes(d.id));
      if (dryRun === true) {
        return { ok: true, status, dry_run: true, delivered: false, draft_ids: targets.map((d) => d.id), message: `[MAUS Studio 方案已通过]\n项目：${fixture.project.workspace_path}\n${targets.map((d, i) => `${i + 1}. ${d.title}（${d.id}，${d.path}）`).join('\n')}` };
      }
      targets.forEach((d) => { d.status = status; d.updated_at = new Date().toISOString(); });
      syncCanvasSummary();
      const out = { ok: true, status, draft_ids: targets.map((d) => d.id), summary: canvasSummary() };
      if (status === 'sent') {
        out.message = `[MAUS Studio 方案已通过]\n项目：${fixture.project.workspace_path}\n${targets.map((d, i) => `${i + 1}. ${d.title}（${d.id}，${d.path}）`).join('\n')}`;
        out.delivered = false;
      }
      return out;
    },
    async readDraftPreview(_ws, draftId) {
      if (!DRAFT_HTML[draftId]) throw new Error('找不到这个草稿。');
      return { ok: true, draft_id: draftId, kind: 'html', html: DRAFT_HTML[draftId] };
    },
    async sendAnnotations({ draft_ids: ids, mark_sent: markSent, annotation_ids: want }) {
      const groups = pendingGroups(ids || null);
      if (!groups.length) throw new Error('没有待发送的批注。');
      if (markSent !== true) {
        const lines = groups.map((g) => `【${g.draft.title}】（${g.draft.id}）\n${g.annotations.map((a, i) => `${i + 1}. ${a.type === 'box' ? `区域 (${a.x_pct}%, ${a.y_pct}%) 宽 ${a.w_pct}% 高 ${a.h_pct}%` : `坐标 (${a.x_pct}%, ${a.y_pct}%)`}：${a.comment}`).join('\n')}`);
        return {
          ok: true, delivered: false, marked_sent: false,
          count: groups.reduce((n, g) => n + g.annotations.length, 0),
          message: `[MAUS Studio 画板批注]\n项目：${fixture.project.workspace_path}\n\n${lines.join('\n\n')}`,
          annotation_ids: Object.fromEntries(groups.map((g) => [g.draft.id, g.annotations.map((a) => a.id)])),
        };
      }
      let count = 0;
      groups.forEach((g) => g.annotations.forEach((a) => {
        if ((want?.[g.draft.id] || []).includes(a.id)) { a.sent = true; count += 1; }
      }));
      syncCanvasSummary();
      return { ok: true, marked_sent: true, count, summary: canvasSummary() };
    },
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
        const lm = preference_learning === 'enabled' ? 'ask' : (preference_learning === 'declined' ? 'off' : preference_learning);
        fixture.spokesperson.learning_mode = lm;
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
    async resolveHabitCandidate({ action, candidate_id, scope }) {
      const cands = fixture.habits.candidates || [];
      const target = cands.find((c) => c.id === candidate_id);
      if (!target) throw new Error(`未找到候选习惯 "${candidate_id}"`);
      const rest = cands.filter((c) => c.id !== candidate_id);
      fixture.habits.candidates = rest;
      fixture.spokesperson.candidates = rest;
      if (action === 'accept') {
        const entry = {
          id: target.id,
          trigger: target.trigger || 'code',
          rule: target.rule,
          user_phrase_hint: '',
          action: 'auto_precheck_rework',
          enabled: true,
          source: 'learned_in_chat',
          tags: target.tags || [],
          scale: target.scale || 'any',
        };
        if (scope === 'project') {
          fixture.project_habits.habits = [...(fixture.project_habits.habits || []), entry];
        } else {
          fixture.habits.habits = [...(fixture.habits.habits || []), entry];
        }
      }
      return { ok: true, id: candidate_id, state: clone() };
    },
    async exportMausProfile() {
      const bundle = {
        schema: 'maus-profile-bundle-1',
        exported_at: '2026-12-08T00:00:00Z',
        prefs: fixture.prefs,
        habits: fixture.habits,
        taste_profile: fixture.taste_profile,
        personal_packs: [],
        design_libraries: fixture.design_libraries.libraries || [],
        custom_tools: fixture.custom_tools.tools || [],
      };
      const summary = {
        habits: fixture.habits.habits.length,
        candidates: (fixture.habits.candidates || []).length,
        packs: 0,
        design_libraries: (fixture.design_libraries.libraries || []).length,
        custom_tools: (fixture.custom_tools.tools || []).length,
      };
      return { ok: true, bundle_json: JSON.stringify(bundle, null, 2), summary };
    },
    async importMausProfile({ bundle_json, mode = 'merge', dry_run = false }) {
      const parsed = JSON.parse(String(bundle_json || ''));
      if (!parsed || parsed.schema !== 'maus-profile-bundle-1') {
        throw new Error('需要 schema=maus-profile-bundle-1');
      }
      const inHabits = parsed.habits?.habits || [];
      const curIds = new Set((fixture.habits.habits || []).map((h) => h.id));
      const habits_added = inHabits.filter((h) => !curIds.has(h.id)).length;
      const summary = {
        mode,
        dry_run: Boolean(dry_run),
        prefs_updated: Object.keys(parsed.prefs || {}),
        habits_added,
        habits_updated: inHabits.length - habits_added,
        candidates_added: (parsed.habits?.candidates || []).length,
        packs_added: (parsed.personal_packs || []).length,
        packs_updated: 0,
        libraries_added: (parsed.design_libraries || []).length,
        tools_added: (parsed.custom_tools || []).length,
      };
      if (dry_run) return { ok: true, summary };
      if (parsed.prefs) fixture.prefs = { ...fixture.prefs, ...parsed.prefs };
      if (mode === 'overwrite') {
        fixture.habits.habits = inHabits;
      } else {
        const merged = [...(fixture.habits.habits || []).filter((h) => !inHabits.some((n) => n.id === h.id)), ...inHabits];
        fixture.habits.habits = merged;
      }
      return { ok: true, summary, state: clone() };
    },
    async saveCustomTools(tools) {
      fixture.custom_tools = { schema: 'maus-custom-tools-1', tools, updated_at: '2026-12-05' };
      return { ok: true, state: clone() };
    },
    async toggleProjectModule(_ws, mod, enabled, _conv, mode) {
      const project = fixture.project;
      const base = project.requested_tier || project;
      const id = mod.split(':')[0];
      const modules = base.modules.filter((m) => m.split(':')[0] !== id);
      const manual = new Set(base.manual || []);
      const notes = [];
      if (enabled) modules.push(mod);
      if (!enabled || mode === 'auto') manual.delete(id);
      if (enabled && mode === 'manual') manual.add(id);
      if (modules.includes('security:full')) {
        if (id === 'review' && !enabled) {
          modules[modules.indexOf('security:full')] = 'security:light';
          notes.push('完整安全检查需要独立评审，已降为基础检查');
        } else if (!modules.includes('review')) {
          modules.push('review');
          if (manual.has('security')) manual.add('review');
          notes.push('已自动订阅完整安全检查的前置模块「独立评审把关」');
        } else if (manual.has('review') && !manual.has('security')) {
          if (id === 'security' && mode === 'auto') manual.delete('review');
          else manual.add('security');
        }
      }
      const tier = !manual.size && Object.keys(defaults).find((key) =>
        modules.length === defaults[key].length && modules.every((m) => defaults[key].includes(m))) || 'custom';
      previewTier(project, tier, modules, [...manual]);
      return { ok: true, notes, state: clone() };
    },
    async requestProjectTier(_ws, tier, _conv, cancel) {
      const p = fixture.project;
      if (cancel) p.requested_tier = null;
      else previewTier(p, tier, defaults[tier] || p.modules, tier === 'custom' ? p.manual : []);
      return { ok: true, state: clone() };
    },
    async syncGitignore(payload = {}) {
      const ignore_artifacts = payload.ignore_artifacts !== false;
      const ignore_preferences = payload.ignore_preferences !== false;
      const ignore_deferred = Boolean(payload.ignore_deferred);
      const custom_entries = Array.isArray(payload.custom_entries)
        ? payload.custom_entries.map((s) => String(s || '').trim()).filter(Boolean)
        : [];
      const entries = [];
      if (ignore_artifacts) entries.push('artifacts/');
      if (ignore_preferences) entries.push('.maus/preferences.json');
      if (ignore_deferred) entries.push('docs/spec/deferred.md');
      entries.push(...custom_entries);
      fixture.project.gitignore = {
        present: true,
        local_only: Boolean(fixture.project.gitignore?.local_only),
        ignore_artifacts,
        ignore_preferences,
        ignore_deferred,
        custom_entries,
        entries,
      };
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
          specimen_html: packId === 'studio-bento-sample' ? SAMPLE_BENTO_SPECIMEN : SAMPLE_DOSSIER_SPECIMEN,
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
    async renamePersonalPack(packId, name) {
      let found = false;
      fixture.packs = (fixture.packs || []).map((p) => {
        if (p.id === packId && p.source === 'personal') {
          found = true;
          return { ...p, name };
        }
        return p;
      });
      if (!found) throw new Error('仅支持重命名个人收藏风格卡');
      return { ok: true, pack_id: packId, name, state: JSON.parse(JSON.stringify(fixture)) };
    },
    async setAutoFollow(enabled) {
      fixture.auto_follow_session = Boolean(enabled);
      if (enabled && fixture.live_session?.workspace_path) {
        fixture.auto_followed = true;
        fixture.project = { ...fixture.project, loaded: true, workspace_path: fixture.live_session.workspace_path };
      } else {
        fixture.auto_followed = false;
      }
      return { ok: true, state: JSON.parse(JSON.stringify(fixture)) };
    },
    async launchQuickChat() {
      return { ok: false, available: false, reason: 'standalone' };
    },
    async sendMessage() {
      return { ok: false, reason: 'standalone' };
    },
    async getReviewReport(workspacePath, reportPath) {
      return {
        ok: true,
        report_path: reportPath || 'artifacts/review-report.md',
        content: `# 独立预览示例报告\n\n- 路径：${reportPath || 'artifacts/review-report.md'}\n- 说明：真实项目评审全文会在连接 MCP 后端后按需从磁盘读取。`,
        truncated: false,
      };
    },
    async buildDebugIssue(entryId, workspacePath = '') {
      const title = `[MAUS Debug][perf] 独立预览示例诊断 (${entryId || 'demo'})`;
      const body = `## Summary\n独立预览模式下展示的脱敏 Issue 示例（工作区已脱敏为 <WORKSPACE>）。\n\n## Environment\n- MAUS: standalone\n- Target: ${workspacePath ? '<WORKSPACE>' : 'none'}`;
      return {
        ok: true,
        entry_id: entryId || 'demo',
        title,
        body,
        url: `https://github.com/NazukiMio/make-a-useful-slop/issues/new?title=${encodeURIComponent(title)}&body=${encodeURIComponent(body)}`,
      };
    },
    async clearDebugEvents() {
      return { ok: true, state: JSON.parse(JSON.stringify(fixture)) };
    },
    async runPromptAudit(workspacePath = '') {
      const audit = {
        verdict: 'ordered',
        score: 9.5,
        file_count: 6,
        edge_count: 5,
        total_tokens: 2480,
        max_effective_tokens: 1840,
        cycles: [],
        orphans: [],
        fanout_overload: [],
        shared_state_coupling: { 'prefs.json': ['SKILL.md', 'procedures/onboarding.md'] },
        edges: [],
        nodes: [
          { path: 'SKILL.md', kind: 'entry', tokens: 620, effective_tokens: 1840, reachable_count: 5, max_depth: 2, in_degree: 0, out_degree: 4, shared_state: ['prefs.json'] },
          { path: 'procedures/onboarding.md', kind: 'procedure', tokens: 510, effective_tokens: 510, reachable_count: 0, max_depth: 0, in_degree: 1, out_degree: 0, shared_state: ['prefs.json'] },
        ],
        methodology_note: 'T(v) 与传递加载 T_eff(v) 是静态上下文体积代理指标，不等同于真实模型的遵循信息量 I = -log2(P)；跨文件语义冲突仍需实测与审稿复核。',
      };
      return {
        ok: true,
        audit,
        markdown: `# Prompt & Skill Axiomatic Structure Audit (Standalone Preview: ${workspacePath || 'demo'})\n\n- Verdict: ordered | Score: 9.5/10`,
      };
    },
    async probeHarnesses(_workspacePath = '', draft = false) {
      const detected = JSON.parse(JSON.stringify(fixture.task_routing.detected));
      const suggested = draft ? {
        schema: 'maus-routing-1',
        enabled: true,
        slots: {
          arch: { harness: 'gemini', model: '', trust_tier: 'official-direct', fallback: 'main_harness' },
          backend: { harness: 'codex', model: '', trust_tier: 'official-direct', fallback: 'main_harness' },
          frontend: { harness: 'claude', model: '', trust_tier: 'official-direct', fallback: 'main_harness' },
          tests_grunt: { harness: 'main_harness', model: '', trust_tier: 'official-direct', fallback: 'main_harness' },
          review: { harness: 'gemini', model: '', trust_tier: 'official-direct', fallback: 'main_harness' },
        },
        updated_at: '',
      } : null;
      return { ok: true, detected, suggested, state: JSON.parse(JSON.stringify(fixture)) };
    },
    async saveTaskRouting(payload = {}) {
      fixture.task_routing = {
        ...fixture.task_routing,
        config: {
          schema: 'maus-routing-1',
          enabled: Boolean(payload.enabled),
          slots: payload.slots || fixture.task_routing.config.slots,
          updated_at: '2026-12-15',
        },
      };
      return { ok: true, routing: fixture.task_routing.config, state: JSON.parse(JSON.stringify(fixture)) };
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
