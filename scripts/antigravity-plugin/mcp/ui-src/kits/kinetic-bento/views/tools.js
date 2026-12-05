import { CUSTOM_TOOL_CATEGORIES, slugifyInput } from '../../../core/validators.js';
import { copyTextWithToast, el } from '../dom.js';

const TOOL_CATEGORY_LABELS = {
  design: '设计画板',
  memory: '长期记忆',
  docs: '文档资料',
  testing: '测试验收',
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
  "onboarding_hint": "接入你的个人记忆 MCP 服务即可协同",
  "official_url": "https://example.org"
}`;

export function renderToolsView(state, actions) {
  const { design_tools: designTools = [], custom_tools: customDoc } = state.data;
  const customTools = customDoc?.tools || [];
  const toolDraft = state.uiDrafts?.customToolForm || {
    editingId: '',
    id: '',
    name: '',
    category: 'memory',
    pricing: 'custom',
    mcpKeywords: '',
    officialUrl: '',
    quickPrompt: '',
    onboardingHint: '',
  };

  const connectedBuiltins = designTools.filter((t) => (t.detected_via || []).length > 0);
  const catalogPending = designTools.filter((t) => (t.detected_via || []).length === 0);

  function buildConnectedCard(tool, isCustom = false) {
    const firstPrompt = isCustom
      ? (tool.quick_prompts?.[0] || `请使用 ${tool.name} 协同处理当前项目`)
      : `请使用已连通的 ${tool.name} 为当前项目读取设计规格或协同出稿`;
    return el(
      'article',
      { className: 'panel-box tool-card tool-connected' },
      el(
        'div',
        { className: 'card-head-row' },
        el('h3', { className: 'card-title' }, tool.name),
        el('span', { className: 'badge badge-ink' }, isCustom ? (TOOL_CATEGORY_LABELS[tool.category] || tool.category) : '官方收录 · 已就绪'),
      ),
      el('p', { className: 'card-summary' }, isCustom ? (tool.onboarding_hint || '用户自定义接入工具') : tool.best_for),
      el(
        'div',
        { className: 'chip-row' },
        el('span', { className: 'chip chip-ok' }, (tool.detected_via || []).join(', ') || (isCustom ? '已注册插槽' : '已连通')),
        el('span', { className: 'chip' }, tool.pricing || 'custom'),
        ...(tool.capabilities || []).slice(0, 3).map((c) => el('span', { className: 'chip' }, c)),
      ),
      el(
        'div',
        { className: 'card-actions' },
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-accent',
            onClick: () => copyTextWithToast(firstPrompt, `${tool.name} 快捷指令`, actions),
          },
          '复制快捷指令',
        ),
        isCustom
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
                  const next = customTools.filter((x) => x.id !== tool.id);
                  actions.saveCustomTools(next);
                },
              },
              '移除插槽',
            )
          : null,
      ),
    );
  }

  const connectedSection = el(
    'section',
    { className: 'tools-section' },
    el('h2', { className: 'section-heading' }, '1. 已连通与已注册工具（优先借力，直接可调用）'),
    connectedBuiltins.length || customTools.length
      ? el(
          'div',
          { className: 'tools-grid' },
          ...connectedBuiltins.map((t) => buildConnectedCard(t, false)),
          ...customTools.map((c) => buildConnectedCard(c, true)),
        )
      : el('p', { className: 'help-note' }, '暂未在本机探测到已开启的外部设计 MCP；当前可直接使用 MAUS 零安装模式，或在下方挑选接入。'),
  );

  const catalogSection = el(
    'section',
    { className: 'tools-section' },
    el('h2', { className: 'section-heading' }, '2. 官方推荐可选工具（不擅自安装，同意后再引导）'),
    el(
      'div',
      { className: 'tools-grid' },
      ...catalogPending.map((tool) => {
        const onboardPrompt = `我同意接入 ${tool.name}（${tool.install_hint || tool.official_url || ''}），请按标准流程引导我安装并核对权限。`;
        return el(
          'article',
          { className: 'panel-box tool-card' },
          el(
            'div',
            { className: 'card-head-row' },
            el('h3', { className: 'card-title' }, tool.name),
            el('span', { className: 'badge' }, tool.pricing || 'optional'),
          ),
          el('p', { className: 'card-summary' }, tool.best_for),
          tool.pitfall ? el('p', { className: 'not-for-note' }, `避坑提醒：${tool.pitfall}`) : null,
          el('p', { className: 'help-note' }, `接入方式：${tool.install_hint || '官方配置'}`),
          el(
            'div',
            { className: 'card-actions' },
            el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline',
                onClick: () => copyTextWithToast(onboardPrompt, `${tool.name} 接入引导`, actions),
              },
              '复制「让助手帮我接入」指令',
            ),
          ),
        );
      }),
    ),
  );

  // 3. Open Custom Tool Slot
  let cIdEl;
  let cNameEl;
  let cCatEl;
  let cPricingEl;
  let cKwEl;
  let cPromptEl;
  let cHintEl;
  let cUrlEl;

  const customSlotSection = el(
    'section',
    { className: 'panel-box tools-section' },
    el(
      'div',
      { className: 'block-head' },
      el('h2', { className: 'section-heading' }, toolDraft.editingId ? `3. 编辑自定义工具：${toolDraft.editingId}` : '3. 自定义工具插件槽 (custom-tools.json)'),
      el('span', { className: 'badge' }, '开放标准 · 零密钥'),
    ),
    el('p', { className: 'help-note' }, '未进官方清单的工具（例如个人记忆库 ValiseMemo、私有 Penpot、Storybook 文档等）可按下方结构注册；所有探测与快捷动作会自动联动。为防泄漏，严禁填写密钥/Token。'),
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
          value: toolDraft.name,
          placeholder: '例如：ValiseMemo',
          onInput: (e) => actions.setUiDraft('customToolForm', { name: e.target.value }),
        })),
      ),
      el(
        'label',
        { className: 'field-label' },
        el('span', {}, '唯一 ID（小写字母与连字符）'),
        (cIdEl = el('input', {
          type: 'text',
          className: 'input-field',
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
            value: toolDraft.category,
            onChange: (e) => actions.setUiDraft('customToolForm', { category: e.target.value }),
          },
          ...CUSTOM_TOOL_CATEGORIES.map((c) => el('option', { value: c, selected: toolDraft.category === c }, `${TOOL_CATEGORY_LABELS[c]} (${c})`)),
        )),
      ),
      el(
        'label',
        { className: 'field-label' },
        el('span', {}, '费用 / 许可标注'),
        (cPricingEl = el('input', {
          type: 'text',
          className: 'input-field',
          value: toolDraft.pricing,
          placeholder: 'open-source / free / paid',
          onInput: (e) => actions.setUiDraft('customToolForm', { pricing: e.target.value }),
        })),
      ),
      el(
        'label',
        { className: 'field-label' },
        el('span', {}, 'MCP 探测关键词（逗号分隔）'),
        (cKwEl = el('input', {
          type: 'text',
          className: 'input-field',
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
          value: toolDraft.officialUrl,
          placeholder: 'https://...',
          onInput: (e) => actions.setUiDraft('customToolForm', { officialUrl: e.target.value }),
        })),
      ),
    ),
    el(
      'label',
      { className: 'field-label' },
      el('span', {}, '常用快捷指令（点击即可复制给助手）'),
      (cPromptEl = el('input', {
        type: 'text',
        className: 'input-field',
        value: toolDraft.quickPrompt,
        placeholder: '例如：用此工具同步本次设计偏好',
        onInput: (e) => actions.setUiDraft('customToolForm', { quickPrompt: e.target.value }),
      })),
    ),
    el(
      'label',
      { className: 'field-label' },
      el('span', {}, '一句话接入说明'),
      (cHintEl = el('input', {
        type: 'text',
        className: 'input-field',
        value: toolDraft.onboardingHint,
        placeholder: '例如：连上对应 MCP 后自动启用',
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
              pricing: cPricingEl.value.trim() || 'custom',
              probe_mcp_keywords: kws,
              probe_bins: [],
              capabilities: [cCatEl.value],
              quick_prompts: prompt ? [prompt] : [],
              onboarding_hint: cHintEl.value.trim(),
              official_url: cUrlEl.value.trim(),
            };
            const baseList = toolDraft.editingId && toolDraft.editingId !== idVal
              ? customTools.filter((x) => x.id !== toolDraft.editingId && x.id !== idVal)
              : customTools.filter((x) => x.id !== idVal);
            actions.saveCustomTools([...baseList, entry], { resetForm: true });
          },
        },
        toolDraft.editingId ? '保存修改' : '插入到自定义工具槽',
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
          onClick: () => copyTextWithToast(`请按如下 maus-custom-tools-1 标准帮我 onboarding 一个新工具进 custom-tools.json：\n${CUSTOM_TOOL_TEMPLATE}`, '标准 JSON 接入模板', actions),
        },
        '复制标准 JSON 接入协议',
      ),
    ),
  );

  return el('section', { className: 'stack-view' }, connectedSection, catalogSection, customSlotSection);
}
