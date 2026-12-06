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
    project,
    saved_projects: savedProjects = [],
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

  const liveSessionCard = el(
    'article',
    { className: 'panel-box' },
    el(
      'div',
      { className: 'block-head' },
      el('h2', {}, '把当前对话接入 MAUS'),
      el(
        'button',
        { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.syncStudioState() },
        '检测最新对话',
      ),
    ),
    liveSession?.workspace_path
      ? el(
          'div',
          { className: 'rule-row rule-active' },
          el(
            'div',
            { className: 'rule-info' },
            el(
              'div',
              { className: 'rule-title-line' },
              el('strong', {}, liveSession.name || liveSession.workspace_path),
              el('span', { className: `chip ${liveSession.is_registered ? 'chip-ok' : ''}` }, liveSession.is_registered ? '已接入列表' : '未登记'),
            ),
            el('p', { className: 'mono-sm' }, liveSession.workspace_path),
          ),
          el(
            'div',
            { className: 'btn-row' },
            !liveSession.is_registered || liveSession.workspace_path !== project.workspace_path
              ? el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-accent',
                    onClick: () => actions.bindLiveSession(liveSession.workspace_path),
                  },
                  liveSession.is_registered ? '一键切换至此对话项目' : '一键接入当前对话并记住',
                )
              : el('span', { className: 'chip chip-ok' }, '✓ 已接入当前会话'),
          ),
        )
      : el(
          'div',
          { className: 'live-session-box' },
          el('p', { className: 'help-note' }, `在目标项目对话里输入 /${cmdPrefix}-studio，或点「检测最新对话」即可自动抓取目录。`),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-accent btn-compact',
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
    recentSessions.some((rs) => !rs.is_registered)
      ? el(
          'div',
          { className: 'chip-row' },
          ...recentSessions
            .filter((rs) => !rs.is_registered)
            .slice(0, 4)
            .map((rs) =>
              el(
                'button',
                {
                  type: 'button',
                  className: 'mini-pack-chip',
                  onClick: () => actions.bindLiveSession(rs.workspace_path),
                },
                `+ 一键接入：${rs.name || rs.workspace_path}`,
              ),
            ),
        )
      : null,
  );

  const projBadge = !project.loaded
    ? (project.package_label || '未打开目录')
    : (project.profile_exists ? (project.package_label || '已开启') : '未开启保护');

  const wsBar = el(
    'article',
    { className: 'panel-box' },
    el(
      'div',
      { className: 'block-head' },
      el('h2', {}, '当前项目目录'),
      el('span', { className: `badge ${project.sealed ? 'badge-warn' : 'badge-ink'}` }, projBadge),
    ),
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
        '加载并记住目录',
      ),
    ),
    project.error ? el('p', { className: 'warn-inline' }, project.error) : null,
    project.sealed
      ? el('div', { className: 'sealed-banner' }, el('strong', {}, '严格防篡改锁定：'), el('span', {}, '已密封的项目不能从面板直接改动，如需调整请让助手在终端走人类授权解封。'))
      : null,
  );

  const savedListCard = el(
    'article',
    { className: 'panel-box' },
    el(
      'div',
      { className: 'block-head' },
      el('h2', {}, '项目列表管理'),
      el('span', { className: 'badge' }, `${savedProjects.length} 个`),
    ),
    savedProjects.length
      ? el(
          'div',
          { className: 'rule-table' },
          ...savedProjects.map((sp) => {
            const isCur = sp.workspace_path === project.workspace_path;
            const isEditing = editingPath === sp.workspace_path;
            const pkgStatus = sp.exists === false
              ? '目录不存在'
              : (sp.sealed ? '严格锁定' : (sp.profile_exists ? `${sp.package_label || '标准'}档` : '未开启保护'));
            return el(
              'div',
              { className: `rule-row ${isCur ? 'rule-active' : ''}` },
              el(
                'div',
                { className: 'rule-info' },
                el(
                  'div',
                  { className: 'rule-title-line' },
                  sp.pinned ? el('span', { className: 'chip chip-ok' }, '★ 置顶') : null,
                  el('strong', {}, sp.name || sp.workspace_path),
                  isCur ? el('span', { className: 'chip chip-ok' }, '当前使用中') : null,
                  el('span', { className: `chip ${sp.exists === false ? 'chip-warn' : ''}` }, pkgStatus),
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
                            className: 'btn btn-accent btn-compact',
                            onClick: () => {
                              const nextName = editNameEl.value.trim();
                              if (!nextName) {
                                actions.reportValidationError('项目名称不能为空。');
                                return;
                              }
                              actions.updateProject({
                                workspace_path: sp.workspace_path,
                                name: nextName,
                                note: editNoteEl.value.trim(),
                              });
                            },
                          },
                          '保存',
                        ),
                        el(
                          'button',
                          {
                            type: 'button',
                            className: 'btn btn-outline btn-compact',
                            onClick: () => actions.cancelEditProject(),
                          },
                          '取消',
                        ),
                      ),
                    )
                  : null,
              ),
              el(
                'div',
                { className: 'btn-row' },
                (!isCur && sp.exists !== false)
                  ? el(
                      'button',
                      {
                        type: 'button',
                        className: 'btn btn-outline btn-compact',
                        onClick: () => actions.selectProject(sp.workspace_path),
                      },
                      '切换使用',
                    )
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
                  ? el(
                      'button',
                      {
                        type: 'button',
                        className: 'btn btn-outline btn-compact',
                        onClick: () => actions.startEditProject(sp),
                      },
                      '编辑',
                    )
                  : null,
                el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-danger btn-compact',
                    onClick: () => actions.removeProject(sp.workspace_path),
                  },
                  '移除',
                ),
              ),
            );
          }),
        )
      : el('p', { className: 'help-note' }, '还没有登记过项目；可以在上方一键接入当前对话，或直接输入项目路径加载。'),
  );

  // Case 1: Not initialized yet -> Show actionable Setup CTA instead of dead grey badges!
  let bodyBlocks = [];
  if (!project.loaded) {
    bodyBlocks = [
      el(
        'article',
        { className: 'panel-box empty-state' },
        el('h3', { className: 'group-title' }, '还没有打开项目目录'),
        el('p', { className: 'help-note' }, '如果你是直接从助手对话里打开本面板，可以让助手帮你查看并初始化当前项目。'),
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-accent',
            onClick: () =>
              deliverAction(
                `/${cmdPrefix}-onboarding 请检查我当前项目的 MAUS 保护规则配置并登记到面板，再告诉我现在开启了哪些功能。`,
                '查看项目状态指令',
                actions,
                { mode: 'current' },
              ),
          },
          '让助手帮我看当前项目',
        ),
      ),
    ];
  } else if (!project.profile_exists) {
    const initPrompt = `/${cmdPrefix}-onboarding 请在项目目录「${project.workspace_path}」帮我开启 MAUS 项目保护并登记到面板（推荐标准档，如果涉及界面开发请一并开启前端设计与视觉检查）。`;
    bodyBlocks = [
      el(
        'article',
        { className: 'panel-box editorial-block' },
        el('h3', { className: 'group-title' }, '这个项目还没有开启保护规则'),
        el('p', { className: 'card-summary' }, '目录已经找到了，点下面按钮就可以让助手一键替你建好保护；建好后就能直接在这里单独开关每一项。'),
        el(
          'div',
          { className: 'btn-row' },
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-accent',
              onClick: () => deliverAction(initPrompt, '开启项目保护指令', actions, { mode: 'current' }),
            },
            '让助手帮我开启项目保护',
          ),
        ),
        el(
          'details',
          {
            className: 'disclosure-inline',
            open: Boolean(state.openDrawers?.projectPreviewDrawer),
            onToggle: (e) => actions.setDrawerOpen('projectPreviewDrawer', e.target.open),
          },
          el('summary', {}, '展开查看开启后能获得哪些保护'),
          el(
            'div',
            { className: 'rule-table' },
            ...MODULE_GROUPS.flatMap((g) => g.items).map((mod) =>
              el(
                'div',
                { className: 'rule-row' },
                el('div', { className: 'rule-info' }, el('strong', {}, mod.label), el('p', { className: 'help-note' }, mod.desc)),
                el('span', { className: 'chip' }, '初始化后可配'),
              ),
            ),
          ),
        ),
      ),
    ];
  } else {
    bodyBlocks = MODULE_GROUPS.map((group) =>
      el(
        'article',
        { className: 'panel-box' },
        el('h3', { className: 'group-title' }, group.title),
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
              { className: `rule-row ${isOn ? 'rule-active' : ''}` },
              el(
                'div',
                { className: 'rule-info' },
                el('div', { className: 'rule-title-line' }, el('strong', {}, mod.label), el('span', { className: `chip ${stateCls}` }, stateText)),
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
                        className: `btn ${isOn ? 'btn-ink' : 'btn-outline'}`,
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
    );
  }

  const briefSections = summarizeLocalizedSections(project.design_brief?.sections || {});
  const packSections = summarizeLocalizedSections(project.frontend_pack?.sections || {});
  const hasContracts = project.design_brief?.present || project.frontend_pack?.present;

  const artifactsCard = hasContracts
    ? el(
        'details',
        { className: 'panel-box disclosure-box' },
        el('summary', { className: 'disclosure-summary' }, '查看当前项目已生成的设计立项与约定'),
        el(
          'div',
          { className: 'disclosure-body form-grid-2' },
          el(
            'div',
            { className: 'artifact-col' },
            el('strong', {}, project.design_brief?.present ? '✓ 已有项目立项记录' : '尚未建立项目立项'),
            briefSections.length
              ? el('ul', { className: 'plain-list' }, ...briefSections.map(([k, v]) => el('li', {}, `${k}：${v}`)))
              : el('p', { className: 'help-note' }, '开始做新前端界面时会自动生成。'),
          ),
          el(
            'div',
            { className: 'artifact-col' },
            el('strong', {}, project.frontend_pack?.present ? '✓ 已有界面风格契约' : '尚未拍板风格契约'),
            packSections.length
              ? el('ul', { className: 'plain-list' }, ...packSections.map(([k, v]) => el('li', {}, `${k}：${v}`)))
              : el('p', { className: 'help-note' }, '在「前端风格」挑选并确定风格后会记录到这里。'),
          ),
        ),
      )
    : null;

  return el('section', { className: 'stack-view' }, liveSessionCard, wsBar, savedListCard, ...bodyBlocks, artifactsCard);
}
