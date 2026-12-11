'use strict';
/* PROTO RADAR demo: la única fuente de datos son los JSON locales de fixtures/. */
const $ = (id) => document.getElementById(id);
const fixture = (name) => fetch(`../fixtures/${name}`, { cache: 'no-store' }).then((r) => {
  if (!r.ok) throw new Error(`No se pudo cargar ${name}`);
  return r.json();
});
const text = (node, value) => { node.textContent = value == null ? 'N/D' : String(value); };
const escNumber = (value, digits = 2) => value === null || value === undefined || !Number.isFinite(Number(value))
  ? 'N/D' : Number(value).toLocaleString('es-ES', { maximumFractionDigits: digits });
const pct = (value) => value == null || !Number.isFinite(Number(value)) ? 'N/D' : `${escNumber(value, 1)}%`;
const rFmt = (value) => value == null || !Number.isFinite(Number(value)) ? 'N/D' : `${Number(value).toFixed(4).replace(/0+$/, '').replace(/\.$/, '')} R`;
const dateFmt = (value) => value == null ? 'N/D' : new Date(value).toLocaleString('es-ES', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' }) + ' UTC';
const categories = {
  en_curso: ['En curso', 'running'], recuperando: ['Recuperando datos', 'recovering'],
  vencido_pendiente: ['Vencido con datos pendientes', 'overdue'], completado: ['Completado', 'complete'],
  no_verificable: ['No verificable', 'unknown'], excluido_solape: ['Excluido por solape', 'excluded'],
};
const categoryLabels = Object.fromEntries(Object.entries(categories).map(([key, value]) => [key, value[0]]));
const coverageLabels = {
  observing: 'En observación', pending_candles: 'Velas pendientes',
  pending_initial: 'Fuente inicial pendiente', complete: 'Completa',
  unverifiable: 'No verificable', candles_unavailable: 'Velas no disponibles',
  request_budget: 'Límite de solicitudes', recovery_deadline: 'Plazo de recuperación vencido',
  initial_source_limit: 'Límite de la fuente inicial',
  initial_page_ceiling: 'Límite de páginas iniciales',
};
const coverageLabel = (code) => coverageLabels[code] || 'Motivo no catalogado';
const policies = [['tp1', 'TP1'], ['tp2', 'TP2'], ['tp3', 'TP3']];
let state = null;
let episodes = null;
let results = null;
let activeStateFile = 'state.json';
let resultFile = 'results.json';
let routeBeforeDetail = '#radar';

function element(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value !== undefined) text(node, value);
  return node;
}
function setRoute(hash) {
  const requestedRoute = (hash || '#radar').replace(/^#/, '').split('/')[0];
  const route = ['radar', 'detail', 'tracking', 'results'].includes(requestedRoute) ? requestedRoute : 'radar';
  if (route !== requestedRoute) history.replaceState(null, '', '#radar');
  document.querySelectorAll('.view').forEach((view) => { view.hidden = view.id !== `view-${route}`; });
  document.querySelectorAll('[data-route]').forEach((link) => {
    const active = link.dataset.route === route;
    link.classList.toggle('active', active);
    if (active) link.setAttribute('aria-current', 'page'); else link.removeAttribute('aria-current');
  });
  if (route === 'detail') renderDetail(decodeURIComponent((hash || '').split('/')[1] || ''));
  if (route === 'tracking') renderEpisodes();
  if (route === 'results') renderResults();
  if (route === 'radar') renderRadar();
  window.scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
}
function setOperationalMessage() {
  const box = $('operational-message');
  const status = state.status || '';
  box.hidden = false;
  box.className = 'operational-message';
  if (activeStateFile === 'state-sin-conexion.json' || status === 'Sin conexión') {
    box.classList.add('message-error');
    text(box, state.api_error || 'Sin conexión con el servicio. Se muestran los datos conservados en este fixture.');
  } else if (state.api_paused || status.includes('pausa')) {
    box.classList.add('message-pause');
    text(box, `Pausa del proveedor. Las observaciones previas permanecen visibles; no se pueden copiar setups. ${state.last_error || ''}`.trim());
  } else if (activeStateFile === 'state-antiguo.json') {
    box.classList.add('message-stale');
    text(box, 'Datos antiguos: consulta permitida, pero no representan una observación vigente.');
  } else if (!state.rows?.length) {
    box.classList.add('message-empty');
    text(box, 'Sin señales en este escenario. No hay observaciones que mostrar.');
  } else {
    box.hidden = true;
  }
}
function statusName(row) {
  return ({ 'CONFIRMACION TECNICA': 'Confirmación técnica', VIGILANCIA: 'Vigilancia', BLOQUEADA: 'Bloqueada' })[row.status] || row.status || 'Estado desconocido';
}
function rowIsStale(row) {
  return activeStateFile === 'state-antiguo.json' || Number(state.server_now_ms) - Number(row.observed || 0) > Math.max(180000, 3 * Number(state.interval || 60) * 1000);
}
function renderRadar() {
  if (!state) return;
  setOperationalMessage();
  text($('source-label'), state.status === 'Sin conexión' ? 'Fixture conservado' : 'Fixture · Binance simulado');
  text($('updated-label'), state.updated == null ? 'Hora no disponible' : `Actualizado ${dateFmt(Number(state.updated) * 1000)}`);
  const search = $('symbol-search').value.trim().toUpperCase();
  const status = $('status-filter').value;
  const rows = (state.rows || []).filter((row) => row.symbol.toUpperCase().includes(search) && (!status || row.status === status));
  $('radar-list').replaceChildren(...rows.map(renderRadarCard));
  $('radar-list').hidden = !rows.length;
  $('radar-empty').hidden = Boolean(rows.length);
  text($('radar-count'), `${rows.length} de ${(state.rows || []).length} observaciones`);
  if (!rows.length) {
    text($('empty-title'), (state.rows || []).length ? 'No hay resultados con estos filtros' : 'Sin señales');
    text($('empty-copy'), (state.rows || []).length ? 'Prueba con otro símbolo o limpia el filtro.' : 'En este escenario no hay señales confirmadas, vigiladas ni bloqueadas.');
  }
}
function renderRadarCard(row) {
  const stale = rowIsStale(row);
  const article = element('article', `radar-card ${row.status === 'BLOQUEADA' ? 'is-blocked' : row.status === 'VIGILANCIA' ? 'is-watch' : 'is-confirmed'}`);
  const top = element('div', 'radar-card-top');
  const title = document.createElement('button'); title.type = 'button'; title.className = 'symbol-button'; text(title, row.symbol);
  title.addEventListener('click', () => { routeBeforeDetail = location.hash || '#radar'; location.hash = `detail/${encodeURIComponent(row.symbol)}`; });
  top.append(title);
  const badge = element('span', `status-badge ${row.status === 'BLOQUEADA' ? 'blocked' : row.status === 'VIGILANCIA' ? 'watch' : 'confirmed'}`, statusName(row));
  top.append(badge); article.append(top);
  const price = element('div', 'price-line'); price.append(element('span', 'big-price', escNumber(row.live, 8)), element('span', 'age-tag', stale ? 'Dato antiguo' : `Obs. ${ago(Number(state.server_now_ms) - Number(row.observed || 0))}`)); article.append(price);
  const grid = element('div', 'signal-metrics');
  for (const [label, value] of [['Cambio 24 h', pct(row.day)], ['Vol. relativo', row.rvol == null ? 'N/D' : `${escNumber(row.rvol, 2)}×`], ['Funding', pct(row.funding)], ['Riesgo al stop', pct(row.riskpct)]]) {
    const cell = element('div', 'metric-cell'); cell.append(element('span', 'metric-label', label), element('strong', '', value)); grid.append(cell);
  }
  article.append(grid);
  const reasons = element('div', 'reason-list');
  for (const reason of row.reasons || []) reasons.append(element('span', 'reason-chip', reason));
  for (const warning of row.warnings || []) reasons.append(element('span', 'reason-chip warning-chip', warning));
  for (const block of row.blocks || []) reasons.append(element('span', 'reason-chip block-chip', `Bloqueo: ${block}`));
  if (reasons.childElementCount) article.append(reasons);
  const foot = element('div', 'radar-card-foot');
  foot.append(element('span', 'score-chip', `Score ${escNumber(row.score, 0)}/100 · reglas, no probabilidad`));
  const detail = element('button', 'text-button', 'Ver detalle →'); detail.type = 'button'; detail.addEventListener('click', () => { routeBeforeDetail = location.hash || '#radar'; location.hash = `detail/${encodeURIComponent(row.symbol)}`; }); foot.append(detail); article.append(foot);
  if (row.status !== 'BLOQUEADA' && !stale && row.data_complete === true && row.actionable === true && !state.api_paused) {
    const copy = element('button', 'secondary-button copy-button', 'Copiar setup hipotético'); copy.type = 'button';
    copy.addEventListener('click', async () => {
      const value = `${row.symbol} · setup hipotético · entrada ${escNumber(row.live, 8)} · stop ${escNumber(row.stop, 8)} · TP ${row.targets.map((x) => escNumber(x, 8)).join(' / ')} · demostración`;
      try { await navigator.clipboard.writeText(value); toast('Texto de demostración copiado.'); }
      catch { toast('El portapapeles no está disponible en este navegador.'); }
    }); article.append(copy);
  } else {
    const disabled = element('span', 'copy-disabled', stale ? 'Copia desactivada · dato antiguo' : state.api_paused ? 'Copia desactivada · pausa API' : row.status === 'BLOQUEADA' ? 'Setup bloqueado' : 'Copia no disponible');
    article.append(disabled);
  }
  return article;
}
function ago(ms) {
  if (!Number.isFinite(ms)) return 'N/D';
  const seconds = Math.max(0, Math.round(ms / 1000));
  if (seconds < 90) return `hace ${seconds} s`;
  if (seconds < 5400) return `hace ${Math.round(seconds / 60)} min`;
  return `hace ${Math.round(seconds / 3600)} h`;
}
function renderDetail(symbol) {
  const row = (state?.rows || []).find((item) => item.symbol === symbol) || state?.rows?.[0];
  const host = $('detail-content');
  if (!row) { host.replaceChildren(element('div', 'empty-state', 'No hay una observación disponible en este escenario.')); return; }
  const stale = rowIsStale(row);
  host.replaceChildren();
  const header = element('div', 'detail-heading');
  const heading = document.createElement('div'); heading.append(element('p', 'eyebrow', 'DETALLE DE OBSERVACIÓN'), element('h1', '', row.symbol), element('p', 'page-intro', `Estado ${statusName(row)} · observado ${dateFmt(row.observed)}`));
  header.append(heading, element('span', `status-badge ${row.status === 'BLOQUEADA' ? 'blocked' : row.status === 'VIGILANCIA' ? 'watch' : 'confirmed'}`, statusName(row))); host.append(header);
  if (stale || !row.actionable) host.append(element('div', `operational-message ${stale ? 'message-stale' : 'message-pause'}`, stale ? 'Registro antiguo o fuera de vigencia. No habilita copiar un setup actual.' : 'Esta fila no habilita acciones de señal vigente.'));
  const chartCard = element('article', 'detail-panel card-surface');
  chartCard.append(element('h2', '', 'Movimiento observado'), element('p', 'muted', 'Serie ilustrativa de cierres de 4 h; no es un gráfico de velas.'));
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.setAttribute('viewBox', '0 0 600 180'); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', `Serie ilustrativa de cierres de 4 h para ${row.symbol}`); svg.classList.add('detail-chart');
  const series = row.series || [];
  const min = Math.min(...series), max = Math.max(...series), points = series.map((v, i) => `${20 + i * 560 / Math.max(1, series.length - 1)},${155 - (v - min) / (max - min || 1) * 130}`).join(' ');
  const line = document.createElementNS(svg.namespaceURI, 'polyline'); line.setAttribute('points', points); line.setAttribute('fill', 'none'); line.setAttribute('stroke', '#56d4bd'); line.setAttribute('stroke-width', '4'); line.setAttribute('stroke-linecap', 'round'); line.setAttribute('stroke-linejoin', 'round'); svg.append(line); chartCard.append(svg);
  const levels = element('div', 'level-grid');
  [['Entrada', row.live], ['Stop', row.stop], ...((row.targets || []).map((v, i) => [`TP${i + 1}`, v]))].forEach(([name, val]) => { const cell = element('div', 'level-cell'); cell.append(element('span', 'metric-label', name), element('strong', '', escNumber(val, 8))); levels.append(cell); });
  chartCard.append(levels); host.append(chartCard);
  const reasonPanel = element('article', 'detail-panel card-surface'); reasonPanel.append(element('h2', '', 'Por qué aparece'));
  for (const [title, values, style] of [['Motivos', row.reasons, ''], ['Advertencias', row.warnings, 'warning-chip'], ['Bloqueos', row.blocks, 'block-chip']]) {
    const group = element('div', 'detail-reasons'); group.append(element('h3', '', title));
    const list = element('ul', 'reason-bullets');
    for (const value of values || []) list.append(element('li', style, value));
    if (!values?.length) list.append(element('li', 'muted', 'Ninguno registrado en este fixture.'));
    group.append(list); reasonPanel.append(group);
  }
  reasonPanel.append(element('p', 'filter-note', `Filtro de señal: TP${row.rr_target ?? 'N/D'} ≥ ${row.min_net_rr ?? 'N/D'} R · costes estimados ${pct(row.cost_pct)} · score ${escNumber(row.score, 0)}/100, no probabilidad.`));
  host.append(reasonPanel);
  const action = element('button', 'secondary-button detail-copy', row.status !== 'BLOQUEADA' && !stale && row.actionable && !state.api_paused ? 'Copiar setup hipotético' : 'Setup no disponible');
  action.type = 'button'; action.disabled = row.status === 'BLOQUEADA' || stale || !row.actionable || state.api_paused;
  action.addEventListener('click', async () => { try { await navigator.clipboard.writeText(`${row.symbol} · setup hipotético · ${escNumber(row.live, 8)} · demo`); toast('Texto de demostración copiado.'); } catch { toast('Portapapeles no disponible.'); } }); host.append(action);
}
function renderEpisodes() {
  if (!episodes) return;
  const items = (episodes.episodes || []).filter((item) => !$('category-filter').value || item.category === $('category-filter').value);
  const counts = results.coverage;
  $('tracking-summary').replaceChildren(...['en_curso', 'recuperando', 'vencido_pendiente', 'completado', 'no_verificable', 'excluido_solape'].map((key) => {
    const card = element('div', `summary-count ${categories[key][1]}`); card.append(element('strong', '', escNumber(counts[key], 0)), element('span', '', categoryLabels[key])); return card;
  }));
  $('episode-list').replaceChildren(...items.map(renderEpisode)); $('episode-list').hidden = !items.length; $('episode-empty').hidden = Boolean(items.length);
}
function renderEpisode(item) {
  const [label, style] = categories[item.category] || ['Estado desconocido', 'unknown'];
  const card = element('article', `episode-card ${style === 'unknown' ? 'unverified' : ''}`);
  const head = element('div', 'episode-head'); const idBox = element('div'); idBox.append(element('h3', '', item.symbol), element('span', 'muted', `Abierto ${dateFmt(item.opened_ms)}`)); head.append(idBox, element('span', `category-badge ${style}`, label)); card.append(head);
  const values = element('div', 'episode-facts');
  [['Entrada', escNumber(item.entry, 8)], ['Stop', escNumber(item.stop, 8)], ['Horizonte', `${item.track_hours ?? 'N/D'} h`], ['Cubierto hasta', dateFmt(item.coverage?.through_ms)]].forEach(([name, value]) => { const cell = element('div', 'fact'); cell.append(element('span', 'metric-label', name), element('strong', '', value)); values.append(cell); }); card.append(values);
  const coverageText = `Cobertura: ${coverageLabel(item.coverage?.reason || item.coverage?.status)}${item.coverage?.attempts ? ` · ${item.coverage.attempts} intentos` : ''}`;
  card.append(element('p', 'coverage-detail', coverageText));
  if (item.category === 'no_verificable') {
    const cause = item.terminal_cause ? coverageLabel(item.terminal_cause) : 'Causa no disponible';
    card.append(element('p', 'terminal-cause', `Causa terminal: ${cause}`));
    const partial = item.partial_observation || {};
    const observations = element('div', 'partial-grid');
    for (const [name, value] of [['MFE observado', partial.mfe_r], ['MAE observado', partial.mae_r], ['TP alcanzado', partial.tp_hit]]) {
      const f = element('div', 'fact'); f.append(element('span', 'metric-label', name), element('strong', '', rFmt(value))); observations.append(f);
    }
    card.append(observations, element('p', 'nd-note', 'Resultado no verificable · métricas principales N/D. La observación parcial es solo informativa.'));
  } else if (item.category === 'completado') {
    card.append(element('p', 'result-detail', `Resultado principal: ${item.result || 'N/D'} · ${rFmt(item.policies?.tp1?.net_r)} netos · ${item.ambiguous ? 'toque intravela ambiguo' : 'sin ambigüedad'}`));
  } else if (item.ambiguous) card.append(element('p', 'warning-text', 'Hay una vela con toque intravela ambiguo; no se conoce el orden exacto.'));
  return card;
}
function renderResults() {
  if (!results) return;
  const c = results.coverage;
  const cohort = results.cohort;
  $('cohort-strip').replaceChildren(...[
    ['Periodo de cohorte', cohort.since_ms == null && cohort.until_ms == null ? 'Todo el historial retenido' : `${dateFmt(cohort.since_ms)} — ${dateFmt(cohort.until_ms)}`],
    ['Base', 'Episodios por fecha de apertura'], ['Retención', `${cohort.retention_days ?? 'N/D'} días`], ['Antiguo retenido', dateFmt(cohort.oldest_opened_ms)],
  ].map(([label, value]) => { const cell = element('div', 'cohort-item'); cell.append(element('span', 'metric-label', label), element('strong', '', value)); return cell; }));
  const reconciled = c.reconciled === true;
  const badge = $('reconcile-badge'); badge.className = `reconcile-badge ${reconciled ? 'ok' : 'bad'}`; text(badge, reconciled ? 'Cobertura reconciliada' : 'Error: recuentos no coinciden');
  const order = ['en_curso', 'recuperando', 'vencido_pendiente', 'completado', 'no_verificable', 'excluido_solape'];
  $('coverage-grid').replaceChildren(...[...order.map((key) => [key, c[key]]), ['episodes', c.episodes]].map(([key, value]) => {
    const title = key === 'episodes' ? 'Total de episodios' : categoryLabels[key];
    const cls = key === 'episodes' ? 'total' : categories[key][1]; const box = element('div', `coverage-count ${cls}`); box.append(element('strong', '', escNumber(value, 0)), element('span', '', title)); return box;
  }));
  const causes = c.no_verificable_by_cause || {};
  text($('cause-line'), `No verificables por causa: plazo de recuperación ${escNumber(causes.recovery_deadline, 0)} · fuente inicial ${escNumber(causes.initial_source_limit, 0)} · límite de páginas ${escNumber(causes.initial_page_ceiling, 0)} · otros ${escNumber((causes.invalid || 0) + (causes.legacy_unverified || 0) + (causes.gap || 0), 0)}.`);
  text($('filter-values'), `TP${results.filter?.rr_target ?? 'N/D'} · beneficio/riesgo neto mínimo ${escNumber(results.filter?.min_net_rr, 4)} R`);
  $('policy-grid').replaceChildren(...policies.map(([key, label]) => renderPolicy(label, results.policies?.[key])));
  const notes = results.notes || []; text($('sample-note'), notes.join(' '));
  $('no-sample-toggle').textContent = resultFile === 'results.json' ? 'Ver estado sin muestra' : 'Volver a la muestra ficticia';
}
function renderPolicy(label, policy) {
  const card = element('article', 'policy-card'); card.append(element('span', 'policy-label', label));
  const sample = Number(policy?.sample || 0);
  card.append(element('strong', 'policy-sample', sample ? `${sample} episodio${sample === 1 ? '' : 's'}` : 'Sin muestra'));
  const stats = element('dl', 'policy-stats');
  for (const [name, value, formatted] of [
    ['Objetivo', policy?.target, escNumber(policy?.target, 0)], ['Stop', policy?.stop, escNumber(policy?.stop, 0)],
    ['Vencidos', policy?.expired, escNumber(policy?.expired, 0)], ['Tasa objetivo', policy?.target_rate, pct(policy?.target_rate)],
    ['Expectativa', policy?.expectancy_r, rFmt(policy?.expectancy_r)], ['Factor beneficio/pérdida', policy?.profit_factor, escNumber(policy?.profit_factor, 2)],
  ]) { const row = document.createElement('div'); row.append(element('dt', '', name), element('dd', '', sample ? formatted : 'N/D')); stats.append(row); }
  card.append(stats); return card;
}
async function loadRadar(file = activeStateFile) {
  activeStateFile = file;
  try { state = await fixture(file); $('header-mode').textContent = state.status === 'Sin conexión' ? 'Sin conexión · datos locales' : state.api_paused ? 'Pausa del proveedor' : 'Modo demostración'; }
  catch (error) { state = { data_mode: 'fixture', status: 'Sin conexión', rows: [], api_error: 'No se pudieron leer los fixtures locales.' }; text($('header-mode'), 'Fixture no disponible'); }
  renderRadar();
  if (location.hash.startsWith('#detail/')) renderDetail(decodeURIComponent(location.hash.split('/')[1] || ''));
}
function toast(message) { const node = $('toast'); text(node, message); node.hidden = false; clearTimeout(toast.timer); toast.timer = setTimeout(() => { node.hidden = true; }, 2600); }
function wire() {
  window.addEventListener('hashchange', () => setRoute(location.hash));
  document.querySelectorAll('[data-route]').forEach((link) => link.addEventListener('click', () => { if (location.hash === link.getAttribute('href')) setRoute(location.hash); }));
  document.querySelectorAll('[data-back]').forEach((button) => button.addEventListener('click', () => { location.hash = routeBeforeDetail; }));
  $('symbol-search').addEventListener('input', renderRadar); $('status-filter').addEventListener('change', renderRadar);
  $('clear-search').addEventListener('click', () => { $('symbol-search').value = ''; $('status-filter').value = ''; renderRadar(); $('symbol-search').focus(); });
  $('category-filter').addEventListener('change', renderEpisodes);
  $('scenario-button').addEventListener('click', () => { const panel = $('scenario-panel'); panel.hidden = !panel.hidden; $('scenario-button').setAttribute('aria-expanded', String(!panel.hidden)); });
  $('scenario-select').addEventListener('change', (event) => loadRadar(event.target.value));
  $('no-sample-toggle').addEventListener('click', async () => { resultFile = resultFile === 'results.json' ? 'results-sin-muestra.json' : 'results.json'; results = await fixture(resultFile); renderResults(); });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && location.hash.startsWith('#detail/')) { location.hash = routeBeforeDetail; }
  });
}
async function start() {
  wire();
  [episodes, results, state] = await Promise.all([fixture('episodes.json'), fixture('results.json'), fixture('state.json')]);
  renderEpisodes(); renderResults(); setRoute(location.hash || '#radar');
}
start().catch(() => {
  $('header-mode').textContent = 'Fixture no disponible';
  $('operational-message').hidden = false; $('operational-message').classList.add('message-error');
  text($('operational-message'), 'No se pudieron cargar los archivos locales de demostración.');
});
