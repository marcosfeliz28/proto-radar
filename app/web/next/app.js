'use strict';
const radarApi = document.documentElement.dataset.radarApi === 'true';
const $ = (id) => document.getElementById(id);
const fixture = (name) => fetch(`../fixtures/${name}`, { cache: 'no-store' }).then((r) => {
  if (!r.ok) throw new Error(`No se pudo cargar ${name}`);
  return r.json();
});
const text = (node, value) => { node.textContent = value == null ? 'N/D' : String(value); };
const escNumber = (value, digits = 2, minimumFractionDigits = 0) =>
  value == null || !Number.isFinite(Number(value)) ? 'N/D' :
    Number(value).toLocaleString('es-ES', { minimumFractionDigits, maximumFractionDigits: digits });
const withUnit = (value, unit, digits, minimumDigits = 0) => {
  const number = escNumber(value, digits, minimumDigits);
  return number === 'N/D' ? number : number + unit;
};
const pct = (value) => withUnit(value, '%', 1);
const costPct = (value) => withUnit(value, ' %', 2, 2);
const rFmt = (value) => withUnit(value, ' R', 4);
const localizedDiagnostic = (message) => message.replace(/\b(\d+)\.(\d+)\b/g, '$1,$2');
const dateFmt = (value) => value == null ? 'N/D' : new Date(value).toLocaleString('es-ES', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' }) + ' UTC';
const categories = {
  en_curso: ['En curso', 'running'], recuperando: ['Recuperando datos', 'recovering'],
  vencido_pendiente: ['Vencido con datos pendientes', 'overdue'], completado: ['Completado', 'complete'],
  no_verificable: ['No verificable', 'unknown'], excluido_solape: ['Excluido por solape', 'excluded'],
};
const categoryLabels = Object.fromEntries(Object.entries(categories).map(([key, value]) => [key, value[0]]));
const coverageLabels = {
  api_pause: 'Proveedor en pausa',
  retry_backoff: 'En espera del próximo reintento',
  provider_data_error: 'Error en los datos del proveedor',
  initial_trades_not_fetched: 'Operaciones iniciales pendientes de descarga',
  initial_pagination_incomplete: 'Paginación inicial incompleta',
  initial_interval_mismatch: 'El intervalo inicial no coincide',
  initial_window_not_closed: 'La ventana inicial sigue abierta',
  initial_window_unavailable: 'Ventana inicial no disponible',
  initial_terminal_proof_missing: 'Falta evidencia del fin de la paginación inicial',
  initial_trades_invalid: 'Operaciones iniciales inválidas',
  initial_trade_id_gap: 'Salto en la secuencia de operaciones iniciales',
  initial_trade_time_regression: 'Operaciones iniciales fuera de orden cronológico',
  trade_history_unavailable: 'Historial de operaciones no disponible',
  trade_page_ceiling: 'Límite de páginas de operaciones alcanzado',
  horizon_unknown_after_progress: 'Horizonte desconocido con seguimiento previo',
  progress_after_frozen_horizon: 'Seguimiento posterior al horizonte fijado',
  horizon_before_initial_close: 'El horizonte termina antes del cierre inicial',
  invalid_candle: 'Vela inválida',
  closed_candles_not_fetched: 'Velas cerradas pendientes de descarga',
  expiry_close_not_fetched: 'Cierre al vencimiento pendiente de descarga',
  short_page: 'Última página de operaciones',
  empty_page: 'Sin más operaciones',
  past_end: 'Fin del intervalo alcanzado',
  outcome_decided: 'Resultado determinado',
  entry_partial: 'Cobertura inicial parcial',
  observing: 'En observación', pending_candles: 'Velas pendientes',
  pending_initial: 'Fuente inicial pendiente', complete: 'Completa',
  unverifiable: 'No verificable', candles_unavailable: 'Velas no disponibles',
  request_budget: 'Límite de solicitudes', recovery_deadline: 'Plazo de recuperación vencido',
  initial_source_limit: 'Límite de la fuente inicial',
  initial_page_ceiling: 'Límite de páginas iniciales',
  invalid: 'Registro inválido', legacy_unverified: 'Historial no verificable', gap: 'Hueco de datos',
};
const coverageLabel = (code) => {
  if (code == null) return 'Sin información de cobertura';
  return Object.hasOwn(coverageLabels, code) ? coverageLabels[code] : 'Motivo no catalogado';
};
const policies = [['tp1', 'TP1'], ['tp2', 'TP2'], ['tp3', 'TP3']];
let state = null;
let episodes = null;
let results = null;
let activeStateFile = 'state.json';
let resultFile = 'results.json';
let routeBeforeDetail = '#radar';
let stateClock = null;
let previousRows = [];
let detailHistory = { symbol: '', rows: [] };
let loadedCategory = '';
let lastRefresh = null;
let connectionLost = false;
let refreshInFlight = false;
let refreshQueued = false;
const episodePageSize = 20;
let episodeLimit = episodePageSize;

function element(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value !== undefined) text(node, value);
  return node;
}
function routeParts(hash = location.hash) {
  const path = (hash || '#radar').slice(1);
  // Keep Spanish bookmarks unchanged while accepting the historic detail syntax.
  return path.startsWith('/detalle/') ? ['detail', path.slice('/detalle/'.length)] : path.split('/');
}
function isDetailRoute() { return routeParts()[0] === 'detail'; }
function setRoute(hash) {
  const [requestedRoute] = routeParts(hash);
  const route = ['radar', 'detail', 'tracking', 'results'].includes(requestedRoute) ? requestedRoute : 'radar';
  if (route !== requestedRoute) history.replaceState(null, '', '#radar');
  document.querySelectorAll('.view').forEach((view) => { view.hidden = view.id !== `view-${route}`; });
  document.querySelectorAll('[data-route]').forEach((link) => {
    const active = link.dataset.route === route;
    link.classList.toggle('active', active);
    if (active) link.setAttribute('aria-current', 'page'); else link.removeAttribute('aria-current');
  });
  if (route === 'detail') renderDetail(detailSymbol());
  if (route === 'tracking') renderEpisodes();
  if (route === 'results') renderResults();
  if (route === 'radar') renderRadar();
  window.scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
}
function detailSymbol() {
  try { return decodeURIComponent(routeParts()[1] || ''); }
  catch { return ''; }
}
function marketNow() {
  if (!radarApi) return Number(state?.server_now_ms);
  return stateClock ? stateClock.epoch + performance.now() - stateClock.mono : NaN;
}
function apiPaused() {
  return Boolean(state?.api_paused) || (state?.status || '').toLowerCase().includes('pausa') ||
    Number(state?.pause_until) * 1000 > marketNow() - Number(state?.clock_offset_ms || 0);
}
function scannerOffline() {
  return state?.status === 'Sin conexión';
}
function radarRows() {
  return radarApi && scannerOffline() && !state.rows?.length ? previousRows : state?.rows || [];
}
function setMode(mode) {
  const label = { simulated: 'Datos simulados', fixture: 'Demostración con datos de ejemplo' }[mode];
  $('mode-ribbon').hidden = !label;
  text($('mode-ribbon'), label || '');
  text($('header-mode'), mode ? 'Solo lectura' : 'Cargando');
}
function renderConnection() {
  const box = $('connection-message');
  box.className = 'operational-message';
  box.hidden = lastRefresh !== null && !connectionLost;
  if (!connectionLost) return;
  box.classList.add('message-error');
  text(box, lastRefresh == null
    ? 'Sin conexión con el radar. Aún no hay datos recibidos.'
    : 'Sin conexión con el radar. Últimos datos conservados: ' + ago(performance.now() - lastRefresh) + '.');
}
function setOperationalMessage() {
  const box = $('operational-message');
  box.hidden = false;
  box.className = 'operational-message';
  if (scannerOffline()) {
    box.classList.add('message-error');
    text(box, 'Sin conexión con el proveedor. ' + (radarRows().length
      ? 'Se conservan las últimas observaciones.' : state.api_error || 'Sin observaciones recibidas.'));
  } else if (apiPaused()) {
    box.classList.add('message-pause');
    text(box, ('Pausa del proveedor. Copia desactivada. ' + (state.last_error || '')).trim());
  } else if (connectionLost) {
    box.hidden = true;
  } else if (state.status === 'Iniciando') {
    text(box, 'Primera carga: esperando el análisis inicial.');
  } else if (activeStateFile === 'state-antiguo.json' ||
      (radarRows().length && radarRows().every(rowIsStale))) {
    box.classList.add('message-stale');
    text(box, 'Datos antiguos. Copia desactivada.');
  } else if (!radarRows().length) {
    box.classList.add('message-empty');
    text(box, 'Sin señales en el último análisis.');
  } else {
    box.hidden = true;
  }
}
function statusName(row) {
  return ({ 'CONFIRMACION TECNICA': 'Confirmación técnica', VIGILANCIA: 'Vigilancia', BLOQUEADA: 'Bloqueada' })[row.status] || row.status || 'Estado desconocido';
}
function rowIsStale(row) {
  const age = marketNow() - Number(row.observed);
  return connectionLost || scannerOffline() || activeStateFile === 'state-antiguo.json' ||
    !row.observed || !Number.isFinite(age) || age < -10000 ||
    age > Math.max(180000, 3 * Number(state?.interval || 60) * 1000);
}
function canCopy(row) {
  return (state?.rows || []).includes(row) && row.status === 'CONFIRMACION TECNICA' &&
    row.data_complete === true && row.actionable === true && !rowIsStale(row) && !apiPaused() &&
    ['Conectado', 'Parcial'].includes(state.status) && row.targets?.length === 3 &&
    [row.live, row.stop, ...row.targets].every(Number.isFinite);
}
function setupButton(row, className) {
  const available = canCopy(row);
  const button = element('button', className, available ? 'Copiar setup hipotético' : 'Setup no disponible');
  button.type = 'button';
  button.disabled = !available;
  button.addEventListener('click', async () => {
    if (!canCopy(row)) { toast('El setup ya no está vigente.'); return; }
    const values = 'entrada ' + escNumber(row.live, 8) + ' · stop ' + escNumber(row.stop, 8) +
      ' · TP ' + row.targets.map((target) => escNumber(target, 8)).join(' / ');
    try {
      await navigator.clipboard.writeText(row.symbol + ' · setup hipotético · ' + values);
      toast('Setup hipotético copiado.');
    } catch { toast('El portapapeles no está disponible en este navegador.'); }
  });
  return button;
}
function renderRadar() {
  if (!state) return;
  setOperationalMessage();
  const sources = { live: 'Binance', simulated: 'Binance simulado', fixture: 'Datos de ejemplo' };
  text($('source-label'), sources[state.data_mode] || 'N/D');
  text($('updated-label'), state.updated == null ? 'Hora no disponible' : `Actualizado ${dateFmt(Number(state.updated) * 1000)}`);
  const search = $('symbol-search').value.trim().toUpperCase();
  const status = $('status-filter').value;
  const source = radarRows();
  const rows = source.filter((row) => row.symbol.toUpperCase().includes(search) && (!status || row.status === status));
  $('radar-list').replaceChildren(...rows.map(renderRadarCard));
  $('radar-list').hidden = !rows.length;
  $('radar-empty').hidden = Boolean(rows.length);
  text($('radar-count'), `${rows.length} de ${source.length} observaciones`);
  if (!rows.length) {
    text($('empty-title'), source.length ? 'No hay resultados con estos filtros' : 'Sin señales');
    text($('empty-copy'), source.length ? 'Prueba con otro símbolo o limpia el filtro.' : 'No hay observaciones disponibles para este análisis.');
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
  const price = element('div', 'price-line'); price.append(element('span', 'big-price', escNumber(row.live, 8)), element('span', 'age-tag', stale ? 'Dato antiguo' : `Obs. ${ago(marketNow() - Number(row.observed))}`)); article.append(price);
  const grid = element('div', 'signal-metrics');
  for (const [label, value] of [['Cambio 24 h', pct(row.day)], ['Vol. relativo', row.rvol == null ? 'N/D' : `${escNumber(row.rvol, 2)}×`], ['Funding', pct(row.funding)], ['Riesgo al stop', pct(row.riskpct)]]) {
    const cell = element('div', 'metric-cell'); cell.append(element('span', 'metric-label', label), element('strong', '', value)); grid.append(cell);
  }
  article.append(grid);
  const reasons = element('div', 'reason-list');
  for (const reason of row.reasons || []) reasons.append(element('span', 'reason-chip', localizedDiagnostic(reason)));
  for (const warning of row.warnings || []) reasons.append(element('span', 'reason-chip warning-chip', localizedDiagnostic(warning)));
  for (const block of row.blocks || []) reasons.append(element('span', 'reason-chip block-chip', `Bloqueo: ${localizedDiagnostic(block)}`));
  if (reasons.childElementCount) article.append(reasons);
  const foot = element('div', 'radar-card-foot');
  foot.append(element('span', 'score-chip', `Score ${escNumber(row.score, 0)}/100 · reglas, no probabilidad`));
  const detail = element('button', 'text-button', 'Ver detalle →'); detail.type = 'button'; detail.addEventListener('click', () => { routeBeforeDetail = location.hash || '#radar'; location.hash = `detail/${encodeURIComponent(row.symbol)}`; }); foot.append(detail); article.append(foot);
  if (canCopy(row)) {
    article.append(setupButton(row, 'secondary-button copy-button'));
  } else {
    article.append(element('span', 'copy-disabled', stale ? 'Copia desactivada · dato antiguo'
      : apiPaused() ? 'Copia desactivada · pausa API' : row.status === 'BLOQUEADA' ? 'Setup bloqueado' : 'Copia no disponible'));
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
  const rows = radarRows();
  const records = detailHistory.symbol === symbol ? detailHistory.rows : [];
  const row = symbol ? rows.find((item) => item.symbol === symbol) || records[0] : rows[0];
  const host = $('detail-content');
  if (!row) { host.replaceChildren(element('div', 'empty-state', 'No hay una observación disponible.')); return; }
  const stale = rowIsStale(row) || !rows.includes(row);
  host.replaceChildren();
  const header = element('div', 'detail-heading');
  const heading = document.createElement('div'); heading.append(element('p', 'eyebrow', 'DETALLE DE OBSERVACIÓN'), Object.assign(element('h1', '', row.symbol), { id: 'detail-title' }), element('p', 'page-intro', `Estado ${statusName(row)} · observado ${dateFmt(row.observed)}`));
  header.append(heading, element('span', `status-badge ${row.status === 'BLOQUEADA' ? 'blocked' : row.status === 'VIGILANCIA' ? 'watch' : 'confirmed'}`, statusName(row))); host.append(header);
  if (scannerOffline()) host.append(element('p', 'operational-message message-error', 'Sin conexión con el proveedor.'));
  if (apiPaused()) host.append(element('p', 'operational-message message-pause', 'Pausa del proveedor. Copia desactivada.'));
  if (stale) host.append(element('p', 'operational-message message-stale', 'Dato antiguo. Copia desactivada.'));
  const chartCard = element('article', 'detail-panel card-surface');
  chartCard.append(element('h2', '', 'Movimiento observado'), element('p', 'muted', 'Serie de cierres de 4 h; no es un gráfico de velas.'));
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.setAttribute('viewBox', '0 0 600 180'); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', `Serie de cierres de 4 h para ${row.symbol}`); svg.classList.add('detail-chart');
  const series = (row.series || []).filter(Number.isFinite);
  const min = Math.min(...series), max = Math.max(...series), points = series.map((v, i) => `${20 + i * 560 / Math.max(1, series.length - 1)},${155 - (v - min) / (max - min || 1) * 130}`).join(' ');
  const line = document.createElementNS(svg.namespaceURI, 'polyline'); line.setAttribute('points', points); line.setAttribute('fill', 'none'); line.setAttribute('stroke', '#56d4bd'); line.setAttribute('stroke-width', '4'); line.setAttribute('stroke-linecap', 'round'); line.setAttribute('stroke-linejoin', 'round'); svg.append(line); chartCard.append(series.length > 1 ? svg : element('p', 'muted', 'Serie no disponible.'));
  const levels = element('div', 'level-grid');
  [['Entrada', row.live], ['Stop', row.stop], ...((row.targets || []).map((v, i) => [`TP${i + 1}`, v]))].forEach(([name, val]) => { const cell = element('div', 'level-cell'); cell.append(element('span', 'metric-label', name), element('strong', '', escNumber(val, 8))); levels.append(cell); });
  chartCard.append(levels); host.append(chartCard);
  const reasonPanel = element('article', 'detail-panel card-surface'); reasonPanel.append(element('h2', '', 'Por qué aparece'));
  for (const [title, values, style] of [['Motivos', row.reasons, ''], ['Advertencias', row.warnings, 'warning-chip'], ['Bloqueos', row.blocks, 'block-chip']]) {
    const group = element('div', 'detail-reasons'); group.append(element('h3', '', title));
    const list = element('ul', 'reason-bullets');
    for (const value of values || []) list.append(element('li', style, localizedDiagnostic(value)));
    if (!values?.length) list.append(element('li', 'muted', 'Ninguno registrado.'));
    group.append(list); reasonPanel.append(group);
  }
  reasonPanel.append(element('p', 'filter-note', `Filtro de señal: TP${row.rr_target ?? 'N/D'} ≥ ${rFmt(row.min_net_rr)} · costes estimados ${costPct(row.cost_pct)} · score ${escNumber(row.score, 0)}/100, no probabilidad.`));
  host.append(reasonPanel);
  host.append(setupButton(row, 'secondary-button detail-copy'));
  if (radarApi && records.length) {
    const panel = element('article', 'detail-panel card-surface');
    const list = element('ul', 'reason-bullets');
    for (const record of records) {
      list.append(element('li', '', dateFmt(record.observed) + ' · ' + statusName(record)));
    }
    panel.append(element('h2', '', 'Historial reciente'), list);
    host.append(panel);
  }
}
function renderEpisodes() {
  const category = $('category-filter').value;
  const items = radarApi ? (loadedCategory === category ? episodes?.episodes || [] : [])
    : (episodes?.episodes || []).filter((item) => !category || item.category === category);
  const counts = results?.coverage || {};
  $('tracking-summary').replaceChildren(...['en_curso', 'recuperando', 'vencido_pendiente', 'completado', 'no_verificable', 'excluido_solape'].map((key) => {
    const card = element('div', `summary-count ${categories[key][1]}`); card.append(element('strong', '', escNumber(counts[key], 0)), element('span', '', categoryLabels[key])); return card;
  }));
  $('episode-list').replaceChildren(...items.map(renderEpisode));
  $('episode-list').hidden = !items.length;
  $('episode-empty').hidden = !episodes || Boolean(items.length) || (radarApi && loadedCategory !== category);
  $('more-episodes').hidden = !radarApi || loadedCategory !== category || !episodes ||
    items.length >= episodes.total;
  $('more-episodes').disabled = refreshInFlight;
}
function renderEpisode(item) {
  const [label, style] = categories[item.category] || ['Estado desconocido', 'unknown'];
  const card = element('article', `episode-card ${style === 'unknown' ? 'unverified' : ''}`);
  const head = element('div', 'episode-head'); const idBox = element('div'); idBox.append(element('h3', '', item.symbol), element('span', 'muted', `Abierto ${dateFmt(item.opened_ms)}`)); head.append(idBox, element('span', `category-badge ${style}`, label)); card.append(head);
  const values = element('div', 'episode-facts');
  [['Entrada', escNumber(item.entry, 8)], ['Stop', escNumber(item.stop, 8)], ['Horizonte', `${withUnit(item.track_hours, ' h', 4)}`], ['Cubierto hasta', dateFmt(item.coverage?.through_ms)]].forEach(([name, value]) => { const cell = element('div', 'fact'); cell.append(element('span', 'metric-label', name), element('strong', '', value)); values.append(cell); }); card.append(values);
  const coverageText = `Cobertura: ${coverageLabel(item.coverage?.reason || item.coverage?.status)}${item.coverage?.attempts ? ` · ${item.coverage.attempts} intentos` : ''}`;
  card.append(element('p', 'coverage-detail', coverageText));
  if (item.category === 'no_verificable') {
    const cause = item.terminal_cause ? coverageLabel(item.terminal_cause) : 'Causa no disponible';
    card.append(element('p', 'terminal-cause', `Causa terminal: ${cause}`));
    const partial = item.partial_observation || {};
    const observations = element('div', 'partial-grid');
    for (const [name, value] of [['MFE observado', partial.mfe_r], ['MAE observado', partial.mae_r], ['TP alcanzado', partial.tp_hit]]) {
      const f = element('div', 'fact'); f.append(element('span', 'metric-label', name), element('strong', '', name === 'TP alcanzado' ? escNumber(value, 0) : rFmt(value))); observations.append(f);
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
  text($('cause-line'), 'No verificables por causa: ' + Object.entries(causes).map(([cause, count]) =>
    coverageLabel(cause) + ' ' + escNumber(count, 0)).join(' · '));
  const config = $('config-groups');
  config.hidden = cohort.mixed_config !== true;
  const groups = element('ul', 'reason-bullets');
  for (const group of cohort.config_groups || []) {
    groups.append(element('li', '', (group.strategy_version ?? 'N/D') +
      ' · objetivo TP' + escNumber(group.rr_target, 0) + ' · coste ' + costPct(group.cost_pct) +
      ' · horizonte ' + (group.track_hours == null ? 'N/D' : group.track_hours + ' h') +
      ' · episodios ' + escNumber(group.episodes, 0)));
  }
  config.replaceChildren(element('h3', '', 'Configuraciones de la cohorte'), groups);
  text($('filter-values'), `TP${results.filter?.rr_target ?? 'N/D'} · beneficio/riesgo neto mínimo ${rFmt(results.filter?.min_net_rr)}`);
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
async function loadFixtureRadar(file) {
  activeStateFile = file;
  try { state = await fixture(file); }
  catch {
    state = { data_mode: 'fixture', status: 'Sin conexión', rows: [], api_error: 'No se pudieron leer los fixtures locales.' };
  }
  renderRadar();
  if (isDetailRoute()) renderDetail(detailSymbol());
}

async function api(path) {
  const response = await fetch('/api/' + path, { cache: 'no-store', signal: AbortSignal.timeout(10000) });
  if (!response.ok) throw new Error(path);
  return { body: await response.json(), marketTime: Number(response.headers.get('X-Radar-Market-Time-Ms')) };
}
async function episodePage(category, offset, limit) {
  const query = new URLSearchParams({ offset, limit });
  if (category) query.set('category', category);
  return (await api('episodes?' + query)).body;
}
async function loadEpisodes(category, limit) {
  const rows = [];
  let page;
  do {
    page = await episodePage(category, rows.length, Math.min(episodePageSize, limit - rows.length));
    if (!page.episodes.length) break;
    rows.push(...page.episodes);
  } while (rows.length < Math.min(page.total, limit));
  return { ...page, episodes: rows };
}
async function loadMoreEpisodes() {
  if (refreshInFlight || connectionLost || !episodes || loadedCategory !== $('category-filter').value) return;
  refreshInFlight = true;
  $('more-episodes').disabled = true;
  const category = loadedCategory;
  try {
    const page = await episodePage(category, episodes.episodes.length, episodePageSize);
    if (category === $('category-filter').value) {
      const known = new Set(episodes.episodes.map((row) => row.id));
      const appended = page.episodes.filter((row) => !known.has(row.id));
      episodes = { ...page, episodes: [...episodes.episodes, ...appended] };
      episodeLimit = Math.max(episodeLimit, episodes.episodes.length);
      if (appended.length !== page.episodes.length) refreshQueued = true;
    }
  } catch {
    connectionLost = true;
  } finally {
    finishRefresh();
  }
}
function currentDetailSymbol() {
  if (!isDetailRoute()) return '';
  return detailSymbol() || radarRows()[0]?.symbol || '';
}
async function refreshLive() {
  if (refreshInFlight) { refreshQueued = true; return; }
  refreshInFlight = true;
  $('more-episodes').disabled = true;
  const category = $('category-filter').value;
  const symbol = currentDetailSymbol();
  const historyPath = 'history?' + new URLSearchParams(symbol ? { symbol, limit: 5 } : { limit: 1 });
  const stateRequest = api('state').then((answer) => ({ ...answer, receivedAt: performance.now() }));
  const [nextState, nextEpisodes, nextResults, nextHistory] = await Promise.allSettled([
    stateRequest, loadEpisodes(category, episodeLimit), api('results'), api(historyPath),
  ]);
  connectionLost = [nextState, nextEpisodes, nextResults, nextHistory].some((answer) => answer.status === 'rejected');
  // Mantener la última actualización completa mientras falte una respuesta.
  if (!connectionLost) {
    state = nextState.value.body;
    stateClock = { epoch: nextState.value.marketTime, mono: nextState.value.receivedAt };
    if (!scannerOffline()) previousRows = state.rows || [];
    results = nextResults.value.body;
    if (category === $('category-filter').value) {
      episodes = nextEpisodes.value;
      loadedCategory = category;
    }
    if (symbol === currentDetailSymbol()) detailHistory = { symbol, rows: nextHistory.value.body };
    lastRefresh = performance.now();
    setMode(state.data_mode);
  }
  finishRefresh();
}
function finishRefresh() {
  refreshInFlight = false;
  renderConnection();
  const scroll = window.scrollY;
  renderRadar();
  renderEpisodes();
  renderResults();
  if (isDetailRoute()) renderDetail(detailSymbol());
  window.scrollTo({ top: scroll, behavior: 'instant' });
  if (refreshQueued) {
    refreshQueued = false;
    void refreshLive();
  }
}
function toast(message) { const node = $('toast'); text(node, message); node.hidden = false; clearTimeout(toast.timer); toast.timer = setTimeout(() => { node.hidden = true; }, 2600); }
function wire() {
  window.addEventListener('hashchange', () => {
    setRoute(location.hash);
    if (radarApi && isDetailRoute()) void refreshLive();
  });
  document.querySelectorAll('[data-route]').forEach((link) => link.addEventListener('click', () => { if (location.hash === link.getAttribute('href')) setRoute(location.hash); }));
  document.querySelectorAll('[data-back]').forEach((button) => button.addEventListener('click', () => { location.hash = routeBeforeDetail; }));
  $('symbol-search').addEventListener('input', renderRadar); $('status-filter').addEventListener('change', renderRadar);
  $('clear-search').addEventListener('click', () => { $('symbol-search').value = ''; $('status-filter').value = ''; renderRadar(); $('symbol-search').focus(); });
  $('category-filter').addEventListener('change', () => {
    renderEpisodes();
    if (radarApi) { episodeLimit = episodePageSize; void refreshLive(); }
  });
  $('more-episodes').addEventListener('click', loadMoreEpisodes);
  $('scenario-button').addEventListener('click', () => { const panel = $('scenario-panel'); panel.hidden = !panel.hidden; $('scenario-button').setAttribute('aria-expanded', String(!panel.hidden)); });
  $('scenario-select').addEventListener('change', (event) => loadFixtureRadar(event.target.value));
  $('no-sample-toggle').addEventListener('click', async () => {
    const file = resultFile === 'results.json' ? 'results-sin-muestra.json' : 'results.json';
    try { results = await fixture(file); resultFile = file; renderResults(); }
    catch { toast('No se pudieron leer los resultados de ejemplo.'); }
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && isDetailRoute()) location.hash = routeBeforeDetail;
  });
}
async function start() {
  wire();
  setRoute(location.hash || '#radar');
  if (radarApi) {
    await refreshLive();
    setInterval(() => {
      if (!refreshInFlight) void refreshLive();
    }, 5000);
    return;
  }
  setMode('fixture');
  $('scenario-button').hidden = false;
  $('no-sample-toggle').hidden = false;
  const answers = await Promise.allSettled([fixture('episodes.json'), fixture('results.json'), loadFixtureRadar(activeStateFile)]);
  if (answers[0].status === 'fulfilled') episodes = answers[0].value;
  if (answers[1].status === 'fulfilled') results = answers[1].value;
  lastRefresh = performance.now();
  connectionLost = answers.some((answer) => answer.status === 'rejected');
  renderConnection();
  renderEpisodes();
  renderResults();
}
void start();
