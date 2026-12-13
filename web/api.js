/* thin fetch wrapper: cookies carry the session; errors become readable messages */
const API = {
  async req(method, url, body, isForm) {
    const o = { method, credentials: 'same-origin', headers: {} };
    if (body !== undefined) { if (isForm) o.body = body; else { o.headers['Content-Type'] = 'application/json'; o.body = JSON.stringify(body); } }
    const r = await fetch(url, o); const ct = r.headers.get('content-type') || '';
    const data = ct.includes('json') ? await r.json().catch(() => ({})) : await r.text();
    if (!r.ok) { const e = new Error((data && data.detail && (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail))) || ('HTTP ' + r.status)); e.status = r.status; throw e; }
    return data;
  },
  get: u => API.req('GET', u), post: (u, b) => API.req('POST', u, b), patch: (u, b) => API.req('PATCH', u, b), del: u => API.req('DELETE', u),
  form: (u, f) => API.req('POST', u, f, true),
};
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = v => Math.abs(v) >= 100 ? Number(v).toLocaleString('en-US', { maximumFractionDigits: 0 }) : String(+Number(v).toPrecision(5));
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const dshow = s => { if (!s) return ''; const p = String(s).split('-'); return p.length < 3 ? MON[p[1] - 1] + ' ' + p[0] : (+p[2]) + ' ' + MON[p[1] - 1] + ' ' + p[0]; };
const dts = s => { const p = String(s).split('-').map(Number); return Date.UTC(p[0], (p[1] || 1) - 1, p[2] || 1); };
function toast(m, ms) { const t = $('#toast'); t.textContent = m; t.className = 'show'; clearTimeout(t._h); t._h = setTimeout(() => t.className = '', ms || 4000); }
