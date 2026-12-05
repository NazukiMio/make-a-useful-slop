import { el } from '../dom.js';

const MODULE_GROUPS = [
  {
    title: '前端与体验模块',
    items: [
      { id: 'ui', label: '前端设计契约与验收门禁 (ui)', desc: '启用立项单、4 件套风格档案、隔离抽卡画板、对比度与实机巡检。', editable: true },
    ],
  },
  {
    title: '提示词与交互边界',
    items: [
      { id: 'prompt', label: 'AI 提示词与说明文档检查 (prompt)', desc: '限制技能与说明行数体积，拦截模型/客户端泄密和黑话。', editable: true },
    ],
  },
  {
    title: '后端工程门禁与架构',
    items: [
      { id: 'delivery', label: '交付真实性底线 (delivery)', desc: '要求真测试与命令行输出证据，拦截跳过钩子的篡改。', editable: false },
      { id: 'review', label: '独立代码与产品评审 (review)', desc: '交付前调用独立评审检查返工点与可用性缺陷。', editable: false },
      { id: 'structure', label: '架构独立性与环依赖检查 (structure)', desc: '按 MIT 公理检验模块拆分与循环依赖。', editable: false },
      { id: 'security:light', label: '轻量敏感信息扫描 (security:light)', desc: '提交前拦截疑似密钥和私密文件外泄。', editable: true },
      { id: 'security:full', label: '完整安全审计 (security:full)', desc: '触及鉴权、资金或隐私时强制全量核查（开启后自动联动开启评审）。', editable: true },
    ],
  },
];

export function renderProjectView(state, actions) {
  const { project } = state.data;
  const activeSet = new Set(project.modules || []);
  let wsInputEl;

  const wsBar = el(
    'article',
    { className: 'panel-box' },
    el('div', { className: 'block-head' }, el('h2', {}, '当前仓库与套餐状态'), el('span', { className: `badge ${project.sealed ? 'badge-warn' : 'badge-ink'}` }, project.package_label || '未加载')),
    el(
      'div',
      { className: 'inline-add-row' },
      (wsInputEl = el('input', {
        type: 'text',
        className: 'input-field',
        value: state.uiDrafts?.workspacePath || project.workspace_path || '',
        placeholder: '输入项目根目录路径，例如 /Users/you/repo',
        'aria-label': '项目工作区路径',
        onInput: (e) => actions.setUiDraft('workspacePath', e.target.value),
      })),
      el('button', { type: 'button', className: 'btn btn-ink', onClick: () => actions.refreshWorkspace(wsInputEl.value) }, '加载 / 刷新'),
    ),
    project.error ? el('p', { className: 'warn-inline' }, project.error) : null,
    project.sealed
      ? el('div', { className: 'sealed-banner' }, el('strong', {}, '只读锁已触发：'), el('span', {}, `${project.seal_reason || '严格封存项目'} —— 面板严禁修改已密封门禁配置，如需调整请在终端运行授权解封。`))
      : null,
  );

  const moduleTables = MODULE_GROUPS.map((group) =>
    el(
      'article',
      { className: 'panel-box' },
      el('h3', { className: 'group-title' }, group.title),
      el(
        'div',
        { className: 'rule-table' },
        ...group.items.map((mod) => {
          const isOn = activeSet.has(mod.id);
          const canEdit = mod.editable && project.editable && !project.sealed;
          let stateText = isOn ? '已开启' : '未开启';
          let stateCls = isOn ? 'chip-ok' : '';
          if (project.sealed) {
            stateText = isOn ? '已锁定开启' : '锁定只读';
            stateCls = 'chip-warn';
          } else if (!mod.editable) {
            stateText = isOn ? '随套餐内置' : '随严格档开启';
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
                    isOn ? '点击关闭' : '点击开启',
                  )
                : el('span', { className: 'badge' }, project.sealed ? '只读' : '套餐托管'),
            ),
          );
        }),
      ),
    ),
  );

  const briefSections = Object.entries(project.design_brief?.sections || {});
  const packSections = Object.entries(project.frontend_pack?.sections || {});
  const artifactsCard = el(
    'article',
    { className: 'panel-box' },
    el('h3', { className: 'group-title' }, '项目前端契约摘要'),
    el(
      'div',
      { className: 'form-grid-2' },
      el(
        'div',
        { className: 'artifact-col' },
        el('strong', {}, project.design_brief?.present ? '✓ 已建 docs/design/brief.md' : '未建 docs/design/brief.md'),
        briefSections.length
          ? el('ul', { className: 'plain-list' }, ...briefSections.map(([k, v]) => el('li', {}, `${k}：${v}`)))
          : el('p', { className: 'help-note' }, '开启 ui 模块后可通过 ui_brief.py init 生成项目立项单。'),
      ),
      el(
        'div',
        { className: 'artifact-col' },
        el('strong', {}, project.frontend_pack?.present ? '✓ 已建 docs/spec/03-frontend-pack.md' : '未建 docs/spec/03-frontend-pack.md'),
        packSections.length
          ? el('ul', { className: 'plain-list' }, ...packSections.map(([k, v]) => el('li', {}, `${k}：${v}`)))
          : el('p', { className: 'help-note' }, '抽卡拍板确认风格后，会把不可越界的设计契约落在这里。'),
      ),
    ),
  );

  return el('section', { className: 'stack-view' }, wsBar, ...moduleTables, artifactsCard);
}
