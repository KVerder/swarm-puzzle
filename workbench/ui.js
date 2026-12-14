'use strict';
const el = id => document.getElementById(id);
const keys = [
  'agents', 'graph', 'density', 'randomness', 'fit_noise', 'fracture', 'seed',
  'decision_seconds', 'puzzle_seed', 'communication', 'search_assistance', 'shard_count', 'iterations'
];
const form = el('controls');
function config() {
  const data = Object.fromEntries(keys.map(id => [id,
    ['graph', 'communication', 'search_assistance'].includes(id) ? el(id).value : Number(el(id).value)
  ]));
  data.simulated_seconds = el('simulated_seconds').value === '' ? null : Number(el('simulated_seconds').value);
  if (el('puzzle_seed').value === '') data.puzzle_seed = null;
  if (data.puzzle_seed !== null || data.shard_count !== 30 || data.iterations !== 1) data.fracture = 1;
  data.strategy_memory = data.iterations > 1 && el('strategy_memory').checked;
  return data;
}
let graph, version = 0, poll, running = false;
const dialog = el('viewer');
function showFilm(name, url) {
  el('filmTitle').textContent = name;
  el('video').src = url;
  dialog.showModal();
}
dialog.addEventListener('close', () => {
  el('video').pause();
  el('video').removeAttribute('src');
  el('video').load();
});
async function api(url, data) {
  const response = await fetch(
      url,
      data ? {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(data)
      } :
             {});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || response.statusText);
  return result;
}
async function films() {
  const items = await api('/api/films');
  el('films').replaceChildren();
  for (const item of items) {
    const b = document.createElement('button');
    b.className = 'film';
    b.append(item.name);
    const arrow = document.createElement('span');
    arrow.textContent = '▶';
    arrow.setAttribute('aria-hidden', 'true');
    b.append(arrow);
    b.onclick = () => showFilm(item.name, item.url);
    el('films').append(b);
  }
}
function draw() {
  if (!graph) return;
  const cv = el('network'), ctx = cv.getContext('2d');
  const w = cv.clientWidth, h = cv.clientHeight,
        dpr = Math.min(2, window.devicePixelRatio || 1);
  cv.width = Math.round(w * dpr);
  cv.height = Math.round(h * dpr);
  ctx.scale(dpr, dpr);
  const style = getComputedStyle(document.documentElement);
  const col = k => style.getPropertyValue('--' + k).trim();
  const cx = w / 2, cy = h / 2, R = Math.min(w * .39, h * .40),
        n = graph.config.agents;
  const xy = Array.from(
      {length: n},
      (_, i) =>
          [cx + Math.sin(i * 2 * Math.PI / n) * R,
           cy - Math.cos(i * 2 * Math.PI / n) * R]);
  const path = (points, color, lw = 1) => {
    ctx.beginPath();
    points.forEach(([x, y], i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
    ctx.strokeStyle = color;
    ctx.lineWidth = lw;
    ctx.stroke();
  };
  ctx.globalAlpha = .36;
  ctx.setLineDash([2, 5]);
  ctx.beginPath();
  ctx.arc(cx, cy, R, 0, Math.PI * 2);
  ctx.strokeStyle = col('field');
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.globalAlpha = graph.edges.length > 100 ? .13 : .62;
  graph.edges.forEach(([i, j]) => path([xy[i], xy[j]], col('field'), 1));
  ctx.globalAlpha = 1;
  // Revolved vase profile rendered in the reference site's engraved line style.
  const profile = [
    [0, .28], [.05, .34], [.16, .4], [.34, .51], [.48, .49], [.62, .39],
    [.75, .23], [.84, .17], [.94, .18], [1, .26]
  ];
  const vh = R * .94, vw = vh * .7;
  const point = (t, r, a) =>
      [cx + vw * r * Math.cos(a),
       cy + vh * (.5 - t) + vw * r * Math.sin(a) * .22];
  const silhouette = [
    ...profile.map(([t, r]) => point(t, r, Math.PI)),
    ...profile.slice().reverse().map(([t, r]) => point(t, r, 0))
  ];
  ctx.beginPath();
  silhouette.forEach(([x, y], i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
  ctx.closePath();
  ctx.fillStyle = col('paper');
  ctx.fill();
  ctx.strokeStyle = col('field');
  ctx.stroke();
  for (let k = 0; k <= 8; k++)
    path(
        profile.map(([t, r]) => point(t, r, k * Math.PI / 8)), col('field'),
        .75);
  for (const [t, r] of profile) {
    ctx.beginPath();
    ctx.ellipse(
        cx, cy + vh * (.5 - t), vw * r, vw * r * .22, 0, 0,
        t === 1 ? 2 * Math.PI : Math.PI);
    ctx.strokeStyle = col('field');
    ctx.lineWidth = t === 1 ? 1.7 : .75;
    ctx.stroke();
  }
  const size = n > 35 ? 2.8 : 4.5;
  xy.forEach(([x, y], i) => {
    ctx.beginPath();
    ctx.arc(x, y, size, 0, Math.PI * 2);
    ctx.fillStyle = col('point');
    ctx.fill();
    if (n <= 24) {
      ctx.fillStyle = col('field');
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.font = '12px Georgia';
      ctx.fillText(String(i), cx + (x - cx) * 1.12, cy + (y - cy) * 1.12);
    }
  });
  cv.setAttribute(
      'aria-label',
      n + ' agents with ' + graph.edges.length +
          ' connections. Realized density ' + graph.density.toFixed(3));
}
async function preview() {
  const counter = ++version, c = config(),
        adjustable =
            ['random_edges', 'watts_strogatz', 'barabasi_albert'].includes(
                c.graph) &&
      c.agents > 1;
  el('fracture').disabled = c.puzzle_seed !== null || c.shard_count !== 30 || c.iterations !== 1;
  el('strategy_memory').disabled = c.iterations <= 1;
  el('density').disabled = !adjustable;
  el("communication").disabled = c.agents === 1;
  el("search_assistance").disabled = c.agents === 1;
  el('randomness').disabled = c.graph !== 'watts_strogatz' || c.agents < 3;
  for (const id of ['density', 'randomness', 'fit_noise'])
    el(id + 'Value').textContent = el(id).disabled ?
        'Fixed' :
        (id === 'fit_noise' ? '±' : '') + Number(el(id).value).toFixed(2);
  if (!form.checkValidity()) {
    graph = null;
    el('launch').disabled = true;
    return;
  }
  try {
    const data = await api('/api/preview', c);
    if (version !== counter) return;
    graph = data;
    const notes = [];
    if (adjustable && Math.abs(c.density - data.density) > 0.005)
      notes.push('Target ' + Number(c.density).toFixed(2) + ' gives density ' +
                 data.density.toFixed(3) + '. Compare networks by realized edge count.');
    if (data.components > 1)
      notes.push('Disconnected network. Messages cannot cross components.');
    el('graph-note').textContent = notes.join(' ');
    el('graph-note').hidden = !notes.length;
    el('family').textContent = el('graph').selectedOptions[0].text;
    for (const [id, value] of Object.entries({
           'v-agents': c.agents,
           'v-edges': data.edges.length,
           'v-density': data.density.toFixed(3),
           'v-components': data.components
         }))
      el(id).textContent = value;
    el('launch').disabled = running;
    draw();
  } catch (err) {
    el('status').textContent = err.message;
    el('launch').disabled = true;
  }
}
function status(s) {
  const wasRunning = running;
  running = s.status === 'running';
  el('launch').disabled = running || !form.checkValidity();
  el('status').textContent = s.message || '';
  el('latest').hidden = !s.video;
  if (s.video) {
    el('latest').href = s.video;
    el('latest').onclick = e => {
      e.preventDefault();
      showFilm('Final game replay', s.video);
    };
  }
  clearTimeout(poll);
  poll = setTimeout(
        () => api('/api/status')
                  .then(status)
                  .catch(e => el('status').textContent = e.message),
        2500);
  if (s.status === 'complete' && wasRunning)
    films().catch(e => el('status').textContent = e.message);
}
for (let i = 1; i <= 10; i++) {
  const o = new Option('Fracture ' + i, i, false, i === 10);
  el('fracture').add(o);
}
form.addEventListener('input', preview);
form.onsubmit = async e => {
  e.preventDefault();
  el('launch').disabled = true;
  try {
    status(await api('/api/run', config()));
  } catch (err) {
    el('status').textContent = err.message;
    el('launch').disabled = false;
  }
};
el('download').onclick = () => {
  if (!form.reportValidity()) return;
  const url = URL.createObjectURL(new Blob(
      [JSON.stringify(config(), null, 2) + '\n'], {type: 'application/json'}));
  const a = document.createElement('a');
  a.href = url;
  a.download = 'swarm-experiment.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
document.documentElement.dataset.theme =
    localStorage.getItem('swarm-theme') || 'light';
el('theme').onclick = () => {
  const t =
      document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = t;
  localStorage.setItem('swarm-theme', t);
  draw();
};
new ResizeObserver(draw).observe(el('network'));
preview();
films().catch(e => el('status').textContent = e.message);
api('/api/status')
    .then(status)
    .catch(e => el('status').textContent = e.message);
