const words = {
  house_consumption: ["Hausverbrauch", "Household consumption"],
  grid_import: ["Netzbezug", "Grid import"], grid_export: ["Einspeisung", "Grid export"],
  grid_exchange: ["Netzaustausch", "Grid exchange"], pv_generation: ["PV-Erzeugung", "Solar generation"],
  individual_device: ["Einzelgerät", "Device"], unspecified: ["Nicht zugeordnet", "Unassigned"],
  ready: ["Gültig", "Valid"], missing: ["Quelle fehlt", "Missing source"],
  unavailable: ["Nicht verfügbar", "Unavailable"], invalid: ["Ungültiger Wert", "Invalid value"],
  changed: ["Einheit oder Klasse geändert · Auswahl prüfen", "Unit or class changed · review selection"],
  negative: ["Negatives Vorzeichen für diese Rolle prüfen.", "Check the negative sign for this role."],
  scale: ["Extrem großer Wert · Skalierung prüfen.", "Extreme magnitude · check scaling."],
  overlap: ["Mögliche Doppelzählung · Messbereiche vor dem Addieren prüfen.", "Possible overlap · check coverage before adding."],
  house: ["Hausleistung (W) zeigt den momentanen Gesamtverbrauch.", "Home power (W) shows current total usage."],
  grid: ["Netzaustausch (W) oder getrennte Bezugs- und Einspeiseleistung ergänzen.", "Add grid exchange (W) or import and export power separately."],
  meter: ["Für Tagesvergleiche einen Haus- oder Bezugszähler (kWh) mit HA-Statistiken wählen.", "For daily comparisons, choose a home or import meter (kWh) with HA statistics."],
  pv: ["Bei eigener PV die Erzeugungsleistung (W) ergänzen.", "If you have solar, add generation power (W)."],
  tips: ["Welche Quellen fehlen noch?", "What could you add?"],
  empty: ["Unter Geräte & Dienste → AHI → Konfigurieren Energiesensoren freigeben.", "Approve sensors in Devices & services → AHI → Configure."],
  offline: ["Live-Daten nicht erreichbar", "Live data unavailable"],
  fresh: ["Aktualisiert", "Updated"], report: ["Letzte HA-Meldung", "Last HA report"],
  history: ["Einmalig lokale HA-Statistik für diesen Zähler lesen · zwei volle Tage plus Startwert", "Read this meter’s local HA statistics once · two complete days plus baseline"],
  compare: ["Freigeben und vergleichen", "Allow and compare"], pending: ["Lädt …", "Loading …"],
  none: ["Keine vollständige Statistik. Recorder, Datenlücken und Zähler prüfen.", "Incomplete statistics. Check Recorder, gaps and meter."],
  retry: ["Abfrage fehlgeschlagen · erneut versuchen", "Query failed · retry"],
  delta: ["Differenz", "Difference"], close: ["Ausblenden", "Hide"],
  title: ["Energieübersicht", "Energy overview"],
  jump: ["Leistungssprung gegenüber den letzten sechs Anzeigen · Lastwechsel prüfen.", "Power jumped from the last six readings · check for a load change."],
};

function element(tag, text, cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

class AhiEnergyPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: "open"});
    this.results = new Map();
    this.samples = new Map();
    this.generation = 0;
    this.visibility = () => this.restart();
  }

  set hass(value) {
    const changed = this.ha?.connection !== value.connection || this.ha?.language !== value.language;
    this.ha = value;
    if (changed) this.restart();
  }

  connectedCallback() {
    document.addEventListener("visibilitychange", this.visibility);
    this.restart();
  }

  disconnectedCallback() {
    document.removeEventListener("visibilitychange", this.visibility);
    this.restart();
  }

  restart() {
    clearTimeout(this.timer);
    this.generation++;
    this.groups = [];
    this.samples.clear();
    this.results.clear();
    this.shadowRoot.replaceChildren();
    if (this.isConnected && this.ha && !document.hidden) this.refresh(this.generation);
  }

  t(key) {
    return words[key]?.[this.ha.language.startsWith("de") ? 0 : 1] ?? key;
  }

  async refresh(generation) {
    try {
      const groups = await this.ha.callWS({type:"adaptive_home_intelligence/snapshot"});
      if (generation !== this.generation) return;
      this.checkPower(groups);
      this.render(groups);
    } catch {
      if (generation !== this.generation) return;
      this.groups = [];
      this.samples.clear();
      this.results.clear();
      this.shadowRoot.replaceChildren(element("p", this.t("offline")));
    }
    this.timer = setTimeout(() => this.refresh(generation), 5000);
  }

  checkPower(groups) {
    const next = new Map();
    for (const group of groups) {
      for (const source of group.sources) {
        if (source.meter || source.status !== "ready") continue;
        const key = JSON.stringify([group.entry, source.id, source.unit, source.role]);
        const factor = {mW:0.001, W:1, kW:1e3, MW:1e6, GW:1e9, TW:1e12}[source.unit];
        const watts = Math.abs(Number(source.value) * factor);
        if (!Number.isFinite(watts)) continue;
        const previous = this.samples.get(key) ?? [];
        if (previous.length === 6) {
          const sorted = [...previous].sort((a,b) => a-b);
          const median = (sorted[2] + sorted[3]) / 2;
          if (watts > 5 * median && watts - median >= 1000) source.warnings.push("jump");
        }
        next.set(key, [...previous.slice(-5), watts]);
      }
    }
    this.samples = next;
  }

  history(entry, source, key) {
    const box = element("div", null, "history");
    const result = this.results.get(key);
    if (result?.dates) {
      const format = new Intl.NumberFormat(this.ha.language, {maximumSignificantDigits: 7});
      for (const [label, value] of [[result.dates[0], result.before], [result.dates[1], result.yesterday], [this.t("delta"), result.difference]]) {
        box.append(element("p", label + " · " + format.format(value) + " " + source.unit));
      }
    } else {
      box.append(element("p", this.t("history")));
      if (result) box.append(element("p", this.t(result)));
    }
    const button = element("button", this.t(result?.dates ? "close" : "compare"));
    button.dataset.key = key;
    button.disabled = result === "pending";
    button.onclick = async () => {
      if (result?.dates) {
        this.results.delete(key);
      } else {
        this.results.set(key, "pending");
        box.replaceWith(this.history(entry, source, key));
        const generation = this.generation;
        let answer;
        try {
          answer = await this.ha.callWS({type:"adaptive_home_intelligence/compare",
            entry, source:source.id, unit:source.unit, allow_history:true});
        } catch {
          answer = "retry";
        }
        if (generation !== this.generation || !this.results.has(key)) return;
        this.results.set(key, answer ?? "none");
      }
      this.render(this.groups);
    };
    box.append(button);
    return box;
  }

  render(groups) {
    this.groups = groups;
    const style = element("style", `
      :host{display:block;height:100%;overflow:auto;background:var(--primary-background-color);color:var(--primary-text-color)}
      main{max-width:1120px;padding:calc(16px + env(safe-area-inset-top)) 18px 48px;margin:auto}
      header{display:flex;align-items:center;gap:12px} h1{font-size:24px} h2{font-size:17px}
      section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,295px),1fr));gap:14px;margin:18px 0}
      article,aside{background:var(--card-background-color);padding:18px;border-radius:18px;border:1px solid var(--divider-color);overflow-wrap:anywhere}
      strong{font-size:30px;font-weight:600;display:block;margin:14px 0}
      small{display:block;color:var(--secondary-text-color);line-height:1.55}
      p{font-size:14px;line-height:1.45;margin:8px 0}
      .ok{color:var(--success-color)} .warn{border-inline-start:3px solid var(--warning-color);padding-inline-start:10px}
      .history{margin-top:14px;border-top:1px solid var(--divider-color)}
      button{cursor:pointer;background:var(--primary-color);color:var(--text-primary-color);border:0;border-radius:20px;padding:10px 16px;font:inherit}
      header button{background:transparent;color:inherit;font-size:22px;padding:8px}
    `);
    const main = element("main");
    const header = element("header");
    const menu = element("button","☰");
    menu.dataset.key = "menu";
    menu.setAttribute("aria-label", "Menu");
    menu.onclick = () => this.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:true,composed:true}));
    header.append(menu, element("h1", this.t("title")));
    main.append(header, element("small",this.t("fresh")+" · "+new Date().toLocaleTimeString(this.ha.language)));
    const active = new Set();
    if (!groups.length) main.append(element("p", this.t("offline")));
    for (const group of groups) {
      if (groups.length > 1) main.append(element("h2","AHI · "+group.entry.slice(-8)));
      if (!group.sources.length) main.append(element("p",this.t("empty")));
      const cards = element("section");
      for (const source of group.sources) {
        const card = element("article");
        card.append(element("h2",this.t(source.role)), element("small",source.id),
          element("strong",source.value == null ? "—" : source.value+" "+source.unit),
          element("p",this.t(source.status),source.status === "ready" ? "ok" : "warn"));
        if (source.reported) card.append(element("small",this.t("report")+" · "+new Date(source.reported).toLocaleString(this.ha.language)));
        for (const warning of source.warnings) card.append(element("p",this.t(warning),"warn"));
        if (source.meter && source.status === "ready") {
          const key = JSON.stringify([group.entry,source.id,source.unit,source.role]);
          active.add(key);
          card.append(this.history(group.entry,source,key));
        }
        cards.append(card);
      }
      main.append(cards);
      if (group.tips.length) {
        const tips = element("aside");
        tips.append(element("h2",this.t("tips")));
        for (const tip of group.tips) tips.append(element("p","• "+this.t(tip)));
        main.append(tips);
      }
    }
    for (const key of this.results.keys()) if (!active.has(key)) this.results.delete(key);
    const focused = this.shadowRoot.activeElement?.dataset.key;
    this.shadowRoot.replaceChildren(style,main);
    if (focused) {
      for (const button of main.querySelectorAll("button")) {
        if (button.dataset.key === focused) button.focus({preventScroll:true});
      }
    }
  }
}

if (!customElements.get("ahi-energy-panel")) customElements.define("ahi-energy-panel", AhiEnergyPanel);
