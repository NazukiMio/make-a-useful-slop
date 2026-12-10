import { CUSTOM_TOOL_CATEGORIES, slugifyInput } from '../../../core/validators.js';
import { DESIGN_ROLE_ZH, formatDetectedViaZh, localizeDesignTool, localizeHostPlugin } from '../copy-zh.js';
import { deliverAction, el } from '../dom.js';

const TOOL_CATEGORY_LABELS = {
  design: '设计画板',
  memory: '长期记忆',
  docs: '文档与笔记',
  testing: '浏览器检查',
  other: '其他效率',
};

const CUSTOM_TOOL_TEMPLATE = `{
  "id": "valise-memo",
  "name": "ValiseMemo",
  "category": "memory",
  "pricing": "self-hosted",
  "probe_mcp_keywords": ["valise"],
  "probe_bins": [],
  "capabilities": ["long-term-memory"],
  "quick_prompts": ["把这次的偏好与教训记进长期记忆"],
  "onboarding_hint": "接入你的个人记忆服务即可协同",
  "official_url": "https://example.org"
}`;

export function renderToolsView(state, actions) {
  const {
    design_tools: designTools = [],
    custom_tools: customDoc,
    host_plugins: hostPlugins = [],
    taste_profile: tasteProfile = {},
    tools_registry_dir: registryDir = '',
    shortcut_prefix: cmdPrefix = 'maus',
  } = state.data;
  const companionMode = tasteProfile.companion_skill_mode === 'collaborate' ? 'collaborate' : 'maus_only';
  const customTools = customDoc?.tools || [];
  const manualCustomTools = customTools.filter((t) => !t.registry_file);
  const toolDraft = state.uiDrafts?.customToolForm || {
    editingId: '',
    id: '',
    name: '',
    category: 'memory',
    pricing: '自定义',
    mcpKeywords: '',
    officialUrl: '',
    quickPrompt: '',
    onboardingHint: '',
  };

  const connectedBuiltins = designTools.filter((t) => (t.detected_via || []).length > 0);
  const detectedCompanionSkills = designTools.filter(
    (t) => (t.role === 'design_skill' || t.role === 'motion_skill') && (t.detected_via || []).length > 0,
  );
  const catalogPending = designTools.filter((t) => (t.detected_via || []).length === 0);
  const customIds = new Set(customTools.map((c) => c.id));
  const unmatchedHostPlugins = hostPlugins.filter(
    (p) => !(p.matched_tool_ids || []).length && !customIds.has(slugifyInput(p.id, 'host-plugin')),
  );

  function buildConnectedPrompt(tool, dispName) {
    if (tool.role === 'design_skill' || tool.role === 'motion_skill') {
      return `请结合已安装的 ${dispName}，按当前 MAUS 协同设置共同推进本次前端视觉设计与动效调优。`;
    }
    if (tool.role === 'visual_assets') {
      return `请使用 ${dispName} 为当前项目生成主视觉或材质图片资产并放入 docs/design/assets/，完成后先看图再写页面。`;
    }
    if (tool.role === 'video_motion') {
      return '请为当前项目输出符合 Google Flow 规范的镜头提示词清单与静态封面降级方案，导出视频请放进 docs/design/assets/。';
    }
    if (tool.role === 'assets_open') {
      return '请从开源免版权素材库为当前项目筛选图标与实拍图并归档至 docs/design/assets/，同时写好 ATTRIBUTION.md。';
    }
    return `请直接使用已装好的 ${tool.name} 为当前项目读取设计或协助出稿`;
  }

  function buildConnectedCol(tool, isCustom = false) {
    const isRegistry = Boolean(tool.registry_file);
    const zh = isCustom ? null : localizeDesignTool(tool);
    const dispName = isCustom ? tool.name : zh.name;
    const roleLabel = isCustom ? (TOOL_CATEGORY_LABELS[tool.category] || tool.category) : (DESIGN_ROLE_ZH[tool.role] || zh.pricingLabel);
    const summaryText = isCustom
      ? (tool.usage_guide || tool.onboarding_hint || '已登记的自用工具')
      : zh.bestFor;
    const pitfallText = isCustom ? '' : zh.pitfall;
    const viaList = (tool.detected_via || []).map((tag) => formatDetectedViaZh(tag));
    const firstPrompt = isCustom
      ? (tool.quick_prompts?.[0] || `请使用已登记的工具「${tool.name}」协同处理当前项目`)
      : buildConnectedPrompt(tool, dispName);

    return el(
      'div',
      { className: 'tool-ready-col' },
      el(
        'div',
        { className: 'trait-section' },
        el(
          'div',
          { className: 'tool-item-head' },
          el('h3', { className: 'tool-name' }, dispName),
          el(
            'div',
            { className: 'btn-row' },
            tool.is_pro ? el('span', { className: 'badge chip-ok' }, 'Pro 已识别') : null,
            el('span', { className: 'badge chip-ok' }, '已就绪'),
          ),
        ),
        el('p', { className: 'help-note' }, summaryText),
        el('div', { className: 'mono-sm' }, viaList.length ? viaList.join(' · ') : `${roleLabel} · 已收录`),
        pitfallText ? el('p', { className: 'tool-pitfall-note' }, `注意：${pitfallText}`) : null,
      ),
      el(
        'div',
        { className: 'btn-row' },
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-outline btn-compact',
            onClick: () => deliverAction(firstPrompt, `${dispName} 调用指令`, actions, { mode: 'current' }),
          },
          '让助手立即使用 →',
        ),
        (isCustom && !isRegistry)
          ? el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.editCustomToolIntoForm(tool) }, '编辑')
          : null,
        isCustom
          ? el(
              'button',
              {
                type: 'button',
                className: 'btn btn-danger btn-compact',
                onClick: () => {
                  if (isRegistry) {
                    actions.removeRegistryTool(tool.registry_file);
                  } else {
                    actions.saveCustomTools(manualCustomTools.filter((x) => x.id !== tool.id));
                  }
                },
              },
              '移除',
            )
          : null,
      ),
    );
  }

  const pageHeader = el(
    'div',
    { className: 'page-header-strip' },
    el(
      'div',
      {},
      el('h2', { className: 'page-title' }, '工具接入与协同'),
      el('p', { className: 'page-desc' }, '已在本机就绪的能力可直接配合使用；可选外部设计工具均附透明定价与避坑提醒。'),
    ),
    el(
      'button',
      {
        type: 'button',
        className: 'btn btn-outline btn-compact',
        onClick: async () => {
          await actions.syncStudioState({ silent: false });
          actions.showToast('已完成本机工具扫描与状态刷新');
        },
      },
      '↻ 重新检测本机工具',
    ),
  );

  // 1. Connected & Companion Tools (3-Col Hairline Ledger)
  const readyCount = connectedBuiltins.length + customTools.length;
  const connectedSection = el(
    'section',
    { className: 'tools-section' },
    el(
      'div',
      { className: 'block-head' },
      el('h3', { className: 'section-heading metric-num' }, `1. 已就绪工具（${readyCount}）`),
      detectedCompanionSkills.length
        ? el(
            'div',
            { className: 'segmented-group', role: 'group', 'aria-label': '伴随设计技能协同模式' },
            el(
              'button',
              {
                type: 'button',
                className: `seg-btn ${companionMode === 'maus_only' ? 'active' : ''}`,
                onClick: () => actions.saveTasteProfile({ companion_skill_mode: 'maus_only' }),
              },
              '仅用 MAUS 独立完成',
            ),
            el(
              'button',
              {
                type: 'button',
                className: `seg-btn ${companionMode === 'collaborate' ? 'active' : ''}`,
                onClick: () => actions.saveTasteProfile({ companion_skill_mode: 'collaborate' }),
              },
              '与外部设计技能协同',
            ),
          )
        : null,
    ),
    readyCount > 0
      ? el(
          'div',
          { className: 'tools-ledger-ready' },
          ...connectedBuiltins.map((t) => buildConnectedCol(t, false)),
          ...customTools.map((c) => buildConnectedCol(c, true)),
        )
      : el('div', { className: 'empty-ledger-box' }, el('p', { className: 'help-note' }, '当前尚未检测到已安装的外接设计工具；没有外部工具也能直接使用 MAUS 内置设计能力，或在下方挑一款让助手帮你接入。')),
  );

  // Optional Unmatched Host Plugins
  const hostPluginsSection = unmatchedHostPlugins.length
    ? el(
        'section',
        { className: 'tools-section' },
        el('div', { className: 'block-head' }, el('h3', { className: 'section-heading' }, `软件里已装的扩展（${unmatchedHostPlugins.length}）`)),
        el(
          'div',
          { className: 'tools-ledger-catalog' },
          ...unmatchedHostPlugins.map((pl) => {
            const pzh = localizeHostPlugin(pl);
            return el(
              'div',
              { className: 'tool-ledger-row' },
              el(
                'div',
                { className: 'trait-section' },
                el('div', { className: 'tool-item-head' }, el('strong', { className: 'tool-name' }, pzh.name), el('span', { className: 'badge' }, '软件扩展')),
                pzh.desc ? el('p', { className: 'help-note' }, pzh.desc) : null,
              ),
              el(
                'div',
                { className: 'btn-row' },
                el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-ink btn-compact',
                    onClick: () => actions.quickRegisterHostPlugin({ ...pl, displayName: pzh.name, displayDesc: pzh.desc }),
                  },
                  '一键加入我的工具',
                ),
              ),
            );
          }),
        ),
      )
    : null;

  // 2. Optional Design Tools Catalog (2-Col Hairline Ledger — Zero Card Walls!)
  const catalogSection = el(
    'section',
    { className: 'tools-section' },
    el(
      'div',
      { className: 'block-head' },
      el('h3', { className: 'section-heading' }, `${unmatchedHostPlugins.length ? '3' : '2'}. 可选外部设计工具目录`),
      el('span', { className: 'help-note' }, '不强制安装，按项目实际需要选装'),
    ),
    el(
      'div',
      { className: 'tools-ledger-catalog' },
      ...catalogPending.map((tool) => {
        const zh = localizeDesignTool(tool);
        const onboardPrompt = `/${cmdPrefix}-tools 我同意接入「${zh.name}」（${zh.installHint || tool.official_url || ''}），请引导我安装并完成 MAUS 工具登记与账号权限核对。`;
        return el(
          'div',
          { className: 'tool-ledger-row' },
          el(
            'div',
            { className: 'trait-section' },
            el(
              'div',
              { className: 'tool-item-head' },
              el(
                'div',
                { className: 'btn-row' },
                el('h4', { className: 'tool-name' }, zh.name),
                el('span', { className: 'badge' }, DESIGN_ROLE_ZH[tool.role] || zh.pricingLabel),
              ),
              el('span', { className: 'help-note' }, zh.pricingLabel),
            ),
            el('p', { className: 'help-note' }, zh.bestFor),
            zh.pitfall ? el('p', { className: 'tool-pitfall-note' }, `注意：${zh.pitfall}`) : null,
          ),
          el(
            'div',
            { className: 'btn-row' },
            el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline btn-compact',
                onClick: () =>
                  deliverAction(onboardPrompt, `接入 ${zh.name} 引导指令`, actions, {
                    mode: 'quick',
                    title: `MAUS · 接入 ${zh.name}`,
                    tags: ['maus-tools'],
                  }),
              },
              '让助手帮我接入 →',
            ),
            tool.official_url
              ? el('button', { type: 'button', className: 'btn btn-ghost btn-compact', onClick: () => actions.openExternalUrl(tool.official_url) }, '官网链接 ↗')
              : null,
          ),
        );
      }),
    ),
  );

  // L2 Collapsible Drawers: Custom Tool Registration + Registry Info
  let cIdEl;
  let cNameEl;
  let cCatEl;
  let cPricingEl;
  let cKwEl;
  let cPromptEl;
  let cHintEl;
  let cUrlEl;

  const regDirDisplay = registryDir || '~/.config/make-a-useful-slop/tools';
  const registryPrompt = `/${cmdPrefix}-tools 请把我需要接入的新工具写成一份 JSON 登记文件放进 MAUS 专属目录「${regDirDisplay}/<tool-id>.json」（注意只写工具信息与调用说明，严禁包含任何密钥/Token），格式示例：\n${CUSTOM_TOOL_TEMPLATE}\n可补充 usage_guide 说明平时什么时候调用它。写完后我刷新面板就能直接看到并调用。`;

  const customSlotDrawer = el(
    'details',
    {
      className: 'panel-box',
      'data-scroll-target': 'custom-tool-form',
      open: Boolean(state.openDrawers?.customToolDrawer || toolDraft.editingId),
      onToggle: (e) => actions.setDrawerOpen('customToolDrawer', e.target.open),
    },
    el(
      'summary',
      { className: 'disclosure-summary' },
      toolDraft.editingId ? `编辑自定义工具：${toolDraft.editingId}` : '手动登记其他自用工具 / 让助手接入目录',
    ),
    el(
      'div',
      { className: 'disclosure-body' },
      el('p', { className: 'help-note' }, `只存工具名与安全关键词，禁止填密钥/Token。专属登记目录：${regDirDisplay}`),
      el(
        'div',
        { className: 'form-grid-2' },
        el(
          'label',
          { className: 'field-label' },
          el('span', {}, '工具名称'),
          (cNameEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'tool-name',
            value: toolDraft.name,
            placeholder: '例如：ValiseMemo',
            onInput: (e) => actions.setUiDraft('customToolForm', { name: e.target.value }),
          })),
        ),
        el(
          'label',
          { className: 'field-label' },
          el('span', {}, '简短代号（英文小写）'),
          (cIdEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'tool-id',
            value: toolDraft.id,
            placeholder: '例如：valise-memo',
            onInput: (e) => actions.setUiDraft('customToolForm', { id: e.target.value }),
          })),
        ),
        el(
          'label',
          { className: 'field-label' },
          el('span', {}, '工具分类'),
          (cCatEl = el(
            'select',
            {
              className: 'input-field',
              'data-focus-key': 'tool-cat',
              value: toolDraft.category,
              onChange: (e) => actions.setUiDraft('customToolForm', { category: e.target.value }),
            },
            ...CUSTOM_TOOL_CATEGORIES.map((c) => el('option', { value: c, selected: toolDraft.category === c }, TOOL_CATEGORY_LABELS[c] || c)),
          )),
        ),
        el(
          'label',
          { className: 'field-label' },
          el('span', {}, '收费或开源说明'),
          (cPricingEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'tool-pricing',
            value: toolDraft.pricing,
            placeholder: '例如：开源免费 / 自托管',
            onInput: (e) => actions.setUiDraft('customToolForm', { pricing: e.target.value }),
          })),
        ),
        el(
          'label',
          { className: 'field-label' },
          el('span', {}, '自动识别关键词（逗号分隔）'),
          (cKwEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'tool-kw',
            value: toolDraft.mcpKeywords,
            placeholder: '例如：valise, memo',
            onInput: (e) => actions.setUiDraft('customToolForm', { mcpKeywords: e.target.value }),
          })),
        ),
        el(
          'label',
          { className: 'field-label' },
          el('span', {}, '官方网址（可选 https://）'),
          (cUrlEl = el('input', {
            type: 'url',
            className: 'input-field',
            'data-focus-key': 'tool-url',
            value: toolDraft.officialUrl,
            placeholder: 'https://...',
            onInput: (e) => actions.setUiDraft('customToolForm', { officialUrl: e.target.value }),
          })),
        ),
      ),
      el(
        'label',
        { className: 'field-label' },
        el('span', {}, '常用快捷指令'),
        (cPromptEl = el('input', {
          type: 'text',
          className: 'input-field',
          'data-focus-key': 'tool-prompt',
          value: toolDraft.quickPrompt,
          placeholder: '例如：用此工具同步本次设计偏好',
          onInput: (e) => actions.setUiDraft('customToolForm', { quickPrompt: e.target.value }),
        })),
      ),
      el(
        'label',
        { className: 'field-label' },
        el('span', {}, '一句话用途说明'),
        (cHintEl = el('input', {
          type: 'text',
          className: 'input-field',
          'data-focus-key': 'tool-hint',
          value: toolDraft.onboardingHint,
          placeholder: '例如：连上对应服务后自动配合工作',
          onInput: (e) => actions.setUiDraft('customToolForm', { onboardingHint: e.target.value }),
        })),
      ),
      el(
        'div',
        { className: 'btn-row' },
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-ink',
            onClick: () => {
              const nameVal = cNameEl.value.trim();
              if (!nameVal) {
                actions.reportValidationError('请先填写「工具名称」再提交。');
                return;
              }
              const idVal = slugifyInput(cIdEl.value.trim() || nameVal, 'custom-tool');
              const kws = cKwEl.value.split(',').map((s) => s.trim()).filter(Boolean);
              const prompt = cPromptEl.value.trim();
              const entry = {
                id: idVal,
                name: nameVal,
                category: cCatEl.value,
                pricing: cPricingEl.value.trim() || '自定义',
                probe_mcp_keywords: kws,
                probe_bins: [],
                capabilities: [cCatEl.value],
                quick_prompts: prompt ? [prompt] : [],
                onboarding_hint: cHintEl.value.trim(),
                official_url: cUrlEl.value.trim(),
              };
              const baseList = toolDraft.editingId && toolDraft.editingId !== idVal
                ? manualCustomTools.filter((x) => x.id !== toolDraft.editingId && x.id !== idVal)
                : manualCustomTools.filter((x) => x.id !== idVal);
              actions.saveCustomTools([...baseList, entry], { resetForm: true });
            },
          },
          toolDraft.editingId ? '保存修改' : '保存到我的工具',
        ),
        toolDraft.editingId
          ? el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.editCustomToolIntoForm(null) }, '取消编辑')
          : null,
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-outline',
            onClick: () =>
              deliverAction(registryPrompt, '往 MAUS 专属目录登记工具指令', actions, {
                mode: 'quick',
                title: 'MAUS · 登记外部工具',
                tags: ['maus-tools'],
              }),
          },
          '让助手按标准登记新工具 →',
        ),
      ),
    ),
  );

  return el(
    'div',
    { className: 'stack-view' },
    pageHeader,
    connectedSection,
    hostPluginsSection,
    catalogSection,
    customSlotDrawer,
  );
}
