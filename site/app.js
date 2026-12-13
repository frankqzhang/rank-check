// Shared by all three pages. <body data-page="summary|players|breakouts"> picks which views render.
{
const $ = s => document.querySelector(s);
const PAGE = document.body.dataset.page || 'summary';
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct = (x, d = 1) => (x * 100).toFixed(d) + '%';
const num = n => Number(n).toLocaleString('en-US');
const ordn = n => { const s = ['th','st','nd','rd'], v = n % 100; return n + (s[(v - 20) % 10] || s[v] || s[0]); };
const fin = f => Number.isInteger(f) ? String(f) : 'T' + Math.floor(f);
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
const store = (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} };
let D = null, P = null, fmt = 'ppr', pos = 'WR', metric = 'balanced', week = null, poolOnly = false, bold = 0;
try { fmt = localStorage.getItem('rc-fmt') || 'ppr'; pos = localStorage.getItem('rc-pos') || 'WR'; metric = localStorage.getItem('rc-score') || 'balanced'; bold = +localStorage.getItem('rc-bold') || 0; } catch (e) {}
try { week = +sessionStorage.getItem('rc-week') || null; } catch (e) {}  // the week follows you between pages for this visit
if (!['balanced', 'breakouts'].includes(metric)) metric = 'balanced';
if (![0, 4, 6, 8, 12].includes(bold)) bold = 0;
// seasons come from the switch build_site.py stamps into each page, newest first; ?season=2025 picks an older one.
// The summary page's Overall view (pos 'ALL') can also pool every season: ?season=all
const SEASONS = [...document.querySelectorAll('.seg button[data-s]')].map(b => +b.dataset.s).filter(Boolean);
const askedSeason = new URLSearchParams(location.search).get('season');
let season = askedSeason === 'all' && PAGE === 'summary' ? 'all' : +askedSeason;
if (season !== 'all' && !SEASONS.includes(season)) season = SEASONS[0];
if (season === 'all') pos = 'ALL';
let O = null;  // data-overall.json, read once on the summary page
const OV = () => pos === 'ALL';
const ALLS = () => season === 'all';
const seasonQ = () => season === SEASONS[0] ? '' : '?season=' + season;
const linkQ = () => ALLS() || season === SEASONS[0] ? '' : '?season=' + season;  // the other pages have no all-seasons view
const WORD = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'];
const NOUN = {WR: ['wide receiver', 'receivers', 'receiver'], RB: ['running back', 'running backs', 'running back'], QB: ['quarterback', 'quarterbacks', 'quarterback'], TE: ['tight end', 'tight ends', 'tight end']};
const N = () => NOUN[pos] || [pos, pos + 's', pos];
const C = id => D.creators.find(c => c.id === id);
// the rankers with boards at this position (not every channel ranks every position), in the site's fixed order
const IDS = () => D.creators.map(c => c.id).filter(id => P.season_scores[fmt].some(r => r.id === id));
const col = id => `var(--c${C(id).slot})`;
const chip = id => `<span class="sw" style="background:${col(id)}"></span>`;
const fi = () => D.formats.indexOf(fmt);
const W = w => P.weeks.find(x => x.week === w);
const hashFor = w => pos.toLowerCase() + '-week-' + w;
const rate = x => x == null ? '–' : pct(x);
const hm = a => `${num(a[0])}–${num(a[1])}`;
const hmRate = a => a[0] + a[1] ? a[0] / (a[0] + a[1]) : -1;
const plural = (n, one, many) => `${num(n)} ${n === 1 ? one : many}`;
const kinds = list => [list.filter(x => x.kind === 'breakout').length, list.filter(x => x.kind === 'bust').length];
const BAL = () => metric === 'balanced';
const sc = r => r[BAL() ? 'balanced_accuracy' : 'breakout_accuracy'];
const what = () => BAL() ? 'surprises' : 'breakouts';
const acc = (r, w) => r.weekly_by[metric][w] ?? null;
const LB = () => P.season_scores[fmt].slice().sort((a, b) => (sc(b) ?? -1) - (sc(a) ?? -1) || b.surprise_calls[0] - a.surprise_calls[0]);
const won = r => r.weeks_won_by[metric];
const rateHM = a => `${rate(hmRate(a) < 0 ? null : hmRate(a))} (${hm(a)})`;
const weekCounts = sp => { const [nb, nu] = kinds(sp); return BAL() ? `${plural(nb, 'breakout', 'breakouts')} and ${plural(nu, 'bust', 'busts')}` : plural(nb, 'breakout', 'breakouts'); };

// ---------- shared header: switches, nav links that carry the week ----------
function header() {
  document.querySelectorAll('.seg button').forEach(b => b.setAttribute('aria-pressed', b.dataset.s ? b.dataset.s === String(season) : b.dataset.f ? b.dataset.f === fmt : b.dataset.m ? b.dataset.m === metric : b.dataset.p === pos));
  if (P) document.querySelectorAll('.spots').forEach(e => { e.textContent = P.surprise_spots; });
  const allBtn = $('.seg button[data-s="all"]'); if (allBtn) allBtn.hidden = !OV();
  document.querySelectorAll('a[data-to]').forEach(a => { a.href = a.dataset.to + linkQ() + (week && !OV() ? '#' + hashFor(week) : ''); });
  document.querySelectorAll('a[data-home]').forEach(a => { const [path, h] = a.dataset.home.split('#'); a.href = path + seasonQ() + (h ? '#' + h : ''); });
  if (PAGE === 'players') $('#title').textContent = `${D.season}: every ranked ${N()[0]}`;
  else if (PAGE === 'breakouts') $('#title').textContent = `${D.season} ${N()[0]} ${BAL() ? 'breakouts and busts' : 'breakouts'}`;
  // a channel with no boards this season is left out; say so
  const on = D.creators.filter(c => c.active !== false), off = D.creators.filter(c => c.active === false);
  const note = $('#season-note');
  if (note) { note.textContent = off.length ? `${off.map(c => c.name).join(' and ')} posted no weekly rankings in ${D.season}, so ${D.season} covers ${WORD[on.length] || on.length} channels.` : ''; note.hidden = !off.length || ALLS(); }
  if ($('#who')) $('#who').textContent = `${D.season}: ` + on.map(c => c.full_name).join(', ') + '.' + (off.length ? ` ${off.map(c => c.full_name).join(' and ')} posted no weekly rankings that season.` : '') + ' More channels are on the way.';
  $('#foot').textContent = `Rank Check. Updated ${D.updated}. Fantasy points from Sleeper's public stats. Rankings belong to their creators; every week links to the video we graded.`;
}

function chips() {
  $('#chips').innerHTML = P.weeks.map(w => `<button data-w="${w.week}" aria-pressed="${w.week === week}">Wk ${w.week}</button>`).join('');
}

// ---------- summary page ----------
// the newest season is the one still being played
const LIVE = () => season === SEASONS[0];
const names = ids => { const n = ids.map(id => `${chip(id)}<b>${esc(C(id).name)}</b>`); return n.length < 3 ? n.join(' and ') : n.slice(0, -1).join(', ') + ' and ' + n[n.length - 1]; };

// the answer up front: who leads, by how much, and what the number means
function verdict() {
  const lb = LB().filter(r => sc(r) != null);
  if (!lb.length) return '';
  const top = sc(lb[0]), lead = lb.filter(r => rate(sc(r)) === rate(top)), next = lb[lead.length];
  const when = LIVE() ? `through week ${P.weeks[P.weeks.length - 1].week}` : `in ${D.season}`;
  let t = lead.length > 1 ? `${names(lead.map(r => r.id))} are tied for first ${when} at <b>${rate(top)}</b>.`
    : `${names([lb[0].id])} ${LIVE() ? 'leads' : 'finished first'} ${when} with <b>${rate(top)}</b>`
      + (next ? `, ${((top - sc(next)) * 100).toFixed(1)} points ahead of ${esc(C(next.id).name)}.` : '.');
  t += BAL() ? ' That\'s how often a board called the week\'s surprises right, with breakouts and busts counting equally.'
    : ' That\'s how often a board saw a breakout coming: it ranked the player above the consensus before his big week.';
  t += top >= .5 ? ' A coin flip gets 50%.' : ` Nobody ${LIVE() ? 'is beating' : 'beat'} a coin flip (50%)${LIVE() ? ' yet' : ''}.`;
  // a leader with few boards may just have had a lucky stretch; say so
  const n = P.weeks.length;
  lead.forEach(r => { if (r.weeks_scored < n * .75) t += ` ${esc(C(r.id).name)} posted ${N()[0]} rankings in only ${r.weeks_scored} of the ${n} weeks.`; });
  return t;
}

function hero() {
  const lb = LB();
  $('#title').textContent = `Who ${LIVE() ? 'ranks' : 'ranked'} ${D.season} ${N()[1]} best?`;
  $('#verdict').innerHTML = verdict();
  $('#chart-title').textContent = BAL() ? 'Season score after each week' : 'Breakouts called right, season to date';
  $('#scoreboard').innerHTML = lb.map((r, i) => `<div class="sb${i ? '' : ' lead'}"><span class="pos">${i + 1}</span>
    <span class="who">${chip(r.id)}<a href="${esc(C(r.id).channel_url)}">${esc(C(r.id).name)}</a></span>
    <span class="big">${rate(sc(r))}</span>
    <span class="meta">${BAL() ? `Breakouts ${hm(r.breakout_calls)} · busts ${hm(r.bust_calls)}` : `${num(r.breakout_calls[0])} of ${num(r.breakout_calls[0] + r.breakout_calls[1])} breakouts right`}<br>${plural(won(r), 'week', 'weeks')} won</span></div>`).join('');
  $('#legend').innerHTML = lb.map(r => `<span>${chip(r.id)}${esc(C(r.id).name)}</span>`).join('');
}

function standings() {
  const lb = LB();
  $('#season-title').textContent = `Season standings: ${weekCounts(P.weeks.flatMap(w => w.surprises[fmt]))}`;
  const cols = [
    ['Balanced', r => r.balanced_accuracy ?? -1, r => rate(r.balanced_accuracy)],
    ['Breakouts', r => hmRate(r.breakout_calls), r => rateHM(r.breakout_calls)],
    ['Busts', r => hmRate(r.bust_calls), r => rateHM(r.bust_calls)],
    ['All surprises', r => r.surprise_accuracy ?? -1, r => rate(r.surprise_accuracy)],
    ['Weeks won', won, won],
    // lower is better, so the "best" lookup below compares negated gaps, rounded as shown so a shown tie bolds both
    ['Accuracy gap', r => -Number(r.accuracy_gap.toFixed(1)), r => r.accuracy_gap.toFixed(1) + ' pts', 'Average points off per player, FantasyPros-style. Lower is better.'],
    ['Pair accuracy', r => r.pairwise_accuracy_shared, r => pct(r.pairwise_accuracy_shared)],
    ['Top-12 hits', r => r.top12_hit_rate, r => pct(r.top12_hit_rate, 0)],
    ['Top-12 pts / wk', r => r.avg_top12_points, r => r.avg_top12_points.toFixed(1)]];
  $('#standings').innerHTML = tableHTML(lb, cols);
}

function weekWinner(w) {
  const s = W(w).scores[fmt], v = Object.values(s).map(sc).filter(x => x != null);
  if (!v.length) return [];
  const best = Math.max(...v);
  return Object.keys(s).filter(id => sc(s[id]) === best);
}

// the season race: each ranker's score on every call from the first week through week w, pooled the way the
// season standings pool them, so the last point is the standings number
function race() {
  const out = {};
  IDS().forEach(id => { const b = [0, 0], u = [0, 0]; let any = false; out[id] = {};
    P.weeks.forEach(x => { const s = x.scores[fmt][id];
      if (s) { any = true; b[0] += s.breakout_calls[0]; b[1] += s.breakout_calls[1]; u[0] += s.bust_calls[0]; u[1] += s.bust_calls[1]; }
      const br = hmRate(b), bu = hmRate(u), both = [br, bu].filter(v => v >= 0);
      out[id][x.week] = !any ? null : BAL() ? (both.length ? both.reduce((p, q) => p + q) / both.length : null) : (br < 0 ? null : br); }); });
  return out;
}

function drawChart() {
  if (!$('#chart') || !D) return;
  if (OV()) { if (O) drawRace(overallRace()); return; }
  if (!P) return;
  const lb = LB(), wks = P.weeks.map(w => w.week), R = race(), cum = (id, w) => R[id]?.[w] ?? null;
  drawRace({
    ids: lb.map(r => r.id), n: wks.length, weeks: wks, sel: wks.indexOf(week),
    val: (id, i) => cum(id, wks[i]),
    dot: (id, i) => !!W(wks[i]).scores[fmt][id],
    best: i => weekWinner(wks[i]), when: i => `Week ${wks[i]}`,
    tip: i => { const w = wks[i], win = weekWinner(w), rows = lb.map(z => [z.id, cum(z.id, w), acc(z, w)]).sort((a, b) => (b[1] ?? -1) - (a[1] ?? -1));
      return `<b>Through week ${w}</b><div class="th"><em>Season</em><em class="w">Wk ${w}</em></div>` + rows.map(([id, v, wv]) =>
        `<div>${chip(id)}${esc(C(id).name)}${win.includes(id) ? ' ★' : ''}<em>${rate(v)}</em><em class="w">${rate(wv)}</em></div>`).join(''); },
    click: i => { location.hash = hashFor(wks[i]); },
  });
}

// one running-score chart for both views. S: ids (leaderboard order), n points, weeks (week number of each point),
// seasons (season of each point, when there are several), sel (highlighted point or -1), val/dot(id, i),
// best(i) (that point's winners), when(i) (its name), tip(i) (hover HTML), click(i) or null
function drawRace(S) {
  const box = $('#chart'), svg = box.querySelector('svg'), Wd = box.clientWidth, H = box.clientHeight;
  if (!Wd) return;
  const n = S.n, narrow = Wd < 520, idx = [...Array(n).keys()];
  const vals = S.ids.flatMap(id => idx.map(i => S.val(id, i))).filter(v => v != null);
  if (!vals.length) { svg.innerHTML = ''; return; }
  const vmin = Math.min(...vals, .5), vmax = Math.max(...vals, .5), st = vmax - vmin > .35 ? .1 : .05;
  const k0 = Math.max(0, Math.floor((vmin - .02) / st)), k1 = Math.min(Math.round(1 / st), Math.ceil((vmax + .02) / st));
  const lo = k0 * st, hi = k1 * st;
  const m = {l: 40, r: narrow ? 52 : 150, t: 12, b: 62};
  const step = (Wd - m.l - m.r) / n, x = i => m.l + (i + .5) * step;
  const y = v => m.t + (hi - v) / (hi - lo) * (H - m.t - m.b);
  let g = '';
  for (let k = k0; k <= k1; k++) { const v = k * st; g += `<line x1="${m.l}" x2="${Wd - m.r}" y1="${y(v)}" y2="${y(v)}" style="stroke:var(--rule)"/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${Math.round(v * 100)}%</text>`; }
  g += `<line x1="${m.l}" x2="${Wd - m.r}" y1="${y(.5)}" y2="${y(.5)}" style="stroke:var(--mute)" stroke-dasharray="4 4"/><text x="${m.l + 6}" y="${y(.5) - 6}">Coin flip</text>`;
  if (S.sel >= 0) g += `<rect x="${x(S.sel) - step / 2}" y="${m.t}" width="${step}" height="${H - m.t - m.b + 28}" style="fill:var(--soft)"/>`;
  if (S.seasons) {
    // several seasons: name each one at its first week, with a rule between seasons
    S.seasons.forEach((s, i) => { if (i && s === S.seasons[i - 1]) return;
      if (i) g += `<line x1="${x(i) - step / 2}" x2="${x(i) - step / 2}" y1="${m.t}" y2="${H - m.b + 4}" style="stroke:var(--mute)"/>`;
      g += `<text x="${x(i) - step / 2 + 4}" y="${H - m.b + 18}">${s}</text>`; });
  } else {
    S.weeks.forEach((w, i) => { if (step >= 22 || i % 2 === 0 || i === S.sel) g += `<text x="${x(i)}" y="${H - m.b + 18}" text-anchor="middle">${step < 46 ? w : 'Wk ' + w}</text>`; });
    if (step < 46) g += `<text x="${m.l - 6}" y="${H - m.b + 18}" text-anchor="end">Wk</text>`;
  }
  g += `<text x="${m.l - 6}" y="${H - 14}" text-anchor="end">Best</text>`;
  const bw0 = Math.max(2, Math.min(16, step - (step > 8 ? 4 : 1)));
  idx.forEach(i => { const win = S.best(i), bw = bw0 / Math.max(1, win.length);
    win.forEach((id, k) => g += `<rect x="${x(i) - bw0 / 2 + k * bw}" y="${H - 26}" width="${bw - (win.length > 1 ? 1 : 0)}" height="16" rx="${bw0 > 6 ? 3 : 1}" style="fill:${col(id)}"><title>${esc(S.when(i))}: ${esc(C(id).name)}</title></rect>`); });
  // the running score carries across a week a ranker skipped; dots mark the weeks they posted, when there's room
  S.ids.forEach(id => { let d = '';
    idx.forEach(i => { const v = S.val(id, i); if (v != null) d += `${d ? 'L' : 'M'}${x(i)},${y(v)}`; });
    g += `<path class="line" d="${d}" fill="none" style="stroke:${col(id)}" stroke-width="2" stroke-linejoin="round"/>`;
    if (step >= 12) g += idx.filter(i => S.dot(id, i) && S.val(id, i) != null).map(i => `<circle cx="${x(i)}" cy="${y(S.val(id, i))}" r="4" style="fill:${col(id)};stroke:var(--bg)" stroke-width="2"/>`).join(''); });
  const end = id => { for (let i = n - 1; i >= 0; i--) if (S.val(id, i) != null) return S.val(id, i); return null; };
  const ends = S.ids.filter(id => end(id) != null).map(id => ({id, v: end(id), y: y(end(id))})).sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) ends[i].y = Math.max(ends[i].y, ends[i - 1].y + 16);
  ends.forEach(e => g += `<text x="${x(n - 1) + 10}" y="${e.y + 4}"><tspan style="fill:var(--ink)">${esc(narrow || C(e.id).name.length > 14 ? C(e.id).abbr : C(e.id).name)}</tspan>${narrow ? '' : ' ' + rate(e.v)}</text>`);
  g += idx.map(i => `<rect data-i="${i}" x="${x(i) - step / 2}" y="${m.t}" width="${step}" height="${H - m.t}" fill="transparent"${S.click ? ' style="cursor:pointer"' : ''}/>`).join('');
  g += `<line id="xh" y1="${m.t}" y2="${H - m.b}" style="stroke:var(--mute)" visibility="hidden"/>`;
  svg.innerHTML = g;
  let tip = box.querySelector('.tip'); if (!tip) { tip = document.createElement('div'); tip.className = 'tip'; tip.hidden = true; box.appendChild(tip); }
  svg.querySelectorAll('rect[data-i]').forEach(r => {
    const i = +r.dataset.i, show = () => {
      const xh = svg.querySelector('#xh'); xh.setAttribute('x1', x(i)); xh.setAttribute('x2', x(i)); xh.setAttribute('visibility', 'visible');
      tip.innerHTML = S.tip(i);
      tip.hidden = false; const tw = tip.offsetWidth; tip.style.left = (x(i) + 14 + tw > Wd ? x(i) - 14 - tw : x(i) + 14) + 'px'; tip.style.top = m.t + 'px'; };
    r.addEventListener('mouseenter', show); r.addEventListener('focus', show);
    r.addEventListener('mouseleave', () => { tip.hidden = true; svg.querySelector('#xh')?.setAttribute('visibility', 'hidden'); });
    if (S.click) r.addEventListener('click', () => S.click(i));
  });
}

// ---------- Overall: every position pooled (summary page only) ----------
const POSN = ['QB', 'RB', 'WR', 'TE'];
const andList = a => a.length < 3 ? a.join(' and ') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1];
const OVV = () => O.views[String(season)];
const OVF = () => OVV().formats[fmt][metric];
const span = V => V.seasons.length > 1 ? `${V.seasons[0]}–${V.seasons[V.seasons.length - 1]}` : String(V.seasons[0]);
const posted = r => Object.values(r.boards).reduce((a, b) => a + b, 0);
const possible = V => Object.values(V.possible).reduce((a, b) => a + b, 0);
const h2hText = h => `${num(h[0])}–${num(h[1])}${h[2] ? '–' + num(h[2]) : ''}`;
const h2hRate = h => h[0] + h[1] + h[2] ? (h[0] + h[2] / 2) / (h[0] + h[1] + h[2]) : 0;

function overallRace() {
  const F = OVF(), R = F.race, multi = ALLS();
  const when = i => (multi ? `${R.x[i][0]} week ` : 'Week ') + R.x[i][1];
  return {
    ids: F.rankers.map(r => r.id), n: R.x.length, weeks: R.x.map(p => p[1]), seasons: multi ? R.x.map(p => p[0]) : null, sel: -1,
    val: (id, i) => R.v[id]?.[i] ?? null, dot: (id, i) => !!R.had[id]?.[i], best: i => R.best[i], when,
    tip: i => { const rows = F.rankers.map(r => [r.id, R.v[r.id][i], R.wk[r.id][i]]).sort((a, b) => (b[1] ?? -1) - (a[1] ?? -1));
      return `<b>Through ${when(i).replace('Week', 'week')}</b><div class="th"><em>To date</em><em class="w">Wk ${R.x[i][1]}</em></div>` + rows.map(([id, v, wv]) =>
        `<div>${chip(id)}${esc(C(id).name)}${R.best[i].includes(id) ? ' ★' : ''}<em>${rate(v)}</em><em class="w">${rate(wv)}</em></div>`).join(''); },
    click: null,
  };
}

function overallVerdict() {
  const V = OVV(), F = OVF(), rs = F.rankers;
  if (!rs.length) return '';
  const L = rs[0], close = rs.filter(r => r.close), x = F.race.x;
  const when = ALLS() ? `across ${span(V)}` : LIVE() ? `through week ${x[x.length - 1][1]}` : `in ${season}`;
  let t = `${names([L.id])} ${ALLS() || LIVE() ? 'leads' : 'finished first'} ${when} with <b>${rate(L.score)}</b>`;
  t += close.length ? `, but it's too close to call: ${andList(close.map(r => `${esc(C(r.id).name)} (${rate(r.score)})`))} ${close.length > 1 ? 'are' : 'is'} within the margin of error.`
    : rs[1] ? `, clearly ahead of ${esc(C(rs[1].id).name)} (${rate(rs[1].score)}): the gap is bigger than the margin of error.` : '.';
  t += ` That pools every ${BAL() ? 'surprise' : 'breakout'} call at every position, so each call counts once. A coin flip gets 50%.`;
  // channels that skipped positions or many weeks are scored on what they posted; say so
  rs.forEach(r => { const skipped = POSN.filter(p => V.possible[p] && !r.boards[p]);
    if (skipped.length && !ALLS()) t += ` ${esc(C(r.id).name)} posted no ${andList(skipped.map(p => NOUN[p][0])).replace(' and ', ' or ')} rankings in ${season}.`;
    else if (posted(r) < possible(V) * .75) t += ` ${esc(C(r.id).name)} posted ${num(posted(r))} of the ${num(possible(V))} weekly boards.`; });
  return t;
}

function overallView() {
  const V = OVV(), F = OVF(), rs = F.rankers, tight = rs.some(r => r.close);
  $('#title').textContent = ALLS() ? `Who ranks best overall, ${span(V)}?` : `Who ${LIVE() ? 'ranks' : 'ranked'} best overall in ${season}?`;
  $('#verdict').innerHTML = overallVerdict();
  $('#chart-title').textContent = `${BAL() ? 'Overall score' : 'Overall breakout score'} after each week${ALLS() ? ', ' + span(V) : ''}`;
  $('#legend').innerHTML = rs.map(r => `<span>${chip(r.id)}${esc(C(r.id).name)}</span>`).join('');
  $('#scoreboard').innerHTML = rs.map((r, i) => `<div class="sb${i ? '' : ' lead'}"><span class="pos">${i + 1}</span>
    <span class="who">${chip(r.id)}<a href="${esc(C(r.id).channel_url)}">${esc(C(r.id).name)}</a>${r.close || (!i && tight) ? '<em class="tcc">too close to call</em>' : ''}</span>
    <span class="big">${rate(r.score)}</span>
    <span class="meta">±${(r.margin * 100).toFixed(1)} · ${num(r.calls[1])} calls<br>${h2hText(r.h2h)} head-to-head</span></div>`).join('');
  $('#season-title').textContent = `Overall standings, ${span(V)}`;
  $('#season-lede').textContent = `Every ${BAL() ? 'surprise' : 'breakout'} call at every position, pooled. ± is the margin of error. Head-to-head counts each week two channels both ranked a position as one game. Each position shows the channel's place there and its score.`;
  const cols = [
    ['Overall', r => r.score, r => rate(r.score)],
    ['±', r => r.margin, r => '±' + (r.margin * 100).toFixed(1), 'Margin of error, 95% confidence', true],
    ['Head-to-head', r => h2hRate(r.h2h), r => `${h2hText(r.h2h)} <small>${pct(h2hRate(r.h2h), 0)}</small>`, 'Wins–losses–ties: one game for each week two channels both ranked a position'],
    ...POSN.filter(p => V.possible[p]).map(p => [p, r => r.places[p] ? -r.places[p][0] : -99,
      r => r.places[p] ? `${ordn(r.places[p][0])} <small>${rate(r.places[p][1])}</small>` : '–', `Place among the channels that ranked ${NOUN[p][1]}`]),
    ['Boards posted', posted, r => `${num(posted(r))} of ${num(possible(V))}`, 'One board is one position in one week'],
  ];
  $('#standings').innerHTML = tableHTML(rs, cols);
}

// a ranker table; cols: [header, value to compare, cell HTML, header tooltip, true to never bold]; the best value is bold
function tableHTML(rows, cols) {
  const best = cols.map(c => c[4] ? null : Math.max(...rows.map(c[1])));
  return `<thead><tr><th>Ranker</th>${cols.map(c => `<th${c[3] ? ` title="${esc(c[3])}"` : ''}>${c[0]}</th>`).join('')}</tr></thead><tbody>${rows.map(r =>
    `<tr><td class="name" data-l="Ranker">${chip(r.id)} ${esc(C(r.id).name)}</td>${cols.map(([h, g, f], i) =>
      `<td data-l="${esc(h)}">${best[i] != null && g(r) === best[i] ? `<strong>${f(r)}</strong>` : `<span>${f(r)}</span>`}</td>`).join('')}</tr>`).join('')}</tbody>`;
}

// ---------- the week's stories: best call, worst miss, biggest surprise ----------
const HEADSHOT = id => `https://sleepercdn.com/content/nfl/players/thumb/${encodeURIComponent(id)}.jpg`;
const initials = n => n.replace(/\b(Jr|Sr|II|III|IV)\.?$/g, '').trim().split(/\s+/).map(w => w[0]).filter(Boolean).slice(0, 2).join('').toUpperCase();
const slot = f => Number.isInteger(f) ? `${pos}${f}` : `${pos}${Math.floor(f)} (tied)`;

function stories() {
  const wk = W(week), s = wk.scores[fmt], ids = IDS().filter(id => s[id]);
  const who = Object.fromEntries(wk.players.map(p => [p.n, p]));
  const [bestKey, worstKey] = BAL() ? ['best_call', 'worst_call'] : ['best_breakout_call', 'worst_breakout_call'];
  // the boldest call: the one furthest from the consensus (then the bigger surprise); rankers who made the same call share it
  const boldest = k => { let top = null;
    ids.forEach(id => { const c = s[id][k]; if (!c) return;
      if (!top || c.lean > top.c.lean || (c.lean === top.c.lean && c.gap > top.c.gap)) top = {c, ids: [id]};
      else if (c.player === top.c.player && c.lean === top.c.lean && c.rank === top.c.rank) top.ids.push(id); });
    return top; };
  const face = name => { const p = who[name];
    return `<span class="face" aria-hidden="true">${esc(initials(name))}${p?.id ? `<img src="${HEADSHOT(p.id)}" alt="" loading="lazy" onerror="this.remove()">` : ''}</span>`; };
  const head = (tag, name, pts) => `<p class="tag">${tag}</p><div class="pl">${face(name)}<div><b>${esc(name)}</b><small>${esc(who[name]?.t || '')}${who[name]?.t ? ' · ' : ''}${Number(pts).toFixed(1)} pts</small></div></div>`;
  const told = (x, ids) => { const up = (x.kind === 'breakout') === x.hit, their = ids.length > 1 ? 'their boards' : 'their board';
    const said = x.rank == null ? `${names(ids)} left ${esc(x.player)} off ${their}`
      : `${names(ids)} ranked ${esc(x.player)} ${pos}${x.rank}, ${up ? 'above' : 'below'} the consensus (${pos}${Math.round(x.consensus)})`;
    return `${said}. He finished ${slot(x.finish)}.`; };
  const out = [], seen = new Set();
  const best = boldest(bestKey), worst = boldest(worstKey);
  if (best) { seen.add(best.c.player); out.push(`<article class="story">${head('✓ Call of the week', best.c.player, best.c.points)}<p>${told(best.c, best.ids)}</p></article>`); }
  if (worst) { seen.add(worst.c.player); out.push(`<article class="story">${head('✗ Miss of the week', worst.c.player, worst.c.points)}<p>${told(worst.c, worst.ids)}</p></article>`); }
  // surprises come sorted biggest first; skip a player already told above when there's another
  const sp = wk.surprises[fmt].filter(x => BAL() || x.kind === 'breakout');
  const big = sp.find(x => !seen.has(x.player)) || sp[0];
  if (big) { const up = big.kind === 'breakout', right = ids.filter(id => big.right.includes(id));
    out.push(`<article class="story">${head(up ? '↑ Biggest breakout' : '↓ Biggest bust', big.player, big.points)}<p>The consensus had ${esc(big.player)} around ${pos}${Math.round(big.consensus)}. He finished ${slot(big.finish)}. `
      + (right.length ? `${names(right)} had him ${up ? 'higher' : 'lower'} than the consensus.` : `No board had him ${up ? 'higher' : 'lower'} than the consensus.`) + '</p></article>'); }
  $('#stories').innerHTML = out.join('');
  $('#stories').hidden = !out.length;
}

function summaryWeek() {
  stories();
  const wk = W(week), s = wk.scores[fmt], sp = wk.surprises[fmt];
  const order = Object.keys(s).sort((a, b) => (sc(s[b]) ?? -1) - (sc(s[a]) ?? -1) || s[b].pairwise_accuracy_shared - s[a].pairwise_accuracy_shared);
  $('#week-title').textContent = `Week ${week}: ${weekCounts(sp)}`;
  const sa = id => sc(s[id]) ?? -1;
  const place = id => { const above = order.filter(o => sa(o) > sa(id)).length, tied = order.filter(o => o !== id && sa(o) === sa(id)).length;
    return `${tied ? 'Tied ' : ''}${ordn(above + 1)} this week`; };
  $('#cards').innerHTML = order.map(id => { const r = s[id], src = wk.sources[id];
    const rw = a => `${a[0]} right, ${a[1]} wrong`;
    return `<article class="card"><div class="hd">${chip(id)}${esc(C(id).name)}<small>${place(id)}</small></div>
      <div class="big">${rate(sc(r))}<small>${BAL() ? 'balanced' : `${r.breakout_calls[0]} of ${r.breakout_calls[0] + r.breakout_calls[1]} breakouts`}</small></div>
      <dl class="facts"><dt>Breakouts</dt><dt>Busts</dt><dd>${rw(r.breakout_calls)}</dd><dd>${rw(r.bust_calls)}</dd>
      <dt>Accuracy gap</dt><dt>Pair accuracy</dt><dd>${r.accuracy_gap.toFixed(1)} pts</dd><dd>${pct(r.pairwise_accuracy_shared)}</dd>
      <dt>Top-12 hits</dt><dt>Players ranked</dt><dd>${r.top12_hits} of 12</dd><dd>${r.ranked}</dd>
      <dt class="full">Sat out</dt><dd class="full">${r.did_not_play.length ? esc(r.did_not_play.join(', ')) : 'None'}</dd></dl>
      <a class="vid" href="${esc(src.video_url)}">${esc(src.title)}</a></article>`; }).join('');
  $('#to-breakouts').textContent = `Week ${week} ${what()} →`;
  $('#to-players').textContent = `Every ranked ${N()[2]}, week ${week} →`;
}

// ---------- breakouts page ----------
function surprisesView() {
  const wk = W(week), s = wk.scores[fmt], ids = IDS(), sp = wk.surprises[fmt];
  const team = Object.fromEntries(wk.players.map(p => [p.n, p.t])), depth = wk.surprise_depth;
  const base = BAL() ? sp : sp.filter(x => x.kind === 'breakout');
  // how far a ranker sat from the consensus, using the same cut-off ranks the consensus was built from
  const off = (x, id) => { const r = x.ranks[id]; return (r == null || r > depth ? depth + 1 : r) - x.consensus; };
  const isBold = (x, id) => bold > 0 && Math.abs(off(x, id)) > bold;
  const shown = bold ? base.filter(x => ids.some(id => isBold(x, id))) : base;
  $('#bold').options[0].text = `All ${what()}`;
  $('#sp-title').textContent = `Week ${week}: ${weekCounts(sp)}`;
  const order = ids.slice().sort((a, b) => (sc(s[b]) ?? -1) - (sc(s[a]) ?? -1));
  $('#sp-tally').innerHTML = base.length ? order.map(id => { const r = s[id];
    return `<span>${chip(id)}<b>${esc(C(id).name)}</b> ${BAL() ? `${rate(r.balanced_accuracy)} <small>breakouts ${hm(r.breakout_calls)}, busts ${hm(r.bust_calls)}</small>`
      : `${r.breakout_calls[0]} of ${r.breakout_calls[0] + r.breakout_calls[1]} right`}</span>`; }).join('') : '';
  $('#sp-lede').textContent = !base.length ? `No ${what()} this week.`
    : !shown.length ? 'No bold calls this week.'
    : bold ? `Showing ${shown.length} of ${base.length}.` : '';
  $('#sp-lede').hidden = !$('#sp-lede').textContent;
  const cell = (x, id) => { const r = x.ranks[id], ok = x.right.includes(id), no = x.wrong.includes(id), b = isBold(x, id), d = off(x, id);
    const tip = b ? ` title="${Math.abs(d).toFixed(1)} spots ${d < 0 ? 'higher' : 'lower'} than the consensus"` : '';
    return `<td class="${ok ? 'ok' : no ? 'no' : 'push'}${b ? ' bold' : ''}"${tip} data-l="${esc(C(id).name)}"><span>${r ?? '–'}<small>${ok ? '✓' : no ? '✗' : 'push'}</small></span></td>`; };
  $('#surprises').innerHTML = shown.length ? `<thead><tr><th class="name">Player</th><th>Surprise</th><th>Consensus</th><th>Finish</th><th>Pts</th>${ids.map(id => `<th title="${esc(C(id).name)}">${chip(id)} ${esc(C(id).abbr)}</th>`).join('')}</tr></thead><tbody>${shown.map(x =>
    `<tr><td class="name" data-l="Player"><span>${esc(x.player)}<small>${esc(team[x.player] || '')}</small></span></td><td data-l="Surprise">${x.kind === 'breakout' ? 'Breakout' : 'Bust'}</td><td data-l="Consensus">${x.consensus}</td><td data-l="Finish">${fin(x.finish)}</td><td data-l="Pts">${Number(x.points).toFixed(1)}</td>${ids.map(id => cell(x, id)).join('')}</tr>`).join('')}</tbody>` : '';
}

// ---------- every-player page ----------
function playersView() {
  const wk = W(week), i = fi(), ids = IDS();
  $('#week-title').textContent = `Week ${week}: ${plural(wk.players.length, `ranked ${N()[2]}`, `ranked ${N()[1]}`)}`;
  const tint = (rank, f) => { if (f == null) return ''; const d = f - rank, a = Math.max(0, Math.min(Math.abs(d), 30) - 4) / 26 * 45;
    return a ? `background:color-mix(in srgb,var(${d > 0 ? '--hi' : '--lo'}) ${a.toFixed(0)}%,var(--bg))` : ''; };
  const rows = wk.players.filter(p => !poolOnly || p.s).slice().sort((a, b) => (a.fin == null) - (b.fin == null) || (a.fin && b.fin ? a.fin[i] - b.fin[i] : 0));
  $('#players').innerHTML = `<thead><tr><th>Finish</th><th class="name">Player</th><th>Pts</th>${P.line_cols.map(h => `<th class="hide-s">${esc(h)}</th>`).join('')}${ids.map(id => `<th title="${esc(C(id).name)}">${chip(id)} ${esc(C(id).abbr)}</th>`).join('')}</tr></thead><tbody>${rows.map(p =>
    `<tr class="${p.fin ? '' : 'dnp'}${p.s ? ' pool' : ''}"><td>${p.fin ? fin(p.fin[i]) : 'Out'}</td><td class="name">${esc(p.n)}<small>${esc(p.t || '')}</small></td>
    <td>${p.pts ? p.pts[i].toFixed(1) : '–'}</td>${P.line_cols.map((_, k) => `<td class="hide-s">${p.line ? esc(p.line[k]) : ''}</td>`).join('')}
    ${ids.map(id => { const r = p.r[id]; return r ? `<td class="rk" style="${tint(r[0], p.fin && p.fin[i])}">${r[0]}<small>${esc(r[1])}</small></td>` : '<td style="color:var(--mute)">–</td>'; }).join('')}</tr>`).join('')}</tbody>`;
}

// ---------- wiring ----------
function weekViews() {
  chips();
  if (PAGE === 'summary') { summaryWeek(); drawChart(); }
  else if (PAGE === 'breakouts') surprisesView();
  else if (PAGE === 'players') playersView();
}

function all() {
  header();
  if (PAGE === 'summary') {
    $('#weeks').hidden = OV(); $('#season-lede').hidden = !OV();
    if (OV()) { overallView(); drawChart(); return; }
    hero(); standings();
  }
  weekViews();
}

// save = false keeps the stored choice, e.g. Overall, when a page that lacks it falls back to a position
function setPos(p, save = true) {
  pos = p; if (save) store('rc-pos', pos);
  if (OV()) return;
  P = D.positions[pos];
  if (!week || !W(week)) setWeek(P.weeks[P.weeks.length - 1].week);
}

function setWeek(w) { week = w; try { sessionStorage.setItem('rc-week', w); } catch (e) {} }

// #rb-week-5 opens a position and week; returns whether the hash named one
function fromHash() {
  const m = location.hash.match(/^#(?:([a-z]+)-)?week-(\d+)$/i); if (!m) return false;
  const p = (m[1] || pos).toUpperCase(); if (!D.positions[p]) return false;
  if (ALLS()) { season = SEASONS[0]; history.replaceState(null, '', location.pathname + location.hash); }  // a week lives in one season
  if (p !== pos) setPos(p);
  if (W(+m[2])) setWeek(+m[2]);
  return true;
}

function route() {
  if (!D || !fromHash()) return;
  all();
  if (PAGE === 'summary') $('#weeks').scrollIntoView();
}

document.querySelectorAll('.seg button[data-s]').forEach(b => b.addEventListener('click', () => {
  const s = b.dataset.s === 'all' ? 'all' : +b.dataset.s; if (!D || s === season) return;
  season = s; history.replaceState(null, '', location.pathname + seasonQ() + location.hash);
  load().then(all).catch(e => { const n = $('#season-note'); n.textContent = `Could not load the ${s} scores (${e.message}).`; n.hidden = false; });
}));
document.querySelectorAll('.seg button[data-f]').forEach(b => b.addEventListener('click', () => { fmt = b.dataset.f; store('rc-fmt', fmt); if (D) all(); }));
document.querySelectorAll('.seg button[data-m]').forEach(b => b.addEventListener('click', () => { metric = b.dataset.m; store('rc-score', metric); if (D) all(); }));
document.querySelectorAll('.seg button[data-p]').forEach(b => b.addEventListener('click', () => {
  const p = b.dataset.p; if (!D || (p !== 'ALL' && !D.positions[p])) return;
  // positions have no all-seasons view; the newest season is already loaded behind it
  if (p !== 'ALL' && ALLS()) { season = SEASONS[0]; history.replaceState(null, '', location.pathname + location.hash); }
  setPos(p);
  if (/week-\d+$/.test(location.hash)) history.replaceState(null, '', OV() ? location.pathname + location.search : '#' + hashFor(week)); all(); }));
$('#chips').addEventListener('click', e => { const b = e.target.closest('button[data-w]'); if (b) location.hash = hashFor(b.dataset.w); });
$('#pool-only')?.addEventListener('change', e => { poolOnly = e.target.checked; if (D) playersView(); });
if ($('#bold')) {
  $('#bold').value = String(bold);
  $('#bold').addEventListener('change', e => { bold = +e.target.value; store('rc-bold', bold); if (D) surprisesView(); });
}
// the scoring notes are folded; the "How it's scored" link opens them
const openMethod = () => { if (location.hash === '#method') $('#method details')?.setAttribute('open', ''); };
openMethod();
window.addEventListener('hashchange', () => { openMethod(); route(); });
if ($('#chart')) new ResizeObserver(() => drawChart()).observe($('#chart'));

// load the selected season's scores; keeps the position and week when that season has them
// (all seasons reads the newest season's file for the page furniture, and the overall file for the numbers)
function load() {
  const want = ALLS() ? SEASONS[0] : season;
  const get = f => fetch(f, {cache: 'no-cache'}).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); });
  return Promise.all([D && D.season === want ? D : get(`data-${want}.json`), PAGE === 'summary' && !O ? get('data-overall.json') : O]).then(([d, o]) => {
    D = d; O = o; if (!D.formats.includes(fmt)) fmt = 'ppr';
    document.querySelectorAll('.seg button[data-p]').forEach(b => { b.hidden = b.dataset.p !== 'ALL' && !D.positions[b.dataset.p]; });
    if (pos === 'ALL' && PAGE === 'summary') setPos('ALL');
    else setPos(D.positions[pos] ? pos : Object.keys(D.positions)[0], pos !== 'ALL');
  });
}

load().then(() => {
  const hashed = fromHash();
  $('#status')?.remove();
  all();
  if (hashed && PAGE === 'summary') $('#weeks').scrollIntoView();
}).catch(e => { const s = $('#status'); if (s) s.textContent = `Could not load the scores (${e.message}).`; });
}
