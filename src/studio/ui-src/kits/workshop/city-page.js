import { citySVG } from './city.js';
import { esc } from './thumb.js';

const verdicts = {
  independent: '独立解耦',
  ordered: '依赖有序',
  tangled: '存在循环依赖',
  incomplete: '分析不完整',
  bloated: '上下文过载',
  empty: '暂无提示词',
};
const PROMPT_VERDICTS = {
  independent: '独立无引用',
  ordered: '拓扑有序（无环）',
  tangled: '存在循环跳转（SCC）',
  bloated: '传递上下文过载',
  empty: '暂无可审计提示词',
};
const KIND_MODULES = [
  ['entry', '入口引导'],
  ['profile', '档位规则'],
  ['procedure', '流程规程'],
  ['adapter', '宿主适配'],
  ['agent', '子代理'],
  ['prompt', '提示词'],
];
const KIND_NAME = new Map(KIND_MODULES);
const isPromptSummary = (s) => s?.domain === 'prompt';
const status = (s) => {
  if (s?.error) return '检查未完成';
  if (isPromptSummary(s)) return PROMPT_VERDICTS[s?.verdict] || verdicts[s?.verdict] || '尚未审计';
  return verdicts[s?.verdict] || '尚未检查';
};
const score = (s) => (Number.isFinite(s?.score) ? `${s.score.toFixed(1)}<small> / 10</small>` : '暂未评分');
const stats = (s) =>
  isPromptSummary(s)
    ? `${s.file_count || 0} 份 · ${s.edge_count || 0} 条引用 · ${(s.raw_cycles || []).length} 组循环 · 总 T=${(s.total_tokens || 0).toLocaleString('zh-CN')}`
    : `${s.districts.length} 个模块 · ${s.edges.length} 条依赖 · ${s.cycles.length} 组循环`;
const dot = (s) => (s?.error || ['tangled', 'incomplete', 'bloated'].includes(s?.verdict) ? ' attention' : '');
const date = (s) =>
  s?.sample
    ? '示例数据'
    : s?.checked_at
      ? new Date(s.checked_at).toLocaleString('zh-CN', {
          month: 'numeric',
          day: 'numeric',
          hour: '2-digit',
          minute: '2-digit',
        })
      : '';
const baseName = (path) => String(path || '').split('/').pop() || path;

export function promptAuditToCity(audit, markdown = '', checkedAt = '') {
  if (!audit || typeof audit !== 'object') {
    return {
      summary: { domain: 'prompt', unit: 'tokens', verdict: 'empty', score: null, error: '暂无提示词审计数据' },
      files: [],
    };
  }
  const nodes = Array.isArray(audit.nodes) ? audit.nodes : [];
  const base = {
    domain: 'prompt',
    unit: 'tokens',
    verdict: audit.verdict || (nodes.length ? 'independent' : 'empty'),
    score: Number.isFinite(audit.score) ? Number(audit.score) : null,
    file_count: audit.file_count || nodes.length,
    edge_count: audit.edge_count || (audit.edges || []).length,
    total_tokens: audit.total_tokens || 0,
    max_effective_tokens: audit.max_effective_tokens || 0,
    ignored_count: audit.ignored_count || 0,
    promptignore_exists: Boolean(audit.promptignore_exists),
    raw_cycles: Array.isArray(audit.cycles) ? audit.cycles : [],
    orphans: Array.isArray(audit.orphans) ? audit.orphans : [],
    fanout_overload: Array.isArray(audit.fanout_overload) ? audit.fanout_overload : [],
    shared_state_coupling: audit.shared_state_coupling || {},
    raw_edges: Array.isArray(audit.edges) ? audit.edges : [],
    methodology_note: audit.methodology_note || '',
    markdown: markdown || '',
    checked_at: checkedAt || new Date().toISOString(),
  };
  if (!nodes.length || audit.verdict === 'empty') {
    return {
      summary: { ...base, districts: [], edges: [], cycles: [], error: '未发现可审计的提示词文件（README 与文档已自动排除）' },
      files: [],
    };
  }

  const cycleFiles = new Set(base.raw_cycles.flat());
  const fanoutPaths = new Set(base.fanout_overload.map((f) => f.path));
  const nodeModule = new Map();
  const byModule = new Map();
  const files = [];

  for (const n of nodes) {
    const modName = KIND_NAME.get(n.kind) || '提示词';
    const tok = Number(n.tokens) || 0;
    const eff = Number(n.effective_tokens) || tok;
    const fileObj = {
      path: n.path,
      module: modName,
      lines: tok,
      tokens: tok,
      effective_tokens: eff,
      reachable_count: n.reachable_count || 0,
      max_depth: n.max_depth || 0,
      in_degree: n.in_degree || 0,
      out_degree: n.out_degree || 0,
      shared_state: Array.isArray(n.shared_state) ? n.shared_state : [],
      hot: cycleFiles.has(n.path) || fanoutPaths.has(n.path),
      tip: `T=${tok.toLocaleString('zh-CN')} · T_eff=${eff.toLocaleString('zh-CN')} · 入 ${n.in_degree || 0}/出 ${n.out_degree || 0}`,
    };
    nodeModule.set(n.path, modName);
    files.push(fileObj);
    if (!byModule.has(modName)) byModule.set(modName, []);
    byModule.get(modName).push(fileObj);
  }

  const districts = [];
  for (const [, modName] of KIND_MODULES) {
    const list = byModule.get(modName);
    if (!list?.length) continue;
    districts.push({
      name: modName,
      count: list.length,
      lines: list.reduce((sum, f) => sum + f.tokens, 0),
      preview: list.map((f) => f.tokens).sort((a, b) => b - a).slice(0, 6),
    });
  }

  const sccGroupOf = new Map();
  base.raw_cycles.forEach((group, idx) => {
    for (const p of group) sccGroupOf.set(p, idx);
  });

  const cycles = [];
  const cycleKeys = new Set();
  for (const group of base.raw_cycles) {
    const mods = Array.from(new Set(group.map((p) => nodeModule.get(p)).filter(Boolean)));
    const key = mods.join('\0');
    if (mods.length && !cycleKeys.has(key)) {
      cycleKeys.add(key);
      cycles.push(mods);
    }
  }

  const edgeBuckets = new Map();
  for (const e of base.raw_edges) {
    const fromMod = nodeModule.get(e.from);
    const toMod = nodeModule.get(e.to);
    if (!fromMod || !toMod || fromMod === toMod) continue;
    const key = `${fromMod}\0${toMod}`;
    let bucket = edgeBuckets.get(key);
    if (!bucket) {
      bucket = { from: fromMod, to: toMod, cycle: false, count: 0, samples: [] };
      edgeBuckets.set(key, bucket);
    }
    bucket.count += 1;
    if (sccGroupOf.has(e.from) && sccGroupOf.get(e.from) === sccGroupOf.get(e.to)) bucket.cycle = true;
    if (bucket.samples.length < 3) bucket.samples.push(`${baseName(e.from)} → ${baseName(e.to)}`);
  }

  const edges = Array.from(edgeBuckets.values()).map((b) => ({
    from: b.from,
    to: b.to,
    cycle: b.cycle,
    evidence: b.samples.join('，') + (b.count > b.samples.length ? ` 等 ${b.count} 处引用` : ''),
  }));

  return {
    summary: { ...base, districts, edges, cycles },
    files,
  };
}

export function citySummary(s, card) {
  const title = `<span class="city-title">MIT 独立公理</span><span class="city-number">${score(s)}</span>`;
  const legend = `<span class="city-state${dot(s)}">${status(s)}</span>`;
  const time = `<span class="city-time">${s?.sample ? '示例数据' : card ? date(s) : '当前项目 · ' + (date(s) || status(s))}</span>`;
  if (!card) return `<span>${title}</span><span>${legend}${time}</span>`;
  return `<span class="city-row">${title}</span>
    <span class="city-preview">${s?.districts?.length ? citySVG(s, [], { mini: true }).html : esc(s?.error || '按需检查模块之间的依赖')}</span>
    <span class="city-row">${legend}<span class="city-time">${s?.districts ? s.districts.length + ' 个模块 · ' : ''}${time}</span></span>`;
}

export function incompleteReasons(s) {
  const c = s.coverage;
  const reasons = [];
  if (c?.unmapped_ratio > c?.unmapped_limit) {
    const total = c.source_files - c.shared;
    const percent = (n) => (100 * n).toLocaleString('zh-CN', { maximumFractionDigits: 1 }) + '%';
    reasons.push(
      `未归属 ${c.unmapped} / ${total} 个非共用文件（${percent(c.unmapped_ratio)}），超过 ${percent(c.unmapped_limit)} 上限。`,
    );
  }
  if (s.unresolved) {
    reasons.push(`有 ${s.unresolved} 处引用未解析，请检查导入路径和别名。`);
    for (const e of s.examples || []) reasons.push(`<code>${esc(e.file)}:${e.line} → ${esc(e.import)}</code>`);
  }
  if (s.ambiguous) reasons.push(`${s.ambiguous} 个文件同时匹配多个模块，请缩小重叠的路径范围。`);
  if (s.empty?.length) reasons.push(`没有匹配到文件的模块：${esc(s.empty.join('、'))}。`);
  if (c?.top_unmapped_dirs?.length) {
    const dirs = c.top_unmapped_dirs.map((d) => `<code>${esc(d.path)}</code>（${d.count} 个）`);
    reasons.push('未归属文件最多的目录：' + dirs.join('、') + '。');
  }
  if (!reasons.length) reasons.push('分析范围不完整，暂时无法评分。');
  reasons.push(
    '产品源码请在 <code>docs/spec/02-arch.md</code> 补全归属。评测、模板等非产品目录可写入 <code>.maus/mitignore</code>，每行一条路径。保存后点「重新检查」。',
  );
  return reasons.map((reason) => `<p>${reason}</p>`).join('');
}

function explain(s) {
  if (isPromptSummary(s)) {
    if (!s?.districts?.length) return esc(s?.error || '') || '正在扫描仓库内的提示词、规程与宿主适配文件。';
    if (s.verdict === 'tangled') {
      const group = s.raw_cycles?.[0] || s.cycles?.[0] || [];
      return `检测到 ${(s.raw_cycles || []).length} 组循环跳转（如 ${group.slice(0, 3).map((p) => esc(baseName(p))).join(' ↔ ')}），加载时容易互相拉扯放大上下文。`;
    }
    if (s.verdict === 'bloated') {
      return `存在上下文传递过载（最大 T_eff=${(s.max_effective_tokens || 0).toLocaleString('zh-CN')} tokens），建议拆细并按需延迟加载。`;
    }
    return s.verdict === 'independent'
      ? '提示词之间暂无跨文件跳转引用。'
      : '提示词引用拓扑保持单向有序，未发现循环跳转。';
  }
  if (!s?.districts) return esc(s?.error || '') || '尚未生成结构快照。检查会读取项目架构表及能识别的源码文件。';
  if (s.verdict === 'tangled') {
    const group = s.cycles[0];
    const names = group.map(esc).join('、');
    return group.length === 2
      ? `${names} 互相引用，修改一方可能影响另一方。`
      : `${names} 等模块形成了依赖闭环。沿箭头检查每一处引用。`;
  }
  return s.verdict === 'independent'
    ? '在本次分析范围内，没有发现跨模块依赖。'
    : '模块之间存在单向引用，没有发现循环依赖。';
}

function evidence(edges) {
  return edges
    .map(
      (e) => `<div class="city-proof"><strong>${esc(e.from)} → ${esc(e.to)}</strong>
    <code>${esc(e.evidence || '来自架构设计表')}</code></div>`,
    )
    .join('');
}

function promptFileButton(file, allFiles) {
  return `<button class="city-file" type="button" data-file="${allFiles.indexOf(file)}"><code>${esc(file.path)}</code><strong>T=${file.tokens.toLocaleString('zh-CN')} · T_eff=${file.effective_tokens.toLocaleString('zh-CN')} · 入 ${file.in_degree}/出 ${file.out_degree}</strong></button>`;
}

export function createCity({ $, on, actions, project, projName, hideTip, toast, openCopy }) {
  const stage = $('#city-stage'),
    info = $('#city-info'),
    runButton = $('#structure-run'),
    pageEl = $('#m-city');
  let workspace = '',
    tab = 'code',
    summary,
    files = [],
    model,
    request = 0,
    signature,
    mode = 'all',
    focus = null,
    page = 0,
    selected = null;
  let scale = 1,
    panX = 0,
    panY = 0,
    drag = null,
    dragged = false;
  const promptCache = new Map();
  const zoomLabel = $('[data-zoom="1"]', pageEl);
  const cycleButton = $('[data-map="loop"]', pageEl);

  function syncTabs() {
    const allowPrompt = Boolean(project().prompt_audit_enabled);
    if (!allowPrompt && tab === 'prompt') tab = 'code';
    const tabs = $('#city-tabs');
    if (tabs) {
      tabs.hidden = !allowPrompt;
      for (const b of tabs.querySelectorAll('[data-city-tab]')) {
        const onTab = b.dataset.cityTab === tab;
        b.setAttribute('aria-selected', String(onTab));
        b.classList.toggle('is-on', onTab);
      }
    }
    return allowPrompt;
  }

  function transform() {
    const view = stage.querySelector('.city-view');
    if (!view) return;
    const rect = stage.querySelector('svg').viewBox.baseVal;
    panX = Math.max(-rect.width * scale * 0.48, Math.min(rect.width * scale * 0.48, panX));
    panY = Math.max(-rect.height * scale * 0.48, Math.min(rect.height * scale * 0.48, panY));
    view.setAttribute(
      'transform',
      `translate(${panX + (rect.x + rect.width / 2) * (1 - scale)} ${panY + (rect.y + rect.height / 2) * (1 - scale)}) scale(${scale})`,
    );
    zoomLabel.textContent = Math.round(100 * scale) + '%';
  }
  function zoom(factor) {
    if (factor === 1) {
      panX = panY = 0;
      scale = 1;
    } else scale = Math.min(5, Math.max(0.7, scale * factor));
    hideTip();
    transform();
  }

  function promptDetails(s, d) {
    let html = `<div class="beta-banner"><span class="beta-tag">Beta</span><span>学术研究验证中（实证跑通前仅供参考）；README 与文档已自动排除，可在 <code>.maus/promptignore</code> 补充。</span></div>`;
    html += `<div class="city-row"><span class="city-state${dot(s)}">${status(s)}</span><span class="city-number" data-tip="提示词结构分|无循环且未过载为满分；存在循环跳转（Tarjan SCC）、孤立节点、扇出过载或入口 T_eff > 18k 会按规则扣分。">${score(s)}</span></div><p>${explain(s)}</p>`;
    if (!s?.districts?.length) {
      info.innerHTML = html;
      info.scrollTop = 0;
      return;
    }
    const cycles = s.edges.filter((e) => e.cycle);
    const edges = d ? s.edges.filter((e) => e.from === d.name || e.to === d.name) : cycles.length ? cycles : s.edges;

    if (d) {
      html += `<h3>${esc(d.name)}</h3><p>${d.count} 份提示词 · 合计 ${d.lines.toLocaleString('zh-CN')} tokens</p>`;
      if (selected) {
        const fan = (s.fanout_overload || []).find((f) => f.path === selected.path);
        const shared = selected.shared_state?.length ? ` · 共用状态：${selected.shared_state.map(esc).join('、')}` : '';
        const warn = fan ? ` · 扇出过载 ${fan.out_degree}/${fan.limit}` : '';
        html += `<div class="city-file"><code>${esc(selected.path)}</code><strong>T=${selected.tokens.toLocaleString('zh-CN')} · T_eff=${selected.effective_tokens.toLocaleString('zh-CN')} · 入 ${selected.in_degree}/出 ${selected.out_degree} · 最深 ${selected.max_depth} 层${esc(warn)}${shared}</strong></div>`;
        const outRefs = (s.raw_edges || []).filter((e) => e.from === selected.path);
        const inRefs = (s.raw_edges || []).filter((e) => e.to === selected.path);
        if (outRefs.length || inRefs.length) {
          html += `<h3>该文件引用拓扑</h3>`;
          if (outRefs.length) {
            html += `<div class="city-proof"><strong>直接引用（${outRefs.length}）</strong><code>${outRefs.map((e) => esc(e.to)).join(' · ')}</code></div>`;
          }
          if (inRefs.length) {
            html += `<div class="city-proof"><strong>被谁引用（${inRefs.length}）</strong><code>${inRefs.map((e) => esc(e.from)).join(' · ')}</code></div>`;
          }
        }
      }
      const pages = Math.ceil(d.count / 36);
      if (pages > 1) {
        html += `<div class="city-row"><button type="button" class="chip" data-step="-1" ${page === 0 ? 'disabled' : ''}>上一页</button>${page + 1} / ${pages}<button type="button" class="chip" data-step="1" ${page === pages - 1 ? 'disabled' : ''}>下一页</button></div>`;
      }
      const topInDist = files
        .filter((f) => f.module === d.name)
        .sort((a, b) => b.effective_tokens - a.effective_tokens || b.tokens - a.tokens)
        .slice(0, 5);
      if (topInDist.length) {
        html += `<h3>本类传递体积最高</h3>${topInDist.map((f) => promptFileButton(f, files)).join('')}`;
      }
    } else {
      if ((s.raw_cycles || []).length) {
        html += `<h3>循环跳转环（Tarjan SCC）· ${s.raw_cycles.length}</h3>` +
          s.raw_cycles.map((c) => `<div class="city-proof"><strong>循环闭环</strong><code>${c.map(esc).join(' ↔ ')}</code></div>`).join('');
      }
      if ((s.fanout_overload || []).length) {
        html += `<h3>扇出过载 · ${s.fanout_overload.length}</h3>` +
          s.fanout_overload.map((f) => `<div class="city-proof"><strong>出度 ${f.out_degree} / ${f.limit}</strong><code>${esc(f.path)}</code></div>`).join('');
      }
      if ((s.orphans || []).length) {
        html += `<h3>孤立节点（无上游入口）· ${s.orphans.length}</h3><div class="city-proof"><code>${s.orphans.slice(0, 6).map(esc).join(' · ')}${s.orphans.length > 6 ? ` 等 ${s.orphans.length} 份` : ''}</code></div>`;
      }
      const topAll = [...files]
        .sort((a, b) => b.effective_tokens - a.effective_tokens || b.tokens - a.tokens)
        .slice(0, 8);
      if (topAll.length) {
        html += `<h3>传递体积 T_eff 排行（点选看楼）</h3>${topAll.map((f) => promptFileButton(f, files)).join('')}`;
      }
    }

    if (edges.length) {
      html += `<h3>${!d && cycles.length ? '跨类循环引用' : '跨类引用关系'} · ${edges.length}</h3>${evidence(edges)}`;
    }
    const sharedEntries = Object.entries(s.shared_state_coupling || {});
    if (sharedEntries.length) {
      html += `<details class="fold"><summary>共享可变状态耦合 · ${sharedEntries.length}</summary>` +
        sharedEntries.map(([tok, list]) => `<p><code>${esc(tok)}</code> 被 ${list.length} 份提示词共用</p>`).join('') +
        `</details>`;
    }
    html += `<details class="fold"><summary>分析范围 · ${s.file_count} 份提示词 · 已排除 ${s.ignored_count || 0} 份文档</summary>
      <p>默认已跳过 README、CHANGELOG 及用户文档；${s.promptignore_exists ? '已叠加 <code>.maus/promptignore</code>。' : '需要额外排除可在 <code>.maus/promptignore</code> 补充规则。'}</p>
      <p>${esc(s.methodology_note || '')}</p></details>`;
    html += `<div class="city-time">Beta · 提示词拓扑 · 总 T=${(s.total_tokens || 0).toLocaleString('zh-CN')} · 最大 T_eff=${(s.max_effective_tokens || 0).toLocaleString('zh-CN')} · ${date(s)}</div>`;
    if (mode !== 'all' || s.cycles?.length) {
      html += `<button type="button" class="chip is-primary" data-map="${mode === 'all' ? 'loop' : 'all'}">${mode === 'all' ? '定位循环跳转' : '查看全部类别'}</button>`;
    }
    if (s.markdown) {
      html += `<button type="button" class="chip" id="pa-copy-md" style="width:100%;margin-top:8px">复制 Markdown 报告</button>`;
    }
    info.innerHTML = html;
    info.scrollTop = 0;
  }

  function detail() {
    const s = summary;
    const d = focus === null ? null : model?.districts[focus];
    if (isPromptSummary(s) || tab === 'prompt') {
      promptDetails(s, d);
      return;
    }
    let html = `<div class="city-row"><span class="city-state${dot(s)}">${status(s)}</span><span class="city-number" data-tip="MAUS 结构分|独立为 10 分，有序为 8 至 9.9 分，有循环低于 8 分。依据循环范围、依赖密度和设计偏差计算。">${score(s)}</span></div>
    ${s?.verdict === 'incomplete' ? incompleteReasons(s) : `<p>${explain(s)}</p>`}`;
    if (s?.districts) {
      const cycles = s.edges.filter((e) => e.cycle);
      const edges = d ? s.edges.filter((e) => e.from === d.name || e.to === d.name) : cycles.length ? cycles : s.edges;
      if (d) {
        html += `<h3>${esc(d.name)}</h3><p>${d.count} 个文件 · ${d.lines.toLocaleString('zh-CN')} 行</p>`;
        if (selected)
          html += `<div class="city-file"><code>${esc(selected.path)}</code><strong>${selected.lines ?? '未知'} 行</strong></div>`;
        const pages = Math.ceil(d.count / 36);
        if (pages > 1)
          html += `<div class="city-row"><button type="button" class="chip" data-step="-1" ${page === 0 ? 'disabled' : ''}>上一页</button>${page + 1} / ${pages}<button type="button" class="chip" data-step="1" ${page === pages - 1 ? 'disabled' : ''}>下一页</button></div>`;
        const largest = files
          .filter((f) => f.module === d.name)
          .sort((a, b) => b.lines - a.lines)
          .slice(0, 3);
        if (largest.length)
          html +=
            '<h3>行数最多的文件</h3>' +
            largest
              .map(
                (f) =>
                  `<button class="city-file" type="button" data-file="${files.indexOf(f)}"><code>${esc(f.path)}</code><strong>${f.lines ?? '未知'} 行</strong></button>`,
              )
              .join('');
      }
      if (edges.length) {
        html += `<h3>${!d && cycles.length ? '循环依赖来源' : '引用关系'} · ${edges.length}</h3>${evidence(edges)}`;
      }
      if (!d && cycles.length) {
        html +=
          '<h3>可以怎么拆</h3><p>先检查上面的引用是否只用到了共用类型或常量。如果是，可以把它们移到双方都能独立引用的文件。</p>';
      }
      const c = s.coverage;
      if (c) {
        html += `<details class="fold"><summary>分析范围 · 已归属 ${c.mapped} / ${c.source_files} 个文件 · 忽略 ${c.ignored || 0} 个</summary>
          <p>项目规则忽略 ${c.ignored || 0} 个，默认跳过 ${c.skipped_by_default_dirs || 0} 个。</p>
          <p>共用 ${c.shared} 个，未归属 ${c.unmapped} 个，未解析引用 ${s.unresolved} 处，设计与代码相差 ${s.drift} 条依赖。</p>
          ${s.empty.length ? `<p>未匹配到文件的模块：${esc(s.empty.join('、'))}</p>` : ''}
          <p>仅统计支持的源码及静态引用。光点表示引用方向，不代表实时流量。</p></details>`;
      }
      const extra = files.filter((f) => f.module === null);
      if (extra.length)
        html += `<details class="fold"><summary>共用与未归属文件 · ${extra.length}</summary><div class="city-extra"></div></details>`;
      html += `<div class="city-time">${s.mode === 'design' ? '仅有架构设计，尚无代码评分' : 'MAUS 结构分 · 独立于工程与前端评审'} · ${date(s)}</div>`;
      if (mode !== 'all' || cycles.length)
        html += `<button type="button" class="chip is-primary" data-map="${mode === 'all' ? 'loop' : 'all'}">${mode === 'all' ? '定位循环依赖' : '查看全部模块'}</button>`;
    }
    info.innerHTML = html;
    const extra = info.querySelector('.city-extra');
    if (extra)
      extra.parentElement.ontoggle = () => {
        if (extra.parentElement.open)
          extra.innerHTML = files
            .filter((f) => f.module === null)
            .map(
              (f) =>
                `<div class="city-file"><code>${esc(f.path)}</code><strong>${f.shared ? '共用' : '待确认'} · ${f.lines ?? '未知'} 行</strong></div>`,
            )
            .join('');
      };
    info.scrollTop = 0;
  }

  function draw(changed) {
    hideTip();
    const s = summary;
    const promptMode = isPromptSummary(s) || tab === 'prompt';
    $('#city-meta').textContent = s?.districts?.length ? stats(s) : status(s);
    runButton.textContent = s?.sample ? '示例数据' : s ? (promptMode ? '重新审计' : '重新检查') : promptMode ? '立即审计' : '立即检查';
    runButton.disabled = !!s?.sample;
    cycleButton.disabled = !s?.cycles?.length;
    for (const b of pageEl.querySelectorAll('.seg [data-map]'))
      b.setAttribute('aria-pressed', String(mode === b.dataset.map));
    model = s?.districts?.length ? citySVG(s, files, { focus, page, onlyCycle: mode === 'loop', changed }) : null;
    const caption = !model ? status(s) : focus !== null ? model.districts[focus].name : promptMode ? '提示词拓扑' : '模块边界';
    pageEl.querySelector('.city-heading h2').textContent = caption;
    stage.innerHTML =
      model?.html ||
      `<div class="city-empty">${esc(s?.error || (promptMode ? '点击「立即审计」生成提示词建筑群' : '点击「立即检查」生成建筑模型'))}</div>`;
    pageEl.querySelector('.city-legend').hidden = !model;
    const legendSpans = pageEl.querySelectorAll('.city-legend > span');
    if (legendSpans.length >= 2) {
      legendSpans[0].textContent = promptMode ? '单向引用' : '单向依赖';
      legendSpans[1].textContent = promptMode ? '循环跳转' : '循环依赖';
    }
    $('#city-note').textContent = promptMode
      ? focus !== null
        ? '每栋楼代表一份提示词，楼高随 T(v) 增加'
        : model?.targets.some((f) => f.files)
          ? '同类别已合并街区，点击查看文件'
          : '楼高表示 Token 体积 T(v)，悬停查看 T_eff'
      : s?.mode === 'design'
        ? '仅显示设计关系'
        : focus !== null
          ? '每栋楼代表一个文件，楼高随行数增加'
          : model?.targets.some((f) => f.files)
            ? '大街区按目录合并，点击查看文件'
            : '楼高表示行数，悬停查看文件';
    zoom(1);
    detail();
  }

  function select(index, file = null) {
    focus = index;
    mode = 'district';
    selected = file;
    const owned = files.filter((f) => f.module === model.districts[index].name);
    page = Math.max(0, Math.floor(owned.indexOf(file) / 36));
    draw();
    if (file) {
      const id = model.targets.indexOf(file);
      stage.querySelector(`[data-lot="${id}"]`)?.classList.add('picked');
    }
  }

  on(pageEl, 'click', async (e) => {
    if (dragged && stage.contains(e.target)) {
      dragged = false;
      return;
    }
    const button = e.target.closest('button');
    if (button?.id === 'pa-copy-md') {
      const md = summary?.markdown || '';
      if (!md) return;
      try {
        await navigator.clipboard.writeText(md);
        toast('已复制提示词公理 Markdown 报告');
      } catch {
        openCopy?.('复制提示词审计报告', md);
      }
      return;
    }
    if (button?.dataset.map) {
      mode = button.dataset.map;
      focus = selected = null;
      page = 0;
      draw();
      return;
    }
    if (button?.dataset.zoom) {
      zoom(+button.dataset.zoom);
      return;
    }
    if (button?.dataset.step) {
      page += +button.dataset.step;
      selected = null;
      draw();
      return;
    }
    if (button?.dataset.file) {
      const picked = files[+button.dataset.file];
      if (!picked) return;
      const idx = focus !== null ? focus : (model?.districts.findIndex((dist) => dist.name === picked.module) ?? -1);
      if (idx >= 0) select(idx, picked);
      return;
    }
    const district = e.target.closest('[data-district]');
    if (!district) return;
    const lot = e.target.closest('[data-lot]');
    const file = lot ? model.targets[+lot.dataset.lot] : null;
    if (file?.files) select(+district.dataset.district, file.files[0]);
    else if (focus !== null && file) {
      selected = file;
      stage.querySelector('.picked')?.classList.remove('picked');
      lot.classList.add('picked');
      detail();
    } else select(+district.dataset.district, file);
  });

  on(stage, 'keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      dragged = false;
      e.target.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    }
  });
  on(
    stage,
    'wheel',
    (e) => {
      if (!model || !e.deltaY) return;
      e.preventDefault();
      zoom(e.deltaY < 0 ? 1.12 : 1 / 1.12);
    },
    { passive: false },
  );
  on(stage, 'pointerdown', (e) => {
    if (!model || e.button !== 0) return;
    const matrix = stage.querySelector('svg').getScreenCTM();
    dragged = false;
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY, dx: panX, dy: panY, unit: matrix.a };
  });
  on(stage, 'pointermove', (e) => {
    if (!drag || drag.id !== e.pointerId || !e.buttons) return;
    const x = e.clientX - drag.x,
      y = e.clientY - drag.y;
    if (!dragged && Math.hypot(x, y) < 5) return;
    dragged = true;
    stage.setPointerCapture(e.pointerId);
    panX = drag.dx + x / drag.unit;
    panY = drag.dy + y / drag.unit;
    transform();
  });
  on(stage, 'pointerup', () => {
    drag = null;
  });
  on(stage, 'pointercancel', () => {
    drag = null;
    dragged = false;
  });
  on(stage, 'pointerleave', () => {
    if (!dragged) drag = null;
    hideTip();
  });

  async function update(s) {
    if (tab !== 'code') return;
    const stamp = JSON.stringify(s || null);
    if (signature === stamp) return;
    signature = stamp;
    const id = ++request;
    const previous = files;
    const prior = summary;
    function resetView() {
      mode = 'all';
      focus = selected = null;
      page = 0;
    }
    if (!s?.districts) {
      resetView();
      summary = s;
      files = [];
      draw();
      return;
    }
    try {
      const data = await actions.getStructure();
      if (id !== request || tab !== 'code') return;
      if (!data?.summary) throw new Error('快照已失效，请重新检查');
      if (
        previous.length &&
        JSON.stringify(previous) === JSON.stringify(data.files) &&
        JSON.stringify({ ...prior, checked_at: null }) === JSON.stringify({ ...data.summary, checked_at: null })
      ) {
        summary = data.summary;
        const timestamp = info.querySelector('.city-time');
        if (timestamp) timestamp.textContent = 'MAUS 结构分 · 独立于工程与前端评审 · ' + date(summary);
        return;
      }
      resetView();
      summary = data.summary;
      files = data.files;
      const before = new Map(previous.map((f) => [f.path, f.lines]));
      const changes = previous.length
        ? new Set(files.filter((f) => before.get(f.path) !== f.lines).map((f) => f.path))
        : null;
      draw(changes);
    } catch (error) {
      if (id !== request || tab !== 'code') return;
      resetView();
      summary = { error: error.message || '读取文件清单失败' };
      files = [];
      draw();
    }
  }

  async function loadPrompt(force = false) {
    const origin = workspace;
    if (!origin) return;
    if (!force && promptCache.has(origin)) {
      const cached = promptCache.get(origin);
      mode = 'all';
      focus = selected = null;
      page = 0;
      summary = cached.summary;
      files = cached.files;
      draw();
      return;
    }
    const id = ++request;
    const previous = promptCache.get(origin)?.files || [];
    runButton.disabled = true;
    runButton.textContent = '审计中…';
    if (!previous.length) {
      summary = { domain: 'prompt', unit: 'tokens', error: '' };
      files = [];
      model = null;
      stage.textContent = '正在扫描提示词拓扑与传递 Token…';
      detail();
    }
    try {
      const res = await actions.runPromptAudit();
      if (id !== request || workspace !== origin || tab !== 'prompt') return;
      runButton.disabled = false;
      if (!res?.ok) {
        const errMsg = res?.error || '提示词公理审计失败';
        if (force) toast(errMsg, null, true);
        summary = { domain: 'prompt', unit: 'tokens', error: errMsg };
        files = [];
        draw();
        runButton.textContent = '重试';
        return;
      }
      const converted = promptAuditToCity(res.audit, res.markdown || '', new Date().toISOString());
      promptCache.set(origin, converted);
      const before = new Map(previous.map((f) => [f.path, f.lines]));
      const changes = previous.length
        ? new Set(converted.files.filter((f) => before.get(f.path) !== f.lines).map((f) => f.path))
        : null;
      mode = 'all';
      focus = selected = null;
      page = 0;
      summary = converted.summary;
      files = converted.files;
      draw(changes);
    } catch (err) {
      if (id !== request || workspace !== origin || tab !== 'prompt') return;
      runButton.disabled = false;
      const errMsg = err?.message || '提示词公理审计失败';
      if (force) toast(errMsg, null, true);
      summary = { domain: 'prompt', unit: 'tokens', error: errMsg };
      files = [];
      draw();
      runButton.textContent = '重试';
    }
  }

  async function setTab(nextTab = 'code') {
    const allowPrompt = Boolean(project().prompt_audit_enabled);
    const resolved = nextTab === 'prompt' && allowPrompt ? 'prompt' : 'code';
    const switched = resolved !== tab;
    tab = resolved;
    syncTabs();
    if (!workspace) return;
    if (tab === 'prompt') {
      if (switched || !isPromptSummary(summary)) await loadPrompt(false);
    } else if (switched || isPromptSummary(summary)) {
      signature = undefined;
      mode = 'all';
      focus = selected = null;
      page = 0;
      stage.textContent = '正在读取模块…';
      info.innerHTML = '';
      await update(project().structure);
    }
  }

  async function run() {
    if (runButton.disabled || !workspace) return;
    if (tab === 'prompt') {
      await loadPrompt(true);
      return;
    }
    runButton.disabled = true;
    runButton.textContent = '检查中…';
    const origin = workspace;
    const result = await actions.runStructure();
    if (workspace !== origin || tab !== 'code') return;
    runButton.disabled = false;
    if (!result.ok) {
      toast(result.error, null, true);
      runButton.textContent = '重试';
    } else {
      runButton.textContent = '重新检查';
      await update(project().structure);
    }
  }
  on(runButton, 'click', run);
  return {
    get workspace() {
      return workspace;
    },
    open(initialTab = 'code') {
      workspace = project().workspace_path;
      signature = undefined;
      const allowPrompt = Boolean(project().prompt_audit_enabled);
      tab = initialTab === 'prompt' && allowPrompt ? 'prompt' : 'code';
      syncTabs();
      pageEl.querySelector('.city-page').scrollTop = 0;
      $('#city-project').textContent = projName();
      stage.textContent = tab === 'prompt' ? '正在扫描提示词拓扑与传递 Token…' : '正在读取模块…';
      info.innerHTML = '';
      if (tab === 'prompt') loadPrompt(false);
      else update(project().structure);
    },
    close() {
      workspace = '';
      tab = 'code';
      request++;
      files = [];
      summary = undefined;
      model = null;
      stage.innerHTML = '';
      info.innerHTML = '';
      hideTip();
    },
    update,
    run,
    setTab,
    syncTabs,
  };
}
