import { isSafeColor } from '../../core/validators.js';

export function esc(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function safeSwatch(color, fallback) {
  return isSafeColor(color) ? String(color).trim() : fallback;
}

export function packKeyOf(pack) {
  return `${pack?.source || 'builtin'}:${pack?.id || ''}`;
}

export function packSwatches(pack, theme = 'light') {
  const tok = theme === 'dark' && pack?.tokens?.dark && Object.keys(pack.tokens.dark).length
    ? pack.tokens.dark
    : (pack?.tokens?.light || {});
  return [
    safeSwatch(tok['--ui-bg'] || tok['--bg-canvas-start'], theme === 'dark' ? '#16191e' : '#f4f5f7'),
    safeSwatch(tok['--ui-text'] || tok['--text-primary'], theme === 'dark' ? '#f0f2f5' : '#121417'),
    safeSwatch(tok['--ui-accent'] || tok['--accent-coral'] || tok['--accent-primary'], '#4f54e0'),
  ];
}

// SVG is allowed: an <img> never runs a script inside it, and the server validates art.svg too.
const SAFE_IMG = /^data:image\/(png|jpeg|webp|gif|svg\+xml);base64,[A-Za-z0-9+/=]+$/;

/** The pack's cover image: art.svg for this theme, then the light art, then a supplied screenshot. */
export function packCover(pack, theme = 'light') {
  const art = pack?.preview_art && typeof pack.preview_art === 'object' ? pack.preview_art : {};
  const shots = Array.isArray(pack?.preview_images) ? pack.preview_images : [];
  return [art[theme], art.light, ...shots].find((u) => typeof u === 'string' && SAFE_IMG.test(u)) || '';
}

const hasSpecimen = (pack) => typeof pack?.card_preview_html === 'string' && pack.card_preview_html.trim() !== '';

/**
 * A pack's thumbnail: its cover art, else its real specimen at thumbnail size, else a type swatch.
 * `prefer: 'specimen'` puts the specimen first (for a detail view that should show the real render).
 * Specimen HTML goes into an iframe with an empty sandbox (no scripts, no same-origin), scaled down
 * from a 1024px stage by `fitStages`.
 */
export function thumbNode(pack, { theme = 'light', prefer = 'art' } = {}) {
  const box = document.createElement('div');
  box.className = 'pk-art';
  const img = prefer === 'specimen' && hasSpecimen(pack) ? '' : packCover(pack, theme);
  if (img) {
    const im = document.createElement('img');
    im.src = img;
    im.alt = '';
    im.className = 'pk-img';
    box.appendChild(im);
    return box;
  }
  if (hasSpecimen(pack)) {
    const stage = document.createElement('div');
    stage.className = 'pk-stage';
    stage.dataset.base = '1024';
    const fr = document.createElement('iframe');
    fr.setAttribute('sandbox', '');
    fr.setAttribute('aria-hidden', 'true');
    fr.tabIndex = -1;
    fr.title = '';
    fr.srcdoc = pack.card_preview_html;
    stage.appendChild(fr);
    box.appendChild(stage);
    fitStages(box);
    return box;
  }
  const [bg, ink, accent] = packSwatches(pack, theme);
  box.classList.add('is-type');
  box.style.background = bg;
  box.style.color = ink;
  const aa = document.createElement('span');
  aa.className = 'pk-aa';
  aa.textContent = 'Aa';
  const dot = document.createElement('span');
  dot.className = 'pk-dot';
  dot.style.background = accent;
  box.append(aa, dot);
  return box;
}

const stageObserver = typeof ResizeObserver === 'function'
  ? new ResizeObserver((entries) => entries.forEach((en) => {
    en.target.querySelectorAll(':scope > .pk-stage, :scope > .dv-stage').forEach(scaleStage);
  }))
  : null;

function scaleStage(stage) {
  const base = Number(stage.dataset.base) || 1024;
  const w = stage.parentElement ? stage.parentElement.clientWidth : 0;
  if (w > 0) stage.style.setProperty('--k', String(w / base));
}

/** Keep every scaled stage inside `rootEl` sized to its parent box. */
export function fitStages(rootEl) {
  rootEl.querySelectorAll('.pk-stage, .dv-stage').forEach((stage) => {
    if (stageObserver && stage.parentElement) stageObserver.observe(stage.parentElement);
    requestAnimationFrame(() => scaleStage(stage));
  });
}
