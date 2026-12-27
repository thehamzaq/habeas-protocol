// SPDX-License-Identifier: MIT
//
// Shared by every page that talks to the local API: playground, simulator,
// conflicts, ingest and authoring. Load it before the page's own script.

// Probe the loopback API only when the page is itself served from loopback, so
// the public GitHub Pages copy never touches a visitor's own machine.
const API_BASE_CANDIDATES = ['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname)
  ? ['http://127.0.0.1:5544', '/api'] : [];

const escape = s => String(s)
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;').replace(/'/g, '&#39;');

async function fetchJson(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url} answered ${r.status}`);
  return r.json();
}

async function findApi() {
  for (const base of API_BASE_CANDIDATES) {
    const root = base.endsWith('/api') ? base.slice(0, -4) : base;
    try {
      // Not /api/health: that needs Postgres, which these pages do not use and
      // the Docker image does not have.
      const r = await fetch(`${root}/api/claims`);
      if (r.ok) return root;
    } catch (e) { /* not running at this address; try the next one */ }
  }
  return null;
}

// Explains why a page is idle, with commands that work from a fresh clone.
function apiNotice(what, page) {
  return `<div class="api-notice" role="status">
    <p><strong>${escape(what)} needs the local API, which is not running.</strong>
    The public copy of this dashboard is static and cannot run Catala. To use it on your own machine:</p>
    <pre><code>git clone https://github.com/thehamzaq/habeas-protocol
cd habeas-protocol
make api-docker
# second terminal, from the repo root:
python3 -m http.server 8001 --bind 127.0.0.1</code></pre>
    <p>Then open <code>http://127.0.0.1:8001/dashboard/${escape(page)}</code>. The server must run from the
    repo root, because the pages read <code>../rules/</code>.</p>
  </div>`;
}

// --- JSON Schema helpers -------------------------------------------------
//
// `catala json-schema` emits [input, output]: a top-level object whose fields
// are primitives, a $ref to a struct or enum, or an array of one of those.

function inputSchema(data) { return Array.isArray(data) ? data[0] : data; }

function resolveRef(schema, ref) {
  if (!ref || !ref.startsWith('#/definitions/')) return null;
  return schema.definitions[ref.slice('#/definitions/'.length)];
}
function isEnum(def) { return def && Array.isArray(def.enum); }
function isStruct(def) { return def && def.type === 'object' && def.properties; }
function isArray(def) { return def && def.type === 'array' && def.items; }
// Catala numbers are oneOf [number, integer, string].
function isNumberish(prop) {
  if (!prop) return false;
  if (prop.type === 'number' || prop.type === 'integer') return true;
  return Array.isArray(prop.oneOf) && prop.oneOf.some(o => o.type === 'number' || o.type === 'integer');
}

function defaultValue(schema, prop) {
  const def = prop.$ref ? resolveRef(schema, prop.$ref) : prop;
  if (!def) return null;
  if (isEnum(def)) return def.enum[0];
  if (isStruct(def)) {
    return Object.fromEntries(Object.entries(def.properties).map(([k, p]) => [k, defaultValue(schema, p)]));
  }
  if (def.type === 'boolean') return false;
  if (isNumberish(def)) return '0';
  if (isArray(def)) {
    // Start struct lists with one item, so there are fields to fill in.
    const item = def.items.$ref && resolveRef(schema, def.items.$ref);
    if (!isStruct(item)) return [];
    // A test made of prongs needs each prong exactly once: ladd_v_marshall
    // rejects any other list, so start with one item per prong.
    const prong = item.properties.prong && resolveRef(schema, item.properties.prong.$ref);
    if (isEnum(prong)) return prong.enum.map(p => ({ ...defaultValue(schema, def.items), prong: p }));
    return [defaultValue(schema, def.items)];
  }
  return '';
}

function defaultsFromSchema(schema) {
  return defaultValue(schema, { $ref: schema.$ref }) || {};
}

// --- Form rendering ------------------------------------------------------

function renderField(schema, prop, value, path) {
  const def = prop.$ref ? resolveRef(schema, prop.$ref) : prop;
  const id = escape(path.join('.'));
  const attrs = kind => `data-path="${id}" data-kind="${kind}" aria-label="${id}"`;
  const option = (v, selected) => `<option value="${escape(v)}"${selected ? ' selected' : ''}>${escape(v)}</option>`;

  if (isEnum(def)) return `<select ${attrs('enum')}>${def.enum.map(e => option(e, e === value)).join('')}</select>`;
  if (isStruct(def)) return renderStruct(schema, def, value || {}, path);
  if (def && def.type === 'boolean') {
    return `<select ${attrs('bool')}>${option('false', !value)}${option('true', !!value)}</select>`;
  }
  if (isNumberish(def)) {
    return `<input type="text" inputmode="decimal" ${attrs('number')} value="${escape(value ?? '')}">`;
  }
  if (isArray(def)) {
    const items = (Array.isArray(value) ? value : []).map((item, i) => `<div class="pg-list-item">
        <div class="pg-list-item-h"><span>[${i}]</span><button type="button" class="pg-list-item-rm" data-action="remove" data-idx="${i}" aria-label="remove ${id} item ${i}">remove</button></div>
        ${renderField(schema, def.items, item, path.concat([i]))}
      </div>`).join('');
    return `<div class="pg-array" data-path="${id}">${items}
      <div class="pg-list-controls"><button type="button" data-action="add" aria-label="add item to ${id}">+ add item</button></div>
    </div>`;
  }
  return `<input type="text" ${attrs('string')} value="${escape(value ?? '')}">`;
}

function renderStruct(schema, def, value, path) {
  const head = path.length ? `<div class="pg-fieldgroup-h">${escape(path.join('.'))}</div>` : '';
  const fields = Object.entries(def.properties).map(([k, prop]) => `<div class="pg-field">
      <div class="pg-field-k">${escape(k)}</div>
      <div class="pg-field-input">${renderField(schema, prop, value && value[k], path.concat([k]))}</div>
    </div>`).join('');
  return `<div class="pg-fieldgroup">${head}${fields}</div>`;
}

function parsePath(s) { return s.split('.').map(p => /^\d+$/.test(p) ? parseInt(p, 10) : p); }

function setByPath(obj, path, value) {
  let cur = obj;
  for (let i = 0; i < path.length - 1; i++) {
    if (cur[path[i]] == null) cur[path[i]] = typeof path[i + 1] === 'number' ? [] : {};
    cur = cur[path[i]];
  }
  cur[path[path.length - 1]] = value;
}

// Read a mounted form back into the object the API expects. Lists are seeded
// first, so an empty list is sent as [] and not left out. Numbers go as
// strings, which Catala accepts without losing decimal places.
function collectInputs(root) {
  const out = {};
  root.querySelectorAll('.pg-array[data-path]').forEach(el => setByPath(out, parsePath(el.dataset.path), []));
  root.querySelectorAll('[data-path][data-kind]').forEach(el => {
    setByPath(out, parsePath(el.dataset.path), el.dataset.kind === 'bool' ? el.value === 'true' : el.value);
  });
  return out;
}

// Render a form for `schema` into `root` and wire its list buttons.
function mountForm(root, schema, values) {
  const top = resolveRef(schema, schema.$ref);
  if (!isStruct(top)) {
    root.innerHTML = '<p class="pg-error">Could not parse schema.</p>';
    return;
  }
  root.innerHTML = renderStruct(schema, top, values, []);
  root.querySelectorAll('.pg-array button[data-action]').forEach(btn => {
    btn.onclick = () => {
      const arr = btn.closest('.pg-array');
      const path = parsePath(arr.dataset.path);
      const next = collectInputs(root);
      const list = path.reduce((o, p) => o[p], next);
      if (btn.dataset.action === 'remove') list.splice(parseInt(btn.dataset.idx, 10), 1);
      else list.push(defaultValue(schema, itemSchema(schema, top, path)));
      mountForm(root, schema, next);
    };
  });
}

// The schema of one item of the list found at `path`.
function itemSchema(schema, top, path) {
  let def = top;
  for (const p of path) {
    const prop = typeof p === 'number' ? def.items : def.properties[p];
    def = prop.$ref ? resolveRef(schema, prop.$ref) : prop;
  }
  return def.items;
}
