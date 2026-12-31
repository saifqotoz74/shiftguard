const view = document.getElementById('view');
const state = { kind: 'all' };
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money = n => '$' + Number(n || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const api = async (p, o) => { const r = await fetch(p, o); if (!r.ok) throw new Error(await r.text()); return r.json(); };

async function route() {
  const h = location.hash.replace(/^#\/?/, '') || 'overview';
  const [page] = h.split('/');
  document.querySelectorAll('#nav a').forEach(a => a.classList.toggle('active', a.dataset.route === page));
  view.innerHTML = '<div class="loading">Loading…</div>';
  try {
    if (page === 'overview') return overview();
    if (page === 'violations') return violations();
    if (page === 'locations') return locations();
    if (page === 'rules') return rules();
  } catch (e) { view.innerHTML = `<div class="panel"><h3>Error</h3><p>${esc(e.message)}</p></div>`; }
}

async function overview() {
  const d = await api('/api/overview');
  const t = d.totals;
  const total = d.by_type.reduce((a, x) => a + x.exposure, 0) || 1;
  view.innerHTML = `
    <div class="eyebrow">Scheduling compliance</div>
    <h1>What the schedule owes under the Fair Workweek rules.</h1>
    <p class="sub">Every posted schedule is checked against the jurisdiction's notice period, its rules on changes after posting, and the minimum rest between shifts. Each finding carries the premium or fine it exposes the operator to, and the clause it comes from.</p>
    <div class="kpis">
      <div class="kpi"><div class="n">${money(t.exposure)}</div><div class="l">Exposure identified</div><div class="h">premiums plus fines at the floor</div></div>
      <div class="kpi"><div class="n">${t.violations}</div><div class="l">Findings</div><div class="h">across ${t.schedules} schedules</div></div>
      <div class="kpi"><div class="n">${t.locations}</div><div class="l">Locations audited</div><div class="h">NYC and Chicago rules</div></div>
      <div class="kpi"><div class="n">${(d.by_type.find(x => x.type === 'no_consent_clopening') || {}).count || 0}</div><div class="l">Unconsented clopenings</div><div class="h">violations regardless of premium</div></div>
    </div>
    <div class="grid2">
      <div class="panel"><h3>Exposure by location</h3>
        <table><thead><tr><th>Location</th><th>Rule set</th><th class="num">Findings</th><th class="num">Exposure</th></tr></thead>
        <tbody>${d.by_location.map(l => `<tr><td class="t">${esc(l.location)}</td><td class="mono">${esc(l.jurisdiction)}</td>
          <td class="num">${l.count}</td><td class="num">${money(l.exposure)}</td></tr>`).join('')}</tbody></table>
      </div>
      <div class="panel"><h3>By rule</h3>
        <div class="bar">${d.by_type.map(x => `<span style="width:${(x.exposure / total * 100).toFixed(1)}%;background:${x.type === 'change_after_posting' ? 'var(--crit)' : x.type === 'clopening' ? 'var(--high)' : 'var(--green)'}"></span>`).join('')}</div>
        ${d.by_type.map(x => `<div class="row" style="justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--rule)">
          <span><span class="tag">${esc(x.type)}</span></span><span class="mono">${x.count} · ${money(x.exposure)}</span></div>`).join('')}
      </div>
    </div>`;
}

async function violations() {
  const d = await api(`/api/violations?kind=${state.kind}`);
  const kinds = ['all', 'late_posting', 'change_after_posting', 'clopening', 'no_consent_clopening'];
  view.innerHTML = `
    <div class="eyebrow">Findings</div>
    <h1>Every finding, with the money attached</h1>
    <p class="sub">A finding is a shift or a schedule that breaks a rule. Exposure is the premium owed (statutory maximum where the statute scales with notice) plus the fine floor where the jurisdiction sets one.</p>
    <div class="chips">${kinds.map(k => `<button class="chip ${state.kind === k ? 'on' : ''}" data-k="${k}">${k.replace(/_/g,' ')}</button>`).join('')}</div>
    <div class="panel" style="padding:0"><table>
      <thead><tr><th>Rule</th><th>Location</th><th>Week</th><th>Employee</th><th>Severity</th><th class="num">Exposure</th><th>Detail</th></tr></thead>
      <tbody>${d.violations.map(v => `<tr>
        <td><span class="tag">${esc(v.type)}</span></td><td>${esc(v.location_name)}<div class="meta">${esc(v.jurisdiction)}</div></td>
        <td class="mono">${esc(v.week_start)}</td><td>${esc(v.employee || '—')}</td>
        <td><span class="sev ${esc(v.severity)}">${esc(v.severity)}</span></td><td class="num">${money(v.exposure)}</td>
        <td style="max-width:520px">${esc(v.detail)}</td></tr>`).join('')}</tbody></table></div>`;
  document.querySelectorAll('[data-k]').forEach(b => b.onclick = () => { state.kind = b.dataset.k; violations(); });
}

async function locations() {
  const d = await api('/api/locations');
  view.innerHTML = `
    <div class="eyebrow">Locations</div>
    <h1>Schedules by site</h1>
    <p class="sub">Each location carries the jurisdiction whose rules apply. Posting dates are the audit's first test: a schedule posted inside the notice period makes every later change expensive.</p>
    ${d.locations.map(l => `<div class="panel">
      <div class="row"><div class="t">${esc(l.name)}</div><span class="spacer"></span>
        <span class="mono">${esc(l.city)} · ${esc(l.jurisdiction)} · ${l.employees} employees · ${money(l.exposure)} exposure</span></div>
      <table style="margin-top:10px"><thead><tr><th>Week</th><th>Posted</th><th></th></tr></thead>
      <tbody>${l.schedules.map(s => `<tr><td class="mono">${esc(s.week_start)}</td><td class="mono">${esc((s.posted_at || '').replace('T',' '))}</td>
        <td><a class="btn" href="/api/schedules/${s.id}/report" target="_blank">compliance report</a></td></tr>`).join('')}</tbody></table>
    </div>`).join('')}`;
}

async function rules() {
  const d = await api('/api/overview');
  view.innerHTML = `
    <div class="eyebrow">Rules</div>
    <h1>Only what was read from the source</h1>
    <p class="sub">Two jurisdictions are configured, each with the document the numbers came from. Premiums are modelled at the statutory maximum where the statute scales with the notice given, so exposure is an upper bound.</p>
    ${Object.entries(d.jurisdictions).map(([code, r]) => `<div class="panel">
      <div class="row"><div class="t">${esc(code)} — ${esc(r.name)}</div><span class="spacer"></span><a href="${esc(r.source)}" target="_blank" rel="noopener">source</a></div>
      <div class="meta" style="margin:6px 0 10px">${esc(r.source_note)}</div>
      <table><tbody>
        <tr><td>Advance notice</td><td class="num">${r.notice_days} days</td></tr>
        <tr><td>Schedule change premium</td><td class="num">${r.change_premium_max ? '$' + r.change_premium_min + '–$' + r.change_premium_max : r.predictability_hours + ' hour of predictability pay'}</td></tr>
        <tr><td>Minimum rest between shifts</td><td class="num">${r.min_rest_hours} hours</td></tr>
        <tr><td>Clopening premium</td><td class="num">${r.clopening_premium ? '$' + r.clopening_premium : (r.clopening_multiplier + '× pay for the shift')}</td></tr>
        <tr><td>Fine per offense</td><td class="num">${r.fine_per_offense ? '$' + r.fine_per_offense : 'n/a'}</td></tr>
      </tbody></table>
      <div class="meta" style="margin-top:8px">${esc(r.fine_note || '')} ${esc(r.coverage_note || '')}</div>
    </div>`).join('')}`;
}

window.addEventListener('hashchange', route);
route();
