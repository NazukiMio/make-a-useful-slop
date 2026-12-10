export const BUILTIN_PACK_ZH = Object.freeze({
  'editorial-paper': {
    label: '刊物账本风',
    summary: '宽边距暖纸底配细朱红焦点，像翻阅排版干净的印刷单据，适合长看与记账。',
    rationale: '暖米纸底比纯白刺眼更护眼，朱红只留给最重要的确认动作。',
    copyVoice: '直白交代数字和动作，不写诗意标语或营销形容词。',
    notFor: ['密密麻麻的多栏监控墙', '夸张促销着陆页'],
    antiSlop: ['禁止 4 宫格平均堆卡片', '禁止紫蓝渐变和磨砂玻璃', '禁止满屏圆胶囊标签'],
    tensionHint: '中间留出充足纸边空白，标题区用衬线字体拉开阅读主次。',
  },
  'utilitarian-grid': {
    label: '高效工作台风',
    summary: '左侧精简筛选条搭配紧凑清晰的表格区，为高频核对和快速操作设计。',
    rationale: '浅冷灰底稳住高密度列表行，高对比钴蓝只标出核心主按钮。',
    copyVoice: '短动词按钮 + 明确到字段的报错提示，零多余寒暄。',
    notFor: ['沉浸式长文阅读', '强情绪表现的作品集'],
    antiSlop: ['禁止巨型欢迎横幅抢占首屏', '禁止过宽无用内边距', '禁止无意义的模糊大阴影'],
    tensionHint: '顶部状态数字放大加粗且等宽对齐，控制件利落干脆。',
  },
  'warm-studio': {
    label: '工作室留白风',
    summary: '大片温和留白突出 1 条核心焦点区，动作卡片清爽不拥挤，初看友好。',
    rationale: '柔和暖白底配深咖色文字避免冰冷灰，陶土橙温柔引导主线步骤。',
    copyVoice: '日常口语、直给结论和下一步操作，不用感叹号营销腔。',
    notFor: ['高密度命令行/监控表', '硬核锐利的海报作品集'],
    antiSlop: ['禁止默认冷灰 SaaS 模板感', '禁止 3 栏废图标凑数卡片', '禁止多栏信息墙'],
    tensionHint: '顶部只留一条暖色焦点摘要，下方大片留白给真正的主列表。',
  },
  'kinetic-poster': {
    label: '纸墨海报风',
    summary: '未漂白暖纸底配锐利黑墨边线与高反差强调色，0 圆角强辨识度。',
    rationale: '纸黑对比让数字和规则边界一眼扫清，朱红/青柠精准锁住焦点。',
    copyVoice: '像印刷海报一样短促有力，直接给事实和后果，零修饰废话。',
    notFor: ['轻柔治愈的长篇连载阅读'],
    antiSlop: ['禁止四平八稳的平均对称布局', '禁止发光渐变与虚浮阴影', '禁止废话副标题'],
    tensionHint: '主视觉锚点敢用大字号硬边框，其余正文表格保持克制可读。',
  },
});

export const DESIGN_TOOL_ZH = Object.freeze({
  'penpot-mcp': {
    name: 'Penpot 画板',
    pricingLabel: '开源免费',
    bestFor: '100% 开源免费的网页设计画板，你和助手都能直接看和改图层与配色，无付费席位限制。',
    pitfall: '需要准备一个 Penpot 在线或自建工作区；做单页小工具可不装。',
    installHint: '接入 Penpot 官方连接器并绑定你的工作区即可。',
  },
  'pencil-mcp': {
    name: 'Pencil 编辑器画板',
    pricingLabel: '免费档 / 开源生态',
    bestFor: '把可编辑的矢量设计稿（.pen）直接和代码一起存进项目仓库，边写边看设计。',
    pitfall: '现成社区模版比 Figma 少，重现成大套组件库时不如 Figma 丰富。',
    installHint: '安装 Pencil 扩展或客户端后开启它的本地连接器。',
  },
  'stitch-mcp': {
    name: 'Google Stitch',
    pricingLabel: '免费（有云端限额）',
    bestFor: '快速多页出图、把现成页面提炼成设计规范，也能直接导出页面草稿供对比。',
    pitfall: '受每天/每月云端生成次数限额约束；导出后记得在本地核对文字对比度。',
    installHint: '在插件市场启用 Stitch 插件并登录 Google 账号。',
  },
  'shadcn-mcp': {
    name: 'shadcn/ui 组件库',
    pricingLabel: '开源免费 (MIT)',
    bestFor: '用成熟无障碍开源组件替代脆弱的手写弹窗、下拉框和表格。',
    pitfall: '只提供现成交互组件，不负责品牌配图或整页版式创意。',
    installHint: '适用于 React/Tailwind 等工程；纯单文件小页面可直接跳过。',
  },
  'figma-mcp': {
    name: 'Figma 官方连接器',
    pricingLabel: '免费看图有限额 / 教育或付费席位畅用',
    bestFor: '直读现有 Figma 设计稿或开源套件，精准提取色板、字阶与组件。',
    pitfall: '免费入门账号有调用限额；复刻私有模板时还原结构骨架、变量与组件，不要硬描位图插画。',
    installHint: '在插件市场启用官方 Figma 插件并登录账号。',
  },
  'canva-mcp': {
    name: 'Canva 可画',
    pricingLabel: '免费版 / 会员付费',
    bestFor: '制作宣传主视觉图、封面和配图资产，补足纯代码画不出的图形表现力。',
    pitfall: '适合品牌宣传图与插图，不适合拿来做设置页或表格密集的应用界面。',
    installHint: '在插件市场启用官方 Canva 连接器并登录。',
  },
  '21st-magic-mcp': {
    name: '21st.dev 组件灵感库',
    pricingLabel: '入门限额 / 付费',
    bestFor: '拉取现成的展示页首屏区块和微动效灵感，适合官网或作品集展示。',
    pitfall: '超出入门限额后需配额或密钥；做日常效率工具时注意砍掉多余动效。',
    installHint: '连接 21st.dev Magic 官方服务后即可调用。',
  },
  'open-assets-cc0': {
    name: '开源图标与 CC0 图库',
    pricingLabel: '开源免费 · CC0 / MIT',
    bestFor: '统一选用一套开源图标与免版权实拍图、3D 贴图并落地本地归档，告别纯 CSS 硬画占位。',
    pitfall: '不要混用多套不同线宽图标，外链图片请下载到项目本地资源目录并附署名说明。',
    installHint: '接入开源图标包或下载免版权摄影与材质贴图即可使用。',
  },
  'host-image-gen': {
    name: '宿主原生生图与媒体 CLI',
    pricingLabel: '宿主内置 / 按需生图',
    bestFor: '为主视觉、茶器实物或纸面材质生成定制图像，融进页面底色，突破纯 CSS 视觉上限。',
    pitfall: '生成后先看图验收再布局，遇到伪字或拼接痕迹立即重画，不直接硬塞进网页。',
    installHint: '启用宿主自带生图能力或接入官方媒体命令即可自动调用。',
  },
  'google-flow': {
    name: 'Google Flow 视频分镜',
    pricingLabel: '免费额度 / 订阅使用',
    bestFor: '按规范生成镜头提示词与比例约束，配合 Flow 导出展品级动态视频并自动配静态封面。',
    pitfall: '视频资产务必保留静态首帧图并遵循减弱动效设置，避免阻塞加载。',
    installHint: '让助手产出标准分镜脚本后在 Google Flow 渲染并放进项目资源目录。',
  },
  'oil-ui': {
    name: 'Oil UI 设计技能',
    pricingLabel: '开源 MIT · 可选 Pro',
    bestFor: '若本机已安装可一键协同做方向探索或使用 Pro 资产，未装时 MAUS 自身也能独立完赛。',
    pitfall: '不强制安装，也不重复出两套对比页面；定完视觉方向后工程与门禁仍由 MAUS 兜底。',
    installHint: '运行 npx skills add oil-oil/oil-ui 可按需选装。',
  },
  'oil-motion-effect': {
    name: 'Oil Motion 动效调优',
    pricingLabel: '开源 MIT',
    bestFor: '搭配 MAUS 原生曲线规则做复杂交互转场与逐帧手感核对。',
    pitfall: '聚焦界面 CSS 动效与真实操作反馈，不用于生成类视频镜头。',
    installHint: '运行 npx skills add oil-oil/oil-ui --full-depth --skill oil-motion-effect 可按需选装。',
  },
});

export const DESIGN_ROLE_ZH = Object.freeze({
  canvas_open: '开源画板',
  canvas_ide: '仓库画板',
  canvas_ai: 'AI 画板',
  components_open: '开源组件',
  design_reader: '设计画板',
  brand_assets: '品牌作图',
  components_blocks: '灵感区块',
  assets_open: '开源素材',
  visual_assets: '视觉生图',
  video_motion: '视频分镜',
  design_skill: '设计技能',
  motion_skill: '动效技能',
});

export const SECTION_TITLE_ZH = Object.freeze({
  'Project & Package': '项目与适用档位',
  'Target Surface & Product Category': '产品形态与屏幕尺寸',
  'Reference Strategy & Candidate Sources': '参考图与设计源',
  'Tooling Plan': '设计工具配合方案',
  'Project Design Folder': '设计资产存放位置',
  'Aesthetic Dials & Memorability': '视觉基调与记忆点',
  'Preset / Reference Anchor': '选定风格锚点',
  'Token Boundaries': '配色与尺寸约束',
  'Anti-Slop List': '禁用避坑项',
  'Controlled Tension (60/40 Creative Split)': '重点与留白分配（创意档）',
  'Controlled Tension (80/20 Rule)': '重点与留白分配',
});

export function formatDetectedViaZh(tag) {
  const s = String(tag || '');
  if (s === 'host-skill') return '已装伴随技能';
  if (s === 'host-plugin') return '已装软件扩展';
  if (s === 'host-mcp') return '已连扩展服务';
  if (s.startsWith('host-skill:')) return `已装伴随技能：${s.slice('host-skill:'.length)}`;
  if (s.startsWith('host-plugin:')) return `已装插件：${s.slice('host-plugin:'.length)}`;
  if (s.startsWith('host-mcp:')) return `已连服务：${s.slice('host-mcp:'.length)}`;
  if (s.startsWith('maus-registry:')) return `MAUS 专属目录：${s.slice('maus-registry:'.length)}`;
  if (s.startsWith('cli-bin:')) return `本机命令：${s.slice('cli-bin:'.length)}`;
  if (s.startsWith('repo-file:')) return `项目已有文件：${s.slice('repo-file:'.length)}`;
  if (s === 'custom-config') return '已手工登记';
  return s;
}

export const TAG_LABEL_ZH = Object.freeze({
  all: '全部',
  landing: 'Landing Page / 展示',
  workbench: '工作台 / 后台',
  ledger: '工具 / 账本',
  reading: '阅读 / 文档',
  portfolio: '作品集',
  experimental: '实验性',
  editorial: '刊物排版',
  'quiet-paper': '静谧纸感',
  restrained: '克制稳健',
  precision: '精密仪表',
  dense: '紧凑高效',
  instrument: '仪器面板感',
  warm: '温暖柔和',
  airy: '宽松留白',
  approachable: '亲和直观',
  expressive: '强表现力',
  'high-contrast': '高反差撞色',
  asymmetric: '非对称破格',
});

export function localizeTag(rawTag) {
  const key = String(rawTag || '').trim();
  return TAG_LABEL_ZH[key] || TAG_LABEL_ZH[key.toLowerCase()] || key;
}

export function localizePack(pack) {
  const zh = BUILTIN_PACK_ZH[pack.id];
  const baseLabel = zh?.label || pack.name || (pack.mode === 'creative' ? '张力创意型' : '稳健秩序型');
  const isUnrenamedBuiltinClone = pack.source === 'personal' && zh && (
    !pack.name || pack.name.toLowerCase().replace(/[^a-z0-9]/g, '') === pack.id.replace(/[^a-z0-9]/g, '')
  );
  const subtitle = pack.source === 'personal'
    ? (isUnrenamedBuiltinClone ? `${zh.label}（个人版）` : (pack.name || baseLabel))
    : baseLabel;
  return {
    name: pack.name,
    subtitle,
    summary: zh?.summary || pack.plain_summary || '个人收藏风格方案',
    rationale: zh?.rationale || pack.color_rationale || '',
    copyVoice: zh?.copyVoice || pack.copy_voice || '平实交代事实与下一步动作',
    notFor: zh?.notFor || pack.not_for || [],
    antiSlop: zh?.antiSlop || pack.anti_slop || [],
    tensionHint: zh?.tensionHint || pack.tension_hint || '',
  };
}

export const HOST_PLUGIN_ZH = Object.freeze({
  'chrome-devtools-plugin': {
    name: 'Chrome 浏览器真实审查工具',
    desc: '能在真浏览器里打开页面、点按钮、截图并抓页面卡顿或报错。',
  },
  'gdrive': {
    name: 'Google 云端硬盘',
    desc: '查找、下载或整理你网盘里的参考资料和文档。',
  },
  'gemini-api': {
    name: 'Gemini 多媒体工具',
    desc: '处理图片生成、语音合成、音视频解析或资料检索。',
  },
  'obsidian-prism': {
    name: 'Obsidian 个人笔记库',
    desc: '连接你的 Obsidian 笔记，把平时积累的风格灵感或经验带进项目。',
  },
});

export function localizeHostPlugin(plugin) {
  const zh = HOST_PLUGIN_ZH[plugin.id];
  if (zh) return zh;
  return {
    name: plugin.name || plugin.id,
    desc: '已安装在你软件里的扩展工具，点击即可收进 MAUS 工具栏联动。',
  };
}

export function localizeDesignTool(tool) {
  const zh = DESIGN_TOOL_ZH[tool.id];
  return {
    name: zh?.name || tool.name,
    rawName: tool.name,
    pricingLabel: zh?.pricingLabel || tool.pricing || '可选',
    bestFor: zh?.bestFor || tool.best_for || '',
    pitfall: zh?.pitfall || tool.pitfall || '',
    installHint: zh?.installHint || tool.install_hint || '在插件中心启用即可',
  };
}
