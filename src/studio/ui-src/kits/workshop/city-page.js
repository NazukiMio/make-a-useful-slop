import { citySVG } from './city.js';
import { esc } from './thumb.js';

const verdicts = { independent: '独立解耦', ordered: '依赖有序', tangled: '存在循环依赖', incomplete: '分析不完整' };
const status = (s) => (s?.error ? '检查未完成' : verdicts[s?.verdict] || '尚未检查');
const score = (s) => (Number.isFinite(s?.score) ? `${s.score.toFixed(1)}<small> / 10</small>` : '暂未评分');
const stats = (s) => `${s.districts.length} 个模块 · ${s.edges.length} 条依赖 · ${s.cycles.length} 组循环`;
const dot = (s) => (s?.error || ['tangled', 'incomplete'].includes(s?.verdict) ? ' attention' : '');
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

export function createCity({ $, on, actions, project, projName, hideTip, toast }) {
  const stage = $('#city-stage'),
    info = $('#city-info'),
    runButton = $('#structure-run'),
    pageEl = $('#m-city');
  let workspace = '',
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
  const zoomLabel = $('[data-zoom="1"]', pageEl);
  const cycleButton = $('[data-map="loop"]', pageEl);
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

  function detail() {
    const s = summary;
    const d = focus === null ? null : model?.districts[focus];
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
    $('#city-meta').textContent = s?.districts ? stats(s) : status(s);
    runButton.textContent = s?.sample ? '示例数据' : s ? '重新检查' : '立即检查';
    runButton.disabled = !!s?.sample;
    cycleButton.disabled = !s?.cycles?.length;
    for (const b of pageEl.querySelectorAll('.seg [data-map]'))
      b.setAttribute('aria-pressed', String(mode === b.dataset.map));
    model = s?.districts?.length ? citySVG(s, files, { focus, page, onlyCycle: mode === 'loop', changed }) : null;
    const caption = !model ? status(s) : focus !== null ? model.districts[focus].name : '模块边界';
    pageEl.querySelector('.city-heading h2').textContent = caption;
    stage.innerHTML = model?.html || `<div class="city-empty">${esc(s?.error || '点击「立即检查」生成建筑模型')}</div>`;
    pageEl.querySelector('.city-legend').hidden = !model;
    $('#city-note').textContent =
      s?.mode === 'design'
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
  on(pageEl, 'click', (e) => {
    if (dragged && stage.contains(e.target)) {
      dragged = false;
      return;
    }
    const button = e.target.closest('button');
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
      select(focus, files[+button.dataset.file]);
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
      if (id !== request) return;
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
      if (id !== request) return;
      resetView();
      summary = { error: error.message || '读取文件清单失败' };
      files = [];
      draw();
    }
  }
  async function run() {
    if (runButton.disabled || !workspace) return;
    runButton.disabled = true;
    runButton.textContent = '检查中…';
    const origin = workspace;
    const result = await actions.runStructure();
    if (workspace !== origin) return;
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
    open() {
      workspace = project().workspace_path;
      signature = undefined;
      pageEl.querySelector('.city-page').scrollTop = 0;
      $('#city-project').textContent = projName();
      stage.textContent = '正在读取模块…';
      info.innerHTML = '';
      update(project().structure);
    },
    close() {
      workspace = '';
      request++;
      files = [];
      model = null;
      stage.innerHTML = '';
      info.innerHTML = '';
      hideTip();
    },
    update,
    run,
  };
}
