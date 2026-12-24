import { createMcpAdapter } from './adapters/mcp-app.js';
import { createStandaloneAdapter } from './adapters/standalone.js';
import { createKitRegistry } from './core/kit-contract.js';
import { tr } from './core/i18n.js';
import { createStudioStore } from './core/store.js';
import { workshopKit } from './kits/workshop/index.js';

const registry = createKitRegistry();
registry.registerKit(workshopKit);

const hasHostBridge = typeof window !== 'undefined' && window.parent !== window;

async function bootstrap() {
  const rootEl = document.getElementById('studio-root');
  if (!rootEl) return;

  let adapter;
  let initialState = null;
  let store;

  if (hasHostBridge) {
    adapter = createMcpAdapter({
      translate: tr,
      onHostTheme: (theme) => {
        if (theme === 'light' || theme === 'dark') {
          document.documentElement.setAttribute('data-theme', theme);
          document.documentElement.style.colorScheme = theme;
        }
        if (store) store.actions.setPreviewTheme(theme);
      },
      onHostStyles: (vars) => {
        if (!vars || typeof vars !== 'object') return;
        for (const [key, val] of Object.entries(vars)) {
          if (typeof key === 'string' && key.startsWith('--') && val != null) {
            document.documentElement.style.setProperty(key, String(val));
          }
        }
      },
      onToolResult: (payload) => {
        if (store) store.actions.applyHostState(payload);
      },
      onTargetChannels: (channels) => {
        if (store) store.actions.setTargetChannels(channels);
      },
    });
    store = createStudioStore(adapter);
    try {
      initialState = await adapter.connect();
      if (typeof ResizeObserver === 'function' && typeof adapter.sendSizeChanged === 'function') {
        let raf = 0;
        let lastW = 0;
        let lastH = 0;
        const measure = () => {
          if (raf) return;
          raf = requestAnimationFrame(() => {
            raf = 0;
            const el = document.documentElement;
            const prev = el.style.height;
            el.style.height = 'max-content';
            const h = Math.ceil(el.getBoundingClientRect().height);
            el.style.height = prev;
            const w = Math.ceil(window.innerWidth || el.clientWidth || 0);
            if (w !== lastW || h !== lastH) {
              lastW = w;
              lastH = h;
              adapter.sendSizeChanged(w, h);
            }
          });
        };
        const ro = new ResizeObserver(measure);
        ro.observe(document.documentElement);
        if (document.body) ro.observe(document.body);
        measure();
      }
    } catch {
      adapter = createStandaloneAdapter();
      store = createStudioStore(adapter);
      initialState = await adapter.connect();
    }
  } else {
    adapter = createStandaloneAdapter();
    store = createStudioStore(adapter);
    initialState = await adapter.connect();
  }

  const kit = registry.getKit(store.getState().activeKitId) || workshopKit;
  kit.mount(rootEl, store.getState, store.actions);
  const urlParams = typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : null;
  const urlTheme = urlParams ? urlParams.get('theme') : '';
  const urlRoute = urlParams ? urlParams.get('route') : '';
  await store.actions.init(initialState);
  if (urlTheme === 'dark' || urlTheme === 'light') {
    store.actions.setPreviewTheme(urlTheme);
  }
  if (urlRoute) {
    store.actions.navigate(urlRoute);
  }

  if (hasHostBridge && typeof document !== 'undefined' && typeof window !== 'undefined') {
    let lastAutoSyncAt = 0;
    const triggerAutoSync = () => {
      const now = Date.now();
      if (now - lastAutoSyncAt < 1000) return;
      lastAutoSyncAt = now;
      store.actions.syncStudioState({ silent: true, background: true });
    };
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') triggerAutoSync();
    });
    window.addEventListener('focus', triggerAutoSync);
    window.setInterval(() => {
      if (!document.hidden) triggerAutoSync();
    }, 3000);
  }
}

bootstrap();
