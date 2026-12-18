/*
 * Inim Prime frontend: served and registered by the inim_alarm integration.
 *
 * Card – the Prime/STUDIO "Tempo reale" bar for a terminal:
 *   type: custom:inim-zone-gauge
 *   entity: sensor.terminali_vol_garage   # a "Terminali" resistance sensor
 *   name: Garage                          # optional
 *   max: 20                               # optional, top of the scale in kΩ
 *   compact: true                         # optional, low card, two per column
 *
 * Dashboard strategies (the dashboard builds itself from the integration):
 *   strategy:                 # whole dashboard: Allarme + Terminali views
 *     type: custom:inim-alarm
 *   views:                    # or a single view inside any dashboard
 *     - strategy:
 *         type: custom:inim-allarme      # or custom:inim-terminali
 * Options: entry_id (several panels), compact (Terminali cards).
 */
const COLORS = {
  ok: "#1e8a1e",
  alarm: "#ee1c1c",
  alarm2: "#ff6633",
  tamper: "#f2e600",
  unknown: "#9e9e9e",
};

const STATE_LABELS = {
  riposo: "Riposo",
  allarme: "Allarme",
  aperto: "Aperto",
  corto: "Corto",
  taglio: "Taglio",
  sabotaggio: "Sabotaggio",
  sconosciuto: "Sconosciuto",
};

const STATE_COLORS = {
  riposo: COLORS.ok,
  allarme: COLORS.alarm,
  aperto: COLORS.alarm,
  corto: "#c9a800",
  taglio: "#c9a800",
  sabotaggio: "#c9a800",
};

const fmt = (v, d) => v.toLocaleString("it-IT", { minimumFractionDigits: d, maximumFractionDigits: d });

// Bands for each balancing type: [from threshold index, colour]; index -1 = 0.
function bandsFor(type, t, max, pulse) {
  const edge = (i) => (i < 0 ? 0 : t[i]);
  let spec;
  switch (type) {
    case 0: // normally open: alarm (closed) up to the 4th threshold
      spec = [[-1, "alarm"], [3, "ok"]];
      break;
    case 1: // normally closed
      spec = [[-1, "ok"], [1, "alarm"]];
      break;
    case 2: // single balancing ("Bilanciato")
      spec = pulse
        // Tapparella / Inerziale: rest between 1st and 2nd, tamper outside
        ? [[-1, "tamper"], [0, "ok"], [1, "tamper"]]
        // Zona generica: short, rest, open
        : [[-1, "tamper"], [1, "ok"], [2, "alarm"]];
      break;
    case 3: // double balancing
      spec = [[-1, "tamper"], [0, "ok"], [1, "alarm"], [2, "tamper"]];
      break;
    case 4: // double zone
      spec = [[-1, "ok"], [0, "alarm"], [1, "alarm2"], [2, "alarm"], [3, "tamper"]];
      break;
    case 5: // double zone with EOL
      spec = [[-1, "tamper"], [0, "ok"], [1, "alarm"], [2, "alarm2"], [3, "alarm"], [4, "tamper"]];
      break;
    default:
      spec = [[-1, "unknown"]];
  }
  return spec.map(([i, color], n) => ({
    from: Math.min(edge(i), max),
    to: n + 1 < spec.length ? Math.min(edge(spec[n + 1][0]), max) : max,
    color: COLORS[color],
  }));
}

// ── Card ────────────────────────────────────────────────────────────────────
class InimZoneGauge extends HTMLElement {
  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error("Imposta 'entity' (un sensore del dispositivo Terminali)");
    }
    this._config = { max: 20, ...config };
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._render();
  }

  set hass(hass) {
    window.inimAlarmWatch?.(this, hass);   // the alarm screen also over this dashboard
    this._hass = hass;
    const state = hass.states[this._config.entity];
    const key = state ? `${state.state}|${state.last_updated}` : "missing";
    if (key !== this._lastKey) {
      this._lastKey = key;
      this._render();
    }
  }

  getCardSize() {
    return this._config && this._config.compact ? 3 : 5;
  }

  getGridOptions() {
    return this._config && this._config.compact
      ? { columns: 6, rows: 4, min_columns: 6 }
      : { columns: 12, rows: 6, min_columns: 6 };
  }

  static getStubConfig(hass) {
    const entity = Object.keys(hass.states).find(
      (id) => id.startsWith("sensor.") && Array.isArray(hass.states[id].attributes.soglie_kohm),
    );
    return { entity: entity || "" };
  }

  _render() {
    if (!this.shadowRoot || !this._config) return;
    const hass = this._hass;
    const compact = !!this._config.compact;
    const stateObj = hass ? hass.states[this._config.entity] : undefined;
    if (!stateObj) {
      this.shadowRoot.innerHTML = `<ha-card><div class="warn">Entità non trovata: ${this._config.entity}</div></ha-card>${this._style(compact)}`;
      return;
    }
    const a = stateObj.attributes;
    const max = Number(this._config.max) || 20;
    const t = Array.isArray(a.soglie_kohm) ? a.soglie_kohm.map(Number) : [];
    const value = parseFloat(stateObj.state);
    const hasValue = !Number.isNaN(value);
    const open = a.aperto === true;
    // the device name ("Terminali") is prefixed by Home Assistant: drop it
    const name = this._config.name || (a.friendly_name || this._config.entity).replace(/^Terminali\s+/, "");

    // geometry
    const H = compact ? 170 : 260;
    const top = 26, bottom = H - 10, barX = 40, barW = compact ? 20 : 26, scaleX = barX + barW + 4;
    const W = compact ? 110 : 160;
    const y = (k) => bottom - (Math.min(Math.max(k, 0), max) / max) * (bottom - top);
    const labelEvery = compact ? 5 : 2.5;

    let svg = "";
    const pulse = !!a.rivelatore && a.rivelatore !== "Zona generica";
    for (const band of bandsFor(a.tipo_bilanciamento, t, max, pulse)) {
      if (band.to <= band.from) continue;
      svg += `<rect x="${barX}" y="${y(band.to)}" width="${barW}" height="${y(band.from) - y(band.to)}" fill="${band.color}"/>`;
    }
    svg += `<rect x="${barX}" y="${top}" width="${barW}" height="${bottom - top}" fill="none" stroke="var(--divider-color)"/>`;
    for (let k = 0; k <= max + 1e-9; k += compact ? 1 : 0.5) {
      const major = Math.abs(k / labelEvery - Math.round(k / labelEvery)) < 1e-9;
      svg += `<line x1="${scaleX}" x2="${scaleX + (major ? 10 : 6)}" y1="${y(k)}" y2="${y(k)}" stroke="var(--primary-text-color)" stroke-width="1"/>`;
      if (major) {
        svg += `<text x="${barX - 6}" y="${y(k) + 4}" text-anchor="end" class="axis">${fmt(k, k % 1 ? 1 : 0)}</text>`;
      }
    }
    // only the thresholds the balancing type uses (NC: the second one only)
    const used = { 0: [3], 1: [1], 2: pulse ? [0, 1] : [1, 2], 3: [0, 1, 2], 4: [0, 1, 2, 3], 5: [0, 1, 2, 3, 4] }[a.tipo_bilanciamento] || [];
    for (const k of used.map((i) => t[i]).filter((k) => k !== undefined)) {
      if (k > max) continue;
      const x0 = scaleX + 13;
      svg += `<line x1="${x0}" x2="${x0 + (compact ? 22 : 34)}" y1="${y(k)}" y2="${y(k)}" stroke="var(--primary-text-color)"/>`;
      svg += `<path d="M${x0 - 2},${y(k)} l7,-3.5 v7 z" fill="var(--primary-text-color)"/>`;
      if (!compact) svg += `<text x="${x0 + 38}" y="${y(k) + 4}" class="thr">${fmt(k, 1)}</text>`;
    }
    if (hasValue) {
      const vy = y(value);
      svg += `<line x1="${barX - 6}" x2="${scaleX + (compact ? 38 : 50)}" y1="${vy}" y2="${vy}" stroke="var(--error-color, #db4437)" stroke-width="1.5"/>`;
      if (value > max) svg += `<path d="M${barX + barW / 2},${top - 10} l-5,7 h10 z" fill="var(--error-color, #db4437)"/>`;
    }

    const chip = (label, state) =>
      state
        ? `<div class="chip"><span class="dot" style="background:${STATE_COLORS[state] || COLORS.unknown}"></span>${label ? `<span>${label}:</span>` : ""}<b>${STATE_LABELS[state] || state}</b></div>`
        : "";
    const double = a.zona_2 !== undefined;
    const chips = double ? chip(a.zona, a.stato) + chip(a.zona_2, a.stato_zona_2) : chip("", a.stato);
    const valueText = !hasValue ? "—" : open ? "∞<span> kΩ</span>" : `${fmt(value, 2)}<span> kΩ</span>`;

    this.shadowRoot.innerHTML = `
      <ha-card class="${compact ? "compact" : ""}">
        <div class="head">
          <div class="name" title="${name}">${name}</div>
          <div class="sub">${[a.terminale, compact ? null : a.bilanciamento].filter(Boolean).join(" · ")}</div>
        </div>
        <div class="body">
          <svg viewBox="0 0 ${W} ${H}" class="gauge" role="img" aria-label="${name}: ${hasValue ? value : "?"} kΩ">
            ${svg}
          </svg>
          <div class="side">
            <div class="value${open ? " open" : ""}">${valueText}</div>
            ${chips}
          </div>
        </div>
      </ha-card>${this._style(compact)}`;
    this.shadowRoot.querySelector("ha-card").addEventListener("click", () => {
      const ev = new Event("hass-more-info", { bubbles: true, composed: true });
      ev.detail = { entityId: this._config.entity };
      this.dispatchEvent(ev);
    });
  }

  _style(compact) {
    return `<style>
      ha-card { padding: 12px 16px 14px; cursor: pointer; height: 100%; box-sizing: border-box; }
      ha-card.compact { padding: 8px 10px 10px; }
      .head { padding-right: var(--inim-head-pad, 0px); }   /* room for the panel's star */
      .head .name { font-size: 1.05em; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
      .compact .head .name { font-size: 0.95em; }
      .head .sub { color: var(--secondary-text-color); font-size: 0.8em; margin-top: 2px; }
      .body { display: flex; align-items: center; gap: ${compact ? 4 : 12}px; margin-top: 6px; }
      .gauge { width: ${compact ? 92 : 160}px; flex: none; }
      .gauge text { font-family: var(--paper-font-body1_-_font-family, sans-serif); fill: var(--primary-text-color); }
      .gauge .axis { font-size: ${compact ? 11 : 10}px; }
      .gauge .thr { font-size: 10px; fill: var(--error-color, #db4437); }
      .side { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
      .value { font-size: ${compact ? 1.3 : 1.8}em; font-weight: 300; white-space: nowrap; }
      .value.open { color: var(--secondary-text-color); font-style: italic; }
      .value span { font-size: 0.5em; color: var(--secondary-text-color); }
      .chip { display: flex; align-items: baseline; flex-wrap: wrap; gap: 0 5px; font-size: ${compact ? 0.8 : 0.9}em; }
      .chip span:not(.dot) { overflow: hidden; text-overflow: ellipsis; }
      .dot { width: 9px; height: 9px; border-radius: 50%; flex: none; align-self: center; }
      .warn { padding: 8px; color: var(--error-color); }
    </style>`;
  }
}

if (!customElements.get("inim-zone-gauge")) {
  customElements.define("inim-zone-gauge", InimZoneGauge);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "inim-zone-gauge",
    name: "Inim – Terminale (tempo reale)",
    description: "Resistenza del terminale con le fasce di Prime/STUDIO",
  });
}

// ── Radio card: one wireless device, signal bars and battery ────────────────
const LEVEL_COLOR = (v, red, orange) =>
  v === null ? "var(--disabled-color)"
    : v <= red ? "var(--red-color, #db4437)"
    : v <= orange ? "var(--orange-color, #ff9800)"
    : "var(--green-color, #43a047)";


const RADIO_MODEL_ICONS = {
  UT100: "mdi:motion-sensor",
  DT200T: "mdi:curtains",
  MC300: "mdi:door-sliding",
  SondaTem: "mdi:thermometer",
};
const FIELD_TEXT = (v) => (v === null ? "" : v <= 2 ? "Debole" : v <= 3 ? "Scarso" : v <= 5 ? "Buono" : "Ottimo");

class InimRadioCard extends HTMLElement {
  setConfig(config) {
    if (!config || !config.field) throw new Error("inim-radio-card: serve 'field' (sensore del campo radio)");
    this._config = config;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }

  getCardSize() { return 3; }
  getGridOptions() { return { columns: 6, rows: "auto", min_columns: 6 }; }

  set hass(hass) {
    window.inimAlarmWatch?.(this, hass);   // the alarm screen also over this dashboard
    const c = this._config;
    const fieldState = hass.states[c.field];
    const batteryState = c.battery ? hass.states[c.battery] : undefined;
    const num = (st) => {
      const v = st ? parseFloat(st.state) : NaN;
      return Number.isNaN(v) ? null : v;
    };
    const field = num(fieldState);
    const battery = num(batteryState);
    const max = (fieldState && fieldState.attributes.massimo) || 7;
    const model = fieldState && fieldState.attributes.modello;
    const name = c.name || (fieldState && fieldState.attributes.zona) || c.field;
    const key = JSON.stringify([field, battery, name, model]);
    if (key === this._key) return;
    this._key = key;

    const red = "var(--red-color, #db4437)", orange = "var(--orange-color, #ff9800)", green = "var(--green-color, #43a047)";
    const fieldColor = LEVEL_COLOR(field, 2, 3);
    const batteryColor = LEVEL_COLOR(battery, 20, 40);
    // the icon takes the worse of the two
    const bad = (field !== null && field <= 2) || (battery !== null && battery <= 20);
    const low = (field !== null && field <= 3) || (battery !== null && battery <= 40);
    const iconColor = field === null && battery === null ? "var(--disabled-color)" : bad ? red : low ? orange : green;

    let bars = "";
    for (let i = 1; i <= max; i++) {
      const on = field !== null && i <= field;
      bars += `<span class="bar" style="height:${30 + i * 10}%;background:${on ? fieldColor : "var(--divider-color)"}"></span>`;
    }
    const batteryWidth = battery === null ? 0 : Math.max(0, Math.min(100, battery));
    this.shadowRoot.innerHTML = `
      <ha-card>
        <div class="top">
          <div class="icon" style="--c:${iconColor}"><ha-icon icon="${RADIO_MODEL_ICONS[model] || "mdi:access-point"}"></ha-icon></div>
          <div class="title"><div class="name" title="${name}">${name}</div><div class="sub">${model || ""}</div></div>
        </div>
        <div class="metrics">
          <div class="metric">
            <div class="label">Segnale</div>
            <div class="bars">${bars}</div>
            <div class="value">${field === null ? "—" : `${field}/${max}`} <span class="quality" style="color:${fieldColor}">${FIELD_TEXT(field)}</span></div>
          </div>
          ${c.battery ? `<div class="metric battery" title="Batteria">
            <div class="label">Batteria</div>
            <div class="track"><span class="fill" style="width:${batteryWidth}%;background:${batteryColor}"></span></div>
            <div class="value">${battery === null ? "—" : `${Math.round(battery)}%`}</div>
          </div>` : ""}
        </div>
      </ha-card>
      <style>
        ha-card { padding: 12px 14px; cursor: pointer; height: 100%; box-sizing: border-box; }
        .top { display: flex; align-items: center; gap: 10px; }
        .icon { width: 36px; height: 36px; flex: none; border-radius: 50%; display: flex; align-items: center; justify-content: center;
                color: var(--c); background: color-mix(in srgb, var(--c) 20%, transparent); }
        .icon ha-icon { --mdc-icon-size: 20px; }
        .title { min-width: 0; }
        .name { font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .sub { font-size: 0.8em; color: var(--secondary-text-color); }
        .metrics { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-top: 12px; }
        .label { font-size: 0.7em; color: var(--secondary-text-color); text-transform: uppercase; letter-spacing: .04em; margin-bottom: 6px; }
        .bars { display: flex; align-items: flex-end; gap: 3px; height: 22px; }
        .bar { flex: 1; border-radius: 2px; }
        .track { height: 12px; border-radius: 6px; background: var(--divider-color); overflow: hidden; margin: 5px 0; }
        .fill { display: block; height: 100%; border-radius: 6px; }
        .value { margin-top: 6px; }
        .quality { font-size: 0.85em; margin-left: 4px; }
        .battery { border-radius: 8px; padding: 4px 6px; margin: -4px -6px; }
        .battery:hover { background: var(--secondary-background-color, rgba(127,127,127,.15)); }
      </style>`;
    const moreInfo = (entityId) => {
      const ev = new Event("hass-more-info", { bubbles: true, composed: true });
      ev.detail = { entityId };
      this.dispatchEvent(ev);
    };
    // the battery opens the battery sensor, the rest of the card the field
    this.shadowRoot.querySelector("ha-card").addEventListener("click", () => moreInfo(c.field));
    const batteryEl = this.shadowRoot.querySelector(".battery");
    if (batteryEl) {
      batteryEl.addEventListener("click", (ev) => {
        ev.stopPropagation();
        moreInfo(c.battery);
      });
    }
  }
}

if (!customElements.get("inim-radio-card")) {
  customElements.define("inim-radio-card", InimRadioCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "inim-radio-card",
    name: "Inim – Rilevatore radio",
    description: "Campo radio e batteria di un rilevatore",
  });
}

// ── Strategies ──────────────────────────────────────────────────────────────
async function inimPanel(hass, config) {
  const msg = { type: "inim_alarm/dashboard_entities" };
  if (config && config.entry_id) msg.entry_id = config.entry_id;
  const result = await hass.callWS(msg);
  const panel = (result.panels || [])[0];
  if (!panel) throw new Error("Nessuna centrale Inim Prime caricata");
  return panel;
}

const friendly = (hass, id, strip) => {
  const s = hass.states[id];
  const name = (s && s.attributes.friendly_name) || id;
  return strip ? name.replace(strip, "").trim() : name;
};

const errorView = (title, err) => ({
  title,
  type: "sections",
  sections: [{ type: "grid", cards: [{ type: "markdown", content: `**Inim Prime**: ${err.message || err}` }] }],
});

// Alarm panel modes the entity supports (AlarmControlPanelEntityFeature bits)
function alarmModes(hass, id) {
  const features = (hass.states[id] && hass.states[id].attributes.supported_features) || 0;
  const modes = [];
  if (features & 1) modes.push("armed_home");
  if (features & 2) modes.push("armed_away");
  if (features & 4) modes.push("armed_night");
  if (features & 32) modes.push("armed_vacation");
  if (features & 16) modes.push("armed_custom_bypass");
  modes.push("disarmed");
  return modes;
}

const BLINK = (id) => `
@keyframes inim-blink { 0%, 100% { background-color: transparent; } 50% { background-color: rgba(255, 0, 0, 0.55); } }
ha-card {
  {% if states('${id}') in ['armed_home', 'armed_away', 'armed_night', 'armed_vacation', 'armed_custom_bypass', 'triggered'] %}
  animation: inim-blink 1.2s infinite;
  {% endif %}
}`;

function allarmeView(hass, panel, config) {
  const p = panel.panel;
  const zones = panel.zones;
  const left = [{ type: "heading", heading: "Allarme", icon: "mdi:shield-home" }];
  // the PIN-protected panel, when configured, so the dashboard asks for the PIN
  const alarm = p.alarm_panel_pin || p.alarm_panel;
  if (alarm) {
    left.push({
      type: "tile",
      entity: alarm,
      name: "Allarme",
      grid_options: { columns: "full" },
      features: [{ type: "alarm-modes", modes: alarmModes(hass, alarm) }],
      card_mod: { style: BLINK(alarm) },
    });
  }
  const tile = (entity, name, extra = {}) => (entity ? [{ type: "tile", entity, name, grid_options: { columns: 6 }, ...extra }] : []);
  left.push(
    ...tile(p.active_scenario, "Scenario attivo"),
    ...tile(p.supply_voltage, "Tensione"),
    ...tile(p.bypassed_zones, "Zone escluse"),
    ...tile(p.zone_alarm_memories, "Memorie allarme"),
  );
  if (p.reset_bypasses) {
    left.push({
      type: "tile",
      entity: p.reset_bypasses,
      name: "Riattiva tutte le zone",
      icon: "mdi:shield-refresh",
      hide_state: true,
      grid_options: { columns: "full" },
      tap_action: {
        action: "perform-action",
        perform_action: "button.press",
        target: { entity_id: p.reset_bypasses },
        confirmation: { text: "Riattivare tutte le zone escluse?" },
      },
    });
  }
  if (zones.length) {
    // open zones: the same red tiles as the zone grid, each shown only while
    // its zone is open, and the heading only while at least one is
    const isOpen = (z) => ({ condition: "state", entity: z.state, state: "on" });
    left.push({
      type: "heading",
      heading: "Zone aperte",
      icon: "mdi:door-open",
      heading_style: "subtitle",
      visibility: [{ condition: "or", conditions: zones.map(isOpen) }],
    });
    for (const z of zones) {
      left.push({
        type: "tile",
        entity: z.state,
        name: friendly(hass, z.state, /^Zone\s+/),
        color: "red",
        state_content: "stato",
        grid_options: { columns: 6 },
        visibility: [isOpen(z)],
      });
    }
  }

  const zoneCards = [{ type: "heading", heading: "Zone", icon: "mdi:motion-sensor" }];
  for (const z of zones) {
    zoneCards.push({
      type: "tile",
      entity: z.state,
      name: friendly(hass, z.state, /^Zone\s+/),
      color: "red",
      state_content: "stato",
      vertical: false,
      grid_options: { columns: 6 },
    });
  }

  const faultList = JSON.stringify(panel.faults);
  const right = [
    { type: "heading", heading: "Guasti", icon: "mdi:alert" },
    {
      type: "markdown",
      content:
        `{%- set attivi = ${faultList} | select('is_state', 'on') | list -%}\n` +
        `{%- if attivi -%}{%- for e in attivi %}\n⚠️ **{{ state_attr(e, 'friendly_name') | replace('Centrale Inim ', '') }}**\n{%- endfor %}` +
        `{%- else -%}✅ Nessun guasto{%- endif -%}`,
    },
  ];
  if (p.log_events) {
    right.push(
      { type: "heading", heading: "Registro eventi", icon: "mdi:history" },
      {
        type: "markdown",
        grid_options: { columns: "full", rows: 7 },
        entity_id: [p.log_events],
        content:
          "| Ora | Evento | Chi | Come |\n|---|---|---|---|\n" +
          `{% for e in state_attr('${p.log_events}', 'events') or [] -%}\n` +
          "| {{ as_timestamp(e.timestamp) | timestamp_custom('%d/%m %H:%M:%S') }} | {{ e.type }} | {{ e.location or '' }} | {{ e.agent or '' }} |\n" +
          "{% endfor %}",
        card_mod: { style: "ha-card { height: 100%; display: flex; flex-direction: column; }\nha-card .card-content { overflow-y: auto; }" },
      },
    );
  }

  const bypassed = zones.filter((z) => z.bypass);
  const bypassCards = [{ type: "heading", heading: "Zone escluse", icon: "mdi:cancel" }];
  if (bypassed.length) {
    bypassCards.push({
      type: "entity-filter",
      entities: bypassed.map((z) => ({ entity: z.bypass, name: friendly(hass, z.state, /^Zone\s+/) })),
      state_filter: ["on"],
      show_empty: false,
      card: { type: "entities" },
    });
  }
  if (p.bypassed_zones) {
    bypassCards.push({
      type: "markdown",
      content: "✅ Nessuna zona esclusa",
      visibility: [{ condition: "numeric_state", entity: p.bypassed_zones, below: 1 }],
    });
  }

  return {
    title: config.title || "Allarme",
    path: config.path || "allarme",
    icon: "mdi:shield-home",
    type: "sections",
    max_columns: 4,
    sections: [
      { type: "grid", cards: left },
      { type: "grid", column_span: 2, cards: zoneCards },
      { type: "grid", cards: right },
      { type: "grid", cards: bypassCards },
    ],
  };
}

function terminaliView(hass, panel, config) {
  const ids = panel.terminals.map((t) => t.resistance);
  const groups = new Map();
  for (const id of ids) {
    const term = (hass.states[id] && hass.states[id].attributes.terminale) || "";
    const exp = term.match(/^Espans\.\s*(\d+)/);
    const key = exp ? `Espansione ${exp[1]}` : "Centrale";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push({ id, term });
  }
  const order = [...groups.keys()].sort((a, b) => (a === "Centrale" ? -1 : b === "Centrale" ? 1 : a.localeCompare(b)));
  const compact = config.compact !== false;
  const sections = order.map((key) => ({
    type: "grid",
    cards: [
      { type: "heading", heading: key, icon: key === "Centrale" ? "mdi:shield-home" : "mdi:expansion-card" },
      ...groups
        .get(key)
        .sort((a, b) => a.term.localeCompare(b.term))
        .map(({ id }) => ({
          type: "custom:inim-zone-gauge",
          entity: id,
          compact,
          grid_options: { columns: compact ? 6 : 12 },
        })),
    ],
  }));
  const list = JSON.stringify(ids);
  const header = {
    layout: "start",
    card: {
      type: "markdown",
      text_only: true,
      content:
        "{%- set ns = namespace(rows=[]) -%}\n" +
        `{%- for e in ${list} if states(e) not in ['unknown', 'unavailable'] -%}\n` +
        "  {%- set st = [state_attr(e, 'stato'), state_attr(e, 'stato_zona_2')] | reject('none') | list -%}\n" +
        "  {%- if st | reject('eq', 'riposo') | list | count > 0 -%}\n" +
        "    {%- set ns.rows = ns.rows + ['| ' ~ state_attr(e, 'friendly_name') | replace('Terminali ', '') ~ ' | ' ~ state_attr(e, 'terminale') ~ ' | ' ~ st | unique | join(' / ') ~ ' |'] -%}\n" +
        "  {%- endif -%}\n" +
        "{%- endfor -%}\n" +
        "## Terminali non a riposo\n" +
        "{%- if ns.rows %}\n\n| Zona | Terminale | Stato |\n|---|---|---|\n{{ ns.rows | join('\\n') }}\n" +
        "{%- else %}\n\n✅ Tutti i terminali a riposo\n{%- endif -%}",
    },
  };
  return {
    title: config.title || "Terminali",
    path: config.path || "terminali",
    icon: "mdi:resistor",
    type: "sections",
    max_columns: 4,
    header,
    sections: sections.length
      ? sections
      : [{ type: "grid", cards: [{ type: "markdown", content: "Lettura resistenze terminali disattivata: attivala nelle opzioni dell'integrazione (Intervalli di scansione)." }] }],
  };
}

// by name, so "Apri sala 1/2", "Apri sala 1/4"… and "Chiudi zip …" end up next to each other
const byName = (hass) => (a, b) =>
  (a.name || friendly(hass, a.entity)).localeCompare(b.name || friendly(hass, b.entity), "it", { numeric: true, sensitivity: "base" });

function usciteView(hass, panel, config) {
  const outputs = [...(panel.outputs || [])].sort(byName(hass));
  const shutters = [...(panel.shutters || [])].sort(byName(hass));
  const sections = [];
  if (outputs.length) {
    sections.push({
      type: "grid",
      column_span: 2,
      cards: [
        { type: "heading", heading: "Uscite", icon: "mdi:toggle-switch-outline" },
        ...outputs.map((o) => ({
          type: "tile",
          entity: o.entity,
          name: o.name || undefined,
          tap_action: { action: "toggle" },
          grid_options: { columns: 6 },
        })),
      ],
    });
  }
  if (shutters.length) {
    sections.push({
      type: "grid",
      column_span: 2,
      cards: [
        { type: "heading", heading: "Tapparelle", icon: "mdi:window-shutter" },
        ...shutters.map((sh) => ({
          type: "tile",
          entity: sh.entity,
          name: sh.name || undefined,
          features: [{ type: "cover-open-close" }],
          grid_options: { columns: 6 },
        })),
      ],
    });
  }
  return {
    title: config.title || "Uscite",
    path: config.path || "uscite",
    icon: "mdi:toggle-switch-outline",
    type: "sections",
    max_columns: 4,
    sections: sections.length
      ? sections
      : [{ type: "grid", cards: [{ type: "markdown", content: "Nessuna uscita disponibile." }] }],
  };
}

function termostatiView(hass, panel, config) {
  const thermostats = panel.thermostats || [];
  const sections = [];
  if (thermostats.length) {
    sections.push({
      type: "grid",
      column_span: 2,
      cards: [
        { type: "heading", heading: "Temperature", icon: "mdi:thermometer" },
        ...thermostats.map((t) => ({
          type: "tile",
          entity: t.entity,
          name: t.name || undefined,
          grid_options: { columns: 6 },
        })),
      ],
    });
    sections.push({
      type: "grid",
      column_span: 2,
      cards: [
        { type: "heading", heading: "Ultime 24 ore", icon: "mdi:chart-line" },
        {
          type: "history-graph",
          hours_to_show: 24,
          entities: thermostats.map((t) => ({ entity: t.entity, name: t.name || undefined })),
          grid_options: { columns: "full" },
        },
      ],
    });
  }
  return {
    title: config.title || "Termostati",
    path: config.path || "termostati",
    icon: "mdi:thermometer",
    type: "sections",
    max_columns: 4,
    sections: sections.length
      ? sections
      : [{ type: "grid", cards: [{ type: "markdown", content: "Nessun termostato disponibile." }] }],
  };
}

function radioView(hass, panel, config) {
  const devices = [...(panel.radio || [])].sort((a, b) =>
    (a.name || "").localeCompare(b.name || "", "it", { numeric: true, sensitivity: "base" }));
  const cards = [{ type: "heading", heading: "Rilevatori radio", icon: "mdi:access-point" }];
  for (const d of devices) {
    cards.push({
      type: "custom:inim-radio-card",
      field: d.field,
      battery: d.battery,
      name: d.name || undefined,
      grid_options: { columns: 6 },
    });
  }
  return {
    title: config.title || "Radio",
    path: config.path || "radio",
    icon: "mdi:access-point",
    type: "sections",
    max_columns: 4,
    sections: [{ type: "grid", column_span: 2, cards: devices.length ? cards : [{ type: "markdown", content: "Nessun rilevatore radio." }] }],
  };
}

class InimRadioViewStrategy extends HTMLElement {
  static async generate(config, hass) {
    try {
      return radioView(hass, await inimPanel(hass, config), config || {});
    } catch (err) {
      return errorView("Radio", err);
    }
  }
}

class InimTermostatiViewStrategy extends HTMLElement {
  static async generate(config, hass) {
    try {
      return termostatiView(hass, await inimPanel(hass, config), config || {});
    } catch (err) {
      return errorView("Termostati", err);
    }
  }
}

class InimUsciteViewStrategy extends HTMLElement {
  static async generate(config, hass) {
    try {
      return usciteView(hass, await inimPanel(hass, config), config || {});
    } catch (err) {
      return errorView("Uscite", err);
    }
  }
}

class InimAllarmeViewStrategy extends HTMLElement {
  static async generate(config, hass) {
    try {
      return allarmeView(hass, await inimPanel(hass, config), config || {});
    } catch (err) {
      return errorView("Allarme", err);
    }
  }
}

class InimTerminaliViewStrategy extends HTMLElement {
  static async generate(config, hass) {
    try {
      return terminaliView(hass, await inimPanel(hass, config), config || {});
    } catch (err) {
      return errorView("Terminali", err);
    }
  }
}

class InimPrimeDashboardStrategy extends HTMLElement {
  static async generate(config, hass) {
    config = config || {};
    const shared = { entry_id: config.entry_id };
    let hasTerminals = true;
    let hasOutputs = true;
    let hasThermostats = true;
    let hasRadio = true;
    try {
      const panel = await inimPanel(hass, config);
      hasTerminals = panel.terminals.length > 0;
      hasOutputs = (panel.outputs || []).length + (panel.shutters || []).length > 0;
      hasThermostats = (panel.thermostats || []).length > 0;
      hasRadio = (panel.radio || []).length > 0;
    } catch (err) {
      return { views: [errorView("Inim Prime", err)] };
    }
    const views = [{ title: "Allarme", path: "allarme", icon: "mdi:shield-home", strategy: { type: "custom:inim-allarme", ...shared } }];
    if (hasOutputs) {
      views.push({ title: "Uscite", path: "uscite", icon: "mdi:toggle-switch-outline", strategy: { type: "custom:inim-uscite", ...shared } });
    }
    if (hasRadio) {
      views.push({ title: "Radio", path: "radio", icon: "mdi:access-point", strategy: { type: "custom:inim-radio", ...shared } });
    }
    if (hasThermostats) {
      views.push({ title: "Termostati", path: "termostati", icon: "mdi:thermometer", strategy: { type: "custom:inim-termostati", ...shared } });
    }
    if (hasTerminals) {
      views.push({
        title: "Terminali",
        path: "terminali",
        icon: "mdi:resistor",
        strategy: { type: "custom:inim-terminali", ...shared, compact: config.compact },
      });
    }
    return { title: config.title, views };
  }
}

for (const [tag, cls] of [
  ["ll-strategy-view-inim-allarme", InimAllarmeViewStrategy],
  ["ll-strategy-view-inim-terminali", InimTerminaliViewStrategy],
  ["ll-strategy-view-inim-uscite", InimUsciteViewStrategy],
  ["ll-strategy-view-inim-termostati", InimTermostatiViewStrategy],
  ["ll-strategy-view-inim-radio", InimRadioViewStrategy],
  ["ll-strategy-dashboard-inim-alarm", InimPrimeDashboardStrategy],
]) {
  if (!customElements.get(tag)) customElements.define(tag, cls);
}
// a dashboard of the user's own still on the strategy's name from before 1.7
if (!customElements.get("ll-strategy-dashboard-inim-prime")) {
  customElements.define("ll-strategy-dashboard-inim-prime", class extends InimPrimeDashboardStrategy {});
}

// the alarm card (custom:inim-alarm-card) lives with the sidebar panel's code
// (through its loader: the same, current version as the panel, never a second older copy)
import("/inim_alarm/inim-alarm-loader.js").catch(() => { /* panel script not served */ });
