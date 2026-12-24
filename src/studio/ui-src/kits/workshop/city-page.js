import { citySVG } from './city.js';
import { joinList, locale, mark, tr } from '../../core/i18n.js';
import { esc } from './thumb.js';

const verdicts = {
  independent: mark('Independent'),
  ordered: mark('Ordered dependencies'),
  tangled: mark('Circular dependencies'),
  incomplete: mark('Analysis incomplete'),
  bloated: mark('Context overloaded'),
  empty: mark('No prompts'),
};
const PROMPT_VERDICTS = {
  independent: mark('Independent, no references'),
  ordered: mark('Ordered, no loops'),
  tangled: mark('Has reference loops (SCC)'),
  bloated: mark('Transitive context overloaded'),
  empty: mark('No prompts to audit'),
};
const KIND_MODULES = [
  ['entry', mark('Entry')],
  ['profile', mark('Level rules')],
  ['procedure', mark('Procedures')],
  ['adapter', mark('Client adapters')],
  ['agent', mark('Subagents')],
  ['prompt', mark('Prompts')],
];
const KIND_NAME = new Map(KIND_MODULES);
const isPromptSummary = (s) => s?.domain === 'prompt';
const status = (s) => {
  if (s?.error) return tr('Check did not finish');
  if (isPromptSummary(s)) return tr(PROMPT_VERDICTS[s?.verdict] || verdicts[s?.verdict] || 'Not audited yet');
  return tr(verdicts[s?.verdict] || 'Not checked yet@@structure');
};
const score = (s) => (Number.isFinite(s?.score) ? `${s.score.toFixed(1)}<small> / 10</small>` : tr('No score yet'));
const stats = (s) =>
  isPromptSummary(s)
    ? tr('{file_count} {file_count|file|files} · {edge_count} {edge_count|reference|references} · {n} {n|loop|loops} · total T={x4}', { file_count: s.file_count || 0, edge_count: s.edge_count || 0, n: (s.raw_cycles || []).length, x4: (s.total_tokens || 0).toLocaleString(locale()) })
    : tr('{n} {n|module|modules} · {n2} {n2|dependency|dependencies} · {n22} {n22|loop|loops}', { n: s.districts.length, n2: s.edges.length, n22: s.cycles.length });
const dot = (s) => (s?.error || ['tangled', 'incomplete', 'bloated'].includes(s?.verdict) ? ' attention' : '');
const date = (s) =>
  s?.sample
    ? tr('Sample data')
    : s?.checked_at
      ? new Date(s.checked_at).toLocaleString(locale(), {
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
      summary: { domain: 'prompt', unit: 'tokens', verdict: 'empty', score: null, error: tr('No prompt audit yet') },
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
      summary: { ...base, districts: [], edges: [], cycles: [], error: tr('No prompt files to audit (README and docs are skipped)') },
      files: [],
    };
  }

  const cycleFiles = new Set(base.raw_cycles.flat());
  const fanoutPaths = new Set(base.fanout_overload.map((f) => f.path));
  const nodeModule = new Map();
  const byModule = new Map();
  const files = [];

  for (const n of nodes) {
    const modName = tr(KIND_NAME.get(n.kind) || 'Prompts');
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
      tip: tr('T={x1} · T_eff={x2} · in {in_degree}/out {out_degree}', { x1: tok.toLocaleString(locale()), x2: eff.toLocaleString(locale()), in_degree: n.in_degree || 0, out_degree: n.out_degree || 0 }),
    };
    nodeModule.set(n.path, modName);
    files.push(fileObj);
    if (!byModule.has(modName)) byModule.set(modName, []);
    byModule.get(modName).push(fileObj);
  }

  const districts = [];
  for (const modName of KIND_MODULES.map(([, name]) => tr(name))) {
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
    evidence: joinList(b.samples) + (b.count > b.samples.length ? ` ${tr('and more, {count} references in total', { count: b.count })}` : ''),
  }));

  return {
    summary: { ...base, districts, edges, cycles },
    files,
  };
}

export function citySummary(s, card) {
  const title = `<span class="city-title">${tr('MIT independence axiom')}</span><span class="city-number">${score(s)}</span>`;
  const legend = `<span class="city-state${dot(s)}">${status(s)}</span>`;
  const time = `<span class="city-time">${s?.sample ? tr('Sample data') : card ? date(s) : (tr('This project ·') + ' ') + (date(s) || status(s))}</span>`;
  if (!card) return `<span>${title}</span><span>${legend}${time}</span>`;
  return `<span class="city-row">${title}</span>
    <span class="city-preview">${s?.districts?.length ? citySVG(s, [], { mini: true }).html : esc(tr(s?.error || '') || tr('Check dependencies between modules when needed'))}</span>
    <span class="city-row">${legend}<span class="city-time">${s?.districts ? s.districts.length + (' ' + tr('modules ·') + ' ') : ''}${time}</span></span>`;
}

export function incompleteReasons(s) {
  const c = s.coverage;
  const reasons = [];
  if (c?.unmapped_ratio > c?.unmapped_limit) {
    const total = c.source_files - c.shared;
    const percent = (n) => (100 * n).toLocaleString(locale(), { maximumFractionDigits: 1 }) + '%';
    reasons.push(
      tr('{unmapped} of {total} non-shared files ({unmapped_ratio}) belong to no module, over the {unmapped_limit} limit.', { unmapped: c.unmapped, total, unmapped_ratio: percent(c.unmapped_ratio), unmapped_limit: percent(c.unmapped_limit) }),
    );
  }
  if (s.unresolved) {
    reasons.push(tr('{unresolved} {unresolved|reference|references} could not be resolved. Check import paths and aliases.', { unresolved: s.unresolved }));
    for (const e of s.examples || []) reasons.push(`<code>${esc(e.file)}:${e.line} → ${esc(e.import)}</code>`);
  }
  if (s.ambiguous) reasons.push(tr('{ambiguous} {ambiguous|file matches|files match} several modules. Narrow the overlapping paths.', { ambiguous: s.ambiguous }));
  if (s.empty?.length) reasons.push(tr('Modules with no matching files: {x1}.', { x1: esc(joinList(s.empty)) }));
  if (c?.top_unmapped_dirs?.length) {
    const dirs = c.top_unmapped_dirs.map((d) => tr('<code>{path}</code> ({count})', { path: esc(d.path), count: d.count }));
    reasons.push(tr('Folders with the most unassigned files: {dirs}.', { dirs: joinList(dirs) }));
  }
  if (!reasons.length) reasons.push(tr('The analysis is incomplete, so there is no score yet.'));
  reasons.push(
    tr('Assign product code to modules in <code>docs/spec/02-arch.md</code>. List evals, templates and other non-product folders in <code>.maus/mitignore</code>, one path per line. Save, then select “Check again”.'),
  );
  return reasons.map((reason) => `<p>${reason}</p>`).join('');
}

function explain(s) {
  if (isPromptSummary(s)) {
    if (!s?.districts?.length) return esc(tr(s?.error || '')) || tr('Scanning prompts, procedures and client adapters in this repository.');
    if (s.verdict === 'tangled') {
      const group = s.raw_cycles?.[0] || s.cycles?.[0] || [];
      return tr('Found {n} reference {n|loop|loops} (such as {x2}). They can pull each other in and inflate the context.', { n: (s.raw_cycles || []).length, x2: group.slice(0, 3).map((p) => esc(baseName(p))).join(' ↔ ') });
    }
    if (s.verdict === 'bloated') {
      return tr('Too much context is pulled in (largest T_eff={x1} tokens). Split it up and load parts when needed.', { x1: (s.max_effective_tokens || 0).toLocaleString(locale()) });
    }
    return s.verdict === 'independent'
      ? tr('No references between prompt files.')
      : tr('References between prompts run one way, with no loops.');
  }
  if (!s?.districts) return esc(tr(s?.error || '')) || tr('No structure snapshot yet. The check reads the architecture table and the source files it recognizes.');
  if (s.verdict === 'tangled') {
    const group = s.cycles[0];
    const names = joinList(group.map(esc));
    return group.length === 2
      ? tr('{names} refer to each other, so changing one may affect the other.', { names })
      : tr('{names} form a dependency loop. Follow the arrows to check each reference.', { names });
  }
  return s.verdict === 'independent'
    ? tr('No dependencies between modules in this analysis.')
    : tr('References between modules run one way, with no loops.');
}

function evidence(edges) {
  return edges
    .map(
      (e) => `<div class="city-proof"><strong>${esc(e.from)} → ${esc(e.to)}</strong>
    <code>${esc(e.evidence || tr('From the architecture table'))}</code></div>`,
    )
    .join('');
}

function promptFileButton(file, allFiles) {
  return `<button class="city-file" type="button" data-file="${allFiles.indexOf(file)}">${tr('<code>{path}</code><strong>T={x2} · T_eff={x3} · in {in_degree}/out {out_degree}</strong>', { path: esc(file.path), x2: file.tokens.toLocaleString(locale()), x3: file.effective_tokens.toLocaleString(locale()), in_degree: file.in_degree, out_degree: file.out_degree })}</button>`;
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
    let html = `<div class="beta-banner"><span class="beta-tag">Beta</span><span>${tr('Still being studied, for reference only until proven. README and docs are skipped; add more in <code>.maus/promptignore</code>.')}</span></div>`;
    html += `<div class="city-row"><span class="city-state${dot(s)}">${status(s)}</span><span class="city-number" data-tip="${tr('Prompt structure score|Full marks with no loops and no overload. Loops (Tarjan SCC), isolated files, too many references or an entry T_eff > 18k lower it.')}">${score(s)}</span></div><p>${explain(s)}</p>`;
    if (!s?.districts?.length) {
      info.innerHTML = html;
      info.scrollTop = 0;
      return;
    }
    const cycles = s.edges.filter((e) => e.cycle);
    const edges = d ? s.edges.filter((e) => e.from === d.name || e.to === d.name) : cycles.length ? cycles : s.edges;

    if (d) {
      html += `<h3>${esc(d.name)}</h3><p>${tr('{count} {count|prompt|prompts} · {x2} tokens in total', { count: d.count, x2: d.lines.toLocaleString(locale()) })}</p>`;
      if (selected) {
        const fan = (s.fanout_overload || []).find((f) => f.path === selected.path);
        const shared = selected.shared_state?.length ? ` ${tr('· shared state: {x1}', { x1: joinList(selected.shared_state.map(esc)) })}` : '';
        const warn = fan ? ` ${tr('· fan-out over limit {out_degree}/{limit}', { out_degree: fan.out_degree, limit: fan.limit })}` : '';
        html += `<div class="city-file">${tr('<code>{path}</code><strong>T={x2} · T_eff={x3} · in {in_degree}/out {out_degree} · depth {max_depth}{warn}{shared}</strong>', { path: esc(selected.path), x2: selected.tokens.toLocaleString(locale()), x3: selected.effective_tokens.toLocaleString(locale()), in_degree: selected.in_degree, out_degree: selected.out_degree, max_depth: selected.max_depth, warn: esc(warn), shared })}</div>`;
        const outRefs = (s.raw_edges || []).filter((e) => e.from === selected.path);
        const inRefs = (s.raw_edges || []).filter((e) => e.to === selected.path);
        if (outRefs.length || inRefs.length) {
          html += `<h3>${tr('References of this file')}</h3>`;
          if (outRefs.length) {
            html += `<div class="city-proof">${tr('<strong>Refers to ({n})</strong><code>{x2}</code>', { n: outRefs.length, x2: outRefs.map((e) => esc(e.to)).join(' · ') })}</div>`;
          }
          if (inRefs.length) {
            html += `<div class="city-proof">${tr('<strong>Referred to by ({n})</strong><code>{x2}</code>', { n: inRefs.length, x2: inRefs.map((e) => esc(e.from)).join(' · ') })}</div>`;
          }
        }
      }
      const pages = Math.ceil(d.count / 36);
      if (pages > 1) {
        html += `<div class="city-row"><button type="button" class="chip" data-step="-1" ${page === 0 ? 'disabled' : ''}>${tr('Previous')}</button>${page + 1} / ${pages}<button type="button" class="chip" data-step="1" ${page === pages - 1 ? 'disabled' : ''}>${tr('Next')}</button></div>`;
      }
      const topInDist = files
        .filter((f) => f.module === d.name)
        .sort((a, b) => b.effective_tokens - a.effective_tokens || b.tokens - a.tokens)
        .slice(0, 5);
      if (topInDist.length) {
        html += `<h3>${tr('Largest in this category')}</h3>${topInDist.map((f) => promptFileButton(f, files)).join('')}`;
      }
    } else {
      if ((s.raw_cycles || []).length) {
        html += `<h3>${tr('Reference loops (Tarjan SCC) · {n}', { n: s.raw_cycles.length })}</h3>` +
          s.raw_cycles.map((c) => `<div class="city-proof">${tr('<strong>Loop</strong><code>{x1}</code>', { x1: c.map(esc).join(' ↔ ') })}</div>`).join('');
      }
      if ((s.fanout_overload || []).length) {
        html += `<h3>${tr('Fan-out over limit · {n}', { n: s.fanout_overload.length })}</h3>` +
          s.fanout_overload.map((f) => `<div class="city-proof">${tr('<strong>Out {out_degree} / {limit}</strong><code>{path}</code>', { out_degree: f.out_degree, limit: f.limit, path: esc(f.path) })}</div>`).join('');
      }
      if ((s.orphans || []).length) {
        html += `<h3>${tr('Isolated files (nothing leads to them) · {n}', { n: s.orphans.length })}</h3><div class="city-proof"><code>${s.orphans.slice(0, 6).map(esc).join(' · ')}${s.orphans.length > 6 ? ` ${tr('{n} in total', { n: s.orphans.length })}` : ''}</code></div>`;
      }
      const topAll = [...files]
        .sort((a, b) => b.effective_tokens - a.effective_tokens || b.tokens - a.tokens)
        .slice(0, 8);
      if (topAll.length) {
        html += `<h3>${tr('Largest by T_eff (select to see the building)')}</h3>${topAll.map((f) => promptFileButton(f, files)).join('')}`;
      }
    }

    if (edges.length) {
      html += `<h3>${!d && cycles.length ? tr('Loops across categories') : tr('References across categories')} · ${edges.length}</h3>${evidence(edges)}`;
    }
    const sharedEntries = Object.entries(s.shared_state_coupling || {});
    if (sharedEntries.length) {
      html += `<details class="fold"><summary>${tr('Shared mutable state · {n}', { n: sharedEntries.length })}</summary>` +
        sharedEntries.map(([tok, list]) => `<p>${tr('<code>{tok}</code> used by {n} prompts', { tok: esc(tok), n: list.length })}</p>`).join('') +
        `</details>`;
    }
    html += `<details class="fold"><summary>${tr('Scope · {file_count} {file_count|prompt|prompts} · {ignored_count} {ignored_count|doc|docs} skipped', { file_count: s.file_count, ignored_count: s.ignored_count || 0 })}</summary>
      <p>${tr('README, CHANGELOG and user docs are skipped by default. {x1}', { x1: s.promptignore_exists ? tr('<code>.maus/promptignore</code> is also applied.') : tr('Add rules in <code>.maus/promptignore</code> to skip more.') })}</p>
      <p>${esc(s.methodology_note || '')}</p></details>`;
    html += `<div class="city-time">${tr('Beta · Prompt topology · total T={x1} · largest T_eff={x2} · {s}', { x1: (s.total_tokens || 0).toLocaleString(locale()), x2: (s.max_effective_tokens || 0).toLocaleString(locale()), s: date(s) })}</div>`;
    if (mode !== 'all' || s.cycles?.length) {
      html += `<button type="button" class="chip is-primary" data-map="${mode === 'all' ? 'loop' : 'all'}">${mode === 'all' ? tr('Find loops') : tr('View all categories')}</button>`;
    }
    if (s.markdown) {
      html += `<button type="button" class="chip" id="pa-copy-md" style="width:100%;margin-top:8px">${tr('Copy Markdown report')}</button>`;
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
    let html = `<div class="city-row"><span class="city-state${dot(s)}">${status(s)}</span><span class="city-number" data-tip="${tr('MAUS structure score|Independent is 10, ordered is 8 to 9.9, loops score below 8. Based on loop size, dependency density and drift from the design.')}">${score(s)}</span></div>
    ${s?.verdict === 'incomplete' ? incompleteReasons(s) : `<p>${explain(s)}</p>`}`;
    if (s?.districts) {
      const cycles = s.edges.filter((e) => e.cycle);
      const edges = d ? s.edges.filter((e) => e.from === d.name || e.to === d.name) : cycles.length ? cycles : s.edges;
      if (d) {
        html += `<h3>${esc(d.name)}</h3><p>${tr('{count} {count|file|files} · {x2} lines', { count: d.count, x2: d.lines.toLocaleString(locale()) })}</p>`;
        if (selected)
          html += `<div class="city-file">${tr('<code>{path}</code><strong>{lines} lines</strong>', { path: esc(selected.path), lines: selected.lines ?? tr('unknown') })}</div>`;
        const pages = Math.ceil(d.count / 36);
        if (pages > 1)
          html += `<div class="city-row"><button type="button" class="chip" data-step="-1" ${page === 0 ? 'disabled' : ''}>${tr('Previous')}</button>${page + 1} / ${pages}<button type="button" class="chip" data-step="1" ${page === pages - 1 ? 'disabled' : ''}>${tr('Next')}</button></div>`;
        const largest = files
          .filter((f) => f.module === d.name)
          .sort((a, b) => b.lines - a.lines)
          .slice(0, 3);
        if (largest.length)
          html +=
            ('<h3>' + tr('Longest files') + '</h3>') +
            largest
              .map(
                (f) =>
                  `<button class="city-file" type="button" data-file="${files.indexOf(f)}">${tr('<code>{path}</code><strong>{lines} lines</strong>', { path: esc(f.path), lines: f.lines ?? tr('unknown') })}</button>`,
              )
              .join('');
      }
      if (edges.length) {
        html += `<h3>${!d && cycles.length ? tr('Where the loop comes from') : tr('References')} · ${edges.length}</h3>${evidence(edges)}`;
      }
      if (!d && cycles.length) {
        html +=
          ('<h3>' + tr('How to split it') + '</h3><p>' + tr('First check whether these references only use shared types or constants. If so, move them to a file both sides can import.') + '</p>');
      }
      const c = s.coverage;
      if (c) {
        html += `<details class="fold"><summary>${tr('Scope · {mapped} of {source_files} files assigned · {ignored} ignored', { mapped: c.mapped, source_files: c.source_files, ignored: c.ignored || 0 })}</summary>
          <p>${tr('{ignored} ignored by project rules, {skipped_by_default_dirs} skipped by default.', { ignored: c.ignored || 0, skipped_by_default_dirs: c.skipped_by_default_dirs || 0 })}</p>
          <p>${tr('{shared} shared, {unmapped} unassigned, {unresolved} unresolved references, {drift} dependencies differ from the design.', { shared: c.shared, unmapped: c.unmapped, unresolved: s.unresolved, drift: s.drift })}</p>
          ${s.empty.length ? `<p>${tr('Modules with no matching files: {x1}@@list', { x1: esc(joinList(s.empty)) })}</p>` : ''}
          <p>${tr('Counts supported source files and static references only. Moving dots show reference direction, not live traffic.')}</p></details>`;
      }
      const extra = files.filter((f) => f.module === null);
      if (extra.length)
        html += `<details class="fold"><summary>${tr('Shared and unassigned files · {n}', { n: extra.length })}</summary><div class="city-extra"></div></details>`;
      html += `<div class="city-time">${s.mode === 'design' ? tr('Design only, no code score yet') : tr('MAUS structure score · separate from the engineering and front-end reviews')} · ${date(s)}</div>`;
      if (mode !== 'all' || cycles.length)
        html += `<button type="button" class="chip is-primary" data-map="${mode === 'all' ? 'loop' : 'all'}">${mode === 'all' ? tr('Find circular dependencies') : tr('View all modules')}</button>`;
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
                `<div class="city-file">${tr('<code>{path}</code><strong>{x2} · {lines} lines</strong>', { path: esc(f.path), x2: f.shared ? tr('shared') : tr('unassigned'), lines: f.lines ?? tr('unknown') })}</div>`,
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
    runButton.textContent = s?.sample ? tr('Sample data') : s ? (promptMode ? tr('Audit again') : tr('Check again')) : promptMode ? tr('Audit now') : tr('Check now');
    runButton.disabled = !!s?.sample;
    cycleButton.disabled = !s?.cycles?.length;
    for (const b of pageEl.querySelectorAll('.seg [data-map]'))
      b.setAttribute('aria-pressed', String(mode === b.dataset.map));
    model = s?.districts?.length ? citySVG(s, files, { focus, page, onlyCycle: mode === 'loop', changed }) : null;
    const caption = !model ? status(s) : focus !== null ? model.districts[focus].name : promptMode ? tr('Prompt topology') : tr('Module boundaries@@city');
    pageEl.querySelector('.city-heading h2').textContent = caption;
    stage.innerHTML =
      model?.html ||
      `<div class="city-empty">${esc(tr(s?.error || '') || (promptMode ? tr('Select “Audit now” to build the prompt city') : tr('Select “Check now” to build the model')))}</div>`;
    pageEl.querySelector('.city-legend').hidden = !model;
    const legendSpans = pageEl.querySelectorAll('.city-legend > span');
    if (legendSpans.length >= 2) {
      legendSpans[0].textContent = promptMode ? tr('One-way reference') : tr('One-way dependency');
      legendSpans[1].textContent = promptMode ? tr('Reference loop') : tr('Circular dependency');
    }
    $('#city-note').textContent = promptMode
      ? focus !== null
        ? tr('Each building is a prompt; height follows T(v)')
        : model?.targets.some((f) => f.files)
          ? tr('Blocks merged by category; click for files')
          : tr('Height shows token size T(v); hover for T_eff')
      : s?.mode === 'design'
        ? tr('Design relations only')
        : focus !== null
          ? tr('Each building is a file; height follows line count')
          : model?.targets.some((f) => f.files)
            ? tr('Large districts merged by folder; click for files')
            : tr('Height shows line count; hover for the file');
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
        toast(tr('Markdown report copied'));
      } catch {
        openCopy?.(tr('Copy prompt audit report'), md);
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
      if (!data?.summary) throw new Error(tr('The snapshot is out of date. Check again'));
      if (
        previous.length &&
        JSON.stringify(previous) === JSON.stringify(data.files) &&
        JSON.stringify({ ...prior, checked_at: null }) === JSON.stringify({ ...data.summary, checked_at: null })
      ) {
        summary = data.summary;
        const timestamp = info.querySelector('.city-time');
        if (timestamp) timestamp.textContent = (tr('MAUS structure score · separate from the engineering and front-end reviews ·') + ' ') + date(summary);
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
      summary = { error: error.message || tr('Could not read the file list') };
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
    runButton.textContent = tr('Auditing…');
    if (!previous.length) {
      summary = { domain: 'prompt', unit: 'tokens', error: '' };
      files = [];
      model = null;
      stage.textContent = tr('Scanning prompt topology and transitive tokens…');
      detail();
    }
    try {
      const res = await actions.runPromptAudit();
      if (id !== request || workspace !== origin || tab !== 'prompt') return;
      runButton.disabled = false;
      if (!res?.ok) {
        const errMsg = res?.error || tr('Prompt audit failed');
        if (force) toast(errMsg, null, true);
        summary = { domain: 'prompt', unit: 'tokens', error: errMsg };
        files = [];
        draw();
        runButton.textContent = tr('Try again');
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
      const errMsg = err?.message || tr('Prompt audit failed');
      if (force) toast(errMsg, null, true);
      summary = { domain: 'prompt', unit: 'tokens', error: errMsg };
      files = [];
      draw();
      runButton.textContent = tr('Try again');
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
      stage.textContent = tr('Reading modules…');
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
    runButton.textContent = tr('Checking…');
    const origin = workspace;
    const result = await actions.runStructure();
    if (workspace !== origin || tab !== 'code') return;
    runButton.disabled = false;
    if (!result.ok) {
      toast(result.error, null, true);
      runButton.textContent = tr('Try again');
    } else {
      runButton.textContent = tr('Check again');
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
      stage.textContent = tab === 'prompt' ? tr('Scanning prompt topology and transitive tokens…') : tr('Reading modules…');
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
