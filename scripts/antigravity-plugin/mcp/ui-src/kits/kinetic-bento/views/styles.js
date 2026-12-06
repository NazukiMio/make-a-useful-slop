import { CATEGORY_LABELS } from '../../../core/store.js';
import { sanitizeDraftCount, uniqueSlug } from '../../../core/validators.js';
import { localizeDesignTool, localizePack, localizeTag } from '../copy-zh.js';
import { deliverAction, el, safeSwatch } from '../dom.js';

const QUICK_CATEGORIES = [
  ['all', '全部'],
  ['landing', 'Landing Page'],
  ['workbench', '工作台'],
  ['ledger', '工具 / 账本'],
  ['reading', '阅读'],
];

function buildMiniWireframe(pack) {
  const light = pack.tokens?.light || {};
  const bg = safeSwatch(light['--ui-bg'], '#f6f4ec');
  const surface = safeSwatch(light['--ui-surface'], '#ffffff');
  const muted = safeSwatch(light['--ui-surface-muted'], '#ebe6d7');
  const border = safeSwatch(light['--ui-border'], '#141413');
  const accent = safeSwatch(light['--ui-accent'], '#d9381e');
  const accentInk = safeSwatch(light['--ui-accent-contrast'], '#fffdf7');
  const isSingle = pack.layout_archetype === 'single-column-ledger';

  return el(
    'div',
    {
      className: 'mini-wireframe',
      'aria-hidden': 'true',
      style: { backgroundColor: bg, borderColor: border },
    },
    el(
      'div',
      { className: 'mw-topbar', style: { backgroundColor: surface, borderColor: border } },
      el('span', { className: 'mw-bar-dot', style: { backgroundColor: border } }),
      el('span', { className: 'mw-bar-dot', style: { backgroundColor: accent } }),
    ),
    el(
      'div',
      { className: `mw-body ${isSingle ? 'single' : ''}` },
      isSingle
        ? null
        : el(
            'div',
            { className: 'mw-side', style: { backgroundColor: muted, borderColor: border } },
            el('span', { className: 'mw-bar-dot', style: { backgroundColor: border } }),
            el('span', { className: 'mw-bar-dot', style: { backgroundColor: border } }),
          ),
      el(
        'div',
        { className: 'mw-main', style: { backgroundColor: surface, borderColor: border } },
        el('span', { className: 'mw-bar-dot', style: { backgroundColor: border } }),
        el('span', { className: 'mw-cta', style: { backgroundColor: accent, color: accentInk } }, '主操作'),
      ),
    ),
  );
}

export function renderStylesView(state, actions) {
  const {
    filteredPacks = [],
    allDynamicTags = [],
    categoryFilter,
    sourceFilter,
    modeFilter,
    tagFilter,
    searchQuery,
    draftPackIds = [],
    draftLibraryIds = [],
    draftCount,
    diminishingReturnsNote,
    uiDrafts,
    openDrawers = {},
  } = state;

  const allPacks = state.data.packs || [];
  const designTools = state.data.design_tools || [];
  const designLibraries = state.data.design_libraries?.libraries || [];
  const connectedDesignTools = designTools.filter((t) => (t.detected_via || []).length > 0);
  const taste = state.data.taste_profile || {};
  const tasteDraft = uiDrafts?.taste || {
    default_mode: taste.default_mode || 'standard',
    whitespace_pref: taste.whitespace_pref || 'balanced',
    copy_voice: taste.copy_voice || '',
    newLike: '',
    newDislike: '',
  };

  const activeAdvancedCount = (sourceFilter !== 'all' ? 1 : 0) + (modeFilter !== 'all' ? 1 : 0) + (tagFilter ? 1 : 0);

  // --- Drawers inside Fixed Top Zone (collapsed by default) ---
  let urlInputEl;
  const addStyleDrawer = openDrawers.addStyleDrawer
    ? el(
        'div',
        { className: 'panel-box editorial-block', 'data-scroll-target': 'add-style-drawer' },
        el(
          'div',
          { className: 'card-head-row' },
          el('strong', {}, '添加新样式进入 MAUS'),
          el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.toggleDrawer('addStyleDrawer') }, '收起'),
        ),
        el(
          'div',
          { className: 'inline-add-row' },
          (urlInputEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'new-style-url',
            placeholder: '输入喜欢网站的链接，例如 https://linear.app',
            value: uiDrafts?.newStyleUrl || '',
            onInput: (e) => actions.setUiDraft('newStyleUrl', e.target.value),
          })),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-accent',
              onClick: () => {
                const rawUrl = urlInputEl.value.trim();
                const prompt = rawUrl
                  ? `请按照前端风格提取流程（frontend-extract.md），打开并拆解网站「${rawUrl}」的版式骨架、配色比例与字体节奏（严禁照搬第三方图片文案），打好适用场景标签并存成一套新的个人风格卡加入 MAUS 风格库。`
                  : '我想参考一个网站来沉淀新的前端风格卡。请按前端风格提取流程（frontend-extract.md）问我想参考哪家网站、适用什么场景，并帮我拆解入库。';
                deliverAction(prompt, '从网站拆解新风格指令', actions);
              },
            },
            '拆解并学习这个网站',
          ),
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
                deliverAction(
                  '我有一张参考截图或一份设计稿，想把它拆解成可复用的 MAUS 个人风格卡。请按 frontend-extract.md 引导我发给你并存入风格库。',
                  '发截图/设计稿建新风格指令',
                  actions,
                ),
            },
            '发截图 / 设计稿拆解新风格',
          ),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline btn-compact',
              onClick: () =>
                deliverAction(
                  '请分析我当前项目的界面配色、字体与布局结构，按 frontend-extract.md 提取成一套独立的个人风格卡保存进 MAUS 风格库。',
                  '从当前项目提取风格卡指令',
                  actions,
                ),
            },
            '从当前项目提取风格卡',
          ),
        ),
      )
    : null;

  const advancedFilterDrawer = openDrawers.advancedFilterDrawer
    ? el(
        'div',
        { className: 'panel-box editorial-block' },
        el(
          'div',
          { className: 'card-head-row' },
          el('strong', {}, '更多筛选与动态标签池'),
          el(
            'div',
            { className: 'btn-row' },
            el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.resetFilters() }, '重置全部筛选'),
            el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.toggleDrawer('advancedFilterDrawer') }, '收起'),
          ),
        ),
        el(
          'div',
          { className: 'filter-row' },
          el(
            'div',
            { className: 'chip-group', role: 'group', 'aria-label': '按来源筛选' },
            ...[['all', '全部来源'], ['builtin', '官方内置'], ['personal', '个人收藏']].map(([key, label]) =>
              el(
                'button',
                {
                  type: 'button',
                  className: `filter-chip ${sourceFilter === key ? 'active' : ''}`,
                  onClick: () => actions.setSourceFilter(key),
                },
                label,
              ),
            ),
          ),
          el(
            'div',
            { className: 'chip-group', role: 'group', 'aria-label': '按视觉取向筛选' },
            ...[['all', '全部取向'], ['standard', '稳健克制'], ['creative', '视觉张力']].map(([key, label]) =>
              el(
                'button',
                {
                  type: 'button',
                  className: `filter-chip ${modeFilter === key ? 'active' : ''}`,
                  onClick: () => actions.setModeFilter(key),
                },
                label,
              ),
            ),
          ),
        ),
        el(
          'div',
          { className: 'trait-section' },
          el('span', { className: 'help-note' }, '全部标签（含你新创建的自定义标签）：'),
          el(
            'div',
            { className: 'chip-row' },
            ...allDynamicTags.map((item) =>
              el(
                'button',
                {
                  type: 'button',
                  className: `filter-chip ${tagFilter === item.tag ? 'active' : ''}`,
                  onClick: () => actions.setTagFilter(item.tag),
                },
                `${localizeTag(item.tag)} (${item.count})`,
              ),
            ),
          ),
        ),
      )
    : null;

  let modeSelectEl;
  let wsSelectEl;
  let newLikeEl;
  let newDislikeEl;

  function renderTraitChips(list, field) {
    return el(
      'div',
      { className: 'chip-row' },
      ...list.map((trait) =>
        el(
          'span',
          { className: 'chip chip-editable' },
          el('span', {}, trait),
          el(
            'button',
            {
              type: 'button',
              className: 'chip-del',
              'aria-label': `删除 ${trait}`,
              onClick: () => {
                const next = list.filter((x) => x !== trait);
                actions.saveTasteProfile({ [field]: next }, { clearTraitField: '_' });
              },
            },
            '×',
          ),
        ),
      ),
    );
  }

  const visualTasteDrawer = openDrawers.visualTasteDrawer
    ? el(
        'div',
        { className: 'panel-box editorial-block' },
        el(
          'div',
          { className: 'card-head-row' },
          el('strong', {}, '我的视觉偏好（跨项目记住）'),
          el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.toggleDrawer('visualTasteDrawer') }, '收起'),
        ),
        el(
          'div',
          { className: 'form-grid-2' },
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '默认视觉取向'),
            (modeSelectEl = el(
              'select',
              {
                className: 'input-field',
                'data-focus-key': 'taste-mode',
                value: tasteDraft.default_mode,
                onChange: (e) => actions.setUiDraft('taste', { default_mode: e.target.value }),
              },
              el('option', { value: 'standard', selected: tasteDraft.default_mode === 'standard' }, '稳健克制优先（工具/后台）'),
              el('option', { value: 'creative', selected: tasteDraft.default_mode === 'creative' }, '视觉张力优先（展示/海报）'),
            )),
          ),
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '页面松紧密度'),
            (wsSelectEl = el(
              'select',
              {
                className: 'input-field',
                'data-focus-key': 'taste-ws',
                value: tasteDraft.whitespace_pref,
                onChange: (e) => actions.setUiDraft('taste', { whitespace_pref: e.target.value }),
              },
              el('option', { value: 'dense', selected: tasteDraft.whitespace_pref === 'dense' }, '紧凑高效'),
              el('option', { value: 'balanced', selected: tasteDraft.whitespace_pref === 'balanced' }, '均衡留白'),
              el('option', { value: 'airy', selected: tasteDraft.whitespace_pref === 'airy' }, '宽松呼吸感'),
            )),
          ),
        ),
        el('div', { className: 'trait-section' }, el('strong', {}, '明确喜欢的特征'), renderTraitChips(taste.liked_traits || [], 'liked_traits')),
        el(
          'div',
          { className: 'inline-add-row' },
          (newLikeEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'taste-like',
            value: tasteDraft.newLike || '',
            placeholder: '写一条你喜欢的视觉特征…',
            onInput: (e) => actions.setUiDraft('taste', { newLike: e.target.value }),
          })),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline',
              onClick: () => {
                const v = newLikeEl.value.trim();
                if (!v) {
                  actions.reportValidationError('请先填写一条「喜欢的设计特征」再添加。');
                  return;
                }
                const merged = Array.from(new Set([...(taste.liked_traits || []), v]));
                actions.saveTasteProfile({ liked_traits: merged }, { clearTraitField: 'newLike' });
              },
            },
            '+ 添加喜欢',
          ),
        ),
        el('div', { className: 'trait-section' }, el('strong', {}, '一看就嫌弃的雷区'), renderTraitChips(taste.disliked_traits || [], 'disliked_traits')),
        el(
          'div',
          { className: 'inline-add-row' },
          (newDislikeEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'taste-dislike',
            value: tasteDraft.newDislike || '',
            placeholder: '写一条你最讨厌的界面套路…',
            onInput: (e) => actions.setUiDraft('taste', { newDislike: e.target.value }),
          })),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline',
              onClick: () => {
                const v = newDislikeEl.value.trim();
                if (!v) {
                  actions.reportValidationError('请先填写一条「嫌弃的反例特征」再添加。');
                  return;
                }
                const merged = Array.from(new Set([...(taste.disliked_traits || []), v]));
                actions.saveTasteProfile({ disliked_traits: merged }, { clearTraitField: 'newDislike' });
              },
            },
            '+ 添加雷区',
          ),
        ),
        el(
          'div',
          { className: 'btn-row' },
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-ink',
              onClick: () =>
                actions.saveTasteProfile({
                  default_mode: modeSelectEl.value,
                  whitespace_pref: wsSelectEl.value,
                }),
            },
            '保存视觉偏好',
          ),
        ),
      )
    : null;

  // --- Zone 1: Compact Fixed Top Search & Quick Tags ---
  const topZone = el(
    'div',
    { className: 'picker-top-zone' },
    el(
      'div',
      { className: 'panel-box filter-panel' },
      el(
        'div',
        { className: 'picker-toolbar-row' },
        el('input', {
          type: 'search',
          className: 'input-field',
          'data-focus-key': 'styles-search',
          placeholder: '搜索风格或标签…',
          value: searchQuery,
          'aria-label': '搜索前端风格',
          onInput: (e) => actions.setSearchQuery(e.target.value),
        }),
        el(
          'button',
          {
            type: 'button',
            className: `btn ${openDrawers.addStyleDrawer ? 'btn-ink' : 'btn-accent'} btn-compact`,
            onClick: () => actions.toggleDrawer('addStyleDrawer'),
          },
          '+ 添加新样式',
        ),
        el(
          'button',
          {
            type: 'button',
            className: `btn ${openDrawers.advancedFilterDrawer ? 'btn-ink' : 'btn-outline'} btn-compact`,
            onClick: () => actions.toggleDrawer('advancedFilterDrawer'),
          },
          activeAdvancedCount ? `更多筛选 (${activeAdvancedCount})` : '更多筛选',
        ),
        el(
          'button',
          {
            type: 'button',
            className: `btn ${openDrawers.visualTasteDrawer ? 'btn-ink' : 'btn-outline'} btn-compact`,
            onClick: () => actions.toggleDrawer('visualTasteDrawer'),
          },
          '视觉偏好',
        ),
      ),
      el(
        'div',
        { className: 'chip-group', role: 'group', 'aria-label': '常用场景快捷筛选' },
        ...QUICK_CATEGORIES.map(([key, label]) =>
          el(
            'button',
            {
              type: 'button',
              className: `filter-chip ${categoryFilter === key && !tagFilter ? 'active' : ''}`,
              onClick: () => {
                if (tagFilter) actions.setTagFilter('');
                actions.setCategoryFilter(key);
              },
            },
            label,
          ),
        ),
        tagFilter
          ? el(
              'button',
              {
                type: 'button',
                className: 'filter-chip active',
                onClick: () => actions.setTagFilter(''),
              },
              `标签：${localizeTag(tagFilter)} ×`,
            )
          : null,
        (categoryFilter !== 'all' || sourceFilter !== 'all' || modeFilter !== 'all' || tagFilter || searchQuery)
          ? el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.resetFilters() }, '清空筛选')
          : null,
      ),
    ),
  );

  // --- Zone 2: Scrollable Middle Body (Cards Grid + External Design Libraries + Bundle Drawer) ---
  const styleCards = filteredPacks.map((pack) => {
    const packKey = `${pack.source || 'builtin'}:${pack.id}`;
    const isChecked = draftPackIds.includes(packKey) || (pack.source === 'builtin' && draftPackIds.includes(pack.id));
    const cats = (pack.tags?.category || []).map((c) => CATEGORY_LABELS[c] || c);
    const customTags = pack.tags?.custom || [];
    const zh = localizePack(pack);
    return el(
      'article',
      { className: `style-card ${isChecked ? 'selected' : ''}` },
      buildMiniWireframe(pack),
      el(
        'div',
        { className: 'style-card-body' },
        el(
          'div',
          { className: 'card-head-row' },
          el('h3', { className: 'card-title' }, zh.subtitle),
          el('span', { className: 'badge' }, pack.mode === 'creative' ? '视觉张力' : '稳健克制'),
        ),
        el('p', { className: 'card-summary' }, zh.summary),
        el(
          'div',
          { className: 'chip-row' },
          el('span', { className: 'chip' }, pack.source === 'personal' ? '个人收藏' : '官方内置'),
          ...cats.slice(0, 2).map((c) => el('span', { className: 'chip chip-ink' }, c)),
          ...customTags.slice(0, 3).map((t) => el('span', { className: 'chip chip-ok' }, t)),
        ),
        el(
          'div',
          { className: 'card-actions' },
          el(
            'label',
            { className: 'draft-check' },
            el('input', {
              type: 'checkbox',
              checked: isChecked,
              onChange: () => actions.toggleDraftPack(packKey),
            }),
            el('span', {}, isChecked ? '已选入对比' : '选入生成对比'),
          ),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-ink',
              onClick: () => actions.navigate('styleDetail', packKey),
            },
            '看图与详情',
          ),
        ),
      ),
    );
  });

  const addNewCard = el(
    'button',
    {
      type: 'button',
      className: 'add-style-card',
      onClick: () => {
        actions.navigate('styles', '', { openDrawer: 'addStyleDrawer', scrollTo: 'add-style-drawer' });
        actions.showToast('请在上方选择从网站拆解、发截图或从当前项目提取新样式。');
      },
    },
    el('span', { className: 'badge badge-ink' }, '+ 没有喜欢的样式？'),
    el('strong', { style: { fontSize: '15px' } }, '试试添加新样式进入 MAUS'),
    el('span', { className: 'card-summary' }, '贴一个参考网站链接，或让助手按你的截图/Figma 设计稿直接拆解成专属风格卡。'),
  );

  // External Design Libraries (Pointer-Only)
  const libDraft = uiDrafts?.libraryForm || { toolId: '', name: '', location: '', tags: '', note: '' };
  const toolOptions = connectedDesignTools.length
    ? connectedDesignTools.map((t) => ({ id: t.id, name: localizeDesignTool(t).name }))
    : [
        { id: 'figma-mcp', name: 'Figma 官方连接器' },
        { id: 'stitch-mcp', name: 'Google Stitch' },
      ];
  const defaultToolId = libDraft.toolId || toolOptions[0]?.id || 'custom';
  let libToolEl;
  let libNameEl;
  let libLocEl;
  let libTagsEl;
  let libNoteEl;

  const linkLibraryForm = openDrawers.linkLibraryDrawer
    ? el(
        'div',
        { className: 'subform-box' },
        el(
          'div',
          { className: 'form-grid-2' },
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '使用哪款已装工具'),
            (libToolEl = el(
              'select',
              {
                className: 'input-field',
                'data-focus-key': 'lib-tool',
                value: defaultToolId,
                onChange: (e) => actions.setUiDraft('libraryForm', { toolId: e.target.value }),
              },
              ...toolOptions.map((o) => el('option', { value: o.id, selected: defaultToolId === o.id }, o.name)),
              el('option', { value: 'custom', selected: defaultToolId === 'custom' }, '其他设计工具 / 本地文件'),
            )),
          ),
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '设计库名称'),
            (libNameEl = el('input', {
              type: 'text',
              className: 'input-field',
              'data-focus-key': 'lib-name',
              value: libDraft.name || '',
              placeholder: '例如：我的 Figma 品牌组件库',
              onInput: (e) => actions.setUiDraft('libraryForm', { name: e.target.value }),
            })),
          ),
        ),
        el(
          'label',
          { className: 'field-label' },
          el('span', {}, '设计文件链接或项目 ID（只记指路位置，不复制原资产）'),
          (libLocEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'lib-loc',
            value: libDraft.location || '',
            placeholder: '例如：https://www.figma.com/design/xxxx 或 Stitch 项目名',
            onInput: (e) => actions.setUiDraft('libraryForm', { location: e.target.value }),
          })),
        ),
        el(
          'div',
          { className: 'form-grid-2' },
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '用途标签（逗号分隔，自动入筛选池）'),
            (libTagsEl = el('input', {
              type: 'text',
              className: 'input-field',
              'data-focus-key': 'lib-tags',
              value: libDraft.tags || '',
              placeholder: '例如：Landing Page, 电商官网',
              onInput: (e) => actions.setUiDraft('libraryForm', { tags: e.target.value }),
            })),
          ),
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '补充提示（可选）'),
            (libNoteEl = el('input', {
              type: 'text',
              className: 'input-field',
              'data-focus-key': 'lib-note',
              value: libDraft.note || '',
              placeholder: '例如：优先取用里面的顶部导航与按钮规范',
              onInput: (e) => actions.setUiDraft('libraryForm', { note: e.target.value }),
            })),
          ),
        ),
        el(
          'div',
          { className: 'btn-row' },
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-accent',
              onClick: () => {
                const lName = libNameEl.value.trim();
                const lLoc = libLocEl.value.trim();
                if (!lName || !lLoc) {
                  actions.reportValidationError('请先填写「设计库名称」和「文件链接/项目 ID」。');
                  return;
                }
                const pickedToolId = libToolEl.value || 'custom';
                const matchedOpt = toolOptions.find((o) => o.id === pickedToolId);
                const baseId = uniqueSlug(lName, 'ext-lib', designLibraries.map((x) => x.id));
                const tagsArr = libTagsEl.value
                  .split(/[,，]/)
                  .map((s) => s.trim())
                  .filter(Boolean);
                const next = [
                  ...designLibraries,
                  {
                    id: baseId,
                    name: lName,
                    tool_id: pickedToolId,
                    tool_name: matchedOpt?.name || '外部设计工具',
                    location: lLoc,
                    tags: tagsArr,
                    note: libNoteEl.value.trim(),
                  },
                ];
                actions.saveDesignLibraries(next, { resetForm: true });
              },
            },
            '保存快捷路径',
          ),
          el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.toggleDrawer('linkLibraryDrawer') }, '取消'),
        ),
      )
    : null;

  const tfLower = tagFilter.trim().toLowerCase();
  const qLower = searchQuery.trim().toLowerCase();
  const filteredLibraries = designLibraries.filter((lib) => {
    if (tfLower) {
      const lTags = (lib.tags || []).map((t) => String(t).toLowerCase());
      if (!lTags.some((t) => t === tfLower || t.includes(tfLower))) return false;
    }
    if (qLower) {
      const hay = [lib.name, lib.tool_name, lib.location, lib.note, ...(lib.tags || [])].join(' ').toLowerCase();
      if (!hay.includes(qLower)) return false;
    }
    return true;
  });

  const librariesSection = el(
    'article',
    { className: 'panel-box tools-section' },
    el(
      'div',
      { className: 'block-head' },
      el('h2', { className: 'section-heading' }, '我的外部设计库（只记指路位置，不代管原资产）'),
      el(
        'button',
        {
          type: 'button',
          className: `btn ${openDrawers.linkLibraryDrawer ? 'btn-ink' : 'btn-accent'} btn-compact`,
          onClick: () => actions.toggleDrawer('linkLibraryDrawer'),
        },
        openDrawers.linkLibraryDrawer ? '收起接入表单' : '+ 一键接入我的外部库到 MAUS',
      ),
    ),
    connectedDesignTools.length
      ? el(
          'div',
          { className: 'chip-row' },
          el('span', { className: 'help-note' }, '已检测到设计工具：'),
          ...connectedDesignTools.map((t) => el('span', { className: 'chip chip-ok' }, localizeDesignTool(t).name)),
        )
      : el('p', { className: 'help-note' }, '暂未扫描到已装的外部设计插件；仍可先登记设计链接或先用上面风格卡。'),
    linkLibraryForm,
    filteredLibraries.length
      ? el(
          'div',
          { className: 'tools-grid' },
          ...filteredLibraries.map((lib) => {
            const libChecked = draftLibraryIds.includes(lib.id);
            const directPrompt = `请通过「${lib.tool_name || lib.tool_id}」读取我接入的设计库「${lib.name}」（位置：${lib.location}${lib.note ? `；说明：${lib.note}` : ''}），按其设计规范为当前项目制作界面。`;
            return el(
              'article',
              { className: `panel-box tool-card ${libChecked ? 'selected' : ''}` },
              el(
                'div',
                { className: 'card-head-row' },
                el('h3', { className: 'card-title' }, lib.name),
                el('span', { className: 'badge badge-ink' }, lib.tool_name || lib.tool_id),
              ),
              el('p', { className: 'mono-sm' }, lib.location),
              lib.note ? el('p', { className: 'card-summary' }, lib.note) : null,
              (lib.tags || []).length
                ? el('div', { className: 'chip-row' }, ...lib.tags.map((t) => el('span', { className: 'chip' }, t)))
                : null,
              el(
                'div',
                { className: 'card-actions' },
                el(
                  'label',
                  { className: 'draft-check' },
                  el('input', {
                    type: 'checkbox',
                    checked: libChecked,
                    onChange: () => actions.toggleDraftLibrary(lib.id),
                  }),
                  el('span', {}, libChecked ? '已选入对比' : '选入生成对比'),
                ),
                el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-outline btn-compact',
                    onClick: () => deliverAction(directPrompt, `读取外部库「${lib.name}」指令`, actions),
                  },
                  '按此库直接出稿',
                ),
                el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-danger btn-compact',
                    onClick: () => actions.saveDesignLibraries(designLibraries.filter((x) => x.id !== lib.id)),
                  },
                  '移除',
                ),
              ),
            );
          }),
        )
      : null,
  );

  // L2: Export & Import Bundle Drawer
  let importInputEl;
  let exportSelectEl;
  const bundleDrawer = el(
    'details',
    {
      className: 'panel-box disclosure-box',
      'data-scroll-target': 'bundle-drawer',
      open: Boolean(openDrawers?.bundleDrawer),
      onToggle: (e) => actions.setDrawerOpen('bundleDrawer', e.target.open),
    },
    el('summary', { className: 'disclosure-summary' }, '导入或导出风格档案'),
    el(
      'div',
      { className: 'disclosure-body' },
      allPacks.length
        ? el(
            'div',
            { className: 'inline-add-row' },
            (exportSelectEl = el(
              'select',
              {
                className: 'input-field',
                'aria-label': '选择要导出的风格档案',
                value: state.lastExportPackKey || `${allPacks[0].source}:${allPacks[0].id}`,
              },
              ...allPacks.map((p) => {
                const k = `${p.source}:${p.id}`;
                return el(
                  'option',
                  { value: k, selected: state.lastExportPackKey ? state.lastExportPackKey === k : false },
                  `${localizePack(p).subtitle}（${p.source === 'personal' ? '个人收藏' : '官方内置'}）`,
                );
              }),
            )),
            el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline',
                onClick: async () => {
                  const [src, pid] = String(exportSelectEl.value || '').split(':');
                  if (pid) await actions.exportPackBundle(pid, src || 'builtin');
                },
              },
              '导出选中风格到下方',
            ),
          )
        : null,
      (importInputEl = el('textarea', {
        className: 'textarea-code',
        'data-focus-key': 'bundle-import',
        rows: 5,
        placeholder: '把导出的风格档案内容粘贴到这里…',
        value: uiDrafts?.bundleImport ?? '',
        onInput: (e) => actions.setUiDraft('bundleImport', e.target.value),
      })),
      el(
        'div',
        { className: 'btn-row' },
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-ink',
            onClick: () => {
              const raw = importInputEl.value;
              if (!raw.trim()) {
                actions.reportValidationError('请先粘贴风格档案内容再导入。');
                return;
              }
              actions.importPackBundle(raw);
            },
          },
          '校验并存入个人风格库',
        ),
        (uiDrafts?.bundleImport || '').trim()
          ? el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline',
                onClick: () => deliverAction(importInputEl.value, '导出的风格档案内容', actions),
              },
              '复制当前导出内容',
            )
          : null,
      ),
    ),
  );

  const emptyMatchesBox = (filteredPacks.length === 0 && filteredLibraries.length === 0)
    ? el(
        'div',
        { className: 'panel-box empty-state' },
        el('p', {}, '当前筛选条件下没有匹配的风格方案，可以重置筛选或直接添加新样式。'),
        el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.resetFilters() }, '查看全部风格'),
      )
    : (filteredPacks.length === 0 && filteredLibraries.length > 0
        ? el('p', { className: 'help-note' }, `当前筛选已命中下方 ${filteredLibraries.length} 个外部设计库（内置/个人风格卡中暂无该标签）。`)
        : null);

  const scrollZone = el(
    'div',
    { className: 'picker-scroll-zone' },
    addStyleDrawer,
    advancedFilterDrawer,
    visualTasteDrawer,
    emptyMatchesBox,
    filteredPacks.length > 0 ? el('div', { className: 'styles-grid' }, ...styleCards, addNewCard) : null,
    librariesSection,
    bundleDrawer,
  );

  // --- Zone 3: Persistent Bottom Selection & Comparison Footer ---
  const chosenPackItems = draftPackIds.map((k) => {
    const hasSrc = k.includes(':');
    const src = hasSrc ? k.split(':', 2)[0] : 'builtin';
    const cleanId = hasSrc ? k.split(':', 2)[1] : k;
    const found = allPacks.find((p) => (p.source || 'builtin') === src && p.id === cleanId)
      || allPacks.find((p) => p.id === cleanId);
    const srcLabel = src === 'personal' ? '个人收藏' : '官方内置';
    const shortName = found ? localizePack(found).subtitle : cleanId;
    return {
      key: k,
      shortLabel: (src === 'personal' && !shortName.includes('个人')) ? `${shortName}(个人)` : shortName,
      label: found ? `${shortName}(${srcLabel}:${found.id})` : cleanId,
      remove: () => actions.toggleDraftPack(k),
    };
  });
  const chosenLibItems = draftLibraryIds
    .map((lid) => designLibraries.find((l) => l.id === lid))
    .filter(Boolean)
    .map((lib) => ({
      key: `lib:${lib.id}`,
      label: `${lib.tool_name || lib.tool_id}：${lib.name}（${lib.location}）`,
      shortLabel: `外部库:${lib.name}`,
      remove: () => actions.toggleDraftLibrary(lib.id),
    }));

  const totalSelected = chosenPackItems.length + chosenLibItems.length;
  const chosenSummary = totalSelected
    ? [...chosenPackItems.map((x) => x.label), ...chosenLibItems.map((x) => x.label)].join('、')
    : '请按项目用途搭配结构不同的风格';
  const draftPrompt = `请使用我选中的参考 [${chosenSummary}]，为当前项目分别生成 ${draftCount} 套布局不同的界面初稿，并汇总到可批注的对比画板里供我挑选。`;

  let draftCountEl;
  const bottomFooter = el(
    'footer',
    { className: 'picker-footer', 'aria-label': '已选风格与方案生成栏' },
    el(
      'div',
      { className: 'picker-selected-strip' },
      el('span', { className: 'badge badge-ink metric-num' }, `已选 ${totalSelected} 项`),
      ...(totalSelected
        ? [
            ...chosenPackItems.slice(0, 3).map((item) =>
              el(
                'button',
                { type: 'button', className: 'chip chip-editable', onClick: item.remove, title: '点击取消选择' },
                `${item.shortLabel} ×`,
              ),
            ),
            ...chosenLibItems.slice(0, 2).map((item) =>
              el(
                'button',
                { type: 'button', className: 'chip chip-ok', onClick: item.remove, title: '点击取消选择' },
                `${item.shortLabel} ×`,
              ),
            ),
            totalSelected > 5 ? el('span', { className: 'help-note' }, `等共 ${totalSelected} 项`) : null,
            el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.clearDraftSelection() }, '清空已选'),
          ]
        : [el('span', { className: 'help-note' }, '勾选上方风格卡或外部设计库，可同时选中多套对照出稿')]),
    ),
    el(
      'div',
      { className: 'picker-footer-row' },
      el(
        'div',
        { className: 'count-group', role: 'group', 'aria-label': '生成数量' },
        ...[3, 5].map((n) =>
          el(
            'button',
            {
              type: 'button',
              className: `filter-chip ${draftCount === n ? 'active' : ''}`,
              onClick: () => actions.setDraftCount(n),
            },
            `${n} 套`,
          ),
        ),
        (draftCountEl = el('input', {
          type: 'number',
          min: 1,
          max: 30,
          className: 'input-num',
          'data-focus-key': 'draft-count',
          value: uiDrafts?.draftCountRaw ?? String(draftCount),
          'aria-label': '自定义生成数量',
          onInput: (e) => actions.setUiDraft('draftCountRaw', e.target.value),
          onChange: (e) => actions.setDraftCount(e.target.value),
          onBlur: (e) => actions.setDraftCount(e.target.value),
        })),
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-accent',
          onClick: () => {
            const rawVal = draftCountEl?.value;
            const finalCount = rawVal !== undefined ? sanitizeDraftCount(rawVal) : draftCount;
            if (finalCount !== draftCount) actions.setDraftCount(finalCount);
            const finalPrompt = `请使用我选中的参考 [${chosenSummary}]，为当前项目分别生成 ${finalCount} 套布局不同的界面初稿，并汇总到可批注的对比画板里供我挑选。`;
            deliverAction(finalPrompt, `生成 ${finalCount} 套对比初稿指令`, actions);
          },
        },
        `让助手生成 ${draftCount} 套方案`,
      ),
    ),
    diminishingReturnsNote ? el('p', { className: 'warn-inline' }, diminishingReturnsNote) : null,
  );

  return el('section', { className: 'picker-view' }, topZone, scrollZone, bottomFooter);
}
