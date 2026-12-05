export const REQUIRED_VIEWS = Object.freeze([
  'welcome',
  'styles',
  'styleDetail',
  'interaction',
  'tools',
  'project',
]);

export function validateKitDefinition(kit) {
  if (!kit || typeof kit !== 'object') {
    throw new Error('Kit definition must be an object.');
  }
  if (typeof kit.id !== 'string' || !kit.id.trim()) {
    throw new Error('Kit must define a non-empty string id.');
  }
  if (typeof kit.name !== 'string' || !kit.name.trim()) {
    throw new Error(`Kit "${kit.id}" must define a name.`);
  }
  if (typeof kit.renderView !== 'function') {
    throw new Error(`Kit "${kit.id}" must implement renderView(viewId, state, actions).`);
  }
  if (typeof kit.mount !== 'function') {
    throw new Error(`Kit "${kit.id}" must implement mount(rootEl, getState, actions).`);
  }
}

export function createKitRegistry() {
  const kits = new Map();
  return {
    registerKit(kit) {
      validateKitDefinition(kit);
      kits.set(kit.id, kit);
      return kit;
    },
    getKit(id) {
      return kits.get(id) || null;
    },
    listKits() {
      return Array.from(kits.values()).map((k) => ({
        id: k.id,
        name: k.name,
        description: k.description || '',
      }));
    },
  };
}
