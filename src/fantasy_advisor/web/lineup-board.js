/* Cancha reutilizable: plantilla, próxima jornada y ficha de rival.
 * No sustituye al estado de app.js: solo genera HTML con las mismas clases y
 * atributos data-* que ya usan los eventos de arrastre y apertura de ficha. */
(function (global) {
  'use strict';

  const defaults = {
    esc: (value) => String(value ?? '').replace(/[&<>"']/g, ch => (
      { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch])),
    money: (value) => value == null ? 'n/d' : `${value} €`,
    number: (value) => String(value ?? 'n/d'),
    average: (value) => String(value ?? 'n/d'),
    portrait: () => '',
    initials: (name) => String(name || '').slice(0, 2).toUpperCase(),
    positionClass: () => '',
    posCode: {},
  };
  let helpers = { ...defaults };

  function configure(next) {
    helpers = { ...defaults, ...(next || {}) };
    return helpers;
  }

  const esc = (value) => helpers.esc(value);
  const money = (value) => helpers.money(value);

  function portrait(player, cls = '') {
    return helpers.portrait(player?.image, player?.name, cls, player?.clubImage)
      + `<span class="portrait-fallback${cls === 'chip-fallback' ? ' chip-fallback' : ''}">${esc(helpers.initials(player?.name))}</span>`;
  }

  function moneyNumber(value) {
    return money(value).replace(' €', '');
  }

  /* Ficha de un jugador dentro de la cancha de la plantilla. Mantiene
   * data-index / data-position / data-player-id para no romper el arrastre. */
  function slot({ index, position, player, metric = '', captain = false, emptyLabel = position }) {
    if (!player) {
      return `<div class="pitch-slot empty" data-index="${index}" data-position="${esc(position)}"><span class="player-chip">+</span><span class="pitch-name">${esc(emptyLabel)}</span></div>`;
    }
    return `<div class="pitch-slot filled" data-index="${index}" data-position="${esc(position)}" data-player-id="${esc(player.id)}" data-master-id="${esc(player.masterId)}" role="button" tabindex="0" aria-label="Abrir ficha de ${esc(player.name)}" title="${esc(player.name)} · arrastra para mover" draggable="true"><div class="player-chip">${portrait(player, 'chip-fallback')}</div>${captain ? '<span class="captain-star selected" title="Capitán" aria-label="Capitán">★</span>' : ''}<span class="pitch-name">${esc(player.name)}</span><span class="pitch-price" aria-label="Valor ${esc(money(player.value))}">${esc(moneyNumber(player.value))}<span class="pitch-currency"> €</span></span>${metric}</div>`;
  }

  /* rows: [[posición, número, primerÍndice], ...] en orden visual (delanteros
   * arriba, portero abajo). playerAt(index) devuelve el jugador o null. */
  function field({ rows, playerAt, metricAt = () => '', captainId = null }) {
    return rows.map(([position, count, offset]) => `<div class="pitch-row ${count >= 5 ? 'crowded' : ''}">${
      Array.from({ length: count }, (_, i) => {
        const index = offset + i;
        return slot({ index, position, player: playerAt(index), metric: metricAt(playerAt(index)), captain: Boolean(captainId && playerAt(index)?.id === String(captainId)) });
      }).join('')
    }</div>`).join('');
  }

  /* Banquillo por posiciones; los entrenadores siempre al final. groups: [{position, players}]. */
  function bench({ groups, inXI = new Set(), metricAt = () => '', watchButton = () => '', investment = () => '', reserve = () => '', trendMatches = () => true }) {
    return groups.map(group => {
      const players = (group.players || []).filter(player => trendMatches(player));
      if (!players.length) return '';
      const label = group.position;
      const posTag = `<span class="position-tag ${helpers.positionClass(label)}">${esc(helpers.posCode[label] || '—')}</span>`;
      return `<section class="bench-group"><div class="bench-group-title"><span class="bench-group-label">${posTag}${esc(label)}</span><span class="bench-group-count">${players.length}</span></div><div class="bench-group-grid">${players.map(player => {
        const isXI = inXI.has(player.id);
        const daily = player.dailyChange;
        const dailyClass = daily == null ? 'muted' : daily > 0 ? 'trend-up' : daily < 0 ? 'trend-down' : 'muted';
        const dailyText = daily == null ? 'n/d' : `${daily > 0 ? '↑' : daily < 0 ? '↓' : '•'} ${money(Math.abs(daily))}`;
        const subText = [
          player.probability == null ? 'Titularidad n/d' : `${helpers.number(player.probability)}% titularidad`,
          player.club ? esc(player.club) : '',
        ].filter(Boolean).join(' · ');
        const showReserve = player.position !== 'Entrenador' && !isXI;
        return `<article class="bench-player ${isXI ? 'in-xi' : ''}" role="button" tabindex="0" aria-label="Abrir ficha de ${esc(player.name)}; arrastra para cambiar su posición" title="Abre la ficha · arrastra para alinear" draggable="true" data-player-id="${esc(player.id)}"><div class="bench-card-top"><div class="mini-portrait">${portrait(player)}</div><div class="bench-info"><div class="bench-player-title"><b>${esc(player.name)}</b>${isXI ? '<span class="bench-xi-badge">XI</span>' : ''}${player.id === group.captainId ? '<span class="bench-cap-badge" title="Capitán">★ C</span>' : ''}</div><small>${subText}</small></div>${watchButton(player.masterId)}</div><div class="bench-card-metrics"><div class="bench-stat"><small>VALOR</small><b>${esc(money(player.value))}</b></div><div class="bench-stat"><small>PUNTOS</small><b>${helpers.number(player.points)} pts</b></div><div class="bench-stat"><small>CAMBIO/DÍA</small><span class="bench-daily ${dailyClass}">${esc(dailyText)}</span></div></div><div class="bench-card-foot">${investment(player)}${showReserve ? reserve(player) : ''}</div></article>`;
      }).join('')}</div></section>`;
    }).join('');
  }

  /* Cancha de un partido (FutbolFantasy). Conserva los selectores que usa
   * app.js para abrir la ficha del jugador del once probable. */
  function side({ name, badge, xi = [], bench = [], complete = false, metricAt = () => '' }) {
    const sorted = [...xi].sort((a, b) => Number.parseFloat(a.y || '0') - Number.parseFloat(b.y || '0'));
    const playerButton = (player, index, klass = 'fixture-player') => {
      const x = Number.parseFloat(player.x), y = Number.parseFloat(player.y);
      const located = Number.isFinite(x) && Number.isFinite(y);
      const fallbackY = player.goalkeeper ? 88 : 18 + Math.floor(index / 4) * 22;
      return `<button class="${klass}" type="button" data-fixture-slug="${esc(player.slug || '')}" data-fixture-master="${esc(player.masterId || '')}" style="--fx:${located ? Math.min(89, Math.max(11, x)) : 20 + (index % 4) * 20}%;--fy:${located ? Math.min(88, Math.max(12, y)) : fallbackY}%"><span class="fixture-portrait">${portrait(player)}</span><b>${esc(player.name)}</b>${metricAt(player)}</button>`;
    };
    return `<div class="fixture-team"><h3>${badge ? `<img src="${esc(badge)}" alt="">` : ''}${esc(name)} <small class="${complete ? '' : 'fixture-incomplete'}">${sorted.length}/11 probables${complete ? '' : ' · fuente incompleta'}</small></h3><div class="fixture-team-layout"><div class="fixture-pitch">${sorted.length ? sorted.map((player, index) => playerButton(player, index)).join('') : '<div class="fixture-empty">Once probable todavía no disponible</div>'}</div><aside class="fixture-bench"><h4>Sustitutos <span>${bench.length}</span></h4><div class="fixture-bench-list">${bench.map((player, index) => playerButton(player, index, 'fixture-sub')).join('') || '<small>Sin sustitutos publicados</small>'}</div></aside></div></div>`;
  }

  global.LineupBoard = { configure, slot, field, bench, side };
})(window);
