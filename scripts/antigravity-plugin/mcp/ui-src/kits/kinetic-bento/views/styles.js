import { CATEGORY_LABELS } from '../../../core/store.js';
import { localizePack } from '../copy-zh.js';
import { deliverAction, el, safeSwatch } from '../dom.js';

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
  const { filteredPacks, categoryFilter, sourceFilter, searchQuery, draftPackIds, draftCount, diminishingReturnsNote, uiDrafts, openDrawers } = state;
  const allPacks = state.data.packs || [];
  const taste = state.data.taste_profile || {};
  const tasteDraft = uiDrafts?.taste || {
    default_mode: taste.default_mode || 'standard',
    whitespace_pref: taste.whitespace_pref || 'balanced',
    copy_voice: taste.copy_voice || '',
    newLike: '',
    newDislike: '',
  };

  const filterBar = el(
    'div',
    { className: 'panel-box filter-panel' },
    el(
      'div',
      { className: 'filter-row' },
      el(
        'div',
        { className: 'chip-group', role: 'group', 'aria-label': '按用途筛选' },
        ...Object.entries(CATEGORY_LABELS).map(([key, label]) =>
          el(
            'button',
            {
              type: 'button',
              className: `filter-chip ${categoryFilter === key ? 'active' : ''}`,
              onClick: () => actions.setCategoryFilter(key),
            },
            label,
          ),
        ),
      ),
      el(
        'div',
        { className: 'chip-group', role: 'group', 'aria-label': '按来源筛选' },
        ...[
          ['all', '全部来源'],
          ['builtin', '内置原型'],
          ['personal', '个人收藏'],
        ].map(([key, label]) =>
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
    ),
    el(
      'div',
      { className: 'search-row' },
      el('input', {
        type: 'search',
        className: 'input-field',
        'data-focus-key': 'styles-search',
        placeholder: '输入风格名或用途关键词搜索…',
        value: searchQuery,
        'aria-label': '搜索界面风格',
        onInput: (e) => actions.setSearchQuery(e.target.value),
      }),
      (categoryFilter !== 'all' || sourceFilter !== 'all' || searchQuery)
        ? el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.resetFilters() }, '重置')
        : null,
    ),
  );

  const cards = filteredPacks.length
    ? filteredPacks.map((pack) => {
        const packKey = `${pack.source || 'builtin'}:${pack.id}`;
        const isChecked = draftPackIds.includes(packKey) || (pack.source === 'builtin' && draftPackIds.includes(pack.id));
        const cats = (pack.tags?.category || []).map((c) => CATEGORY_LABELS[c] || c);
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
              el('span', { className: 'badge' }, pack.mode === 'creative' ? '视觉张力' : '秩序稳健'),
            ),
            el('p', { className: 'card-summary' }, zh.summary),
            el(
              'div',
              { className: 'chip-row' },
              el('span', { className: 'chip' }, pack.source === 'personal' ? '个人收藏' : '官方内置'),
              ...cats.map((c) => el('span', { className: 'chip chip-ink' }, c)),
              el('span', { className: `chip ${pack.contrast_ok ? 'chip-ok' : 'chip-warn'}` }, pack.contrast_ok ? '对比度清晰' : '对比度偏低'),
            ),
            zh.notFor.length
              ? el('p', { className: 'not-for-note' }, `慎用：${zh.notFor.join('、')}`)
              : null,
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
                '查看详情',
              ),
            ),
          ),
        );
      })
    : [
        el(
          'div',
          { className: 'panel-box empty-state' },
          el('p', {}, '当前筛选条件下没有匹配的风格方案。'),
          el('button', { type: 'button', className: 'btn btn-accent', onClick: () => actions.resetFilters() }, '查看全部风格'),
        ),
      ];

  const chosenNames = draftPackIds.map((k) => {
    const hasSrc = k.includes(':');
    const src = hasSrc ? k.split(':', 2)[0] : 'builtin';
    const cleanId = hasSrc ? k.split(':', 2)[1] : k;
    const found = allPacks.find((p) => (p.source || 'builtin') === src && p.id === cleanId)
      || allPacks.find((p) => p.id === cleanId);
    const srcLabel = src === 'personal' ? '个人收藏' : '官方内置';
    return found ? `${localizePack(found).subtitle}(${srcLabel}:${found.id})` : cleanId;
  });
  const chosenDesc = chosenNames.length
    ? chosenNames.join('、')
    : '请按项目用途搭配结构不同的风格';
  const draftPrompt = `请使用我选中的风格 [${chosenDesc}]，为当前项目分别生成 ${draftCount} 套布局不同的界面初稿，并汇总到可批注的对比画板里供我挑选。`;

  const launcher = el(
    'div',
    { className: 'panel-box launcher-bar' },
    el(
      'div',
      { className: 'launcher-main' },
      el('strong', {}, `方案对比生成（已选 ${chosenNames.length} 套）`),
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
        el('input', {
          type: 'number',
          min: 1,
          max: 30,
          className: 'input-num',
          'data-focus-key': 'draft-count',
          value: draftCount,
          'aria-label': '自定义生成数量',
          onInput: (e) => actions.setDraftCount(e.target.value),
        }),
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-accent',
          onClick: () => deliverAction(draftPrompt, `生成 ${draftCount} 套对比初稿指令`, actions),
        },
        `让助手生成 ${draftCount} 套方案`,
      ),
    ),
    diminishingReturnsNote ? el('p', { className: 'warn-inline' }, diminishingReturnsNote) : null,
  );

  // L1: Personal Visual Taste Drawer (moved from Dev Style to Frontend Style)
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

  const visualTasteDrawer = el(
    'details',
    {
      className: 'panel-box disclosure-box',
      open: Boolean(openDrawers?.visualTasteDrawer),
      onToggle: (e) => actions.setDrawerOpen('visualTasteDrawer', e.target.open),
    },
    el('summary', { className: 'disclosure-summary' }, '我的视觉偏好（默认取向 / 留白 / 喜欢与雷区）'),
    el(
      'div',
      { className: 'disclosure-body' },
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
            el('option', { value: 'standard', selected: tasteDraft.default_mode === 'standard' }, '克制稳健优先（工具/后台推荐）'),
            el('option', { value: 'creative', selected: tasteDraft.default_mode === 'creative' }, '突出视觉张力（展示/海报推荐）'),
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
    ),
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

  return el(
    'section',
    { className: 'stack-view' },
    visualTasteDrawer,
    filterBar,
    el('div', { className: 'styles-grid' }, ...cards),
    launcher,
    bundleDrawer,
  );
}
