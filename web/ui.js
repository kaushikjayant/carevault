/* shared UI pieces */
const S = { user: null, patients: [], pid: null, dash: null, view: 'overview', providers: {} };
const KIND = { consult: 'Consultation', lab: 'Lab', imaging: 'Imaging', admit: 'Admission', kit: 'Travel kit' };
const pill = (t, c) => `<span class="pill ${c}">${esc(t)}</span>`;
const stCls = s => s === 'ok' ? 'good' : 'bad', trCls = v => ({ improving: 'good', worsening: 'bad', stable: 'stable' }[v] || 'stable');

function nav(items, cur) { return `<nav class="side">${items.map(([k, label, ic]) => `<a href="#${k}" class="${k === cur ? 'on' : ''}"><i>${ic || ''}</i>${esc(label)}</a>`).join('')}</nav>`; }
function card(title, body, cls = '') { return `<section class="card ${cls}"><h2>${title}</h2>${body}</section>`; }
function kpi(label, value, note, cls) { return `<div class="kpi ${cls}"><span class="kl">${esc(label)}</span><span class="kv">${value}</span><span class="kn">${note}</span></div>`; }
function rangeBar(t) {
  const [lo, hi] = t.ref, v = t.value ?? t.pts[t.pts.length - 1].v, a = lo ?? 0, b = hi ?? Math.max(v, a) * 1.3, sp = (b - a) || 1; let vmin = a - sp * .9; const vmax = b + sp * 1.6; if (lo == null) vmin = Math.min(0, v - sp);
  const pos = Math.max(0, Math.min(1, (v - vmin) / (vmax - vmin))) * 100, g0 = lo == null ? 0 : (a - vmin) / (vmax - vmin) * 100, g1 = hi == null ? 100 : (b - vmin) / (vmax - vmin) * 100;
  return `<span class="bar"><i class="zone" style="left:${g0.toFixed(1)}%;width:${(g1 - g0).toFixed(1)}%"></i><b class="mk ${t.status === 'ok' ? '' : 'bad'}" style="left:${pos.toFixed(1)}%"></b></span>`;
}
function resultRows(rows) {
  return `<div class="tw"><table><thead><tr><th>Test</th><th>Latest</th><th>Range</th><th>Date</th><th>Trend</th></tr></thead><tbody>${rows.map(r => `<tr><td><b>${esc(r.test)}</b></td><td class="${r.status === 'ok' ? '' : 'flag'}">${fmt(r.value)} <small>${esc(r.unit)}</small></td><td class="rbcell">${rangeBar(r)}<small>${r.ref[0] ?? ''} - ${r.ref[1] ?? ''}</small></td><td>${esc(dshow(r.date))}</td><td>${r.trend.pct == null ? '-' : pill((r.trend.pct > 0 ? '+' : '') + r.trend.pct + '% ' + r.trend.verdict, trCls(r.trend.verdict))}</td></tr>`).join('')}</tbody></table></div>`;
}
function alertsHTML(fl) { return fl.length ? fl.map(f => `<div class="alert ${f.level}"><b>${esc(f.title)}</b><span>${esc(f.detail)}</span></div>`).join('') : '<p class="small">No rule-based alerts from the data on file.</p>'; }
function timelineHTML(tl, withDelete) {
  return tl.slice().reverse().map(r => `<article class="ev ${r.kind}"><div class="evh"><span class="date">${esc(dshow(r.date))}</span><span class="tag">${KIND[r.kind] || r.kind}</span></div><h3>${esc(r.title)}</h3><p class="meta">${esc([r.doctor, r.facility].filter(Boolean).join(' - '))}</p>${r.summary ? `<p>${esc(r.summary)}</p>` : ''}<div class="evf" data-rec="${r.id}"></div>${withDelete ? `<button class="mini" data-delrec="${r.id}">Remove</button>` : ''}</article>`).join('') || '<p class="small">No records yet - upload some documents.</p>';
}
