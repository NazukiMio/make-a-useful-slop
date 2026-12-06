import { CUSTOM_TOOL_CATEGORIES, slugifyInput } from '../../../core/validators.js';
import { formatDetectedViaZh, localizeDesignTool, localizeHostPlugin } from '../copy-zh.js';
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
    tools_registry_dir: registryDir = '',
    shortcut_prefix: cmdPrefix = 'maus',
  } = state.data;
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
  const catalogPending = designTools.filter((t) => (t.detected_via || []).length === 0);
  const customIds = new Set(customTools.map((c) => c.id));
  const unmatchedHostPlugins = hostPlugins.filter(
    (p) => !(p.matched_tool_ids || []).length && !customIds.has(slugifyInput(p.id, 'host-plugin')),
  );

  function buildConnectedCard(tool, isCustom = false) {
    const isRegistry = Boolean(tool.registry_file);
    const zh = isCustom ? null : localizeDesignTool(tool);
    const dispName = isCustom ? tool.name : zh.name;
    const summaryText = isCustom
      ? (tool.usage_guide || tool.onboarding_hint || '已登记的自用工具')
      : zh.bestFor;
    const viaChips = (tool.detected_via || []).map((tag) => el('span', { className: 'chip chip-ok' }, formatDetectedViaZh(tag)));
    const firstPrompt = isCustom
      ? (tool.quick_prompts?.[0] || `请使用已登记的工具「${tool.name}」协同处理当前项目`)
      : `请直接使用已装好的 ${tool.name} 为当前项目读取设计或协助出稿`;

    return el(
      'article',
      { className: 'panel-box tool-card tool-connected' },
      el(
        'div',
        { className: 'card-head-row' },
        el('h3', { className: 'card-title' }, dispName),
        el('span', { className: 'badge badge-ink' }, isCustom ? (TOOL_CATEGORY_LABELS[tool.category] || tool.category) : zh.pricingLabel),
      ),
      el('p', { className: 'card-summary' }, summaryText),
      el(
        'div',
        { className: 'chip-row' },
        ...(viaChips.length ? viaChips : [el('span', { className: 'chip' }, isCustom ? '已收录进个人清单' : '已就绪')]),
      ),
      el(
        'div',
        { className: 'card-actions' },
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-accent',
            onClick: () => deliverAction(firstPrompt, `${dispName} 调用指令`, actions, { mode: 'current' }),
          },
          '让助手立即使用',
        ),
        (isCustom && !isRegistry)
          ? el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline',
                onClick: () => actions.editCustomToolIntoForm(tool),
              },
              '编辑',
            )
          : null,
        isCustom
          ? el(
              'button',
              {
                type: 'button',
                className: 'btn btn-danger',
                onClick: () => {
                  if (isRegistry) {
                    actions.removeRegistryTool(tool.registry_file);
                  } else {
                    const next = manualCustomTools.filter((x) => x.id !== tool.id);
                    actions.saveCustomTools(next);
                  }
                },
              },
              '移除',
            )
          : null,
      ),
    );
  }

  // L0: Ready & Connected Tools
  const connectedSection = el(
    'section',
    { className: 'tools-section' },
    el('h2', { className: 'section-heading' }, '1. 已安装并可调用的工具'),
    connectedBuiltins.length || customTools.length
      ? el(
          'div',
          { className: 'tools-grid' },
          ...connectedBuiltins.map((t) => buildConnectedCard(t, false)),
          ...customTools.map((c) => buildConnectedCard(c, true)),
        )
      : el('p', { className: 'help-note' }, '当前尚未检测到已安装的外接设计工具；没有外部工具也能直接用内置方案，或在下方挑一款让助手帮你装。'),
  );

  // L1: Unmatched Plugins Discovered in Host
  const hostPluginsSection = unmatchedHostPlugins.length
    ? el(
        'section',
        { className: 'panel-box tools-section' },
        el('div', { className: 'block-head' }, el('h2', { className: 'section-heading' }, '2. 软件里已装的扩展'), el('span', { className: 'badge' }, `${unmatchedHostPlugins.length} 个`)),
        el(
          'div',
          { className: 'plugin-pill-row' },
          ...unmatchedHostPlugins.map((pl) => {
            const pzh = localizeHostPlugin(pl);
            return el(
              'div',
              { className: 'plugin-row-card' },
              el(
                'div',
                { className: 'rule-info' },
                el('strong', {}, pzh.name),
                pzh.desc ? el('p', { className: 'help-note' }, pzh.desc) : null,
              ),
              el(
                'button',
                {
                  type: 'button',
                  className: 'btn btn-ink',
                  onClick: () => actions.quickRegisterHostPlugin({ ...pl, displayName: pzh.name, displayDesc: pzh.desc }),
                },
                '一键加入我的工具',
              ),
            );
          }),
        ),
      )
    : null;

  // L1: Optional Recommended Design Tools (all localized Chinese)
  const catalogSection = el(
    'section',
    { className: 'tools-section' },
    el('h2', { className: 'section-heading' }, `${unmatchedHostPlugins.length ? '3' : '2'}. 可选设计工具`),
    el(
      'div',
      { className: 'tools-grid' },
      ...catalogPending.map((tool) => {
        const zh = localizeDesignTool(tool);
        const onboardPrompt = `/${cmdPrefix}-tools 我同意接入「${zh.name}」（${zh.installHint || tool.official_url || ''}），请引导我安装并完成 MAUS 工具登记与账号权限核对。`;
        return el(
          'article',
          { className: 'panel-box tool-card' },
          el(
            'div',
            { className: 'card-head-row' },
            el('h3', { className: 'card-title' }, zh.name),
            el('span', { className: 'badge' }, zh.pricingLabel),
          ),
          el('p', { className: 'card-summary' }, zh.bestFor),
          zh.pitfall ? el('p', { className: 'not-for-note' }, `注意：${zh.pitfall}`) : null,
          el(
            'div',
            { className: 'card-actions' },
            el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline',
                onClick: () =>
                  deliverAction(onboardPrompt, `接入 ${zh.name} 引导指令`, actions, {
                    mode: 'quick',
                    title: `MAUS · 接入 ${zh.name}`,
                    tags: ['maus-tools'],
                  }),
              },
              '让助手帮我接入',
            ),
            tool.official_url
              ? el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-outline btn-compact',
                    onClick: () => actions.openExternalUrl(tool.official_url),
                  },
                  '官网链接',
                )
              : null,
          ),
        );
      }),
    ),
  );

  // L2: Manual Custom Tool Drawer (auto-opens & scrolls on Edit)
  let cIdEl;
  let cNameEl;
  let cCatEl;
  let cPricingEl;
  let cKwEl;
  let cPromptEl;
  let cHintEl;
  let cUrlEl;

  const customSlotDrawer = el(
    'details',
    {
      className: 'panel-box disclosure-box',
      'data-scroll-target': 'custom-tool-form',
      open: Boolean(state.openDrawers?.customToolDrawer || toolDraft.editingId),
      onToggle: (e) => actions.setDrawerOpen('customToolDrawer', e.target.open),
    },
    el(
      'summary',
      { className: 'disclosure-summary' },
      toolDraft.editingId ? `编辑工具：${toolDraft.editingId}` : '手动登记其他工具',
    ),
    el(
      'div',
      { className: 'disclosure-body' },
      el('p', { className: 'help-note' }, '只存工具名与安全关键词，禁止填密钥/Token。'),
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
          ? el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline',
                onClick: () => actions.editCustomToolIntoForm(null),
              },
              '取消编辑',
            )
          : null,
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-outline',
            onClick: () =>
              deliverAction(
                `/${cmdPrefix}-tools 请按如下标准帮我接入一个新工具：\n${CUSTOM_TOOL_TEMPLATE}`,
                '标准工具接入模板',
                actions,
                {
                  mode: 'quick',
                  title: 'MAUS · 接入外部工具',
                  tags: ['maus-tools'],
                },
              ),
          },
          '让助手按标准帮我接工具',
        ),
      ),
    ),
  );

  const regDirDisplay = registryDir || '~/.config/make-a-useful-slop/tools';
  const registryPrompt = `/${cmdPrefix}-tools 请把我需要接入的新工具写成一份 JSON 登记文件放进 MAUS 专属目录「${regDirDisplay}/<tool-id>.json」（注意只写工具信息与调用说明，严禁包含任何密钥/Token），格式示例：\n${CUSTOM_TOOL_TEMPLATE}\n可补充 usage_guide 说明平时什么时候调用它。写完后我刷新面板就能直接看到并调用。`;

  const registryCard = el(
    'article',
    { className: 'panel-box tools-section' },
    el(
      'div',
      { className: 'block-head' },
      el('h2', { className: 'section-heading' }, '没扫到的新工具？让助手登记进 MAUS'),
      el('span', { className: 'badge' }, '跨助手通用'),
    ),
    el('p', { className: 'help-note' }, '点击下方按钮，助手装好新工具后就会顺手写进 MAUS 的工具清单，刷新面板立刻可用。'),
    el(
      'div',
      { className: 'btn-row' },
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-accent',
          onClick: () =>
            deliverAction(registryPrompt, '往 MAUS 专属目录登记工具指令', actions, {
              mode: 'quick',
              title: 'MAUS · 登记外部工具',
              tags: ['maus-tools'],
            }),
        },
        '让助手把新工具登记进 MAUS',
      ),
    ),
    el(
      'details',
      { className: 'disclosure-inline' },
      el('summary', {}, '技术细节：查看工具登记目录位置'),
      el('p', { className: 'mono-sm' }, regDirDisplay),
    ),
  );

  return el(
    'section',
    { className: 'stack-view' },
    connectedSection,
    hostPluginsSection,
    registryCard,
    catalogSection,
    customSlotDrawer,
  );
}
