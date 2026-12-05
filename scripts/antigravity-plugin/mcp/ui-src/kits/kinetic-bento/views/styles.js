import { CATEGORY_LABELS } from '../../../core/store.js';
import { copyTextWithToast, el, safeSwatch } from '../dom.js';

export function renderStylesView(state, actions) {
  const { filteredPacks, categoryFilter, sourceFilter, searchQuery, draftPackIds, draftCount, diminishingReturnsNote, uiDrafts, openDrawers } = state;

  const filterBar = el(
    'div',
    { className: 'panel-box filter-panel' },
    el(
      'div',
      { className: 'filter-row' },
      el(
        'div',
        { className: 'chip-group', role: 'group', 'aria-label': '按产品品类筛选' },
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
          ['personal', '个人风格库'],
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
        placeholder: '按风格名、氛围关键词或适用场景搜索…',
        value: searchQuery,
        'aria-label': '搜索风格档案',
        onInput: (e) => actions.setSearchQuery(e.target.value),
      }),
      (categoryFilter !== 'all' || sourceFilter !== 'all' || searchQuery)
        ? el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.resetFilters() }, '重置筛选')
        : null,
    ),
  );

  const cards = filteredPacks.length
    ? filteredPacks.map((pack) => {
        const light = pack.tokens?.light || {};
        const dark = pack.tokens?.dark || {};
        const isChecked = draftPackIds.includes(pack.id);
        const cats = (pack.tags?.category || []).map((c) => CATEGORY_LABELS[c] || c);
        return el(
          'article',
          { className: `style-card ${isChecked ? 'selected' : ''}` },
          el(
            'div',
            { className: 'swatch-ribbon', 'aria-hidden': 'true' },
            el('span', { className: 'sr-seg sr-60', style: { backgroundColor: safeSwatch(light['--ui-bg'], '#f6f4ec') } }),
            el('span', { className: 'sr-seg sr-30', style: { backgroundColor: safeSwatch(light['--ui-surface-muted'], '#ebe6d7') } }),
            el('span', { className: 'sr-seg sr-10', style: { backgroundColor: safeSwatch(light['--ui-accent'], '#d9381e') } }),
            el('span', { className: 'sr-seg sr-dark', style: { backgroundColor: safeSwatch(dark['--ui-bg'], '#111110') } }),
          ),
          el(
            'div',
            { className: 'style-card-body' },
            el(
              'div',
              { className: 'card-head-row' },
              el('h3', { className: 'card-title' }, pack.name),
              el('span', { className: 'badge' }, pack.mode === 'creative' ? 'Creative' : 'Standard'),
            ),
            el('p', { className: 'card-summary' }, pack.plain_summary || '无简介'),
            el(
              'div',
              { className: 'chip-row' },
              el('span', { className: 'chip' }, pack.source === 'personal' ? '个人库' : '内置'),
              ...cats.map((c) => el('span', { className: 'chip chip-ink' }, c)),
              el('span', { className: `chip ${pack.contrast_ok ? 'chip-ok' : 'chip-warn'}` }, pack.contrast_ok ? '对比度合格' : '对比度待修'),
              pack.has_specimen ? el('span', { className: 'chip' }, '含活页标本') : null,
            ),
            pack.not_for?.length
              ? el('p', { className: 'not-for-note' }, `慎用场景：${pack.not_for.join('、')}`)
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
                  onChange: () => actions.toggleDraftPack(pack.id),
                }),
                el('span', {}, isChecked ? '已加入抽卡' : '选入抽卡'),
              ),
              el(
                'button',
                {
                  type: 'button',
                  className: 'btn btn-ink',
                  onClick: () => actions.navigate('styleDetail', pack.id),
                },
                '查看 4 页幻灯片',
              ),
            ),
          ),
        );
      })
    : [
        el(
          'div',
          { className: 'panel-box empty-state' },
          el('p', {}, '当前筛选条件下没有匹配的风格档案。'),
          el('button', { type: 'button', className: 'btn btn-accent', onClick: () => actions.resetFilters() }, '显示全部风格'),
        ),
      ];

  const draftPrompt = `请使用已选风格 [${(draftPackIds.length ? draftPackIds : ['按项目品类自动匹配']).join(', ')}] 在隔离上下文中生成 ${draftCount} 套独立页面初稿，并用 ui_artboard.py --drafts-dir 汇总为带圈选批注的对比画板。`;

  const launcher = el(
    'div',
    { className: 'panel-box launcher-bar' },
    el(
      'div',
      { className: 'launcher-main' },
      el('strong', {}, `隔离抽卡启动条（已选 ${draftPackIds.length} 套风格）`),
      el(
        'div',
        { className: 'count-group', role: 'group', 'aria-label': '抽卡数量' },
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
          value: draftCount,
          'aria-label': '自定义抽卡数量',
          onInput: (e) => actions.setDraftCount(e.target.value),
        }),
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-accent',
          onClick: () => copyTextWithToast(draftPrompt, '隔离抽卡指令', actions),
        },
        `复制 ${draftCount} 套隔离抽卡指令`,
      ),
    ),
    diminishingReturnsNote ? el('p', { className: 'warn-inline' }, diminishingReturnsNote) : null,
  );

  let importInputEl;
  const bundleDrawer = el(
    'details',
    {
      className: 'panel-box disclosure-box',
      open: Boolean(openDrawers?.bundleDrawer),
      onToggle: (e) => actions.setDrawerOpen('bundleDrawer', e.target.open),
    },
    el('summary', { className: 'disclosure-summary' }, '导入 / 导出便携风格包 JSON（折叠工具区）'),
    el(
      'div',
      { className: 'disclosure-body' },
      el('p', { className: 'help-note' }, '支持安全校验后的 ui-pack-bundle-1 JSON（自动拦截外部链接和脚本标签）。'),
      (importInputEl = el('textarea', {
        className: 'textarea-code',
        rows: 5,
        placeholder: '把导出的 ui-pack-bundle-1 JSON 粘贴到这里…',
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
                actions.reportValidationError('请先粘贴风格包 JSON 内容再导入。');
                return;
              }
              actions.importPackBundle(raw);
            },
          },
          '校验并导入到个人库',
        ),
      ),
    ),
  );

  return el(
    'section',
    { className: 'stack-view' },
    filterBar,
    el('div', { className: 'styles-grid' }, ...cards),
    launcher,
    bundleDrawer,
  );
}
