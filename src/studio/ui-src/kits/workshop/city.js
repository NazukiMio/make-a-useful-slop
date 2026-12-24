import { locale, tr } from '../../core/i18n.js';
import { esc } from './thumb.js';

// Seven top-level functional modules at most. Each slot is a diamond on the same isometric grid.
const slots = [
  [],
  [[500, 390]],
  [
    [323, 383],
    [677, 383],
  ],
  [
    [500, 270],
    [332, 421],
    [668, 421],
  ],
  [
    [320, 290],
    [680, 290],
    [320, 460],
    [680, 460],
  ],
  [
    [500, 235],
    [164, 354],
    [836, 354],
    [332, 460],
    [668, 460],
  ],
  [
    [332, 278],
    [668, 278],
    [164, 380],
    [836, 380],
    [332, 466],
    [668, 466],
  ],
  [
    [500, 244],
    [332, 308],
    [668, 308],
    [164, 389],
    [836, 389],
    [332, 470],
    [668, 470],
  ],
];

export function layoutDistricts(summary) {
  const tiles = slots[summary.districts.length];
  const pending = new Set(summary.districts.map((m) => m.name));
  const order = [];
  // Reserve the front row for a cycle. Place neighbours by weighted distance with stable ties.
  const priority = [...summary.cycles.flat(), ...pending];
  for (const [x, y] of [...tiles].reverse()) {
    let name,
      best = Infinity;
    for (const n of priority) {
      if (!pending.has(n)) continue;
      let cost = summary.cycles.some((c) => c.includes(n)) ? -1e6 : 0;
      for (const placed of order) {
        const dist = Math.hypot(x - placed.x, (y - placed.y) * 2);
        for (const e of summary.edges) {
          if ((e.from === n && e.to === placed.name) || (e.to === n && e.from === placed.name))
            cost += (dist - 1050) * (e.cycle ? 4 : 1);
        }
      }
      if (cost < best) {
        best = cost;
        name = n;
      }
    }
    pending.delete(name);
    order.unshift({
      ...summary.districts.find((d) => d.name === name),
      x,
      y,
      hot: summary.cycles.some((c) => c.includes(name)),
    });
  }
  return order;
}

function hash(path) {
  let h = 2166136261;
  for (const ch of path) h = Math.imul(h ^ ch.codePointAt(0), 16777619);
  return h >>> 0;
}

// A large district keeps its path-sorted directory groups. Drilling in always shows individual files.
export function blocks(files, limit = 16) {
  if (files.length <= limit) return files;
  const dirs = new Map();
  for (const f of files) {
    const dir = f.path.slice(0, f.path.lastIndexOf('/') + 1) || './';
    if (!dirs.has(dir)) dirs.set(dir, []);
    dirs.get(dir).push(f);
  }
  const buckets = Array.from({ length: Math.min(limit, dirs.size) }, () => []);
  Array.from(dirs.values()).forEach((group, i) => {
    const bucket = buckets[Math.floor((i * buckets.length) / dirs.size)];
    for (const f of group) bucket.push(f);
  });
  return buckets.map((group) => {
    if (group.length === 1) return group[0];
    const first = group[0].path.split('/');
    first.pop();
    for (const f of group) while (first.length && !f.path.startsWith(first.join('/') + '/')) first.pop();
    return {
      path: first.length ? first.join('/') + '/' : tr('Project root'),
      count: group.length,
      lines: group.reduce((n, f) => n + (f.lines || 0), 0),
      files: group.sort((a, b) => b.lines - a.lines),
    };
  });
}

function lots(items) {
  const n = Math.ceil(Math.sqrt(items.length));
  const cells = Array.from({ length: n * n }, (_, j) => ({ u: j % n, v: Math.floor(j / n) }));
  const far = (a) => Math.hypot(a.u - (n - 1) / 2, a.v - (n - 1) / 2);
  cells.sort((a, b) => far(a) - far(b));
  const step = 124 / n;
  return [...items]
    .sort((a, b) => b.lines - a.lines || hash(a.path) - hash(b.path))
    .map((file, i) => {
      const band = Math.min(n, cells.length);
      const { u, v } = cells.splice(hash(file.path) % band, 1)[0];
      return { file, u, v, step, i };
    })
    .sort((a, b) => a.u + a.v - b.u - b.v);
}

export function citySVG(
  summary,
  files,
  { mini = false, focus = null, page = 0, onlyCycle = false, changed = null } = {},
) {
  const prefix = mini ? 'mini-' : 'detail-';
  const districts = layoutDistricts(summary);
  const zoomed = focus !== null;
  const visible = zoomed ? [{ ...districts[focus], x: 500, y: 380 }] : districts;
  const area =
    districts.length === 1 && !zoomed
      ? '315 185 370 340'
      : zoomed
        ? '315 168 370 320'
        : districts.length === 2
          ? '140 104 720 480'
          : '0 0 1000 632';
  const scale = zoomed || districts.length === 1 ? 0.55 : districts.length === 2 ? 0.8 : 1;
  const lookup = new Map(districts.map((d) => [d.name, d]));
  const targets = [];
  let out = `<defs><filter id="soft" x="-60%" y="-70%" width="220%" height="260%"><feGaussianBlur stdDeviation="10"/></filter><filter id="float" x="-50%" y="-50%" width="200%" height="220%"><feDropShadow dx="0" dy="4" stdDeviation="5" flood-color="#3b4780" flood-opacity=".12"/></filter>
<linearGradient id="l" x2="0.8" y2="1"><stop stop-color="var(--city-shine)" stop-opacity=".85"/><stop offset="1" stop-color="var(--city-glass)" stop-opacity=".58"/></linearGradient>
<linearGradient id="r" x2=".8" y2="1"><stop stop-color="var(--city-side)" stop-opacity=".35"/><stop offset="1" stop-color="var(--city-side)" stop-opacity=".84"/></linearGradient>
<linearGradient id="hl" x2=".2" y2="1"><stop stop-color="var(--city-shine)" stop-opacity=".85"/><stop offset="1" stop-color="var(--city-hot)" stop-opacity=".46"/></linearGradient>
<linearGradient id="hr" x2=".3" y2="1"><stop stop-color="var(--city-hot)" stop-opacity=".45"/><stop offset="1" stop-color="var(--city-hot)" stop-opacity=".86"/></linearGradient>
<radialGradient id="mask"><stop offset=".52" stop-color="white"/><stop offset="1" stop-color="black"/></radialGradient><mask id="fade"><ellipse cx="500" cy="359" rx="590" ry="315" fill="url(#mask)"/></mask>
<marker id="arrow" markerWidth="7" markerHeight="7" refX="5" refY="3" orient="auto" markerUnits="strokeWidth"><path d="M0 0 6 3 0 6 1.6 3Z" fill="var(--city-wire)"/></marker></defs>`;
  function path(d, c, w = 1, o = 1, extra = '') {
    out +=
      '<path d="' + d + '" stroke="' + c + '" stroke-width="' + w + '" opacity="' + o + '" fill="none" ' + extra + '/>';
  }
  const wire = 'var(--city-wire)',
    shine = 'var(--city-shine)',
    accent = 'var(--city-bridge)',
    k = 0.482;
  const plane = (x, y, w, d) =>
    [
      [x, y],
      [x + w, y + w * k],
      [x + w - d, y + (d + w) * k],
      [x - d, y + d * k],
    ]
      .map((v) => v.join(','))
      .join(' ');
  function poly(points, fill, stroke = wire, w = 0.85, op = 1, extra = '') {
    out +=
      '<polygon points="' +
      points +
      '" fill="' +
      fill +
      '" stroke="' +
      stroke +
      '" stroke-width="' +
      w +
      '" stroke-linejoin="round" opacity="' +
      op +
      '" ' +
      extra +
      '/>';
  }
  out += '<g mask="url(#fade)">';
  for (let j = -28; j < 28; j++) {
    let off = 359 + j * 20.25;
    for (let s of [1, -1])
      path('M0 ' + (off - s * 500 * k) + 'l1000 ' + s * 1000 * k, wire, 0.7, j % 4 === 0 ? 0.34 : 0.17);
  }
  out += '</g>';
  function tower(x, y, a, b, h, hot, cap) {
    const edge = hot ? 'var(--city-stroke)' : wire,
      glass = hot ? 'var(--city-top)' : 'var(--city-roof)',
      id = hot ? 'h' : '';
    out += '<g class="tower" transform="translate(' + x + ' ' + y + ')">';
    const box = (z, n, w, d) => {
      let A = [0, -z],
        B = [w, w * k - z],
        C = [w - d, (w + d) * k - z],
        D = [-d, d * k - z],
        up = ([u, v]) => [u, v - n];
      poly([A, B, C, D].join(' '), 'var(--city-shadow)', edge, 0.7, 0.15);
      path('M0 ' + -z + 'v-' + n, edge, 0.7, 0.5);
      for (let f = 10; !mini && f < n - 3; f += 10) poly(plane(0, -z - f, w, d), glass, edge, 0.6, 0.44);
      poly([D, C, up(C), up(D)].join(' '), 'url(#' + id + 'l)', edge, 0.82);
      poly([B, C, up(C), up(B)].join(' '), 'url(#' + id + 'r)', edge, 0.82);
      for (let f = 10; !mini && f < n - 3; f += 10)
        path('M' + -d + ' ' + (d * k - z - f) + 'l' + w + ' ' + w * k + ' ' + d + ' ' + -d * k, shine, 0.8, 0.67);
      for (let t = 6; !mini && t < w; t += 7)
        path('M' + (t - d) + ' ' + ((t + d) * k - z) + 'v-' + n, shine, 0.85, 0.67);
      for (let t = 6; !mini && t < d; t += 7)
        path('M' + (w - t) + ' ' + ((w + t) * k - z) + 'v-' + n, edge, 0.65, 0.38);
      poly(plane(0, -z - n, w, d), glass, edge, 0.85, 0.96);
      path('M' + -d + ' ' + (d * k - z - n) + 'l' + w + ' ' + w * k + ' ' + d + ' ' + -d * k, shine, 1.35, 0.96);
      if (w > 18 && d > 18) poly(plane(0, -z - n + 3, w - 6, d - 6), 'none', edge, 0.6, 0.6);
    };
    box(0, h, a, b);
    if (cap) {
      out += '<g transform="translate(' + (a - b) * 0.26 + ' ' + (a + b) * 0.26 * k + ')">';
      box(h, 8, a * 0.48, b * 0.48);
      if (h > 90) {
        path('M0 ' + (-h - 8) + 'v-17', edge, 1);
        out += '<circle cy="' + (-h - 25) + '" r="1.7" fill="' + edge + '"/>';
      }
      out += '</g>';
    }
    out += '</g>';
  }
  visible.forEach(({ name, x, y, hot, preview }, i) => {
    const e = hot ? 'var(--city-stroke)' : wire;
    out +=
      '<g class="district' +
      (onlyCycle && !hot ? ' is-dim' : '') +
      '" data-district="' +
      (zoomed ? focus : i) +
      '" transform="translate(' +
      x +
      ' ' +
      y +
      ')">';
    poly(plane(0, -53, 143, 143), 'var(--city-shadow)', 'none', 0, 0.26, 'filter="url(#soft)"');
    for (let h = 7; h >= 0; h -= 7)
      poly(plane(0, -69 + h, 143, 143), h ? 'var(--city-glass)' : 'var(--city-base)', e, 0.97, 0.94);
    poly(plane(0, -64, 133, 133), hot ? 'var(--city-top)' : 'var(--city-glass)', e, 0.75, 0.32);
    for (let f = 0; f < 10; f++)
      for (let j of [-1, 1])
        path(
          'M' +
            j * (f * 14 + 6) +
            ' ' +
            (-66 + (f * 14 + 6) * k) +
            'l' +
            -j * (136 - f * 14) +
            ' ' +
            (136 - f * 14) * k,
          e,
          0.55,
          0.31,
        );
    const owned = mini
      ? preview.map((lines, n) => ({ path: String(n), lines }))
      : files.filter((f) => f.module === name);
    const items = zoomed ? owned.slice(page * 36, page * 36 + 36) : blocks(owned);
    if (!items.length) poly(plane(0, -60, 125, 125), 'none', e, 2, 0.75, 'stroke-dasharray="6 6"');
    const max = Math.max(1, ...districts.map((d) => d.preview[0] || 0), ...items.map((f) => f.lines));
    for (const { file, u, v, step, i: rank } of lots(items)) {
      const key = hash(file.path);
      const h = 10 + Math.round(136 * scale * Math.min(1, Math.sqrt(file.lines / max)));
      const w = Math.min(48, step * (0.58 + (key % 24) / 100));
      const d = Math.min(48, step * (0.58 + ((key >>> 8) % 24) / 100));
      const label = file.files
        ? file.path + ' · ' + file.count + (' ' + tr('files · largest') + ' ') + file.files[0].path
        : file.path;
      const unit = summary.unit || tr('lines');
      const size =
        file.tip ||
        (file.lines === null ? tr('Could not read') : (file.files ? (tr('Total') + ' ') : '') + file.lines.toLocaleString(locale()) + ' ' + unit);
      const target = targets.push(file) - 1;
      const attrs = mini
        ? ''
        : `data-lot="${target}" data-tip="${esc(size)}" data-filename="${esc(label)}" tabindex="0" role="button" aria-label="${esc(label)}, ${size}"`;
      const animate = !mini && (!changed || changed.has(file.path) || file.files?.some((f) => changed.has(f.path)));
      const lotHot = typeof file.hot === 'boolean' ? file.hot : hot && rank < 5;
      out += `<g class="city-lot${animate ? ' rise' : ''}" ${attrs} style="--delay:${(u + v) * 35}ms">`;
      tower(
        (u - v) * step - (w - d) / 2,
        ((u + v + 1) * step - 124 - (w + d) / 2) * k,
        w,
        d,
        h,
        lotHot,
        !mini && h > 44 && key % 3 !== 0,
      );
      out += '</g>';
    }
    out += '</g>';
  });
  if (!zoomed)
    for (const edge of summary.edges) {
      const a = lookup.get(edge.from),
        b = lookup.get(edge.to);
      if (!a || !b || a === b || (onlyCycle && !edge.cycle)) continue;
      const dx = b.x - a.x,
        dy = b.y - a.y,
        len = Math.hypot(dx, dy),
        nx = -dy / len,
        ny = dx / len;
      const width = edge.cycle ? 3.8 : 1.75,
        color = edge.cycle ? accent : wire;
      const gap = Math.min(80, len * 0.23),
        bend = edge.cycle ? 73 : 42;
      const x1 = a.x + (dx / len) * gap + nx * 16,
        y1 = a.y - 48 + (dy / len) * gap + ny * 16;
      const x2 = b.x - (dx / len) * gap + nx * 16,
        y2 = b.y - 48 - (dy / len) * gap + ny * 16;
      const cx = (x1 + x2) / 2 + nx * bend,
        cy = (y1 + y2) / 2 + ny * bend;
      const d = `M${x1} ${y1}Q${cx} ${cy} ${x2} ${y2}`;
      out += '<g class="city-link" pointer-events="none">';
      if (edge.cycle) path(d, color, 11, 0.17);
      path(d, shine, width + 2, 0.9);
      path(d, color, width, edge.cycle ? 1 : 0.86, edge.cycle ? '' : 'marker-end="url(#arrow)"');
      if (!mini)
        path(
          d,
          shine,
          edge.cycle ? 3 : 1.6,
          0.95,
          'class="city-flow" pathLength="100" stroke-linecap="round" stroke-dasharray="4 96"',
        );
      if (edge.cycle) {
        for (const [x, y] of [
          [x1, y1],
          [x2, y2],
        ])
          out += `<circle cx="${x}" cy="${y}" r="5" fill="${color}" stroke="${shine}" stroke-width="2"/>`;
        out += `<g transform="translate(${(x1 + x2 + 2 * cx) / 4} ${(y1 + y2 + 2 * cy) / 4}) rotate(${(Math.atan2(dy, dx) * 180) / Math.PI})"><circle r="13" fill="${color}" stroke="white" stroke-width="2"/><path d="M-6 0H6M1 -5l5 5-5 5" stroke="white" stroke-linecap="round" fill="none" stroke-width="1.8"/></g>`;
      }
      out += '</g>';
    }
  if (!mini && !zoomed)
    districts.forEach(({ name, x, y, hot, count }, i) => {
      const bottom = y >= 410 || districts.length < 3;
      const ly = bottom ? y + 103 : Math.max(28, y - 211);
      const lx = x + (x === 332 && !bottom ? -20 : x === 668 && !bottom ? 20 : 0);
      let title = '',
        units = 0;
      for (const ch of name) {
        units += ch.codePointAt(0) > 255 ? 16 : 9;
        if (units > 100) {
          title += '…';
          break;
        }
        title += ch;
      }
      const w = Math.max(
        86,
        Math.min(
          150,
          Array.from(title).reduce((n, c) => n + (c.charCodeAt(0) > 255 ? 16 : 9), hot ? 36 : 24),
        ),
      );
      out += `<g class="city-name${onlyCycle && !hot ? ' is-dim' : ''}" transform="translate(${lx} ${ly}) scale(${scale})" data-district="${i}" role="button" tabindex="0" aria-label="${esc(name)}" data-tip="${tr('{count} {count|file|files}', { count })}" data-filename="${esc(name)}"><g class="city-tag">`;
      path('M0 ' + (bottom ? -17 : 17) + 'v' + (bottom ? -24 : 24), hot ? accent : wire, 1.3);
      out += `<circle cy="${bottom ? -41 : 41}" r="3" fill="${hot ? accent : wire}"/><rect class="city-label" x="${-w / 2}" y="-17" width="${w}" height="34" rx="8"/>`;
      if (hot) out += `<rect x="${-w / 2 + 10}" y="-4" width="8" height="8" rx="2" fill="${accent}"/>`;
      out += `<text x="${hot ? 6 : 0}" y="5" text-anchor="middle">${esc(title)}</text></g></g>`;
    });
  const markup = out.replace(/(id="|url\(#)([a-z]+)(?=[")])/g, (_, start, id) => start + prefix + id);
  return {
    html: `<svg class="city-svg" viewBox="${area}" ${mini ? 'aria-hidden="true"' : tr('aria-label="Building model of the modules"')} xmlns="http://www.w3.org/2000/svg"><g class="city-view">${markup}</g></svg>`,
    targets,
    districts,
  };
}
