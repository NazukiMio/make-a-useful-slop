import { SECTION_TITLE_ZH } from '../copy-zh.js';
import { deliverAction, el } from '../dom.js';

const MODULE_GROUPS = [
  {
    title: '视觉和语言',
    items: [
      { id: 'ui', label: '前端设计与视觉检查', desc: '写界面前先定风格契约，写完查对比度与真人体验。', editable: true },
      { id: 'prompt', label: '文档与提示词体积检查', desc: '限制说明文字长度，防止重要规则被稀释。', editable: true },
    ],
  },
  {
    title: '代码和安全质量',
    items: [
      { id: 'delivery', label: '真实运行验证', desc: '交付前要求跑真实测试，不拿口头保证当完成。', editable: false },
      { id: 'critique', label: '方案与范围把关', desc: '写代码前核对必要性与范围，防止越改越偏或白忙活。', editable: false, matchPrefix: 'critique:' },
      { id: 'review', label: '独立评审把关', desc: '用干净视角挑出返工点和不好用的地方。', editable: false },
      { id: 'structure', label: '模块边界检查', desc: '防止模块互相缠死、后期改不动。', editable: false },
      { id: 'security:light', label: '敏感密钥拦截（基础）', desc: '提交前拦住疑似密码、密钥和私密文件外泄。', editable: true },
      { id: 'security:full', label: '完整安全核查（严格）', desc: '涉及账号、资金或隐私数据时触发全量安全检查。', editable: true },
    ],
  },
];

function summarizeLocalizedSections(sectionsObj = {}) {
  return Object.entries(sectionsObj).map(([k, v]) => [SECTION_TITLE_ZH[k] || k, v]);
}

export function renderProjectView(state, actions) {
  const {
    project = {},
    saved_projects: savedProjects = [],
    focused_conversation: focusedConv = {},
    live_session: liveSession = {},
    recent_sessions: recentSessions = [],
    shortcut_prefix: cmdPrefix = 'maus',
  } = state.data;

  const activeSet = new Set(project.modules || []);
  let wsInputEl;
  let editNameEl;
  let editNoteEl;
  const editingPath = state.uiDrafts?.editingProjectPath || '';
  const editDraft = state.uiDrafts?.projectEditForm || { name: '', note: '' };
  const autoFollow = state.data.auto_follow_session !== false;
  const autoFollowed = Boolean(state.data.auto_followed);
  const hostFocused = focusedConv?.source === 'antigravity_host_meta' || liveSession?.source === 'antigravity_host_meta';

  const projTitleName = project.workspace_path
    ? (project.workspace_path.split('/').filter(Boolean).slice(-1)[0] || project.workspace_path)
    : '未打开项目目录';

  const activeMods = new Set(project.modules || []);
  const hasModPrefix = (prefix) => [...activeMods].some((m) => m === prefix || m.startsWith(`${prefix}:`));
  const visualOnCount = ['ui', 'prompt'].filter((m) => hasModPrefix(m)).length;
  const codeSecOnCount = ['delivery', 'critique', 'review', 'structure', 'security'].filter((m) => hasModPrefix(m)).length;
  const totalOn = visualOnCount + codeSecOnCount;

  const projBadge = !project.loaded
    ? (project.package_label || '未打开目录')
    : (project.sealed ? '严格锁定' : (project.profile_exists ? `${project.package_label || '标准'}保护 · ${totalOn}/7 项开启` : '未开启保护'));

  const pageHeader = el(
    'div',
    { className: 'page-header-strip' },
    el(
      'div',
      {},
      el('h2', { className: 'page-title' }, `${projTitleName} · 项目保护与门禁`),
      el('p', { className: 'mono-sm', style: { marginTop: '4px' } }, project.workspace_path || '尚未选择工作区目录'),
    ),
    el('span', { className: `badge ${project.sealed ? 'chip-warn' : (project.profile_exists ? 'chip-ok' : '')} metric-num` }, projBadge),
  );

  const legacyUpgradeBanner = (project.loaded && project.legacy_layout)
    ? el(
      'section',
      { className: 'upgrade-banner' },
      el(
        'div',
        { className: 'upgrade-banner-copy' },
        el('strong', {}, '检测到旧版 MAUS 目录（.guardrails/）'),
        el('p', { className: 'help-note', style: { marginTop: '4px' } }, '升级后将配置迁入 .maus/ 并改用全局冻结裁判，自动保留你的配置、封条与个人偏好（先预览，确认后再改）。'),
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-primary btn-compact',
          onClick: () => deliverAction(
            `/${cmdPrefix}-upgrade 请帮我把项目「${project.workspace_path}」从旧版 MAUS 升级到新版外置裁判与 .maus/ 配置（先只读预览变动，等我确认后再执行）。`,
            '一键升级旧版 MAUS',
            actions,
            { mode: 'current' },
          ),
        },
        '一键升级到新版 MAUS →',
      ),
    )
    : null;

  // Tier Presets (trigger onboarding / switch request honestly via deliverAction when not editable or quick switch)
  const tierPresetRow = el(
    'section',
    { className: 'tools-section' },
    el(
      'div',
      { className: 'block-head' },
      el('h3', { className: 'section-heading' }, '1. 保护档位概览'),
      el('span', { className: 'help-note' }, project.sealed ? '严格锁定项目需终端授权解封' : '按需要让助手初始化或切换档位'),
    ),
    el(
      'div',
      { className: 'tier-grid' },
      ...[
        { id: 'light', label: '轻度保护', short: '3/7 项', desc: '保留交付运行验证与基础密钥拦截，适合个人实验或快速原型。' },
        { id: 'standard', label: '标准保护', short: '5/7 项', desc: '平衡开发速度与设计质量：视觉契约、交付实测、独立评审与密钥防漏。' },
        { id: 'strict', label: '严格保护', short: '7/7 项', desc: '全量 7 项门禁开启，适用于线上生产仓库、团队协作与敏感数据场景。' },
      ].map((t) => {
        const curPreset = (project.preset || '').toLowerCase();
        const isCurrent = (t.id === 'light' && curPreset === 'light')
          || (t.id === 'standard' && (curPreset === 'standard' || curPreset === 'medium'))
          || (t.id === 'strict' && (curPreset === 'strict' || curPreset === 'heavy'));
        return el(
          'button',
          {
            type: 'button',
            className: `tier-card ${isCurrent ? 'active' : ''}`,
            onClick: () => {
              if (project.sealed) {
                actions.showToast('当前项目已严格锁定，需在终端走授权流程变更档位。');
                return;
              }
              const wsTarget = project.workspace_path ? `项目目录「${project.workspace_path}」` : '当前项目';
              deliverAction(
                `/${cmdPrefix}-onboarding 请为${wsTarget}配置或切换为 MAUS「${t.label}（${t.id}）」档位，并刷新面板状态。`,
                `切换为${t.label}`,
                actions,
                { mode: 'current' },
              );
            },
          },
          el(
            'div',
            { className: 'tool-item-head' },
            el('strong', {}, t.label),
            el('span', { className: `badge ${isCurrent ? 'badge-ink' : ''} metric-num` }, isCurrent ? `${t.short} · 当前` : t.short),
          ),
          el('p', { className: 'help-note' }, t.desc),
        );
      }),
    ),
  );

  // Left Col: Guardrail Modules Switchboard
  let leftModulesCol;
  if (!project.loaded) {
    leftModulesCol = el(
      'section',
      { className: 'ledger-panel' },
      el('h3', { className: 'section-heading' }, '2. 门禁模块独立开关'),
      el(
        'div',
        { className: 'empty-ledger-box' },
        el('strong', {}, '还没有打开项目目录'),
        el('p', { className: 'help-note' }, '如果你是直接从助手对话里打开本面板，可以让助手帮你查看并初始化当前项目，或在右侧直接填写目录路径加载。'),
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-primary',
            style: { alignSelf: 'flex-start' },
            onClick: () =>
              deliverAction(
                `/${cmdPrefix}-onboarding 请检查我当前项目的 MAUS 保护规则配置并登记到面板，再告诉我现在开启了哪些功能。`,
                '查看项目状态指令',
                actions,
                { mode: 'current' },
              ),
          },
          '让助手帮我看当前项目 →',
        ),
      ),
    );
  } else if (!project.profile_exists) {
    const initPrompt = `/${cmdPrefix}-onboarding 请在项目目录「${project.workspace_path}」帮我开启 MAUS 项目保护并登记到面板（推荐标准档，如果涉及界面开发请一并开启前端设计与视觉检查）。`;
    leftModulesCol = el(
      'section',
      { className: 'ledger-panel' },
      el('h3', { className: 'section-heading' }, '2. 门禁模块独立开关'),
      el(
        'div',
        { className: 'empty-ledger-box' },
        el('strong', {}, '这个项目还没有开启保护规则'),
        el('p', { className: 'help-note' }, '目录已经找到了，点下面按钮就可以让助手一键建好保护；建好后就能直接在这里单独开关各项模块。'),
        el('button', { type: 'button', className: 'btn btn-primary', style: { alignSelf: 'flex-start' }, onClick: () => deliverAction(initPrompt, '开启项目保护指令', actions, { mode: 'current' }) }, '让助手帮我开启项目保护 →'),
      ),
      el(
        'details',
        {
          className: 'disclosure-inline',
          open: Boolean(state.openDrawers?.projectPreviewDrawer),
          onToggle: (e) => actions.setDrawerOpen('projectPreviewDrawer', e.target.open),
        },
        el('summary', {}, '展开预览开启后包含的 7 项保护'),
        el(
          'div',
          { className: 'rule-table' },
          ...MODULE_GROUPS.flatMap((g) => g.items).map((mod) =>
            el(
              'div',
              { className: 'rule-row' },
              el('div', { className: 'rule-info' }, el('strong', {}, mod.label), el('p', { className: 'help-note' }, mod.desc)),
              el('span', { className: 'badge' }, '初始化后可配'),
            ),
          ),
        ),
      ),
    );
  } else {
    leftModulesCol = el(
      'section',
      { className: 'ledger-panel' },
      el(
        'div',
        { className: 'block-head' },
        el('h3', { className: 'section-heading' }, '2. 门禁模块独立开关'),
        el('span', { className: 'mono-sm metric-num' }, `视觉 ${visualOnCount}/2 · 代码安全 ${codeSecOnCount}/5`),
      ),
      project.sealed
        ? el('div', { className: 'sealed-banner' }, el('strong', {}, '严格防篡改锁定：'), el('span', {}, '已密封项目禁止从面板直接改动，如需调整请走终端授权解封。'))
        : null,
      ...MODULE_GROUPS.map((group) =>
        el(
          'div',
          { className: 'trait-section' },
          el('div', { className: 'ledger-kicker' }, group.title),
          el(
            'div',
            { className: 'rule-table' },
            ...group.items.map((mod) => {
              const isOn = mod.matchPrefix
                ? [...activeSet].some((m) => m.startsWith(mod.matchPrefix))
                : activeSet.has(mod.id);
              const canEdit = mod.editable && project.editable && !project.sealed;
              let stateText = isOn ? '已开启' : '未开启';
              let stateCls = isOn ? 'chip-ok' : '';
              if (project.sealed) {
                stateText = isOn ? '锁定开启' : '锁定关闭';
                stateCls = 'chip-warn';
              } else if (!mod.editable) {
                stateText = isOn ? '随档位开启' : '仅严格档开启';
              }
              return el(
                'div',
                { className: 'rule-row' },
                el(
                  'div',
                  { className: 'rule-info' },
                  el('div', { className: 'rule-title-line' }, el('strong', {}, mod.label), el('span', { className: `badge ${stateCls}` }, stateText)),
                  el('p', { className: 'help-note' }, mod.desc),
                ),
                el(
                  'div',
                  { className: 'rule-control' },
                  canEdit
                    ? el(
                        'button',
                        {
                          type: 'button',
                          className: `btn btn-compact ${isOn ? 'btn-outline' : 'btn-ink'}`,
                          onClick: () => actions.toggleProjectModule(mod.id, !isOn),
                        },
                        isOn ? '关闭此项' : '开启此项',
                      )
                    : el('span', { className: 'mono-sm' }, project.sealed ? '已锁定' : (isOn ? '基础默认' : '严格档专属')),
                ),
              );
            }),
          ),
        ),
      ),
    );
  }

  // Gitignore section (for loaded projects)
  const giState = project.gitignore || {
    present: false,
    local_only: false,
    ignore_artifacts: true,
    ignore_preferences: true,
    ignore_deferred: false,
    custom_entries: [],
  };
  const savedGiDraft = state.uiDrafts?.gitignoreDraft?.workspace_path === (project.workspace_path || '')
    ? state.uiDrafts.gitignoreDraft
    : null;
  const giForm = savedGiDraft || {
    workspace_path: project.workspace_path || '',
    ignore_artifacts: giState.ignore_artifacts !== false,
    ignore_preferences: giState.ignore_preferences !== false,
    ignore_deferred: Boolean(giState.ignore_deferred),
    custom_text: Array.isArray(giState.custom_entries) ? giState.custom_entries.join('\n') : '',
  };
  const syncGiDraft = () => actions.setUiDraft('gitignoreDraft', {
    workspace_path: project.workspace_path || '',
    ignore_artifacts: giArtEl ? giArtEl.checked : giForm.ignore_artifacts,
    ignore_preferences: giPrefEl ? giPrefEl.checked : giForm.ignore_preferences,
    ignore_deferred: giDefEl ? giDefEl.checked : giForm.ignore_deferred,
    custom_text: giCustomEl ? giCustomEl.value : giForm.custom_text,
  });
  let giArtEl;
  let giPrefEl;
  let giDefEl;
  let giCustomEl;
  const parseCustomLines = (raw) => String(raw || '').split(/[\n,]+/).map((s) => s.trim()).filter(Boolean);
  const gitignorePanel = project.loaded
    ? el(
      'section',
      { className: 'ledger-panel' },
      el(
        'div',
        { className: 'block-head' },
        el('h3', { className: 'section-heading' }, '3. Git 提交忽略规则（.gitignore）'),
        el(
          'span',
          { className: `badge ${giState.present ? 'chip-ok' : (giState.local_only ? 'chip-warn' : '')}` },
          giState.present ? '已同步 MAUS 区块' : (giState.local_only ? '本地私有模式' : '未写入，默认推荐'),
        ),
      ),
      el(
        'p',
        { className: 'help-note' },
        giState.local_only
          ? '当前使用本机私有模式（.git/info/exclude），通常无需改动 .gitignore；如需同步团队区块可手动写入。'
          : '只管理 .gitignore 中的 # MAUS-START..# MAUS-END 区块，不动仓库原有的其它忽略规则。',
      ),
      el(
        'div',
        { className: 'gitignore-list' },
        el(
          'label',
          { className: 'gitignore-check-row' },
          giArtEl = el('input', { type: 'checkbox', checked: giForm.ignore_artifacts, onChange: syncGiDraft }),
          el('div', { className: 'rule-info' }, el('strong', {}, 'artifacts/'), el('p', { className: 'help-note' }, '验证报告、日志与 UI 截图（推荐忽略，不进 git）')),
        ),
        el(
          'label',
          { className: 'gitignore-check-row' },
          giPrefEl = el('input', { type: 'checkbox', checked: giForm.ignore_preferences, onChange: syncGiDraft }),
          el('div', { className: 'rule-info' }, el('strong', {}, '.maus/preferences.json'), el('p', { className: 'help-note' }, '本项目个人开发偏好（推荐忽略；取消勾选即可团队共享入库）')),
        ),
        el(
          'label',
          { className: 'gitignore-check-row' },
          giDefEl = el('input', { type: 'checkbox', checked: giForm.ignore_deferred, onChange: syncGiDraft }),
          el('div', { className: 'rule-info' }, el('strong', {}, 'docs/spec/deferred.md'), el('p', { className: 'help-note' }, '搁置想法清单（默认入库由团队共享，可选仅本机忽略）')),
        ),
      ),
      el(
        'div',
        { className: 'field-block', style: { marginTop: '10px' } },
        el('label', { className: 'field-label', htmlFor: 'gitignore-custom-input' }, '附加自定义忽略条目（每行或逗号分隔）'),
        giCustomEl = el('textarea', {
          id: 'gitignore-custom-input',
          className: 'textarea-code',
          rows: 2,
          value: giForm.custom_text,
          placeholder: '例如：.maus/tmp/\n*.local.log',
          onInput: syncGiDraft,
        }),
      ),
      el(
        'div',
        { className: 'btn-row', style: { marginTop: '10px' } },
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-primary btn-compact',
            onClick: () => actions.syncGitignore({
              ignore_artifacts: Boolean(giArtEl?.checked),
              ignore_preferences: Boolean(giPrefEl?.checked),
              ignore_deferred: Boolean(giDefEl?.checked),
              custom_entries: parseCustomLines(giCustomEl?.value),
            }),
          },
          '保存并同步到 .gitignore',
        ),
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-outline btn-compact',
            onClick: () => actions.syncGitignore({
              ignore_artifacts: true,
              ignore_preferences: true,
              ignore_deferred: false,
              custom_entries: [],
            }),
          },
          '恢复默认推荐',
        ),
      ),
    )
    : null;

  const leftCol = project.loaded ? el('div', { className: 'stack-view' }, leftModulesCol, gitignorePanel) : leftModulesCol;

  // Right Col: Live Session + Design Brief/Contract + Remembered Projects
  const liveSessionBlock = el(
    'div',
    { className: 'trait-section' },
    el(
      'div',
      { className: 'block-head' },
      el('h3', { className: 'section-heading' }, '3. 实时对话接入'),
      el(
        'div',
        { className: 'btn-row' },
        el(
          'button',
          {
            type: 'button',
            className: `btn btn-compact ${autoFollow ? 'btn-ink' : 'btn-outline'}`,
            onClick: () => actions.setAutoFollow(!autoFollow),
          },
          autoFollow ? '自动跟随：开' : '自动跟随：关',
        ),
        el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.syncStudioState() }, '检测最新对话'),
      ),
    ),
    liveSession?.workspace_path
      ? el(
          'div',
          { className: 'rule-row' },
          el(
            'div',
            { className: 'rule-info' },
            el(
              'div',
              { className: 'rule-title-line' },
              el('strong', {}, liveSession.name || liveSession.workspace_path),
              el('span', { className: `badge ${liveSession.is_registered ? 'chip-ok' : ''}` }, liveSession.is_registered ? '已接入列表' : '未登记'),
              hostFocused ? el('span', { className: 'badge chip-ok' }, '侧栏聚焦中') : null,
            ),
            el('p', { className: 'mono-sm' }, liveSession.workspace_path),
          ),
          el(
            'div',
            { className: 'btn-row' },
            liveSession.workspace_path === project.workspace_path
              ? [
                  el('span', { className: 'badge chip-ok' }, autoFollowed ? '✓ 已自动跟随' : '✓ 当前会话'),
                  !liveSession.is_registered
                    ? el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.bindLiveSession(liveSession.workspace_path) }, '+ 记住')
                    : null,
                ]
              : el(
                  'button',
                  { type: 'button', className: 'btn btn-primary btn-compact', onClick: () => actions.bindLiveSession(liveSession.workspace_path) },
                  liveSession.is_registered ? '切换至此对话' : '接入并记住',
                ),
          ),
        )
      : focusedConv?.conversation_id
        ? el('p', { className: 'help-note' }, focusedConv.title ? `已聚焦临时对话「${focusedConv.title}」（无绑定项目目录）。` : '已聚焦无项目临时对话。')
        : el(
            'div',
            { className: 'btn-row' },
            el('span', { className: 'help-note' }, `在对话输入 /${cmdPrefix}-studio 或点右侧按钮自动抓目录：`),
            el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline btn-compact',
                onClick: () =>
                  deliverAction(
                    `/${cmdPrefix}-studio 请立即把当前对话的工作区路径传给 open_maus_studio 并接入项目列表。`,
                    '将当前对话接入 MAUS',
                    actions,
                    { mode: 'current' },
                  ),
              },
              '让当前对话接入 MAUS',
            ),
          ),
    recentSessions.some((rs) => !rs.is_registered && rs.workspace_path !== liveSession?.workspace_path)
      ? el(
          'div',
          { className: 'btn-row' },
          ...recentSessions
            .filter((rs) => !rs.is_registered && rs.workspace_path !== liveSession?.workspace_path)
            .slice(0, 3)
            .map((rs) =>
              el('button', { type: 'button', className: 'filter-chip', onClick: () => actions.bindLiveSession(rs.workspace_path) }, `+ 一键接入：${rs.name || rs.workspace_path}`),
            ),
        )
      : null,
  );

  const briefSections = summarizeLocalizedSections(project.design_brief?.sections || {});
  const packSections = summarizeLocalizedSections(project.frontend_pack?.sections || {});

  const contractBlock = el(
    'div',
    { className: 'subform-box' },
    el(
      'div',
      { className: 'block-head' },
      el('h3', { className: 'section-heading' }, '4. 设计立项与风格契约'),
      el('span', { className: `badge ${project.design_brief?.present ? 'chip-ok' : ''}` }, project.design_brief?.present ? '立项就绪' : '待建立'),
    ),
    el('div', { className: 'ledger-kv-row' }, el('span', { className: 'muted' }, '设计立项 (brief.md)'), el('strong', {}, project.design_brief?.present ? '✓ 已有记录' : '尚未建立')),
    el('div', { className: 'ledger-kv-row' }, el('span', { className: 'muted' }, '前端视觉契约'), el('strong', {}, project.frontend_pack?.present ? '✓ 已绑定' : '未绑定（去「前端风格」挑一套）')),
    (briefSections.length || packSections.length)
      ? el(
          'details',
          { className: 'disclosure-inline' },
          el('summary', {}, '查看立项与契约摘要字段'),
          el(
            'div',
            { className: 'disclosure-body' },
            briefSections.length ? el('ul', { className: 'plain-list' }, ...briefSections.map(([k, v]) => el('li', {}, `${k}：${v}`))) : null,
            packSections.length ? el('ul', { className: 'plain-list' }, ...packSections.map(([k, v]) => el('li', {}, `${k}：${v}`))) : null,
          ),
        )
      : null,
  );

  const savedProjectsBlock = el(
    'div',
    { className: 'subform-box' },
    el('div', { className: 'block-head' }, el('h3', { className: 'section-heading metric-num' }, `5. 已记住项目列表（${savedProjects.length}）`)),
    el(
      'div',
      { className: 'inline-add-row' },
      (wsInputEl = el('input', {
        type: 'text',
        className: 'input-field',
        'data-focus-key': 'ws-path',
        value: state.uiDrafts?.workspacePath ?? project.workspace_path ?? '',
        placeholder: '输入项目文件夹路径，例如 /Users/you/my-app',
        'aria-label': '项目目录路径',
        onInput: (e) => actions.setUiDraft('workspacePath', e.target.value),
      })),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-ink',
          onClick: () => {
            const val = wsInputEl.value.trim();
            if (!val) {
              actions.reportValidationError('请先填写项目文件夹完整路径再加载。');
              return;
            }
            actions.selectProject(val);
          },
        },
        '加载并记住',
      ),
    ),
    project.error ? el('p', { className: 'warn-inline' }, project.error) : null,
    savedProjects.length
      ? el(
          'div',
          { className: 'rule-table' },
          ...savedProjects.map((sp) => {
            const isCur = sp.workspace_path === project.workspace_path;
            const isEditing = editingPath === sp.workspace_path;
            const pkgStatus = sp.exists === false
              ? '目录不存在'
              : (sp.sealed ? '严格锁定' : (sp.profile_exists ? `${sp.package_label || '标准'}档` : '未开启'));
            return el(
              'div',
              { className: 'rule-row' },
              el(
                'div',
                { className: 'rule-info' },
                el(
                  'div',
                  { className: 'rule-title-line' },
                  el('strong', {}, `${sp.pinned ? '★ ' : ''}${sp.name || sp.workspace_path}`),
                  isCur ? el('span', { className: 'badge chip-ok' }, '当前使用') : null,
                  el('span', { className: `badge ${sp.exists === false ? 'chip-warn' : ''}` }, pkgStatus),
                ),
                el('p', { className: 'mono-sm' }, sp.workspace_path),
                sp.note ? el('p', { className: 'help-note' }, sp.note) : null,
                isEditing
                  ? el(
                      'div',
                      { className: 'inline-edit-panel' },
                      (editNameEl = el('input', {
                        type: 'text',
                        className: 'input-field',
                        'data-focus-key': 'proj-edit-name',
                        placeholder: '项目显示别名',
                        value: editDraft.name ?? '',
                        onInput: (e) => actions.setUiDraft('projectEditForm', { name: e.target.value }),
                      })),
                      (editNoteEl = el('input', {
                        type: 'text',
                        className: 'input-field',
                        'data-focus-key': 'proj-edit-note',
                        placeholder: '备注一句用途',
                        value: editDraft.note ?? '',
                        onInput: (e) => actions.setUiDraft('projectEditForm', { note: e.target.value }),
                      })),
                      el(
                        'div',
                        { className: 'btn-row' },
                        el(
                          'button',
                          {
                            type: 'button',
                            className: 'btn btn-primary btn-compact',
                            onClick: () => {
                              const nextName = editNameEl.value.trim();
                              if (!nextName) {
                                actions.reportValidationError('项目名称不能为空。');
                                return;
                              }
                              actions.updateProject({ workspace_path: sp.workspace_path, name: nextName, note: editNoteEl.value.trim() });
                            },
                          },
                          '保存',
                        ),
                        el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.cancelEditProject() }, '取消'),
                      ),
                    )
                  : null,
              ),
              el(
                'div',
                { className: 'btn-row' },
                (!isCur && sp.exists !== false)
                  ? el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.selectProject(sp.workspace_path) }, '切换')
                  : null,
                el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-outline btn-compact',
                    onClick: () => actions.updateProject({ workspace_path: sp.workspace_path, pinned: !sp.pinned }),
                  },
                  sp.pinned ? '取消置顶' : '置顶',
                ),
                !isEditing
                  ? el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.startEditProject(sp) }, '编辑')
                  : null,
                el('button', { type: 'button', className: 'btn btn-danger btn-compact', onClick: () => actions.removeProject(sp.workspace_path) }, '移除'),
              ),
            );
          }),
        )
      : el('p', { className: 'help-note' }, '还没有登记过项目；可从上方一键接入当前对话或输入路径加载。'),
  );

  const rightCol = el('section', { className: 'ledger-panel' }, liveSessionBlock, contractBlock, savedProjectsBlock);

  return el('div', { className: 'stack-view' }, pageHeader, legacyUpgradeBanner, tierPresetRow, el('div', { className: 'two-col-form' }, leftCol, rightCol));
}
