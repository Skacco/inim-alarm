/*
 * Inim Prime - sidebar panel "Allarme (prova)".
 * A web component served by the integration and registered as a custom panel:
 * the entities come from the inim_alarm/dashboard_entities websocket command
 * (found by unique id, so renamed entities keep working).
 */
const STATE = {
  disarmed: { label: "Disinserito", color: "var(--inim-ok)", icon: "mdi:shield-off-outline" },
  armed_away: { label: "Inserito fuori casa", color: "var(--inim-armed)", icon: "mdi:shield-lock" },
  armed_home: { label: "Inserito in casa", color: "var(--inim-partial)", icon: "mdi:shield-home" },
  armed_night: { label: "Inserito notte", color: "#7e88d6", icon: "mdi:shield-moon" },
  armed_vacation: { label: "Inserito vacanza", color: "#26a69a", icon: "mdi:shield-airplane" },
  armed_custom_bypass: { label: "Inserito con esclusioni", color: "var(--inim-partial)", icon: "mdi:shield-half-full" },
  arming: { label: "In inserimento…", color: "var(--inim-partial)", icon: "mdi:shield-sync" },
  pending: { label: "In attesa…", color: "var(--inim-partial)", icon: "mdi:shield-alert-outline" },
  disarming: { label: "In disinserimento…", color: "var(--inim-partial)", icon: "mdi:shield-sync" },
  triggered: { label: "ALLARME", color: "var(--inim-alarm)", icon: "mdi:bell-ring" },
};
const ACTIONS = [
  { service: "alarm_arm_away", state: "armed_away", feature: 2, label: "Fuori casa", icon: "mdi:shield-lock", color: "var(--inim-armed)" },
  { service: "alarm_arm_home", state: "armed_home", feature: 1, label: "In casa", icon: "mdi:shield-home", color: "var(--inim-partial)" },
  { service: "alarm_arm_night", state: "armed_night", feature: 4, label: "Notte", icon: "mdi:shield-moon", color: "#7e88d6" },
  { service: "alarm_arm_vacation", state: "armed_vacation", feature: 32, label: "Vacanza", icon: "mdi:shield-airplane", color: "#26a69a" },
];
const ARMING = {
  disarmed: "Disinserito", arm_away: "Inserito totale", arm_stay: "Inserito parziale",
  arm_instant: "Inserito istantaneo",
};
const AREA_STATE = { ok: "Regolare", alarm: "Allarme", tamper: "Sabotaggio" };
// panel log: icon, colour and "important" flag from the event text
const EVENT_KINDS = [
  [/sabot|manomiss/i, "mdi:shield-alert", "var(--inim-alarm)", true],
  [/^fine allarme|ripristino/i, "mdi:check-circle-outline", "var(--inim-ok)", false],
  [/allarme|panico|rapina|aggress/i, "mdi:bell-ring", "var(--inim-alarm)", true],
  [/guasto|mancanza|batteria|rete|fusibile/i, "mdi:alert", "var(--inim-partial)", true],
  [/disins/i, "mdi:shield-off-outline", "var(--inim-ok)", false],
  [/ins\.|inserim|inserit/i, "mdi:shield-lock", "var(--inim-armed)", false],
  [/esclus/i, "mdi:minus-circle-outline", "var(--secondary-text-color)", false],
  [/timer/i, "mdi:timer-outline", "var(--primary-color)", false],
  [/scenario/i, "mdi:palette-outline", "#7e88d6", false],
];
// zone/area icon from its name (Italian installers' usual words)
const NAME_ICONS = [
  [/scur|tapp|persian|tenda|avvolg/i, "mdi:window-shutter", "mdi:window-shutter-open"],
  [/fin|vasist|lucern|velux|vetr/i, "mdi:window-closed-variant", "mdi:window-open-variant"],
  [/garage|basculan|box|autorim/i, "mdi:garage", "mdi:garage-open"],
  [/cancell|carraio|pedonal/i, "mdi:gate", "mdi:gate-open"],
  [/allag|acqua|galleggi/i, "mdi:water-alert", "mdi:water-alert"],
  [/fumo|gas|incend/i, "mdi:smoke-detector", "mdi:smoke-detector-alert"],
  [/sirena|tamper|sabot/i, "mdi:alarm-light-outline", "mdi:alarm-light"],
  [/help|soccor|panico|rapina/i, "mdi:lifebuoy", "mdi:lifebuoy"],
  [/^vol|volum|pir\b|movim|radar|ir\b/i, "mdi:motion-sensor", "mdi:motion-sensor"],
  [/^est|estern|perimetr|barrier|recinz/i, "mdi:fence", "mdi:fence"],
  [/porta|portone|ingress|blindat|uscio/i, "mdi:door-closed", "mdi:door-open"],
];
const nameIcon = (name, open, fallback = "mdi:door") => {
  const k = NAME_ICONS.find(([re]) => re.test(name || ""));
  return k ? (open ? k[2] : k[1]) : (open ? "mdi:door-open" : fallback);
};

// zone icon: from its name, or the same simple circle for every zone (a choice of the user)
let SIMPLE_ZONE_ICONS = false;
const zoneIcon = (name, open) => SIMPLE_ZONE_ICONS ? (open ? "mdi:circle" : "mdi:circle-outline") : nameIcon(name, open);

// output icon from its name: [pattern, off, on]
const OUTPUT_ICONS = [
  [/fari|faro|spot/i, "mdi:spotlight", "mdi:spotlight-beam"],
  [/luc[ei]|lamp|led|illumin|plafon|applique/i, "mdi:lightbulb-outline", "mdi:lightbulb-on"],
  [/sirena|lampeggiant/i, "mdi:alarm-light-outline", "mdi:alarm-light"],
  [/garage|basculan|box|autorim/i, "mdi:garage", "mdi:garage-open"],
  [/cancell|carraio|pedonal/i, "mdi:gate", "mdi:gate-open"],
  [/\bchiud|chiusura.*(zip|tend|tapp|scur)|zip.*chiud/i, "mdi:roller-shade-closed", "mdi:roller-shade-closed"],
  [/\bapri|zip|tend|tapp|scur|persian|avvolg/i, "mdi:roller-shade", "mdi:roller-shade"],
  [/chiusura casa|chiudi casa/i, "mdi:home-lock", "mdi:home-lock"],
  [/apertura casa|apri casa/i, "mdi:home-export-outline", "mdi:home-export-outline"],
  [/stato impianto|allarme|impianto/i, "mdi:shield-outline", "mdi:shield-check"],
  [/timer|orologio|programm/i, "mdi:timer-outline", "mdi:timer"],
  [/irrig|sprinkl/i, "mdi:sprinkler", "mdi:sprinkler-variant"],
  [/pomp/i, "mdi:pump-off", "mdi:pump"],
  [/riscald|caldaia|termo|radiator/i, "mdi:radiator-off", "mdi:radiator"],
  [/clima|condiz|split/i, "mdi:air-conditioner", "mdi:air-conditioner"],
  [/citofon|campanel|suoner/i, "mdi:bell-outline", "mdi:bell-ring"],
  [/presa|spina/i, "mdi:power-socket-eu", "mdi:power-socket-eu"],
  // last: "Luce giardino", "Irrigazione giardino" are caught above
  [/giardino|portone/i, "mdi:gate", "mdi:gate-open"],
];
const outputIcon = (name, entityId, isOn) => {
  const k = OUTPUT_ICONS.find(([re]) => re.test(name || ""));
  if (k) return isOn ? k[2] : k[1];
  if (entityId.startsWith("light.")) return isOn ? "mdi:lightbulb-on" : "mdi:lightbulb-outline";
  return isOn ? "mdi:toggle-switch" : "mdi:toggle-switch-off-outline";
};

// device drawings for the Periferiche tab (our own, line style, follow the theme colours)
const PERIPH_SVG = {
  keypad: `<rect x="9" y="4" width="22" height="32" rx="3"/><rect x="13" y="8" width="14" height="8" rx="1" class="f"/><circle cx="15" cy="21" r="1.3" class="d"/><circle cx="20" cy="21" r="1.3" class="d"/><circle cx="25" cy="21" r="1.3" class="d"/><circle cx="15" cy="26" r="1.3" class="d"/><circle cx="20" cy="26" r="1.3" class="d"/><circle cx="25" cy="26" r="1.3" class="d"/><circle cx="15" cy="31" r="1.3" class="d"/><circle cx="20" cy="31" r="1.3" class="d"/><circle cx="25" cy="31" r="1.3" class="d"/>`,
  expansion: `<rect x="4" y="10" width="32" height="20" rx="2"/><path d="M8 30v4M14 30v4M20 30v4M26 30v4M32 30v4"/><rect x="9" y="15" width="10" height="7" rx="1" class="f"/><circle cx="27" cy="18" r="2" class="d"/>`,
  domotic: `<rect x="6" y="5" width="28" height="5" rx="1.5"/><path d="M9 10v18h22V10"/><path d="M9 15h22M9 20h22M9 25h22" class="t"/><path d="M20 28v4"/><circle cx="20" cy="34" r="1.6" class="d"/>`,
  siren: `<path d="M12 6h16l3 22H9z"/><rect x="6" y="28" width="28" height="6" rx="2"/><circle cx="20" cy="16" r="4" class="f"/><path d="M33 9l3-2M34 15h3M7 9L4 7M6 15H3" class="t"/>`,
  isolator: `<rect x="6" y="9" width="28" height="22" rx="2"/><path d="M2 20h8M30 20h8"/><path d="M14 20h4l3-4" /><path d="M23 20h3"/><circle cx="29" cy="13" r="1.6" class="d"/>`,
  reader: `<rect x="11" y="5" width="18" height="30" rx="3"/><path d="M16 14a6 6 0 0 1 8 0M14 11a9 9 0 0 1 12 0M18 17a3 3 0 0 1 4 0" class="t"/><circle cx="20" cy="27" r="2" class="d"/>`,
  probe: `<rect x="10" y="6" width="20" height="28" rx="3"/><path d="M20 12v12" /><circle cx="20" cy="26" r="3" class="f"/><path d="M24 13h2M24 17h2M24 21h2" class="t"/>`,
  nexus: `<rect x="8" y="12" width="24" height="22" rx="2"/><path d="M26 12V4"/><circle cx="26" cy="4" r="1.5" class="d"/><path d="M13 28v-3M17 28v-6M21 28v-9M25 28v-12" class="t"/>`,
};
const PERIPH_KINDS = [
  ["keypad", "Tastiere", "Tastiera"], ["expansion", "Espansioni", "Espansione"], ["domotic", "Moduli domotici", "Modulo"],
  ["probe", "Sonde di temperatura", "Sonda"],
  ["siren", "Sirene", "Sirena"], ["isolator", "Isolatori", "Isolatore"], ["reader", "Lettori", "Lettore"], ["nexus", "Nexus", "Nexus"],
];
const periphSvg = (kind) => `<svg class="pico" viewBox="0 0 40 40" aria-hidden="true">${PERIPH_SVG[kind] || PERIPH_SVG.expansion}</svg>`;

// filters of the event list: what each one keeps (the log's own wording)
const EVENT_FILTERS = [
  ["all", "Tutti", null],
  ["alarm", "Allarmi", /allarme|sabot|manomiss|panico|rapina|aggress/i],
  ["fault", "Guasti", /guasto|mancanza|batteria|rete|fusibile/i],
  ["arm", "Inserimenti", /ins\.|inserim|inserit|disins/i],
  ["timer", "Timer", /timer/i],
  ["scen", "Scenari", /scenario/i],
  ["byp", "Esclusioni", /esclus/i],
];
const eventKind = (type) => {
  const k = EVENT_KINDS.find(([re]) => re.test(type || ""));
  return k ? { icon: k[1], color: k[2], important: k[3] } : { icon: "mdi:information-outline", color: "var(--secondary-text-color)", important: false };
};

// texts are written in Italian; other languages get English
const EN = {
  "Usata da": "Used by",
  "Non usata da scenari, uscite o scorciatoie": "Not used by scenarios, outputs or shortcuts",
  "Scorciatoia": "Shortcut",
  "Collegamento sospeso": "Connection suspended",
  "Centrale in programmazione": "Panel being programmed",
  "Centrale non raggiungibile": "Panel not reachable",
  "La centrale non risponde in questo momento, per esempio perché Prime/STUDIO è collegato o la connessione è appena caduta.": "The panel is not answering right now, for example because Prime/STUDIO is connected or the connection just dropped.",
  "Riprovo da solo tra poco…": "Trying again shortly…",
  "Letture e comandi sono fermi finché il collegamento non riprende.": "Reads and commands are on hold until the link resumes.",
  "fino alle": "until",
  "Collegamento con la centrale sospeso": "Connection with the panel suspended",
  "I valori mostrati sono gli ultimi letti e i comandi non vengono inviati.": "The values shown are the last ones read and commands are not sent.",
  "Riprendi": "Resume",
  "Collegamento con la centrale": "Connection with the panel",
  "Prima di programmare o aggiornare la centrale, sospendi il collegamento: l'integrazione smette di leggere e di comandare la centrale e riprende da sola dopo il tempo scelto.": "Before programming or updating the panel, suspend the connection: the integration stops reading and commanding the panel, and resumes by itself after the time chosen.",
  "Sospendi": "Suspend",
  "Riprende dopo": "Resumes after",
  "15 minuti": "15 minutes",
  "30 minuti": "30 minutes",
  "1 ora": "1 hour",
  "2 ore": "2 hours",
  "4 ore": "4 hours",
  "8 ore": "8 hours",
  "Sospendi collegamento": "Suspend connection",
  "Sospendere il collegamento con la centrale? Finché è sospeso l'allarme non viene controllato da Home Assistant.": "Suspend the connection with the panel? While it is suspended Home Assistant does not watch the alarm.",
  "Salvaschermo": "Screensaver",
  "Per il tablet a parete: dopo 2 minuti senza tocchi torna alla Dashboard, dopo 5 lo schermo diventa nero con l'orologio e lo stato dell'allarme.": "For a wall tablet: after 2 minutes without a touch it goes back to the Dashboard, after 5 the screen goes black with the clock and the alarm state.",
  "Icone semplici per le zone": "Simple zone icons",
  "Un cerchio uguale per tutte le zone, invece dell'icona scelta dal nome (porta, finestra, volumetrico...). Vale per il tuo utente.": "The same circle for every zone, instead of the icon chosen from its name (door, window, motion...). For your user.",
  "Esegui inserimenti": "Arm",
  "Ferma allarmi": "Stop alarms",
  "Cancella telefonate": "Clear calls",
  "Cancella memoria": "Clear memory",
  "Attivazione uscita": "Output on",
  "Disattivazione uscita": "Output off",
  "Straordinario": "Overtime",
  "Vai a menu impostazioni": "Settings menu",
  "Informazioni vocali": "Voice info",
  "Ascolto ambiente": "Listen-in",
  "Chiamata citofono": "Intercom call",
  "Menu inserimenti": "Arming menu",
  "Menu gestione allarmi": "Alarm management menu",
  "Menu funzioni vocali": "Voice functions menu",
  "Menu attivazioni": "Activations menu",
  "Menu stato Nexus": "Nexus status menu",
  "Stato aree": "Area status",
  "Menu imposta tastiera": "Keypad settings menu",
  "Menu attivazione zone": "Zone activation menu",
  "Casella vocale": "Voice mailbox",
  "Menu gestione uscite": "Output management menu",
  "Abilitazione risponditore": "Answering machine",
  "Attiva scenario uscite": "Output scenario",
  "Abilitazione codici": "Enable codes",
  "Abilitazione chiavi": "Enable keys",
  "Abilitazione timer": "Enable timers",
  "Attivazione auto-inserimenti": "Auto-arming",
  "Registro eventi": "Event log",
  "Registro allarmi": "Alarm log",
  "Registro guasti": "Fault log",
  "Registro inserimenti": "Arming log",
  "Stato impianto": "System status",
  "Stato zone": "Zone status",
  "Cambio codice PIN": "Change PIN",
  "Ora/Data": "Time/Date",
  "Visualizzazione guasti": "View faults",
  "Menu termostato": "Thermostat menu",
  "Panico": "Panic",
  "accesa": "on",
  "spenta": "off",
  "Icone": "Icons",
  "Icona": "Icon",
  "Icone non lette": "Icons not read",
  "Lettura delle icone…": "Reading the icons…",
  "Le icone che la centrale mostra sulle tastiere. Toccane una per ridisegnarla: viene scritta nella centrale quando premi Salva.": "The icons the panel shows on the keypads. Tap one to redraw it: it is written to the panel when you press Save.",
  "Tocca un pixel per accenderlo o spegnerlo; trascina per disegnare. A destra l'icona in grande e come la vedi sulla tastiera.": "Tap a pixel to turn it on or off; drag to draw. On the right, the icon enlarged and as the keypad shows it.",
  "Icona salvata nella centrale": "Icon saved to the panel",
  "Svuota": "Clear",
  "Inverti": "Invert",
  "Specchia": "Mirror",
  "Manuale": "Manual",
  "Giornaliero": "Daily",
  "Settimanale": "Weekly",
  "Antigelo": "Antifreeze",
  "Impostata": "Set to",
  "Raffrescamento": "Cooling",
  "Riscaldamento": "Heating",
  "Modalità": "Mode",
  "Stagione": "Season",
  "Inverno": "Winter",
  "Estate": "Summer",
  "Temperatura manuale": "Manual temperature",
  "In uso adesso": "In use now",
  "Usata in modalità manuale": "Used in manual mode",
  "Programma orario": "Hourly program",
  "In uso": "In use",
  "tocca o trascina sulle ore": "tap or drag over the hours",
  "Tutto il giorno": "All day",
  "Copia su tutta la settimana": "Copy to the whole week",
  "Copia da lunedì a venerdì": "Copy Monday to Friday",
  "Copia sul giornaliero": "Copy to the daily program",
  "Modifiche da salvare": "Unsaved changes",
  "Copiato": "Copied",
  "Walk test": "Walk test", "Walk test in corso": "Walk test running",
  "Termina": "End", "Scattate": "Tripped", "Mancanti": "Missing", "Provate": "Tested", "su": "of",
  "Tutte le zone sono state provate": "Every zone has been tested", "Cronologia": "History", "Apri le zone una alla volta": "Open the zones one at a time", "Nessun movimento nelle ultime 24 ore": "No changes in the last 24 hours", "ultime 24 ore": "last 24 hours", "dal via del test": "since the test started", "Oggi": "Today", "Ieri": "Yesterday", "Conferma": "Confirm", "aperta": "open", "chiusa": "closed", "Copia": "Copy", "Copia non riuscita": "Copy failed",
  "Programma salvato": "Program saved",
  "Disinserito": "Disarmed",
  "Inserito fuori casa": "Armed away",
  "Inserito in casa": "Armed home",
  "Inserito notte": "Armed night",
  "Inserito vacanza": "Armed vacation",
  "Inserito con esclusioni": "Armed with bypass",
  "In inserimento…": "Arming…",
  "In attesa…": "Pending…",
  "In disinserimento…": "Disarming…",
  "ALLARME": "ALARM",
  "Non disponibile": "Unavailable",
  "Fuori casa": "Away",
  "In casa": "Home",
  "Notte": "Night",
  "Vacanza": "Vacation",
  "Disinserisci": "Disarm",
  "Inserisci": "Arm",
  "Apri": "Open",
  "Posizione sconosciuta": "Position unknown",
  "Altre impostazioni": "More settings",
  "Inserito totale": "Armed away",
  "Inserito parziale": "Armed home",
  "Inserito istantaneo": "Armed instant",
  "Regolare": "Normal",
  "Allarme": "Alarm",
  "Sabotaggio": "Tamper",
  "zona aperta": "open zone",
  "zone aperte": "open zones",
  "esclusa": "bypassed",
  "escluse": "bypassed",
  "memoria": "memory",
  "memorie": "memories",
  "guasto": "fault",
  "guasti": "faults",
  "Tutto regolare": "All clear",
  "Caricamento…": "Loading…",
  "Impossibile leggere le entità dell'integrazione.": "Cannot read the integration's entities.",
  "Nessuna centrale Inim configurata.": "No Inim panel configured.",
  "Nessun inserimento configurato. Impostali in Opzioni → Pannello allarme.": "No arming modes configured. Set them in Options → Alarm panel.",
  "Codice per": "Code to",
  "inserire": "arm",
  "disinserire": "disarm",
  "Annulla": "Cancel",
  "Aree": "Areas",
  "Cancella memoria": "Clear memory",
  "Zone aperte": "Open zones",
  "Memorie di allarme": "Alarm memories", "Memorie di sabotaggio": "Tamper memories", "memoria sabotaggio": "tamper memory", "sabotaggio in corso": "tampering in progress", "Sabotaggio in corso": "Tampering in progress",
  "Cancella tutte le memorie": "Clear all memories",
  "Zone escluse": "Bypassed zones",
  "Includi tutte": "Unbypass all",
  "Guasti": "Faults",
  "Cancella memorie": "Clear memories",
  "Memorie guasti": "Fault memories",
  "in corso": "ongoing",
  "Tocca di nuovo per confermare": "Tap again to confirm",
  "finito": "over",
  "nessuna zona aperta": "no open zones",
  "nessuna memoria": "no memories",
  "nessuna esclusione": "no bypassed zones",
  "nessun guasto": "no faults",
  "Uscite": "Outputs",
  "Tapparelle": "Shutters",
  "Su": "Up",
  "Giù": "Down",
  "Acceso": "On",
  "Spento": "Off",
  "Invio…": "Sending…",
  "Aperta": "Open",
  "Chiusa": "Closed",
  "In apertura…": "Opening…",
  "In chiusura…": "Closing…",
  "Escludi": "Bypass",
  "Includi": "Unbypass",
  "Esclusa": "Bypassed",
  "Tutte": "All",
  "Aperte": "Open",
  "Escluse": "Bypassed",
  "Memorie": "Memories",
  "Recenti": "Recent",
  "Nessuna zona": "No zones",
  "Zone": "Zones",
  "Termostati": "Thermostats",
  "Attivo ora": "Active now",
  "Tramonto": "Sunset",
  "Alba": "Sunrise",
  "Nessun orario": "No times set",
  "Modifica orari": "Edit times",
  "Eccezioni": "Exceptions",
  "eccezioni": "exceptions",
  "spento": "off",
  "periodo dal / al, con i suoi orari (vuoti = spento)": "from / to, with their own times (empty = off)",
  "gg/mm": "dd/mm",
  "Elimina": "Delete",
  "Aggiungi eccezione": "Add exception",
  "Le date delle eccezioni vanno scritte gg/mm": "Exception dates as dd/mm",
  "Ordinario": "Ordinary",
  "Astronomico": "Astronomical",
  "Si accende al tramonto": "On at sunset",
  "Si spegne all'alba": "Off at sunrise",
  "Minuti di scostamento: positivo = dopo, negativo = prima.": "Offset in minutes: positive = after, negative = before.",
  "Preferite": "Favourites",
  "Accese": "On",
  "Entrambe": "Both",
  "Nessuna uscita accesa": "No output is on",
  "Nessuna uscita tra i preferiti": "No favourite outputs",
  "Lunedì": "Monday", "Martedì": "Tuesday", "Mercoledì": "Wednesday", "Giovedì": "Thursday", "Venerdì": "Friday", "Sabato": "Saturday", "Domenica": "Sunday",
  "Fascia": "Slot",
  "Copia gli orari del lunedì": "Copy Monday's times",
  "da martedì a venerdì": "to Tuesday–Friday",
  "su tutta la settimana": "to the whole week",
  "Salva": "Save",
  "Salvataggio…": "Saving…",
  "Orari salvati": "Times saved",
  "Nessuna modifica": "No changes",
  "Ogni fascia vuole ON e OFF": "Each slot needs ON and OFF",
  "Lun": "Mon", "Mar": "Tue", "Mer": "Wed", "Gio": "Thu", "Ven": "Fri", "Sab": "Sat", "Dom": "Sun",
  "Non attivo": "Not active",
  "Abilitato": "Enabled",
  "Disabilitato": "Disabled",
  "abilita": "enable",
  "disabilita": "disable",
  "Radio": "Radio",
  "Terminali": "Terminals",
  "Scegli con la stella, nelle schede <b>Uscite</b> e <b>Termostati</b>, cosa mostrare qui.": "Pick with the star, in the <b>Outputs</b> and <b>Thermostats</b> tabs, what to show here.",
  "Scegli dalla scheda <b>Uscite</b>, con la stella, quali uscite e tapparelle mostrare qui.": "Pick in the <b>Outputs</b> tab, with the star, which outputs and shutters to show here.",
  "Le uscite con la stella compaiono anche nella <b>Dashboard</b>.": "Starred outputs are also shown on the <b>Dashboard</b>.",
  "Mostra nella Dashboard": "Show on the Dashboard",
  "Riordina": "Reorder",
  "Piantina": "Floor plan",
  "Aggiungi un piano": "Add a floor",
  "Carica la piantina": "Upload the floor plan",
  "Carica un'immagine della casa (una foto o una pianta per piano) e trascina le zone al loro posto.": "Upload a picture of the house (a photo or a plan per floor) and drag the zones where they are.",
  "Solo un amministratore può caricare la piantina.": "Only an administrator can upload the floor plan.",
  "Rinomina": "Rename",
  "Elimina piano": "Delete floor",
  "Salva": "Save",
  "Modifica": "Edit",
  "Trascina le zone sulla piantina. Per togliere una zona, trascinala fuori.": "Drag the zones onto the plan. To remove one, drag it out.",
  "Tutte le zone sono sulla piantina.": "All the zones are on the plan.",
  "Piano": "Floor",
  "Telecamere: in caso d'allarme compare quella più vicina alla zona.": "Cameras: on an alarm, the one closest to the zone is shown.",
  "Tutte le telecamere sono sulla piantina.": "All the cameras are on the plan.",
  "Immagine non valida": "Invalid image",
  "Nome del piano": "Floor name",
  "Piantina salvata": "Floor plan saved",
  "Un piano alla volta": "One floor at a time",
  "Un piano grande e gli altri piccoli": "One big floor and the others small",
  "Tutti i piani insieme": "All floors together",
  "Vista 3D dei piani": "3D view of the floors",
  "Tutti i piani": "All floors",
  "Apri in 2D": "Open in 2D",
  "Sposta prima": "Move earlier",
  "Sposta dopo": "Move later",
  "Piantina non salvata": "Floor plan not saved",
  "Telecamere": "Cameras",
  "Telecamere da usare": "Cameras to use",
  "Nessuna telecamera abilitata: sceglile dall'elenco.": "No camera enabled: pick them from the list.",
  "Scelta non salvata": "Choice not saved",
  "Le telecamere con la stella compaiono anche nella <b>Dashboard</b> e nella schermata d'allarme.": "Starred cameras are also shown on the <b>Dashboard</b> and on the alarm screen.",
  "Ultimi 7 giorni": "Last 7 days", "Casa": "House",
  "Tocca una barra per vedere orari e chi.": "Tap a bar to see times and who.",
  "Inserimento non riuscito: zone aperte": "Arming failed: open zones",
  "Escludi e riprova": "Exclude and retry",
  "Centrale": "Panel",
  "Stato": "Status",
  "Batteria": "Battery",
  "Alimentatore": "Power supply",
  "Su batteria": "On battery", "Batteria non presente": "No battery",
  "In carica": "Charging",
  "A riposo": "Idle",
  "Tensione": "Voltage",
  "Erogata": "Draw",
  "Carica": "Charge",
  "Temperatura": "Temperature",
  "Resistenza interna": "Internal resistance",
  "Uscita": "Output",
  "Corrente": "Current",
  "Switching": "Switching",
  "Caricabatterie": "Charger",
  "Diodo": "Diode",
  "Ancora pochi dati": "Not enough data yet",
  "Morsettiera": "Wiring", "Modulo domotico": "Home automation module",
  "Terminali virtuali": "Virtual terminals", "Pulsante 1": "Button 1", "Pulsante 2": "Button 2", "allarme": "alarm", "riposo": "rest",
  "Uscita programmata nella centrale ma non in Home Assistant": "Output programmed in the panel but not in Home Assistant",
  "non in HA": "not in HA", "Altri": "Others", "Scomparsa": "Missing",
  "Uscita programmata nella centrale ma non in Home Assistant: l'utente scelto in «Utente per le uscite» non la può comandare.": "Output programmed in the panel but not in Home Assistant: the user chosen in «Output user» cannot operate it.", "Uscite della centrale": "Panel outputs", "Blocco": "Block",
  "Nessun problema": "No problems",
  "Tasti F dopo il PIN": "F keys after the PIN",
  "Pannello": "Panel", "Ora il pannello è solo per gli amministratori (opzioni dell'integrazione).": "The panel is now for administrators only (integration options).", "Pannello non disponibile per questo utente.": "The panel is not available for this user.",
  "Senza «Pannello» la persona non vede niente del pannello. Senza «Dashboard» non può inserire né disinserire dal pannello e lo apre sulla prima scheda che ha. Gli amministratori vedono sempre pannello e Dashboard.": "Without «Panel» the person sees nothing of the panel. Without «Dashboard» they cannot arm or disarm from the panel and it opens on their first tab. Administrators always see the panel and the Dashboard.", "Tasti F": "F keys",
  "Periferiche": "Peripherals", "Tastiere": "Keypads", "Tastiera": "Keypad", "Espansioni": "Expansions", "Espansione": "Expansion",
  "Moduli domotici": "Home automation modules", "Modulo": "Module", "Sonde di temperatura": "Temperature probes", "Sonda": "Probe", "Sirene": "Sirens", "Sirena": "Siren",
  "Isolatori": "Isolators", "Isolatore": "Isolator", "Lettori": "Readers", "Lettore": "Reader",
  "Linea isolata": "Line isolated", "Guasto": "Fault", "Rete": "Network", "Credito": "Credit", "Anomalia": "Fault", "Segnale": "Signal", "Operatore": "Operator",
  "periferiche": "peripherals", "Aggiorna": "Refresh", "Lettura delle periferiche…": "Reading the peripherals…",
  "Periferiche non lette": "Peripherals not read", "Nessuna periferica sul bus": "No peripherals on the bus",
  "Funzione": "Function", "Avvolgibile": "Shutter", "Luce": "Light", "Generica": "Generic", "Funzionamento": "Operation",
  "Tapparella Smart": "Smart shutter", "1 pulsante e 1 relè": "1 button and 1 relay", "2 pulsanti e 2 relè": "2 buttons and 2 relays",
  "Tempi": "Times", "Salita": "Up", "Discesa": "Down", "Tempo aggiuntivo": "Extra time", "Comandi SMS": "SMS commands",
  "Inserimento": "Arming", "Attiva uscita": "Turn on output", "Ferma allarmi": "Stop alarms", "Cancella telefonate": "Cancel calls",
  "problema": "problem",
  "problemi": "problems",
  "controlli": "checks",
  "Inserito": "Armed",
  "Inserimento in corso…": "Arming…",
  "Esclusione zone…": "Excluding zones…",
  "Inserimento non riuscito": "Arming failed",
  "La centrale non ha confermato": "The panel did not confirm",
  "Tieni premuto una modalità per inserire": "Press and hold a mode to arm",
  "Chiudi": "Close",
  "Zone non trovate": "Zones not found",
  "Esclusione di": "Excluding",
  "zona": "zone",
  "zone": "zones",
  "Fatto": "Done",
  "Ultime 24 ore": "Last 24 hours",
  "Temperature, ultime 24 ore": "Temperatures, last 24 hours",
  "I termostati con la stella compaiono anche nella <b>Dashboard</b>.": "Starred thermostats are also shown on the <b>Dashboard</b>.",
  "Terminali non a riposo": "Terminals not at rest",
  "Terminali sabotati": "Tampered terminals",
  "Bilanciamento": "Balancing",
  "Soglie": "Thresholds",
  "Normalmente aperto": "Normally open",
  "Normalmente chiuso": "Normally closed",
  "Bilanciato": "Single balancing",
  "Doppio bilanciamento": "Double balancing",
  "Zona doppia": "Double zone",
  "Zona doppia con EOL": "Double zone with EOL",
  "Personalizzato": "Custom",
  "Nessun sabotaggio sui terminali": "No tampering on the terminals",
  "terminale con la zona aperta": "terminal with its zone open",
  "terminali con la zona aperta": "terminals with their zone open",
  "Tutti i terminali a riposo": "All terminals at rest",
  "Card non disponibile": "Card not available",
  "Ultimi eventi": "Latest events",
  "Vedi tutti": "See all", "Lettura del registro…": "Reading the log…", "Altri eventi…": "More events…", "Fine del registro": "End of the log", "Eventi dal": "Events since", "Fine del periodo": "End of the period", "Nessun evento in questo periodo": "No events in this period", "Dal": "From", "Al": "To", "Togli le date": "Clear the dates", "Ricerca degli eventi…": "Looking for the events…",
  "Cerca più indietro": "Search further back", "Registro non letto": "Log not read", "Oggi": "Today", "Ieri": "Yesterday",
  "Tutti": "All",
  "Allarmi": "Alarms",
  "Inserimenti": "Arming", "Timer": "Timers", "Scenari": "Scenarios", "Esclusioni": "Bypasses",
  "Nessun evento di questo tipo nel registro": "No event of this kind in the log",
  "firmware": "firmware",
  "Scenario": "Scenario",
  "meno di un minuto": "less than a minute",
  "giorno": "day",
  "giorni": "days",
  "da": "for",
  "dalle": "since",
  "dal": "since",
  "Comando inviato": "Command sent",
  "Nessuna risposta dalla centrale": "No answer from the panel",
  "Comando non riuscito": "Command failed",
  "Preferiti non salvati": "Favourites not saved",
  "errore": "error",
  "includi": "unbypass",
  "escludi": "bypass",
  "spegni": "turn off",
  "accendi": "turn on",
  "Nascondi": "Hide",
  "Mostra": "Show",
  "Tieni premuto per confermare": "Hold to confirm",
  "Tieni premuto": "Hold",
  "Nessuna telecamera abilitata.": "No camera enabled.",
  "Al momento dell'allarme": "When it went off",
  "Notifiche": "Notifications",
  "Impostazioni": "Settings",
  "Questo dispositivo": "This device",
  "Quando scatta l'allarme questo schermo suona (utile sui tablet a muro).": "When the alarm goes off this screen sounds (handy on wall tablets).",
  "Schede visibili": "Visible tabs",
  "La Dashboard la vedono tutti; le Impostazioni solo gli amministratori.": "Everyone sees the Dashboard; only admins see the Settings.",
  "Chi riceve cosa": "Who gets what",
  "Telefoni": "Phones",
  "Quando avvisare": "When to notify",
  "Invia una prova": "Send a test",
  "Casa 3D": "3D house",
  "Correggi muri": "Fix the walls",
  "Tocca un muro": "Tap a wall",
  "Muri": "Walls",
  "Anteprima 3D": "3D preview",
  "Trascina un sensore per spostarlo. Il cerchio blu in punta al fascio di un volumetrico lo gira, e allontanandolo o avvicinandolo il fascio si allunga o si accorcia. Per muri, porte e finestre tocca il pulsante qui sopra. Le modifiche valgono dopo Salva.": "Drag a sensor to move it. The blue circle at the tip of a detector's beam turns it, and moving it farther or closer makes the beam longer or shorter. For walls, doors and windows tap the button above. Changes count after Save.",
  "Modifica la casa 3D": "Edit the 3D house",
  "Muri, porte e finestre": "Walls, doors and windows",
  "Vista 3D": "3D view",
  "Le modifiche a questo piano non sono salvate: cambiare piano e perderle?": "The changes to this floor are not saved: change floor and lose them?",
  "Gira": "Turn",
  "Torna a modificare": "Back to editing",
  "Anteprima: le modifiche non sono ancora salvate": "Preview: the changes are not saved yet",
  "Finestre e porte": "Windows and doors",
  "Nuovo muro": "New wall",
  "Nuova stanza": "New room",
  "Nome della stanza": "Room name",
  "Stanza": "Room",
  "Finestre e porte: tocca un muro per mettere una finestra; tocca una finestra per farla porta, poi passaggio, poi toglierla.": "Windows and doors: tap a wall to put a window; tap a window to make it a door, then a passage, then remove it.",
  "Nuovo muro: trascina da un capo all'altro.": "New wall: drag from one end to the other.",
  "Nuova stanza (es. la casetta): trascina da un angolo all'angolo opposto.": "New room (e.g. the shed): drag from one corner to the opposite one.",
  "Stanze rosse": "Red rooms",
  "zone su": "zones of",
  "Le zone spuntate, quando sono aperte, fanno diventare rossa la loro stanza. Una zona in allarme la colora sempre.": "The ticked zones, when open, turn their room red. A zone in alarm always does.",
  "Indietro": "Back",
  "Togli tutti i miei muri": "Remove all my walls",
  "Pulisci pavimento": "Clean the floor",
  "Rimetti immagine": "Picture back",
  "Pulisci pavimento: passa sopra tappeti e mobili da togliere.": "Clean the floor: brush over rugs and furniture to take away.",
  "Importa ArchiFacile": "Import ArchiFacile",
  "Tocca un muro: diventa vetrata, poi sparisce, poi torna muro. Tocca un angolo per mettere o togliere una colonna.": "Tap a wall: it becomes glass, then goes, then is a wall again. Tap a corner to add or remove a column.",
  "Tocca un muro per aggiungere una finestra (azzurra). Toccala ancora: finestra verticale senza scuri (gialla), finestra piccola in alto senza scuri (rosa), portafinestra (viola), porta (marrone), porta blindata (grigio scuro), basculante (blu), passaggio (grigio chiaro), poi sparisce.": "Tap a wall to add a window (light blue). Tap it again: tall window without shutters (yellow), small high window without shutters (pink), French window (purple), door (brown), armoured door (dark grey), up-and-over garage door (blue), opening (light grey), then it goes.",
  "Trascina col dito da un capo all'altro del muro.": "Drag from one end of the wall to the other.",
  "Trascina col dito da un angolo all'angolo opposto della stanza.": "Drag from one corner of the room to the opposite one.",
  "Passa col dito su tappeti e mobili da togliere dal pavimento.": "Brush over rugs and furniture to clear them from the floor.",
  "Passa col dito dove vuoi rivedere la piantina com'era.": "Brush where you want the plan back as it was.",
  "Allinea i muri alla piantina, importa o togli il progetto": "Line the walls up with the plan, import or remove the project",
  "Muro": "Wall", "Vetrata": "Glass wall", "Muro tolto": "Removed wall", "Scala": "Stairs", "Scala a scendere": "Stairs going down", "Colonna": "Column",
  "Piano": "Floor", "Va su": "It goes to", "quando salvi": "when you save",
  "Trascina un sensore per spostarlo. Trascina il cerchio blu per girare il fascio, allungarlo o accorciarlo. Per portarlo su un altro piano scegli il piano accanto al suo nome.": "Drag a sensor to move it. Drag the blue circle to turn its beam, make it longer or shorter. To take it to another floor, pick the floor beside its name.",
  "Zone non ancora su nessun piano: toccane una per metterla al centro di questo piano, poi trascinala.": "Zones on no floor yet: tap one to put it in the middle of this floor, then drag it.",
  "Altro": "More", "Terrazza": "Terrace", "Terrazze": "Terraces", "Ringhiera": "Railing", "Muretto": "Low wall", "Pompeiana": "Pergola", "Finestra verticale": "Tall window", "Finestra piccola": "Small window", "Basculante": "Garage door", "Recinzione": "Fence", "Cancelletto": "Gate", "Cancello carraio": "Driveway gate", "Tocca un tratto per": "Tap a stretch to", "Cambiare tipo": "Change type", "Toglierlo": "Remove it",
  "Rete verde": "Green mesh", "Rete con pali in legno": "Mesh on wooden posts", "Ferro": "Iron", "Staccionata in legno": "Wooden rail fence", "Muretto e ringhiera": "Low wall with railing",
  "Trascina col dito da un capo all'altro della recinzione, un tratto alla volta: i capi si agganciano ai muri e agli altri tratti. Trascina un pallino per allungarla o spostarne un capo, trascina il tratto per spostarlo tutto. Toccando un tratto: con Cambiare tipo passa da rete verde a rete con pali in legno, ferro, staccionata in legno, muretto e ringhiera; con Cancelletto o Cancello carraio lo metti dove tocchi (tocca il cancello per toglierlo); con Toglierlo il tratto sparisce.": "Drag from one end of the fence to the other, one stretch at a time: the ends catch the walls and the other stretches. Drag a dot to make it longer or move one end, drag the stretch to move all of it. Tapping a stretch: with Change type it goes green mesh, mesh on wooden posts, iron, wooden rail fence, low wall with railing; with Gate or Driveway gate you put one where you tap (tap the gate to remove it); with Remove it the stretch goes.",
  "Trascina col dito da un angolo all'altro della terrazza: nasce con la ringhiera sui lati senza muro. Toccala una volta: muretto al posto della ringhiera. Toccala ancora: sparisce. Trascina un angolo per cambiarne la misura. Il pavimento si sceglie in Aspetto.": "Drag from one corner of the terrace to the other: it starts with a railing on the sides without a wall. Tap it once: a low wall instead of the railing. Tap it again: it goes. Drag a corner to resize it. The floor is chosen in Look.",
  "Trascina col dito da un angolo all'altro della pompeiana. Trascina un angolo per cambiarne la misura, tocca la pompeiana per toglierla.": "Drag from one corner of the pergola to the other. Drag a corner to resize it, tap it to remove it.", "Stanze": "Rooms", "Tocca una stanza per cambiarle nome o per cancellarla con i suoi muri.": "Tap a room to rename it or to delete it with its walls.",
  "Nome della stanza (lascia vuoto per cancellarla)": "Room name (leave empty to delete it)", "Cancellare la stanza": "Delete the room", "con i suoi muri?": "with its walls?", "Muri alti": "Tall walls", "Muri bassi": "Low walls", "Anteprima 3D": "3D preview",
  "Pietra chiara": "Light stone", "Marmo bianco": "White marble",
  "Importa progetto": "Import project", "Quale piano importare?": "Which floor to import?",
  "Carica un'immagine della casa (una foto o una pianta per piano), importa il progetto fatto con ArchiFacile o Sweet Home 3D, oppure disegnala da zero. Poi trascina le zone al loro posto.": "Upload a picture of the house (a photo or a plan per floor), import the project made with ArchiFacile or Sweet Home 3D, or draw it from scratch. Then drag the zones where they are.",
  "piano": "floor", "piani": "floors",
  "Disegna da zero": "Draw from scratch", "Salva, poi disegna muri e stanze da Casa 3D con la matita": "Save, then draw walls and rooms from Casa 3D with the pencil",
  "Oppure importa il progetto fatto con ArchiFacile o Sweet Home 3D.": "Or import the project made with ArchiFacile or Sweet Home 3D.",
  "Scale": "Stairs", "Trascina col dito da dove parte la scala a dove arriva (sale in quella direzione). Trascina un angolo per cambiarne la misura. Tocca una scala: diventa a scendere (scura), poi sparisce.": "Drag from where the stairs start to where they arrive (they go up that way). Drag a corner to resize them. Tap stairs: they go down (dark), then they go.",
  "Sensori": "Sensors", "Aspetto": "Look", "Modifica la casa": "Edit the house",
  "Facciata e pavimenti si scelgono sui piani con un progetto: apri Muri, porte e finestre e tocca Trasforma in progetto.": "Facade and floors are chosen on floors with a project: open Walls, doors and windows and tap Turn into a project.",
  "Scuri": "Shutters", "Porte": "Doors", "Porta blindata": "Armoured door", "Marrone": "Brown", "Verde": "Green", "Bianco": "White", "Antracite": "Anthracite",
  "Legno chiaro": "Light wood", "Legno": "Wood", "Noce": "Walnut", "Grigio": "Grey", "Marrone scuro": "Dark brown", "Verde scuro": "Dark green",
  "Piccolo": "Small", "Medio": "Medium", "Grande": "Large",
  "Facciata e pavimenti": "Facade and floors", "Facciata": "Facade", "Parquet chiaro": "Light parquet", "Parquet noce": "Walnut parquet", "Parquet scuro": "Dark parquet",
  "Piastrelle bianche": "White tiles", "Piastrelle beige": "Beige tiles", "Piastrelle grigie": "Grey tiles", "Piastrelle antracite": "Anthracite tiles", "Cemento": "Concrete", "Disegno originale": "Original drawing",
  "Colore dell'area": "Area colour", "Fasci dei sensori di questo piano: trascina il rombo in punta al fascio per girarlo, allungarlo o accorciarlo.": "Sensor beams on this floor: drag the diamond at the tip of a beam to turn it, or make it longer or shorter.",
  "Tipo di sensore": "Sensor type", "con fascio": "with a beam", "Nessun fascio": "No beam",
  "Volumetrico": "Motion detector", "A tenda": "Curtain", "Esterno": "Outdoor",
  "Progetto": "Project",
  "Trascina un sensore per spostarlo. Trascina il cerchio blu per girare il fascio, allungarlo o accorciarlo.": "Drag a sensor to move it. Drag the blue circle to turn the beam, or make it longer or shorter.",
  "Sposta i muri verdi sopra quelli della piantina": "Move the green walls onto the plan's walls",
  "Tocca un muro sulla piantina: prendo tutti i muri di quel colore.": "Tap a wall on the plan: all walls of that colour are taken.",
  "Passa col dito sui muri da togliere.": "Brush over the walls to remove.",
  "Passa col dito dove vuoi tornare ai muri trovati da soli.": "Brush where you want the walls found automatically back.",
  "Blu: muri trovati. Verde: aggiunti. Rosso: tolti.": "Blue: walls found. Green: added. Red: removed.",
  "Trasforma in progetto": "Turn into a project",
  "Per mettere finestre e porte.": "To add windows and doors.",
  "Oppure importa il progetto fatto con ArchiFacile.": "Or import the project made with ArchiFacile.",
  "Nessun muro trovato": "No walls found",
  "Progetto pronto": "Project ready",
  "Progetto ArchiFacile": "ArchiFacile project",
  "muri": "walls",
  "stanze": "rooms",
  "Allinea alla piantina": "Line up with the plan",
  "Sinistra": "Left", "Destra": "Right", "Su": "Up", "Giù": "Down",
  "Più piccolo": "Smaller", "Più grande": "Bigger", "Adatta da solo": "Fit automatically",
  "Togli progetto": "Remove project",
  "Verde: i muri del progetto, con porte (rosso) e finestre (azzurro). Devono cadere sui muri della piantina. Tocca un muro: diventa vetrata (azzurro), poi tolto (tratteggiato), poi di nuovo muro. Tocca un angolo: mette o toglie una colonna (arancione).": "Green: the project's walls, with doors (red) and windows (light blue). They should lie on the plan's walls. Tap a wall: it becomes a glass wall (light blue), then goes (dashed), then is a wall again. Tap a corner: puts or removes a column (orange).",
  "Hai il progetto della casa fatto con ArchiFacile? Importalo: muri, porte e finestre esatti.": "Got the house drawn in ArchiFacile? Import it: exact walls, doors and windows.",
  "Progetto importato": "Project imported",
  "File ArchiFacile non valido": "Not a valid ArchiFacile file", "File del progetto non valido": "Not a valid project file",
  "Colore dei muri": "Wall colour",
  "Solo muri scuri": "Dark walls only",
  "Tocca un muro sulla piantina: verranno presi i muri di quel colore.": "Tap a wall on the plan: the walls of that colour will be taken.",
  "Aggiungi muro": "Add wall",
  "Togli muro": "Remove wall",
  "Automatico": "Automatic",
  "Pennello": "Brush",
  "Temperatura da applicare": "Temperature to apply",
  "Sensibilità muri": "Wall sensitivity",
  "più muri": "more walls",
  "meno muri": "fewer walls",
  "normale": "normal",
  "Blu: muri trovati. Verde: aggiunti da te (trascina da un capo all'altro: viene dritto). Rosso: tolti. Indietro annulla l'ultimo tocco.": "Blue: walls found. Green: added by you (drag from one end to the other: it comes out straight). Red: removed. Back undoes the last touch.",
  "Muri salvati": "Walls saved",
  "Muri non salvati": "Walls not saved",
  "Il 3D non è supportato da questo browser.": "3D is not supported by this browser.",
  "Nessun telefono ha questa notifica attiva": "No phone has this notification on",
  "Silenzia 1 ora": "Silence 1 hour",
  "Silenzia": "Silence",
  "Tutte tranne l'allarme scattato. Utile durante lavori o prove.": "All but the alarm going off. Useful during works or tests.",
  "Riattiva": "Turn back on",
  "Tutte tranne l'allarme scattato, per 1 ora. Utile durante lavori o prove.": "All but the alarm going off, for 1 hour. Handy during works or tests.",
  "Silenzia notifiche": "Silence notifications",
  "Backup": "Backup",
  "Esporta backup (ZIP)": "Export backup (ZIP)",
  "Salva piantine, preferiti, colori, telecamere e le impostazioni dell'integrazione. Utile prima di reinstallare o aggiornare. Non contiene password.": "Saves floor plans, favourites, colours, cameras and the integration settings. Handy before reinstalling or updating. It contains no passwords.",
  "Esporta": "Export",
  "Backup scaricato": "Backup downloaded",
  "Export non riuscito": "Export failed",
  "Backup (ZIP)": "Backup (ZIP)",
  "Ripristina da backup (ZIP)": "Restore from backup (ZIP)",
  "Carica uno ZIP esportato per ripristinare piantine, preferiti, colori, telecamere e impostazioni. Dopo il ripristino serve un riavvio.": "Upload an exported ZIP to restore floor plans, favourites, colours, cameras and settings. A restart is needed afterwards.",
  "Ripristina": "Restore",
  "Ripristinare da questo backup? Le piantine, i preferiti, i colori, le telecamere e le impostazioni verranno sovrascritti. Serve un riavvio dopo.": "Restore from this backup? Floor plans, favourites, colours, cameras and settings will be overwritten. A restart is needed afterwards.",
  "Backup ripristinato": "Backup restored",
  "Riavvia Home Assistant per applicarlo.": "Restart Home Assistant to apply it.",
  "file": "files",
  "Ripristino non riuscito": "Restore failed",
  "errore": "error",
  "Backup centrale": "Panel backup",
  "Fotografia della centrale (TXT)": "Panel snapshot (TXT)",
  "Un file di testo con la configurazione della centrale (zone, aree, uscite, scenari…) da usare per riprogrammarla dopo un reset. In arrivo.": "A text file with the panel configuration (zones, areas, outputs, scenarios…) to reprogram it after a reset. Coming soon.",
  "In arrivo": "Coming soon",
  "Un file di testo con la configurazione della centrale (zone, aree, uscite, scenari…) da usare come promemoria per riprogrammarla dopo un reset. Non contiene codici né PIN.": "A text file with the panel configuration (zones, areas, outputs, scenarios…) as a reminder for re-programming after a reset. It contains no codes or PINs.",
  "Fotografia scaricata": "Snapshot downloaded",
  "Notifiche silenziate fino alle": "Notifications silenced until",
  "Manutenzione": "Maintenance",
  "Suona come un allarme vero, anche col telefono in silenzioso.": "It rings like a real alarm, also with the phone on silent.",
  "Arriva come «🧪 PROVA», anche con le notifiche silenziate. «Tutti» = chi l'ha spuntata; un telefono = solo lui.": "Arrives as «🧪 TEST», also while notifications are silenced. «Everyone» = whoever has it ticked; a phone = only that one.",
  "Tutti quelli abilitati": "Everyone who has it on",
  "Prova notifiche": "Test notifications",
  "Notifica di prova inviata": "Test notification sent",
  "Notifica non inviata": "Notification not sent",
  "Nessun telefono con l'app Home Assistant.": "No phone with the Home Assistant app.",
  "Riavvia Home Assistant per attivare le notifiche.": "Restart Home Assistant to turn notifications on.",
  "Allarme scattato": "Alarm triggered", "Critica, come l'allarme. Di una zona, un'area, la centrale o una periferica.": "Critical, like the alarm. Of a zone, an area, the panel or a device.",
  "Critica: suona anche col telefono in silenzioso. Con la zona e la foto della telecamera.": "Critical: it rings even on silent. With the zone and the camera picture.",
  "Allarme inserito": "Alarm armed",
  "Con la modalità e chi l'ha inserito.": "With the mode and who armed it.",
  "Allarme disinserito": "Alarm disarmed",
  "Con chi l'ha disinserito.": "With who disarmed it.",
  "Guasti e sabotaggi": "Faults and tampering",
  "Mancanza rete, batteria, GSM…": "Power loss, battery, GSM…",
  "Automatica": "Automatic",
  "Nessuna": "None",
  "Telecamera da mostrare in caso d'allarme": "Camera shown on alarm",
  "Automatica: la più vicina alla zona sulla piantina.": "Automatic: the closest one to the zone on the floor plan.",
  "Pressione lunga": "Long press",
  "Stella: anche nella <b>Dashboard</b>": "Star: also on the <b>Dashboard</b>",
  "Manina: si comanda tenendo premuto": "Hand: switched by holding it",
  "Tocca per tornare al pannello": "Tap to go back to the panel",
  "Schermata iniziale": "Start screen",
  "La scheda che si apre aprendo il pannello su questo dispositivo.": "The tab shown when the panel opens on this device.",
  "Ultima scheda usata": "Last tab used",
  "Suono in allarme": "Alarm sound"
  };
let LANG = "it";
const t = (s) => (LANG === "it" ? s : EN[s] ?? s);
const LOCALE = () => (LANG === "it" ? "it-IT" : undefined);

// shutter icon by position and movement (pos: 0 closed … 100 open, dir: +1 opening, -1 closing)
const coverIcon = (pos, dir) => dir > 0 ? "mdi:arrow-up-bold-box-outline" : dir < 0 ? "mdi:arrow-down-bold-box-outline"
  : typeof pos !== "number" ? "mdi:roller-shade" : pos <= 0 ? "mdi:roller-shade-closed" : "mdi:roller-shade";
// ---------- shutter popup: small icon, open / close and the positions on one row ----------
// (HA's own dialog has a huge shutter picture and wraps the positions on two lines)
// a small read-only popup: a title and a list of (label, value) rows
const InimInfoDialog = {
  el: null,
  open(title, rows) {
    if (!this.el) {
      this.el = document.createElement("dialog");
      this.el.className = "inim-idlg";
      document.body.appendChild(this.el);
      this.el.addEventListener("click", (e) => { if (e.target === this.el || e.target.closest("[data-ix]")) this.el.close(); });
    }
    this.el.innerHTML = `<style>
      dialog.inim-idlg { border: none; border-radius: 20px; padding: 16px; width: min(92vw, 420px); max-height: 85vh; box-sizing: border-box;
        background: var(--ha-dialog-surface-background, var(--mdc-theme-surface, var(--primary-background-color, #1c1c1c)));
        color: var(--primary-text-color, #fff); box-shadow: 0 10px 40px rgba(0,0,0,.5); font-family: var(--ha-font-family-body, Roboto, sans-serif); }
      dialog.inim-idlg::backdrop { background: rgba(0,0,0,.55); }
      .inim-idlg .hd { display: flex; align-items: center; justify-content: space-between; font-size: 18px; font-weight: 600; margin-bottom: 8px; }
      .inim-idlg button { all: unset; cursor: pointer; width: 36px; height: 36px; display: grid; place-items: center; border-radius: 50%; color: var(--secondary-text-color, #aaa); }
      .inim-idlg .r { display: flex; justify-content: space-between; gap: 16px; padding: 9px 0; font-size: 14px;
        border-top: 1px solid color-mix(in srgb, var(--primary-text-color, #fff) 10%, transparent); }
      .inim-idlg .r span { color: var(--secondary-text-color, #aaa); }
      .inim-idlg .r b { font-weight: 500; text-align: right; }
      .inim-idlg .r.code span { font-family: var(--code-font-family, monospace); color: var(--primary-text-color, #fff); }
      .inim-idlg .r.code b { color: var(--secondary-text-color, #aaa); font-weight: 400; }
      .inim-idlg .r.item span { color: var(--primary-text-color, #fff); }
    </style><div class="hd"><span>${esc(title)}</span><button data-ix title="${t("Chiudi")}"><ha-icon icon="mdi:close"></ha-icon></button></div>
      ${rows.map(([k, v, cls]) => `<div class="r ${cls || ""}"><span>${esc(k)}</span><b>${esc(v)}</b></div>`).join("")}`;
    if (!this.el.open) { try { this.el.showModal(); } catch (e) { this.el.setAttribute("open", ""); } }
  },
};

const InimCoverDialog = {
  el: null, id: null, hass: null,
  open(hass, id) {
    if (this.el && this.id !== id) this.el.innerHTML = "";   // another shutter: no slide from the old one
    this.hass = hass; this.id = id;
    if (!this.el) {
      this.el = document.createElement("dialog");
      this.el.className = "inim-cdlg";
      document.body.appendChild(this.el);
      this.el.addEventListener("click", (e) => {
        if (e.target === this.el) return this.close();
        const b = e.target.closest("[data-c]");
        if (!b) return;
        const c = b.dataset.c;
        if (c === "x") return this.close();
        if (c === "more") {
          const id = this.id; this.close();
          document.querySelector("home-assistant")?.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: id }, bubbles: true, composed: true }));
          return;
        }
        if (c === "open" || c === "close") this.hass.callService("cover", `${c}_cover`, { entity_id: this.id });
        else this.hass.callService("cover", "set_cover_position", { entity_id: this.id, position: Number(c) });
      });
      this.el.addEventListener("cancel", (e) => { e.preventDefault(); this.close(); });
    }
    this.draw();
    if (!this.el.open) { try { this.el.showModal(); } catch (e) { this.el.setAttribute("open", ""); } }
  },
  update(hass) { if (this.el?.open) { this.hass = hass; this.draw(); } },
  close() { this.el?.close(); this.id = null; },
  draw() {
    const st = this.hass.states[this.id];
    if (!st) return this.close();
    const pos = st.attributes.current_position, known = typeof pos === "number";
    const dir = st.state === "opening" ? 1 : st.state === "closing" ? -1 : 0;
    const sub = dir ? `${t(dir > 0 ? "In apertura…" : "In chiusura…")}${known ? ` ${pos}%` : ""}`
      : !known ? t("Posizione sconosciuta") : pos <= 0 ? t("Chiusa") : pos >= 100 ? t("Aperta") : `${t("Aperta")} ${pos}%`;
    const positions = (st.attributes.positions || ((st.attributes.supported_features || 0) & 4 ? [0, 25, 50, 75, 100] : []));
    const cls = dir ? "mv" : known && pos > 0 ? "open" : "";
    // the little window keeps its shade where it was, then slides it to the new position
    const prevShade = this.el.querySelector(".win .shade")?.style.height;
    const shadeH = `${known ? 100 - pos : 100}%`;
    this.el.innerHTML = `<style>
      dialog.inim-cdlg { border: none; border-radius: 20px; padding: 16px; width: min(92vw, 400px); box-sizing: border-box;
        background: var(--ha-dialog-surface-background, var(--mdc-theme-surface, var(--primary-background-color, #1c1c1c)));
        color: var(--primary-text-color, #fff); box-shadow: 0 10px 40px rgba(0,0,0,.5);
        font-family: var(--ha-font-family-body, Roboto, sans-serif); }
      dialog.inim-cdlg::backdrop { background: rgba(0,0,0,.55); }
      .inim-cdlg .hd { display: flex; align-items: center; gap: 12px; }
      /* a little window: sky behind the glass, the shade comes down from the top */
      .inim-cdlg .win { display: block; position: relative; flex: none; width: 52px; height: 60px; border-radius: 8px; overflow: hidden;
        border: 3px solid color-mix(in srgb, var(--primary-text-color, #fff) 70%, transparent);
        background: linear-gradient(#8fd3ff, #d9f1ff); }
      .inim-cdlg .win::after { content: ""; position: absolute; left: 50%; top: 0; bottom: 0; width: 2px; margin-left: -1px;
        background: color-mix(in srgb, var(--primary-text-color, #fff) 45%, transparent); }
      .inim-cdlg .shade { display: block; position: absolute; left: 0; right: 0; top: 0; z-index: 1; transition: height .55s linear;
        background: repeating-linear-gradient(to bottom, #9aa3ad 0 5px, #7d8691 5px 6px); box-shadow: 0 2px 3px rgba(0,0,0,.35); }
      .inim-cdlg .win.mv { border-color: var(--primary-color, #03a9f4); }
      .inim-cdlg .arr { position: absolute; right: -6px; bottom: -6px; z-index: 2; width: 22px; height: 22px; border-radius: 50%; display: grid; place-items: center;
        background: var(--primary-color, #03a9f4); color: #fff; --mdc-icon-size: 16px; animation: arr 1s ease-in-out infinite; }
      @keyframes arr { 50% { transform: translateY(var(--ay, 3px)); } }
      .inim-cdlg .wrapw { display: block; position: relative; flex: none; }
      .inim-cdlg .nm { font-size: 18px; font-weight: 600; }
      .inim-cdlg .sb { font-size: 13px; color: var(--secondary-text-color, #aaa); }
      .inim-cdlg .mv ~ div .sb, .inim-cdlg .sb.mv { color: var(--primary-color, #03a9f4); }
      .inim-cdlg .tx { flex: 1; min-width: 0; }
      .inim-cdlg button { all: unset; box-sizing: border-box; cursor: pointer; -webkit-tap-highlight-color: transparent; }
      .inim-cdlg .x { width: 36px; height: 36px; display: grid; place-items: center; border-radius: 50%; color: var(--secondary-text-color, #aaa); }
      .inim-cdlg .bar { height: 4px; border-radius: 2px; margin: 14px 0; background: color-mix(in srgb, var(--primary-text-color, #fff) 10%, transparent); overflow: hidden; }
      .inim-cdlg .bar i { display: block; height: 100%; width: ${known ? pos : 0}%; background: ${dir ? "var(--primary-color, #03a9f4)" : "var(--state-cover-open-color, #ff9800)"}; }
      .inim-cdlg .row { display: flex; gap: 8px; }
      .inim-cdlg .row + .row { margin-top: 8px; }
      .inim-cdlg .big { flex: 1; height: 52px; border-radius: 14px; display: flex; align-items: center; justify-content: center; gap: 6px;
        font-size: 15px; font-weight: 500; background: color-mix(in srgb, var(--primary-text-color, #fff) 8%, transparent); }
      .inim-cdlg .big.on { color: var(--primary-color, #03a9f4); background: color-mix(in srgb, var(--primary-color, #03a9f4) 18%, transparent); }
      .inim-cdlg .pos { flex: 1; min-width: 0; height: 40px; border-radius: 999px; display: grid; place-items: center; font-size: 14px;
        background: color-mix(in srgb, var(--primary-text-color, #fff) 8%, transparent); }
      .inim-cdlg .pos.cur { color: #fff; background: var(--state-cover-open-color, #ff9800); }
      .inim-cdlg button:active { background: var(--primary-color, #03a9f4) !important; color: #fff; }
      .inim-cdlg .more { display: block; margin: 14px auto 0; font-size: 13px; color: var(--primary-color, #03a9f4); }
    </style>
    <div class="hd">
      <span class="wrapw"><span class="win ${cls}"><span class="shade" style="height:${prevShade || shadeH}"></span></span>
        ${dir ? `<span class="arr" style="--ay:${dir > 0 ? "-3px" : "3px"}"><ha-icon icon="mdi:arrow-${dir > 0 ? "up" : "down"}"></ha-icon></span>` : ""}</span>
      <div class="tx"><div class="nm">${esc(st.attributes.friendly_name || this.id)}</div><div class="sb ${dir ? "mv" : ""}">${sub}</div></div>
      <button class="x" data-c="x" title="${t("Chiudi")}"><ha-icon icon="mdi:close"></ha-icon></button>
    </div>
    <div class="bar"><i></i></div>
    <div class="row">
      <button class="big ${dir > 0 ? "on" : ""}" data-c="open"><ha-icon icon="mdi:arrow-up"></ha-icon>${t("Apri")}</button>
      <button class="big ${dir < 0 ? "on" : ""}" data-c="close"><ha-icon icon="mdi:arrow-down"></ha-icon>${t("Chiudi")}</button>
    </div>
    ${positions.length ? `<div class="row">${positions.map((p) => `<button class="pos ${known && !dir && pos === p ? "cur" : ""}" data-c="${p}">${p}%</button>`).join("")}</div>` : ""}
    <button class="more" data-c="more">${t("Altre impostazioni")}</button>`;
    const sh = this.el.querySelector(".win .shade");
    if (sh && prevShade && prevShade !== shadeH) requestAnimationFrame(() => requestAnimationFrame(() => { sh.style.height = shadeH; }));
  },
};
// ---------- timer popup: the times of the week, two ON/OFF slots per day ----------
// Kept outside the panel (like the shutter popup) so re-renders do not reset what is typed.
const InimTimerDialog = {
  el: null, hass: null, id: null, no: 0, days: null, saving: false, msg: "",
  open(hass, id, no) {
    this.hass = hass; this.id = id; this.no = no; this.saving = false; this.msg = "";
    const attrs = hass.states[id]?.attributes || {};
    const sched = attrs.schedule || [];
    this.origKind = attrs.sunset_offset !== undefined ? "astro" : "ord";
    this.single = !!attrs.single_times;   // SmartLiving: ON or OFF alone is fine
    this.kind = this.origKind;
    this.origAstro = [attrs.sunset_offset || 0, attrs.sunrise_offset || 0];
    this.astro = [...this.origAstro];
    // exceptions: [from, to, on, off]
    this.origEx = (attrs.exceptions || []).map((e) => [e.from || "", e.to || "", e.on || "", e.off || ""]);
    this.ex = this.origEx.map((e) => [...e]);
    // [[on1, off1, on2, off2] x 7], "" = empty
    this.orig = Array.from({ length: 7 }, (_, d) => {
      const day = sched[d] || [];
      return [day[0]?.[0] || "", day[0]?.[1] || "", day[1]?.[0] || "", day[1]?.[1] || ""];
    });
    this.days = this.orig.map((d) => [...d]);
    if (!this.el) {
      this.el = document.createElement("dialog");
      this.el.className = "inim-tdlg";
      document.body.appendChild(this.el);
      this.el.addEventListener("click", (e) => {
        if (e.target === this.el) return this.close();
        const b = e.target.closest("[data-t]");
        if (!b || this.saving) return;
        const c = b.dataset.t;
        if (c === "x") return this.close();
        if (c === "save") return this.save();
        if (c === "kind") { this.kind = b.dataset.k; this.msg = ""; return this.draw(); }
        if (c === "undo") {
          this.kind = this.origKind; this.astro = [...this.origAstro];
          this.days = this.orig.map((d) => [...d]); this.ex = this.origEx.map((e) => [...e]);
          this.msg = ""; return this.draw();
        }
        if (c === "exadd") { if (this.ex.length < 15) this.ex.push(["", "", "", ""]); return this.draw(); }
        if (c === "exdel") { this.ex.splice(Number(b.dataset.k), 1); return this.draw(); }
        if (c === "clr") { const [d, k] = b.dataset.k.split(":").map(Number); this.days[d][k * 2] = ""; this.days[d][k * 2 + 1] = ""; return this.draw(); }
        if (c === "wk" || c === "all") {
          const src = [...this.days[0]];
          for (let d = 1; d < (c === "wk" ? 5 : 7); d++) this.days[d] = [...src];
          return this.draw();
        }
      });
      this.el.addEventListener("input", (e) => {
        const x = e.target.closest("input[data-x]");
        if (x) { const [r, f] = x.dataset.x.split(":").map(Number); this.ex[r][f] = x.value; return; }
        const n = e.target.closest("input[data-a]");
        if (n) { this.astro[Number(n.dataset.a)] = Math.max(-720, Math.min(720, Math.round(Number(n.value) || 0))); return; }
        const i = e.target.closest("input[data-f]");
        if (!i) return;
        const [d, f] = i.dataset.f.split(":").map(Number);
        this.days[d][f] = i.value;
      });
      this.el.addEventListener("cancel", (e) => { e.preventDefault(); this.close(); });
    }
    this.draw();
    if (!this.el.open) { try { this.el.showModal(); } catch (e) { this.el.setAttribute("open", ""); } }
  },
  close() { this.el?.close(); this.id = null; },
  async save() {
    if (this.kind === "astro") {
      if (this.origKind === "astro" && this.astro.join() === this.origAstro.join()) { this.msg = t("Nessuna modifica"); return this.draw(); }
      return this._send([{ timer: this.no, type: "astronomico", sunset_offset: this.astro[0], sunrise_offset: this.astro[1] }],
        () => { this.origKind = "astro"; this.origAstro = [...this.astro]; });
    }
    // a slot needs both times; only the days that changed are written, the same slots in one call
    for (const d of this.days) for (const k of [0, 1]) if (!this.single && !d[k * 2] !== !d[k * 2 + 1]) { this.msg = t("Ogni fascia vuole ON e OFF"); return this.draw(); }
    const DAYS = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"];
    const groups = new Map();
    this.days.forEach((d, i) => {
      if (d.join() === this.orig[i].join()) return;
      const slots = [0, 1].filter((k) => d[k * 2] || d[k * 2 + 1]).map((k) => `${d[k * 2]}-${d[k * 2 + 1]}`);
      const key = slots.join(",");
      if (!groups.has(key)) groups.set(key, { slots, days: [] });
      groups.get(key).days.push(DAYS[i]);
    });
    const calls = [...groups.values()].map((g) => ({ timer: this.no, days: g.days, slots: g.slots }));
    // the exceptions: all of them at once when something changed
    const dm = /^\s*\d{1,2}\/\d{1,2}\s*$/;
    const exList = this.ex.filter((e) => e.some((v) => v));
    for (const e of exList) {
      if (!dm.test(e[0]) || !dm.test(e[1])) { this.msg = t("Le date delle eccezioni vanno scritte gg/mm"); return this.draw(); }
      if (!this.single && !e[2] !== !e[3]) { this.msg = t("Ogni fascia vuole ON e OFF"); return this.draw(); }
    }
    if (JSON.stringify(exList) !== JSON.stringify(this.origEx)) {
      calls.push({ timer: this.no, exceptions: exList.map((e) => `${e[0].trim()}-${e[1].trim()}${e[2] || e[3] ? ` ${e[2]}-${e[3]}` : ""}`) });
    }
    // from astronomical to ordinary: first the type, then the days
    if (this.origKind === "astro") calls.unshift({ timer: this.no, type: "ordinario" });
    if (!calls.length) { this.msg = t("Nessuna modifica"); return this.draw(); }
    return this._send(calls, () => {
      this.origKind = "ord"; this.orig = this.days.map((d) => [...d]);
      this.ex = exList.map((e) => [...e]); this.origEx = exList.map((e) => [...e]);
    });
  },
  async _send(calls, done) {
    this.saving = true; this.msg = t("Salvataggio…"); this.draw();
    try {
      for (const data of calls) await this.hass.callService("inim_alarm", "set_timer_schedule", data);
      done();
      this.saving = false; this.msg = `✓ ${t("Orari salvati")}`; this.draw();
      setTimeout(() => { if (this.el?.open && !this.saving) this.close(); }, 900);
    } catch (err) {
      this.saving = false; this.msg = `${t("Comando non riuscito")}: ${err?.message || err}`; this.draw();
    }
  },
  draw() {
    const st = this.hass.states[this.id];
    const DAYS = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"];
    const slot = (d, k) => `<div class="sl">
        <input type="time" data-f="${d}:${k * 2}" value="${esc(this.days[d][k * 2])}" aria-label="ON">
        <span>→</span>
        <input type="time" data-f="${d}:${k * 2 + 1}" value="${esc(this.days[d][k * 2 + 1])}" aria-label="OFF">
        <button class="clr" data-t="clr" data-k="${d}:${k}" title="${t("Annulla")}"><ha-icon icon="mdi:close-circle-outline"></ha-icon></button></div>`;
    this.el.innerHTML = `<style>
      dialog.inim-tdlg { border: none; border-radius: 20px; padding: 16px; width: min(94vw, 600px); max-height: 90vh; box-sizing: border-box;
        background: var(--ha-dialog-surface-background, var(--mdc-theme-surface, var(--primary-background-color, #1c1c1c)));
        color: var(--primary-text-color, #fff); box-shadow: 0 10px 40px rgba(0,0,0,.5); font-family: var(--ha-font-family-body, Roboto, sans-serif); }
      dialog.inim-tdlg::backdrop { background: rgba(0,0,0,.55); }
      .inim-tdlg button { all: unset; box-sizing: border-box; cursor: pointer; -webkit-tap-highlight-color: transparent; }
      .inim-tdlg .hd { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
      .inim-tdlg .nm { flex: 1; font-size: 18px; font-weight: 600; }
      .inim-tdlg .x { width: 36px; height: 36px; display: grid; place-items: center; border-radius: 50%; color: var(--secondary-text-color, #aaa); }
      .inim-tdlg .hl { display: grid; grid-template-columns: 92px 1fr 1fr; gap: 8px; font-size: 12px; color: var(--secondary-text-color, #aaa); padding: 0 0 4px; }
      .inim-tdlg .dy { display: grid; grid-template-columns: 92px 1fr 1fr; gap: 8px; align-items: center; padding: 6px 0;
        border-top: 1px solid var(--divider-color, #333); }
      .inim-tdlg .dn { font-size: 14px; font-weight: 500; }
      .inim-tdlg .sl { display: flex; align-items: center; gap: 4px; min-width: 0; }
      .inim-tdlg .sl span { color: var(--secondary-text-color, #aaa); font-size: 12px; }
      .inim-tdlg input[type=time] { min-width: 0; flex: 1; font: inherit; font-size: 14px; padding: 6px 4px; border-radius: 8px;
        border: 1px solid var(--divider-color, #444); background: color-mix(in srgb, var(--primary-text-color, #fff) 5%, transparent);
        color: var(--primary-text-color, #fff); color-scheme: light dark; text-align: center; }
      .inim-tdlg input[type=time]::-webkit-calendar-picker-indicator { display: none; }
      .inim-tdlg .clr { color: var(--secondary-text-color, #aaa); --mdc-icon-size: 18px; display: grid; place-items: center; }
      .inim-tdlg .cp { display: flex; gap: 8px; margin: 12px 0; flex-wrap: wrap; }
      .inim-tdlg .cpl { font-size: 13px; color: var(--secondary-text-color, #aaa); align-self: center; }
      .inim-tdlg .chip { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; border-radius: 999px; font-size: 13px; font-weight: 500;
        cursor: pointer; color: var(--primary-color, #03a9f4); border: 1px solid var(--primary-color, #03a9f4);
        background: color-mix(in srgb, var(--primary-color, #03a9f4) 12%, transparent); transition: background .15s; }
      .inim-tdlg .chip:hover { background: color-mix(in srgb, var(--primary-color, #03a9f4) 24%, transparent); }
      .inim-tdlg .chip:active { transform: scale(.97); }
      .inim-tdlg .ft { display: flex; align-items: center; gap: 10px; }
      .inim-tdlg .msg { flex: 1; font-size: 13px; color: var(--secondary-text-color, #aaa); }
      .inim-tdlg .save { padding: 10px 22px; border-radius: 999px; font-weight: 600; background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
      .inim-tdlg .save[disabled] { opacity: .5; }
      .inim-tdlg .undo { padding: 10px 16px; border-radius: 999px; font-weight: 500; color: var(--primary-color, #03a9f4); }
      .inim-tdlg .exh { font-size: 14px; font-weight: 600; margin: 14px 0 6px; padding-top: 10px; border-top: 1px solid var(--divider-color, #333); }
      .inim-tdlg .exh span { font-size: 12px; font-weight: 400; color: var(--secondary-text-color, #aaa); margin-left: 6px; }
      .inim-tdlg .exr { display: flex; align-items: center; gap: 4px; margin-bottom: 6px; }
      .inim-tdlg .exr span { color: var(--secondary-text-color, #aaa); font-size: 12px; }
      .inim-tdlg .exr input { min-width: 0; flex: 1; font: inherit; font-size: 14px; padding: 6px 4px; border-radius: 8px; text-align: center;
        border: 1px solid var(--divider-color, #444); background: color-mix(in srgb, var(--primary-text-color, #fff) 5%, transparent);
        color: var(--primary-text-color, #fff); color-scheme: light dark; }
      .inim-tdlg .exr input[type=text] { max-width: 70px; }
      .inim-tdlg .exr input::-webkit-calendar-picker-indicator { display: none; }
      .inim-tdlg .chip.add { display: inline-flex; align-items: center; gap: 4px; margin-bottom: 12px; --mdc-icon-size: 16px; }
      .inim-tdlg { overflow-y: auto; }
      .inim-tdlg .ft { position: sticky; bottom: -16px; margin: 0 -16px -16px; padding: 12px 16px;
        background: var(--ha-dialog-surface-background, var(--mdc-theme-surface, var(--primary-background-color, #1c1c1c)));
        border-top: 1px solid var(--divider-color, #333); }
      .inim-tdlg .kd { display: inline-flex; padding: 3px; border-radius: 999px; margin-bottom: 12px;
        background: color-mix(in srgb, var(--primary-text-color, #fff) 8%, transparent); }
      .inim-tdlg .kd button { padding: 6px 16px; border-radius: 999px; font-size: 14px; }
      .inim-tdlg .kd button.sel { background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
      .inim-tdlg .as { display: flex; flex-direction: column; gap: 10px; margin-bottom: 12px; }
      .inim-tdlg .as label { display: flex; align-items: center; gap: 10px; font-size: 15px; }
      .inim-tdlg .as label span { flex: 1; }
      .inim-tdlg .as input { width: 90px; font: inherit; padding: 6px 8px; border-radius: 8px; text-align: right;
        border: 1px solid var(--divider-color, #444); background: color-mix(in srgb, var(--primary-text-color, #fff) 5%, transparent);
        color: var(--primary-text-color, #fff); color-scheme: light dark; }
      .inim-tdlg .ah { font-size: 12px; color: var(--secondary-text-color, #aaa); }
      @media (max-width: 460px) { .inim-tdlg .hl { display: none; } .inim-tdlg .dy { grid-template-columns: 1fr; } }
    </style>
    <div class="hd"><ha-icon icon="mdi:timer-outline"></ha-icon>
      <div class="nm">${esc(st?.attributes?.friendly_name || this.id)}</div>
      <button class="x" data-t="x" title="${t("Chiudi")}"><ha-icon icon="mdi:close"></ha-icon></button></div>
    <div class="kd">${(this.single ? [["ord", "Ordinario"]] : [["ord", "Ordinario"], ["astro", "Astronomico"]]).map(([k, l]) =>
      `<button class="${this.kind === k ? "sel" : ""}" data-t="kind" data-k="${k}">${t(l)}</button>`).join("")}</div>
    ${this.kind === "astro" ? `
    <div class="as">
      <label><ha-icon icon="mdi:weather-sunset-down"></ha-icon><span>${t("Si accende al tramonto")}</span>
        <input type="number" data-a="0" min="-720" max="720" step="1" value="${this.astro[0]}"> min</label>
      <label><ha-icon icon="mdi:weather-sunset-up"></ha-icon><span>${t("Si spegne all'alba")}</span>
        <input type="number" data-a="1" min="-720" max="720" step="1" value="${this.astro[1]}"> min</label>
      <div class="ah">${t("Minuti di scostamento: positivo = dopo, negativo = prima.")}</div>
    </div>` : `
    <div class="hl"><span></span><span>${t("Fascia")} 1 · ON → OFF</span><span>${t("Fascia")} 2 · ON → OFF</span></div>
    ${DAYS.map((n, d) => `<div class="dy"><div class="dn">${t(n)}</div>${slot(d, 0)}${slot(d, 1)}</div>`).join("")}
    <div class="cp"><span class="cpl">${t("Copia gli orari del lunedì")}:</span><button class="chip" data-t="wk"><ha-icon icon="mdi:content-copy" style="--mdc-icon-size:16px"></ha-icon>${t("da martedì a venerdì")}</button><button class="chip" data-t="all"><ha-icon icon="mdi:content-copy" style="--mdc-icon-size:16px"></ha-icon>${t("su tutta la settimana")}</button></div>
    <div class="exh">${t("Eccezioni")} <span>${t("periodo dal / al, con i suoi orari (vuoti = spento)")}</span></div>
    ${this.ex.map((e, r) => `<div class="exr">
      <input type="text" inputmode="numeric" placeholder="${t("gg/mm")}" data-x="${r}:0" value="${esc(e[0])}">
      <span>–</span>
      <input type="text" inputmode="numeric" placeholder="${t("gg/mm")}" data-x="${r}:1" value="${esc(e[1])}">
      <input type="time" data-x="${r}:2" value="${esc(e[2])}"><span>→</span><input type="time" data-x="${r}:3" value="${esc(e[3])}">
      <button class="clr" data-t="exdel" data-k="${r}" title="${t("Elimina")}"><ha-icon icon="mdi:delete-outline"></ha-icon></button></div>`).join("")}
    ${this.ex.length < 15 ? `<button class="chip add" data-t="exadd"><ha-icon icon="mdi:plus"></ha-icon>${t("Aggiungi eccezione")}</button>` : ""}`}
    <div class="ft"><div class="msg">${esc(this.msg)}</div>
      <button class="undo" data-t="undo" ${this.saving ? "disabled" : ""}>${t("Annulla")}</button>
      <button class="save" data-t="save" ${this.saving ? "disabled" : ""}>${t(this.saving ? "Salvataggio…" : "Salva")}</button></div>`;
  },
};
// Redraws without rebuilding the page: the new HTML is laid over the elements
// already on screen, changing only what differs (an icon in the tab bar that
// did not change is not drawn again, the scroll position stays). Children of
// card slots (cards placed by code) and of childless custom elements (ha-icon,
// ...) are left alone; an open dialog stays open; a field being typed in keeps
// what is typed.
const MORPH_KEEP_ATTRS = { DIALOG: ["open"], DETAILS: ["open"] };
function morphAttrs(o, n) {
  const keep = MORPH_KEEP_ATTRS[o.nodeName] || [];
  for (const a of [...o.attributes]) if (!n.hasAttribute(a.name) && !keep.includes(a.name)) o.removeAttribute(a.name);
  for (const a of n.attributes) if (o.getAttribute(a.name) !== a.value) o.setAttribute(a.name, a.value);
}
function morphNode(o, n) {
  if (o.nodeType !== n.nodeType || o.nodeName !== n.nodeName) { o.replaceWith(n); return; }
  // another tab, or a slot for another card: nothing of the old one stays (a
  // camera tile turned into a radio slot kept its picture)
  if (o.nodeType === 1 && ["data-page", "data-card"].some((a) => o.getAttribute(a) !== n.getAttribute(a))) { o.replaceWith(n); return; }
  if (o.nodeType !== 1) { if (o.nodeValue !== n.nodeValue) o.nodeValue = n.nodeValue; return; }
  if (o.nodeName === "STYLE") { if (o.textContent !== n.textContent) o.textContent = n.textContent; return; }
  morphAttrs(o, n);
  const focused = o.getRootNode?.().activeElement === o;
  if ((o.nodeName === "INPUT" || o.nodeName === "TEXTAREA") && !focused) {
    if (o.type === "checkbox" || o.type === "radio") o.checked = n.hasAttribute("checked");
    else if (o.value !== (n.getAttribute("value") ?? n.textContent ?? "")) o.value = o.nodeName === "TEXTAREA" ? n.textContent : (n.getAttribute("value") ?? "");
  }
  if (o.hasAttribute("data-card") || (o.nodeName.includes("-") && !n.childNodes.length)) return;
  morphChildren(o, n);
  if (o.nodeName === "SELECT" && !focused) {
    const i = [...n.querySelectorAll("option")].findIndex((x) => x.hasAttribute("selected"));
    if (i >= 0 && o.selectedIndex !== i) o.selectedIndex = i;
  }
}
function morphChildren(oldParent, newParent) {
  const olds = [...oldParent.childNodes], news = [...newParent.childNodes];
  news.forEach((n, i) => {
    const o = olds[i];
    if (!o) oldParent.appendChild(n);
    else morphNode(o, n);
  });
  for (let i = news.length; i < olds.length; i++) olds[i].remove();
}

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// ---------- icon editor: the panel's 20 x 16 icons, drawn pixel by pixel ----------
const ICON_W = 20, ICON_H = 16;
// one SVG path of the lit pixels (rows of "#" / ".")
const iconPath = (rows) => {
  let d = "";
  (rows || []).forEach((row, y) => { for (let x = 0; x < ICON_W; x++) if (row[x] === "#") d += `M${x} ${y}h1v1h-1z`; });
  return d;
};
// the icon as the keypad shows it: dark pixels on the display's light background
const iconSvg = (rows, cls = "") => `<svg class="isvg ${cls}" viewBox="-1 -1 ${ICON_W + 2} ${ICON_H + 2}" shape-rendering="crispEdges">
  <rect x="-1" y="-1" width="${ICON_W + 2}" height="${ICON_H + 2}" rx="1.2" fill="#c8d4b0"/><path d="${iconPath(rows)}" fill="#1f2a1c"/></svg>`;
// "Scenario Totale", "CARRAIO (accesa)"
// the keypads' 38 shortcuts (macros), in panel order; fixed by the firmware
const SHORTCUT_NAMES = ["Esegui inserimenti", "Ferma allarmi", "Cancella telefonate", "Cancella memoria", "Attivazione uscita", "Disattivazione uscita", "Straordinario", "Vai a menu impostazioni", "Informazioni vocali", "Ascolto ambiente", "Chiamata citofono", "Menu inserimenti", "Menu gestione allarmi", "Menu funzioni vocali", "Menu attivazioni", "Menu stato Nexus", "Stato aree", "Menu imposta tastiera", "Menu attivazione zone", "Casella vocale", "Menu gestione uscite", "Abilitazione risponditore", "Attiva scenario uscite", "Abilitazione codici", "Abilitazione chiavi", "Abilitazione timer", "Attivazione auto-inserimenti", "Registro eventi", "Registro allarmi", "Registro guasti", "Registro inserimenti", "Stato impianto", "Stato zone", "Cambio codice PIN", "Ora/Data", "Visualizzazione guasti", "Menu termostato", "Panico"];
const shortcutName = (n) => SHORTCUT_NAMES[n - 1] ? t(SHORTCUT_NAMES[n - 1]) : `${t("Scorciatoia")} ${n}`;
const iconUserText = (u) => u.kind === "scenario" ? `${t("Scenario")} ${u.name}`
  : u.kind === "shortcut" ? `${t("Scorciatoia")}: ${shortcutName(Number(u.name))}`
  : `${u.name} (${t(u.kind === "output_on" ? "accesa" : "spenta")})`;
const InimIconDialog = {
  el: null, hass: null, entry: null, no: 0, px: null, orig: null, undo: [], painting: false, paintTo: true,
  saving: false, msg: "", onSaved: null,
  open(hass, entry, no, rows, users, onSaved) {
    this.hass = hass; this.entry = entry; this.no = no; this.onSaved = onSaved; this.users = users || [];
    this.px = (rows || []).map((r) => [...r].map((c) => c === "#"));
    while (this.px.length < ICON_H) this.px.push(Array(ICON_W).fill(false));
    this.orig = this.px.map((r) => [...r]); this.undo = []; this.saving = false; this.msg = "";
    if (!this.el) {
      this.el = document.createElement("dialog");
      this.el.className = "inim-idlg2";
      document.body.appendChild(this.el);
      this.el.addEventListener("click", (e) => this.click(e));
      this.el.addEventListener("cancel", (e) => { e.preventDefault(); this.close(); });
      // press on a pixel: it flips, and dragging paints the others the same way
      this.el.addEventListener("pointerdown", (e) => {
        const c = e.target.closest("[data-p]");
        if (!c || this.saving) return;
        e.preventDefault();
        const [x, y] = c.dataset.p.split(",").map(Number);
        this.snap();
        this.painting = true; this.paintTo = !this.px[y][x];
        try { this.el.querySelector(".grid")?.setPointerCapture(e.pointerId); } catch (err) { /* old browsers */ }
        this.set(x, y);
      });
      this.el.addEventListener("pointermove", (e) => {
        if (!this.painting) return;
        const g = this.el.querySelector(".grid");
        if (!g) return;
        const r = g.getBoundingClientRect();
        const x = Math.floor(((e.clientX - r.left) / r.width) * ICON_W), y = Math.floor(((e.clientY - r.top) / r.height) * ICON_H);
        if (x >= 0 && x < ICON_W && y >= 0 && y < ICON_H) this.set(x, y);
      });
      const stop = () => { if (this.painting) { this.painting = false; this.draw(); } };
      this.el.addEventListener("pointerup", stop);
      this.el.addEventListener("pointercancel", stop);
    }
    this.draw();
    if (!this.el.open) { try { this.el.showModal(); } catch (e) { this.el.setAttribute("open", ""); } }
  },
  close() { this.el?.close(); },
  rows() { return this.px.map((r) => r.map((b) => (b ? "#" : ".")).join("")); },
  dirty() { return this.rows().join() !== this.orig.map((r) => r.map((b) => (b ? "#" : ".")).join("")).join(); },
  snap() { this.undo.push(this.px.map((r) => [...r])); if (this.undo.length > 50) this.undo.shift(); },
  set(x, y) {
    if (this.px[y][x] === this.paintTo) return;
    this.px[y][x] = this.paintTo;
    this.el.querySelector(`[data-p="${x},${y}"]`)?.classList.toggle("on", this.paintTo);
    const pv = this.el.querySelector(".pv");
    if (pv) pv.innerHTML = iconSvg(this.rows(), "big") + iconSvg(this.rows(), "real");
  },
  shift(dx, dy) {
    this.px = Array.from({ length: ICON_H }, (_, y) => Array.from({ length: ICON_W }, (_, x) => {
      const sx = x - dx, sy = y - dy;
      return sx >= 0 && sx < ICON_W && sy >= 0 && sy < ICON_H ? this.px[sy][sx] : false;
    }));
  },
  click(e) {
    if (e.target === this.el) return this.close();
    const b = e.target.closest("[data-a]");
    if (!b || this.saving) return;
    const a = b.dataset.a;
    if (a === "x") return this.close();
    if (a === "save") return this.save();
    if (a === "undo") { if (this.undo.length) this.px = this.undo.pop(); return this.draw(); }
    if (a === "reset") { this.snap(); this.px = this.orig.map((r) => [...r]); return this.draw(); }
    this.snap();
    if (a === "clear") this.px = this.px.map((r) => r.map(() => false));
    if (a === "invert") this.px = this.px.map((r) => r.map((v) => !v));
    if (a === "flip") this.px = this.px.map((r) => [...r].reverse());
    if (a === "left") this.shift(-1, 0);
    if (a === "right") this.shift(1, 0);
    if (a === "up") this.shift(0, -1);
    if (a === "down") this.shift(0, 1);
    this.msg = ""; this.draw();
  },
  async save() {
    if (!this.dirty()) { this.msg = t("Nessuna modifica"); return this.draw(); }
    this.saving = true; this.msg = t("Salvataggio…"); this.draw();
    try {
      const res = await this.hass.connection.sendMessagePromise({ type: "inim_alarm/set_icon", entry_id: this.entry, number: this.no, rows: this.rows() });
      this.px = (res.rows || this.rows()).map((r) => [...r].map((c) => c === "#"));
      this.orig = this.px.map((r) => [...r]); this.undo = [];
      this.saving = false; this.msg = `✓ ${t("Icona salvata nella centrale")}`; this.draw();
      this.onSaved?.(this.no, this.rows());
    } catch (err) {
      this.saving = false; this.msg = `${t("Comando non riuscito")}: ${err?.message || err}`; this.draw();
    }
  },
  draw() {
    const rows = this.rows();
    const cells = this.px.map((r, y) => r.map((v, x) => `<i data-p="${x},${y}" class="${v ? "on" : ""}"></i>`).join("")).join("");
    const tool = (a, icon, label) => `<button class="tb" data-a="${a}" title="${t(label)}"><ha-icon icon="${icon}"></ha-icon><span>${t(label)}</span></button>`;
    this.el.innerHTML = `<style>
      dialog.inim-idlg2 { border: none; border-radius: 20px; padding: 16px; width: min(96vw, 560px); max-height: 94vh; overflow-y: auto; box-sizing: border-box;
        background: var(--ha-dialog-surface-background, var(--mdc-theme-surface, var(--primary-background-color, #1c1c1c)));
        color: var(--primary-text-color, #fff); box-shadow: 0 10px 40px rgba(0,0,0,.5); font-family: var(--ha-font-family-body, Roboto, sans-serif); }
      dialog.inim-idlg2::backdrop { background: rgba(0,0,0,.55); }
      .inim-idlg2 button { all: unset; box-sizing: border-box; cursor: pointer; -webkit-tap-highlight-color: transparent; }
      .inim-idlg2 button[disabled] { opacity: .5; pointer-events: none; }
      .inim-idlg2 .hd { display: flex; align-items: center; gap: 12px; margin-bottom: 12px; }
      .inim-idlg2 .nm { flex: 1; font-size: 18px; font-weight: 600; }
      .inim-idlg2 .x { width: 36px; height: 36px; display: grid; place-items: center; border-radius: 50%; color: var(--secondary-text-color, #aaa); }
      .inim-idlg2 .grid { display: grid; grid-template-columns: repeat(${ICON_W}, 1fr); gap: 1px; padding: 6px; border-radius: 10px;
        background: #b4c29a; touch-action: none; user-select: none; aspect-ratio: ${ICON_W + 0.6} / ${ICON_H + 0.6}; }
      .inim-idlg2 .grid i { display: block; background: #c8d4b0; border-radius: 2px; cursor: crosshair; }
      .inim-idlg2 .grid i.on { background: #1f2a1c; }
      .inim-idlg2 .grid i:nth-child(${ICON_W}n + 11) { box-shadow: -1px 0 0 rgba(31,42,28,.25); }
      .inim-idlg2 .who { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: -4px 0 10px; font-size: 13px; }
      .inim-idlg2 .who b { font-weight: 500; color: var(--secondary-text-color, #aaa); }
      .inim-idlg2 .who span { padding: 3px 10px; border-radius: 999px; background: color-mix(in srgb, var(--primary-color, #03a9f4) 16%, transparent); }
      .inim-idlg2 .who span.none { background: none; padding: 0; color: var(--secondary-text-color, #aaa); }
      .inim-idlg2 .row2 { display: flex; align-items: center; gap: 14px; margin-top: 12px; }
      .inim-idlg2 .pv { display: flex; align-items: flex-end; gap: 12px; }
      .inim-idlg2 .isvg.big { width: 84px; } .inim-idlg2 .isvg.real { width: 34px; }
      .inim-idlg2 .hint { font-size: 12px; color: var(--secondary-text-color, #aaa); flex: 1; }
      .inim-idlg2 .tools { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
      .inim-idlg2 .tb { display: inline-flex; align-items: center; gap: 6px; padding: 7px 12px; border-radius: 999px; font-size: 13px;
        background: color-mix(in srgb, var(--primary-text-color, #fff) 8%, transparent); --mdc-icon-size: 18px; }
      .inim-idlg2 .tb:active { background: var(--primary-color, #03a9f4); color: #fff; }
      .inim-idlg2 .ft { position: sticky; bottom: -16px; margin: 14px -16px -16px; padding: 12px 16px; display: flex; align-items: center; gap: 10px;
        background: var(--ha-dialog-surface-background, var(--mdc-theme-surface, var(--primary-background-color, #1c1c1c))); border-top: 1px solid var(--divider-color, #333); }
      .inim-idlg2 .msg { flex: 1; font-size: 13px; color: var(--secondary-text-color, #aaa); }
      .inim-idlg2 .save { padding: 10px 22px; border-radius: 999px; font-weight: 600; background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
      .inim-idlg2 .undo { padding: 10px 16px; border-radius: 999px; font-weight: 500; color: var(--primary-color, #03a9f4); }
      @media (max-width: 460px) { .inim-idlg2 .tb span { display: none; } }
    </style>
    <div class="hd"><ha-icon icon="mdi:image-edit-outline"></ha-icon><div class="nm">${t("Icona")} ${this.no}</div>
      <button class="x" data-a="x" title="${t("Chiudi")}"><ha-icon icon="mdi:close"></ha-icon></button></div>
    <div class="who">${this.users.length
      ? `<b>${t("Usata da")}:</b> ${this.users.map((u) => `<span>${esc(iconUserText(u))}</span>`).join("")}`
      : `<span class="none">${t("Non usata da scenari, uscite o scorciatoie")}</span>`}</div>
    <div class="grid">${cells}</div>
    <div class="row2"><div class="pv">${iconSvg(rows, "big")}${iconSvg(rows, "real")}</div>
      <div class="hint">${t("Tocca un pixel per accenderlo o spegnerlo; trascina per disegnare. A destra l'icona in grande e come la vedi sulla tastiera.")}</div></div>
    <div class="tools">
      ${tool("undo", "mdi:undo", "Indietro")}${tool("clear", "mdi:eraser", "Svuota")}${tool("invert", "mdi:invert-colors", "Inverti")}
      ${tool("flip", "mdi:flip-horizontal", "Specchia")}${tool("left", "mdi:arrow-left", "Sinistra")}${tool("right", "mdi:arrow-right", "Destra")}
      ${tool("up", "mdi:arrow-up", "Su")}${tool("down", "mdi:arrow-down", "Giù")}
    </div>
    <div class="ft"><div class="msg">${esc(this.msg || (this.dirty() ? t("Modifiche da salvare") : ""))}</div>
      <button class="undo" data-a="reset" ${this.saving || !this.dirty() ? "disabled" : ""}>${t("Annulla")}</button>
      <button class="save" data-a="save" ${this.saving || !this.dirty() ? "disabled" : ""}>${t(this.saving ? "Salvataggio…" : "Salva")}</button></div>`;
  },
};
// ---------- thermostat popup: mode, season, manual set point and the hourly programs ----------
// Kept outside the panel (like the timer popup) so re-renders do not reset the program being drawn.
const THERMO_DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"];
const THERMO_DAY_NAMES = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"];
const THERMO_MODES = [["off", "Spento", "mdi:power"], ["manual", "Manuale", "mdi:hand-back-right-outline"],
  ["daily", "Giornaliero", "mdi:calendar-today"], ["weekly", "Settimanale", "mdi:calendar-week"], ["antifreeze", "Antigelo", "mdi:snowflake-thermometer"]];
const THERMO_MIN = 10, THERMO_MAX = 35.5, THERMO_SCALE = [12, 28];   // the bars' range (values outside are clipped)
// a set point's colour: blue up to 16 °C (set-back), then amber .. red as it gets warmer
const thermoColor = (v) => {
  if (v < 16) return `hsl(${Math.round(215 - Math.max(0, v - 10) * 3)} 70% 58%)`;
  const k = Math.max(0, Math.min(1, (v - 16) / 8));
  return `hsl(${Math.round(45 - k * 40)} 88% ${Math.round(56 - k * 4)}%)`;
};
const fmtC = (v) => (typeof v === "number" && !Number.isNaN(v) ? v.toFixed(1).replace(".", LANG === "it" ? "," : ".") : "—");
const InimThermoDialog = {
  el: null, hass: null, id: null, sensor: null, sel: "daily", brush: 20, prog: null, orig: null,
  painting: false, saving: false, msg: "", manual: null, manualTimer: null,
  open(hass, id, sensor) {
    this.hass = hass; this.id = id; this.sensor = sensor; this.saving = false; this.msg = ""; this.manual = null;
    const a = hass.states[id]?.attributes || {};
    this.loadProgram(a);
    this.sel = a.panel_mode === "weekly" ? (new Date().getDay() + 6) % 7 : "daily";
    this.brush = typeof a.manual_temperature === "number" ? a.manual_temperature : 20;
    if (!this.el) {
      this.el = document.createElement("dialog");
      this.el.className = "inim-hdlg";
      document.body.appendChild(this.el);
      this.el.addEventListener("click", (e) => this.click(e));
      this.el.addEventListener("cancel", (e) => { e.preventDefault(); this.close(); });
      // draw the program: press on an hour and drag over the others
      this.el.addEventListener("pointerdown", (e) => {
        const b = e.target.closest("[data-h]");
        if (!b || this.saving) return;
        e.preventDefault();
        this.painting = true;
        try { this.el.querySelector(".bars")?.setPointerCapture(e.pointerId); } catch (err) { /* old browsers */ }
        this.paint(Number(b.dataset.h));
      });
      this.el.addEventListener("pointermove", (e) => {
        if (!this.painting) return;
        const bars = this.el.querySelector(".bars");
        if (!bars) return;
        const r = bars.getBoundingClientRect();
        const h = Math.floor(((e.clientX - r.left) / r.width) * 24);
        if (h >= 0 && h < 24) this.paint(h);
      });
      const stop = () => { if (this.painting) { this.painting = false; this.draw(); } };
      this.el.addEventListener("pointerup", stop);
      this.el.addEventListener("pointercancel", stop);
    }
    this.draw();
    if (!this.el.open) { try { this.el.showModal(); } catch (e) { this.el.setAttribute("open", ""); } }
  },
  loadProgram(a) {
    const wk = a.weekly_program || {};
    this.orig = { daily: [...(a.daily_program || Array(24).fill(20))] };
    THERMO_DAYS.forEach((d) => { this.orig[d] = [...(wk[d] || Array(24).fill(20))]; });
    this.prog = JSON.parse(JSON.stringify(this.orig));
  },
  key() { return this.sel === "daily" ? "daily" : THERMO_DAYS[this.sel]; },
  dirty() { return Object.keys(this.prog).filter((k) => this.prog[k].join() !== this.orig[k].join()); },
  update(hass) {
    if (!this.el?.open) return;
    this.hass = hass;
    // the programs as read now, unless they are being edited here
    if (!this.dirty().length && !this.saving) this.loadProgram(hass.states[this.id]?.attributes || {});
    if (!this.painting) this.draw();
  },
  close() { this.el?.close(); this.id = null; clearTimeout(this.manualTimer); },
  paint(h) {
    const k = this.key();
    if (this.prog[k][h] === this.brush) return;
    this.prog[k][h] = this.brush;
    // only the bar changes while drawing (a full redraw would lose the pointer)
    const bar = this.el.querySelector(`[data-h="${h}"]`);
    if (bar) bar.outerHTML = this.bar(h);
    const ft = this.el.querySelector(".ft .msg");
    if (ft) ft.textContent = t("Modifiche da salvare");
  },
  bar(h) {
    const v = this.prog[this.key()][h];
    const pct = Math.max(4, Math.min(100, ((v - THERMO_SCALE[0]) / (THERMO_SCALE[1] - THERMO_SCALE[0])) * 100));
    const now = new Date();
    const cur = now.getHours() === h && (this.sel === "daily" || this.sel === (now.getDay() + 6) % 7);
    return `<div class="b ${cur ? "now" : ""}" data-h="${h}" title="${String(h).padStart(2, "0")}:00 · ${fmtC(v)} °C">
      <span class="v">${String(Math.round(v * 10) / 10).replace(".", LANG === "it" ? "," : ".")}</span>
      <i style="height:${pct}%;background:${thermoColor(v)}"></i></div>`;
  },
  call(service, data, domain = "inim_alarm") {
    this.msg = t("Invio…"); this.draw();
    return this.hass.callService(domain, service, { entity_id: this.id, ...data })
      .then(() => { this.msg = ""; this.draw(); })
      .catch((err) => { this.msg = `${t("Comando non riuscito")}: ${err?.message || err}`; this.draw(); });
  },
  click(e) {
    if (e.target === this.el) return this.close();
    const b = e.target.closest("[data-k]");
    if (!b || this.saving) return;
    const k = b.dataset.k, v = b.dataset.v;
    if (k === "x") return this.close();
    if (k === "mode") {
      return v === "off" ? this.call("set_hvac_mode", { hvac_mode: "off" }, "climate")
        : this.call("set_preset_mode", { preset_mode: v }, "climate");
    }
    if (k === "season") return this.call("set_thermostat_settings", { season: v });
    if (k === "man") {
      const a = this.hass.states[this.id]?.attributes || {};
      const base = this.manual ?? a.manual_temperature ?? 20;
      this.manual = Math.max(THERMO_MIN, Math.min(THERMO_MAX, Math.round((base + Number(v)) * 2) / 2));
      this.draw();
      // one write when the taps stop
      clearTimeout(this.manualTimer);
      this.manualTimer = setTimeout(() => {
        const value = this.manual; this.manual = null;
        this.call("set_thermostat_settings", { manual_temperature: value });
      }, 900);
      return;
    }
    if (k === "sel") { this.sel = v === "daily" ? "daily" : Number(v); return this.draw(); }
    if (k === "brush") { this.brush = Math.max(THERMO_MIN, Math.min(THERMO_MAX, Math.round((this.brush + Number(v)) * 2) / 2)); return this.draw(); }
    if (k === "fill") { this.prog[this.key()] = Array(24).fill(this.brush); return this.draw(); }
    if (k === "copy") {
      const src = [...this.prog[this.key()]];
      const to = v === "wd" ? THERMO_DAYS.slice(0, 5) : v === "week" ? THERMO_DAYS : ["daily"];
      to.forEach((d) => { this.prog[d] = [...src]; });
      this.msg = t("Copiato"); return this.draw();
    }
    if (k === "undo") { this.prog = JSON.parse(JSON.stringify(this.orig)); this.msg = ""; return this.draw(); }
    if (k === "save") return this.save();
  },
  async save() {
    const keys = this.dirty();
    if (!keys.length) { this.msg = t("Nessuna modifica"); return this.draw(); }
    this.saving = true; this.msg = t("Salvataggio…"); this.draw();
    try {
      for (const k of keys) {
        await this.hass.callService("inim_alarm", "set_thermostat_program", { entity_id: this.id, program: k, temperatures: this.prog[k] });
        this.orig[k] = [...this.prog[k]];
      }
      this.saving = false; this.msg = `✓ ${t("Programma salvato")}`; this.draw();
    } catch (err) {
      this.saving = false; this.msg = `${t("Comando non riuscito")}: ${err?.message || err}`; this.draw();
    }
  },
  draw() {
    const st = this.hass.states[this.id];
    if (!st) return this.close();
    const a = st.attributes;
    const mode = a.panel_mode, season = a.season;
    const cur = this.hass.states[this.sensor]?.state ?? a.current_temperature;
    const curN = parseFloat(cur);
    const manual = this.manual ?? a.manual_temperature;
    const busy = this.saving ? "disabled" : "";
    const dirty = this.dirty();
    const scroll = this.el.scrollTop;
    const hours = [0, 3, 6, 9, 12, 15, 18, 21].map((h) => `<span style="left:${(h / 24) * 100}%">${String(h).padStart(2, "0")}</span>`).join("");
    this.el.innerHTML = `<style>
      dialog.inim-hdlg { border: none; border-radius: 20px; padding: 16px; width: min(94vw, 620px); max-height: 92vh; overflow-y: auto; box-sizing: border-box;
        background: var(--ha-dialog-surface-background, var(--mdc-theme-surface, var(--primary-background-color, #1c1c1c)));
        color: var(--primary-text-color, #fff); box-shadow: 0 10px 40px rgba(0,0,0,.5); font-family: var(--ha-font-family-body, Roboto, sans-serif); }
      dialog.inim-hdlg::backdrop { background: rgba(0,0,0,.55); }
      .inim-hdlg button { all: unset; box-sizing: border-box; cursor: pointer; -webkit-tap-highlight-color: transparent; }
      .inim-hdlg button[disabled] { opacity: .5; pointer-events: none; }
      .inim-hdlg .hd { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; }
      .inim-hdlg .tc { font-size: 34px; font-weight: 300; line-height: 1; }
      .inim-hdlg .tc small { font-size: 16px; color: var(--secondary-text-color, #aaa); margin-left: 2px; }
      .inim-hdlg .tx { flex: 1; min-width: 0; }
      .inim-hdlg .nm { font-size: 18px; font-weight: 600; }
      .inim-hdlg .sb { font-size: 13px; color: var(--secondary-text-color, #aaa); }
      .inim-hdlg .x { width: 36px; height: 36px; display: grid; place-items: center; border-radius: 50%; color: var(--secondary-text-color, #aaa); }
      .inim-hdlg .lb { font-size: 12px; font-weight: 500; text-transform: uppercase; letter-spacing: .04em; color: var(--secondary-text-color, #aaa); margin: 14px 0 6px; }
      .inim-hdlg .seg { display: flex; gap: 6px; flex-wrap: wrap; }
      .inim-hdlg .seg button { flex: 1 1 0; min-width: 72px; display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 9px 4px; border-radius: 14px;
        font-size: 12px; font-weight: 500; text-align: center; background: color-mix(in srgb, var(--primary-text-color, #fff) 7%, transparent); }
      .inim-hdlg .seg button.on { color: var(--text-primary-color, #fff); background: var(--primary-color, #03a9f4); }
      .inim-hdlg .seg.season button.on.summer { background: #039be5; }
      .inim-hdlg .seg.season button.on.winter { background: #ef6c00; }
      .inim-hdlg .row { display: flex; align-items: center; gap: 10px; }
      .inim-hdlg .stp { display: inline-flex; align-items: center; gap: 4px; padding: 3px; border-radius: 999px; background: color-mix(in srgb, var(--primary-text-color, #fff) 7%, transparent); }
      .inim-hdlg .stp button { width: 36px; height: 36px; border-radius: 50%; display: grid; place-items: center; }
      .inim-hdlg .stp button:active { background: var(--primary-color, #03a9f4); color: #fff; }
      .inim-hdlg .stp b { min-width: 64px; text-align: center; font-size: 18px; font-weight: 500; }
      .inim-hdlg .hint { font-size: 12px; color: var(--secondary-text-color, #aaa); }
      .inim-hdlg .tabs { display: flex; gap: 4px; overflow-x: auto; scrollbar-width: none; margin-bottom: 8px; }
      .inim-hdlg .tabs button { flex: none; padding: 6px 12px; border-radius: 999px; font-size: 13px; background: color-mix(in srgb, var(--primary-text-color, #fff) 7%, transparent); position: relative; }
      .inim-hdlg .tabs button.on { background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
      .inim-hdlg .tabs button.mod::after { content: ""; position: absolute; top: 3px; right: 4px; width: 6px; height: 6px; border-radius: 50%; background: #ff9800; }
      .inim-hdlg .bars { display: grid; grid-template-columns: repeat(24, 1fr); gap: 2px; height: 150px; align-items: end; touch-action: none; user-select: none;
        padding: 4px 0; border-bottom: 1px solid var(--divider-color, #444); }
      .inim-hdlg .b { position: relative; height: 100%; display: flex; flex-direction: column; justify-content: flex-end; cursor: crosshair; border-radius: 4px; }
      .inim-hdlg .b i { display: block; width: 100%; border-radius: 4px 4px 2px 2px; transition: height .15s; }
      .inim-hdlg .b .v { font-size: 9px; text-align: center; color: var(--secondary-text-color, #aaa); writing-mode: vertical-rl; transform: rotate(180deg); margin: 0 auto 3px; }
      .inim-hdlg .b.now { background: color-mix(in srgb, var(--primary-color, #03a9f4) 14%, transparent); }
      .inim-hdlg .b.now .v { color: var(--primary-color, #03a9f4); font-weight: 600; }
      .inim-hdlg .hrs { position: relative; height: 16px; font-size: 10px; color: var(--secondary-text-color, #aaa); }
      .inim-hdlg .hrs span { position: absolute; top: 2px; }
      .inim-hdlg .tools { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 10px; }
      .inim-hdlg .sw { width: 14px; height: 14px; border-radius: 4px; display: inline-block; }
      .inim-hdlg .chip { display: inline-flex; align-items: center; gap: 6px; padding: 7px 12px; border-radius: 999px; font-size: 13px; font-weight: 500;
        color: var(--primary-color, #03a9f4); border: 1px solid var(--primary-color, #03a9f4); background: color-mix(in srgb, var(--primary-color, #03a9f4) 12%, transparent); --mdc-icon-size: 16px; }
      .inim-hdlg .ft { position: sticky; bottom: -16px; margin: 14px -16px -16px; padding: 12px 16px; display: flex; align-items: center; gap: 10px;
        background: var(--ha-dialog-surface-background, var(--mdc-theme-surface, var(--primary-background-color, #1c1c1c))); border-top: 1px solid var(--divider-color, #333); }
      .inim-hdlg .msg { flex: 1; font-size: 13px; color: var(--secondary-text-color, #aaa); }
      .inim-hdlg .save { padding: 10px 22px; border-radius: 999px; font-weight: 600; background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
      .inim-hdlg .undo { padding: 10px 16px; border-radius: 999px; font-weight: 500; color: var(--primary-color, #03a9f4); }
      @media (max-width: 460px) { .inim-hdlg .b .v { display: none; } .inim-hdlg .seg button { min-width: 58px; font-size: 11px; } }
    </style>
    <div class="hd">
      <div class="tc">${fmtC(curN)}<small>°C</small></div>
      <div class="tx"><div class="nm">${esc(a.friendly_name || this.id)}</div>
        <div class="sb">${mode === "off" ? t("Spento") : `${t("Impostata")} ${fmtC(a.temperature)} °C · ${t(season === "summer" ? "Raffrescamento" : "Riscaldamento")}`}</div></div>
      <button class="x" data-k="x" title="${t("Chiudi")}"><ha-icon icon="mdi:close"></ha-icon></button>
    </div>
    <div class="lb">${t("Modalità")}</div>
    <div class="seg">${THERMO_MODES.map(([m, l, ic]) => `<button class="${mode === m ? "on" : ""}" data-k="mode" data-v="${m}" ${busy}><ha-icon icon="${ic}"></ha-icon>${t(l)}</button>`).join("")}</div>
    <div class="lb">${t("Stagione")}</div>
    <div class="seg season">${[["winter", "Inverno", "mdi:fire"], ["summer", "Estate", "mdi:snowflake"]].map(([s, l, ic]) =>
      `<button class="${s} ${season === s ? "on" : ""}" data-k="season" data-v="${s}" ${busy}><ha-icon icon="${ic}"></ha-icon>${t(l)}</button>`).join("")}</div>
    <div class="lb">${t("Temperatura manuale")}</div>
    <div class="row"><div class="stp"><button data-k="man" data-v="-0.5" ${busy}><ha-icon icon="mdi:minus"></ha-icon></button>
      <b>${fmtC(manual)} °</b><button data-k="man" data-v="0.5" ${busy}><ha-icon icon="mdi:plus"></ha-icon></button></div>
      <span class="hint">${t(mode === "manual" ? "In uso adesso" : "Usata in modalità manuale")}</span></div>
    <div class="lb">${t("Programma orario")}</div>
    <div class="tabs">${[["daily", "Giornaliero"], ...THERMO_DAY_NAMES.map((n, i) => [i, n.slice(0, 3)])].map(([k, l]) => {
      const key = k === "daily" ? "daily" : THERMO_DAYS[k];
      const inUse = (k === "daily" && mode === "daily") || (k !== "daily" && mode === "weekly");
      return `<button class="${this.sel === k ? "on" : ""} ${dirty.includes(key) ? "mod" : ""}" data-k="sel" data-v="${k}" title="${inUse ? t("In uso") : ""}">${t(l)}${inUse && k === "daily" ? " ●" : ""}</button>`;
    }).join("")}</div>
    <div class="bars">${Array.from({ length: 24 }, (_, h) => this.bar(h)).join("")}</div>
    <div class="hrs">${hours}</div>
    <div class="tools">
      <span class="hint">${t("Temperatura da applicare")}</span>
      <div class="stp"><button data-k="brush" data-v="-0.5"><ha-icon icon="mdi:minus"></ha-icon></button>
        <b><span class="sw" style="background:${thermoColor(this.brush)}"></span> ${fmtC(this.brush)} °</b>
        <button data-k="brush" data-v="0.5"><ha-icon icon="mdi:plus"></ha-icon></button></div>
      <span class="hint">${t("tocca o trascina sulle ore")}</span>
    </div>
    <div class="tools">
      <button class="chip" data-k="fill"><ha-icon icon="mdi:format-color-fill"></ha-icon>${t("Tutto il giorno")}</button>
      ${this.sel === "daily"
        ? `<button class="chip" data-k="copy" data-v="week"><ha-icon icon="mdi:content-copy"></ha-icon>${t("Copia su tutta la settimana")}</button>`
        : `<button class="chip" data-k="copy" data-v="wd"><ha-icon icon="mdi:content-copy"></ha-icon>${t("Copia da lunedì a venerdì")}</button>
           <button class="chip" data-k="copy" data-v="week"><ha-icon icon="mdi:content-copy"></ha-icon>${t("Copia su tutta la settimana")}</button>
           <button class="chip" data-k="copy" data-v="daily"><ha-icon icon="mdi:content-copy"></ha-icon>${t("Copia sul giornaliero")}</button>`}
    </div>
    <div class="ft"><div class="msg">${esc(this.msg || (dirty.length ? t("Modifiche da salvare") : ""))}</div>
      <button class="undo" data-k="undo" ${busy || (dirty.length ? "" : "disabled")}>${t("Annulla")}</button>
      <button class="save" data-k="save" ${busy || (dirty.length ? "" : "disabled")}>${t(this.saving ? "Salvataggio…" : "Salva")}</button></div>`;
    this.el.scrollTop = scroll;
  },
};

const THERMO_GRAPH = "graph:thermostats";
// a walk test with no zone opened for this long ends by itself
const WALK_IDLE = 30 * 60 * 1000;
// the areas on the floor plan (rings and legend): distinct, readable on light and dark
const AREA_PALETTE = ["#1e88e5", "#8e24aa", "#fb8c00", "#00897b", "#d81b60", "#6d4c41", "#3949ab", "#c0ca33", "#00acc1", "#f4511e"];

const WEEK_COLORS = {
  armed_away: "var(--inim-armed)", armed_home: "var(--inim-partial)", armed_night: "#7e88d6",
  armed_vacation: "#26a69a", armed_custom_bypass: "var(--inim-partial)", triggered: "#ff1744",
  disarmed: "color-mix(in srgb, var(--inim-ok) 35%, transparent)", other: "var(--divider-color)",
};
// terminal line states that mean tampering (the others: riposo, allarme, aperto)
const TAMPER_STATES = ["corto", "taglio", "sabotaggio"];

// panels and alarm cards on screen: they show the alarm screen themselves
const FULL_VIEWS = new Set();

// hold for 1.2 s (a filling bar) to run it: a stray tap on a wall tablet does nothing
// progress of a long press, drawn as a ring filling around the icon (animatable custom property)
try { CSS.registerProperty({ name: "--hp", syntax: "<number>", inherits: false, initialValue: "0" }); } catch (e) { /* already there */ }

// a short tap on a hold button: the hint lights up and the button shakes (restarts on every tap)
function nudge(hint, btn) {
  try { navigator.vibrate?.([30, 60, 30]); } catch (e) { /* no vibration */ }
  btn?.animate([{ transform: "none" }, { transform: "translateX(-5px)" }, { transform: "translateX(5px)" }, { transform: "none" }],
    { duration: 350, easing: "ease" });
  if (!hint) return;
  hint.animate([
    { background: "transparent", color: "var(--secondary-text-color)" },
    { background: "var(--primary-color)", color: "var(--text-primary-color, #fff)", offset: 0.12 },
    { background: "var(--primary-color)", color: "var(--text-primary-color, #fff)", offset: 0.75 },
    { background: "transparent", color: "var(--secondary-text-color)" },
  ], { duration: 1400, easing: "ease" });
  hint.querySelector("ha-icon")?.animate([{ transform: "none" }, { transform: "translateY(3px) scale(.85)" }, { transform: "none" }],
    { duration: 500, iterations: 2 });
}

function holdButton(el, run, tapped, ms = 700) {
  let timer = null;
  const stop = () => { clearTimeout(timer); timer = null; el.classList.remove("holding"); };
  el.addEventListener("contextmenu", (e) => e.preventDefault());
  el.addEventListener("pointerdown", () => {
    if (el.disabled) return;
    el._tapped = false;
    el.classList.add("holding");
    timer = setTimeout(() => {
      timer = null; el._held = true; el.classList.remove("holding");
      try { navigator.vibrate?.(40); } catch (e) { /* no vibration */ }
      run();
    }, ms);
  });
  // a short press: say it on release (some WebViews drop the click after the first one)
  el.addEventListener("pointerup", () => {
    if (timer) { stop(); el._tapped = true; tapped(); }
  });
  ["pointerleave", "pointercancel"].forEach((ev) => el.addEventListener(ev, stop));
  el.addEventListener("click", (e) => {
    e.stopPropagation();
    if (el._held) { el._held = false; return; }
    if (el._tapped) { el._tapped = false; return; }
    tapped();   // keyboard
  });
}

// "Casa 3D": the walls are found in the floor plan picture (dark, thick, not coloured lines)
// and raised; the picture lies on the floor; the zones stand on it. Plain WebGL, no library.
const W3D_CACHE = new Map();   // sensitivity|picture -> { img, w, h, auto }
const W3D_SENS = 105;           // default: darker than this (and grey, not coloured) is a wall

// corrections are kept as runs "value:count,..." (0 = automatic, 1 = wall added, 2 = wall removed)
const rleEnc = (a) => { const o = []; let v = a[0], n = 0; for (const x of a) { if (x === v) n++; else { o.push(`${v}:${n}`); v = x; n = 1; } } o.push(`${v}:${n}`); return o.join(","); };
const rleDec = (str, len) => {
  const a = new Uint8Array(len); let i = 0;
  for (const p of (str || "").split(",")) { if (!p) continue; const [v, n] = p.split(":").map(Number); a.fill(v, i, Math.min(len, i + n)); i += n; }
  return a;
};

// walls: { sens } = darker than sens; or { color, tol } = the colour of the walls (picked by
// tapping one: hatched or grey walls, as Home Design 3D draws them), within tol
async function w3dAuto(src, walls = {}) {
  const sens = walls.sens ?? W3D_SENS, col = walls.color, tol = walls.tol ?? 20;
  const key = `${col ? `${col}/${tol}` : sens}|${src}`;
  if (W3D_CACHE.has(key)) return W3D_CACHE.get(key);
  const img = await new Promise((ok, ko) => { const i = new Image(); i.onload = () => ok(i); i.onerror = ko; i.src = src; });
  const N = 320;   // the picture is shrunk: thin lines (texts, furniture, dimensions) fade into grey and are lost
  const k = N / Math.max(img.width, img.height);
  const w = Math.max(8, Math.round(img.width * k)), h = Math.max(8, Math.round(img.height * k));
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  const g = c.getContext("2d", { willReadFrequently: true });
  g.fillStyle = "#fff"; g.fillRect(0, 0, w, h); g.drawImage(img, 0, 0, w, h);
  const px = g.getImageData(0, 0, w, h).data;
  // blurred a little: hatched walls become an even colour (used to pick and match it)
  const rgb = new Float32Array(w * h * 3);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let r = 0, gg = 0, b = 0, n = 0;
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
      const xx = x + dx, yy = y + dy;
      if (xx < 0 || yy < 0 || xx >= w || yy >= h) continue;
      const j = (yy * w + xx) * 4; r += px[j]; gg += px[j + 1]; b += px[j + 2]; n++;
    }
    const i = (y * w + x) * 3; rgb[i] = r / n; rgb[i + 1] = gg / n; rgb[i + 2] = b / n;
  }
  const m = new Uint8Array(w * h);
  for (let i = 0; i < w * h; i++) {
    if (col) {
      m[i] = Math.hypot(rgb[i * 3] - col[0], rgb[i * 3 + 1] - col[1], rgb[i * 3 + 2] - col[2]) < tol ? 1 : 0;
      continue;
    }
    const r = px[i * 4], gg = px[i * 4 + 1], b = px[i * 4 + 2];
    const lum = 0.299 * r + 0.587 * gg + 0.114 * b;
    m[i] = lum < sens && Math.max(r, gg, b) - Math.min(r, gg, b) < 70 ? 1 : 0;
  }
  // small blobs (letters, symbols, a door handle) are not walls
  const seen = new Uint8Array(w * h), stack = [];
  const minSize = Math.max(25, Math.round(w * h / 2500));
  for (let s = 0; s < w * h; s++) {
    if (!m[s] || seen[s]) continue;
    const comp = []; stack.push(s); seen[s] = 1;
    let x0 = w, x1 = 0, y0 = h, y1 = 0;
    while (stack.length) {
      const i = stack.pop(); comp.push(i);
      const x = i % w, y = (i - x) / w;
      x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
      for (const j of [i - 1, i + 1, i - w, i + w]) {
        if (j < 0 || j >= w * h || seen[j] || !m[j]) continue;
        if ((j === i - 1 && x === 0) || (j === i + 1 && x === w - 1)) continue;
        seen[j] = 1; stack.push(j);
      }
    }
    // a wall is long: a blob both small and compact goes
    if (comp.length < minSize || Math.max(x1 - x0, y1 - y0) < 10) comp.forEach((i) => { m[i] = 0; });
  }
  // the floor's colour (to paint over a rug or a cupboard): the middle of the light, grey-ish
  // colours that are not the paper around the house (the middle colour of the picture's edge)
  const edge = [];
  for (let x = 0; x < w; x++) edge.push(x, (h - 1) * w + x);
  for (let y = 0; y < h; y++) edge.push(y * w, y * w + w - 1);
  const emed = (c) => { const v = edge.map((i) => rgb[i * 3 + c]).sort((p, q) => p - q); return v[v.length >> 1]; };
  const paper = [emed(0), emed(1), emed(2)];
  let fl = [];
  for (let i = 0; i < w * h; i++) {
    const r = rgb[i * 3], gg = rgb[i * 3 + 1], b = rgb[i * 3 + 2];
    if (r + gg + b > 480 && Math.max(r, gg, b) - Math.min(r, gg, b) < 30
      && Math.hypot(r - paper[0], gg - paper[1], b - paper[2]) > 10) fl.push(i);
  }
  if (fl.length < w * h * 0.03) fl = [...edge];   // no floor apart from the paper: the paper
  const med = (c) => { const v = fl.map((i) => rgb[i * 3 + c]).sort((p, q) => p - q); return Math.round(v[v.length >> 1] ?? 230); };
  const res = { img, w, h, auto: m, rgb, floor: [med(0), med(1), med(2)] };
  W3D_CACHE.set(key, res);
  return res;
}

// the walls of a plan: the automatic ones with the corrections; then cut into boxes
function w3dWalls(base, edits) {
  const { w, h, auto } = base;
  const m = new Uint8Array(w * h);
  for (let i = 0; i < w * h; i++) m[i] = edits && edits[i] ? (edits[i] === 1 ? 1 : 0) : auto[i];
  // rectangles: runs on each row, joined with the identical run on the rows below
  const boxes = [], open = new Map();
  for (let y = 0; y <= h; y++) {
    const runs = new Map();
    if (y < h) for (let x = 0; x < w; x++) {
      if (!m[y * w + x]) continue;
      let e = x; while (e + 1 < w && m[y * w + e + 1]) e++;
      runs.set(`${x},${e}`, [x, e]); x = e;
    }
    for (const [key, b] of open) if (!runs.has(key)) { boxes.push(b); open.delete(key); }
    for (const [key, [x, e]] of runs) if (!open.has(key)) open.set(key, { x0: x, x1: e + 1, y0: y, y1: y + 1 });
    for (const [key, b] of open) if (runs.has(key)) b.y1 = y + 1;
  }
  return { ...base, m, aspect: h / w, boxes: boxes.map((b) => [b.x0 / w, b.y0 / h, b.x1 / w, b.y1 / h]) };
}

// how far a detector sees along one direction before a wall stops it, in world units (the plan is
// 1 wide). With a project: its walls, where only an open passage lets it through (not windows nor
// closed doors); else the walls found in the picture. `skip`: walls nearer than this are the one
// the detector hangs on (it is drawn on its wall line or just behind it)
function fanReach(d, cx, cz, ang, R, skip = 0) {
  const dx = Math.cos(ang), dz = Math.sin(ang);
  let best = R;
  const walls = d?.world?.walls;
  if (walls?.length) {
    for (const wl of walls) {
      if (wl.hidden) continue;
      const ex = wl.b[0] - wl.a[0], ez = wl.b[1] - wl.a[1], den = dx * ez - dz * ex;
      if (Math.abs(den) < 1e-9) continue;
      const wx = wl.a[0] - cx, wz = wl.a[1] - cz;
      const tt = (wx * ez - wz * ex) / den, u = (wx * dz - wz * dx) / den;
      if (tt <= skip || u < -0.02 || u > 1.02) continue;
      if ((wl.holes || []).some((h) => h.kind === -1 && u >= h.s0 && u <= h.s1)) continue;
      const sin = Math.abs(den) / (Math.hypot(ex, ez) || 1), stop = tt - wl.t / 2 / Math.max(0.2, sin);
      if (stop < best) best = Math.max(0, stop);
    }
    return best;
  }
  if (!d?.m) return best;
  // the picture: walk the ray over the wall cells; the cells it starts on are its own wall
  const { m, w, h, aspect } = d, step = 0.5 / w;
  let free = false;
  for (let t = 0; t < best; t += step) {
    const px = Math.floor((cx + dx * t + 0.5) * w), py = Math.floor(((cz + dz * t) / aspect + 0.5) * h);
    if (px < 0 || py < 0 || px >= w || py >= h) break;
    if (!m[py * w + px]) free = true;
    else if (free || t > skip) return Math.max(0, t - step);
  }
  return best;
}

async function w3dAnalyse(plan) {
  const base = await w3dAuto(plan.image, plan.walls || {});
  const d = w3dWalls(base, plan.walls?.edits ? rleDec(plan.walls.edits, base.w * base.h) : null);
  if (plan.walls?.clean) d.clean = rleDec(plan.walls.clean, base.w * base.h);
  if (plan.walls?.model?.walls?.length) {   // an imported project: its walls, not the picture's
    d.world = afWorld(plan.walls.model, plan.walls.fit || afFit(plan.walls.model, base), base.w, base.h);
  }
  return d;
}

// ArchiFacile project (.ArchiFacile: XML, millimetres): walls with thickness, holes (doors 1001,
// windows 2001, openings -1) placed on a wall, rooms as lists of walls
function afParse(text) {
  const doc = new DOMParser().parseFromString(text, "application/xml");
  const num = (e, a) => Number(e.getAttribute(a));
  const walls = [...doc.querySelectorAll("murs > mur")].map((e) => [num(e, "x1"), num(e, "y1"), num(e, "x2"), num(e, "y2"), num(e, "epais") || 200]);
  if (!walls.length) throw new Error("no walls");
  const holes = [...doc.querySelectorAll("trous > trou")].map((e) => [num(e, "imur"), num(e, "large"), num(e, "dcoin1"), num(e, "sorte")]);
  const rooms = [...doc.querySelectorAll("pieces > piece")].map((e) => ({
    name: e.getAttribute("nom") || "", walls: (e.getAttribute("imurs") || "").split(",").filter(Boolean).map(Number), h: num(e, "hauteur") || 2700,
  }));
  return { walls, holes, rooms };
}

// Sweet Home 3D project (.sh3d: a zip holding Home.xml, centimetres): walls with thickness, doors
// and windows as pieces placed on a wall (by position), rooms as polygons; one level at a time
async function shUnzip(buf, want) {
  const d = new DataView(buf), u8 = new Uint8Array(buf);
  let e = buf.byteLength - 22;
  while (e >= 0 && d.getUint32(e, true) !== 0x06054b50) e--;
  if (e < 0) throw new Error("not a zip");
  let p = d.getUint32(e + 16, true);
  const n = d.getUint16(e + 10, true);
  for (let i = 0; i < n; i++) {
    const method = d.getUint16(p + 10, true), size = d.getUint32(p + 20, true), nl = d.getUint16(p + 28, true);
    const el = d.getUint16(p + 30, true), cl = d.getUint16(p + 32, true), off = d.getUint32(p + 42, true);
    const name = new TextDecoder().decode(u8.subarray(p + 46, p + 46 + nl));
    if (name === want) {
      const start = off + 30 + d.getUint16(off + 26, true) + d.getUint16(off + 28, true), data = u8.slice(start, start + size);
      if (method === 0) return new TextDecoder().decode(data);
      return await new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream("deflate-raw"))).text();
    }
    p += 46 + nl + el + cl;
  }
  throw new Error("no Home.xml");
}
async function shParse(buf, pickLevel) {
  const doc = new DOMParser().parseFromString(await shUnzip(buf, "Home.xml"), "application/xml");
  const num = (e, a, dflt = 0) => { const v = parseFloat(e.getAttribute(a)); return Number.isFinite(v) ? v : dflt; };
  const levels = [...doc.querySelectorAll("level")];
  let lv = null;
  if (levels.length > 1) lv = levels[pickLevel(levels.map((l) => l.getAttribute("name") || l.getAttribute("id")))]?.getAttribute("id") ?? null;
  const onLevel = (e) => !lv || e.getAttribute("level") === lv;
  const walls = [...doc.querySelectorAll("wall")].filter(onLevel)
    .map((e) => [num(e, "xStart") * 10, num(e, "yStart") * 10, num(e, "xEnd") * 10, num(e, "yEnd") * 10, num(e, "thickness", 15) * 10]);
  if (!walls.length) throw new Error("no walls");
  // a door or window goes on the wall nearest its centre
  const holes = [];
  for (const e of doc.querySelectorAll("doorOrWindow")) {
    if (!onLevel(e) && !(e.parentElement?.tagName === "furnitureGroup" && onLevel(e.parentElement))) continue;
    const x = num(e, "x") * 10, y = num(e, "y") * 10, wd = num(e, "width") * 10, ht = num(e, "height") * 10, el = num(e, "elevation") * 10;
    let best = -1, bd = Infinity, bs = 0;
    walls.forEach(([x1, y1, x2, y2], i) => {
      const dx = x2 - x1, dy = y2 - y1, L2 = dx * dx + dy * dy || 1, s = Math.max(0, Math.min(1, ((x - x1) * dx + (y - y1) * dy) / L2));
      const dd = Math.hypot(x - x1 - dx * s, y - y1 - dy * s);
      if (dd < bd) { bd = dd; best = i; bs = s * Math.sqrt(L2); }
    });
    if (best < 0 || bd > walls[best][4] + num(e, "depth") * 10) continue;
    const nm = `${e.getAttribute("name") || ""} ${e.getAttribute("catalogId") || ""}`.toLowerCase();
    const kind = /garage|basculant|sezional|up.?and.?over/.test(nm) ? 1003
      : /porta.?finestra|french|patio|balcon/.test(nm) || (el < 300 && ht > 1800 && /finestr|window/.test(nm)) ? 3001
      : /port|door|ingress|blind/.test(nm) ? (/blind|armour|security|ingresso|front/.test(nm) ? 1002 : 1001)
      // windows: small and high (cellar), tall and narrow, or the usual one
      : ht <= 700 && el >= 1300 ? 2003 : wd <= 700 && ht >= 1100 ? 2002 : 2001;
    holes.push([best, wd, bs + wd / 2, kind]);
  }
  const rooms = [...doc.querySelectorAll("room")].filter(onLevel).map((e, i) => ({
    name: e.getAttribute("name") || `Stanza ${i + 1}`, poly: [...e.querySelectorAll("point")].map((p) => [num(p, "x") * 10, num(p, "y") * 10]), h: 2700,
  })).filter((r) => r.poly.length > 2);
  return { walls, holes, rooms };
}

// the levels of a Sweet Home 3D project (names), in height order as the file keeps them
async function shLevels(buf) {
  const doc = new DOMParser().parseFromString(await shUnzip(buf, "Home.xml"), "application/xml");
  return [...doc.querySelectorAll("level")].map((l) => l.getAttribute("name") || l.getAttribute("id"));
}

// a floor without a picture: a light sheet drawn from the project (rooms, walls, a 1 m grid), or
// empty (box: the area in mm to draw in), with where the project falls on it (fit, in the cells
// of the 320 grid the walls are found on)
function planSheet(model, box = null) {
  let x0, y0, x1, y1;
  if (box) [x0, y0, x1, y1] = box;
  else {
    const X = [], Y = [];
    model.walls.forEach((v) => { X.push(v[0], v[2]); Y.push(v[1], v[3]); });
    model.rooms.forEach((r) => (r.poly || []).forEach(([x, y]) => { X.push(x); Y.push(y); }));
    const m = 1500;
    x0 = Math.min(...X) - m; x1 = Math.max(...X) + m; y0 = Math.min(...Y) - m; y1 = Math.max(...Y) + m;
  }
  const S = 1600 / Math.max(x1 - x0, y1 - y0);   // px per mm
  const W = Math.round((x1 - x0) * S), H = Math.round((y1 - y0) * S);
  const c = document.createElement("canvas"); c.width = W; c.height = H;
  const g = c.getContext("2d");
  const P = (x, y) => [(x - x0) * S, (y - y0) * S];
  g.fillStyle = "#fff"; g.fillRect(0, 0, W, H);
  g.strokeStyle = "#e6eaee"; g.lineWidth = 1;
  for (let x = Math.ceil(x0 / 1000) * 1000; x < x1; x += 1000) { g.beginPath(); g.moveTo(...P(x, y0)); g.lineTo(...P(x, y1)); g.stroke(); }
  for (let y = Math.ceil(y0 / 1000) * 1000; y < y1; y += 1000) { g.beginPath(); g.moveTo(...P(x0, y)); g.lineTo(...P(x1, y)); g.stroke(); }
  g.fillStyle = "#f3f1ec";
  model.rooms.forEach((r) => { if ((r.poly || []).length > 2) { g.beginPath(); r.poly.forEach(([x, y], i) => g[i ? "lineTo" : "moveTo"](...P(x, y))); g.closePath(); g.fill(); } });
  g.strokeStyle = "#555"; g.lineCap = "square";
  model.walls.forEach(([ax, ay, bx, by, t]) => { g.lineWidth = Math.max(2, t * S); g.beginPath(); g.moveTo(...P(ax, ay)); g.lineTo(...P(bx, by)); g.stroke(); });
  const K = 320 / Math.max(W, H);   // picture px -> grid cells
  return { image: c.toDataURL("image/jpeg", 0.85), fit: { kx: S * K, ky: S * K, x0: -x0 * S * K, y0: -y0 * S * K } };
}

// where the project goes on the picture: its outline on the outline of the house drawn there.
// First the walls found in the picture (their largest connected group), if its shape is the
// project's; else the largest blob that differs from the paper around it (walls, floors,
// furniture; a logo or a title on the side is a separate, smaller blob)
function afFit(model, base) {
  const { w, h, rgb, auto } = base;
  const X = model.walls.flatMap((v) => [v[0], v[2]]), Y = model.walls.flatMap((v) => [v[1], v[3]]);
  const t = Math.max(...model.walls.map((v) => v[4])) / 2;
  const mx0 = Math.min(...X) - t, mx1 = Math.max(...X) + t, my0 = Math.min(...Y) - t, my1 = Math.max(...Y) + t;
  const fitTo = (b) => {
    const kx = (b.x1 - b.x0) / (mx1 - mx0), ky = (b.y1 - b.y0) / (my1 - my0);
    return { kx, ky, x0: b.x0 - mx0 * kx, y0: b.y0 - my0 * ky };
  };
  // all the walls found (doors split them into pieces), less the odd stray pixel at the edges
  let wb = null;
  if (auto) {
    const xs = [], ys = [];
    for (let i = 0; i < w * h; i++) if (auto[i]) { xs.push(i % w); ys.push((i / w) | 0); }
    if (xs.length > 50) {
      xs.sort((p, q) => p - q); ys.sort((p, q) => p - q);
      const q = (v, f) => v[Math.min(v.length - 1, Math.floor(v.length * f))];
      wb = { x0: q(xs, 0.003), x1: q(xs, 0.997) + 1, y0: q(ys, 0.003), y1: q(ys, 0.997) + 1 };
    }
  }
  if (wb && (wb.x1 - wb.x0) * (wb.y1 - wb.y0) > w * h * 0.04) {
    const ratio = ((wb.x1 - wb.x0) / (wb.y1 - wb.y0)) / ((mx1 - mx0) / (my1 - my0));
    if (ratio > 0.9 && ratio < 1.11) return fitTo(wb);
  }
  // the paper: the middle colour of the picture's edge
  const edge = [];
  for (let x = 0; x < w; x++) edge.push(x, (h - 1) * w + x);
  for (let y = 0; y < h; y++) edge.push(y * w, y * w + w - 1);
  const med = (c) => { const v = edge.map((i) => rgb[i * 3 + c]).sort((p, q) => p - q); return v[v.length >> 1]; };
  const bg = [med(0), med(1), med(2)];
  const fg = new Uint8Array(w * h);
  for (let i = 0; i < w * h; i++) fg[i] = Math.hypot(rgb[i * 3] - bg[0], rgb[i * 3 + 1] - bg[1], rgb[i * 3 + 2] - bg[2]) > 28 ? 1 : 0;
  const seen = new Uint8Array(w * h);
  let best = null;
  for (let s = 0; s < w * h; s++) {
    if (!fg[s] || seen[s]) continue;
    const st = [s]; seen[s] = 1; let n = 0, x0 = w, x1 = 0, y0 = h, y1 = 0;
    while (st.length) {
      const i = st.pop(), x = i % w, y = (i - x) / w; n++;
      x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
      for (const j of [x > 0 ? i - 1 : -1, x < w - 1 ? i + 1 : -1, i - w, i + w]) if (j >= 0 && j < w * h && fg[j] && !seen[j]) { seen[j] = 1; st.push(j); }
    }
    if (!best || n > best.n) best = { n, x0, x1: x1 + 1, y0, y1: y1 + 1 };
  }
  if (!best || (best.x1 - best.x0) * (best.y1 - best.y0) < w * h * 0.1) best = { x0: w * 0.05, x1: w * 0.95, y0: h * 0.05, y1: h * 0.95 };
  // cells of the picture (320 on the long side) per millimetre, and where the project's corner falls
  const kx = (best.x1 - best.x0) / (mx1 - mx0), ky = (best.y1 - best.y0) / (my1 - my0);
  return { kx, ky, x0: best.x0 - mx0 * kx, y0: best.y0 - my0 * ky };
}

// the project in the 3D world (the picture is 1 wide, centred): walls, holes, rooms as polygons
function afWorld(model, fit, w, h) {
  const P = (x, y) => [(fit.x0 + x * fit.kx) / w - 0.5, (fit.y0 + y * fit.ky) / w - h / w / 2];
  const k = (fit.kx + fit.ky) / 2 / w;   // world units per mm
  // walls changed by hand: taken away (an open space) or made of glass (a glass wall)
  const hidden = new Set(model.hidden || []), glassy = new Set(model.glass || []);
  // a room can have its own colour (e.g. a wooden shed): its walls take it
  const tint = {};
  model.rooms.forEach((r) => { if (Array.isArray(r.color)) (r.walls || []).forEach((i) => { tint[i] = r.color.map((c) => c / 255); }); });
  const walls = model.walls.map(([x1, y1, x2, y2, t], i) => ({ a: P(x1, y1), b: P(x2, y2), t: t * k, len: Math.hypot(x2 - x1, y2 - y1), hidden: hidden.has(i), glass: glassy.has(i), color: tint[i] }));
  model.holes.forEach(([iw, large, dc, kind]) => {
    const wl = walls[iw];
    if (!wl || !wl.len) return;
    (wl.holes ||= []).push({ s0: Math.max(0, (dc - large) / wl.len), s1: Math.min(1, dc / wl.len), kind });
  });
  // a room: its walls joined end to end into a polygon
  const key = (p) => `${p[0]},${p[1]}`;
  const rooms = model.rooms.map((r) => {
    if (r.poly?.length > 2) return { name: r.name, poly: [...r.poly, r.poly[0]].map(([x, y]) => P(x, y)) };   // drawn as a polygon (Sweet Home 3D)
    const segs = r.walls.map((i) => model.walls[i]).filter(Boolean).map((v) => [[v[0], v[1]], [v[2], v[3]]]);
    if (segs.length < 3) return null;
    const poly = [segs[0][0], segs[0][1]], used = new Set([0]);
    for (let n = 0; n < segs.length; n++) {
      const end = key(poly[poly.length - 1]);
      const i = segs.findIndex((sg, j) => !used.has(j) && (key(sg[0]) === end || key(sg[1]) === end));
      if (i < 0) break;
      used.add(i);
      poly.push(key(segs[i][0]) === end ? segs[i][1] : segs[i][0]);
    }
    return { name: r.name, poly: poly.map(([x, y]) => P(x, y)) };
  }).filter(Boolean);
  // columns (a pillar where walls meet), as wide as the thickest wall there
  const columns = (model.columns || []).map(([x, y]) => {
    const th = Math.max(200, ...model.walls.filter((v) => (v[0] === x && v[1] === y) || (v[2] === x && v[3] === y)).map((v) => v[4]));
    return { c: P(x, y), s: th * 1.2 * k };
  });
  // stairs: a box drawn from where they start to where they arrive
  const stairs = (model.stairs || []).map(([x1, y1, x2, y2, down]) => ({ a: P(x1, y1), b: P(x2, y2), down: Boolean(down), horiz: Math.abs(x2 - x1) >= Math.abs(y2 - y1),
    n: Math.max(3, Math.round(Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1)) / 280)) }));
  const rect = (v) => ({ a: P(v[0], v[1]), b: P(v[2], v[3]), mm: v });
  const terraces = (model.terraces || []).map(rect), pergolas = (model.pergolas || []).map(rect), fences = (model.fences || []).map(rect);
  // walls at half their height (a doll's house): the rooms stay visible from above
  return { walls, rooms, columns, stairs, terraces, pergolas, fences, k, H: (model.rooms[0]?.h || 2700) * k * 0.5 };
}

// a project made from the walls found in the picture (one cell = 10 cm), so that a plan with no
// ArchiFacile file gets windows and doors too: each straight piece of wall becomes a wall; light
// blue on a wall (as plans draw windows) becomes a window; a short gap between two pieces of the
// same wall becomes a door
function imgModel(base, edits) {
  const { w, h, rgb } = base;
  const d = w3dWalls(base, edits);
  const win = new Uint8Array(w * h);
  for (let i = 0; i < w * h; i++) {
    const r = rgb[i * 3], g = rgb[i * 3 + 1], b = rgb[i * 3 + 2];
    win[i] = b > 170 && b - r > 25 && g > r ? 1 : 0;
  }
  const m = new Uint8Array(w * h);
  for (let i = 0; i < w * h; i++) m[i] = d.m[i] || win[i] ? 1 : 0;
  // walls along x: on each row the long runs; runs on following rows that overlap make one wall
  // (its ends: the middle of its rows' ends, so a window a bit wider than the wall does not count)
  const L = 8;
  const bands = (horiz) => {
    const A = horiz ? h : w, B = horiz ? w : h, at = (u, v) => horiz ? m[u * w + v] : m[v * w + u];
    const done = [], open = [];
    for (let u = 0; u <= A; u++) {
      const runs = [];
      if (u < A) for (let v = 0; v < B; v++) {
        if (!at(u, v)) continue;
        let e = v; while (e + 1 < B && at(u, e + 1)) e++;
        if (e + 1 - v >= L) runs.push([v, e + 1]);
        v = e;
      }
      const next = [];
      for (const c of open) {
        const k = runs.findIndex(([v0, v1]) => Math.min(v1, c.v1) - Math.max(v0, c.v0) > 0.5 * Math.min(v1 - v0, c.v1 - c.v0));
        if (k < 0) { done.push(c); continue; }
        const [v0, v1] = runs.splice(k, 1)[0];
        c.rows.push([v0, v1]); c.v0 = v0; c.v1 = v1; next.push(c);
      }
      runs.forEach(([v0, v1]) => next.push({ u0: u, rows: [[v0, v1]], v0, v1 }));
      open.length = 0; open.push(...next);
    }
    const med = (arr) => { const q = [...arr].sort((p, r) => p - r); return q[q.length >> 1]; };
    return done.map((c) => [horiz ? "h" : "v", c.u0 + c.rows.length / 2, med(c.rows.map((r) => r[0])), med(c.rows.map((r) => r[1])), c.rows.length]);
  };
  let segs = [...bands(true), ...bands(false)];
  // pieces of the same wall split by a door: joined, the gap remembered
  // thin strips are the edges of something wider (a window sticking out of the wall), not walls
  const tk = [...segs.map((v) => v[4])].sort((p, q) => p - q)[segs.length >> 1] || 1;
  segs = segs.filter((v) => v[4] >= tk * 0.6);
  segs.sort((p, q) => p[2] - q[2]);
  const out = [];
  for (const sg of segs) {
    const last = out.find((o) => o[0] === sg[0] && Math.abs(o[1] - sg[1]) <= 1.5 && sg[2] >= o[2] && sg[2] <= o[3] + Math.max(12, tk * 6));
    if (!last) { out.push(sg); continue; }
    if (sg[2] > last[3]) {
      // a door only where the gap is empty (not where another wall crosses)
      let full = 0;
      for (let p = last[3]; p < sg[2]; p++) {
        const x = sg[0] === "h" ? p : Math.round(sg[1]), y = sg[0] === "h" ? Math.round(sg[1]) : p;
        if (x >= 0 && y >= 0 && x < w && y < h) { const j = y * w + x; if (m[j] || rgb[j * 3] + rgb[j * 3 + 1] + rgb[j * 3 + 2] < 420) full++; }
      }
      if (sg[2] - last[3] >= 5 && full < (sg[2] - last[3]) / 2) (last.gaps ||= []).push([last[3] - last[2], sg[2] - last[2]]);
    }
    last[3] = Math.max(last[3], sg[3]);
  }
  const C = 100, walls = [], holes = [];
  out.forEach((sg) => {
    const [ax, at, a, b, t] = sg, i = walls.length;
    walls.push(ax === "h" ? [a * C, at * C, b * C, at * C, Math.max(1, t) * C] : [at * C, a * C, at * C, b * C, Math.max(1, t) * C]);
    (sg.gaps || []).forEach(([g0, g1]) => holes.push([i, (g1 - g0) * C, g1 * C, 1001]));
    // windows: runs of light blue along the middle of the wall
    let run = -1;
    for (let p = a; p <= b; p++) {
      const x = ax === "h" ? p : Math.round(at), y = ax === "h" ? Math.round(at) : p;
      const on = p < b && x >= 0 && y >= 0 && x < w && y < h && win[Math.min(h - 1, y) * w + Math.min(w - 1, x)];
      if (on && run < 0) run = p;
      if (!on && run >= 0) { if (p - run >= 3) holes.push([i, (p - run) * C, (p - a) * C, 2001]); run = -1; }
    }
  });
  return { model: { walls, holes, rooms: [] }, fit: { kx: 1 / C, ky: 1 / C, x0: 0, y0: 0 } };
}

// a room's outline (mm): its own polygon, or its walls joined end to end
function afRoomPoly(model, r) {
  if (r.poly?.length > 2) return r.poly;
  const key = (p) => `${p[0]},${p[1]}`;
  const segs = (r.walls || []).map((i) => model.walls[i]).filter(Boolean).map((v) => [[v[0], v[1]], [v[2], v[3]]]);
  if (segs.length < 3) return null;
  const poly = [segs[0][0], segs[0][1]], used = new Set([0]);
  for (let i = 0; i < segs.length; i++) {
    const e = key(poly[poly.length - 1]), j = segs.findIndex((sg, q) => !used.has(q) && (key(sg[0]) === e || key(sg[1]) === e));
    if (j < 0) break;
    used.add(j); poly.push(key(segs[j][0]) === e ? segs[j][1] : segs[j][0]);
  }
  return poly;
}
const inPoly = ([x, y], poly) => {
  let r = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i], [xj, yj] = poly[j];
    if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) r = !r;
  }
  return r;
};

// a floor's project drawn as a plan (SVG), on the picture's own grid and size: walls, doors and
// windows, glass walls, columns, the rooms with their names
function w3dSvg(pl, base) {
  const model = pl.walls.model, f = pl.walls.fit || afFit(model, base), { w, h, img } = base;
  const P = (x, y) => [f.x0 + x * f.kx, f.y0 + y * f.ky], k = (f.kx + f.ky) / 2, n = (v) => +v.toFixed(2);
  const hidden = new Set(model.hidden || []), glass = new Set(model.glass || []);
  const o = [`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" width="${img.naturalWidth || img.width}" height="${img.naturalHeight || img.height}" preserveAspectRatio="none" font-family="Roboto, Helvetica, Arial, sans-serif">`,
    `<rect width="${w}" height="${h}" fill="#f6f4ef"/>`];
  const key = (p) => `${p[0]},${p[1]}`;
  const polys = (model.rooms || []).map((r) => {
    if (r.poly?.length > 2) return { name: r.name, poly: [...r.poly, r.poly[0]].map(([x, y]) => P(x, y)) };
    const segs = r.walls.map((i) => model.walls[i]).filter(Boolean).map((v) => [[v[0], v[1]], [v[2], v[3]]]);
    if (segs.length < 3) return null;
    const poly = [segs[0][0], segs[0][1]], used = new Set([0]);
    for (let i = 0; i < segs.length; i++) {
      const e = key(poly[poly.length - 1]), j = segs.findIndex((sg, q) => !used.has(q) && (key(sg[0]) === e || key(sg[1]) === e));
      if (j < 0) break;
      used.add(j); poly.push(key(segs[j][0]) === e ? segs[j][1] : segs[j][0]);
    }
    return { name: r.name, poly: poly.map(([x, y]) => P(x, y)) };
  }).filter(Boolean);
  polys.forEach((r) => o.push(`<polygon points="${r.poly.map(([x, y]) => `${n(x)},${n(y)}`).join(" ")}" fill="#ffffff"/>`));
  model.walls.forEach(([x1, y1, x2, y2, t], i) => {
    if (hidden.has(i)) return;
    const [a, b] = [P(x1, y1), P(x2, y2)];
    o.push(glass.has(i) ? `<line x1="${n(a[0])}" y1="${n(a[1])}" x2="${n(b[0])}" y2="${n(b[1])}" stroke="#7cc4ea" stroke-width="${n(t * k * 0.5)}"/>`
      : `<line x1="${n(a[0])}" y1="${n(a[1])}" x2="${n(b[0])}" y2="${n(b[1])}" stroke="#3b4048" stroke-width="${n(t * k)}" stroke-linecap="square"/>`);
  });
  model.holes.forEach(([iw, large, dc, kind]) => {
    const v = model.walls[iw];
    if (!v || hidden.has(iw) || glass.has(iw)) return;
    const L = Math.hypot(v[2] - v[0], v[3] - v[1]) || 1, ux = (v[2] - v[0]) / L, uy = (v[3] - v[1]) / L;
    const d0 = Math.max(0, dc - large), d1 = Math.min(L, dc);
    const a = P(v[0] + ux * d0, v[1] + uy * d0), b = P(v[0] + ux * d1, v[1] + uy * d1), t = v[4] * k;
    const ln = (col, wd) => `<line x1="${n(a[0])}" y1="${n(a[1])}" x2="${n(b[0])}" y2="${n(b[1])}" stroke="${col}" stroke-width="${n(wd)}"/>`;
    if (kind === 2001 || kind === 2002 || kind === 2003 || kind === 3001) o.push(ln("#5aa9d6", t * 1.15), ln("#bfe3f5", t * 0.8));
    else o.push(ln("#ffffff", t * 1.1));
  });
  (model.fences || []).forEach((fv) => {
    const [x1, y1, x2, y2] = fv, [a, b] = [P(x1, y1), P(x2, y2)], lw = n(Math.max(w, h) * 0.003);
    o.push(`<line x1="${n(a[0])}" y1="${n(a[1])}" x2="${n(b[0])}" y2="${n(b[1])}" stroke="${W3D_FENCES[fv[5] || 0][1]}" stroke-width="${lw}" stroke-dasharray="${lw * 3} ${lw * 1.5}"/>`);
  });
  for (const [key, fill, line] of [["terraces", "#e3d3c0", "#8d6e63"], ["pergolas", "none", "#607d8b"]]) {
    (model[key] || []).forEach(([x1, y1, x2, y2, wall]) => {
      const [a, b] = [P(x1, y1), P(x2, y2)], lw = n(Math.max(w, h) * (wall ? 0.008 : 0.003));
      o.push(`<rect x="${n(Math.min(a[0], b[0]))}" y="${n(Math.min(a[1], b[1]))}" width="${n(Math.abs(b[0] - a[0]))}" height="${n(Math.abs(b[1] - a[1]))}" fill="${fill}" stroke="${line}" stroke-width="${lw}"${key === "pergolas" ? ` stroke-dasharray="${lw * 3} ${lw * 2}"` : ""}/>`);
    });
  }
  (model.stairs || []).forEach(([x1, y1, x2, y2, down]) => {
    const [a, b] = [P(x1, y1), P(x2, y2)], horiz = Math.abs(x2 - x1) >= Math.abs(y2 - y1), nn = Math.max(3, Math.round(Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1)) / 280));
    const X = Math.min(a[0], b[0]), Y = Math.min(a[1], b[1]), W = Math.abs(b[0] - a[0]), H2 = Math.abs(b[1] - a[1]), lw = n(Math.max(w, h) * 0.002);
    o.push(`<rect x="${n(X)}" y="${n(Y)}" width="${n(W)}" height="${n(H2)}" fill="${down ? "#c9c2b5" : "#ece6da"}" stroke="#b9ad97" stroke-width="${lw}"/>`);
    for (let i = 1; i < nn; i++) { const q = i / nn; o.push(horiz ? `<line x1="${n(a[0] + (b[0] - a[0]) * q)}" y1="${n(a[1])}" x2="${n(a[0] + (b[0] - a[0]) * q)}" y2="${n(b[1])}" stroke="#b9ad97" stroke-width="${lw}"/>`
      : `<line x1="${n(a[0])}" y1="${n(a[1] + (b[1] - a[1]) * q)}" x2="${n(b[0])}" y2="${n(a[1] + (b[1] - a[1]) * q)}" stroke="#b9ad97" stroke-width="${lw}"/>`); }
  });
  (model.columns || []).forEach(([x, y]) => { const [px, py] = P(x, y), r = 160 * k; o.push(`<rect x="${n(px - r)}" y="${n(py - r)}" width="${n(2 * r)}" height="${n(2 * r)}" fill="#3b4048"/>`); });
  const fs = Math.max(w, h) * 0.022;
  polys.forEach(({ name, poly }) => {
    let A = 0, cx = 0, cy = 0;
    for (let i = 0; i < poly.length - 1; i++) { const [xa, ya] = poly[i], [xb, yb] = poly[i + 1], cr = xa * yb - xb * ya; A += cr; cx += (xa + xb) * cr; cy += (ya + yb) * cr; }
    if (Math.abs(A) < 1e-6) return;
    cx /= 3 * A; cy /= 3 * A;
    const area = Math.abs(A) / 2 / (f.kx * f.ky) / 1e6;
    const xs = poly.map((p) => p[0]), ys = poly.map((p) => p[1]), small = Math.min(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) < fs * 4;
    const esc2 = String(name).replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
    o.push(`<text x="${n(cx)}" y="${n(cy)}" font-size="${n(small ? fs * 0.6 : fs)}" text-anchor="middle" fill="#2f343b" font-weight="500">${esc2}</text>`);
    if (!small) o.push(`<text x="${n(cx)}" y="${n(cy + fs)}" font-size="${n(fs * 0.65)}" text-anchor="middle" fill="#8a919b">${area.toFixed(1).replace(".", ",")} m²</text>`);
  });
  o.push("</svg>");
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(o.join(""))}`;
}

// the facade's colour, by default (a warm plaster); the choices offered
const W3D_FACADE = [222, 205, 178];
const W3D_FACADES = [[222, 205, 178], [245, 243, 236], [236, 214, 140], [178, 74, 52], [160, 160, 158]];

// which points are outside the house: the walls drawn on a grid (doors and windows ignored,
// so the outline is closed), then everything reachable from the edge without crossing one
function w3dOutside(world) {
  const pts = world.walls.flatMap((wl) => [wl.a, wl.b]);
  if (!pts.length) return Object.assign(() => false, { cell: 0 });
  const x0 = Math.min(...pts.map((p) => p[0])), x1 = Math.max(...pts.map((p) => p[0]));
  const z0 = Math.min(...pts.map((p) => p[1])), z1 = Math.max(...pts.map((p) => p[1]));
  const N = 240, cell = Math.max(x1 - x0, z1 - z0) / (N - 20) || 1;
  const ox = x0 - cell * 10, oz = z0 - cell * 10, W = Math.ceil((x1 - x0) / cell) + 21, H = Math.ceil((z1 - z0) / cell) + 21;
  const wall = new Uint8Array(W * H);
  for (const wl of world.walls) {
    if (wl.hidden) continue;
    const L = Math.hypot(wl.b[0] - wl.a[0], wl.b[1] - wl.a[1]), n = Math.ceil(L / cell * 2) + 1, r = Math.max(1, Math.ceil(wl.t / 2 / cell));
    for (let i = 0; i <= n; i++) {
      const cx = Math.round((wl.a[0] + (wl.b[0] - wl.a[0]) * i / n - ox) / cell), cz = Math.round((wl.a[1] + (wl.b[1] - wl.a[1]) * i / n - oz) / cell);
      for (let dz = -r; dz <= r; dz++) for (let dx = -r; dx <= r; dx++) { const x = cx + dx, z = cz + dz; if (x >= 0 && z >= 0 && x < W && z < H) wall[z * W + x] = 1; }
    }
  }
  const out = new Uint8Array(W * H), st = [0];
  out[0] = 1;
  while (st.length) {
    const i = st.pop(), x = i % W;
    for (const j of [x > 0 ? i - 1 : -1, x < W - 1 ? i + 1 : -1, i - W, i + W]) if (j >= 0 && j < W * H && !out[j] && !wall[j]) { out[j] = 1; st.push(j); }
  }
  const f = ([x, z]) => { const gx = Math.round((x - ox) / cell), gz = Math.round((z - oz) / cell); return gx < 0 || gz < 0 || gx >= W || gz >= H || out[gz * W + gx] === 1; };
  return Object.assign(f, { cell });
}

// floors: parquet, tiles or concrete, drawn at their real size (mm, through the world's scale)
const W3D_FLOORS = {
  parquet: "Parquet chiaro", parquet_noce: "Parquet noce", parquet_scuro: "Parquet scuro",
  piastrelle: "Piastrelle bianche", piastrelle_beige: "Piastrelle beige", piastrelle_grigie: "Piastrelle grigie", piastrelle_antracite: "Piastrelle antracite",
  cemento: "Cemento", piantina: "Disegno originale",
};
// what each hole is: [name, colour in the 2D editor]
// fences: [x1, y1, x2, y2, gates, type]; gates [[mm from the start, 0 pedestrian | 1 for the car]]
// (an older fence has one number there: a pedestrian gate). Types: what a tap turns it into next
const W3D_FENCES = [["Rete verde", "#7cb342"], ["Rete con pali in legno", "#a1887f"], ["Ferro", "#455a64"], ["Staccionata in legno", "#8d6e63"], ["Muretto e ringhiera", "#9e9e9e"]];
const W3D_GATE_W = [1000, 3600];
const fenceGates = (f) => (f[4] == null ? [] : typeof f[4] === "number" ? [[f[4], 0]] : f[4]);
const W3D_HOLE = { 2001: ["Finestra", "#29b6f6"], 2002: ["Finestra verticale", "#fdd835"], 2003: ["Finestra piccola", "#f06292"], 3001: ["Portafinestra", "#7e57c2"], 1001: ["Porta", "#8d6e63"], 1002: ["Porta blindata", "#37474f"], 1003: ["Basculante", "#3949ab"], [-1]: ["Passaggio", "#bdbdbd"] };
// colours to choose: shutters, doors, the armoured door
const W3D_COLORS = {
  shutter: [["Marrone", [92, 56, 36]], ["Verde", [62, 96, 64]], ["Bianco", [236, 236, 230]], ["Antracite", [60, 62, 66]], ["Legno chiaro", [176, 128, 82]]],
  door: [["Legno", [140, 94, 56]], ["Noce", [104, 66, 40]], ["Bianco", [240, 238, 232]], ["Grigio", [150, 150, 150]]],
  fence: [["Verde", [56, 110, 60]], ["Antracite", [60, 62, 66]], ["Grigio", [150, 150, 150]], ["Legno", [150, 104, 64]]],
  pergola: [["Legno", [150, 104, 64]], ["Noce", [104, 66, 40]], ["Bianco", [236, 236, 230]], ["Antracite", [60, 62, 66]]],
  stairs: [["Pietra chiara", [222, 216, 205]], ["Marmo bianco", [242, 240, 236]], ["Legno", [176, 128, 82]], ["Grigio", [150, 150, 150]], ["Antracite", [70, 72, 76]]],
  garage: [["Verde", [46, 94, 62]], ["Grigio", [150, 150, 150]], ["Bianco", [236, 236, 230]], ["Marrone", [104, 66, 40]], ["Antracite", [60, 62, 66]]],
  armored: [["Antracite", [60, 62, 66]], ["Marrone scuro", [78, 54, 40]], ["Verde scuro", [40, 70, 52]], ["Bianco", [236, 236, 230]]],
};
const W3D_WOOD = { parquet: ["#c8955c", "#bd8a52", "#d2a067", "#b98450"], parquet_noce: ["#8a5a35", "#7f5230", "#94623b", "#7a4e2d"], parquet_scuro: ["#4d3527", "#45301f", "#563b2b", "#3f2b1e"] };
const W3D_TILE = { piastrelle: ["#e9e6e0", "#c9c4bb"], piastrelle_beige: ["#d9c7a7", "#b9a787"], piastrelle_grigie: ["#a9aaa8", "#8b8c8a"], piastrelle_antracite: ["#4b4d50", "#3a3c3e"] };
function w3dFloorKind(name) {
  const n = (name || "").toLowerCase();
  return /bagno|cucin|lavand|wc|servizi|doccia|scale|ingress/.test(n) ? "piastrelle" : /garage|box|cantin|locale tecnico|centrale termica/.test(n) ? "cemento" : "parquet";
}
function w3dFloorPattern(g, kind, pxmm) {
  const c = document.createElement("canvas");
  if (W3D_WOOD[kind]) {
    const pw = Math.max(4, 140 * pxmm), pl = pw * 7;
    c.width = Math.round(pw * 4); c.height = Math.round(pl);
    const x = c.getContext("2d"), tones = W3D_WOOD[kind];
    for (let i = 0; i < 4; i++) {
      const o = (i % 2) * pl / 2;
      for (const y of [o - pl, o]) { x.fillStyle = tones[(i + (y > 0 ? 1 : 0)) % 4]; x.fillRect(i * pw, y, pw, pl); }
    }
    x.strokeStyle = "rgba(90,55,25,.35)"; x.lineWidth = 1;
    for (let i = 0; i <= 4; i++) { x.beginPath(); x.moveTo(i * pw, 0); x.lineTo(i * pw, c.height); x.stroke(); }
    for (let i = 0; i < 4; i++) { const y = (i % 2) * pl / 2; x.beginPath(); x.moveTo(i * pw, y); x.lineTo((i + 1) * pw, y); x.stroke(); }
  } else if (W3D_TILE[kind]) {
    const t = Math.max(6, 400 * pxmm);
    c.width = c.height = Math.round(t);
    const x = c.getContext("2d");
    x.fillStyle = W3D_TILE[kind][0]; x.fillRect(0, 0, c.width, c.height);
    x.strokeStyle = W3D_TILE[kind][1]; x.lineWidth = Math.max(1, t / 60); x.strokeRect(0, 0, c.width, c.height);
  } else {
    c.width = c.height = 64;
    const x = c.getContext("2d");
    x.fillStyle = "#b9b7b2"; x.fillRect(0, 0, 64, 64);
    for (let i = 0; i < 260; i++) { x.fillStyle = `rgba(${Math.random() < 0.5 ? "255,255,255" : "0,0,0"},0.06)`; x.fillRect(Math.random() * 64, Math.random() * 64, 2, 2); }
  }
  return g.createPattern(c, "repeat");
}

const M4 = {
  persp(fov, a, n, f) { const t = 1 / Math.tan(fov / 2); return [t / a, 0, 0, 0, 0, t, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0]; },
  look(e, c, u) {
    const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
    const nrm = (v) => { const l = Math.hypot(...v) || 1; return v.map((x) => x / l); };
    const crs = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    const z = nrm(sub(e, c)), x = nrm(crs(u, z)), y = crs(z, x);
    return [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, e), -dot(y, e), -dot(z, e), 1];
  },
  mul(a, b) {
    const o = new Array(16);
    for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) {
      let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + j] * b[i * 4 + k]; o[i * 4 + j] = s;
    }
    return o;
  },
};

class Walls3D {
  constructor(onView) {
    this.onView = onView;   // the view changed (to remember it)
    this.view = { yaw: -0.45, pitch: 0.95, zoom: 1 };
    this.canvas = document.createElement("canvas");
    this.canvas.className = "w3c";
    this.gl = this.canvas.getContext("webgl", { antialias: true, alpha: true });
    if (!this.gl) return;
    // the screen went off / the browser took the 3D away: hide the zones (they
    // would stay at stale places on a black canvas), rebuild when it is back
    this.canvas.addEventListener("webglcontextlost", (e) => {
      e.preventDefault();
      this.lost = true;
      this.host?.classList.add("w3lost");
    });
    this.canvas.addEventListener("webglcontextrestored", () => {
      this.lost = false;
      this._initGL();
      this.src = null;   // upload everything again
      this.host?.classList.remove("w3lost");
      if (this._last) this.mount(...this._last);
    });
    this._initGL();
    this._bind();
  }

  _initGL() {
    const gl = this.gl;
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
    const prog = (vs, fs) => { const p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(p); return p; };
    this.pWall = prog(`attribute vec3 p; attribute vec3 n; attribute vec3 c; uniform mat4 m; varying vec3 vc;
      void main(){ gl_Position = m * vec4(p, 1.0); float l = 0.62 + 0.38 * max(dot(n, normalize(vec3(-0.4, 1.0, 0.55))), 0.0); vc = c * l; }`,
      `precision mediump float; uniform float al; varying vec3 vc; void main(){ gl_FragColor = vec4(vc, al); }`);
    this.pFloor = prog(`attribute vec3 p; attribute vec2 uv; uniform mat4 m; varying vec2 vu; void main(){ gl_Position = m * vec4(p, 1.0); vu = uv; }`,
      `precision mediump float; uniform sampler2D t; varying vec2 vu; void main(){ vec4 c = texture2D(t, vu); gl_FragColor = vec4(mix(c.rgb, vec3(1.0), 0.12), 1.0); }`);
    this.bWall = gl.createBuffer(); this.bGlass = gl.createBuffer(); this.bFan = gl.createBuffer(); this.bSens = gl.createBuffer(); this.bFloor = gl.createBuffer(); this.tex = gl.createTexture();
  }

  get ok() { return Boolean(this.gl); }

  // put the 3D into `host` (redrawn by the panel: the canvas is kept and moved in)
  // hot: [x %, y %] of the open zones: their room turns red
  // fans: the movement detectors, [{ id, x %, y %, dir (deg), on }]: the area each one covers
  async mount(host, plan, hot = [], fans = []) {
    if (!this.gl) return;
    this._last = [host, plan, hot, fans];
    host.prepend(this.canvas);
    if (this.host && this.host !== host) this.host.classList.remove("w3lost");
    this.host = host;
    host.classList.toggle("w3lost", Boolean(this.lost));
    if (this.lost) return;
    let hs = 5381; for (const ch of plan.walls?.edits || "") hs = (hs * 33 + ch.charCodeAt(0)) | 0;
    const src = `${plan.walls?.sens ?? ""}|${plan.walls?.color ?? ""}|${plan.walls?.tol ?? ""}|${hs}|${JSON.stringify(plan.walls?.fit || "")}|${plan.walls?.model?.walls?.length || 0}|${plan.walls?.model?.hidden || ""}|${plan.walls?.model?.glass || ""}|${JSON.stringify(plan.walls?.model?.columns || "")}|${JSON.stringify(plan.walls?.model?.stairs || "")}|${JSON.stringify(plan.walls?.model?.terraces || "")}|${JSON.stringify(plan.walls?.model?.pergolas || "")}|${JSON.stringify(plan.walls?.model?.fences || "")}|${(plan.walls?.clean || "").length}|${plan.walls?.hot || ""}|${JSON.stringify((plan.walls?.model?.rooms || []).map((r) => r.color || 0))}|${JSON.stringify(plan.walls?.model?.holes || "")}|${JSON.stringify(plan.walls?.model?.walls || []).length}:${(plan.walls?.model?.walls || []).flat().reduce((a, v) => (a * 31 + Math.round(v)) | 0, 0)}|${(plan.walls?.clean || "").slice(-40)}|${plan.image}|${plan.walls?.facade || ""}|${JSON.stringify(plan.walls?.floors || "")}|${JSON.stringify(plan.walls?.colors || "")}|${this.tall ? 1 : 0}`;
    // the look: the colour outside (the facade) and the floor of each room
    this.style = { facade: plan.walls?.facade, floors: plan.walls?.floors || {}, colors: plan.walls?.colors || {} };
    if (this.src !== src) {
      this.src = src; this.data = null; this.hotKey = null;
      const d = await w3dAnalyse(plan).catch(() => null);
      if (this.src !== src || !d) return;
      this.data = d; this._build(); this.fanKey = null;
    }
    const key = JSON.stringify(hot);
    if (this.data && key !== this.hotKey) { this.hotKey = key; this._floor(hot); }
    const fkey = JSON.stringify(fans);
    if (this.data && fkey !== this.fanKey) { this.fanKey = fkey; this._fans(fans); }
    this.draw();
  }

  // a metre in the 3D world: real in a project, else a guess (a plan about 30 m wide)
  get metre() { return this.data?.world ? this.data.world.k * 1000 : 1 / 30; }

  // where a zone on the plan (%) is in the 3D world
  _world(x, y) { return [x / 100 - 0.5, (y / 100 - 0.5) * this.data.aspect]; }

  // a 90° fan on the floor in front of each detector: grey, red when it detects
  _fans(fans) {
    const gl = this.gl, v = [], sv = [], y = 0.003, N = 18, M = this.metre, H = this.wallH || 0.075;
    // a box turned to `a`, centred on (cx, cz), w across, d deep, from y0 to y1
    const box = (cx, cz, a, w, d, y0, y1, col) => {
      const ux = Math.cos(a), uz = Math.sin(a), vx = -uz, vz = ux;
      const P = (s, t) => [cx + ux * s + vx * t, cz + uz * s + vz * t];
      const c = [P(-d / 2, -w / 2), P(d / 2, -w / 2), P(d / 2, w / 2), P(-d / 2, w / 2)];
      const q = (A, B, C, D, n) => { for (const p of [A, B, C, A, C, D]) sv.push(...p, ...n, ...col); };
      const V = (p, yy) => [p[0], yy, p[1]];
      q(V(c[0], y1), V(c[1], y1), V(c[2], y1), V(c[3], y1), [0, 1, 0]);
      q(V(c[1], y0), V(c[2], y0), V(c[2], y1), V(c[1], y1), [ux, 0, uz]);
      q(V(c[3], y0), V(c[0], y0), V(c[0], y1), V(c[3], y1), [-ux, 0, -uz]);
      q(V(c[0], y0), V(c[1], y0), V(c[1], y1), V(c[0], y1), [-vx, 0, -vz]);
      q(V(c[2], y0), V(c[3], y0), V(c[3], y1), V(c[2], y1), [vx, 0, vz]);
    };
    const s = Math.max(M * 0.12, 0.003), top = Math.max(H * 0.92, s * 3);
    this.fanList = fans.map((f) => {
      let [cx, cz] = this._world(f.x, f.y), b0 = f.dir * Math.PI / 180;
      const a0 = f.dir * Math.PI / 180, R = f.r * M;
      // outdoors: an outdoor kind, or any detector placed outside the house (a curtain outside)
      const outdoor = f.out || Boolean(this.outside?.([cx, cz]));
      // on the wall: the nearest wall (within about a metre and a half) holds it, facing the room;
      // near a second wall, across it, the detector goes in the corner, looking between the two
      const walls = (this.data.world?.walls || []).filter((wl) => !wl.hidden).map((wl) => {
        const dx = wl.b[0] - wl.a[0], dz = wl.b[1] - wl.a[1], L = Math.hypot(dx, dz) || 1, ux = dx / L, uz = dz / L;
        const t = Math.max(0, Math.min(L, (cx - wl.a[0]) * ux + (cz - wl.a[1]) * uz));
        const qx = wl.a[0] + ux * t, qz = wl.a[1] + uz * t, d = Math.hypot(cx - qx, cz - qz);
        let nx = -uz, nz = ux;
        if ((cx - qx) * nx + (cz - qz) * nz < 0 || (d < wl.t / 2 && Math.cos(a0) * nx + Math.sin(a0) * nz < 0)) { nx = -nx; nz = -nz; }
        // an outdoor detector goes on the outside of an outer wall, one inside on the inside
        const o = wl.t / 2 + (this.outside?.cell || 0) * 2, out = this.outside;
        const outN = out ? out([qx + nx * o, qz + nz * o]) : false, outO = out ? out([qx - nx * o, qz - nz * o]) : false;
        let ok = true;
        if (out && outdoor) { if (!outN && outO) { nx = -nx; nz = -nz; } else if (!outN) ok = false; }
        else if (out && !outdoor && outN && !outO) { nx = -nx; nz = -nz; }
        return { ux, uz, nx, nz, qx, qz, d, t: wl.t, a: wl.a, ok };
      }).filter((w2) => w2.ok && w2.d < M * (outdoor ? 2.5 : 1.5)).sort((p, q) => p.d - q.d);
      if (walls.length) {
        const w1 = walls[0], off = w1.t / 2 + s * 0.46;
        cx = w1.qx + w1.nx * off; cz = w1.qz + w1.nz * off;
        // (an outdoor one stays on its wall: an outer corner sticks out, it would float)
        const w2 = outdoor ? null : walls.find((w3) => Math.abs(w3.ux * w1.ux + w3.uz * w1.uz) < 0.3 && w3.d < M * 1.2);
        if (w2) {   // slide along the first wall up to the second one's face
          const dist = (cx - w2.a[0]) * w2.nx + (cz - w2.a[1]) * w2.nz, along = w1.ux * w2.nx + w1.uz * w2.nz;
          if (Math.abs(along) > 0.5) { const move = (w2.t / 2 + s * 0.46 - dist) / along; cx += w1.ux * move; cz += w1.uz * move; }
          b0 = Math.atan2(w1.nz + w2.nz, w1.nx + w2.nx);
        } else b0 = Math.atan2(w1.nz, w1.nx);
      }
      const col = f.on ? [0.9, 0.2, 0.18] : [0.35, 0.5, 0.75], A = (f.ang ?? 90) * Math.PI / 180;
      // what it covers: on the floor, and a see-through "tent" from the lens down to the floor's edge
      // a curtain hangs lower (beside the window it guards) and is only a thin sheet: no area on the floor
      const curtain = (f.ang ?? 90) < 30, tp = curtain ? Math.max(s * 3, H * 0.6) : top;
      const lens = [cx + Math.cos(b0) * s * 0.5, tp - s * 0.95, cz + Math.sin(b0) * s * 0.5];
      // a detector does not see through walls, windows or closed doors: each ray stops at the
      // first one it meets (an open passage lets it through)
      // (with a project it was moved onto its wall above; on a picture its own wall is skipped)
      const reach = (ang) => fanReach(this.data, cx, cz, ang, R, this.data.world?.walls?.length ? 0 : M * 0.4);
      const NR = 36, ray = [];
      if (curtain) {   // a curtain: one wide upright sheet, from the lens out to where it stops and down to the floor
        const r = reach(a0), fx = cx + Math.cos(a0) * r, fz = cz + Math.sin(a0) * r, c2 = col.map((c) => c * 0.9 + 0.1);
        const ly = lens[1], tri = (p, q, w2) => { for (const [x, yy, z] of [p, q, w2]) v.push(x, yy, z, 0, 1, 0, ...c2); };
        tri(lens, [fx, ly, fz], [fx, y, fz]); tri(lens, [fx, y, fz], [lens[0], y, lens[2]]);
      }
      else for (let i = 0; i <= NR; i++) { const an = a0 - A / 2 + A * i / NR, r = reach(an); ray.push([cx + Math.cos(an) * r, cz + Math.sin(an) * r]); }
      for (let i = 0; i < (curtain ? 0 : NR); i++) {
        const P1 = ray[i], P2 = ray[i + 1];
        for (const [x, yy, z] of [lens, [P1[0], y, P1[1]], [P2[0], y, P2[1]]]) v.push(x, yy, z, 0, 1, 0, ...col.map((c) => c * 0.9 + 0.1));
      }
      // the detector: a white case with rounded edges on a plate against the wall, a milky lens
      // (a dome) towards the room, a little LED above it; lens and LED turn red when it detects
      const ux = Math.cos(b0), uz = Math.sin(b0);
      const at = (k, w, d, y0, y1, col) => box(cx + ux * s * k, cz + uz * s * k, b0, s * w, s * d, tp - s * y1, tp - s * y0, col);
      const white = [0.97, 0.97, 0.96], shade = [0.9, 0.9, 0.89];
      at(-0.42, 0.72, 0.08, 0.05, 1.75, [0.82, 0.82, 0.8]);                         // plate on the wall
      at(0, 1, 0.7, 0.2, 1.6, white);                                                // body
      at(0, 0.86, 0.56, 0.08, 0.2, shade); at(0, 0.86, 0.56, 1.6, 1.72, shade);       // rounded top and bottom
      at(0.38, 0.9, 0.08, 0.3, 1.5, white);                                          // the front, a bit narrower
      at(0.45, 0.64, 0.08, 0.6, 1.3, f.on ? [0.92, 0.5, 0.46] : [0.74, 0.78, 0.82]); // the lens
      at(0.51, 0.48, 0.06, 0.7, 1.2, f.on ? [0.85, 0.3, 0.26] : [0.6, 0.65, 0.7]);   // its dome
      at(0.46, 0.09, 0.06, 0.36, 0.46, f.on ? [1, 0.18, 0.12] : [0.4, 0.1, 0.08]);   // the LED
      return { id: f.id, tip: [cx + Math.cos(a0) * R, cz + Math.sin(a0) * R], c: [cx, cz] };
    });
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bFan); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(v), gl.STATIC_DRAW);
    this.nFan = v.length / 9;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bSens); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(sv), gl.STATIC_DRAW);
    this.nSens = sv.length / 9;
  }

  // the floor: the picture, with the rooms of the open zones painted red
  // (the room: what can be reached from the zone without crossing a wall)
  _floor(hot) {
    const gl = this.gl, { img, m, w, h } = this.data;
    const k = Math.min(1, 2048 / Math.max(img.width, img.height));
    const c = document.createElement("canvas");
    c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
    const g = c.getContext("2d");
    g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height);
    if (this.data.clean) {   // floor cleaned by hand (a rug, a cupboard): the floor's colour
      g.fillStyle = `rgb(${this.data.floor.join(",")})`;
      for (let i = 0; i < w * h; i++) if (this.data.clean[i]) { const x = i % w; g.fillRect(x * c.width / w, ((i - x) / w) * c.height / h, c.width / w + 0.6, c.height / h + 0.6); }
    }
    g.fillStyle = "rgba(229, 57, 53, .5)";
    const sx = c.width / w, sy = c.height / h;
    const world = this.data.world;
    if (world) {   // the project's rooms: the one holding the zone
      const toPx = ([X, Z]) => [(X + 0.5) * c.width, (Z / this.data.aspect + 0.5) * c.height];
      // each room's floor (parquet, tiles, concrete) over the picture, unless "piantina"
      const pxmm = world.k * c.width, pats = {};
      for (const rm of world.rooms) {
        const kind = this.style?.floors?.[rm.name] || w3dFloorKind(rm.name);
        if (kind === "piantina") continue;
        g.fillStyle = pats[kind] ||= w3dFloorPattern(g, kind, pxmm);
        g.beginPath(); rm.poly.map(toPx).forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.closePath(); g.fill();
      }
      // a terrace: wooden decking
      for (const tz of world.terraces || []) {
        const [a, b] = [toPx(tz.a), toPx(tz.b)];
        g.fillStyle = pats.deck ||= w3dFloorPattern(g, this.style?.floors?.__terrace || "parquet_noce", pxmm);
        g.fillRect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]));
      }
      // stairs going down: the steps in the floor, a little darker as they go down (the railing is in _build)
      const sc = this.style?.colors?.stairs || W3D_COLORS.stairs[0][1];
      for (const st of world.stairs.filter((x) => x.down)) {
        const [a, b] = [toPx(st.a), toPx(st.b)];
        for (let i = 0; i < st.n; i++) {
          const q0 = i / st.n, q1 = (i + 1) / st.n, k2 = 1 - 0.35 * q1;
          g.fillStyle = `rgb(${sc.map((v) => Math.round(v * k2)).join(",")})`;
          if (st.horiz) g.fillRect(Math.min(a[0] + (b[0] - a[0]) * q0, a[0] + (b[0] - a[0]) * q1), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]) / st.n + 0.5, Math.abs(b[1] - a[1]));
          else g.fillRect(Math.min(a[0], b[0]), Math.min(a[1] + (b[1] - a[1]) * q0, a[1] + (b[1] - a[1]) * q1), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]) / st.n + 0.5);
        }
        g.strokeStyle = "rgba(0,0,0,.25)"; g.lineWidth = Math.max(1, c.width / 900); g.beginPath();
        for (let i = 1; i < st.n; i++) { const q = i / st.n; if (st.horiz) { const x = a[0] + (b[0] - a[0]) * q; g.moveTo(x, a[1]); g.lineTo(x, b[1]); } else { const y = a[1] + (b[1] - a[1]) * q; g.moveTo(a[0], y); g.lineTo(b[0], y); } }
        g.stroke();
      }
      g.fillStyle = "rgba(229, 57, 53, .5)";
      const inside = (pt, poly) => {
        let r = false;
        for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
          const [xi, zi] = poly[i], [xj, zj] = poly[j];
          if ((zi > pt[1]) !== (zj > pt[1]) && pt[0] < (xj - xi) * (pt[1] - zi) / (zj - zi) + xi) r = !r;
        }
        return r;
      };
      for (const [px, py] of hot) {
        const pt = [px / 100 - 0.5, (py / 100 - 0.5) * this.data.aspect];
        const room = world.rooms.find((rm) => inside(pt, rm.poly));
        if (!room) continue;
        g.beginPath(); room.poly.map(toPx).forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.closePath(); g.fill();
      }
      gl.bindTexture(gl.TEXTURE_2D, this.tex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c);
      return;
    }
    // doors and windows are gaps in the walls: the walls are thickened by R so the gaps close,
    // the room is found, then it grows back by R up to the real walls. R grows until the room
    // closes (a small R keeps narrow rooms and corridors)
    const dist = new Uint8Array(w * h).fill(255), q = [];
    for (let i = 0; i < w * h; i++) if (m[i]) { dist[i] = 0; q.push(i); }
    for (let qi = 0; qi < q.length; qi++) {
      const i = q[qi], x = i % w;
      if (dist[i] >= 14) continue;
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]) {
        if (x + dx < 0 || x + dx >= w) continue;
        const j = i + dy * w + dx;
        if (j < 0 || j >= w * h || dist[j] !== 255) continue;
        dist[j] = dist[i] + 1; q.push(j);
      }
    }
    const room = (px, py, R) => {
      const blocked = (j) => dist[j] <= R;
      let s = Math.floor(py / 100 * h) * w + Math.floor(px / 100 * w);
      if (!(s >= 0 && s < w * h)) return null;
      if (blocked(s)) {   // the dot sits on (or by) a wall: start from the nearest free cell
        const x = s % w, y = (s - x) / w;
        let best = -1, bd = 1e9;
        for (let dy = -16; dy <= 16; dy++) for (let dx = -16; dx <= 16; dx++) {
          const xx = x + dx, yy = y + dy, j = yy * w + xx;
          if (xx < 0 || yy < 0 || xx >= w || yy >= h || blocked(j)) continue;
          if (dx * dx + dy * dy < bd) { bd = dx * dx + dy * dy; best = j; }
        }
        if (best < 0) return null;
        s = best;
      }
      const seen = new Uint8Array(w * h), stack = [s], cells = [];
      seen[s] = 1;
      while (stack.length) {
        const i = stack.pop(); cells.push(i);
        if (cells.length > w * h * 0.25) return null;   // not closed: outside, or a wide opening
        const x = i % w;
        for (const j of [x > 0 ? i - 1 : -1, x < w - 1 ? i + 1 : -1, i - w, i + w]) {
          if (j < 0 || j >= w * h || seen[j] || blocked(j)) continue;
          seen[j] = 1; stack.push(j);
        }
      }
      let edge = cells.slice();   // back to the real walls
      for (let r = 0; r <= 2 * R; r++) {
        const next = [];
        for (const i of edge) {
          const x = i % w;
          for (const j of [x > 0 ? i - 1 : -1, x < w - 1 ? i + 1 : -1, i - w, i + w]) {
            if (j < 0 || j >= w * h || seen[j] || m[j]) continue;
            seen[j] = 1; next.push(j); cells.push(j);
          }
        }
        edge = next;
      }
      return cells;
    };
    for (const [px, py] of hot) {
      let cells = null;
      for (const R of [3, 5, 7, 9, 12]) if ((cells = room(px, py, R))) break;
      if (!cells) continue;
      for (const i of cells) { const x = i % w; g.fillRect(x * sx, ((i - x) / w) * sy, sx + 0.5, sy + 0.5); }
    }
    gl.bindTexture(gl.TEXTURE_2D, this.tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c);
  }

  _build() {
    const gl = this.gl, { boxes, aspect, img, world } = this.data;
    const H = this.wallH = (world ? world.H : 0.075) * (this.tall ? 2 : 1);   // wall height, plan width = 1 (half the real one, unless tall)
    const v = [], vg = [];   // solid; glass (drawn see-through, after)
    const side0 = [0.95, 0.95, 0.93], top0 = [0.97, 0.97, 0.95], glass = [0.55, 0.78, 0.95];
    const facade = (this.style?.facade || W3D_FACADE).map((c) => c / 255), shutter = (this.style?.colors?.shutter || W3D_COLORS.shutter[0][1]).map((c) => c / 255);
    const frame = [0.97, 0.97, 0.95], stone = [0.83, 0.81, 0.77];
    const wood = (this.style?.colors?.door || W3D_COLORS.door[0][1]).map((c) => c / 255), armour = (this.style?.colors?.armored || W3D_COLORS.armored[0][1]).map((c) => c / 255);
    const garage = (this.style?.colors?.garage || W3D_COLORS.garage[0][1]).map((c) => c / 255);
    let side = side0, top = top0, out = v;
    const quad = (a, b, c, d, n, col) => { for (const q of [a, b, c, a, c, d]) out.push(...q, ...n, ...col); };
    // a piece of wall along a-b, from s0 to s1 (0..1), thick t, from y0 to y1
    const piece = (a, b, s0, s1, t, y0, y1, col, colTop, col2 = col) => {
      const dx = b[0] - a[0], dz = b[1] - a[1], L = Math.hypot(dx, dz) || 1, ux = dx / L, uz = dz / L, nx = -uz * t / 2, nz = ux * t / 2;
      const p = (s) => [a[0] + dx * s, a[1] + dz * s];
      const [ax, az] = p(s0), [bx, bz] = p(s1);
      const A1 = [ax + nx, az + nz], A2 = [ax - nx, az - nz], B1 = [bx + nx, bz + nz], B2 = [bx - nx, bz - nz];
      const V = (q, y) => [q[0], y, q[1]];
      quad(V(A1, y1), V(B1, y1), V(B2, y1), V(A2, y1), [0, 1, 0], colTop);
      quad(V(A1, y0), V(B1, y0), V(B1, y1), V(A1, y1), [-uz, 0, ux], col);
      quad(V(B2, y0), V(A2, y0), V(A2, y1), V(B2, y1), [uz, 0, -ux], col2);
      quad(V(A2, y0), V(A1, y0), V(A1, y1), V(A2, y1), [-ux, 0, -uz], col);
      quad(V(B1, y0), V(B2, y0), V(B2, y1), V(B1, y1), [ux, 0, uz], col);
    };
    if (world) {
      const lintel = H * 2100 / 2700, sill = H * 900 / 2700;
      const fw = world.k * 60, fh = world.k * 60 * (H / ((world.k || 1) * 2700));   // a 6 cm frame, along and up
      // a window: stone sill outside, white frame, a mullion if wide, glass
      const windowAt = (a, b, s0, s1, t, y0, y1, Lx) => {
        const d = fw / Lx;
        piece(a, b, Math.max(0, s0 - d), Math.min(1, s1 + d), t * 1.3, y0 - fh * 0.7, y0, stone, stone);
        piece(a, b, s0, s0 + d, t * 0.45, y0, y1, frame, frame);
        piece(a, b, s1 - d, s1, t * 0.45, y0, y1, frame, frame);
        piece(a, b, s0, s1, t * 0.45, y0, y0 + fh, frame, frame);
        piece(a, b, s0, s1, t * 0.45, y1 - fh, y1, frame, frame);
        if ((s1 - s0) * Lx > world.k * 800) piece(a, b, (s0 + s1) / 2 - d / 2, (s0 + s1) / 2 + d / 2, t * 0.4, y0 + fh, y1 - fh, frame, frame);
        out = vg; piece(a, b, s0 + d, s1 - d, t * 0.06, y0 + fh, y1 - fh, glass, glass); out = v;
      };
      const outside = this.outside = w3dOutside(world);
      for (const wl of world.walls) {
        if (wl.hidden) continue;
        // the side that looks outside takes the facade's colour, the inside stays white
        const top = wl.color ? wl.color.map((c) => c * 0.72) : top0;
        const ux = (wl.b[0] - wl.a[0]) / (wl.len ? Math.hypot(wl.b[0] - wl.a[0], wl.b[1] - wl.a[1]) : 1), uz = (wl.b[1] - wl.a[1]) / (wl.len ? Math.hypot(wl.b[0] - wl.a[0], wl.b[1] - wl.a[1]) : 1);
        const mid = [(wl.a[0] + wl.b[0]) / 2, (wl.a[1] + wl.b[1]) / 2], off = wl.t / 2 + outside.cell * 2;
        const outA = outside([mid[0] - uz * off, mid[1] + ux * off]), outB = outside([mid[0] + uz * off, mid[1] - ux * off]);
        const side = wl.color || (outA ? facade : side0), sideB = wl.color || (outB ? facade : side0);
        // shutters: two brown boards beside a window, on the outside
        const shutters = (a, b, s0, s1, y0, y1) => {
          if (wl.color || outA === outB) return;
          const sg = outA ? 1 : -1, d = (wl.t / 2 + wl.t * 0.1) * sg, sh = [-uz * d, ux * d];
          const a2 = [a[0] + sh[0], a[1] + sh[1]], b2 = [b[0] + sh[0], b[1] + sh[1]], half = (s1 - s0) / 2;
          piece(a2, b2, Math.max(0, s0 - half), s0, wl.t * 0.12, y0, y1, shutter, shutter);
          piece(a2, b2, s1, Math.min(1, s1 + half), wl.t * 0.12, y0, y1, shutter, shutter);
        };
        const L = Math.hypot(wl.b[0] - wl.a[0], wl.b[1] - wl.a[1]) || 1, ext = wl.t * 0.48 / L;   // a hair short of the face it meets: no flicker
        // the ends go on by half the thickness: the corners close
        const a = [wl.a[0] - (wl.b[0] - wl.a[0]) * ext, wl.a[1] - (wl.b[1] - wl.a[1]) * ext];
        const b = [wl.b[0] + (wl.b[0] - wl.a[0]) * ext, wl.b[1] + (wl.b[1] - wl.a[1]) * ext];
        const sc = (s) => (s + ext) / (1 + 2 * ext);
        const Lx = L * (1 + 2 * ext);
        if (wl.glass) {   // a glass wall: white frames, a pane about every metre
          const n = Math.max(1, Math.round(wl.len / 1000));
          for (let i = 0; i < n; i++) windowAt(a, b, sc(i / n), sc((i + 1) / n), wl.t, 0, H, Lx);
          continue;
        }
        const holes = (wl.holes || []).slice().sort((p, q) => p.s0 - q.s0);
        let s = 0;
        for (const ho of holes) {
          const s0 = sc(ho.s0), s1 = sc(ho.s1);
          if (s0 > s) piece(a, b, s, s0, wl.t, 0, H, side, top, sideB);
          const lt = ho.kind === 2002 ? H * 2450 / 2700 : ho.kind === 2003 ? H * 2350 / 2700 : lintel;   // a tall window goes higher, a small one sits high up
          piece(a, b, s0, s1, wl.t, lt, H, side, top, sideB);
          if (ho.kind === 2002) { const sl = H * 350 / 2700; piece(a, b, s0, s1, wl.t, 0, sl, side, top, sideB); windowAt(a, b, s0, s1, wl.t, sl, lt, Lx); }   // tall and narrow, no shutters
          else if (ho.kind === 2003) { const sl = H * 1750 / 2700; piece(a, b, s0, s1, wl.t, 0, sl, side, top, sideB); windowAt(a, b, s0, s1, wl.t, sl, lt, Lx); }   // small, high, no shutters (a basement)
          else if (ho.kind === 1003) {   // an up-and-over garage door: a ribbed panel in its colour, a frame round it
            const d = fw / Lx;
            piece(a, b, s0, s0 + d, wl.t * 1.05, 0, lintel, frame, frame); piece(a, b, s1 - d, s1, wl.t * 1.05, 0, lintel, frame, frame);
            piece(a, b, s0, s1, wl.t * 1.05, lintel - fh, lintel, frame, frame);
            piece(a, b, s0 + d, s1 - d, wl.t * 0.3, 0, lintel - fh, garage, garage);
            const ribs = 7, rib = garage.map((c) => c * 0.8);
            for (let i = 1; i < ribs; i++) { const y = (lintel - fh) * i / ribs; piece(a, b, s0 + d, s1 - d, wl.t * 0.4, y - fh * 0.25, y + fh * 0.25, rib, rib); }
          }
          else if (ho.kind === 2001) { piece(a, b, s0, s1, wl.t, 0, sill, side, top, sideB); windowAt(a, b, s0, s1, wl.t, sill, lintel, Lx); shutters(a, b, s0, s1, sill, lintel); }
          else if (ho.kind === 3001) { windowAt(a, b, s0, s1, wl.t, fh * 0.7, lintel, Lx); shutters(a, b, s0, s1, 0, lintel); }   // a French window: glass down to the floor
          else if (ho.kind === 1001 || ho.kind === 1002) {   // a door: white frame, leaf (closed); an armoured door: thicker, its own colour
            const d = fw / Lx, arm = ho.kind === 1002, leaf = arm ? armour : wood;
            piece(a, b, s0, s0 + d, wl.t * 1.05, 0, lintel, arm ? leaf : frame, arm ? leaf : frame);
            piece(a, b, s1 - d, s1, wl.t * 1.05, 0, lintel, arm ? leaf : frame, arm ? leaf : frame);
            piece(a, b, s0, s1, wl.t * 1.05, lintel - fh, lintel, arm ? leaf : frame, arm ? leaf : frame);
            piece(a, b, s0 + d, s1 - d, wl.t * (arm ? 0.6 : 0.35), 0, lintel - fh, leaf, leaf);
            if (arm) piece(a, b, s1 - d * 4, s1 - d * 2.5, wl.t * 0.75, lintel * 0.45, lintel * 0.5, [0.8, 0.8, 0.82], [0.8, 0.8, 0.82]);   // the handle
          }
          s = Math.max(s, s1);
        }
        if (s < 1) piece(a, b, s, 1, wl.t, 0, H, side, top, sideB);
      }
    }
    if (world) {
      const metal = [0.32, 0.33, 0.35], woodP = (this.style?.colors?.pergola || W3D_COLORS.pergola[0][1]).map((c) => c / 255), tr = world.k * 40;
      const post = (x, z, w2, y1, col) => piece([x - w2 / 2, z], [x + w2 / 2, z], 0, 1, w2, 0, y1, col, col);
      const nearWall = (x, z) => world.walls.some((wl) => {
        if (wl.hidden) return false;
        const dx = wl.b[0] - wl.a[0], dz = wl.b[1] - wl.a[1], L2 = dx * dx + dz * dz || 1, u = Math.max(0, Math.min(1, ((x - wl.a[0]) * dx + (z - wl.a[1]) * dz) / L2));
        return Math.hypot(x - wl.a[0] - dx * u, z - wl.a[1] - dz * u) < wl.t;
      });
      // a terrace: a railing (a rail on posts, about a metre high) on the sides that are not a wall
      for (const tz of world.terraces || []) {
        const { a, b } = tz, hr = world.k * 1000 * (this.tall ? 1 : 0.5);
        const c4 = [[a[0], a[1]], [b[0], a[1]], [b[0], b[1]], [a[0], b[1]]];
        for (let i = 0; i < 4; i++) {
          const p = c4[i], q = c4[(i + 1) % 4];
          if (nearWall((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)) continue;
          if (tz.mm[4]) { piece(p, q, 0, 1, world.k * 150, 0, hr, facade, [0.94, 0.94, 0.92], facade); continue; }   // a low wall
          piece(p, q, 0, 1, tr, hr - tr, hr, metal, metal);
          const L = Math.hypot(q[0] - p[0], q[1] - p[1]), np = Math.max(1, Math.round(L / (world.k * 1000)));
          for (let j = 0; j <= np; j++) post(p[0] + (q[0] - p[0]) * j / np, p[1] + (q[1] - p[1]) * j / np, tr, hr, metal);
        }
      }
      // a fence, by type: green mesh on green posts, green mesh on wooden posts, iron bars, a wooden
      // rail fence; its gates (a small one, one for the car) cut into it
      const green = [0.22, 0.43, 0.24], woodF = [0.55, 0.38, 0.24], iron = [0.2, 0.21, 0.23];
      for (const fn of world.fences || []) {
        const { a, b } = fn, ty = fn.mm[5] || 0, hf = world.k * (ty === 3 ? 1100 : 1300) * (this.tall ? 1 : 0.5), L = Math.hypot(b[0] - a[0], b[1] - a[1]);
        const pw = world.k * 60, wr = world.k * 18, Lmm = Math.hypot(fn.mm[2] - fn.mm[0], fn.mm[3] - fn.mm[1]) || 1;
        const gates = fenceGates(fn.mm).map(([p, k]) => [(p - W3D_GATE_W[k] / 2) / Lmm, (p + W3D_GATE_W[k] / 2) / Lmm, k]).sort((p, q) => p[0] - q[0]);
        const runs = []; let s0 = 0;
        for (const [g0, g1] of gates) { runs.push([s0, g0]); s0 = g1; }
        runs.push([s0, 1]);
        const at = (u) => [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u];
        const postC = ty === 1 || ty === 3 ? woodF : ty === 2 || ty === 4 ? iron : green, meshC = ty === 2 || ty === 4 ? iron : ty === 3 ? woodF : green;
        const concrete = [0.76, 0.75, 0.72], concreteTop = [0.86, 0.85, 0.82];
        for (const [r0, r1] of runs) {
          if (r1 - r0 < 1e-3) continue;
          const np = Math.max(1, Math.round(L * (r1 - r0) / (world.k * 2000)));
          for (let j = 0; j <= np; j++) post(...at(r0 + (r1 - r0) * j / np), ty === 1 || ty === 3 ? pw * 1.6 : ty === 4 ? pw * 3.4 : pw, ty === 3 ? hf * 1.05 : hf, ty === 4 ? concrete : postC);
          if (ty === 4) {   // a low concrete wall, iron bars on top of it
            const hw = hf * 0.4;
            piece(a, b, r0, r1, pw * 3, 0, hw, concrete, concreteTop);
            piece(a, b, r0, r1, pw * 0.6, hf - pw * 0.7, hf, iron, iron); piece(a, b, r0, r1, pw * 0.6, hw, hw + pw * 0.5, iron, iron);
            const nb = Math.max(2, Math.round(Lmm * (r1 - r0) / 120));
            for (let j = 1; j < nb; j++) { const [bx, bz] = at(r0 + (r1 - r0) * j / nb); piece([bx - wr * 0.65, bz], [bx + wr * 0.65, bz], 0, 1, wr * 1.3, hw, hf, iron, iron); }
          } else if (ty === 3) {   // three thick boards
            for (const y of [0.3, 0.6, 0.9]) piece(a, b, r0, r1, pw * 0.5, hf * y - pw * 1.2, hf * y, woodF, woodF);
          } else if (ty === 2) {   // iron: a rail top and bottom, a bar every 12 cm
            piece(a, b, r0, r1, pw * 0.6, hf - pw * 0.7, hf, iron, iron); piece(a, b, r0, r1, pw * 0.6, hf * 0.1, hf * 0.1 + pw * 0.7, iron, iron);
            const nb = Math.max(2, Math.round(Lmm * (r1 - r0) / 120));
            for (let j = 1; j < nb; j++) post(...at(r0 + (r1 - r0) * j / nb), wr * 1.3, hf, iron);
          } else {   // mesh: wires across, a rail on top
            piece(a, b, r0, r1, pw * 0.7, hf - pw * 0.6, hf, meshC, meshC);
            for (let r = 1; r <= 5; r++) { const y = hf * r / 6; piece(a, b, r0, r1, wr, y - wr / 2, y + wr / 2, meshC, meshC); }
          }
        }
        for (const [g0, g1, k] of gates) {   // a gate: a frame with bars between two stronger posts; for the car: two wide leaves
          const gc = ty === 2 || ty === 4 ? iron : ty === 3 ? woodF.map((c) => c * 0.8) : postC.map((c) => c * 0.8), gh = hf * 0.95;
          post(...at(g0), pw * 2, hf * 1.08, gc); post(...at(g1), pw * 2, hf * 1.08, gc);
          piece(a, b, g0, g1, pw * 0.6, gh - pw * 0.6, gh, gc, gc); piece(a, b, g0, g1, pw * 0.6, hf * 0.08, hf * 0.08 + pw * 0.6, gc, gc);
          if (ty === 2 || ty === 4) {   // iron gates (the small one and the one for the car): a closed panel, in a frame
            piece(a, b, g0, g1, pw * 0.35, hf * 0.08, gh, gc.map((c) => c * 1.25), gc.map((c) => c * 1.25));
            if (k) { const m = (g0 + g1) / 2; post(...at(m), pw * 0.9, gh, gc); }   // where the two leaves meet
            continue;
          }
          if (k) { const m = (g0 + g1) / 2; post(...at(m), pw * 0.9, gh, gc); }   // where the two leaves meet
          const nb = Math.max(4, Math.round((g1 - g0) * Lmm / 120));
          for (let j = 1; j < nb; j++) post(...at(g0 + (g1 - g0) * j / nb), wr * 1.4, gh, gc);
        }
      }
      // a pergola: a post in each corner, beams around the top, slats across
      for (const pg of world.pergolas || []) {
        const { a, b } = pg, hp = Math.min(H, world.k * 2500 * (this.tall ? 1 : 0.5)), pw = world.k * 120, bh = world.k * 160;
        const x0 = Math.min(a[0], b[0]), x1 = Math.max(a[0], b[0]), z0 = Math.min(a[1], b[1]), z1 = Math.max(a[1], b[1]);
        for (const [x, z] of [[x0, z0], [x1, z0], [x1, z1], [x0, z1]]) post(x, z, pw, hp, woodP);
        for (const [p, q] of [[[x0, z0], [x1, z0]], [[x1, z0], [x1, z1]], [[x1, z1], [x0, z1]], [[x0, z1], [x0, z0]]]) piece(p, q, 0, 1, pw * 0.8, hp - bh, hp, woodP, woodP);
        const along = x1 - x0 >= z1 - z0, L = along ? x1 - x0 : z1 - z0, n = Math.max(2, Math.round(L / (world.k * 350)));
        for (let i = 1; i < n; i++) {
          const f2 = i / n;
          if (along) { const x = x0 + (x1 - x0) * f2; piece([x, z0], [x, z1], 0, 1, pw * 0.5, hp, hp + bh * 0.6, woodP, woodP); }
          else { const z = z0 + (z1 - z0) * f2; piece([x0, z], [x1, z], 0, 1, pw * 0.5, hp, hp + bh * 0.6, woodP, woodP); }
        }
      }
    }
    for (const st of (world?.stairs || []).filter((x) => x.down)) {   // going down: a metal railing on three sides of the opening
      const { a, b, horiz } = st, rail = [0.32, 0.33, 0.35], hr = world.k * 1000 * 0.5, tr = world.k * 40;
      const c4 = [[a[0], a[1]], [b[0], a[1]], [b[0], b[1]], [a[0], b[1]]];
      // the side where the steps start stays open: the start is a, the long sides and the far end get a rail
      const sides = horiz ? [[c4[0], c4[1]], [c4[3], c4[2]], [c4[1], c4[2]]] : [[c4[0], c4[3]], [c4[1], c4[2]], [c4[3], c4[2]]];
      for (const [p, q] of sides) {
        piece(p, q, 0, 1, tr, hr - tr, hr, rail, rail);
        const L = Math.hypot(q[0] - p[0], q[1] - p[1]), np = Math.max(1, Math.round(L / (world.k * 900)));
        for (let i = 0; i <= np; i++) { const f = i / np, cx = p[0] + (q[0] - p[0]) * f, cz = p[1] + (q[1] - p[1]) * f; piece([cx - tr / 2, cz], [cx + tr / 2, cz], 0, 1, tr, 0, hr, rail, rail); }
      }
    }
    for (const st of (world?.stairs || []).filter((x) => !x.down)) {   // steps, each a little higher, up to the top of the walls
      const { a, b, horiz, n } = st, stepTop = (this.style?.colors?.stairs || W3D_COLORS.stairs[0][1]).map((c) => c / 255), step = stepTop.map((c) => c * 0.88);
      const p0 = horiz ? [a[0], (a[1] + b[1]) / 2] : [(a[0] + b[0]) / 2, a[1]], p1 = horiz ? [b[0], (a[1] + b[1]) / 2] : [(a[0] + b[0]) / 2, b[1]];
      const wd = horiz ? Math.abs(b[1] - a[1]) : Math.abs(b[0] - a[0]);
      for (let i = 0; i < n; i++) piece(p0, p1, i / n, (i + 1) / n, wd, 0, H * (i + 1) / n, step, stepTop);
    }
    for (const { c: [cx, cz], s: cs } of world?.columns || []) piece([cx - cs / 2, cz], [cx + cs / 2, cz], 0, 1, cs, 0, H, side, top);
    for (const [x0, y0, x1, y1] of world ? [] : boxes) {
      const X0 = x0 - 0.5, X1 = x1 - 0.5, Z0 = (y0 - 0.5) * aspect, Z1 = (y1 - 0.5) * aspect;
      quad([X0, H, Z0], [X0, H, Z1], [X1, H, Z1], [X1, H, Z0], [0, 1, 0], top);
      quad([X0, 0, Z1], [X1, 0, Z1], [X1, H, Z1], [X0, H, Z1], [0, 0, 1], side);
      quad([X1, 0, Z0], [X0, 0, Z0], [X0, H, Z0], [X1, H, Z0], [0, 0, -1], side);
      quad([X1, 0, Z1], [X1, 0, Z0], [X1, H, Z0], [X1, H, Z1], [1, 0, 0], side);
      quad([X0, 0, Z0], [X0, 0, Z1], [X0, H, Z1], [X0, H, Z0], [-1, 0, 0], side);
    }
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bWall); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(v), gl.STATIC_DRAW);
    this.nWall = v.length / 9;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bGlass); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(vg), gl.STATIC_DRAW);
    this.nGlass = vg.length / 9;
    const a2 = aspect / 2;
    const f = [-0.5, 0, -a2, 0, 0, -0.5, 0, a2, 0, 1, 0.5, 0, a2, 1, 1, -0.5, 0, -a2, 0, 0, 0.5, 0, a2, 1, 1, 0.5, 0, -a2, 1, 0];
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bFloor); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(f), gl.STATIC_DRAW);
    gl.bindTexture(gl.TEXTURE_2D, this.tex);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  }

  _matrix(w, h) {
    const { yaw, pitch, zoom } = this.view;
    const a = this.data?.aspect || 0.7;
    // a narrow screen (a phone upright) needs to step back to see it all
    const d = (1.0 + a * 0.35) * Math.max(1, 1.25 / (w / h)) ** 0.6 / zoom;
    const tx = this.view.tx || 0, tz = this.view.tz || 0;   // where it looks (moved with two fingers)
    const eye = [tx + Math.sin(yaw) * Math.cos(pitch) * d, Math.sin(pitch) * d, tz + Math.cos(yaw) * Math.cos(pitch) * d];
    this.dist = d;
    return M4.mul(M4.persp(0.75, w / h, 0.01, 20), M4.look(eye, [tx, 0, tz], [0, 1, 0]));
  }

  draw() {
    const gl = this.gl, c = this.canvas;
    if (!gl || !this.host) return;
    const r = this.host.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1);
    if (!r.width || !r.height) return;
    const W = Math.round(r.width * dpr), Hh = Math.round(r.height * dpr);
    if (c.width !== W || c.height !== Hh) { c.width = W; c.height = Hh; }
    gl.viewport(0, 0, W, Hh);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    if (!this.data) return;
    const m = this.m = this._matrix(r.width, r.height);
    gl.enable(gl.DEPTH_TEST);
    gl.useProgram(this.pFloor);
    gl.uniformMatrix4fv(gl.getUniformLocation(this.pFloor, "m"), false, m);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bFloor);
    const fp = gl.getAttribLocation(this.pFloor, "p"), fu = gl.getAttribLocation(this.pFloor, "uv");
    gl.enableVertexAttribArray(fp); gl.vertexAttribPointer(fp, 3, gl.FLOAT, false, 20, 0);
    gl.enableVertexAttribArray(fu); gl.vertexAttribPointer(fu, 2, gl.FLOAT, false, 20, 12);
    gl.bindTexture(gl.TEXTURE_2D, this.tex);
    gl.drawArrays(gl.TRIANGLES, 0, 6);
    gl.disableVertexAttribArray(fu);
    gl.useProgram(this.pWall);
    gl.uniformMatrix4fv(gl.getUniformLocation(this.pWall, "m"), false, m);
    const attrs = () => { for (const [name, size, off] of [["p", 3, 0], ["n", 3, 12], ["c", 3, 24]]) {
      const l = gl.getAttribLocation(this.pWall, name);
      gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, size, gl.FLOAT, false, 36, off);
    } };
    gl.uniform1f(gl.getUniformLocation(this.pWall, "al"), 1);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.bWall); attrs();
    gl.drawArrays(gl.TRIANGLES, 0, this.nWall);
    if (this.nSens) { gl.bindBuffer(gl.ARRAY_BUFFER, this.bSens); attrs(); gl.drawArrays(gl.TRIANGLES, 0, this.nSens); }
    if (this.nFan) {   // the detectors' fans: see-through, on the floor
      gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
      gl.uniform1f(gl.getUniformLocation(this.pWall, "al"), 0.42);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.bFan); attrs();
      gl.drawArrays(gl.TRIANGLES, 0, this.nFan);
      gl.depthMask(true); gl.disable(gl.BLEND);
    }
    if (this.nGlass) {   // glass: see-through, after the rest
      gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
      gl.uniform1f(gl.getUniformLocation(this.pWall, "al"), 0.4);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.bGlass); attrs();
      gl.drawArrays(gl.TRIANGLES, 0, this.nGlass);
      gl.depthMask(true); gl.disable(gl.BLEND);
    }
    this._place(r.width, r.height);
  }

  // a point on the screen -> where it falls on the plan (%), at the height the zones float
  toPlan(clientX, clientY, onFloor = false) {
    if (!this.m || !this.host || !this.data) return null;
    const r = this.host.getBoundingClientRect(), m = this.m, y = onFloor ? 0 : (this.wallH || 0.075) * 1.3;
    const nx = (clientX - r.left) / r.width * 2 - 1, ny = 1 - (clientY - r.top) / r.height * 2;
    // clip = m·(x, y, z, 1); x and z from ndc·w = clip
    const a1 = m[0] - nx * m[3], b1 = m[8] - nx * m[11], c1 = nx * (m[7] * y + m[15]) - (m[4] * y + m[12]);
    const a2 = m[1] - ny * m[3], b2 = m[9] - ny * m[11], c2 = ny * (m[7] * y + m[15]) - (m[5] * y + m[13]);
    const det = a1 * b2 - a2 * b1;
    if (Math.abs(det) < 1e-9) return null;
    const x = (c1 * b2 - c2 * b1) / det, z = (a1 * c2 - a2 * c1) / det;
    return [+((x + 0.5) * 100).toFixed(2), +((z / this.data.aspect + 0.5) * 100).toFixed(2)];
  }

  // the zones (HTML, so they keep their colours, blinking and tap) follow the floor
  _place(w, h) {
    const a = this.data.aspect, m = this.m;
    this.host.querySelectorAll(".pdot").forEach((el) => {
      const x = parseFloat(el.style.left) / 100 - 0.5, z = (parseFloat(el.style.top) / 100 - 0.5) * a, y = (this.wallH || 0.075) * 1.3;
      const cx = m[0] * x + m[4] * y + m[8] * z + m[12], cy = m[1] * x + m[5] * y + m[9] * z + m[13], cw = m[3] * x + m[7] * y + m[11] * z + m[15];
      el.style.transform = `translate(${(cx / cw * 0.5 + 0.5) * w}px, ${(0.5 - cy / cw * 0.5) * h}px) translate(-50%, -50%)`;
      el.style.zIndex = String(Math.round(1000 - cw * 100));
    });
    // the handle to turn a fan: at its tip, on the floor
    this.host.querySelectorAll("[data-fanrot]").forEach((el) => {
      const f = (this.fanList || []).find((q) => q.id === el.dataset.fanrot);
      if (!f) { el.style.display = "none"; return; }
      const [x, z] = f.tip, cx = m[0] * x + m[8] * z + m[12], cy = m[1] * x + m[9] * z + m[13], cw = m[3] * x + m[11] * z + m[15];
      el.style.display = "";
      el.style.transform = `translate(${(cx / cw * 0.5 + 0.5) * w}px, ${(0.5 - cy / cw * 0.5) * h}px) translate(-50%, -50%)`;
    });
  }

  _bind() {
    const c = this.canvas, pts = new Map();
    let x0 = 0, y0 = 0, v0 = null, d0 = 0, m0 = null, panMouse = false;
    const dist = () => { const [a, b] = [...pts.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
    const mid = () => { const [a, b] = [...pts.values()]; return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }; };
    // the screen moved by (dx, dy) pixels: where it looks moves the other way, on the floor
    const pan = (dx, dy, from) => {
      const r = c.getBoundingClientRect(), k = (this.dist || 1) * 2 * Math.tan(0.375) / (r.height || 1);
      const { yaw, pitch } = this.view, f = k / Math.max(0.35, Math.sin(pitch));
      const lim = 0.9;
      this.view.tx = Math.max(-lim, Math.min(lim, (from.tx || 0) - Math.cos(yaw) * dx * k - Math.sin(yaw) * dy * f));
      this.view.tz = Math.max(-lim, Math.min(lim, (from.tz || 0) + Math.sin(yaw) * dx * k - Math.cos(yaw) * dy * f));
    };
    c.addEventListener("contextmenu", (e) => e.preventDefault());
    c.addEventListener("pointerenter", () => { W3D_KEYS.over = c; });
    c.addEventListener("pointerleave", () => { if (W3D_KEYS.over === c) { W3D_KEYS.over = null; c.style.cursor = ""; } });
    // a double tap brings the house back to the middle
    c.addEventListener("dblclick", () => { this.view.tx = 0; this.view.tz = 0; this.view.zoom = 1; this.draw(); this.onView?.(this.view); });
    const frame = () => { if (this._raf) return; this._raf = requestAnimationFrame(() => { this._raf = 0; this.draw(); }); };
    c.addEventListener("pointerdown", (e) => {
      // the first finger of a new touch: fingers left over from before (lifted while the 3D was
      // being moved to a new page, so never seen going up) are forgotten
      if (e.isPrimary) pts.clear();
      try { c.setPointerCapture(e.pointerId); } catch (err) { /* already gone */ }
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      x0 = e.clientX; y0 = e.clientY; v0 = { ...this.view };
      panMouse = e.pointerType === "mouse" && (e.button === 2 || e.shiftKey);   // the mouse: right button, shift (or space, below) moves
      this._panning = panMouse || (e.pointerType === "mouse" && W3D_KEYS.space);
      if (pts.size === 2) { d0 = dist(); m0 = mid(); }
    });
    c.addEventListener("pointermove", (e) => {
      if (!pts.has(e.pointerId)) return;
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (pts.size >= 2) {   // two fingers: pinch to zoom, move together to move the view
        if (d0) this.view.zoom = Math.max(0.6, Math.min(6, v0.zoom * dist() / d0));
        if (m0) { const p = mid(); pan(p.x - m0.x, p.y - m0.y, v0); }
      } else {
        // the space bar pressed or let go in the middle of a drag: carry on from here in the new way
        const panNow = panMouse || (e.pointerType === "mouse" && W3D_KEYS.space);
        if (panNow !== (this._panning || false)) { this._panning = panNow; x0 = e.clientX; y0 = e.clientY; v0 = { ...this.view }; }
      }
      if (pts.size >= 2) { /* done above */ }
      else if (this._panning) pan(e.clientX - x0, e.clientY - y0, v0);
      else {
        this.view.yaw = v0.yaw - (e.clientX - x0) / 180;
        this.view.pitch = Math.max(0.25, Math.min(1.53, v0.pitch + (e.clientY - y0) / 220));
      }
      frame();
    });
    const up = (e) => { pts.delete(e.pointerId); d0 = 0; m0 = null; if (!pts.size) this.onView?.(this.view); else { const p = [...pts.values()][0]; x0 = p.x; y0 = p.y; v0 = { ...this.view }; } };
    c.addEventListener("pointerup", up); c.addEventListener("pointercancel", up); c.addEventListener("lostpointercapture", (e) => { if (pts.has(e.pointerId)) up(e); });
    c.addEventListener("wheel", (e) => {
      e.preventDefault();
      this.view.zoom = Math.max(0.6, Math.min(6, this.view.zoom * (e.deltaY < 0 ? 1.1 : 1 / 1.1)));
      frame(); clearTimeout(this._wt); this._wt = setTimeout(() => this.onView?.(this.view), 400);
    }, { passive: false });
    window.addEventListener("resize", frame);
  }
}

// the space bar held down with the mouse over a 3D view: dragging moves the view (as in drawing programs)
const W3D_KEYS = { space: false, over: null };
window.addEventListener("keydown", (e) => {
  if (e.code !== "Space" || !W3D_KEYS.over) return;
  const t = e.composedPath?.()[0] || e.target;
  if (t && /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName || "") || t?.isContentEditable) return;
  e.preventDefault();   // no page scroll
  if (!W3D_KEYS.space) { W3D_KEYS.space = true; W3D_KEYS.over.style.cursor = "grab"; }
});
window.addEventListener("keyup", (e) => {
  if (e.code !== "Space") return;
  W3D_KEYS.space = false; if (W3D_KEYS.over) W3D_KEYS.over.style.cursor = "";
});
window.addEventListener("blur", () => { W3D_KEYS.space = false; });

// The alarm sound: one for the whole page, however many panels ask for it, so
// two of them never ring together. It rings while a panel that is still on the
// page and still connected to Home Assistant sees the alarm going off: a panel
// taken off the page, or one that no longer gets the states (connection lost),
// stops it instead of ringing on with an old state.
const INIM_BEEP = { owners: new Set(), timer: null, ac: null };
function inimBeepWants(el) {
  return el.isConnected && el._hass?.connection?.connected !== false;
}
function inimBeepTick() {
  INIM_BEEP.owners.forEach((el) => { if (!inimBeepWants(el)) INIM_BEEP.owners.delete(el); });
  if (!INIM_BEEP.owners.size) { clearInterval(INIM_BEEP.timer); INIM_BEEP.timer = null; return; }
  try {
    if (!INIM_BEEP.ac) INIM_BEEP.ac = new (window.AudioContext || window.webkitAudioContext)();
    const ac = INIM_BEEP.ac;
    if (ac.state === "suspended") ac.resume();
    [[880, 0], [660, 0.3]].forEach(([f, at]) => {
      const o = ac.createOscillator(), g = ac.createGain();
      o.type = "square"; o.frequency.value = f;
      g.gain.setValueAtTime(0.15, ac.currentTime + at);
      g.gain.exponentialRampToValueAtTime(0.001, ac.currentTime + at + 0.28);
      o.connect(g).connect(ac.destination);
      o.start(ac.currentTime + at); o.stop(ac.currentTime + at + 0.3);
    });
  } catch (e) { /* no audio */ }
}

class InimAlarmPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._roles = null;
    this._sig = "";
    this._entry = 0;
    this._pending = null;   // {service} waiting for the code
    this._code = "";
    this._error = "";
    this._tab = "allarme";
    this._zoneFilter = "all";
    this._evFilter = "all";
    this._outFilter = "both";
    try { this._outFilter = localStorage.getItem("inim-panel-out-filter") || "both"; } catch (e) { /* no storage */ }
    try { this._evFilter = localStorage.getItem("inim-panel-ev-filter") || "all"; } catch (e) { /* no storage */ }
    this._saving = false;      // wall tablet screensaver
    this._prevOpen = null;     // open zones of the last render (new ones get an animation)
    this._prevState = null;
    try { this._sound = localStorage.getItem("inim-panel-sound") !== "0"; } catch (e) { this._sound = true; }
    try { this._saverOn = localStorage.getItem("inim-panel-saver") !== "0"; } catch (e) { this._saverOn = true; }
    this._cards = new Map();   // Lovelace cards reused across renders (radio, terminali)
    this._busy = new Map();    // entity_id -> {at, lu, what}: command sent, waiting for the new state
    this._tab = "allarme";   // opening the page (sidebar, notification) always starts on the Dashboard
    try { this._zoneFilter = localStorage.getItem("inim-panel-zone-filter") || "all"; } catch (e) { /* no storage */ }
    try { this._areasHidden = localStorage.getItem("inim-panel-areas-hidden") === "1"; } catch (e) { /* no storage */ }
    try { this._weekHidden = localStorage.getItem("inim-panel-week-hidden") === "1"; } catch (e) { /* no storage */ }
    try { this._eventsHidden = localStorage.getItem("inim-panel-events-hidden") === "1"; } catch (e) { /* no storage */ }
    try { this._openHidden = localStorage.getItem("inim-panel-open-hidden") === "1"; } catch (e) { /* no storage */ }
    // the other Dashboard boxes closed by hand: memories, bypassed zones, faults
    this._boxFolds = new Set();
    try { this._boxFolds = new Set(JSON.parse(localStorage.getItem("inim-panel-box-folds") || "[]")); } catch (e) { /* no storage */ }
    try { this._planLayout = localStorage.getItem("inim-panel-plan-layout") || "main"; } catch (e) { this._planLayout = "main"; }
    try { this._setPlanView(JSON.parse(localStorage.getItem("inim-panel-plan-view") || "null")); } catch (e) { /* no storage */ }
  }

  set hass(hass) {
    this._hass = hass;
    LANG = String(hass.locale?.language || hass.language || "it").toLowerCase().startsWith("it") ? "it" : "en";
    if (!this._roles && !this._loading) this._load();
    if (!this._uiLoaded) this._loadUi();
    // the panel answers again (Prime/STUDIO closed, link back): reread now what had failed
    const p = this._p;
    const down = Boolean(p) && hass.states[this._alarmId(p)]?.state === "unavailable";
    if (this._wasDown && !down) {
      if (this._per?.error && this._tab === "periferiche") this._loadPeripherals(p, true);
      if (this._icons?.error && this._tab === "icone") this._loadIcons(p, true);
    }
    this._wasDown = down;
    this._maybeRender();
    InimCoverDialog.update(hass);
    InimThermoDialog.update(hass);
    this._cards.forEach((card) => { card.hass = hass; });
  }

  // folded sections and plan layout follow the HA user on every device (and the app), not only this browser
  _loadUi() {
    this._uiLoaded = true;
    this._hass.connection.sendMessagePromise({ type: "frontend/get_user_data", key: "inim_alarm_ui" }).then((r) => {
      this._uiReady = true;
      // a choice made while it was loading wins over the stored one
      const pending = this._uiPending;
      const ui = { ...(r?.value && typeof r.value === "object" ? r.value : {}), ...(pending || {}) };
      this._uiPending = null;
      this._ui = ui;
      if (pending) this._hass.connection.sendMessagePromise({ type: "frontend/set_user_data", key: "inim_alarm_ui", value: ui }).catch(() => {});
      SIMPLE_ZONE_ICONS = ui.zoneIcons === "simple";
      if (typeof ui.areasHidden === "boolean") this._areasHidden = ui.areasHidden;
      if (typeof ui.weekHidden === "boolean") this._weekHidden = ui.weekHidden;
      if (typeof ui.eventsHidden === "boolean") this._eventsHidden = ui.eventsHidden;
      if (typeof ui.openHidden === "boolean") this._openHidden = ui.openHidden;
      if (Array.isArray(ui.boxFolds)) this._boxFolds = new Set(ui.boxFolds);
      if (typeof ui.evFilter === "string") this._evFilter = ui.evFilter;
      if (["fav", "on", "both"].includes(ui.outFilter)) this._outFilter = ui.outFilter;
      if (["single", "main", "grid", "3d", "casa"].includes(ui.planLayout)) this._planLayout = ui.planLayout;
      if (ui.planView) this._setPlanView(ui.planView);
      this._sig = ""; this._maybeRender();
    }).catch(() => { this._uiReady = true; /* older HA: this browser only */ });
  }

  // the floor plan as you left it: which floor, the floor brought forward in 3D, turn and zoom
  _setPlanView(v) {
    if (!v || typeof v !== "object") return;
    if (Number.isInteger(v.idx)) this._planIdx = v.idx;
    this._focus3d = Number.isInteger(v.focus) ? v.focus : null;
    if (typeof v.rot === "number") this._rot3d = v.rot;
    if (typeof v.zoom === "number") this._zoom3d = v.zoom;
  }

  _savePlanView() {
    const v = { idx: this._planIdx || 0, focus: this._focus3d ?? null, rot: this._rot3d ?? -28, zoom: this._zoom3d ?? 1 };
    try { localStorage.setItem("inim-panel-plan-view", JSON.stringify(v)); } catch (e) { /* no storage */ }
    clearTimeout(this._pvT);   // turning / zooming send many changes: save once at the end
    this._pvT = setTimeout(() => this._saveUi("planView", v), 600);
  }

  _saveUi(key, value) {
    if (!this._uiReady) { this._uiPending = { ...(this._uiPending || {}), [key]: value }; return; }
    this._ui = { ...(this._ui || {}), [key]: value };
    this._hass?.connection.sendMessagePromise({ type: "frontend/set_user_data", key: "inim_alarm_ui", value: this._ui }).catch(() => {});
  }
  // the tab the page opens on, chosen per device in the settings: the Dashboard (default),
  // the last one used, or a given one (e.g. the plan on a wall tablet)
  _startTab() {
    let start = "allarme";
    try {
      const pref = localStorage.getItem("inim-panel-start") || "allarme";
      start = pref === "last" ? (localStorage.getItem("inim-panel-last-tab") || "allarme") : pref;
    } catch (e) { /* no storage */ }
    return start;
  }

  // ?tab=… in the address (e.g. from a notification) opens that tab, then leaves the address clean.
  // Without it, arriving on the page (e.g. "Allarme" in the sidebar, also when already here)
  // goes back to the Dashboard tab.
  _tabFromUrl(arrived = false) {
    if (this._card || this._popup) return;
    const params = new URLSearchParams(location.search);
    const tab = params.get("tab");
    if (params.get("entry")) {   // the panel that sent the notification
      this._askedEntry = params.get("entry");
      params.delete("entry");
      if (this._allRoles) this._pickRoles();
    }
    if (!tab) {
      const start = this._startTab();
      if (arrived && this._tab !== start && location.pathname.startsWith("/inim-alarm")) {
        this._tab = start; this._sig = ""; this._maybeRender();
      }
      return;
    }
    this._tab = tab;
    params.delete("tab");
    const rest = params.toString();
    history.replaceState(history.state, "", `${location.pathname}${rest ? `?${rest}` : ""}${location.hash}`);
    this._sig = ""; this._maybeRender();
  }

  connectedCallback() {
    // set by Home Assistant before this element was defined (the script is loaded through a
    // loader, a moment later): plain values sitting over our setters, handed to them now
    for (const k of ["hass", "narrow", "panel", "route"]) {
      if (Object.prototype.hasOwnProperty.call(this, k)) { const v = this[k]; delete this[k]; this[k] = v; }
    }
    if (!this._popup) FULL_VIEWS.add(this);
    if (!this._card && !this._popup) this._tab = this._startTab();
    this._tabFromUrl();
    // a navigation (sidebar click) resets the tab; "back" (also closing an HA dialog) does not
    this._onLocation = () => this._tabFromUrl(true);
    this._onPop = () => this._tabFromUrl(false);
    window.addEventListener("location-changed", this._onLocation);
    window.addEventListener("popstate", this._onPop);
    this._camTimer = setInterval(() => this._camRefresh(), 3000);
    this._onResize = () => this._fitLog();
    window.addEventListener("resize", this._onResize);
    this._tick = setInterval(() => { this._sig = ""; this._maybeRender(); }, 60000);
    // wall tablet (screensaver on, not on a phone): back to the "Allarme" tab after 2 minutes
    // without touches; never during a walk test
    this._lastTouch = Date.now();
    this._onTouch = () => { this._lastTouch = Date.now(); this._unlockAudio(); };
    ["pointerdown", "keydown", "wheel", "touchstart"].forEach((t) => this.addEventListener(t, this._onTouch, { passive: true }));
    this._idle = setInterval(() => {
      // the first tab this person has (the Dashboard, unless hidden in "Schede visibili")
      const home = (this._p && this._tabs(this._p)[0]?.id) || "allarme";
      if (!this._card && this._saverOn && !this._narrow && this._tab !== home && !this._pending
          && !(this._p && this._walkLoad(this._p)) && Date.now() - this._lastTouch > 120000) {
        this._tab = home;
        this._sig = ""; this._maybeRender();
        this.shadowRoot.querySelector(".content")?.scrollIntoView({ block: "start" });
      }
      const ap = this._p && this._s(this._alarmId(this._p));
      if (!this._card && this._saverOn && !this._saving && !this._narrow && !this._pending && ap?.state !== "triggered"
          && Date.now() - this._lastTouch > 300000) {
        this._saving = true; this._saverAt = Date.now();
        this._sig = ""; this._maybeRender();
      }
    }, 15000);
  }
  // the log column reaches the bottom of the screen (or the end of the left
  // column, if that is longer) and scrolls inside: no page scrollbar because of it
  // the element that actually scrolls the page (HA's frame or the document)
  _scroller() {
    let el = this;
    while (el) {
      el = el.parentElement || el.getRootNode()?.host || null;
      if (el && /(auto|scroll)/.test(getComputedStyle(el).overflowY) && el.scrollHeight > el.clientHeight) return el;
    }
    return document.scrollingElement;
  }

  // the floor plan fills the room down to the bottom of the screen, without page scroll
  _fitPlan() {
    const wrap = this.shadowRoot.querySelector(".planwrap:not(.dash)");   // (the dashboard's house has its own height)
    if (!wrap) return;
    // same window width, layout and floors: keep the size worked out before. Measured again on
    // every redraw it shrank and grew while scrolling (on a phone the address bar hiding and
    // showing changes the window height, so only the width counts)
    const key = `${window.innerWidth}|${wrap.className}|${this._planIdx}|${this._planEdit ? 1 : 0}|${(this._planEdit ? this._planDraft : this._plans)?.length}`;
    if (this._phKey === key && this._ph) { wrap.style.setProperty("--ph", this._ph); return; }
    const top = wrap.getBoundingClientRect().top - this.getBoundingClientRect().top;
    const h = Math.max(240, Math.floor(window.innerHeight - top - 28));
    wrap.style.setProperty("--ph", `${h}px`);
    const sc = this._scroller();
    const over = sc ? sc.scrollHeight - sc.clientHeight : 0;
    if (over > 0 && h - over >= 240) wrap.style.setProperty("--ph", `${h - over - 4}px`);
    this._phKey = key; this._ph = wrap.style.getPropertyValue("--ph");
  }

  _fitLog() {
    this._fitPlan();
    this.shadowRoot.querySelectorAll(".plan img").forEach((img) => {
      if (!img.complete) img.addEventListener("load", () => this._fitPlan(), { once: true });
    });
    const col = this.shadowRoot.querySelector(".sidecol:not(.dash)");   // (the dashboard's log has its own height)
    if (!col) return;
    if (getComputedStyle(col).position !== "relative") { col.style.minHeight = ""; return; }
    const avail = window.innerHeight;
    const top = col.getBoundingClientRect().top - this.getBoundingClientRect().top;
    const h = Math.max(300, Math.floor(avail - top - 24));
    col.style.minHeight = `${h}px`;
    // whatever still makes the page scroll (paddings, HA's frame): take it off.
    // Measured on the element that actually scrolls (HA's frame or the page).
    const scroller = this._scroller();
    const over = scroller ? scroller.scrollHeight - scroller.clientHeight : 0;
    if (over > 0 && h - over >= 300) col.style.minHeight = `${h - over - 4}px`;
  }
  disconnectedCallback() {
    FULL_VIEWS.delete(this);
    window.removeEventListener("location-changed", this._onLocation);
    window.removeEventListener("popstate", this._onPop);
    clearInterval(this._camTimer);
    window.removeEventListener("resize", this._onResize);
    clearInterval(this._tick);
    clearTimeout(this._secT); this._secT = null;
    clearInterval(this._idle);
    this._beep(false);
    ["pointerdown", "keydown", "wheel", "touchstart"].forEach((t) => this.removeEventListener(t, this._onTouch));
  }

  // when the zone last opened or closed: kept by the integration across restarts
  // (ultimo_cambio, null while not known), else Home Assistant's last_changed
  _zoneChangedAt(id) {
    const st = this._s(id);
    if (!st) return NaN;
    const a = st.attributes || {};
    const ts = "ultimo_cambio" in a ? a.ultimo_cambio : st.last_changed;
    return ts ? Date.parse(ts) : NaN;
  }

  // " da 35 s" / " da 12 min" / " da 3 h" (today) / " dal lun 07/12 18:32"
  _changed(id) {
    const at = this._zoneChangedAt(id);
    const sec = (Date.now() - at) / 1000;
    if (Number.isNaN(sec)) return "";
    if (sec < 60) {
      // the seconds count: redraw in a second
      if (!this._secT) this._secT = setTimeout(() => { this._secT = null; this._sig = ""; this._maybeRender(); }, 1000);
      return ` ${t("da")} ${Math.max(0, Math.floor(sec))} s`;
    }
    if (sec < 3600) return ` ${t("da")} ${Math.floor(sec / 60)} min`;
    const d = new Date(at);
    if (d.toDateString() === new Date().toDateString()) return ` ${t("da")} ${Math.floor(sec / 3600)} h`;
    const day = d.toLocaleDateString(LOCALE(), { weekday: "short", day: "2-digit", month: "2-digit" }).replace(",", "");
    return ` ${t("dal")} ${day} ${d.toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit" })}`;
  }

  _ago(ts) {
    const min = Math.floor((Date.now() - new Date(ts).getTime()) / 60000);
    if (Number.isNaN(min)) return "";
    if (min < 1) return t("meno di un minuto");
    if (min < 60) return `${min} min`;
    // hours and minutes up to 6 h ("1 h 59 min", "3 h 05 min"), then hours only
    if (min < 360) return min % 60 ? `${Math.floor(min / 60)} h ${String(min % 60).padStart(2, "0")} min` : `${min / 60} h`;
    if (min < 1440) return `${Math.floor(min / 60)} h`;
    const d = Math.floor(min / 1440);
    return d === 1 ? `1 ${t("giorno")}` : `${d} ${t("giorni")}`;
  }

  set narrow(v) { this._narrow = v; this._sig = ""; this._maybeRender(); }
  set panel(v) {
    const before = this._panel?.config?.entry_id;
    this._panel = v;
    if (this._allRoles && before !== v?.config?.entry_id) { this._pickRoles(); this._sig = ""; this._maybeRender(); }
  }
  set route(v) { this._route = v; }

  async _load() {
    this._loading = true;
    // ha-card and our cards (inim-zone-gauge, inim-radio-card) for the Radio and Terminali tabs
    try { if (window.loadCardHelpers) await window.loadCardHelpers(); } catch (e) { /* optional */ }
    try { await import("/inim_alarm/inim-zone-gauge.js"); } catch (e) { /* optional */ }
    try {
      const res = await this._hass.connection.sendMessagePromise({ type: "inim_alarm/dashboard_entities" });
      this._allRoles = res.panels || [];
      this._pickRoles();
    } catch (e) {
      this._roles = [];
      this._error = t("Impossibile leggere le entità dell'integrazione.");
    }
    this._loading = false;
    this._sig = "";
    this._maybeRender();
  }

  // The panels this page shows: a sidebar page of its own has just one, the common
  // page those without one (all of them for cards, which choose by number). The
  // common page opens on the panel chosen last time.
  _pickRoles() {
    const all = this._allRoles;
    if (this._card || this._popup) { this._roles = all; return; }
    const own = this._panel?.config?.entry_id;
    const mine = all.filter((r) => own ? r.entry_id === own : !r.separate);
    this._roles = mine.length ? mine : all;
    let last = null;
    try { last = localStorage.getItem("inim-panel-entry"); } catch (e) { /* no storage */ }
    last = this._askedEntry || last;
    this._entry = Math.max(0, this._roles.findIndex((r) => r.entry_id === last));
  }

  // the alarm panel entity: the PIN one if there is one; a card can ask for the other
  _alarmId(p) {
    if (!p) return null;
    const { alarm_panel_pin: pin, alarm_panel: plain } = p.panel || {};
    return this._card && this._config?.pin === false ? (plain || pin) : (pin || plain);
  }

  get _p() { return (this._roles || [])[this._entry]; }

  _ids() {
    const p = this._p;
    if (!p) return [];
    const ids = [...Object.values(p.panel || {}), ...(p.faults || [])];
    (p.partitions || []).forEach((a) => ids.push(a.state, a.arming, a.alarm_memory));
    (p.zones || []).forEach((z) => ids.push(z.state, z.bypass, z.alarm_memory));
    if (this._tab === "allarme" || this._tab === "uscite") {
      (p.outputs || []).forEach((o) => ids.push(o.entity));
      (p.shutters || []).forEach((o) => ids.push(o.entity));
    }
    if (this._tab === "clima" || this._tab === "allarme") (p.thermostats || []).forEach((t) => { ids.push(t.entity); if (t.climate) ids.push(t.climate); });
    if (this._tab === "timer" || this._tab === "allarme") (p.timers || []).forEach((x) => ids.push(x.active, x.enabled));
    (p.terminals || []).forEach((t) => ids.push(t.resistance));
    (p.radio || []).forEach((r) => ids.push(r.field, r.battery));
    const sys = p.system || {};
    ids.push(...Object.values(sys.flags || {}));
    if (this._tab === "centrale") ids.push(...Object.values(sys.values || {}));
    return ids.filter(Boolean);
  }

  // the alarm sound follows the alarm entity on every update, whatever happens
  // to the drawing (a render that is skipped or fails must not leave it ringing)
  _updateBeep() {
    const p = this._p;
    const ap = p && this._s(this._alarmId(p));
    this._beep(Boolean(!this._card && this._sound && ap?.state === "triggered" && !this._overlayHidden));
  }

  _maybeRender() {
    if (!this._hass) return;
    this._updateBeep();
    if (this._dragging || this.shadowRoot?.activeElement?.tagName === "SELECT") return;
    const st = this._hass.states;
    this._busy.forEach((b, id) => {
      if (st[id]?.last_updated !== b.lu) this._busy.delete(id);          // the panel answered
      else if (Date.now() - b.at > 10000) {                               // no answer
        this._busy.delete(id);
        this._toast(`${t("Nessuna risposta dalla centrale")}: ${b.what}`);
      }
    });
    const sig = [
      this._roles ? this._roles.length : -1, this._entry, this._narrow, this._pending?.service, this._tab, this._zoneFilter, this._evFilter, this._outFilter,
      this._code.length, this._error, Math.floor(Date.now() / 60000), this._zoneSig(), this._overlayHidden, this._saving, this._sound, [...this._busy.keys()].join(","), (this._p?.favorites || []).join(","),
      ...this._ids().map((id) => `${id}=${st[id]?.last_updated}`),
    ].join("|");
    if (sig === this._sig) return;
    const tab = this._tab;
    this._sig = sig;
    // the page is drawn again from scratch: the card at the top of the screen
    // stays where it was (a section above that grows or shrinks, a chart that
    // arrives, would otherwise move what is being read)
    const anchor = tab === this._lastTab ? this._anchorBefore() : null;
    this._lastTab = tab;
    try {
      this._render();
    } finally {
      this._updateBeep();
      if (anchor) this._anchorAfter(anchor);
    }
  }

  // the first card or title visible at the top of the screen: its place among
  // all of them and its distance from the top
  _anchorBefore() {
    const root = this.shadowRoot;
    if (!root) return null;
    const els = [...root.querySelectorAll(".content .card, .content h2")];
    const top = Math.max(0, this.getBoundingClientRect().top);
    for (let i = 0; i < els.length; i++) {
      const r = els[i].getBoundingClientRect();
      if (r.bottom > top + 60) return { i, n: els.length, y: r.top };
    }
    return null;
  }

  _anchorAfter(a) {
    const els = [...this.shadowRoot.querySelectorAll(".content .card, .content h2")];
    const el = els[a.i];
    if (!el || els.length < a.i + 1) return;
    const dy = el.getBoundingClientRect().top - a.y;
    if (Math.abs(dy) < 2) return;
    // the element that scrolls: the first ancestor that can (across the shadow roots), or the page
    let s = this;
    while (s) {
      const cs = s instanceof Element ? getComputedStyle(s) : null;
      if (cs && /(auto|scroll)/.test(cs.overflowY) && s.scrollHeight > s.clientHeight) break;
      s = s.parentElement || s.getRootNode?.().host || null;
    }
    (s || document.scrollingElement || document.documentElement).scrollTop += dy;
  }

  _s(id) { return id ? this._hass.states[id] : undefined; }

  // the page's HTML laid over what is on screen (see morphChildren); the
  // listeners _wire adds again to an element that stays replace the old ones
  _morph(html) {
    const root = this.shadowRoot;
    if (!root.firstChild) { root.innerHTML = html; return; }
    const tpl = document.createElement("template");
    tpl.innerHTML = html;
    morphChildren(root, tpl.content);
  }

  _wireOnce(fn) {
    if (this._inWireOnce) { fn(); return; }   // a redraw from inside a redraw
    this._inWireOnce = true;
    const gen = this._wireGen = (this._wireGen || 0) + 1;
    const root = this.shadowRoot;
    const add = EventTarget.prototype.addEventListener;
    const remove = EventTarget.prototype.removeEventListener;
    EventTarget.prototype.addEventListener = function (type, handler, opts) {
      if (this instanceof Node && this.getRootNode?.() === root) {
        const old = (this.__inimL || []).filter((l) => l.gen !== gen);
        old.forEach((l) => remove.call(this, l.type, l.handler, l.opts));
        this.__inimL = (this.__inimL || []).filter((l) => l.gen === gen);
        this.__inimL.push({ type, handler, opts, gen });
      }
      return add.call(this, type, handler, opts);
    };
    try { fn(); } finally { EventTarget.prototype.addEventListener = add; this._inWireOnce = false; }
  }

  // the Zone tab: its history column (zone openings and closings, from the recorder and then live)
  // and the walk test, which runs until "Termina" (also on the other tabs and across a page reload)
  _zoneSig() {
    const p = this._p;
    if (!p || this._card || this._popup) return "";
    this._zhTrack(p);
    let w = this._walkLoad(p);
    if (w) {
      this._zhLoad(p);
      // no zone opened for WALK_IDLE: the test ends by itself, its summary waits on the Zone tab
      if (this._zh) {
        const last = this._zh.reduce((m, [ts, , o]) => (o && ts > m ? ts : m), w.start);
        if (Date.now() - last > WALK_IDLE) { this._walkStop(p); this._walkShown = false; w = null; }
      }
    }
    if (this._tab !== "zone") {
      // a walk test goes on on the other tabs (the Zone tab shows it is running); a summary goes
      // once it has been seen
      if (this._walkShown) this._walkDone = null;
      if (!w) return `${this._walkDone ? 1 : 0}`;
    } else if (this._walkDone) this._walkShown = true;
    this._zhLoad(p);
    return `${(this._zh || []).length}:${w ? w.start : "-"}:${this._walkDone ? 1 : 0}`;
  }

  // the openings and closings of the zones in the last 24 hours, from the recorder; then each new
  // one as it comes. Kept as [time ms, zone entity, 1 open / 0 closed], oldest first
  _zhLoad(p) {
    if (this._zhEntry === p.entry_id) return;
    this._zhEntry = p.entry_id; this._zh = null;
    const ids = (p.zones || []).map((z) => z.state).filter(Boolean);
    if (!ids.length) { this._zh = []; return; }
    this._hass.connection.sendMessagePromise({
      type: "history/history_during_period", start_time: new Date(Date.now() - 86400000).toISOString(),
      entity_ids: ids, minimal_response: true, no_attributes: true, significant_changes_only: false,
    }).then((r) => {
      const ev = [];
      for (const [id, list] of Object.entries(r || {})) {
        let prev = null;
        for (const it of list || []) {
          // only real openings and closings: a zone unavailable for a while (integration
          // reloaded, panel offline) and back as it was is no change
          const st = it.s ?? it.state, ts = (it.lc ?? it.lu ?? 0) * 1000 || Date.parse(it.last_changed);
          if (st !== "on" && st !== "off") continue;
          if (prev !== null && st !== prev) ev.push([ts, id, st === "on" ? 1 : 0]);
          prev = st;
        }
      }
      ev.sort((x, y) => x[0] - y[0]);
      this._zh = ev; this._zhPrev = null;
      this._zhTrack(p); this._sig = ""; this._maybeRender();
    }).catch(() => { this._zh = []; this._zhPrev = null; this._zhTrack(p); this._sig = ""; this._maybeRender(); });
  }

  _zhTrack(p) {
    if (!this._zh || this._zhEntry !== p.entry_id) return;
    const first = !this._zhPrev;
    this._zhPrev ||= {};
    for (const z of p.zones || []) {
      const st = this._s(z.state);
      if (!st) continue;
      // the last open/closed seen: unavailable in between (a reload) is skipped
      if (st.state !== "on" && st.state !== "off") continue;
      const before = this._zhPrev[z.state];
      if (!first && before !== undefined && before !== st.state) {
        this._zh.push([Date.parse(st.last_changed) || Date.now(), z.state, st.state === "on" ? 1 : 0]);
        if (this._zh.length > 2000) this._zh.splice(0, this._zh.length - 2000);
      }
      this._zhPrev[z.state] = st.state;
    }
  }

  // the alarm entity is not available: say why instead of "unavailable"
  _downInfo(p) {
    const on = (id) => Boolean(id) && this._s(id)?.state === "on";
    if (on(p?.panel?.link_suspend)) return { label: "Collegamento sospeso", color: "var(--warning-color, #ff9800)", icon: "mdi:lan-disconnect" };
    if (on(p?.system?.flags?.programming)) return { label: "Centrale in programmazione", color: "var(--warning-color, #ff9800)", icon: "mdi:cog-sync" };
    return { label: "Centrale non raggiungibile", color: "var(--disabled-text-color)", icon: "mdi:lan-pending" };
  }

  // a read that failed because the panel was not reachable (Prime/STUDIO
  // connected, a short drop...): a plain sentence, the technical text below
  _readError(what, err, refresh) {
    return `<div class="card rerr" title="${esc(err)}">
      <ha-icon icon="mdi:lan-pending"></ha-icon>
      <div><b>${t(what)}</b>
        <div class="muted">${t("La centrale non risponde in questo momento, per esempio perché Prime/STUDIO è collegato o la connessione è appena caduta.")}</div>
        <div class="rretry"><span class="spin"></span>${t("Riprovo da solo tra poco…")}</div></div>
      ${refresh}</div>`;
  }

  // armed/disarmed: the panel's scenario name, as on the keypad ("Acceso notte");
  // otherwise Home Assistant's own words ("Attivo notte"); arming, alarm...: ours
  _stateTitle(ap, info) {
    const st = ap?.state || "";
    if (st.startsWith("armed") || st === "disarmed") {
      const sc = ap.attributes.active_scenario;
      if (sc && sc !== "unavailable" && sc !== "unknown") return sc;
      const l = this._hass.localize?.(`component.alarm_control_panel.entity_component._.state.${st}`);
      if (l) return l;
    }
    return t(info.label);
  }
  _name(id, fallback) {
    const s = this._s(id);
    return (s?.attributes.friendly_name || fallback || id || "").trim();
  }
  _zoneName(z) {
    // "Zone INGRESSO" / "INGRESSO" -> "INGRESSO"
    return this._name(z.state).replace(/^Zon[ae]\s+/i, "");
  }

  _render() {
    const root = this.shadowRoot;
    const p = this._p;
    const css = `<style>${STYLE}</style>`;
    // camera pictures already on screen: put back as they are after the redraw (a new
    // <img>, even from the cache, shows a black frame while it decodes)
    this._oldCams = [...(root?.querySelectorAll("img[data-cam].ok") || [])];
    if (this._popup) {
      // shown over a dashboard with Inim cards, unless the panel or the alarm card is there (they have their own)
      const on = p && this._s(this._alarmId(p))?.state === "triggered" && ![...FULL_VIEWS].some((v) => v.isConnected);
      root.innerHTML = on ? `${css}${this._overlay(p)}` : "";
      if (on) { this._placeCards(); this._wire(); }
      return;
    }
    // like HA's own dashboards: the tabs sit in the header bar (icons only on a phone)
    const head = `
      <div class="toolbar">
        <ha-menu-button></ha-menu-button>
        ${p ? `<div class="tabs">${this._tabs(p).filter((tab) => tab.id !== "notifiche").map((tab) => `
          <button class="tab ${tab.id === this._tab ? "sel" : ""}" data-tab="${tab.id}" title="${esc(t(tab.label))}">
            <ha-icon icon="${tab.icon}"></ha-icon><span>${t(tab.label)}</span>${tab.badge ? `<b class="badge ${tab.badgeCls || ""}">${tab.badge}</b>` : ""}</button>`).join("")}</div>`
          : `<div class="title">${t("Allarme")}</div>`}
        ${p ? `<button class="sound ${this._tab === "notifiche" ? "sel" : ""}" data-tab="notifiche" title="${t("Impostazioni")}"><ha-icon icon="mdi:cog-outline"></ha-icon></button>` : ""}
        ${(this._roles || []).length > 1 ? `<select class="entry">${this._roles.map((r, i) =>
          `<option value="${i}" ${i === this._entry ? "selected" : ""}>${esc(r.title)}</option>`).join("")}</select>` : ""}
      </div>`;
    if (!this._roles) {
      root.innerHTML = `${css}${this._card ? "" : head}<div class="content"><div class="muted">${t("Caricamento…")}</div></div>`;
      this._wire();
      return;
    }
    if (!p) {
      root.innerHTML = `${css}${this._card ? "" : head}<div class="content"><div class="card">${esc(this._error || t("Nessuna centrale Inim configurata."))}</div></div>`;
      this._wire();
      return;
    }
    // the whole panel turned off for this user by an admin ("Schede visibili",
    // column "Pannello"): nothing but a note (admins always see it)
    if (!this._card && !this._houseCard && !this._hass.user?.is_admin
        && (p.admin_only || ((p.hidden_tabs || {})[this._hass.user?.id] || []).includes("pannello"))) {
      root.innerHTML = `${css}${`<div class="toolbar"><ha-menu-button></ha-menu-button><div class="title">${t("Allarme")}</div></div>`}<div class="content"><div class="card">${t("Pannello non disponibile per questo utente.")}</div></div>`;
      this._wire();
      return;
    }
    if (this._houseCard) {   // the Casa 3D card: only the house
      root.innerHTML = `${css}<ha-card class="housecard">${this._planTab(p)}</ha-card>`;
      this._fitLog();
      this._wire();
      return;
    }
    if (this._card) this._tab = "allarme";
    else if (!this._tabs(p).some((t) => t.id === this._tab)) this._tab = this._tabs(p)[0]?.id || "allarme";
    if (this._tab !== "allarme") {
      const body = { zone: () => this._zonesTab(p), uscite: () => this._outputsTab(p, true), clima: () => this._climateTab(p), timer: () => this._timersTab(p), camere: () => this._camerasTab(p), piantina: () => this._planTab(p), notifiche: () => this._notifyTab(p),
        radio: () => this._cardsTab(p, "radio"), terminali: () => this._cardsTab(p, "terminali"), centrale: () => this._systemTab(p), periferiche: () => this._periphTab(p), icone: () => this._iconsTab(p), registro: () => this._logTab(p) }[this._tab]();
      const html = `${css}${head}<div class="content ${this._narrow ? "narrow" : ""}" data-page="${this._tab}">${this._suspendBanner(p)}${this._pageTitle(p)}${body}</div>${this._overlay(p)}${this._saver(p)}`;
      if (this._tab === "piantina" || this._morphOff) {   // the house draws itself: rebuilt as before
        root.innerHTML = html;
        this._fitLog(); this._placeCards(); this._wire();
      } else {
        this._morph(html);
        this._wireOnce(() => { this._fitLog(); this._placeCards(); this._wire(); });
      }
      return;
    }
    const panelId = this._alarmId(p);
    const ap = this._s(panelId);
    const info = STATE[ap?.state] || this._downInfo(p);
    const zones = p.zones || [];
    const open = zones.filter((z) => this._s(z.state)?.state === "on");
    const bypassed = zones.filter((z) => this._s(z.bypass)?.state === "on");
    const memories = zones.filter((z) => this._s(z.alarm_memory)?.state === "on");
    const faults = (p.faults || []).filter((f) => this._s(f)?.state === "on");
    // the areas and zones tampered with: going on (red), or over and in memory until cleared (orange)
    const tamper = this._s(p.panel.tamper_memory)?.attributes;
    const tamperNow = { zone: tamper?.zone_in_corso || [], aree: tamper?.aree_in_corso || [] };
    const tamperOn = tamperNow.zone.length + tamperNow.aree.length > 0;
    const tampered = tamperOn || this._s(p.panel.tamper_memory)?.state === "on" ? tamper : null;
    const summary = [
      open.length && `${open.length} ${t(open.length === 1 ? "zona aperta" : "zone aperte")}`,
      bypassed.length && `${bypassed.length} ${t(bypassed.length === 1 ? "esclusa" : "escluse")}`,
      memories.length && `${memories.length} ${t(memories.length === 1 ? "memoria" : "memorie")}`,
      tampered && t(tamperOn ? "sabotaggio in corso" : "memoria sabotaggio"),
      faults.length && `${faults.length} ${t(faults.length === 1 ? "guasto" : "guasti")}`,
    ].filter(Boolean).join(" · ") || t("Tutto regolare");

    const feat = ap?.attributes.supported_features || 0;
    const armed = ap && ap.state !== "disarmed";
    const actions = ACTIONS.filter((a) => feat & a.feature);
    // disarmed: the arming modes; armed: only "Disinserisci" (the title says the mode)
    const buttons = armed ? `
      <div class="actions">
        <button class="act disarm" style="--b:var(--inim-ok)" data-service="alarm_disarm">
          <ha-icon icon="mdi:shield-off-outline"></ha-icon><span>${t("Disinserisci")}</span></button>
      </div>` : (actions.length ? `
      <div class="actions">
        ${actions.map((a) => `
          <button class="act" style="--b:${a.color}" data-service="${a.service}">
            <ha-icon icon="${a.icon}"></ha-icon><span>${t(a.label)}</span></button>`).join("")}
      </div>` : `
      <div class="act-hint">${t("Nessun inserimento configurato. Impostali in Opzioni → Pannello allarme.")}</div>`);
    // "da 2 h · Home Assistant": since the last change, and who armed/disarmed (panel log)
    const lastArm = (this._s(p.panel.log_events)?.attributes.events || []).find((e) => /ins/i.test(e.type || ""));
    let who = lastArm ? (lastArm.location || lastArm.agent || "") : "";
    // when it changed: the panel log knows it even after an HA restart
    // (last_changed is then the restart time)
    const logAt = lastArm ? Date.parse(lastArm.timestamp) : NaN;
    const changedAt = ap?.last_changed
      ? (logAt < Date.parse(ap.last_changed) ? logAt : Date.parse(ap.last_changed)) : NaN;
    // who did it from HA: the integration remembers it (survives restarts)
    const luKey = `${p.entry_id}|${ap?.last_changed}|${lastArm?.timestamp}`;
    if (this._luKey !== luKey) {
      this._luKey = luKey;
      this._hass.connection.sendMessagePromise({ type: "inim_alarm/last_user", entry_id: p.entry_id })
        .then((r) => { this._lastUser = r; this._sig = ""; this._maybeRender(); }).catch(() => {});
    }
    const lu = this._lastUser;
    // the HA command closest to that change (a later one may have failed, e.g. open zones)
    if (/home assistant/i.test(who) && lu) {
      const near = [lu, ...(lu.log || [])].filter((c) => c?.name && Math.abs(Date.parse(c.at) - changedAt) < 180000)
        .sort((x, y) => Math.abs(Date.parse(x.at) - changedAt) - Math.abs(Date.parse(y.at) - changedAt))[0];
      if (near) who = near.name;
    }
    const since = isNaN(changedAt) ? "" : this._ago(new Date(changedAt).toISOString());
    const sinceLine = [since && `${t("da")} ${since}`, who].filter(Boolean).join(" · ");

    // without the Dashboard (Schede visibili) the alarm screen only shows, no disarm
    const noControls = !this._hass.user?.is_admin
      && ((p.hidden_tabs || {})[this._hass.user?.id] || []).includes("allarme");
    const keypad = noControls ? "" : this._pending ? `
      <div class="keypad card">
        <div class="kp-title">${t("Codice per")} ${esc(t(this._pending.label))}</div>
        <div class="kp-code">${"●".repeat(this._code.length) || "&nbsp;"}</div>
        <div class="kp-grid">
          ${[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `<button class="key" data-key="${n}">${n}</button>`).join("")}
          <button class="key muted" data-key="cancel">${t("Annulla")}</button>
          <button class="key" data-key="0">0</button>
          <button class="key ok" data-key="ok">OK</button>
        </div>
      </div>` : "";

    // the last arm was refused because of open zones: say which, offer to exclude them
    const lc = ap?.attributes.last_command;
    const lcKey = lc ? JSON.stringify(lc) : "";
    // the same refusal twice leaves the attributes unchanged: then the end of
    // the "arming" state says the new attempt is over
    const busy = ["arming", "pending"].includes(ap?.state);
    if (this._armReq && busy) this._armReq.saw = true;
    if (this._armReq && lc && (lcKey !== this._lcSeen || (this._armReq.saw && !busy)) && lc.success === false && (lc.open_zones || []).length
        && Date.now() - this._armReq.at < 120000) {
      this._armFail = { ...this._armReq, zones: lc.open_zones, pick: new Set(lc.open_zones) };
      this._armReq = null;
    }
    this._lcSeen = lcKey;
    const fail = this._armFail;
    // shown as a popup over the page (it used to push everything down)
    if (fail) { this._armDlg = false; this._pending = null; }
    const failInner = fail ? `
        <h3 class="failh"><ha-icon icon="mdi:alert-outline"></ha-icon>${t("Inserimento non riuscito: zone aperte")}</h3>
        <div class="chips">${fail.zones.map((n) => `<label class="chip ${fail.pick.has(n) ? "red" : ""}"><input type="checkbox" data-failpick="${esc(n)}" ${fail.pick.has(n) ? "checked" : ""}>${esc(n)}</label>`).join("")}</div>
        <div class="fbtns">
          <button class="small" data-fail="close">${t("Chiudi")}</button>
          <button class="small primary" data-fail="retry" ${fail.pick.size ? "" : "disabled"}>${t("Escludi e riprova")}</button>
        </div>` : "";
    // compact card: shown inside its own popup (see the arming flow there)
    // during the arming flow the open zones are shown in its popup
    const failBox = fail && !this._flow ? `<dialog class="armdlg faildlg">${failInner}</dialog>` : "";

    const prog = this._loadProgramming(p);
    const yn = (v) => t(v ? "sì" : "no");
    const areaName = (pid) => (p.partitions || []).find((a) => a.partition_id === Number(pid))?.name || `${t("Area")} ${pid}`;
    const areaInfo = (a) => {
      const x = prog?.areas?.[a.partition_id];
      if (!x) return "";
      return this._infoBtn(`area:${a.partition_id}`, `${a.name || areaName(a.partition_id)} · ${t("Tempi")}`, [
        [t("Tempo di uscita"), /^\d+$/.test(String(x.exit)) ? `${x.exit} s` : String(x.exit).replace(/s$/, " s")],
        [t("Tempo di ingresso"), /^\d+$/.test(String(x.entry)) ? `${x.entry} s` : String(x.entry).replace(/s$/, " s")],
        ...(x.entry2 == null ? [] : [[t("Tempo di ingresso 2"), String(x.entry2).replace(/s$/, " s")]]),
        [t("Tempo di preavviso"), `${x.warning} min`], [t("Tempo di ronda"), `${x.patrol} min`],
        [t("Autoreset memoria all'inserimento"), yn(x.autoreset)], [t("Cancella coda telefonica al disinserimento"), yn(x.cancel_queue)],
        [t("Autoinserimento parziale"), yn(x.partial_autoarm)],
      ], "", "mdi:timer-outline");
    };
    const areas = (p.partitions || []).map((a) => {
      const st = this._s(a.state)?.state;
      const arm = this._s(a.arming)?.state;
      const mem = this._s(a.alarm_memory)?.state === "on";
      const tmem = (tampered?.partition_ids || []).includes(Number(a.partition_id));
      const cls = st === "alarm" || st === "tamper" ? "alarm" : arm && arm !== "disarmed" ? "armed" : "ok";
      return `
        <div class="area ${cls}" data-more="${esc(a.arming || a.state)}">
          <div class="area-name"><ha-icon icon="${nameIcon(a.name || "", false, "mdi:home-outline")}"></ha-icon><span class="aname">${esc(a.name || this._name(a.state))}</span>${areaInfo(a)}</div>
          <div class="area-arm">${esc(t(ARMING[arm] || arm || "—"))}${st && st !== "ok" ? ` · <b>${esc(t(AREA_STATE[st] || st))}</b>` : ""}${mem ? ` · <b>${t("memoria")}</b>` : ""}${tmem ? ` · <b class="tmem">${t("memoria sabotaggio")}</b>` : ""}</div>
          ${(mem || tmem) && a.reset_memory ? `<button class="small" data-press="${esc(a.reset_memory)}">${t("Cancella memoria")}</button>` : ""}
        </div>`;
    }).join("");

    const prevOpen = this._prevOpen;
    // an open zone that is also bypassed: still listed (it is open) but grey, marked "esclusa", after the others
    const chips = (list, cls, icon) => list.map((z) => {
      const byp = cls === "red" && this._s(z.bypass)?.state === "on";
      const c = byp ? "grey" : cls;
      return `<button class="chip ${c} ${c === "red" && prevOpen && !prevOpen.has(z.state) ? "new" : ""}" data-more="${esc(z.state)}"><ha-icon icon="${icon || zoneIcon(this._zoneName(z), true)}"></ha-icon>${esc(this._zoneName(z))}${byp ? ` <span class="cx">· ${t("esclusa")}</span>` : ""}</button>`;
    }).join("");
    this._prevOpen = new Set(open.map((z) => z.state));
    const changed = this._prevState !== null && this._prevState !== ap?.state;
    this._prevState = ap?.state;

    const allEvents = this._s(p.panel.log_events)?.attributes.events || [];
    const evRe = EVENT_FILTERS.find(([k]) => k === this._evFilter)?.[2];
    const events = allEvents.filter((e) => !evRe || evRe.test(e.type || "")).slice(0, this._narrow ? 8 : 60);
    const hasLog = !this._card && this._tabs(p).some((x) => x.id === "registro");
    const volt = parseFloat(this._s(p.panel.supply_voltage)?.state);
    const scen = this._s(p.panel.active_scenario)?.state;
    const okv = (id) => { const v = this._s(id)?.state; return v && v !== "unavailable" && v !== "unknown" ? v : null; };
    const gsmOp = okv(p.panel.gsm_operator), gsmSig = okv(p.panel.gsm_signal);
    const sysline = this._card && this._config?.details === false ? "" : [
      // "PR120" -> "Prime120" (the panel reports its short code)
      esc([p.model && p.model.replace(/^PR(\d)/, "Prime$1"), p.firmware && `firmware ${p.firmware}`].filter(Boolean).join(" · ")),
      Number.isNaN(volt) ? "" : `<span class="${volt < 12.5 ? "warnv" : ""}" data-more="${esc(p.panel.supply_voltage)}">${volt.toFixed(1).replace(".", ",")} V</span>`,
    ].filter(Boolean).join(" · ");
    // GSM: signal bars at the top right of the card (operator next to them), not in the text
    const sigN = gsmSig !== null ? Number(gsmSig) : NaN;
    const gsmBadge = this._card && this._config?.details === false ? "" : gsmOp || gsmSig !== null ? `<span class="gsm ${sigN < 30 ? "warnv" : ""}" data-more="${esc(p.panel.gsm_signal || p.panel.gsm_operator)}" title="GSM${gsmSig !== null ? ` ${Math.round(sigN)}%` : ""}">
            <ha-icon icon="${Number.isNaN(sigN) ? "mdi:signal-cellular-outline" : sigN < 25 ? "mdi:signal-cellular-1" : sigN < 55 ? "mdi:signal-cellular-2" : "mdi:signal-cellular-3"}"></ha-icon>${gsmOp ? esc(gsmOp) : ""}</span>` : "";
    const title = this._stateTitle(ap, info);
    const scenTxt = scen && scen !== "unavailable" && scen !== title ? `<span data-more="${esc(p.panel.active_scenario)}">${t("Scenario")}: ${esc(scen)}</span>` : "";
    // only the lists with something in them get a card; the empty ones share one green line
    // fold: a key makes the card closable (title tap), remembered per user like the areas
    const box = (title, icon, n, body, extra = "", fold = "") => {
      const shut = fold === "open" ? this._openHidden : Boolean(fold) && this._boxFolds.has(fold);
      return `
          <div class="card ${shut ? "shut" : ""}">
            <h3 ${fold ? `class="bfold" data-fold="${fold}"` : ""}><ha-icon icon="${icon}"></ha-icon>${title} <span class="n">${n}</span>
              ${fold ? `<span class="evfold"><ha-icon icon="${shut ? "mdi:chevron-down" : "mdi:chevron-up"}"></ha-icon></span>` : ""}</h3>
            ${shut ? "" : `<div class="chips">${body}</div>${extra}`}
          </div>`;
    };
    const boxes = [];
    const empty = [];
    if (open.length) boxes.push(box(t("Zone aperte"), "mdi:door-open", open.length, chips([...open.filter((z) => this._s(z.bypass)?.state !== "on"), ...open.filter((z) => this._s(z.bypass)?.state === "on")], "red", null), "", "open"));
    else empty.push(t("nessuna zona aperta"));
    if (memories.length) boxes.push(box(t("Memorie di allarme"), "mdi:alarm-light-outline", memories.length, chips(memories, "orange", "mdi:history"),
      p.panel.reset_memories ? `<button class="small" data-press="${esc(p.panel.reset_memories)}">${t("Cancella tutte le memorie")}</button>` : "", "mem"));
    else if (!tampered) empty.push(t("nessuna memoria"));
    if (tampered) {
      const list = [["zone", "mdi:shield-alert-outline"], ["aree", "mdi:home-alert-outline"]].flatMap(([k, icon]) =>
        [...new Set([...tamperNow[k], ...(tampered[k] || [])])].map((n) => [n, icon, tamperNow[k].includes(n)]));
      boxes.push(box(t(tamperOn ? "Sabotaggio in corso" : "Memorie di sabotaggio"), "mdi:shield-alert-outline", list.length,
        list.map(([n, icon, now]) => `<button class="chip ${now ? "red" : "orange"}" data-more="${esc(p.panel.tamper_memory)}"><ha-icon icon="${now ? icon : "mdi:history"}"></ha-icon>${esc(n)}${tamperOn ? ` · ${t(now ? "in corso" : "finito")}` : ""}</button>`).join(""),
        p.panel.reset_memories ? `<button class="small" data-press="${esc(p.panel.reset_memories)}">${t("Cancella tutte le memorie")}</button>` : "", "tmem"));
    }
    if (bypassed.length) boxes.push(box(t("Zone escluse"), "mdi:shield-remove-outline", bypassed.length, chips(bypassed, "grey", "mdi:minus-circle"),
      p.panel.reset_bypasses ? `<button class="small" data-icon="mdi:shield-plus-outline" data-press="${esc(p.panel.reset_bypasses)}">${t("Includi tutte")}</button>` : "", "byp"));
    else empty.push(t("nessuna esclusione"));
    // the panel keeps a fault on until its memories are cleared (as on the keypad), even once it is over
    if (faults.length) boxes.push(box(t("Memorie guasti"), "mdi:alert-outline", faults.length,
      faults.map((f) => {
        // in progress (from the panel log) = red; over but still in memory = orange
        const now = this._s(f)?.attributes?.in_corso;
        return `<button class="chip ${now ? "red" : "orange"}" data-more="${esc(f)}"><ha-icon icon="${now ? "mdi:alert" : "mdi:history"}"></ha-icon>${esc(this._name(f))}${now === true ? ` · ${t("in corso")}` : now === false ? ` · ${t("finito")}` : ""}</button>`;
      }).join(""),
      p.panel.reset_memories ? `<button class="small" data-press="${esc(p.panel.reset_memories)}">${t("Cancella memorie")}</button>` : "", "flt"));
    else empty.push(t("nessun guasto"));
    const okline = empty.length ? `<div class="okline"><ha-icon icon="mdi:check-circle"></ha-icon>${empty.join(" · ").replace(/^./, (c) => c.toUpperCase())}</div>` : "";
    // the starred cameras go beside the house, when it is shown (not again under Telecamere)
    const camIds = this._houseReady(p) ? (p.favorites || []).filter((id) => id.startsWith("camera.") && new Set(this._cameras(p)).has(id)) : [];
    this._camsBeside = camIds.length > 0;
    const outputs = (p.outputs || []).length || (p.shutters || []).length || (p.thermostats || []).length
      || (p.favorites || []).some((k) => k.startsWith("per:"))
      ? (this._outputsTab(p, false) || `<div class="hint"><ha-icon icon="mdi:star-outline"></ha-icon><span>${t((p.thermostats || []).length ? "Scegli con la stella, nelle schede <b>Uscite</b> e <b>Termostati</b>, cosa mostrare qui." : "Scegli dalla scheda <b>Uscite</b>, con la stella, quali uscite e tapparelle mostrare qui.")}</span></div>`)
      : "";
    this._camsBeside = false;
    const fmt = (ts) => {
      const d = new Date(ts);
      return isNaN(d) ? "" : d.toLocaleString(LOCALE(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
    };

    const hero = `
        <div class="hero card ${ap?.state === "triggered" ? "blink" : ""} ${this._config?.blink !== false && ap?.state?.startsWith("armed") ? "armblink" : ""} ${["arming", "pending"].includes(ap?.state) ? "arming" : ""} ${changed ? "changed" : ""}" style="--c:${info.color};--ad:-${Date.now() % 1600}ms;animation-delay:-${Date.now() % 1200}ms">
          ${gsmBadge}
          <div class="ring" data-more="${esc(panelId)}"><ha-icon icon="${info.icon}"></ha-icon></div>
          <div class="hero-text">
            <div class="state">${esc(title)}${sinceLine || scenTxt ? ` <span class="since">${[esc(sinceLine), scenTxt].filter(Boolean).join(" · ")}</span>` : ""}</div>
            <div class="summary">${esc(summary)}</div>
            ${sysline ? `<div class="model">${sysline}</div>` : ""}
          </div>
          ${keypad ? "" : buttons}
        </div>`;
    // the arming flow stays in the popup: in progress, then the open zones or the result
    const fl = this._flow;
    if (fl && fl.phase === "run") {
      if (fail) fl.phase = "fail";
      else if (ap?.state?.startsWith("armed")) {
        fl.phase = "ok";
        setTimeout(() => { if (this._flow === fl) { this._flow = null; this._armDlg = false; this._sig = ""; this._maybeRender(); } }, 2500);
      } else if (this._error || (!this._armReq && !fl.excluding) || Date.now() - fl.at > 90000
        || (this._armReq?.saw && !busy && ap?.state === "disarmed" && lc?.success === false)) fl.phase = "err";
    }
    // popup closed while arming: it comes back for the open zones, otherwise it stays closed
    if (fl?.hidden) { if (fl.phase === "fail") fl.hidden = false; else if (fl.phase !== "run") this._flow = null; }
    const fv = this._flow && !this._flow.hidden ? this._flow : null;
    if (fv && this._card && this._config?.compact) this._armDlg = true;
    const fa = fv ? (ACTIONS.find((a) => a.service === fv.service) || ACTIONS[0]) : null;
    const flBody = !fv ? "" : fv.phase === "fail" && fail ? failInner
      : fv.phase === "ok" ? `
      <div class="flow ok" style="--b:${fa.color}">
        <div class="fring"><ha-icon icon="${fa.icon}"></ha-icon><span class="fcheck"><ha-icon icon="mdi:check"></ha-icon></span></div>
        <div class="ft">${t("Inserito")}</div>
        <div class="fs">${esc(scen && scen !== "unavailable" && !/^spento$/i.test(scen) ? scen : t(fa.label))}</div>
      </div>`
      : fv.phase === "err" ? `
      <div class="flow err">
        <div class="fring"><ha-icon icon="mdi:alert-outline"></ha-icon></div>
        <div class="ft">${t("Inserimento non riuscito")}</div>
        <div class="fs">${esc(this._error || t("La centrale non ha confermato"))}</div>
      </div>
      <div class="fbtns"><button class="small" data-flowclose>${t("Chiudi")}</button></div>`
      : `
      <div class="flow run" style="--b:${fa.color}">
        <div class="fring"><ha-icon icon="${fa.icon}"></ha-icon></div>
        <div class="ft">${t(fv.excluding ? "Esclusione zone…" : "Inserimento in corso…")}</div>
        <div class="fs">${t(fa.label)}</div>
      </div>`;
    // panel and big card: the same flow in a popup of its own
    const flowDlg = fv && !(this._card && this._config?.compact) ? `
      <dialog class="armdlg flowdlg">
        <div class="dlg-head"><span>${t("Allarme")}</span>
          <button class="dlg-x" data-flowclose title="${t("Chiudi")}"><ha-icon icon="mdi:close"></ha-icon></button></div>
        ${flBody}
      </dialog>` : "";
    const errBox = this._error && !this._flow ? `<div class="card err">${esc(this._error)}</div>` : "";
    if (this._card) {
      // Lovelace card: only the state, the buttons and the keypad
      if (this._config?.compact) {
        // compact: one button on the card; the arming modes and the code open in a popup
        if (armed && !this._flow) this._armDlg = false;
        const one = armed ? buttons : `
      <div class="actions">
        <button class="act arm" style="--b:var(--inim-armed)" data-armopen>
          <ha-icon icon="mdi:shield-lock-outline"></ha-icon><span>${t("Inserisci")}</span></button>
      </div>`;
        // under the state: since when, then who (two lines), not the open zones
        const heroC = hero.replace(buttons, one)
          .replace(`<div class="summary">${esc(summary)}</div>`, since || who
            ? `<div class="summary">${esc(since ? `${t("da")} ${since}` : who)}</div>${since && who ? `<div class="summary">${esc(who)}</div>` : ""}`
            : `<div class="summary">${esc(summary)}</div>`);
        const dlg = this._armDlg || this._pending || fv ? `
      <dialog class="armdlg">
        <div class="dlg-head"><span>${t("Allarme")}</span>
          <button class="dlg-x" data-dlgclose title="${t("Chiudi")}"><ha-icon icon="mdi:close"></ha-icon></button></div>
        ${fv ? flBody : this._pending ? keypad : `
          <div class="dlg-acts">${actions.map((a) => `
          <button class="act" style="--b:${a.color}" data-service="${a.service}">
            <ha-icon icon="${a.icon}"></ha-icon><span>${t(a.label)}</span></button>`).join("")}</div>`}
      </dialog>` : "";
        const ist = ["soft", "filled", "outline", "white"].includes(this._config.icon_style) ? `is-${this._config.icon_style}` : "";
        root.innerHTML = `${css}<ha-card class="inimcard compact ${ist}">${heroC}${errBox}${failBox}</ha-card>${dlg}`;
        this._wire();
        const d = root.querySelector("dialog.armdlg:not(.faildlg)");
        if (d) {
          try { d.showModal(); } catch (e) { d.setAttribute("open", ""); }
          const close = () => {
            if (this._flow?.phase === "run") this._flow.hidden = true; else { this._flow = null; this._armFail = null; }
            this._armDlg = false; this._pending = null; this._code = ""; this._sig = ""; this._maybeRender();
          };
          d.querySelector("[data-flowclose]")?.addEventListener("click", close);
          d.addEventListener("cancel", (e) => { e.preventDefault(); close(); });
          d.addEventListener("click", (e) => { if (e.target === d) close(); });   // tap outside
          d.querySelector("[data-dlgclose]")?.addEventListener("click", close);
        }
        root.querySelector("[data-armopen]")?.addEventListener("click", () => { this._armDlg = true; this._sig = ""; this._maybeRender(); });
        return;
      }
      root.innerHTML = `${css}<ha-card class="inimcard">${hero}${errBox}${failBox}${keypad}</ha-card>${flowDlg}`;
      this._wire();
      return;
    }
    const evScroll = root.querySelector(".side .events")?.scrollTop || 0;
    // wide screen: the last 7 days under the log, on the right (where there is room); else in the main column
    const weekSide = allEvents.length > 0 && window.innerWidth >= 1100;
    const page = `${css}${head}
      <div class="content ${this._narrow ? "narrow" : ""}" data-page="allarme">
       ${this._suspendBanner(p)}${this._pageTitle(p)}
       <div class="layout">
        <div class="main">
        ${hero}
        ${errBox}
        ${failBox}${flowDlg}
        ${keypad}

        <div class="grid2 az">
          ${areas ? `<div class="card ${this._areasHidden ? "shut" : ""}">
            <h3 class="bfold" data-fold="areas"><ha-icon icon="mdi:shield-home-outline"></ha-icon>${t("Aree")} <span class="n">${(p.partitions || []).length}</span>
              <span class="evfold"><ha-icon icon="${this._areasHidden ? "mdi:chevron-down" : "mdi:chevron-up"}"></ha-icon></span></h3>
            ${this._areasHidden ? "" : `<div class="areas">${areas}</div>`}</div>` : ""}
          ${boxes.join("")}
          ${okline ? `<div class="azcol azok okmain">${okline}</div>` : ""}
        </div>
        ${this._houseBox(p, camIds)}
        ${outputs}
        ${weekSide ? "" : this._weekView(p, panelId)}
        </div>

        ${allEvents.length ? `
          <div class="sidecol dash">${okline ? `<div class="okside">${okline}</div>` : ""}<div class="sidebox ${this._eventsHidden ? "short" : ""}"><div class="card side">
            <h3><ha-icon icon="mdi:format-list-bulleted"></ha-icon><span ${hasLog ? "data-logall" : `data-more="${esc(p.panel.log_events)}"`}>${t("Ultimi eventi")}</span>
              <span class="evfold" style="margin-left:auto" data-fold="events" title="${t(this._eventsHidden ? "Mostra" : "Nascondi")}"><ha-icon icon="${this._eventsHidden ? "mdi:chevron-down" : "mdi:chevron-up"}"></ha-icon></span></h3>
            ${this._eventsHidden ? "" : `<div class="evf">${EVENT_FILTERS.map(([k, label]) =>
              `<button class="evbtn ${this._evFilter === k ? "sel" : ""}" data-evf="${k}">${t(label)}</button>`).join("")}</div>`}
            ${this._eventsHidden ? "" : `<div class="events" style="${this._narrow && this._evMinH ? `box-sizing:border-box;min-height:${this._evMinH}px` : ""}">${events.map((e) => {
              const k = eventKind(e.type);
              return `
              <div class="ev ${k.important ? "imp" : ""}" style="--k:${k.color}"><ha-icon icon="${k.icon}"></ha-icon>
                <span class="t">${esc(fmt(e.timestamp))}</span>
                <span class="w">${esc(e.type)}</span>
                <span class="l">${esc([e.location, e.agent].filter(Boolean).join(" · "))}</span></div>`;
            }).join("") || `<div class="muted">${t("Nessun evento di questo tipo nel registro")}</div>`}
            </div>${hasLog ? `<button class="small" data-logall><ha-icon icon="mdi:format-list-bulleted"></ha-icon>${t("Vedi tutti")}</button>` : ""}`}
          </div></div>${weekSide ? `<div class="wkside">${this._weekView(p, panelId, true)}</div>` : ""}</div>` : ""}
       </div>
      </div>${this._overlay(p)}${this._saver(p)}`;
    if (this._morphOff) root.innerHTML = page; else this._morph(page);
    const evs = root.querySelector(".side .events");
    if (evs) evs.scrollTop = evScroll;
    this._wireOnce(() => { this._fitLog(); this._placeCards(); this._wire(); });
  }

  // wall tablet screensaver: dark, a big clock and the alarm state; a tap brings the panel back
  _saver(p) {
    const ap = this._s(this._alarmId(p));
    if (!this._saving || ap?.state === "triggered") return "";
    const info = STATE[ap?.state] || this._downInfo(p);
    const now = new Date();
    const open = (p.zones || []).filter((z) => this._s(z.state)?.state === "on").length;
    const shift = (now.getMinutes() % 6) * 8 - 20;   // move a little every minute (no burn-in)
    return `
      <div class="saver ${Date.now() - (this._saverAt || 0) < 1500 ? "fade" : ""}" data-saver="1">
        <div class="sv-box" style="transform: translate(${shift}px, ${-shift}px); --c:${info.color}">
          <div class="sv-clock">${now.toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit" })}</div>
          <div class="sv-date">${esc(now.toLocaleDateString(LOCALE(), { weekday: "long", day: "numeric", month: "long" }))}</div>
          <div class="sv-state"><ha-icon icon="${info.icon}"></ha-icon>${esc(this._stateTitle(ap, info))}</div>
          ${open ? `<div class="sv-sub">${open} ${t(open === 1 ? "zona aperta" : "zone aperte")}</div>` : ""}
          <div class="sv-hint">${t("Tocca per tornare al pannello")}</div>
        </div>
      </div>`;
  }

  // alarm sound (Web Audio): a two-tone beep every second while the alarm screen is shown,
  // one for the whole page (see INIM_BEEP)
  _unlockAudio() {
    try {
      if (!INIM_BEEP.ac) INIM_BEEP.ac = new (window.AudioContext || window.webkitAudioContext)();
      if (INIM_BEEP.ac.state === "suspended") INIM_BEEP.ac.resume();
    } catch (e) { /* no audio */ }
  }
  _beep(on) {
    if (on && inimBeepWants(this)) {
      INIM_BEEP.owners.add(this);
      if (!INIM_BEEP.timer) { inimBeepTick(); INIM_BEEP.timer = setInterval(inimBeepTick, 1000); }
    } else {
      INIM_BEEP.owners.delete(this);
    }
  }

  // full screen while the panel is in alarm: the zone that triggered it and a big "Disinserisci"
  _overlay(p) {
    const id = this._alarmId(p);
    const ap = this._s(id);
    if (ap?.state !== "triggered") { this._overlayHidden = false; return ""; }
    if (this._overlayHidden) return "";
    const ev = (this._s(p.panel.log_events)?.attributes.events || [])
      .find((e) => /allarme|sabot|panico|rapina/i.test(e.type || "") && !/^fine|ripristino/i.test(e.type || ""));
    const what = ev ? ev.type : "";
    const keypad = this._pending ? `
        <div class="ov-code">${"●".repeat(this._code.length) || "&nbsp;"}</div>
        <div class="kp-grid">
          ${[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `<button class="key" data-key="${n}">${n}</button>`).join("")}
          <button class="key muted" data-key="cancel">${t("Annulla")}</button>
          <button class="key" data-key="0">0</button>
          <button class="key ok" data-key="ok">OK</button>
        </div>` : `
        <button class="ov-disarm" data-service="alarm_disarm"><ha-icon icon="mdi:shield-off-outline"></ha-icon>${t("Disinserisci")}</button>`;
    return `
      <div class="overlay">
        <div class="ov-ring"><ha-icon icon="mdi:bell-ring"></ha-icon></div>
        <div class="ov-title">${t("ALLARME")}</div>
        ${what ? `<div class="ov-what">${esc(what)}</div>` : ""}
        ${this._ovCams(p, what, ap)}
        ${keypad}
        <button class="ov-hide" data-ovhide="1">${t("Nascondi")}</button>
      </div>`;
  }


  // the alarm screen's cameras: live (big) and the picture taken by the integration when it went off
  _ovCams(p, what, ap) {
    this._loadLastAlarm(p, ap);
    const last = this._lastAlarm;
    const cam = (last?.camera && this._s(last.camera) ? last.camera : null) || this._alarmCamera(p, what);
    if (!cam) return "";
    const at = last?.at ? new Date(last.at).toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "";
    return `<div class="ov-cams">
      <div class="ov-cam"><div class="slot" data-card="live:${esc(cam)}"></div>
        <span class="ov-lab"><b class="live">LIVE</b> ${esc(this._name(cam))}</span></div>
      ${last?.image ? `<div class="ov-shot" data-more="${esc(cam)}"><img src="${esc(last.image)}" alt="">
        <span class="ov-lab">${t("Al momento dell'allarme")}${at ? ` · ${at}` : ""}</span></div>` : ""}
    </div>`;
  }

  // the last alarm (zones, camera, picture) from the integration; the picture comes a few seconds later
  _loadLastAlarm(p, ap) {
    const key = `${p.entry_id}|${ap?.last_changed}`;
    if (this._lastAlarmKey === key && (this._lastAlarm?.image || Date.now() - (this._lastAlarmAt || 0) < 3000)) return;
    if (this._lastAlarmKey === key && Date.now() - Date.parse(ap?.last_changed || 0) > 30000) return;
    if (this._lastAlarmBusy) return;
    if (this._lastAlarmKey !== key) this._lastAlarm = null;
    this._lastAlarmKey = key; this._lastAlarmAt = Date.now(); this._lastAlarmBusy = true;
    this._hass.connection.sendMessagePromise({ type: "inim_alarm/last_alarm", entry_id: p.entry_id })
      .then((r) => { this._lastAlarm = r || null; })
      .catch(() => { /* older integration */ })
      .finally(() => {
        this._lastAlarmBusy = false; this._sig = ""; this._maybeRender();
        if (!this._lastAlarm?.image) setTimeout(() => { this._sig = ""; this._maybeRender(); }, 3500);
      });
  }

  // a live view of a camera (HA's own picture card), kept across redraws
  _liveCard(cam) {
    const box = document.createElement("div");
    box.className = "livebox";
    let inner = null;
    Object.defineProperty(box, "hass", { set: (h) => { if (inner) inner.hass = h; } });
    (window.loadCardHelpers ? window.loadCardHelpers() : Promise.reject(new Error("no helpers"))).then((helpers) => {
      inner = helpers.createCardElement({ type: "picture-entity", entity: cam, camera_view: "live", show_name: false, show_state: false, tap_action: { action: "more-info" } });
      inner.hass = this._hass;
      box.appendChild(inner);
    }).catch(() => { box.innerHTML = this._camImg(cam); });
    return box;
  }

  // a terminal line cut, shorted or tampered (either zone of a double line)
  _tampered(term) {
    const a = this._s(term.resistance)?.attributes || {};
    return [a.stato, a.stato_zona_2].some((st) => TAMPER_STATES.includes(st));
  }

  // the name of the open tab, on top of the page (on a phone the tab bar has only icons)
  // connection suspended by the user (e.g. while Prime/STUDIO programs the panel): a red bar on every tab
  _suspendBanner(p) {
    const id = p.panel?.link_suspend;
    const st = id && this._s(id);
    if (st?.state !== "on") return "";
    const until = st.attributes?.fino_alle ? new Date(st.attributes.fino_alle) : null;
    const when = until ? ` ${t("fino alle")} ${until.toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit" })}` : "";
    return `<div class="suspbar"><ha-icon icon="mdi:lan-disconnect"></ha-icon>
      <span><b>${t("Collegamento con la centrale sospeso")}${esc(when)}</b><br><small>${t("I valori mostrati sono gli ultimi letti e i comandi non vengono inviati.")}</small></span>
      ${this._hass.user?.is_admin ? `<button class="suspbtn" data-suspend="off">${t("Riprendi")}</button>` : ""}</div>`;
  }

  // settings: the red button that suspends the connection
  _suspendCard(p) {
    const id = p.panel?.link_suspend;
    if (!id || !this._s(id)) return "";
    const on = this._s(id).state === "on";
    const durId = p.panel?.link_suspend_duration;
    const durSt = this._s(durId);
    const choices = durSt?.attributes?.options || [];
    return `<div class="card ncard">
      <h3><ha-icon icon="mdi:lan-disconnect"></ha-icon><span>${t("Collegamento con la centrale")}</span></h3>
      <div class="nrow"><ha-icon icon="${on ? "mdi:lan-disconnect" : "mdi:pause-circle-outline"}"></ha-icon>
        <span><b>${t("Sospendi collegamento")}</b><br>
          <small>${t("Prima di programmare o aggiornare la centrale, sospendi il collegamento: l'integrazione smette di leggere e di comandare la centrale e riprende da sola dopo il tempo scelto.")}</small></span>
        ${on || !choices.length ? "" : `<select class="startsel" data-suspend-duration>${choices.map((o) => `<option value="${esc(o)}" ${o === durSt.state ? "selected" : ""}>${esc(t(o))}</option>`).join("")}</select>`}
        <button class="suspbtn ${on ? "" : "red"}" data-suspend="${on ? "off" : "on"}">${t(on ? "Riprendi" : "Sospendi")}</button></div>
    </div>`;
  }

  _pageTitle(p) {
    const tab = this._tabs(p, true).find((x) => x.id === this._tab);
    // floor plan: the view buttons and the pencil at the right of the title (phone only)
    const extra = tab?.id === "piantina" && this._planCtrl ? `<span class="tctrl">${this._planCtrl}</span>` : "";
    return tab ? `<div class="ptitle"><ha-icon icon="${tab.icon}"></ha-icon>${esc(t(tab.label))}${extra}</div>` : "";
  }

  _tabs(p, all = false) {
    const on = (id) => this._s(id)?.state === "on";
    const num = (id) => parseFloat(this._s(id)?.state);
    // badges: what needs a look (memories, bypassed zones, tampered terminals, weak radio devices)
    const zoneBadge = (p.zones || []).filter((z) => on(z.alarm_memory) || on(z.bypass)).length;
    // only tampering counts: an open zone (allarme/aperto) is normal
    const termBadge = (p.terminals || []).filter((t) => this._tampered(t)).length;
    const radioBadge = (p.radio || []).filter((r) => num(r.field) <= 2 || num(r.battery) <= 20).length;
    const tabs = [{ id: "allarme", label: "Dashboard", icon: "mdi:view-dashboard-outline" }];
    const walk = this._card || this._popup ? null : this._walkLoad(p);
    if (walk) {
      const ws = this._walkState(p, walk);
      tabs.push({ id: "zone", label: "Zone", icon: "mdi:walk", badge: `${ws.hit.length}/${ws.tested.length}`, badgeCls: "walk" });
    } else if ((p.zones || []).length) tabs.push({ id: "zone", label: "Zone", icon: "mdi:motion-sensor", badge: zoneBadge, badgeCls: "orange" });
    if ((p.zones || []).length) tabs.push({ id: "piantina", label: "Piantina", icon: "mdi:floor-plan" });
    if ((p.outputs || []).length || (p.shutters || []).length) tabs.push({ id: "uscite", label: "Uscite", icon: "mdi:toggle-switch-outline" });
    if ((p.thermostats || []).length) tabs.push({ id: "clima", label: "Termostati", icon: "mdi:thermometer" });
    if ((p.timers || []).length) tabs.push({ id: "timer", label: "Timer", icon: "mdi:timer-outline" });
    // the panel's whole event log, read page by page while scrolling
    if (p.panel?.log_events && this._s(p.panel.log_events)) tabs.push({ id: "registro", label: "Registro eventi", icon: "mdi:format-list-bulleted" });
    if (this._allCameras().length) tabs.push({ id: "camere", label: "Telecamere", icon: "mdi:cctv" });
    if ((p.radio || []).length) tabs.push({ id: "radio", label: "Radio", icon: "mdi:access-point", badge: radioBadge, badgeCls: "orange" });
    // the panel itself (native): tampers, jumper, programming, faults, battery, power supply
    const flags = Object.values(p.system?.flags || {});
    if (flags.length) {
      const sysBadge = [...flags, ...(p.faults || [])].filter(on).length;
      tabs.push({ id: "centrale", label: "Centrale", icon: "mdi:server", badge: sysBadge });
    }
    // bus peripherals (native): read on demand from the panel
    if (flags.length) {
      const perBad = this._per?.entry === p.entry_id ? (this._per.items || []).filter((x) => x.fault).length : 0;
      tabs.push({ id: "periferiche", label: "Periferiche", icon: "mdi:lan", badge: perBad });
    }
    if ((p.terminals || []).length) tabs.push({ id: "terminali", label: "Terminali", icon: "mdi:sine-wave", badge: termBadge });
    // the panel's icons (native), to redraw them: admins only
    if (flags.length && this._hass.user?.is_admin) tabs.push({ id: "icone", label: "Icone", icon: "mdi:image-edit-outline" });
    // settings: everyone (the sound of this device); notifications and tabs only for admins
    tabs.push({ id: "notifiche", label: "Impostazioni", icon: "mdi:cog-outline" });
    if (all) return tabs;
    // the tabs an admin hid for this user (the settings stay; admins keep the Dashboard)
    const hidden = new Set((p.hidden_tabs || {})[this._hass.user?.id] || []);
    // who doesn't have the Dashboard, where the last events are, doesn't get the whole log either
    if (hidden.has("allarme") && !this._hass.user?.is_admin) hidden.add("registro");
    return tabs.filter((tab) => !hidden.has(tab.id) || tab.id === "notifiche"
      || (tab.id === "allarme" && this._hass.user?.is_admin));
  }

  // Downloads a file inside the page (session auth) and saves it from a blob:
  // no second request by the browser's download manager, which on Android
  // Chrome fails behind remote access and saves an empty file named after the URL.
  async _downloadFile(path, fallbackName) {
    const resp = await this._hass.fetchWithAuth(path);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const blob = await resp.blob();
    const cd = resp.headers.get("Content-Disposition") || "";
    const name = (cd.match(/filename="?([^";]+)"?/i) || [])[1] || fallbackName;
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = name; a.rel = "noopener";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }

  _zonesTab(p) {
    const zones = p.zones || [];
    const on = (id) => this._s(id)?.state === "on";
    const w = this._walkLoad(p);
    let main;
    if (w) main = this._walkView(p, w);
    else {
      const groups = {
        all: [t("Tutte"), zones],
        open: [t("Aperte"), zones.filter((z) => on(z.state))],
        bypass: [t("Escluse"), zones.filter((z) => on(z.bypass))],
        memory: [t("Memorie"), zones.filter((z) => on(z.alarm_memory))],
        recent: [t("Recenti"), zones.slice().sort((a, b) =>
          (this._zoneChangedAt(b.state) || 0) - (this._zoneChangedAt(a.state) || 0)).slice(0, 12)],
      };
      const list = (groups[this._zoneFilter] || groups.all)[1];
      const prog = this._loadProgramming(p);
      const aName = (pid) => (p.partitions || []).find((a) => a.partition_id === Number(pid))?.name || `${t("Area")} ${pid}`;
      const zoneInfo = (z) => {
        const x = prog?.zones?.[z.zone_id];
        if (!x) return "";
        return this._infoBtn(`zone:${z.zone_id}`, this._zoneName(z), [
          [t("Tipo"), t(x.type)],
          ...((z.areas || []).length ? [[t("Aree"), z.areas.map(aName).join(", ")]] : []),
          ...(x.options ? [[t("Opzioni"), x.options.length ? x.options.map((o) => t(o)).join(", ") : t("nessuna")]]
            : [[t("Autoescludibile"), t(x.autoexclude ? "sì" : "no")]]),
          [t("Cicli allarme"), String(x.cycles)],
          // a double zone has no detector parameters of its own (STUDIO shows "-")
          ...(z.double_of != null ? [] : x.inertial ? [
            [t("Tipo rivelatore"), t("Inerziale")],
            [t("Tempo inerziale"), `${x.time} s`],
            [t("Impulsi inerziale"), String(x.pulses)],
            [t("Sensibilità inerziale"), String(x.sensitivity_ms / 15)],
          ] : [
            ...(x.detector && x.detector !== "Generica" ? [[t("Tipo rivelatore"), t(x.detector)]] : []),
            [t("Durata/Sensibilità"), `${x.sensitivity_ms} ms`],
            [t("Tempo"), `${x.time} s`],
            [t("Impulsi"), String(x.pulses)],
          ]),
          ...(x.thresholds ? [[t("Bilanciamento"), t(x.balance)], [t("Soglie"), `${x.thresholds.map((v) => String(v).replace(".", ",")).join(" / ")} kΩ`]] : []),
        ]);
      };
      const rows = list.map((z) => {
        const open = on(z.state), byp = on(z.bypass), mem = on(z.alarm_memory);
        const cls = byp ? "grey" : open ? "red" : "ok";
        return `
          <div class="zrow ${cls}" data-more="${esc(z.state)}">
            <ha-icon icon="${byp ? "mdi:minus-circle-outline" : zoneIcon(this._zoneName(z), open)}"></ha-icon>
            <div class="zmain">
              <div class="zname zhas"><span>${esc(this._zoneName(z))}</span>${zoneInfo(z)}</div>
              <div class="zsub">${t(byp ? "Esclusa" : open ? "Aperta" : "Chiusa")}${this._changed(z.state)}${mem ? ` · <b class="memo">${t("memoria")}</b>` : ""}</div>
            </div>
            ${!z.bypass ? "" : this._busy.has(z.bypass)
              ? `<button class="pill busy" disabled><span class="spin"></span>${t("Invio…")}</button>`
              : this._toggleAsk === z.bypass && Date.now() < this._toggleAskUntil
              ? `<button class="pill confirm" data-toggle="${esc(z.bypass)}" data-what="${t(byp ? "includi" : "escludi")} ${esc(this._zoneName(z))}" data-confirm="1" data-label="${t(byp ? "Includi" : "Escludi")}">${t("Conferma")}</button>`
              : `<button class="pill ${byp ? "on" : ""}" data-toggle="${esc(z.bypass)}" data-what="${t(byp ? "includi" : "escludi")} ${esc(this._zoneName(z))}" data-confirm="1">${t(byp ? "Includi" : "Escludi")}</button>`}
          </div>`;
      }).join("");
      main = `
        <div class="filters zfilters">${Object.entries(groups).map(([k, [label, items]]) => `
          <button class="filter ${k === this._zoneFilter ? "sel" : ""}" data-filter="${k}">${label} <span>${items.length}</span></button>`).join("")}
          <button class="zw-start" data-walk="start"><ha-icon icon="mdi:walk"></ha-icon>${t("Walk test")}</button></div>
        ${this._walkDone ? this._walkSummary() : ""}
        <div class="zlist">${rows || `<div class="card muted">${t("Nessuna zona")}</div>`}</div>`;
    }
    return `<div class="zgrid"><div class="zcol">${main}</div>${this._zhColumn(p, w)}</div>`;
  }

  // the history column: openings and closings, the latest on top (during a walk test, only the
  // ones since it started)
  _zhColumn(p, w) {
    const byId = Object.fromEntries((p.zones || []).map((z) => [z.state, z]));
    const hm = (ms) => new Date(ms).toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const dayKey = (ms) => new Date(ms).toDateString();
    const today = dayKey(Date.now()), yesterday = dayKey(Date.now() - 86400000);
    const dayName = (ms) => dayKey(ms) === today ? t("Oggi") : dayKey(ms) === yesterday ? t("Ieri")
      : new Date(ms).toLocaleDateString(LOCALE(), { weekday: "long", day: "2-digit", month: "2-digit" });
    const areaName = Object.fromEntries((p.partitions || []).map((a) => [a.partition_id, a.name || `${t("Area")} ${a.partition_id}`]));
    // the zone's areas in brackets, each with its colour
    const areas = (z) => (z.areas || []).filter((a) => areaName[a]).map((a) =>
      `<span class="zw-a" style="--ac:${this._areaColor(a)}">[${esc(areaName[a])}]</span>`).join("");
    // detectors (volumetric, curtain, outdoor: the kind the plan uses for the fans) show only
    // their detections, as "Movimento": their closing a few seconds later says nothing
    this._loadPlans(p);
    const kinds = Object.assign({}, ...(this._plans || []).map((pl) => pl.walls?.kinds || {}));
    const motion = {};
    for (const z of p.zones || []) motion[z.state] = this._fanKind(z, kinds) !== "none";
    let body;
    if (!this._zh) body = `<div class="muted">${t("Caricamento…")}</div>`;
    else {
      const ev = this._zh.filter(([ts, id, o]) => byId[id] && (!w || ts >= w.start) && (o || !motion[id])).slice(-200).reverse();
      let last = "";
      body = ev.map(([ts, id, o]) => {
        const z = byId[id], name = this._zoneName(z), d = dayKey(ts);
        const head = !w && d !== last ? `<div class="zw-day">${esc(dayName(ts))}</div>` : "";
        last = d;
        return `${head}<div class="zw-row ${o ? "on" : ""}" data-more="${esc(id)}">
          <span class="zw-ic"><ha-icon icon="${zoneIcon(name, Boolean(o))}"></ha-icon></span>
          <span class="zw-tx"><span class="zw-z">${esc(name)}</span><span class="zw-s"><b>${t(motion[id] ? "Movimento" : o ? "Aperta" : "Chiusa")}</b>${areas(z)}</span></span>
          <span class="zw-t">${hm(ts)}</span></div>`;
      }).join("") || `<div class="muted">${t(w ? "Apri le zone una alla volta" : "Nessun movimento nelle ultime 24 ore")}</div>`;
    }
    return `<div class="card zw-hist"><div class="zw-hh"><ha-icon icon="mdi:history"></ha-icon>${t("Cronologia")}<span>${t(w ? "dal via del test" : "ultime 24 ore")}</span></div>${body}</div>`;
  }

  // Walk test: walking round the house, each zone that opens is noted in order; the ones not seen
  // yet are listed below. Only reads the zones (nothing is sent to the panel). The openings come
  // from the history column, so a page reload loses nothing
  _walkKey(p) { return `inim-walk-${p.entry_id}`; }

  _walkLoad(p) {
    if (this._walkEntry === p.entry_id) return this._walk;
    this._walkEntry = p.entry_id;
    try { this._walk = JSON.parse(localStorage.getItem(this._walkKey(p)) || "null"); } catch (e) { this._walk = null; }
    if (this._walk && !Number.isFinite(this._walk.start)) this._walk = null;
    return this._walk;
  }

  _walkSave(p) {
    try {
      if (this._walk) localStorage.setItem(this._walkKey(p), JSON.stringify({ start: this._walk.start }));
      else localStorage.removeItem(this._walkKey(p));
    } catch (e) { /* no storage */ }
  }

  // the zones in the test, the ones that opened (in order, with how many times) and the rest
  _walkState(p, w) {
    const on = (id) => this._s(id)?.state === "on";
    const zones = (p.zones || []).filter((z) => z.state), byp = zones.filter((z) => on(z.bypass));
    const tested = zones.filter((z) => !on(z.bypass)), hits = {};
    for (const [ts, id, o] of this._zh || []) {
      if (!o || ts < w.start) continue;
      (hits[id] ||= { first: ts, n: 0 }).n += 1;
    }
    const hit = tested.filter((z) => hits[z.state]).sort((a, b) => hits[a.state].first - hits[b.state].first);
    return { tested, byp, hits, hit, miss: tested.filter((z) => !hits[z.state]) };
  }

  _walkStart(p) {
    this._walk = { start: Date.now() };
    this._walkEntry = p.entry_id; this._walkDone = null;
    this._walkSave(p);
  }

  _walkStop(p) {
    const w = this._walk, s = this._walkState(p, w), end = Date.now();
    const hm = (ms) => new Date(ms).toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit" });
    const hms = (ms) => new Date(ms).toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const byId = Object.fromEntries((p.zones || []).map((z) => [z.state, z]));
    const ev = (this._zh || []).filter(([ts, id]) => byId[id] && ts >= w.start);
    const text = [
      `${t("Walk test")} ${new Date(w.start).toLocaleDateString(LOCALE(), { day: "2-digit", month: "2-digit" })} ${hm(w.start)}–${hm(end)}`,
      `${t("Provate")} ${s.hit.length} ${t("su")} ${s.tested.length}`,
      ...s.hit.map((z, i) => `${i + 1}. ${hms(s.hits[z.state].first)} ${this._zoneName(z)}${s.hits[z.state].n > 1 ? ` (×${s.hits[z.state].n})` : ""}`),
      ...(s.miss.length ? ["", `${t("Mancanti")} (${s.miss.length}): ${s.miss.map((z) => this._zoneName(z)).join(", ")}`] : []),
      ...(s.byp.length ? ["", `${t("Escluse")} (${s.byp.length}): ${s.byp.map((z) => this._zoneName(z)).join(", ")}`] : []),
      ...(ev.length ? ["", `${t("Cronologia")}:`, ...ev.map(([ts, id, o]) => `${hms(ts)} ${this._zoneName(byId[id])} ${t(o ? "aperta" : "chiusa")}`)] : []),
    ].join("\n");
    this._walkDone = { start: w.start, end, hit: s.hit.length, of: s.tested.length, miss: s.miss.map((z) => this._zoneName(z)), text,
      ok: s.hit.map((z) => [this._zoneName(z), s.hits[z.state].first, s.hits[z.state].n]) };
    this._walk = null; this._walkSave(p);
  }

  // after "Termina": a compact summary (it goes when the tab is left)
  _walkSummary() {
    const d = this._walkDone, hm = (ms) => new Date(ms).toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit" });
    const hms = (ms) => new Date(ms).toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    return `<div class="card zw-done"><div class="zw-dhead"><ha-icon icon="mdi:walk"></ha-icon>
      <div class="zmain"><div class="zname">${t("Walk test")} ${hm(d.start)}–${hm(d.end)} · ${t("Provate")} ${d.hit} ${t("su")} ${d.of}</div>
      <div class="zsub">${d.miss.length ? `${t("Mancanti")}: ${d.miss.length}` : t("Tutte le zone sono state provate")}</div></div>
      <button class="pill" data-walk="copy">${t("Copia")}</button><button class="pill" data-walk="close">${t("Chiudi")}</button></div>
      ${(d.ok || []).length ? `<div class="zw-dl">${t("Provate")}</div><div class="zw-dmiss ok">${d.ok.map(([n, ts, k], i) =>
        `<span><b>${i + 1}</b>${esc(n)} <i>${hms(ts)}${k > 1 ? ` ×${k}` : ""}</i></span>`).join("")}</div>` : ""}
      ${d.miss.length ? `<div class="zw-dl">${t("Mancanti")}</div><div class="zw-dmiss">${d.miss.map((n) => `<span>${esc(n)}</span>`).join("")}</div>` : ""}</div>`;
  }

  _walkView(p, w) {
    const on = (id) => this._s(id)?.state === "on", s = this._walkState(p, w);
    const hm = (ms) => new Date(ms).toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const row = (z, cls, icon, label, sub) => `<div class="zrow ${cls}" data-more="${esc(z.state)}"><ha-icon icon="${icon}"></ha-icon>
      <div class="zmain"><div class="zname">${label}${esc(this._zoneName(z))}</div><div class="zsub">${sub}</div></div></div>`;
    const pos = (z) => esc(this._s(z.state)?.attributes?.posizione || "");
    const hits = s.hit.map((z, i) => {
      const h = s.hits[z.state];
      return row(z, on(z.state) ? "red" : "ok", on(z.state) ? zoneIcon(this._zoneName(z), true) : "mdi:check-circle",
        `<b class="zw-n">${i + 1}</b>`, `${hm(h.first)}${h.n > 1 ? ` · ×${h.n}` : ""}${pos(z) ? ` · ${pos(z)}` : ""}`);
    }).reverse().join("");
    return `
      <div class="filters zfilters zw-bar"><span class="zw-title"><ha-icon icon="mdi:walk"></ha-icon>${t("Walk test")} · <b>${s.hit.length}</b> ${t("su")} ${s.tested.length}</span>
        <button class="zw-start on" data-walk="stop">${t("Termina")}</button></div>
      ${!this._zh ? `<div class="card muted">${t("Caricamento…")}</div>` : ""}
      ${hits ? `<h3 class="zw-h">${t("Scattate")} <span>${s.hit.length}</span></h3><div class="zlist">${hits}</div>` : ""}
      ${s.miss.length ? `<h3 class="zw-h">${t("Mancanti")} <span>${s.miss.length}</span></h3><div class="zlist">${s.miss.map((z) => row(z, "wmiss", zoneIcon(this._zoneName(z), on(z.state)), "", on(z.state) ? t("Aperta") : pos(z))).join("")}</div>` : `<div class="card muted">${t("Tutte le zone sono state provate")}</div>`}
      ${s.byp.length ? `<h3 class="zw-h">${t("Escluse")} <span>${s.byp.length}</span></h3><div class="zlist">${s.byp.map((z) => row(z, "grey", "mdi:minus-circle-outline", "", pos(z))).join("")}</div>` : ""}`;
  }

  // the star (top left, everywhere) that puts an item on the "Allarme" tab
  // favourites are shared by everyone: only admins choose them
  _star(p, id) {
    if (!this._hass.user?.is_admin) return "";
    const on = (p.favorites || []).includes(id);
    return `<span class="star ${on ? "on" : ""}" data-fav="${esc(id)}" title="${t("Mostra nella Dashboard")}"><ha-icon icon="${on ? "mdi:star" : "mdi:star-outline"}"></ha-icon></span>`;
  }

  _outputsTab(p, edit) {
    const fav = new Set(p.favorites || []);
    const star = (id) => edit ? this._star(p, id) : "";
    // Uscite tab: by name; Allarme tab: in the order the user set
    const favIdx = (id) => (p.favorites || []).indexOf(id);
    const byFav = (a, b) => favIdx(a.entity) - favIdx(b.entity);
    const mv = (id, vert) => !edit && this._reorder ? `<span class="mv">
      <span class="mvb" data-move="${esc(id)}" data-dir="-1"><ha-icon icon="mdi:chevron-${vert ? "up" : "left"}"></ha-icon></span>
      <span class="mvb" data-move="${esc(id)}" data-dir="1"><ha-icon icon="mdi:chevron-${vert ? "down" : "right"}"></ha-icon></span></span>` : "";
    // Dashboard: the starred ones (in their order), then any other one that is on right now
    const isOnId = (id) => this._s(id)?.state === "on";
    // Dashboard filter (remembered): starred, the ones on right now, or both
    const of = this._outFilter;
    const outs = edit
      ? [...(p.outputs || [])].sort((a, b) => (a.name || "").localeCompare(b.name || "", "it"))
      : [...(of === "on" ? [] : (p.outputs || []).filter((o) => fav.has(o.entity)).sort(byFav)),
         ...(of === "fav" ? [] : (p.outputs || []).filter((o) => (of === "on" || !fav.has(o.entity)) && isOnId(o.entity))
           .sort((a, b) => (a.name || "").localeCompare(b.name || "", "it")))];
    const hold = new Set(p.hold || []);
    const prog = edit ? this._loadProgramming(p) : null;
    const outInfo = (o) => {
      const x = prog?.outputs?.[o.output_id];
      if (!x) return "";
      return this._infoBtn(`out:${o.output_id}`, o.name || this._name(o.entity), [
        [t("Tempo monostabile"), x.time == null ? "—" : `${String(Math.round(x.time * 10) / 10).replace(".", ",")} s`],
        ...(x.monostable == null ? [] : [[t("Monostabile"), t(x.monostable ? "sì" : "no")], [t("Normalmente chiusa"), t(x.normally_closed ? "sì" : "no")],
          ...(x.flashing == null ? [] : [[t("Lampeggiante"), t(x.flashing ? "sì" : "no")]]),
          ...(x.options?.length ? [[t("Altre opzioni"), x.options.map((o) => t(o)).join(", ")]] : [])]),
        ...((prog?.output_events?.[o.output_id] || []).map((e, i) =>
          [i ? "" : t("Attivata da"), e.when === "ripristino" ? `${e.event} (${t("al ripristino")})` : e.event])),
      ]);
    };
    const tiles = outs.map((o) => {
      const st = this._s(o.entity);
      const isOn = st?.state === "on";
      const h = hold.has(o.entity);
      return `
        <button class="otile ${edit ? "" : "mini"} ${isOn ? "on" : ""} ${h && !edit ? "hold" : ""} ${this._busy.has(o.entity) ? "busy" : ""}" ${edit || !h ? "data-toggle" : "data-holdtoggle"}="${esc(o.entity)}" data-what="${t(isOn ? "spegni" : "accendi")} ${esc(o.name || "")}" ${st && st.state !== "unavailable" && !this._busy.has(o.entity) ? "" : "disabled"}>
          ${star(o.entity)}${mv(o.entity)}${outInfo(o)}${edit && this._hass.user?.is_admin ? `<span class="holdset ${h ? "on" : ""}" data-holdset="${esc(o.entity)}" title="${t("Pressione lunga")}"><ha-icon icon="mdi:gesture-tap-hold"></ha-icon></span>` : ""}<ha-icon class="oic" icon="${(st?.attributes.icon !== "mdi:electric-switch" && st?.attributes.icon) || outputIcon(o.name || this._name(o.entity), o.entity, isOn)}"></ha-icon>
          <span class="oname">${esc(o.name || this._name(o.entity))}</span>
          ${h && !edit ? `<ha-icon class="hicon" icon="mdi:gesture-tap-hold" title="${t("Tieni premuto")}"></ha-icon>` : ""}
          ${edit || this._busy.has(o.entity) || !st || st.state === "unavailable"
            ? `<span class="ostate">${this._busy.has(o.entity) ? `<span class="spin"></span>${t("Invio…")}` : t(!st || st.state === "unavailable" ? "Non disponibile" : isOn ? "Acceso" : "Spento")}</span>` : ""}
        </button>`;
    }).join("");
    const shutters = (p.shutters || []).filter((c) => edit || fav.has(c.entity)).sort(edit ? () => 0 : byFav).map((c) => {
      const st = this._s(c.entity);
      // no feedback from the module: HA simulates the travel after each command,
      // so position and movement are an estimate (unknown until the first command)
      const pos = st?.attributes.current_position;
      const known = typeof pos === "number";
      const dir = st?.state === "opening" ? 1 : st?.state === "closing" ? -1 : 0;
      const sub = st?.state === "unavailable" ? t("Non disponibile")
        : dir ? `${t(dir > 0 ? "In apertura…" : "In chiusura…")}${known ? ` ${pos}%` : ""}`
        : !known ? "" : pos <= 0 ? t("Chiusa") : pos >= 100 ? t("Aperta") : `${t("Aperta")} ${pos}%`;
      return `
        <div class="srow ${dir ? "moving" : ""}">
          ${star(c.entity)}${mv(c.entity, true)}
          <span class="shp ${dir ? "cmv" : known && pos > 0 ? "open" : ""}" data-cover="${esc(c.entity)}"><ha-icon icon="${coverIcon(pos, dir)}"></ha-icon></span>
          <div class="zmain" data-more="${esc(c.entity)}">
            <div class="zname">${esc(c.name || this._name(c.entity))}</div>
            ${sub ? `<div class="zsub">${sub}</div>` : ""}
          </div>
          <div class="sbtns" ${st?.state === "unavailable" ? "inert" : ""}>
            <button class="${dir > 0 ? "on" : ""}" data-cover="open_cover" data-id="${esc(c.entity)}" title="${t("Su")}"><ha-icon icon="mdi:chevron-up"></ha-icon></button>
            ${(st?.attributes.supported_features || 0) & 8 ? `<button data-cover="stop_cover" data-id="${esc(c.entity)}" title="${t("Stop")}"><ha-icon icon="mdi:stop"></ha-icon></button>` : ""}
            <button class="${dir < 0 ? "on" : ""}" data-cover="close_cover" data-id="${esc(c.entity)}" title="${t("Giù")}"><ha-icon icon="mdi:chevron-down"></ha-icon></button>
          </div>
        </div>`;
    }).join("");
    const thermo = edit ? "" : this._thermoTiles(p, false, mv);
    const timers = edit ? "" : this._timerRows(p, false, mv);
    const enabledCams = new Set(this._cameras(p));
    const cams = edit || this._camsBeside ? "" : (p.favorites || []).filter((id) => id.startsWith("camera.") && enabledCams.has(id))
      .map((id) => this._camTile(p, id, false, mv)).join("");
    // radio detectors and terminals starred in their tabs, in the order of the favourites
    const cardFavs = (prefix, ok) => edit ? "" : (p.favorites || []).filter((k) => k.startsWith(prefix) && ok(k.slice(prefix.length)))
      .map((k) => `<div class="slot fs" data-card="${esc(k)}">${mv(k)}</div>`).join("");
    const radios = cardFavs("radio:", (f) => (p.radio || []).some((r) => String(r.field) === f));
    const terms = cardFavs("term:", (id) => (p.terminals || []).some((x) => x.resistance === id));
    // peripherals starred in their tab (read from the panel when the Dashboard shows them)
    // scenarios starred on the Centrale page: one button each (tap twice to confirm)
    const scenTiles = edit ? "" : (p.favorites || []).filter((k) => k.startsWith("scen:") && p.panel.scenario_buttons?.[k.slice(5)])
      .map((k) => {
        const id = p.panel.scenario_buttons[k.slice(5)];
        return `<button class="otile mini" data-icon="mdi:palette-outline" data-press="${esc(id)}">${mv(k)}<ha-icon class="oic" icon="mdi:palette-outline"></ha-icon><span class="oname">${esc(this._name(id))}</span></button>`;
      }).join("");
    const perFavs = edit ? [] : (p.favorites || []).filter((k) => k.startsWith("per:"));
    if (perFavs.length) this._loadPeripherals(p);
    const periphs = perFavs.map((k) => {
      const x = (this._per?.entry === p.entry_id ? this._per.items || [] : []).find((it) => `per:${it.kind}:${it.index}` === k);
      return x ? this._periphCard(x, "", mv(k)) : "";
    }).join("");
    // the Centrale sections starred there (state, battery, power supply), each with its own title
    const SYS = { stato: "Centrale", batteria: "Batteria", alimentatore: "Alimentatore" };
    const sysParts = edit ? [] : (p.favorites || []).filter((k) => k.startsWith("sys:") && SYS[k.slice(4)])
      .map((k) => [k, this._systemTab(p, k.slice(4))]).filter(([, h]) => h);
    const graph = !edit && fav.has(THERMO_GRAPH) && (p.thermostats || []).length
      ? `<h2>${t("Temperature, ultime 24 ore")}</h2><div class="slot" data-card="${THERMO_GRAPH}"></div>` : "";
    const outFilter = edit || !(p.outputs || []).length ? "" : `<div class="evf outf">${[["fav", "Preferite"], ["on", "Accese"], ["both", "Entrambe"]]
      .map(([k, label]) => `<button class="evbtn ${of === k ? "sel" : ""}" data-outf="${k}">${t(label)}</button>`).join("")}</div>`;
    if (!tiles && !outFilter && !shutters && !thermo && !timers && !graph && !cams && !radios && !terms && !periphs && !sysParts.length && !scenTiles) return "";
    // "Riordina" next to each section title (one mode for all of them)
    // only the icon; the words stay in the tooltip
    const reorderBtn = edit || !this._hass.user?.is_admin ? "" : `<button class="small rbtn ${this._reorder ? "sel" : ""}" data-reorder
      title="${t(this._reorder ? "Fatto" : "Riordina")}" aria-label="${t(this._reorder ? "Fatto" : "Riordina")}">
      <ha-icon icon="${this._reorder ? "mdi:check" : "mdi:swap-horizontal"}"></ha-icon></button>`;
    const head = (title) => `<h2 class="rhead"><span>${t(title)}</span>${reorderBtn}</h2>`;
    return `
      ${edit && this._hass.user?.is_admin ? `<div class="hint two"><ha-icon icon="mdi:star"></ha-icon><span>${t("Stella: anche nella <b>Dashboard</b>")}</span>
        <ha-icon class="hhand" icon="mdi:gesture-tap-hold"></ha-icon><span>${t("Manina: si comanda tenendo premuto")}</span></div>` : ""}
      ${tiles || outFilter ? `${head("Uscite").replace("</span>", `</span>${outFilter}`)}${tiles
        ? `<div class="ogrid ${edit ? "" : "mini"}">${tiles}</div>`
        : `<div class="muted outnone">${t(of === "on" ? "Nessuna uscita accesa" : "Nessuna uscita tra i preferiti")}</div>`}` : ""}
      ${scenTiles ? `${head("Scenari")}<div class="ogrid mini">${scenTiles}</div>` : ""}
      ${shutters ? `${head("Tapparelle")}<div class="slist">${shutters}</div>` : ""}
      ${thermo ? `${head("Termostati")}<div class="tgrid">${thermo}</div>` : ""}
      ${timers ? `${head("Timer")}<div class="tmgrid">${timers}</div>` : ""}
      ${radios ? `${head("Radio")}<div class="cgrid radio">${radios}</div>` : ""}
      ${terms ? `${head("Terminali")}<div class="cgrid terminali">${terms}</div>` : ""}
      ${periphs ? `${head("Periferiche")}<div class="pgrid">${periphs}</div>` : ""}
      ${sysParts.map(([k, h]) => `<h2 class="rhead"><span>${t(SYS[k.slice(4)])}</span>${this._reorder ? mv(k) : ""}${reorderBtn}</h2>${h}`).join("")}
      ${cams ? `${head("Telecamere")}<div class="camgrid">${cams}</div>` : ""}
      ${graph}`;
  }

  // Timer tab: every timer, active now or not, with its enable switch (the
  // keypad's user menu); the star puts it on the Dashboard too
  _timersTab(p) {
    const rows = this._timerRows(p, true);
    return `
      ${this._hass.user?.is_admin ? `<div class="hint"><ha-icon icon="mdi:star"></ha-icon><span>${t("Stella: anche nella <b>Dashboard</b>")}</span></div>` : ""}
      <div class="tmgrid">${rows}</div>`;
  }

  // one card per timer: name, state, enable switch and the week (a 0-24 h bar
  // per day with the slots), or sunset/sunrise for the astronomical ones.
  // Admins tap the card to change the times.
  _timerRows(p, edit, mv = () => "") {
    const fav = new Set(p.favorites || []);
    const idx = (id) => (p.favorites || []).indexOf(id);
    const shown = (p.timers || []).filter((x) => edit || fav.has(x.active))
      // Timer tab: the panel's order (TIMER 1, 2, …); Dashboard: the order the user set
      .sort((a, b) => (edit ? a.timer_id - b.timer_id : idx(a.active) - idx(b.active)));
    const admin = !!this._hass.user?.is_admin;
    return shown.map((x) => {
      const act = this._s(x.active), en = this._s(x.enabled);
      const isAct = act?.state === "on", isEn = en?.state === "on";
      const na = !en || en.state === "unavailable";
      const busy = this._busy.has(x.enabled);
      const a = act?.attributes || {};
      const editable = admin && !!x.enabled?.startsWith("switch.") && (Array.isArray(a.schedule) || a.sunset_offset !== undefined);
      return `
        <div class="tmcard ${isAct && isEn ? "tm-act" : ""} ${isEn ? "" : "tm-off"} ${editable ? "tm-edit" : ""}" ${editable ? `data-timeredit="${esc(x.active)}" data-timerno="${x.number ?? x.timer_id + 1}"` : ""}>
          <div class="tmhead">
            ${edit ? this._star(p, x.active) : mv(x.active)}
            <div class="tmname">
              <div class="zname">${esc(x.name || this._name(x.active))}</div>
              ${isAct && isEn ? `<span class="tmbadge"><i></i>${t("Attivo ora")}</span>`
                : `<div class="zsub">${t(!act || act.state === "unavailable" ? "Non disponibile" : !isEn ? "Disabilitato" : "Non attivo")}</div>`}
            </div>
            ${x.enabled ? `<button class="tmsw ${isEn ? "on" : ""}" ${na || busy || !x.enabled.startsWith("switch.") ? "disabled" : ""} data-toggle="${esc(x.enabled)}"
              data-what="${t(isEn ? "disabilita" : "abilita")} ${esc(x.name || "")}" title="${t(isEn ? "Abilitato" : "Disabilitato")}">
              ${busy ? `<span class="spin"></span>` : `<span class="knob"></span>`}</button>` : ""}
          </div>
          ${this._timerWeek(a)}
          ${this._timerExceptions(a)}
        </div>`;
    }).join("");
  }

  // the exceptions (date ranges with their own times), at most 3 shown
  _timerExceptions(a) {
    const ex = Array.isArray(a.exceptions) ? a.exceptions : [];
    if (!ex.length) return "";
    const row = (e) => `<div class="tmex"><ha-icon icon="mdi:calendar-alert"></ha-icon>
      <b>${esc(e.from)}–${esc(e.to)}</b><span>${e.on || e.off ? `${esc(e.on || "—")}–${esc(e.off || "—")}` : t("spento")}</span></div>`;
    return `<div class="tmexs">${ex.slice(0, 3).map(row).join("")}${ex.length > 3 ? `<div class="tmex more">+${ex.length - 3} ${t("eccezioni")}</div>` : ""}</div>`;
  }

  // the week: a row per day with its slots on a 0-24 h bar; astronomical: sunset → sunrise
  _timerWeek(a) {
    if (a.sunset_offset !== undefined) {
      const off = (m) => m ? ` ${m > 0 ? "+" : "−"}${Math.abs(m)} min` : "";
      return `<div class="tmastro">
        <span><ha-icon icon="mdi:weather-sunset-down"></ha-icon>${t("Tramonto")}${off(a.sunset_offset)}</span>
        <ha-icon class="arrow" icon="mdi:arrow-right"></ha-icon>
        <span><ha-icon icon="mdi:weather-sunset-up"></ha-icon>${t("Alba")}${off(a.sunrise_offset)}</span></div>`;
    }
    if (!Array.isArray(a.schedule)) return "";
    const DAYS = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"];
    const mins = (hm) => { const [h, m] = String(hm).split(":").map(Number); return h * 60 + m; };
    const now = new Date();
    const today = (now.getDay() + 6) % 7;
    const nowPct = ((now.getHours() * 60 + now.getMinutes()) / 1440) * 100;
    if (!a.schedule.some((d) => (d || []).length)) return `<div class="tmempty">${t("Nessun orario")}</div>`;
    const rows = a.schedule.map((d, i) => {
      const segs = (d || []).flatMap(([on, off]) => {
        if (!on || !off) { const s = mins(on || off); return [[s, Math.min(1440, s + 12)]]; }   // one time only: a mark
        const s1 = mins(on), s2 = mins(off);
        return s2 > s1 ? [[s1, s2]] : [[s1, 1440], [0, s2]];   // through midnight
      }).map(([s1, s2]) => `<i style="left:${(s1 / 1440) * 100}%;width:${((s2 - s1) / 1440) * 100}%"></i>`).join("");
      const txt = (d || []).map(([on, off]) => on && off ? `${on}–${off}` : on ? `ON ${on}` : `OFF ${off}`).join("  ");
      return `<div class="tmday ${i === today ? "today" : ""}"><b>${t(DAYS[i])}</b>
        <span class="tmbar">${segs}${i === today ? `<em style="left:${nowPct}%"></em>` : ""}</span>
        <span class="tmtxt">${esc(txt) || "—"}</span></div>`;
    }).join("");
    return `<div class="tmweek">${rows}<div class="tmscale"><span>0</span><span>6</span><span>12</span><span>18</span><span>24</span></div></div>`;
  }

  _thermoTiles(p, edit, mv = () => "") {
    const fav = new Set(p.favorites || []);
    const idx = (id) => (p.favorites || []).indexOf(id);
    const shown = (p.thermostats || []).filter((th) => edit || fav.has(th.entity))
      .sort((a, b) => (edit ? 0 : idx(a.entity) - idx(b.entity)));
    this._loadHistory((p.thermostats || []).map((th) => th.entity));
    return shown.map((th) => {
      const st = this._s(th.entity);
      const v = st ? parseFloat(st.state) : NaN;
      // with the climate entity: its mode and set point, and a tap opens the thermostat popup
      const cl = th.climate ? this._s(th.climate) : null;
      const ca = cl?.attributes || {};
      const mode = ca.panel_mode ? `<div class="tmode ${ca.panel_mode === "off" ? "off" : ca.season === "summer" ? "cool" : "heat"}">${
        t({ off: "Spento", manual: "Manuale", daily: "Giornaliero", weekly: "Settimanale", antifreeze: "Antigelo" }[ca.panel_mode] || ca.panel_mode)}${
        ca.panel_mode !== "off" && typeof ca.temperature === "number" ? ` · ${ca.temperature.toFixed(1)}°` : ""}</div>` : "";
      return `
        <div class="ttile" ${th.climate ? `data-thermo="${esc(th.climate)}" data-thermosensor="${esc(th.entity)}"` : `data-more="${esc(th.entity)}"`}>
          ${edit ? this._star(p, th.entity) : mv(th.entity)}
          <div class="tname">${esc(th.name || this._name(th.entity))}</div>
          <div class="tval">${Number.isNaN(v) ? "—" : v.toFixed(1)}<span>°C</span></div>${mode}
          ${this._spark(th.entity)}
        </div>`;
    }).join("");
  }

  // the alarm panel's last 7 days, from the recorder (fetched at most every 5 min)
  _loadWeek(id) {
    if (!id || this._weekLoading || (this._weekId === id && Date.now() - (this._weekAt || 0) < 300000)) return;
    this._weekLoading = true;
    const start = new Date(); start.setHours(0, 0, 0, 0); start.setDate(start.getDate() - 6);
    this._hass.connection.sendMessagePromise({
      type: "history/history_during_period", start_time: start.toISOString(), entity_ids: [id],
      minimal_response: true, no_attributes: true, significant_changes_only: false,
    }).then((res) => {
      this._week = (res?.[id] || []).map((r) => [(r.lu || r.lc || 0) * 1000, r.s]);
      this._weekStart = start.getTime(); this._weekId = id; this._weekAt = Date.now();
      this._sig = ""; this._maybeRender();
    }).catch(() => { this._weekAt = Date.now(); }).finally(() => { this._weekLoading = false; });
  }

  // one bar per day, coloured by the alarm mode; tap a piece to see when and who
  // open: always shown, no fold (beside the log on a wide screen)
  _weekView(p, id, open = false) {
    this._loadWeek(id);
    const head = open ? `<h2><span>${t("Ultimi 7 giorni")}</span></h2>`
      : `<h2 class="fold" data-fold="week"><span>${t("Ultimi 7 giorni")}</span><ha-icon icon="${this._weekHidden ? "mdi:chevron-down" : "mdi:chevron-up"}"></ha-icon></h2>`;
    if (this._weekHidden && !open) return head;
    const rows = this._week || [];
    if (!rows.length) return `${head}<div class="muted">${t("Caricamento…")}</div>`;
    // merge transient states into the stable ones around them
    const steps = rows.filter(([, st]) => !["arming", "pending", "disarming", "unavailable", "unknown"].includes(st));
    const log = (this._lastUser?.log || []).map((l) => [Date.parse(l.at), l.name]);
    const who = (ts) => (log.filter(([at]) => at <= ts + 60000 && ts - at < 180000).pop() || [])[1] || "";
    const fmtT = (ms) => new Date(ms).toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit" });
    const now = Date.now(), DAY = 86400000;
    const days = [];
    for (let d = 6; d >= 0; d--) {
      const d0 = this._weekStart + (6 - d) * DAY, d1 = d0 + DAY;
      const segs = [];
      steps.forEach(([ts, st], i) => {
        const end = i + 1 < steps.length ? steps[i + 1][0] : now;
        const a = Math.max(ts, d0), b = Math.min(end, d1, now);
        if (b <= a) return;
        const info = WEEK_COLORS[st] || WEEK_COLORS.other;
        const by = ts >= d0 ? who(ts) : "";
        const tip = `${fmtT(ts)}${end < now ? `–${fmtT(end)}` : ""} · ${t(STATE[st]?.label || st)}${by ? ` · ${by}` : ""}`;
        segs.push(`<span class="wseg" style="left:${((a - d0) / DAY * 100).toFixed(2)}%;width:${((b - a) / DAY * 100).toFixed(2)}%;background:${info}" title="${esc(tip)}" data-tip="${esc(tip)}"></span>`);
      });
      const label = new Date(d0).toLocaleDateString(LOCALE(), { weekday: "short", day: "numeric" });
      days.push(`<div class="wkrow"><span class="wday">${esc(label)}</span><span class="wbar">${segs.join("")}${d === 0 ? `<span class="wnow" style="left:${((now - d0) / DAY * 100).toFixed(2)}%"></span>` : ""}</span></div>`);
    }
    const legend = [["armed_away", "Fuori casa"], ["armed_home", "In casa"], ["armed_night", "Notte"], ["armed_vacation", "Vacanza"], ["disarmed", "Disinserito"]]
      .map(([k, l]) => `<span><i style="background:${WEEK_COLORS[k]}"></i>${t(l)}</span>`).join("");
    return `${head}<div class="card week">
      <div class="wscale"><span></span><span>0</span><span>6</span><span>12</span><span>18</span><span>24</span></div>
      ${days.join("")}
      <div class="wtip">${esc(this._weekTip || t("Tocca una barra per vedere orari e chi."))}</div>
      <div class="wlegend">${legend}</div></div>`;
  }

  // ---- floor plans: zones placed on a picture of the house ----
  _loadPlans(p) {
    if (this._plans !== undefined && this._plansEntry === p.entry_id) return;
    this._plans = null; this._plansEntry = p.entry_id;
    this._hass.connection.sendMessagePromise({ type: "inim_alarm/floorplans_get", entry_id: p.entry_id })
      .then((r) => { this._plans = r.plans || []; this._sig = ""; this._maybeRender(); })
      .catch(() => { this._plans = []; this._sig = ""; this._maybeRender(); });
  }

  // Casa 3D: the zones that turn their room red when open (chosen by hand; at first the
  // movement detectors). A zone in alarm (alarm memory) turns it red anyway
  // the kind of detector, chosen by hand: "vol" (a 90° fan), "tenda" (a curtain: a narrow beam),
  // "est" (outdoor: a 90° fan that sees further) or "none"; at first guessed from the name
  _fanKind(z, kinds) {
    if (kinds?.[z.state]) return kinds[z.state];
    const n = `${z.state} ${this._zoneName(z)}`;
    if (/(^|[\s_.])est([\s_.]|$)|estern/i.test(n)) return "est";
    if (/tenda|curtain/i.test(n)) return "tenda";
    return ["motion", "occupancy", "presence", "moving"].includes(this._s(z.state)?.attributes?.device_class)
      || /(^|[\s_.])vol([\s_.]|$)|volumetric/i.test(n) ? "vol" : "none";
  }

  // the fans of the detectors on a plan; the direction chosen by hand, else towards the middle
  // how far each one sees: chosen by hand, else 6 m inside and 10 m outside
  _fanList(pl, dirs, ranges, kinds = pl.walls?.kinds) {
    const on = (id) => this._s(id)?.state === "on";
    return (this._p?.zones || []).filter((z) => (pl.zones || {})[z.state] && this._fanKind(z, kinds) !== "none").map((z) => {
      const [x, y] = pl.zones[z.state], kind = this._fanKind(z, kinds);
      const dir = dirs?.[z.state] ?? Math.round(Math.atan2(50 - y, 50 - x) * 180 / Math.PI);
      return { id: z.state, x, y, dir, out: kind === "est", ang: kind === "tenda" ? 12 : 90, r: ranges?.[z.state] ?? (kind === "est" ? 10 : 6),
        on: (on(z.state) && !on(z.bypass)) || on(z.alarm_memory) };
    });
  }

  // the scale of a floor's picture, for the fans in 2D: its height / width and a metre in units of
  // its width (real with a project, else about 30 m across, as the Casa 3D guesses). Once per floor
  _planGeo(pl) {
    const wl = pl.walls || {}, model = wl.model;
    const key = JSON.stringify([pl.image.length, pl.image.slice(-64), wl.sens, wl.color, wl.tol, wl.fit || "", wl.edits?.length || 0, wl.edits?.slice(0, 64),
      model?.walls?.length || 0, model?.hidden || "", model?.glass || "", model?.holes?.length || 0]);
    const c = (this._geo ||= new Map()).get(key);
    if (c) return c.geo;
    const job = { geo: null };
    this._geo.set(key, job);
    // the walls as the Casa 3D sees them: a fan stops at them
    w3dAnalyse(pl).then((d) => {
      const metre = d.world ? d.world.k * 1000 : 1 / 30;
      job.geo = { aspect: d.h / d.w, metre, d };
      this._sig = ""; this._maybeRender();
    }).catch(() => {});
    return null;
  }

  // the detectors' fans on a 2D floor (grey, red when they detect); in edit mode a blue handle at
  // the tip of each one turns it and makes it longer or shorter, as in the Casa 3D
  _fans2d(pl, pi, edit) {
    const g = this._planGeo(pl);
    if (!g) return "";
    const byId = Object.fromEntries((this._p?.zones || []).map((z) => [z.state, z]));
    const fans = this._fanList(pl, pl.walls?.dirs, pl.walls?.ranges);
    if (!fans.length) return "";
    const H = 100 * g.aspect;
    const paths = [], handles = [];
    fans.forEach((f) => {
      const cx = f.x, cy = f.y * g.aspect, R = f.r * g.metre * 100, a = f.dir * Math.PI / 180, h = f.ang / 2 * Math.PI / 180;
      // about a ray per degree, each one stopped by the first wall (world units: the plan is 1 wide)
      const wx = f.x / 100 - 0.5, wz = (f.y / 100 - 0.5) * g.aspect, n = Math.max(6, Math.round(f.ang));
      const pts = [];
      for (let i = 0; i <= n; i++) {
        const an = a - h + 2 * h * i / n, r = fanReach(g.d, wx, wz, an, f.r * g.metre, g.metre * 0.4) * 100;
        pts.push(`${(cx + r * Math.cos(an)).toFixed(2)},${(cy + r * Math.sin(an)).toFixed(2)}`);
      }
      const dim = this._areaDim(byId[f.id] || {});
      paths.push(`<path class="${f.on ? "on" : ""} ${dim ? "dim" : ""}" d="M${cx.toFixed(2)},${cy.toFixed(2)} L${pts.join(" L")} Z"/>`);
      if (edit) {
        // a dashed line from the sensor to the handle at the fan's tip
        paths.push(`<line x1="${cx.toFixed(2)}" y1="${cy.toFixed(2)}" x2="${(cx + R * Math.cos(a)).toFixed(2)}" y2="${(cy + R * Math.sin(a)).toFixed(2)}"/>`);
        const tx = cx + R * Math.cos(a), ty = (cy + R * Math.sin(a)) / g.aspect;
        handles.push(`<span class="pfh" data-fan2d="${esc(f.id)}" data-pi="${pi}" style="left:${tx.toFixed(2)}%;top:${ty.toFixed(2)}%" title="${f.r} m"></span>`);
      }
    });
    return `<svg class="pfans" viewBox="0 0 100 ${H.toFixed(2)}" preserveAspectRatio="none">${paths.join("")}</svg>${handles.join("")}`;
  }

  // above the plan: the areas with their colour; a tap keeps only that area's zones in front.
  // While editing, each colour can be changed (admins)
  _areaLegend(p, edit) {
    const parts = (p.partitions || []).filter((a) => (p.zones || []).some((z) => (z.areas || []).includes(a.partition_id)));
    if (!parts.length) return "";
    return `<div class="alegend">${parts.map((a) => {
      const c = this._areaColor(a.partition_id), sel = this._planArea === a.partition_id;
      return `<span class="achip ${sel ? "sel" : ""}" data-parea="${a.partition_id}"><i style="background:${c}"></i>${esc(a.name || `${t("Area")} ${a.partition_id}`)}${edit
        ? `<input type="color" value="${c}" data-acolor="${a.partition_id}" title="${t("Colore dell'area")}">` : ""}</span>`;
    }).join("")}</div>`;
  }

  // the 2D drawing of a floor: with a project (imported or made from the picture), the project's
  // walls as they were changed in the Casa 3D, drawn where the picture had them (the zones stay
  // in place); else the picture. Made once per change, then kept
  _img2d(pl) {
    const model = pl.walls?.model;
    if (!model?.walls?.length) return pl.image;
    const key = JSON.stringify([pl.image, pl.name, model, pl.walls.fit || ""]);
    const c = (this._p2d ||= new Map()).get(key);
    if (c) return c.url || pl.image;
    const job = { url: null };
    this._p2d.set(key, job);
    w3dAuto(pl.image, pl.walls || {}).then((base) => {
      job.url = w3dSvg(pl, base);
      this._sig = ""; this._maybeRender();
    }).catch(() => {});
    return pl.image;
  }

  // the editor's "Sensori" tab: the kind of each detector
  _kindsHtml(we) {
    const zs = (this._p?.zones || []).filter((z) => (we.plan.zones || {})[z.state]);
    const kinds = { ...(we.plan.walls?.kinds || {}), ...(we.kinds || {}) };
    const opts = [["none", "Nessun fascio"], ["vol", "Volumetrico"], ["tenda", "A tenda"], ["est", "Esterno"]];
    const plans = this._plans || [], cur = we.zones || we.plan.zones || {};
    // the zones on no floor: those of the other floors (with the moves made here) and of this one left out
    const elsewhere = new Set(Object.values(we.moves || {}).length ? Object.keys(we.moves) : []);
    plans.forEach((pl, i) => { if (i !== we.idx) Object.keys(pl.zones || {}).forEach((id) => elsewhere.add(id)); });
    const free = (this._p?.zones || []).filter((z) => !cur[z.state] && !elsewhere.has(z.state));
    const zs2 = (this._p?.zones || []).filter((z) => cur[z.state]);
    const floorSel = (id) => plans.length > 1 ? `<select data-wzfloor="${esc(id)}" title="${t("Piano")}">${plans.map((pl, i) => `<option value="${i}" ${i === we.idx ? "selected" : ""}>${esc(pl.name || "")}</option>`).join("")}</select>` : "";
    return `<div class="whelp">${t("Trascina un sensore per spostarlo. Trascina il cerchio blu per girare il fascio, allungarlo o accorciarlo. Per portarlo su un altro piano scegli il piano accanto al suo nome.")}</div>
      ${zs2.length ? `<div class="whotl wkinds wzs">${zs2.map((z) => `<label class="nrow"><ha-icon icon="${zoneIcon(this._zoneName(z), false)}"></ha-icon><span class="wkn" title="${esc(this._zoneName(z))}">${esc(this._zoneName(z))}</span>
        <select data-wkind="${esc(z.state)}">${opts.map(([v, l]) => `<option value="${v}" ${this._fanKind(z, kinds) === v ? "selected" : ""}>${t(l)}</option>`).join("")}</select>${floorSel(z.state)}</label>`).join("")}</div>` : ""}
      ${free.length ? `<div class="whelp">${t("Zone non ancora su nessun piano: toccane una per metterla al centro di questo piano, poi trascinala.")}</div>
        <div class="chips">${free.map((z) => `<span class="chip pchip" data-wzadd="${esc(z.state)}"><ha-icon icon="mdi:plus"></ha-icon>${esc(this._zoneName(z))}</span>`).join("")}</div>` : ""}`;
  }

  // the editor's "Aspetto" tab: facade, shutters, doors, each room's floor
  _lookHtml(we) {
    const model = we.model?.walls?.length ? we.model : null;
    if (!model) return `<div class="whelp">${t("Facciata e pavimenti si scelgono sui piani con un progetto: apri Muri, porte e finestre e tocca Trasforma in progetto.")}</div>`;
    const fac = we.facade || we.plan.walls?.facade || W3D_FACADE, floors = { ...(we.plan.walls?.floors || {}), ...(we.floors || {}) };
    const names = [...new Set((model.rooms || []).map((r) => r.name).filter(Boolean))];
    const cols = { ...(we.plan.walls?.colors || {}), ...(we.colors || {}) };
    const row = (key, label) => `<div class="wlook"><span>${t(label)}</span>${W3D_COLORS[key].map(([n, c]) => `<button class="wsw2 ${c.join() === (cols[key] || W3D_COLORS[key][0][1]).join() ? "sel" : ""}" data-wcolor="${key}" data-c="${c.join()}" title="${t(n)}" style="background:rgb(${c.join()})"></button>`).join("")}</div>`;
    return `<div class="wlook"><span>${t("Facciata")}</span>${W3D_FACADES.map((c) => `<button class="wsw2 ${c.join() === fac.join() ? "sel" : ""}" data-wfacade="${c.join()}" style="background:rgb(${c.join()})"></button>`).join("")}</div>
      ${row("shutter", "Scuri")}${row("door", "Porte")}${row("armored", "Porta blindata")}${row("garage", "Basculante")}${row("stairs", "Scale")}${row("pergola", "Pompeiana")}
      ${model.terraces?.length ? `<div class="wlook"><span>${t("Terrazze")}</span><select data-wfloor="__terrace">${Object.entries(W3D_FLOORS).filter(([k]) => k !== "piantina").map(([k, l]) =>
        `<option value="${k}" ${(floors.__terrace || "parquet_noce") === k ? "selected" : ""}>${t(l)}</option>`).join("")}</select></div>` : ""}
      ${names.length ? `<div class="whotl wkinds">${names.map((n) => `<label class="nrow"><ha-icon icon="mdi:floor-plan"></ha-icon><span class="wkn">${esc(n)}</span>
        <select data-wfloor="${esc(n)}">${Object.entries(W3D_FLOORS).map(([k, l]) => `<option value="${k}" ${(floors[n] || w3dFloorKind(n)) === k ? "selected" : ""}>${t(l)}</option>`).join("")}</select></label>`).join("")}</div>` : ""}`;
  }

  _hotZones(pl) {
    if (Array.isArray(pl.walls?.hot)) return new Set(pl.walls.hot);
    const motion = ["motion", "occupancy", "presence", "moving"];
    return new Set((this._p?.zones || []).filter((z) => motion.includes(this._s(z.state)?.attributes?.device_class)
      || /(^|[\s_.])vol([\s_.]|$)|volumetric/i.test(`${z.state} ${this._zoneName(z)}`)).map((z) => z.state));
  }

  _hotList(we) {
    const zs = (this._p?.zones || []).filter((z) => (we.plan.zones || {})[z.state]);
    if (!zs.length) return "";
    return `<div class="whelp">${t("Le zone spuntate, quando sono aperte, fanno diventare rossa la loro stanza. Una zona in allarme la colora sempre.")}</div>
      <div class="whotl">${zs.map((z) => `<label class="nrow"><input type="checkbox" data-whot="${esc(z.state)}" ${we.hot.has(z.state) ? "checked" : ""}>
        <ha-icon icon="${zoneIcon(this._zoneName(z), false)}"></ha-icon><span>${esc(this._zoneName(z))}</span></label>`).join("")}</div>`;
  }

  // the colour of an area on the floor plan: chosen by hand, else one of a palette in the panel's order
  _areaColor(pid) {
    const p = this._p || {};
    if (p.area_colors?.[pid]) return p.area_colors[pid];
    const i = (p.partitions || []).findIndex((a) => a.partition_id === pid);
    return AREA_PALETTE[(i < 0 ? pid : i) % AREA_PALETTE.length];
  }

  // the ring around a zone on the plan: a slice for each of its areas
  _areaRing(z) {
    const ids = z.areas || [];
    if (!ids.length) return "";
    const n = ids.length;
    const stops = ids.map((pid, i) => `${this._areaColor(pid)} ${(i * 100 / n).toFixed(1)}% ${((i + 1) * 100 / n).toFixed(1)}%`).join(",");
    return `--ring:conic-gradient(${stops});`;
  }

  // a zone left in the background by the area picked above the plan
  _areaDim(z) {
    const a = this._planArea;
    return a != null && !(z.areas || []).includes(a);
  }

  _zoneDot(z, x, y, edit) {
    const on = (id) => this._s(id)?.state === "on";
    const cls = on(z.bypass) ? "byp" : on(z.state) ? "open" : on(z.alarm_memory) ? "mem" : "ok";
    const ring = this._areaRing(z);
    return `<span class="pdot ${cls} ${ring ? "ring" : ""} ${this._areaDim(z) ? "dim" : ""}" style="left:${x}%;top:${y}%;${ring}" ${edit ? `data-pdrag="${esc(z.state)}"` : `data-more="${esc(z.state)}"`}>
      <ha-icon icon="${zoneIcon(this._zoneName(z), cls === "open")}"></ha-icon><span class="plab">${esc(this._zoneName(z))}</span></span>`;
  }

  _camDot(id, x, y, edit) {
    return `<span class="pdot pcam" style="left:${x}%;top:${y}%" ${edit ? `data-pdrag="${esc(id)}"` : `data-more="${esc(id)}"`}>
      <ha-icon icon="mdi:cctv"></ha-icon><span class="plab">${esc(this._name(id))}</span></span>`;
  }

  // the house on the dashboard: once there is a floor plan (in 3D where it is drawn in 3D, else the
  // 2D plan), and not folded away
  _houseReady(p) {
    this._loadPlans(p);
    try { this._houseHidden ??= localStorage.getItem("inim-panel-house-hidden") === "1"; } catch (e) { this._houseHidden ??= false; }
    return !this._houseHidden && (this._plans || []).some((pl) => pl.image || pl.walls?.model?.walls?.length);
  }

  // one floor in 3D (the one picked here or in Piantina), the floors as buttons on it; beside it the
  // starred cameras, or else the other floors small. The heading folds it away (remembered on this device)
  _houseBox(p, camIds = []) {
    this._loadPlans(p);
    const plans = this._plans || [];
    if (!plans.some((pl) => pl.image || pl.walls?.model?.walls?.length)) return "";
    const head = `<h2 class="fold" data-fold="house"><span>${t("Casa")}</span><ha-icon icon="${this._houseHidden ? "mdi:chevron-down" : "mdi:chevron-up"}"></ha-icon></h2>`;
    if (this._houseHidden) return head;
    this._planIdx = Math.min(this._planIdx || 0, plans.length - 1);
    const byId = Object.fromEntries((p.zones || []).map((z) => [z.state, z])), pl = plans[this._planIdx];
    const dotsOf = (q) => Object.entries(q.zones || {}).map(([id, [x, y]]) => (byId[id] ? this._zoneDot(byId[id], x, y, false) : "")).join("");
    const floors = plans.length > 1 ? `<div class="dfloors">${plans.map((q, i) => `<button class="${i === this._planIdx ? "sel" : ""}" data-dfloor="${i}">${esc(q.name || "")}</button>`).join("")}</div>` : "";
    // the other floors small (their 2D drawing, a tap brings one up): in a column beside the 3D when
    // the cameras are there too, else two by two
    const others = plans.length - 1, cams = camIds.length;
    const thumbs = others ? `<div class="dthumbs ${cams ? "col" : ""}" style="--n:${others}">${plans.map((q, i) => i === this._planIdx ? "" : `<div class="plan thumb" data-plan="${i}"><img src="${this._img2d(q)}" alt="" draggable="false">
        ${dotsOf(q)}<span class="pname">${esc(q.name || "")}</span></div>`).join("")}</div>` : "";
    const camsHtml = cams ? `<div class="dcams">${camIds.map((id) => this._camTile(p, id, false)).join("")}</div>` : "";
    const cls = thumbs && camsHtml ? "three" : thumbs || camsHtml ? "two" : "";
    // the floor in 3D when it is drawn in 3D, else its 2D plan
    const main = pl.walls?.model?.walls?.length ? `<div class="planwrap pl-w3 dash">${dotsOf(pl)}</div>`
      : `<div class="planwrap dash d2"><div class="plan"><img src="${this._img2d(pl)}" alt="" draggable="false">${dotsOf(pl)}</div></div>`;
    return `${head}<div class="dhouse ${cls}"><div class="dmain">${main}${thumbs ? "" : floors}</div>${thumbs}${camsHtml}</div>`;
  }

  _planTab(p) {
    this._loadPlans(p);
    if (this._plans === null) return `<div class="muted">${t("Caricamento…")}</div>`;
    const admin = this._hass.user?.is_admin;
    const plans = this._planEdit ? this._planDraft : this._plans;
    const upload = `<label class="small primary upl"><input type="file" accept="image/*" data-planfile hidden>
      <ha-icon icon="mdi:image-plus"></ha-icon>${t(plans.length ? "Aggiungi un piano" : "Carica la piantina")}</label>`;
    // no picture needed: the project made with ArchiFacile or Sweet Home 3D (a floor per level), or a blank sheet
    const projFile = `<input type="file" accept=".ArchiFacile,.archifacile,.xml,.sh3d" data-planproj hidden>`;
    if (!plans.length) {
      return `<div class="card planempty"><ha-icon icon="mdi:floor-plan"></ha-icon>
        <div>${t("Carica un'immagine della casa (una foto o una pianta per piano), importa il progetto fatto con ArchiFacile o Sweet Home 3D, oppure disegnala da zero. Poi trascina le zone al loro posto.")}</div>
        ${admin ? `<div class="pstart">${upload}<label class="small upl">${projFile}<ha-icon icon="mdi:file-import-outline"></ha-icon>${t("Importa progetto")}</label>
          <button class="small upl" data-planblank><ha-icon icon="mdi:pencil-ruler"></ha-icon>${t("Disegna da zero")}</button></div>`
        : `<div class="muted">${t("Solo un amministratore può caricare la piantina.")}</div>`}</div>`;
    }
    this._planIdx = Math.min(this._planIdx || 0, plans.length - 1);
    const edit = this._planEdit;
    const zones = p.zones || [];
    const byId = Object.fromEntries(zones.map((z) => [z.state, z]));
    const dots = (pl, drag) => Object.entries(pl.zones || {}).map(([id, [x, y]]) => byId[id]
      ? this._zoneDot(byId[id], x, y, drag)
      : id.startsWith("camera.") && this._s(id) ? this._camDot(id, x, y, drag) : "").join("");
    const placed = new Set(plans.flatMap((pl) => Object.keys(pl.zones || {})));
    // layouts: one floor at a time, one big + the others small, or all of them together
    // the 3D view has no drag and drop: in edit mode the floors are shown big + small
    // one floor: one at a time or the 3D ones (the others need more floors); no 3D while editing
    let layout = this._planLayout;
    // the Casa 3D card: always the 3D; "floor" (its name, or its number from 1) keeps it on that floor
    let oneFloor = false;
    if (this._houseCard) {
      layout = "casa";
      const f = this._config?.floor;
      if (f != null && f !== "") {
        const i = /^\d+$/.test(String(f)) ? Number(f) - 1 : plans.findIndex((pl) => (pl.name || "").trim().toLowerCase() === String(f).trim().toLowerCase());
        if (i >= 0 && i < plans.length) { this._planIdx = i; oneFloor = true; }
      }
    }
    if (plans.length < 2 && !["3d", "casa"].includes(layout)) layout = "single";
    if (edit && ["3d", "casa"].includes(layout)) layout = plans.length < 2 ? "single" : "main";
    const box = (pl, i, cls) => `<div class="plan ${cls} ${edit && cls !== "thumb" ? "editing" : ""} ${edit && layout === "grid" && i === this._planIdx ? "cur" : ""}" data-pi="${i}"${cls === "thumb" ? ` data-plan="${i}"` : ""}>
      <img src="${this._img2d(pl)}" alt="" draggable="false">${cls === "thumb" ? "" : this._fans2d(pl, i, edit)}${dots(pl, edit && cls !== "thumb")}${cls === "thumb" ? `<span class="pname">${esc(pl.name)}</span>` : ""}</div>`;
    const L = [["single", "mdi:square-outline", "Un piano alla volta"], ["main", "mdi:view-quilt-outline", "Un piano grande e gli altri piccoli"], ["grid", "mdi:view-grid-outline", "Tutti i piani insieme"], ["3d", "mdi:layers-triple-outline", "Vista 3D dei piani"], ["casa", "mdi:cube-outline", "Casa 3D"]];
    const switcher = plans.length ? `<span class="playout">${L.filter(([id]) => plans.length > 1 || ["single", "3d", "casa"].includes(id)).map(([id, icon, title]) =>
      `<button class="plb ${layout === id ? "sel" : ""}" data-playout="${id}" title="${t(title)}"><ha-icon icon="${icon}"></ha-icon></button>`).join("")}</span>` : "";
    // the pencil: icon only, at the far right (on a phone it sits in the page title line)
    // Casa 3D: the walls as high as real ones, or half height to see into the rooms
    try { this._wallsTall ??= localStorage.getItem("inim-panel-walls-tall") === "1"; } catch (e) { this._wallsTall ??= false; }
    const tallBtn = layout === "casa" ? `<button class="plb ${this._wallsTall ? "sel" : ""}" data-wtall title="${t(this._wallsTall ? "Muri bassi" : "Muri alti")}"><ha-icon icon="mdi:arrow-expand-vertical"></ha-icon></button>` : "";
    const ctrl = `${tallBtn}${switcher}${!edit && !this._wallEdit && admin && plans.length ? `<button class="pedit" data-planact="edit" title="${t("Modifica")}"><ha-icon icon="mdi:pencil"></ha-icon></button>` : ""}`;
    this._planCtrl = ctrl;   // on a phone the same buttons sit in the page title line
    let body;
    if (layout === "main") {
      body = `<div class="planwrap pl-main" style="--pn:${plans.length - 1}"><div class="pmain">${box(plans[this._planIdx], this._planIdx, "big")}</div>
        <div class="thumbs">${plans.map((pl, i) => i === this._planIdx ? "" : box(pl, i, "thumb")).join("")}</div></div>`;
    } else if (layout === "3d") {
      // floors stacked in perspective, the lowest at the bottom (by name, else in list order)
      const level = (pl, i) => {
        const n = (pl.name || "").toLowerCase();
        return /interrat|cantin|seminterr|basement/.test(n) ? -1 : /terra|ground/.test(n) ? 0
          : /primo|first|1°/.test(n) ? 1 : /second|2°/.test(n) ? 2 : /mansard|sottotett|attic/.test(n) ? 3 : i;
      };
      const order = plans.map((pl, i) => ({ pl, i, lv: level(pl, i) })).sort((a, b) => a.lv - b.lv);
      const n = order.length;
      const foc = this._focus3d;
      const has = foc !== undefined && foc !== null && plans[foc];
      body = `<div class="planwrap pl-3d">
        ${has ? `<div class="b3d"><button class="small" data-back3d><ha-icon icon="mdi:layers-triple-outline"></ha-icon>${t("Tutti i piani")}</button>
          <button class="small" data-open2d><ha-icon icon="mdi:arrow-expand"></ha-icon>${t("Apri in 2D")}</button></div>` : ""}
        <div class="stage ${has ? "focused" : ""} ${n === 1 ? "one" : ""}" style="--rz:${this._rot3d ?? -28}deg; --zoom:${this._zoom3d ?? 1}">
        ${order.map(({ pl, i }, k) => `<div class="lvl ${has ? (i === foc ? "focus" : "dim") : ""}" data-plan3d="${i}" style="--z:${(k - (n - 1) / 2)}">
          <div class="plan cell"><img src="${this._img2d(pl)}" alt="" draggable="false">${dots(pl, false)}<span class="lname">${esc(pl.name)}</span></div>
          </div>`).join("")}
      </div></div>`;
    } else if (layout === "casa" && this._wallEdit) {
      // the house editor: one card, a tab for each thing to change; the 3D below, or the
      // 2D drawing of the walls on the "Muri" tab. Annulla / Salva for everything at once
      const we = this._wallEdit, tabId = we.preview ? (we.tab && we.tab !== "walls" ? we.tab : "sens") : "walls";
      const tabs = [["sens", "mdi:motion-sensor", "Sensori"], ["walls", "mdi:wall", "Muri, porte e finestre"], ["look", "mdi:palette-outline", "Aspetto"], ["hot", "mdi:format-color-fill", "Stanze rosse"]];
      const tool = (id, icon, label) => `<button class="small ${we.tool === id ? "primary" : ""}" data-wtool="${id}"><ha-icon icon="${icon}"></ha-icon>${t(label)}</button>`;
      const imp = `<label class="small"><input type="file" accept=".ArchiFacile,.archifacile,.xml,.sh3d" data-wimport hidden><ha-icon icon="mdi:file-import-outline"></ha-icon>${t("Importa progetto")}</label>`;
      const fitb = (id, icon, title) => `<button class="plb" data-wfit="${id}" title="${t(title)}"><ha-icon icon="${icon}"></ha-icon></button>`;
      // the floor brushes paint over the drawing: only where a room shows it (or there are no rooms)
      const fl = { ...(we.plan.walls?.floors || {}), ...(we.floors || {}) }, rms = we.model?.rooms || [];
      const brushes = !rms.length || rms.some((r) => (fl[r.name] || w3dFloorKind(r.name)) === "piantina");
      if (!brushes && ["clean", "unclean"].includes(we.mtool)) we.mtool = "walls";
      // the small 3D in the top right corner of the walls tab, shown or hidden by its button (remembered)
      let p3on = true; try { p3on = localStorage.getItem("inim-panel-wprev") !== "0"; } catch (e) { /* no storage */ }
      // what the colours of the 2D drawing are
      const lg = (c, l, st = "") => `<span class="wlg"><i style="background:${c};${st}"></i>${t(l)}</span>`;
      const legend = we.model ? `<div class="wlegend">${lg("rgb(46,160,67)", "Muro")}${lg("rgb(178,235,242)", "Vetrata")}${lg("transparent", "Muro tolto", "border:2px dashed #888")}
        ${Object.values(W3D_HOLE).map(([l, c]) => lg(c, l)).join("")}${lg("rgba(255,152,0,.35)", "Scala", "border:2px solid #ff9800")}${lg("rgba(60,60,60,.6)", "Scala a scendere", "border:2px solid #ff9800")}
        ${lg("#ff9800", "Colonna", "border-radius:2px")}${lg("rgba(139,94,60,.35)", "Terrazza", "border:2px solid #8d6e63")}${lg("transparent", "Pompeiana", "border:2px solid #607d8b")}${W3D_FENCES.map(([l, c]) => lg("transparent", l, `border:2px dashed ${c}`)).join("")}${lg("#a1887f", "Cancelletto", "border-radius:2px")}${lg("#4e342e", "Cancello carraio", "border-radius:2px")}</div>` : "";
      const undo = `<button class="small" data-wundo ${we.undo?.length ? "" : "disabled"}><ha-icon icon="mdi:undo"></ha-icon>${t("Indietro")}</button>`;
      const wallsHtml = we.model ? `
        <div class="ptools wfit">
          ${[["walls", "mdi:wall", "Muri"], ["open", "mdi:window-closed-variant", "Finestre e porte"], ["stairs", "mdi:stairs", "Scale"], ["terrace", "mdi:balcony", "Terrazza"], ["pergola", "mdi:home-roof", "Pompeiana"], ["fence", "mdi:fence", "Recinzione"], ["wall", "mdi:vector-line", "Nuovo muro"],
            ["room", "mdi:home-plus-outline", "Nuova stanza"], ["rooms", "mdi:form-textbox", "Stanze"], ...(brushes ? [["clean", "mdi:broom", "Pulisci pavimento"], ["unclean", "mdi:backup-restore", "Rimetti immagine"]] : [])].map(([id, icon, label]) =>
            `<button class="small ${we.mtool === id ? "primary" : ""}" data-wmtool="${id}"><ha-icon icon="${icon}"></ha-icon>${t(label)}</button>`).join("")}
          ${we.mtool === "fence" ? `<div class="wfmodes"><span class="muted">${t("Tocca un tratto per")}</span>${[["type", "Cambiare tipo"], ["gate", "Cancelletto"], ["car", "Cancello carraio"], ["del", "Toglierlo"]].map(([m, l]) =>
            `<button class="small ${(we.fmode || "type") === m ? "primary" : ""}" data-wfmode="${m}">${t(l)}</button>`).join("")}</div>` : ""}
          ${["clean", "unclean"].includes(we.mtool) ? `<span class="wsize"><span class="muted">${t("Pennello")}</span>${[[1, "Piccolo"], [2, "Medio"], [4, "Grande"]].map(([n, l]) => `<button class="small ${we.size === n ? "primary" : ""}" data-wsize="${n}">${t(l)}</button>`).join("")}</span>` : ""}
          
        </div>
        <div class="whelp">${t({
          walls: "Tocca un muro: diventa vetrata, poi sparisce, poi torna muro. Tocca un angolo per mettere o togliere una colonna.",
          open: "Tocca un muro per aggiungere una finestra (azzurra). Toccala ancora: finestra verticale senza scuri (gialla), finestra piccola in alto senza scuri (rosa), portafinestra (viola), porta (marrone), porta blindata (grigio scuro), basculante (blu), passaggio (grigio chiaro), poi sparisce.",
          wall: "Trascina col dito da un capo all'altro del muro.",
          room: "Trascina col dito da un angolo all'angolo opposto della stanza.",
          terrace: "Trascina col dito da un angolo all'altro della terrazza: nasce con la ringhiera sui lati senza muro. Toccala una volta: muretto al posto della ringhiera. Toccala ancora: sparisce. Trascina un angolo per cambiarne la misura. Il pavimento si sceglie in Aspetto.",
          fence: "Trascina col dito da un capo all'altro della recinzione, un tratto alla volta: i capi si agganciano ai muri e agli altri tratti. Trascina un pallino per allungarla o spostarne un capo, trascina il tratto per spostarlo tutto. Toccando un tratto: con Cambiare tipo passa da rete verde a rete con pali in legno, ferro, staccionata in legno, muretto e ringhiera; con Cancelletto o Cancello carraio lo metti dove tocchi (tocca il cancello per toglierlo); con Toglierlo il tratto sparisce.",
          pergola: "Trascina col dito da un angolo all'altro della pompeiana. Trascina un angolo per cambiarne la misura, tocca la pompeiana per toglierla.",
          rooms: "Tocca una stanza per cambiarle nome o per cancellarla con i suoi muri.",
          stairs: "Trascina col dito da dove parte la scala a dove arriva (sale in quella direzione). Trascina un angolo per cambiarne la misura. Tocca una scala: diventa a scendere (scura), poi sparisce.",
          clean: "Passa col dito su tappeti e mobili da togliere dal pavimento.",
          unclean: "Passa col dito dove vuoi rivedere la piantina com'era.",
        }[we.mtool] || "")}</div>
        <details class="wmore"><summary class="muted">${t("Allinea i muri alla piantina, importa o togli il progetto")}</summary>
          <div class="ptools wfit"><span class="muted">${t("Sposta i muri verdi sopra quelli della piantina")}</span>
          ${fitb("l", "mdi:arrow-left", "Sinistra")}${fitb("r", "mdi:arrow-right", "Destra")}${fitb("u", "mdi:arrow-up", "Su")}${fitb("d", "mdi:arrow-down", "Giù")}
          ${fitb("out", "mdi:minus", "Più piccolo")}${fitb("in", "mdi:plus", "Più grande")}${fitb("auto", "mdi:fit-to-page-outline", "Adatta da solo")}</div>
          <div class="ptools wfit">${imp}<button class="small" data-wnomodel><ha-icon icon="mdi:close"></ha-icon>${t("Togli progetto")}</button></div>
        </details>` : `
        <div class="ptools wfit">
          ${tool("pick", "mdi:eyedropper", "Tocca un muro")}${tool("add", "mdi:brush", "Aggiungi muro")}${tool("del", "mdi:eraser", "Togli muro")}${tool("auto", "mdi:backup-restore", "Automatico")}
          <span class="wsize"><span class="muted">${t("Pennello")}</span>${[[1, "Piccolo"], [2, "Medio"], [4, "Grande"]].map(([n, l]) => `<button class="small ${we.size === n ? "primary" : ""}" data-wsize="${n}">${t(l)}</button>`).join("")}</span>
          <span class="grow"></span>
          <button class="small" data-wreset ${we.edits.some((v) => v) ? "" : "disabled"}><ha-icon icon="mdi:delete-sweep-outline"></ha-icon>${t("Togli tutti i miei muri")}</button>
        </div>
        ${we.color ? `<label class="wsens"><span class="wsw" style="background:rgb(${we.color.join(",")})"></span><span>${t("Colore dei muri")}</span>
          <input type="range" min="6" max="60" step="2" value="${we.tol}" data-wsens><span class="muted">${t(we.tol > 20 ? "più muri" : we.tol < 20 ? "meno muri" : "normale")}</span>
          <button class="small" data-wnocolor>${t("Solo muri scuri")}</button></label>`
        : `<label class="wsens"><span>${t("Sensibilità muri")}</span>
          <input type="range" min="50" max="190" step="5" value="${we.sens}" data-wsens><span class="muted">${t(we.sens > W3D_SENS ? "più muri" : we.sens < W3D_SENS ? "meno muri" : "normale")}</span></label>`}
        <div class="whelp">${t({
          pick: "Tocca un muro sulla piantina: prendo tutti i muri di quel colore.",
          add: "Trascina col dito da un capo all'altro del muro.",
          del: "Passa col dito sui muri da togliere.",
          auto: "Passa col dito dove vuoi tornare ai muri trovati da soli.",
        }[we.tool] || "")} <span class="muted">${t("Blu: muri trovati. Verde: aggiunti. Rosso: tolti.")}</span></div>
        <div class="wimp"><button class="small primary" data-wtomodel><ha-icon icon="mdi:window-closed-variant"></ha-icon>${t("Trasforma in progetto")}</button><span class="muted">${t("Per mettere finestre e porte.")}</span></div>
        <div class="wimp">${imp}<span class="muted">${t("Oppure importa il progetto fatto con ArchiFacile o Sweet Home 3D.")}</span></div>`;
      const content = { sens: () => this._kindsHtml(we), walls: () => wallsHtml, look: () => this._lookHtml(we), hot: () => this._hotList(we) }[tabId]();
      const draft = this._wallDraft();
      // Aspetto and Stanze rosse: the choices on the left, the 3D on the right, so a change shows at once
      const side = tabId === "look" || tabId === "hot";
      body = `<div class="card planedit wedit">
        <div class="ptools">
          <span class="wmodel"><ha-icon icon="mdi:pencil"></ha-icon>${t("Modifica la casa")}: ${esc(we.plan.name || "")}</span>
          <span class="grow"></span>
          ${tabId !== "sens" ? `<button class="small ${p3on ? "primary" : ""}" data-wp3><ha-icon icon="mdi:cube-outline"></ha-icon>${t("Anteprima 3D")}</button>` : ""}
          ${undo}
          <button class="small" data-wact="cancel">${t("Annulla")}</button>
          <button class="small primary" data-wact="save">${t("Salva")}</button>
        </div>
        <div class="wtabs">${tabs.map(([id, icon, label]) => `<button class="wtab ${tabId === id ? "sel" : ""}" data-wtab="${id}"><ha-icon icon="${icon}"></ha-icon>${t(label)}</button>`).join("")}</div>
        ${side ? "" : content}
      </div>${side ? `<div class="wsplit wl2"><div class="card wpane">${content}</div><div class="wside">${p3on ? `<div class="wprev3"><span class="muted">${t("Anteprima 3D")}</span><div class="planwrap pl-w3 small">${dots(draft, false)}</div></div>` : ""}</div></div>`
      : tabId === "walls" ? `<div class="wsplit"><div class="planwrap pl-we"></div><div class="wside">${p3on ? `<div class="wprev3"><span class="muted">${t("Anteprima 3D")}</span><div class="planwrap pl-w3 small"></div></div>` : ""}${legend}</div></div>` : `<div class="planwrap pl-w3">${dots(draft, false).replaceAll('data-more="', 'data-p3drag="')}
          ${this._fanList(draft, draft.walls.dirs, draft.walls.ranges).map((f) => `<span class="pfan" data-fanrot="${esc(f.id)}" title="${t("Gira")}"><ha-icon icon="mdi:rotate-right"></ha-icon></span>`).join("")}</div>`}`;
    } else if (layout === "casa") {
      // the walls raised from the picture (see Walls3D), one floor at a time
      body = plans.length > 1 && !oneFloor ? `<div class="planwrap pl-main pl-casa" style="--pn:${plans.length - 1}"><div class="pmain pl-w3">${dots(plans[this._planIdx], false)}</div>
        <div class="thumbs">${plans.map((pl, i) => i === this._planIdx ? "" : box(pl, i, "thumb")).join("")}</div></div>`
        : `<div class="planwrap pl-w3">${dots(plans[this._planIdx], false)}</div>`;
    } else if (layout === "grid") {
      body = `<div class="planwrap pl-grid">${plans.map((pl, i) => box(pl, i, "cell")).join("")}</div>`;
    } else {
      body = `<div class="planwrap pl-single">${box(plans[this._planIdx], this._planIdx, "big")}</div>`;
    }
    // floor buttons: for one floor at a time; in edit mode to pick the floor to rename, move or delete
    // (the Casa 3D has the other floors as thumbnails beside it: the buttons only while editing it)
    const floors = layout === "single" || (layout === "casa" && plans.length > 1 && this._wallEdit) || edit ? plans.map((pl, i) =>
      `<button class="filter ${i === this._planIdx ? "sel" : ""}" data-plan="${i}">${esc(pl.name)}</button>`).join("") : "";
    const arrows = edit && plans.length > 1 ? `<span class="mvb" data-planact="left" title="${t("Sposta prima")}"><ha-icon icon="mdi:chevron-left"></ha-icon></span>
      <span class="mvb" data-planact="right" title="${t("Sposta dopo")}"><ha-icon icon="mdi:chevron-right"></ha-icon></span>` : "";
    const bar = `<div class="pbar"><div class="filters pfloors">${floors}${arrows}</div><span class="grow"></span>${ctrl}</div>${this._areaLegend(p, edit && admin)}`;
    // while editing: the kind of each detector on this floor (its fan)
    const curPlan = plans[this._planIdx];
    const kindOpts = [["none", "Nessun fascio"], ["vol", "Volumetrico"], ["tenda", "A tenda"], ["est", "Esterno"]];
    const onFloor = edit && curPlan ? zones.filter((z) => (curPlan.zones || {})[z.state]) : [];
    const kindsBox = onFloor.length ? `<div class="muted">${t("Fasci dei sensori di questo piano: trascina il rombo in punta al fascio per girarlo, allungarlo o accorciarlo.")}</div>
        <div class="whotl wkinds">${onFloor.map((z) => `<label class="nrow"><span class="wkn" title="${esc(this._zoneName(z))}">${esc(this._zoneName(z))}</span>
          <select data-fankind="${esc(z.state)}">${kindOpts.map(([v, l]) => `<option value="${v}" ${this._fanKind(z, curPlan.walls?.kinds) === v ? "selected" : ""}>${t(l)}</option>`).join("")}</select></label>`).join("")}</div>` : "";
    const tools = edit ? `
      <div class="card planedit">
        <div class="ptools">
          <button class="ticon" data-planact="rename" title="${t("Rinomina")}"><ha-icon icon="mdi:rename-outline"></ha-icon></button>
          <label class="ticon" title="${t("Aggiungi un piano")}"><input type="file" accept="image/*" data-planfile hidden><ha-icon icon="mdi:image-plus"></ha-icon></label>
          <label class="ticon" title="${t("Importa progetto")}">${projFile}<ha-icon icon="mdi:file-import-outline"></ha-icon></label>
          <button class="ticon" data-planblank title="${t("Disegna da zero")}"><ha-icon icon="mdi:pencil-ruler"></ha-icon></button>
          <button class="ticon del" data-planact="delete" title="${t("Elimina piano")}"><ha-icon icon="mdi:trash-can-outline"></ha-icon></button>
          <span class="grow"></span>
          <button class="small" data-planact="cancel">${t("Annulla")}</button>
          <button class="small primary" data-planact="save">${t("Salva")}</button>
        </div>
        <div class="muted">${t("Trascina le zone sulla piantina. Per togliere una zona, trascinala fuori.")}</div>
        <div class="chips">${zones.filter((z) => !placed.has(z.state)).map((z) =>
          `<span class="chip pchip" data-pdrag="${esc(z.state)}"><ha-icon icon="${zoneIcon(this._zoneName(z), false)}"></ha-icon>${esc(this._zoneName(z))}</span>`).join("")
          || `<span class="muted">${t("Tutte le zone sono sulla piantina.")}</span>`}</div>
        ${this._cameras().length ? `<div class="muted">${t("Telecamere: in caso d'allarme compare quella più vicina alla zona.")}</div>
        <div class="chips">${this._cameras().filter((c) => !placed.has(c)).map((c) =>
          `<span class="chip pchip" data-pdrag="${esc(c)}"><ha-icon icon="mdi:cctv"></ha-icon>${esc(this._name(c))}</span>`).join("")
          || `<span class="muted">${t("Tutte le telecamere sono sulla piantina.")}</span>`}</div>` : ""}
        ${kindsBox}
      </div>` : "";
    if (this._houseCard) return body;
    return `${tools}${bar}${body}`;
  }

  // "Indietro": everything the editor can change, as it is before a change
  _wSnap(w = this._wallEdit) {
    if (!w) return;
    const cp = (o) => (o ? { ...o } : o);
    (w.undo ||= []).push({ edits: w.edits.slice(), clean: w.clean.slice(), model: w.model, fit: cp(w.fit), color: w.color, base: w.base,
      zones: cp(w.zones), dirs: cp(w.dirs), ranges: cp(w.ranges), kinds: cp(w.kinds), colors: cp(w.colors), facade: w.facade, floors: cp(w.floors), moves: cp(w.moves), hot: new Set(w.hot) });
    if (w.undo.length > 60) w.undo.shift();
  }

  // the floor plan as it would be saved (for the preview and the save)
  _wallDraft() {
    const we = this._wallEdit, pl = (this._plans || [])[we.idx] || we.plan;
    return { ...pl, zones: we.zones || pl.zones, walls: { ...(we.dirs || pl.walls?.dirs ? { dirs: { ...(pl.walls?.dirs || {}), ...(we.dirs || {}) } } : {}),
      ...(we.ranges || pl.walls?.ranges ? { ranges: { ...(pl.walls?.ranges || {}), ...(we.ranges || {}) } } : {}),
      ...(we.kinds || pl.walls?.kinds ? { kinds: { ...(pl.walls?.kinds || {}), ...(we.kinds || {}) } } : {}),
      ...(we.facade || pl.walls?.facade ? { facade: we.facade || pl.walls.facade } : {}),
      ...(we.colors || pl.walls?.colors ? { colors: { ...(pl.walls?.colors || {}), ...(we.colors || {}) } } : {}),
      ...(we.floors || pl.walls?.floors ? { floors: { ...(pl.walls?.floors || {}), ...(we.floors || {}) } } : {}), sens: we.sens, ...(we.color ? { color: we.color, tol: we.tol } : {}),
      ...(we.model ? { model: we.model, ...(we.fit ? { fit: we.fit } : {}) } : {}), clean: we.clean.some((v) => v) ? rleEnc(we.clean) : "",
      hot: [...we.hot], edits: we.edits.some((v) => v) ? rleEnc(we.edits) : "" } };
  }

  async _wallStart() {
    const plan = (this._plans || [])[this._planIdx];
    if (!plan) return;
    const sens = plan.walls?.sens ?? W3D_SENS, color = plan.walls?.color || null, tol = plan.walls?.tol ?? 20;
    const base = await w3dAuto(plan.image, { sens, color, tol });
    this._wallEdit = { idx: this._planIdx, plan, sens, color, tol, base, tool: color ? "add" : "pick", size: 2, preview: true,
      model: plan.walls?.model || null, fit: plan.walls?.fit || (plan.walls?.model?.walls?.length ? afFit(plan.walls.model, base) : null), mtool: "walls", hot: this._hotZones(plan),
      clean: plan.walls?.clean ? rleDec(plan.walls.clean, base.w * base.h) : new Uint8Array(base.w * base.h),
      edits: plan.walls?.edits ? rleDec(plan.walls.edits, base.w * base.h) : new Uint8Array(base.w * base.h) };
    this._sig = ""; this._maybeRender();
  }

  // the editor's canvas (kept across redraws, like the 3D one): picture + walls, painted with the finger
  _wallMount(host) {
    const we = this._wallEdit;
    if (!this._weCanvas) {
      const c = this._weCanvas = document.createElement("canvas");
      c.className = "wec";
      let down = false, last = null;
      const paint = (e) => {
        const w = this._wallEdit;
        if (!w || !c._fit) return;
        if (w.model && ["clean", "unclean"].includes(w.mtool)) {   // the floor brush: clean (or give back the picture)
          const r = c.getBoundingClientRect(), f = c._fit;
          const gx = (e.clientX - r.left - f.ox) / f.k, gy = (e.clientY - r.top - f.oy) / f.k;
          const pts = [[gx, gy]];
          if (last) { const n = Math.ceil(Math.hypot(gx - last[0], gy - last[1])); for (let i = 1; i < n; i++) pts.push([last[0] + (gx - last[0]) * i / n, last[1] + (gy - last[1]) * i / n]); }
          last = [gx, gy];
          const { w: W, h: H } = w.base, R = w.size + 1, v = w.mtool === "clean" ? 1 : 0;
          for (const [px, py] of pts) for (let dy = -R; dy <= R; dy++) for (let dx = -R; dx <= R; dx++) {
            if (dx * dx + dy * dy > R * R + 0.5) continue;
            const x = Math.floor(px) + dx, y = Math.floor(py) + dy;
            if (x >= 0 && y >= 0 && x < W && y < H) w.clean[y * W + x] = v;
          }
          this._wallDraw();
          return;
        }
        if (w.model && ["open", "wall", "room", "stairs", "terrace", "pergola", "fence", "rooms"].includes(w.mtool)) {
          const r = c.getBoundingClientRect(), f = c._fit, fit = w.fit;
          let mx = ((e.clientX - r.left - f.ox) / f.k - fit.x0) / fit.kx, my = ((e.clientY - r.top - f.oy) / f.k - fit.y0) / fit.ky;
          const near = 14 / f.k / fit.kx;   // about 14 px, in mm
          if (w.mtool === "open") {   // a window where you tap a wall; on a window/door: window -> French window -> door -> passage -> none
            if (e.type !== "pointerdown") return;
            let best = -1, bd = Infinity, bs = 0;
            w.model.walls.forEach(([x1, y1, x2, y2, th], i) => {
              const dx = x2 - x1, dy = y2 - y1, L2 = dx * dx + dy * dy || 1;
              const s = Math.max(0, Math.min(1, ((mx - x1) * dx + (my - y1) * dy) / L2));
              const d = Math.hypot(mx - x1 - dx * s, my - y1 - dy * s) - th / 2;
              if (d < bd) { bd = d; best = i; bs = s * Math.sqrt(L2); }
            });
            if (best < 0 || bd > near) return;
            const [x1, y1, x2, y2] = w.model.walls[best], len = Math.hypot(x2 - x1, y2 - y1);
            const holes = w.model.holes.slice(), hi = holes.findIndex(([iw, large, dc]) => iw === best && bs >= dc - large - 50 && bs <= dc + 50);
            if (hi >= 0) {
              const next = { 2001: 2002, 2002: 2003, 2003: 3001, 3001: 1001, 1001: 1002, 1002: 1003, 1003: -1 }[holes[hi][3]];
              if (next === undefined) holes.splice(hi, 1);
              else if (next === 2002) {   // a tall window is narrow: at most 70 cm, around the same middle
                const [iw, large, dc] = holes[hi], nl = Math.min(large, 700), mid = dc - large / 2;
                holes[hi] = [iw, nl, mid + nl / 2, next];
              } else holes[hi] = [holes[hi][0], holes[hi][1], holes[hi][2], next];
            } else {
              const large = Math.min(1000, len * 0.6);
              holes.push([best, large, Math.max(large, Math.min(len, bs + large / 2)), 2001]);
            }
            w.model = { ...w.model, holes };
            this._wallDraw();
            return;
          }
          // a room tapped: a new name, or (no name) gone with the walls that are only its own
          if (w.mtool === "rooms") {
            if (e.type !== "pointerdown") return;
            const rooms = w.model.rooms || [], ri = rooms.findIndex((r) => { const p = afRoomPoly(w.model, r); return p && inPoly([mx, my], p); });
            if (ri < 0) return;
            const room = rooms[ri], name = prompt(t("Nome della stanza (lascia vuoto per cancellarla)"), room.name || "");
            if (name === null) return;
            const nm = name.trim();
            if (!nm) {
              if (!confirm(`${t("Cancellare la stanza")} ${room.name || ""} ${t("con i suoi muri?")}`)) return;
              const others = new Set(rooms.filter((_, i) => i !== ri).flatMap((r) => r.walls || []));
              const hidden = new Set([...(w.model.hidden || []), ...(room.walls || []).filter((i) => !others.has(i))]);
              w.model = { ...w.model, rooms: rooms.filter((_, i) => i !== ri), hidden: [...hidden] };
            } else if (nm !== room.name) {
              const fl = { ...(w.plan.walls?.floors || {}), ...(w.floors || {}) };
              w.floors = { ...(w.floors || {}), [nm]: fl[room.name] || w3dFloorKind(room.name) };   // the floor stays as it was
              w.model = { ...w.model, rooms: rooms.map((r, i) => (i === ri ? { ...r, name: nm } : r)) };
            }
            this._sig = ""; this._maybeRender();
            return;
          }
          // stairs, terraces and pergolas: boxes drawn by dragging; a corner dragged resizes them
          const rk = { stairs: "stairs", terrace: "terraces", pergola: "pergolas" }[w.mtool];
          if (rk && e.type !== "pointerdown" && w.stairDrag) {
            const { i, kx, ky } = w.stairDrag, st = [...w.model[rk][i]];
            st[kx] = Math.round(mx); st[ky] = Math.round(my);
            w.model = { ...w.model, [rk]: w.model[rk].map((v, j) => (j === i ? st : v)) };
            this._wallDraw(); return;
          }
          if (rk && e.type === "pointerdown") {
            let corner = null;
            (w.model[rk] || []).forEach(([x1, y1, x2, y2], i) => {
              for (const [cx, cy, kx, ky] of [[x1, y1, 0, 1], [x2, y1, 2, 1], [x2, y2, 2, 3], [x1, y2, 0, 3]]) {
                if (!corner && Math.hypot(mx - cx, my - cy) < near * 1.3) corner = { i, kx, ky };
              }
            });
            if (corner) { w.stairDrag = corner; w.dragStart = null; return; }
          }
          // a tap on one: stairs going up -> going down -> none; a terrace or a pergola goes
          if (rk && e.type === "pointerdown") {
            const all = w.model[rk] || [], hit = all.findIndex(([x1, y1, x2, y2]) => mx >= Math.min(x1, x2) && mx <= Math.max(x1, x2) && my >= Math.min(y1, y2) && my <= Math.max(y1, y2));
            if (hit >= 0) {   // stairs going up -> going down -> none
              w.model = { ...w.model, [rk]: rk === "pergolas" || all[hit][4] ? all.filter((_, i) => i !== hit) : all.map((st, i) => (i === hit ? [...st.slice(0, 4), 1] : st)) };
              w.dragStart = null; this._wallDraw(); return;
            }
          }
          // a fence: an end dragged moves it (longer, shorter, elsewhere); a stretch dragged moves it all;
          // a stretch tapped: a gate where it was tapped, tapped again: the stretch goes (see up())
          if (w.mtool === "fence") {
            const all = w.model.fences || [];
            if (e.type === "pointerdown") {
              let hit = null;
              all.forEach((f, i) => {
                if (hit) return;
                if (Math.hypot(mx - f[0], my - f[1]) < near * 1.2) hit = { i, mode: "a" };
                else if (Math.hypot(mx - f[2], my - f[3]) < near * 1.2) hit = { i, mode: "b" };
              });
              if (!hit) {
                const i = all.findIndex(([x1, y1, x2, y2]) => {
                  const dx = x2 - x1, dy = y2 - y1, L2 = dx * dx + dy * dy || 1, u = Math.max(0, Math.min(1, ((mx - x1) * dx + (my - y1) * dy) / L2));
                  return Math.hypot(mx - x1 - dx * u, my - y1 - dy * u) < near * 0.8;
                });
                if (i >= 0) hit = { i, mode: "mid" };
              }
              if (hit) { w.fenceDrag = { ...hit, start: [mx, my], orig: all[hit.i].slice(), moved: false }; w.dragStart = null; return; }
            } else if (w.fenceDrag) {
              const d = w.fenceDrag, f = d.orig.slice(), dx = mx - d.start[0], dy = my - d.start[1];
              if (Math.hypot(dx, dy) > near * 0.3) d.moved = true;
              if (!d.moved) return;
              // an end catches the corners and the other fences' ends nearby
              const others = [...w.model.walls, ...all.filter((_, j) => j !== d.i)].flatMap((v) => [[v[0], v[1]], [v[2], v[3]]]);
              const sn = ([x, y]) => { const p = others.map((q) => [q, Math.hypot(q[0] - x, q[1] - y)]).sort((p1, p2) => p1[1] - p2[1])[0]; return p && p[1] < near ? p[0].slice() : [Math.round(x), Math.round(y)]; };
              if (d.mode === "a") [f[0], f[1]] = sn([mx, my]);
              else if (d.mode === "b") [f[2], f[3]] = sn([mx, my]);
              else { f[0] = Math.round(f[0] + dx); f[1] = Math.round(f[1] + dy); f[2] = Math.round(f[2] + dx); f[3] = Math.round(f[3] + dy); }
              if (f[4] != null) { const L2 = Math.hypot(f[2] - f[0], f[3] - f[1]); f[4] = fenceGates(f).map(([p, k]) => [Math.max(W3D_GATE_W[k] / 2, Math.min(L2 - W3D_GATE_W[k] / 2, p)), k]); }   // the gates stay on it
              w.model = { ...w.model, fences: all.map((v, j) => (j === d.i ? f : v)) };
              this._wallDraw(); return;
            }
          }
          // a new wall, room or stairs: dragged; the ends catch the corners nearby and lie straight
          const ends = [...w.model.walls, ...(w.model.fences || [])].flatMap((v) => [[v[0], v[1]], [v[2], v[3]]]);
          const snap = ([x, y]) => { const p = ends.map((q) => [q, Math.hypot(q[0] - x, q[1] - y)]).sort((a, b) => a[1] - b[1])[0]; return p && p[1] < near ? p[0].slice() : [Math.round(x), Math.round(y)]; };
          // stairs go exactly where they are drawn; walls and rooms catch the corners nearby
          const sn = rk ? (p) => p.map(Math.round) : snap;
          if (e.type === "pointerdown") w.dragStart = sn([mx, my]);
          if (!w.dragStart) return;
          let end = sn([mx, my]);
          if (w.mtool === "wall" || w.mtool === "fence") {
            const [sx, sy] = w.dragStart;
            if (Math.abs(end[1] - sy) < Math.abs(end[0] - sx) * 0.2) end[1] = sy; else if (Math.abs(end[0] - sx) < Math.abs(end[1] - sy) * 0.2) end[0] = sx;
          }
          w.draft = { kind: w.mtool, a: w.dragStart, b: end };
          this._wallDraw();
          return;
        }
        if (w.model) {   // the project: a tap on one of its walls takes it away (or puts it back)
          if (e.type !== "pointerdown") return;
          const r = c.getBoundingClientRect(), f = c._fit, fit = w.fit;
          const mx = ((e.clientX - r.left - f.ox) / f.k - fit.x0) / fit.kx, my = ((e.clientY - r.top - f.oy) / f.k - fit.y0) / fit.ky;
          // near a point where walls meet: a column there (or not)
          const near = 12 / f.k / fit.kx;
          const ends = w.model.walls.flatMap((v) => [[v[0], v[1]], [v[2], v[3]]]);
          const jn = ends.filter(([x, y]) => ends.filter(([x2, y2]) => x2 === x && y2 === y).length >= 2)
            .map(([x, y]) => ({ x, y, d: Math.hypot(mx - x, my - y) })).sort((p, q) => p.d - q.d)[0];
          if (jn && jn.d < near * 0.8) {
            const cols = (w.model.columns || []).filter(([x, y]) => !(x === jn.x && y === jn.y));
            if (cols.length === (w.model.columns || []).length) cols.push([jn.x, jn.y]);
            w.model = { ...w.model, columns: cols };
            this._wallDraw();
            return;
          }
          let best = -1, bd = Infinity;
          const hid0 = new Set(w.model.hidden || []);
          w.model.walls.forEach(([x1, y1, x2, y2, th], i) => {
            const dx = x2 - x1, dy = y2 - y1, L2 = dx * dx + dy * dy || 1;
            const s = Math.max(0, Math.min(1, ((mx - x1) * dx + (my - y1) * dy) / L2));
            // a wall taken away counts a bit farther: a wall drawn over it is the one tapped
            const d = Math.hypot(mx - x1 - dx * s, my - y1 - dy * s) - th / 2 + (hid0.has(i) ? near * 0.7 : 0);
            if (d < bd) { bd = d; best = i; }
          });
          if (best < 0 || bd > 12 / f.k / fit.kx) return;   // within about 12 px of a wall
          // each tap: wall -> glass wall -> no wall -> wall
          const hid = new Set(w.model.hidden || []), gl2 = new Set(w.model.glass || []);
          if (hid.has(best)) hid.delete(best);
          else if (gl2.has(best)) { gl2.delete(best); hid.add(best); }
          else gl2.add(best);
          w.model = { ...w.model, hidden: [...hid], glass: [...gl2] };
          this._wallDraw();
          return;
        }
        const r = c.getBoundingClientRect(), f = c._fit;
        const gx = (e.clientX - r.left - f.ox) / f.k, gy = (e.clientY - r.top - f.oy) / f.k;
        const pts = [[gx, gy]];
        if (last) { const n = Math.ceil(Math.hypot(gx - last[0], gy - last[1])); for (let i = 1; i < n; i++) pts.push([last[0] + (gx - last[0]) * i / n, last[1] + (gy - last[1]) * i / n]); }
        last = [gx, gy];
        const { w: W, h: H } = w.base, R = w.size, v = w.tool === "add" ? 1 : w.tool === "del" ? 2 : 0;
        if (w.tool === "add") {   // a wall is straight: from where the finger went down to where it is
          if (e.type === "pointerdown") { w.lineStart = [gx, gy]; w.lineSnap = w.edits.slice(); }
          if (!w.lineStart) return;
          let [x0, y0] = w.lineStart, ex = gx - x0, ey = gy - y0;
          // nearly horizontal or vertical: exactly so
          if (Math.abs(ey) < Math.abs(ex) * 0.2) ey = 0; else if (Math.abs(ex) < Math.abs(ey) * 0.2) ex = 0;
          w.edits.set(w.lineSnap);
          const n = Math.max(1, Math.ceil(Math.hypot(ex, ey)));
          for (let i = 0; i <= n; i++) {
            const px = x0 + ex * i / n, py = y0 + ey * i / n;
            for (let dy = -R; dy <= R; dy++) for (let dx = -R; dx <= R; dx++) {
              if (dx * dx + dy * dy > R * R + 0.5) continue;
              const x = Math.floor(px) + dx, y = Math.floor(py) + dy;
              if (x >= 0 && y >= 0 && x < W && y < H) w.edits[y * W + x] = 1;
            }
          }
          this._wallDraw();
          return;
        }
        if (w.tool === "pick") {   // tap on a wall: its colour is the walls' colour
          const x = Math.floor(gx), y = Math.floor(gy);
          if (x < 0 || y < 0 || x >= W || y >= H) return;
          const i = (y * W + x) * 3, rgb = w.base.rgb;
          w.color = [Math.round(rgb[i]), Math.round(rgb[i + 1]), Math.round(rgb[i + 2])];
          w.tool = "add"; down = false; this._dragging = false;
          w3dAuto(w.plan.image, w).then((b) => { w.base = b; this._sig = ""; this._maybeRender(); });
          return;
        }
        for (const [px, py] of pts) for (let dy = -R; dy <= R; dy++) for (let dx = -R; dx <= R; dx++) {
          if (dx * dx + dy * dy > R * R + 0.5) continue;
          const x = Math.floor(px) + dx, y = Math.floor(py) + dy;
          if (x >= 0 && y >= 0 && x < W && y < H) w.edits[y * W + x] = v;
        }
        this._wallDraw();
      };
      c.addEventListener("pointerdown", (e) => {
        const w = this._wallEdit;
        // what it was before this touch, for "Indietro"
        if (w) {
          this._wSnap(w);
        }
        c.setPointerCapture(e.pointerId); down = true; last = null; this._dragging = true; paint(e);
      });
      c.addEventListener("pointermove", (e) => { if (down) paint(e); });
      const up = () => {
        down = false; last = null; this._dragging = false;
        const w = this._wallEdit;
        if (w) { w.lineStart = null; w.lineSnap = null; w.dragStart = null; w.stairDrag = null; }
        if (w?.fenceDrag) {   // a fence tapped (not dragged): a gate where it was tapped; tapped again: it goes
          const d = w.fenceDrag; w.fenceDrag = null;
          if (!d.moved && d.mode === "mid") {
            const all = w.model.fences || [], f = all[d.i].slice(), [x1, y1, x2, y2] = f, L = Math.hypot(x2 - x1, y2 - y1) || 1;
            const mode = w.fmode || "type", u = ((d.start[0] - x1) * (x2 - x1) + (d.start[1] - y1) * (y2 - y1)) / L;
            if (mode === "del") w.model = { ...w.model, fences: all.filter((_, j) => j !== d.i) };
            else {
              if (mode === "type") f[5] = ((f[5] || 0) + 1) % W3D_FENCES.length;
              else {   // a gate: tapped on one, it goes; elsewhere, a new one there (if it fits)
                const kind = mode === "car" ? 1 : 0, gw = W3D_GATE_W[kind];
                let gates = fenceGates(f).map((g2) => g2.slice());
                const on = gates.findIndex(([p, k]) => Math.abs(u - p) < W3D_GATE_W[k] / 2);
                if (on >= 0) gates.splice(on, 1);
                else if (L > gw + 200) {
                  const p = Math.round(Math.max(gw / 2, Math.min(L - gw / 2, u)));
                  if (!gates.some(([q, k]) => Math.abs(p - q) < (gw + W3D_GATE_W[k]) / 2)) gates.push([p, kind]);
                }
                f[4] = gates.length ? gates : null;
              }
              w.model = { ...w.model, fences: all.map((v, j) => (j === d.i ? f : v)) };
            }
          }
          this._wallDraw(); this._sig = ""; this._maybeRender();
        }
        if (w?.draft) {   // the new wall or room goes into the project
          const { kind, a: [x1, y1], b: [x2, y2] } = w.draft;
          w.draft = null;
          const walls = w.model.walls.slice(), rooms = w.model.rooms.slice();
          if (kind === "wall" && Math.hypot(x2 - x1, y2 - y1) > 300) walls.push([x1, y1, x2, y2, 150]);
          if (kind === "fence" && Math.hypot(x2 - x1, y2 - y1) > 300) w.model = { ...w.model, fences: [...(w.model.fences || []), [x1, y1, x2, y2]] };
          const rk2 = { stairs: "stairs", terrace: "terraces", pergola: "pergolas" }[kind];
          if (rk2 && Math.abs(x2 - x1) > 400 && Math.abs(y2 - y1) > 400) w.model = { ...w.model, [rk2]: [...(w.model[rk2] || []), [x1, y1, x2, y2]] };
          if (kind === "room" && Math.abs(x2 - x1) > 500 && Math.abs(y2 - y1) > 500) {
            const name = prompt(t("Nome della stanza"), t("Stanza")) || t("Stanza");
            const i = walls.length;
            walls.push([x1, y1, x2, y1, 150], [x2, y1, x2, y2, 150], [x2, y2, x1, y2, 150], [x1, y2, x1, y1, 150]);
            rooms.push({ name, walls: [i, i + 1, i + 2, i + 3], h: rooms[0]?.h || 2700 });
          }
          w.model = { ...w.model, walls, rooms };
          this._sig = ""; this._maybeRender();
        }
        // the "Indietro" button comes alive after the first touch; the 3D below follows
        const u = this.shadowRoot.querySelector("[data-wundo]");
        if (u) u.disabled = !w?.undo?.length;
        if (w && this.shadowRoot.querySelector(".wprev3")) { this._sig = ""; this._maybeRender(); }
      };
      c.addEventListener("pointerup", up); c.addEventListener("pointercancel", up);
    }
    host.prepend(this._weCanvas);
    requestAnimationFrame(() => this._wallDraw());
  }

  _wallDraw() {
    const we = this._wallEdit, c = this._weCanvas;
    if (!we || !c?.parentElement) return;
    const r = c.parentElement.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1);
    if (!r.width || !r.height) return;
    c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr);
    const { img, w, h, auto } = we.base;
    const k = Math.min(r.width / w, r.height / h);
    c._fit = { k, ox: (r.width - w * k) / 2, oy: (r.height - h * k) / 2 };
    const g = c.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, r.width, r.height);
    g.globalAlpha = we.model ? 0.8 : 0.55;
    g.drawImage(img, c._fit.ox, c._fit.oy, w * k, h * k);
    g.globalAlpha = 1;
    if (we.clean?.some((v) => v)) {
      g.fillStyle = `rgba(${we.base.floor.join(",")}, ${we.model ? 0.8 : 0.55})`;
      for (let i = 0; i < w * h; i++) if (we.clean[i]) { const x = i % w; g.fillRect(c._fit.ox + x * k, c._fit.oy + ((i - x) / w) * k, k + 0.6, k + 0.6); }
    }
    const o = new ImageData(w, h);
    for (let i = 0; i < w * h; i++) {
      const e = we.edits[i];
      const col = e === 1 ? [46, 160, 67, 230] : e === 2 ? (auto[i] ? [229, 57, 53, 150] : null) : auto[i] ? [30, 110, 235, 210] : null;
      if (col) o.data.set(col, i * 4);
    }
    const tmp = document.createElement("canvas"); tmp.width = w; tmp.height = h;
    tmp.getContext("2d").putImageData(o, 0, 0);
    g.imageSmoothingEnabled = false;
    if (!we.model) { g.drawImage(tmp, c._fit.ox, c._fit.oy, w * k, h * k); return; }
    // the project: its walls (and holes) where they fall on the picture
    const f = we.fit, P = (x, y) => [c._fit.ox + (f.x0 + x * f.kx) * k, c._fit.oy + (f.y0 + y * f.ky) * k];
    g.lineCap = "butt";
    const hid = new Set(we.model.hidden || []), gls = new Set(we.model.glass || []);
    we.model.walls.forEach(([x1, y1, x2, y2, th], i) => {
      const off = hid.has(i), gw = gls.has(i);   // taken away: dashed; glass: light blue
      g.setLineDash(off ? [6, 6] : []);
      g.strokeStyle = off ? "rgba(120, 120, 120, .8)" : gw ? "rgba(178, 235, 242, .95)" : "rgba(46, 160, 67, .85)";
      g.lineWidth = Math.max(2, th * f.kx * k * (off ? 0.5 : 1));
      g.beginPath(); g.moveTo(...P(x1, y1)); g.lineTo(...P(x2, y2)); g.stroke();
    });
    g.setLineDash([]);
    (we.model?.stairs || []).forEach(([x1, y1, x2, y2, down]) => {   // stairs: a box with its steps (dark: going down)
      const [a, b] = [P(x1, y1), P(x2, y2)], horiz = Math.abs(x2 - x1) >= Math.abs(y2 - y1);
      const n = Math.max(3, Math.round(Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1)) / 280));
      g.fillStyle = down ? "rgba(60,60,60,.45)" : "rgba(255,152,0,.18)"; g.fillRect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]));
      g.strokeStyle = "#ff9800"; g.lineWidth = 1.5; g.strokeRect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]));
      g.beginPath();
      for (let i = 1; i < n; i++) { const q = i / n; if (horiz) { const x = a[0] + (b[0] - a[0]) * q; g.moveTo(x, a[1]); g.lineTo(x, b[1]); } else { const y = a[1] + (b[1] - a[1]) * q; g.moveTo(a[0], y); g.lineTo(b[0], y); } }
      g.stroke();
      if (we.mtool === "stairs") {   // the corners to drag
        g.fillStyle = "#fff"; g.strokeStyle = "#ff9800"; g.lineWidth = 2;
        for (const [px, py] of [a, [b[0], a[1]], b, [a[0], b[1]]]) { g.fillRect(px - 5, py - 5, 10, 10); g.strokeRect(px - 5, py - 5, 10, 10); }
      }
    });
    for (const [key, fill, line, tool] of [["terraces", "rgba(139,94,60,.22)", "#8d6e63", "terrace"], ["pergolas", "rgba(120,144,156,.15)", "#607d8b", "pergola"]]) {
      (we.model?.[key] || []).forEach(([x1, y1, x2, y2, wall]) => {   // a terrace with a low wall: a thick edge
        const [a, b] = [P(x1, y1), P(x2, y2)], X = Math.min(a[0], b[0]), Y = Math.min(a[1], b[1]), Wd = Math.abs(b[0] - a[0]), Hd = Math.abs(b[1] - a[1]);
        g.fillStyle = fill; g.fillRect(X, Y, Wd, Hd); g.strokeStyle = line; g.lineWidth = wall ? 6 : 2; g.strokeRect(X, Y, Wd, Hd);
        if (key === "pergolas") { g.beginPath(); const n = Math.max(2, Math.round(Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1)) / 400)); for (let i = 1; i < n; i++) { if (Wd >= Hd) { const x = X + Wd * i / n; g.moveTo(x, Y); g.lineTo(x, Y + Hd); } else { const y = Y + Hd * i / n; g.moveTo(X, y); g.lineTo(X + Wd, y); } } g.stroke(); }
        if (key === "terraces" && Wd > 50 && Hd > 24) {   // what its edge is, written in it
          g.font = "600 13px sans-serif"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillStyle = "#5d4037";
          g.fillText(t(wall ? "Muretto" : "Ringhiera"), X + Wd / 2, Y + Hd / 2);
        }
        if (we.mtool === tool) { g.fillStyle = "#fff"; for (const [px, py] of [a, [b[0], a[1]], b, [a[0], b[1]]]) { g.fillRect(px - 5, py - 5, 10, 10); g.strokeRect(px - 5, py - 5, 10, 10); } }
      });
    }
    (we.model?.fences || []).forEach((fv) => {   // a fence: a line in its type's colour, its ends, its gates
      const [x1, y1, x2, y2] = fv, ty = fv[5] || 0, [a, b] = [P(x1, y1), P(x2, y2)];
      g.strokeStyle = W3D_FENCES[ty][1]; g.lineWidth = ty === 2 ? 4 : 3; g.setLineDash(ty === 2 ? [] : [10, 5]); g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.stroke(); g.setLineDash([]);
      const L = Math.hypot(x2 - x1, y2 - y1) || 1, ux = (x2 - x1) / L, uy = (y2 - y1) / L;
      for (const [p, k] of fenceGates(fv)) {   // a gate: brown; for the car: darker and wider
        const hw = W3D_GATE_W[k] / 2;
        g.strokeStyle = k ? "#4e342e" : "#a1887f"; g.lineWidth = k ? 9 : 7;
        g.beginPath(); g.moveTo(...P(x1 + ux * (p - hw), y1 + uy * (p - hw))); g.lineTo(...P(x1 + ux * (p + hw), y1 + uy * (p + hw))); g.stroke();
      }
      const edit = we.mtool === "fence";
      g.fillStyle = edit ? "#fff" : "#33691e"; g.strokeStyle = "#33691e"; g.lineWidth = 2;
      for (const [px, py] of [a, b]) { g.beginPath(); g.arc(px, py, edit ? 6 : 4, 0, Math.PI * 2); g.fill(); if (edit) g.stroke(); }
    });
    if (we.draft) {
      const [x1, y1] = we.draft.a, [x2, y2] = we.draft.b;
      g.strokeStyle = "#ff9800"; g.lineWidth = Math.max(3, 150 * f.kx * k); g.setLineDash([8, 6]);
      g.beginPath();
      if (we.draft.kind === "wall" || we.draft.kind === "fence") { g.moveTo(...P(x1, y1)); g.lineTo(...P(x2, y2)); }
      else { const [a, b] = [P(x1, y1), P(x2, y2)]; g.rect(a[0], a[1], b[0] - a[0], b[1] - a[1]); }
      g.stroke(); g.setLineDash([]);
    }
    (we.model.columns || []).forEach(([x, y]) => {
      const [px, py] = P(x, y), r = Math.max(5, 160 * f.kx * k);
      g.fillStyle = "#ff9800"; g.fillRect(px - r, py - r, 2 * r, 2 * r);
    });
    we.model.holes.forEach(([iw, large, dc, kind]) => {
      const v = we.model.walls[iw]; if (!v || hid.has(iw) || gls.has(iw)) return;
      const L = Math.hypot(v[2] - v[0], v[3] - v[1]) || 1, ux = (v[2] - v[0]) / L, uy = (v[3] - v[1]) / L;
      g.strokeStyle = W3D_HOLE[kind]?.[1] || "#9e9e9e"; g.lineWidth = Math.max(3, v[4] * f.kx * k);
      g.beginPath(); g.moveTo(...P(v[0] + ux * (dc - large), v[1] + uy * (dc - large))); g.lineTo(...P(v[0] + ux * dc, v[1] + uy * dc)); g.stroke();
    });
  }

  // shrink the picture (max 1800 px, JPEG) so it fits HA's storage
  async _readPlanImage(file) {
    const url = await new Promise((ok, ko) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = ko; r.readAsDataURL(file); });
    const img = await new Promise((ok, ko) => { const i = new Image(); i.onload = () => ok(i); i.onerror = ko; i.src = url; });
    const k = Math.min(1, 1800 / Math.max(img.width, img.height));
    const c = document.createElement("canvas");
    c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
    const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height);
    return c.toDataURL("image/jpeg", 0.82);
  }

  // new floors in the plan draft (the edit mode opens): from a project or blank
  _addPlans(list) {
    if (!this._planEdit) { this._planEdit = true; this._planDraft = JSON.parse(JSON.stringify(this._plans || [])); }
    list.forEach(({ name, image, model, fit }) => {
      const n = this._planDraft.length + 1;
      this._planDraft.push({ id: `p${Date.now()}${n}`, name: name || `${t("Piano")} ${n}`, image, zones: {}, walls: { model, fit } });
    });
    this._planIdx = this._planDraft.length - 1;
    this._sig = ""; this._maybeRender();
  }

  _wirePlan(root) {
    root.querySelectorAll("[data-planproj]").forEach((inp) => inp.addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      try {
        let found = [];
        if (/\.sh3d$/i.test(file.name)) {
          const buf = await file.arrayBuffer(), names = await shLevels(buf);
          // every level becomes a floor (the empty ones, e.g. the roof, are left out)
          for (let i = 0; i < Math.max(1, names.length); i++) {
            try { found.push({ name: names[i], model: await shParse(buf, () => i) }); } catch (err) { /* a level without walls */ }
          }
        } else found = [{ name: "", model: afParse(await file.text()) }];
        if (!found.length) throw new Error("no walls");
        this._addPlans(found.map(({ name, model }) => ({ name, model, ...planSheet(model) })));
        this._toast(`${t("Progetto importato")}: ${found.length} ${t(found.length === 1 ? "piano" : "piani")}, ${found.reduce((n, f) => n + f.model.walls.length, 0)} ${t("muri")}`);
      } catch (err) { this._toast(t("File del progetto non valido")); }
    }));
    root.querySelectorAll("[data-planblank]").forEach((el) => el.addEventListener("click", () => {
      // a sheet 20 x 14 m with a 1 m grid: walls and rooms are drawn in the Casa editor
      const model = { walls: [], holes: [], rooms: [] };
      this._addPlans([{ model, ...planSheet(model, [0, 0, 20000, 14000]) }]);
      this._toast(t("Salva, poi disegna muri e stanze da Casa 3D con la matita"));
    }));
    root.querySelector("[data-planfile]")?.addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      try {
        const image = await this._readPlanImage(file);
        if (!this._planEdit) { this._planEdit = true; this._planDraft = JSON.parse(JSON.stringify(this._plans || [])); }
        const n = this._planDraft.length + 1;
        this._planDraft.push({ id: `p${Date.now()}`, name: `${t("Piano")} ${n}`, image, zones: {} });
        this._planIdx = this._planDraft.length - 1;
      } catch (err) { this._toast(t("Immagine non valida")); }
      this._sig = ""; this._maybeRender();
    });
    root.querySelectorAll("[data-plan]").forEach((el) => el.addEventListener("click", async () => {
      const w = this._wallEdit, to = Number(el.dataset.plan);
      if (w && to !== w.idx) {
        if ((w.undo?.length || w.zones || w.dirs) && !confirm(t("Le modifiche a questo piano non sono salvate: cambiare piano e perderle?"))) return;
        const prev = w.preview, tab = w.tab;
        this._planIdx = to; this._savePlanView();
        await this._wallStart();
        if (this._wallEdit) Object.assign(this._wallEdit, { preview: prev, tab });
        this._sig = ""; this._maybeRender();
        return;
      }
      this._planIdx = to; this._savePlanView(); this._sig = ""; this._maybeRender();
    }));
    const we = root.querySelector(".pl-we");
    if (we && this._wallEdit) this._wallMount(we);
    // everything drawn or erased by hand goes: back to the walls found in the picture
    root.querySelector("[data-wreset]")?.addEventListener("click", () => {
      const w = this._wallEdit;
      this._wSnap(w);
      w.edits = new Uint8Array(w.edits.length);
      this._sig = ""; this._maybeRender();
    });
    root.querySelectorAll("[data-wtab]").forEach((el) => el.addEventListener("click", () => {
      const we2 = this._wallEdit; we2.tab = el.dataset.wtab; we2.preview = we2.tab !== "walls"; this._sig = ""; this._maybeRender();
    }));
    root.querySelector("[data-wp3]")?.addEventListener("click", () => {
      try { localStorage.setItem("inim-panel-wprev", localStorage.getItem("inim-panel-wprev") === "0" ? "1" : "0"); } catch (e) { /* no storage */ }
      this._sig = ""; this._maybeRender();
    });
    root.querySelector("[data-wundo]")?.addEventListener("click", () => {
      const w = this._wallEdit, u = w?.undo?.pop();
      if (!u) return;
      Object.assign(w, u);
      this._sig = ""; this._maybeRender();
    });
    root.querySelectorAll("[data-wpane]").forEach((el) => el.addEventListener("click", () => {
      const we2 = this._wallEdit; we2.pane = we2.pane === el.dataset.wpane ? null : el.dataset.wpane;
      this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-wcolor]").forEach((el) => el.addEventListener("click", () => {
      this._wSnap();
      (this._wallEdit.colors ||= {})[el.dataset.wcolor] = el.dataset.c.split(",").map(Number);
      this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-wfacade]").forEach((el) => el.addEventListener("click", () => {
      this._wSnap();
      this._wallEdit.facade = el.dataset.wfacade.split(",").map(Number);
      this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-wfloor]").forEach((el) => el.addEventListener("change", () => {
      this._wSnap();
      (this._wallEdit.floors ||= {})[el.dataset.wfloor] = el.value;
      this._sig = ""; this._maybeRender();
    }));
    // a sensor sent to another floor (it goes there on Salva, in the middle) or added to this one
    root.querySelectorAll("[data-wzfloor]").forEach((el) => el.addEventListener("change", () => {
      const we2 = this._wallEdit, id = el.dataset.wzfloor, to = Number(el.value);
      if (to === we2.idx) return;
      this._wSnap(we2);
      we2.zones = { ...(we2.zones || we2.plan.zones || {}) }; delete we2.zones[id];
      we2.moves = { ...(we2.moves || {}), [id]: to };
      this._toast(`${t("Va su")} ${this._plans?.[to]?.name || ""} ${t("quando salvi")}`);
      this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-wzadd]").forEach((el) => el.addEventListener("click", () => {
      const we2 = this._wallEdit, id = el.dataset.wzadd;
      this._wSnap(we2);
      we2.zones = { ...(we2.zones || we2.plan.zones || {}), [id]: [50, 50] };
      if (we2.moves?.[id] !== undefined) { we2.moves = { ...we2.moves }; delete we2.moves[id]; }
      this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-wkind]").forEach((el) => el.addEventListener("change", () => {
      const we2 = this._wallEdit; this._wSnap(we2);
      (we2.kinds ||= {})[el.dataset.wkind] = el.value;
      this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-whot]").forEach((el) => el.addEventListener("change", () => {
      this._wSnap();
      const hot = this._wallEdit.hot;
      if (el.checked) hot.add(el.dataset.whot); else hot.delete(el.dataset.whot);
      const sm = el.closest("details")?.querySelector("summary .muted");
      const n = [...root.querySelectorAll("[data-whot]")].filter((x) => x.checked).length;
      if (sm) sm.textContent = sm.textContent.replace(/^\d+/, String(n));
    }));
    root.querySelectorAll("[data-wmtool]").forEach((el) => el.addEventListener("click", () => { this._wallEdit.mtool = el.dataset.wmtool; this._sig = ""; this._maybeRender(); }));
    root.querySelectorAll("[data-wtool]").forEach((el) => el.addEventListener("click", () => { this._wallEdit.tool = el.dataset.wtool; this._sig = ""; this._maybeRender(); }));
    root.querySelectorAll("[data-wfmode]").forEach((el) => el.addEventListener("click", () => { this._wallEdit.fmode = el.dataset.wfmode; this._sig = ""; this._maybeRender(); }));
    root.querySelectorAll("[data-wsize]").forEach((el) => el.addEventListener("click", () => { this._wallEdit.size = Number(el.dataset.wsize); this._sig = ""; this._maybeRender(); }));
    root.querySelector("[data-wsens]")?.addEventListener("change", async (e) => {
      const we2 = this._wallEdit;
      if (we2.color) we2.tol = Number(e.target.value); else we2.sens = Number(e.target.value);
      we2.base = await w3dAuto(we2.plan.image, we2);
      this._sig = ""; this._maybeRender();
    });
    root.querySelector("[data-wimport]")?.addEventListener("change", async (e) => {
      const file = e.target.files?.[0], we2 = this._wallEdit;
      if (!file || !we2) return;
      this._wSnap(we2);
      try {
        we2.model = /\.sh3d$/i.test(file.name) ? await shParse(await file.arrayBuffer(), (names) => {
          const v = prompt(`${t("Quale piano importare?")}\n${names.map((n, i) => `${i + 1}. ${n}`).join("\n")}`, "1");
          return Math.max(0, Math.min(names.length - 1, (parseInt(v, 10) || 1) - 1));
        }) : afParse(await file.text());
        we2.fit = afFit(we2.model, we2.base);
        this._toast(`${t("Progetto importato")}: ${we2.model.walls.length} ${t("muri")}`);
      } catch (err) { this._toast(t("File del progetto non valido")); }
      this._sig = ""; this._maybeRender();
    });
    root.querySelector("[data-wtomodel]")?.addEventListener("click", () => {
      const we2 = this._wallEdit;
      const r = imgModel(we2.base, we2.edits);
      if (!r.model.walls.length) { this._toast(t("Nessun muro trovato")); return; }
      this._wSnap(we2);
      we2.model = r.model; we2.fit = r.fit; we2.mtool = "open";
      this._toast(`${t("Progetto pronto")}: ${r.model.walls.length} ${t("muri")}`);
      this._sig = ""; this._maybeRender();
    });
    root.querySelector("[data-wnomodel]")?.addEventListener("click", () => { const we2 = this._wallEdit; this._wSnap(we2); we2.model = null; we2.fit = null; this._sig = ""; this._maybeRender(); });
    root.querySelectorAll("[data-wfit]").forEach((el) => el.addEventListener("click", () => {
      this._wSnap();
      const we2 = this._wallEdit, f2 = we2.fit, d = el.dataset.wfit;
      if (d === "auto") we2.fit = afFit(we2.model, we2.base);
      else if (d === "l") f2.x0 -= 0.5; else if (d === "r") f2.x0 += 0.5; else if (d === "u") f2.y0 -= 0.5; else if (d === "d") f2.y0 += 0.5;
      else {   // bigger/smaller around the project's centre
        const X = we2.model.walls.flatMap((v) => [v[0], v[2]]), Y = we2.model.walls.flatMap((v) => [v[1], v[3]]);
        const mx = (Math.min(...X) + Math.max(...X)) / 2, my = (Math.min(...Y) + Math.max(...Y)) / 2, k = d === "in" ? 1.01 : 1 / 1.01;
        const cx = f2.x0 + mx * f2.kx, cy = f2.y0 + my * f2.ky;
        f2.kx *= k; f2.ky *= k; f2.x0 = cx - mx * f2.kx; f2.y0 = cy - my * f2.ky;
      }
      this._wallDraw();
    }));
    root.querySelector("[data-wnocolor]")?.addEventListener("click", async () => {
      const we2 = this._wallEdit; we2.color = null;
      we2.base = await w3dAuto(we2.plan.image, we2);
      this._sig = ""; this._maybeRender();
    });
    root.querySelectorAll("[data-wact]").forEach((el) => el.addEventListener("click", async () => {
      const we2 = this._wallEdit;
      if (el.dataset.wact === "save") {
        const draft2 = this._wallDraft(), kinds2 = draft2.walls?.kinds || {};
        const plans2 = (this._plans || []).map((pl, i) => {
          if (i === we2.idx) return draft2;
          // the sensors sent to this floor: in the middle, with their kind of beam
          const ids = Object.entries(we2.moves || {}).filter(([, to]) => to === i).map(([id]) => id);
          if (!ids.length) return pl;
          const zones = { ...(pl.zones || {}) }, kinds = { ...(pl.walls?.kinds || {}) };
          ids.forEach((id) => { zones[id] ||= [50, 50]; if (kinds2[id]) kinds[id] = kinds2[id]; });
          return { ...pl, zones, walls: { ...(pl.walls || {}), ...(Object.keys(kinds).length ? { kinds } : {}) } };
        });
        try {
          await this._hass.connection.sendMessagePromise({ type: "inim_alarm/floorplans_set", entry_id: this._p.entry_id, plans: plans2 });
          this._plans = plans2;
          this._toast(t("Muri salvati"));
        } catch (err) { this._toast(`${t("Muri non salvati")}: ${err?.message || ""}`); return; }
      }
      this._wallEdit = null; this._sig = ""; this._maybeRender();
    }));
    // preview: a detector's fan turns where its handle is dragged
    root.querySelectorAll("[data-fanrot]").forEach((el) => el.addEventListener("pointerdown", (e) => {
      e.preventDefault(); e.stopPropagation();
      const id = el.dataset.fanrot, we2 = this._wallEdit, pl = this._wallDraft(), [zx, zy] = pl.zones[id];
      this._wSnap(we2);
      el.setPointerCapture(e.pointerId); this._dragging = true;
      const move = (ev) => {
        const p = this._w3?.toPlan(ev.clientX, ev.clientY, true);
        if (!p) return;
        const a = this._w3.data.aspect, dx = (p[0] - zx) / 100, dz = (p[1] - zy) / 100 * a;
        // the handle sits at the end of the fan: its distance is how far the detector sees
        const m = Math.hypot(dx, dz) / this._w3.metre;
        we2.dirs = { ...(we2.dirs || {}), [id]: Math.round(Math.atan2(dz, dx) * 180 / Math.PI) };
        we2.ranges = { ...(we2.ranges || {}), [id]: Math.max(1, Math.min(20, Math.round(m * 2) / 2)) };
        const d = this._wallDraft();
        this._w3._fans(this._fanList(d, d.walls.dirs, d.walls.ranges)); this._w3.fanKey = null; this._w3.draw();
        el.title = `${we2.ranges[id]} m`;
      };
      const up = () => {
        el.removeEventListener("pointermove", move); el.removeEventListener("pointerup", up);
        this._dragging = false; this._sig = ""; this._maybeRender();
      };
      el.addEventListener("pointermove", move); el.addEventListener("pointerup", up);
    }));
    // preview: a sensor dragged on the 3D goes where the finger leaves it
    root.querySelectorAll("[data-p3drag]").forEach((el) => el.addEventListener("pointerdown", (e) => {
      e.preventDefault(); e.stopPropagation();
      const id = el.dataset.p3drag, we2 = this._wallEdit;
      this._wSnap(we2);
      el.setPointerCapture(e.pointerId); this._dragging = true;
      const move = (ev) => {
        const p = this._w3?.toPlan(ev.clientX, ev.clientY);
        if (!p) return;
        el.style.left = `${p[0]}%`; el.style.top = `${p[1]}%`;
        this._w3.draw();
      };
      const up = (ev) => {
        el.removeEventListener("pointermove", move); el.removeEventListener("pointerup", up);
        this._dragging = false;
        const p = this._w3?.toPlan(ev.clientX, ev.clientY);
        if (p && p[0] >= 0 && p[0] <= 100 && p[1] >= 0 && p[1] <= 100) {
          we2.zones = { ...(we2.zones || this._wallDraft().zones), [id]: p };
        }
        this._sig = ""; this._maybeRender();
      };
      el.addEventListener("pointermove", move); el.addEventListener("pointerup", up);
    }));
    const w3 = root.querySelector(".pl-w3");
    if (w3) {
      this._w3 ||= new Walls3D();
      this._w3.tall = Boolean(this._wallsTall);
      const pl = this._wallEdit ? this._wallDraft() : (this._plans || [])[this._planIdx];
      if (!this._w3.ok) w3.innerHTML = `<div class="muted">${t("Il 3D non è supportato da questo browser.")}</div>`;
      else if (pl) {
        const hotZ = this._hotZones(pl), on = (id) => this._s(id)?.state === "on";
        const open = new Set((this._p?.zones || []).filter((z) => on(z.alarm_memory)
          || (hotZ.has(z.state) && on(z.state) && !on(z.bypass))).map((z) => z.state));
        this._w3.mount(w3, pl, Object.entries(pl.zones || {}).filter(([id]) => open.has(id)).map(([, xy]) => xy),
          this._fanList(pl, pl.walls?.dirs, pl.walls?.ranges));
      }
    }
    const stage = root.querySelector(".pl-3d .stage");
    if (stage) {
      // one finger (or the mouse): turn; two fingers: pinch to zoom; mouse wheel: zoom
      const area = root.querySelector(".pl-3d");
      const pts = new Map();
      let r0 = 0, x0 = 0, d0 = 0, z0 = 1, moved = false;
      const zoom = (z) => { this._zoom3d = Math.max(.5, Math.min(3.5, z)); stage.style.setProperty("--zoom", this._zoom3d); this._savePlanView(); };
      const dist = () => { const [a, b] = [...pts.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
      area.addEventListener("pointerdown", (e) => {
        pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (pts.size === 1) { x0 = e.clientX; r0 = this._rot3d ?? -28; moved = false; }
        if (pts.size === 2) { d0 = dist(); z0 = this._zoom3d ?? 1; moved = true; }
      });
      area.addEventListener("pointermove", (e) => {
        if (!pts.has(e.pointerId)) return;
        pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (pts.size >= 2) { if (d0) zoom(z0 * dist() / d0); return; }
        const dx = e.clientX - x0;
        if (Math.abs(dx) > 4) moved = true;
        this._rot3d = Math.max(-80, Math.min(80, r0 + dx / 4));
        stage.style.setProperty("--rz", `${this._rot3d}deg`);
      });
      ["pointerup", "pointercancel"].forEach((ev) => area.addEventListener(ev, (e) => { pts.delete(e.pointerId); d0 = 0; if (moved) this._savePlanView(); }));
      area.addEventListener("wheel", (e) => { e.preventDefault(); zoom((this._zoom3d ?? 1) * (e.deltaY < 0 ? 1.1 : 1 / 1.1)); }, { passive: false });
      // tap a floor: it comes forward, the others fade; again: back to all floors
      root.querySelectorAll("[data-plan3d]").forEach((el) => el.addEventListener("click", (e) => {
        if (moved || e.target.closest(".pdot")) return;
        const i = Number(el.dataset.plan3d);
        this._focus3d = this._focus3d === i ? null : i;
        this._savePlanView(); this._sig = ""; this._maybeRender();
      }));
      root.querySelector("[data-back3d]")?.addEventListener("click", () => { this._focus3d = null; this._savePlanView(); this._sig = ""; this._maybeRender(); });
      root.querySelector("[data-open2d]")?.addEventListener("click", () => {
        this._planIdx = this._focus3d; this._focus3d = null; this._planLayout = "main"; this._savePlanView();
        try { localStorage.setItem("inim-panel-plan-layout", "main"); } catch (err) { /* no storage */ }
        this._saveUi("planLayout", "main");
        this._sig = ""; this._maybeRender();
      });
    }
    // (the button is there twice: in the bar above the plan and in the page header on narrow screens)
    root.querySelectorAll("[data-wtall]").forEach((el) => el.addEventListener("click", () => {
      this._wallsTall = !this._wallsTall;
      try { localStorage.setItem("inim-panel-walls-tall", this._wallsTall ? "1" : "0"); } catch (e) { /* not kept */ }
      this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-playout]").forEach((el) => el.addEventListener("click", () => {
      this._planLayout = el.dataset.playout; this._wallEdit = null;
      try { localStorage.setItem("inim-panel-plan-layout", this._planLayout); } catch (e) { /* no storage */ }
      this._saveUi("planLayout", this._planLayout);
      this._sig = ""; this._maybeRender();
    }));
    // in edit mode, every floor shown on screen is a drop target (and a click picks it)
    if (this._planEdit) root.querySelectorAll(".plan.cell").forEach((el) => el.addEventListener("click", () => {
      if (this._planIdx === Number(el.dataset.pi)) return;
      this._planIdx = Number(el.dataset.pi); this._savePlanView(); this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-planact]").forEach((el) => el.addEventListener("click", async () => {
      const act = el.dataset.planact, plan = this._planDraft?.[this._planIdx];
      // in Casa 3D the pencil fixes the 3D (walls, project, red rooms); elsewhere the plan
      if (act === "edit" && this._planLayout === "casa") { this._wallStart(); return; }
      if (act === "edit") { this._planEdit = true; this._planDraft = JSON.parse(JSON.stringify(this._plans || [])); }
      else if (act === "cancel") { this._planEdit = false; this._planDraft = null; }
      else if (act === "rename" && plan) { const n = prompt(t("Nome del piano"), plan.name); if (n) plan.name = n.trim() || plan.name; }
      else if (act === "delete" && plan) { this._planDraft.splice(this._planIdx, 1); this._planIdx = 0; }
      else if ((act === "left" || act === "right") && plan) {
        const j = this._planIdx + (act === "left" ? -1 : 1);
        if (j >= 0 && j < this._planDraft.length) {
          [this._planDraft[this._planIdx], this._planDraft[j]] = [this._planDraft[j], this._planDraft[this._planIdx]];
          this._planIdx = j;
        }
      }
      else if (act === "save") {
        try {
          await this._hass.connection.sendMessagePromise({ type: "inim_alarm/floorplans_set", entry_id: this._p.entry_id, plans: this._planDraft });
          this._plans = this._planDraft; this._planEdit = false; this._planDraft = null;
          this._toast(t("Piantina salvata"));
        } catch (err) { this._toast(`${t("Piantina non salvata")}: ${err?.message || ""}`); }
      }
      this._sig = ""; this._maybeRender();
    }));
    // drag a zone (from the list or already on the plan) with mouse or finger
    // the area legend: a tap keeps that area's zones in front (again: all of them)
    root.querySelectorAll("[data-parea]").forEach((el) => el.addEventListener("click", (e) => {
      if (e.target.closest("input")) return;
      const a = Number(el.dataset.parea);
      this._planArea = this._planArea === a ? null : a;
      this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-acolor]").forEach((el) => el.addEventListener("change", async () => {
      const p = this._p;
      p.area_colors = { ...(p.area_colors || {}), [el.dataset.acolor]: el.value };
      this._sig = ""; this._maybeRender();
      try {
        await this._hass.connection.sendMessagePromise({ type: "inim_alarm/set_area_colors", entry_id: p.entry_id, colors: p.area_colors });
      } catch (err) { this._toast(`${t("Scelta non salvata")}: ${err?.message || t("errore")}`); }
    }));
    // editing the 2D plan: the kind of each detector, and its fan turned by the handle at its tip
    root.querySelectorAll("[data-fankind]").forEach((el) => el.addEventListener("change", () => {
      const pl = this._planDraft?.[this._planIdx];
      if (!pl) return;
      pl.walls ||= {};
      pl.walls.kinds = { ...(pl.walls.kinds || {}), [el.dataset.fankind]: el.value };
      this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-fan2d]").forEach((el) => el.addEventListener("pointerdown", (e) => {
      e.preventDefault(); e.stopPropagation();
      const id = el.dataset.fan2d, pl = this._planDraft?.[Number(el.dataset.pi)], box = el.closest(".plan");
      const g = pl && this._planGeo(pl);
      if (!pl || !g || !box || !pl.zones?.[id]) return;
      const [zx, zy] = pl.zones[id];
      el.setPointerCapture(e.pointerId); this._dragging = true;
      const move = (ev) => {
        const r = box.getBoundingClientRect();
        const px = (ev.clientX - r.left) / r.width * 100, py = (ev.clientY - r.top) / r.height * 100;
        const dx = px - zx, dy = (py - zy) * g.aspect;
        pl.walls ||= {};
        pl.walls.dirs = { ...(pl.walls.dirs || {}), [id]: Math.round(Math.atan2(dy, dx) * 180 / Math.PI) };
        pl.walls.ranges = { ...(pl.walls.ranges || {}), [id]: Math.max(1, Math.min(20, Math.round(Math.hypot(dx, dy) / 100 / g.metre * 2) / 2)) };
        // redraw only this floor's fans while dragging
        const svg = box.querySelector(".pfans");
        if (svg) {
          const tmp = document.createElement("div");
          tmp.innerHTML = this._fans2d(pl, Number(el.dataset.pi), true);
          svg.replaceWith(tmp.querySelector(".pfans"));
          const f = tmp.querySelector(`[data-fan2d="${CSS.escape(id)}"]`);
          if (f) { el.style.left = f.style.left; el.style.top = f.style.top; }
        }
        el.title = `${pl.walls.ranges[id]} m`;
      };
      const up = () => {
        el.removeEventListener("pointermove", move); el.removeEventListener("pointerup", up);
        this._dragging = false; this._sig = ""; this._maybeRender();
      };
      el.addEventListener("pointermove", move); el.addEventListener("pointerup", up);
    }));
    root.querySelectorAll("[data-pdrag]").forEach((el) => el.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      e.stopPropagation();
      const id = el.dataset.pdrag;
      const ghost = el.cloneNode(true);
      ghost.classList.add("ghost");
      ghost.style.left = `${e.clientX}px`; ghost.style.top = `${e.clientY}px`;
      root.appendChild(ghost);
      if (el.classList.contains("pdot")) el.style.opacity = ".3";
      this._dragging = true;
      const move = (ev) => { ghost.style.left = `${ev.clientX}px`; ghost.style.top = `${ev.clientY}px`; };
      const up = (ev) => {
        window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up);
        ghost.remove(); this._dragging = false;
        if (this._planDraft) {
          // the floor under the finger, whatever the layout
          const target = [...root.querySelectorAll(".plan.editing")].find((pe) => {
            const r = pe.getBoundingClientRect();
            return ev.clientX >= r.left && ev.clientX <= r.right && ev.clientY >= r.top && ev.clientY <= r.bottom;
          });
          this._planDraft.forEach((pl) => { delete pl.zones[id]; });
          if (target) {
            const r = target.getBoundingClientRect(), i = Number(target.dataset.pi);
            this._planDraft[i].zones[id] = [+((ev.clientX - r.left) / r.width * 100).toFixed(2), +((ev.clientY - r.top) / r.height * 100).toFixed(2)];
            this._planIdx = i;
          }
        }
        this._sig = ""; this._maybeRender();
      };
      window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
    }));
  }

  // every camera in Home Assistant (not only the alarm's)
  _allCameras() {
    return Object.keys(this._hass?.states || {}).filter((id) => id.startsWith("camera."))
      .sort((a, b) => this._name(a).localeCompare(this._name(b), "it"));
  }

  // the cameras the panel uses: those enabled in the Telecamere tab (all, until someone chooses)
  // in the saved order (arrows in the Telecamere tab), the ones without one alphabetically at the end
  _cameras(p = this._p) {
    const on = p?.cameras;
    const all = this._allCameras().filter((id) => !Array.isArray(on) || on.includes(id));
    const known = new Set(all);
    const order = (Array.isArray(on) ? on : []).filter((id) => known.has(id));
    return [...new Set([...order, ...all])];
  }

  // move an enabled camera up or down in the saved order
  async _moveCamera(id, step) {
    const p = this._p;
    const list = this._cameras(p);
    const i = list.indexOf(id), j = i + step;
    if (i < 0 || j < 0 || j >= list.length) return;
    [list[i], list[j]] = [list[j], list[i]];
    p.cameras = list;
    this._sig = ""; this._maybeRender();
    try {
      await this._hass.connection.sendMessagePromise({ type: "inim_alarm/set_cameras", entry_id: p.entry_id, cameras: p.cameras });
    } catch (err) {
      this._toast(`${t("Scelta non salvata")}: ${err?.message || t("errore")}`);
    }
  }

  async _toggleCamera(id) {
    const p = this._p;
    const list = new Set(Array.isArray(p.cameras) ? p.cameras : this._allCameras());
    if (list.has(id)) list.delete(id); else list.add(id);
    // keep the saved order: a camera turned on goes at the end
    const kept = (Array.isArray(p.cameras) ? p.cameras : this._allCameras()).filter((c) => list.has(c));
    p.cameras = [...new Set([...kept, ...this._allCameras().filter((c) => list.has(c))])];
    this._sig = ""; this._maybeRender();
    try {
      await this._hass.connection.sendMessagePromise({ type: "inim_alarm/set_cameras", entry_id: p.entry_id, cameras: p.cameras });
    } catch (err) {
      this._toast(`${t("Scelta non salvata")}: ${err?.message || t("errore")}`);
    }
  }

  // a camera snapshot: a redraw reuses the last picture (from the browser cache, instant),
  // a spinner shows until the first one arrives, then _camRefresh swaps in new ones
  _camUrl(pic) { return `${pic}${pic.includes("?") ? "&" : "?"}width=800&t=${Date.now()}`; }
  _camImg(id, cls = "") {
    const pic = this._s(id)?.attributes.entity_picture;
    if (!pic) return `<div class="camimg none ${cls}"><ha-icon icon="mdi:cctv-off"></ha-icon></div>`;
    this._camSrc = this._camSrc || {};
    let c = this._camSrc[id];
    if (!c || c.pic !== pic) c = this._camSrc[id] = { pic, src: this._camUrl(pic), ok: false };   // new access token: new URL
    return `<div class="camwrap"><img class="camimg ${cls} ${c.ok ? "ok" : ""}" data-cam="${esc(id)}" decoding="async" src="${esc(c.src)}" alt=""><span class="camspin"></span></div>`;
  }

  _camTile(p, id, edit, mv = () => "") {
    return `<div class="camtile" data-more="${esc(id)}">
      ${edit ? this._star(p, id) : mv(id)}
      ${this._camImg(id)}
      <div class="camname">${esc(this._name(id))}</div></div>`;
  }

  // which camera the alarm screen shows for each zone
  _zoneCamsCard(p, cams) {
    const map = p.zone_cameras || {};
    const zones = [...(p.zones || [])].sort((a, b) => this._zoneName(a).localeCompare(this._zoneName(b), "it"));
    const opts = (z) => {
      const cur = map[z.state];
      return `<option value="auto" ${cur === undefined ? "selected" : ""}>${t("Automatica")}</option>
        ${cams.map((c) => `<option value="${esc(c)}" ${cur === c ? "selected" : ""}>${esc(this._name(c))}</option>`).join("")}
        <option value="" ${cur === "" ? "selected" : ""}>${t("Nessuna")}</option>`;
    };
    return `<div class="card zcams">
      <h3><ha-icon icon="mdi:cctv"></ha-icon><span>${t("Telecamera da mostrare in caso d'allarme")}</span></h3>
      <div class="muted">${t("Automatica: la più vicina alla zona sulla piantina.")}</div>
      <div class="zcgrid">${zones.map((z) => `<label class="zcrow"><span>${esc(this._zoneName(z))}</span>
        <select data-zonecam="${esc(z.state)}" class="${map[z.state] !== undefined ? "set" : ""}">${opts(z)}</select></label>`).join("")}</div>
    </div>`;
  }

  async _setZoneCamera(zone, cam) {
    const p = this._p;
    const map = { ...(p.zone_cameras || {}) };
    if (cam === "auto") delete map[zone]; else map[zone] = cam;
    p.zone_cameras = map;
    this._sig = ""; this._maybeRender();
    try {
      await this._hass.connection.sendMessagePromise({ type: "inim_alarm/set_zone_cameras", entry_id: p.entry_id, zone_cameras: map });
    } catch (err) {
      this._toast(`${t("Scelta non salvata")}: ${err?.message || t("errore")}`);
    }
  }

  // ---- push notifications: which phones, which events (sent by the integration) ----
  _loadNotify(p) {
    if (this._notifyEntry === p.entry_id) return;
    this._notifyEntry = p.entry_id; this._notify = null;
    this._hass.connection.sendMessagePromise({ type: "inim_alarm/notify_get", entry_id: p.entry_id })
      .then((r) => { this._notify = { phones: r.phones || {}, muteUntil: r.mute_until || null }; })
      .catch(() => { this._notify = { error: true, phones: {} }; })
      .finally(() => { this._sig = ""; this._maybeRender(); });
  }

  // each phone chooses its own events: a table, phones down the side, events across
  _notifyTab(p) {
    const device = `<div class="card ncard">
      <h3><ha-icon icon="mdi:tablet-cellphone"></ha-icon><span>${t("Questo dispositivo")}</span></h3>
      <label class="nrow"><input type="checkbox" data-sound="1" ${this._sound ? "checked" : ""}>
        <ha-icon icon="mdi:volume-high"></ha-icon><span><b>${t("Suono in allarme")}</b><br><small>${t("Quando scatta l'allarme questo schermo suona (utile sui tablet a muro).")}</small></span></label>
      <label class="nrow"><input type="checkbox" data-saver-on="1" ${this._saverOn ? "checked" : ""}>
        <ha-icon icon="mdi:monitor-shimmer"></ha-icon><span><b>${t("Salvaschermo")}</b><br><small>${t("Per il tablet a parete: dopo 2 minuti senza tocchi torna alla Dashboard, dopo 5 lo schermo diventa nero con l'orologio e lo stato dell'allarme.")}</small></span></label>
      <label class="nrow"><input type="checkbox" data-simple-icons="1" ${SIMPLE_ZONE_ICONS ? "checked" : ""}>
        <ha-icon icon="mdi:circle-outline"></ha-icon><span><b>${t("Icone semplici per le zone")}</b><br><small>${t("Un cerchio uguale per tutte le zone, invece dell'icona scelta dal nome (porta, finestra, volumetrico...). Vale per il tuo utente.")}</small></span></label>
      <div class="nrow"><ha-icon icon="mdi:home-import-outline"></ha-icon>
        <span><b>${t("Schermata iniziale")}</b><br><small>${t("La scheda che si apre aprendo il pannello su questo dispositivo.")}</small></span>
        <select class="startsel" data-start>${(() => {
          let pref = "allarme";
          try { pref = localStorage.getItem("inim-panel-start") || "allarme"; } catch (e) { /* no storage */ }
          const opts = [["allarme", t("Dashboard")], ["last", t("Ultima scheda usata")],
            ...this._tabs(p).filter((x) => x.id !== "allarme" && x.id !== "notifiche").map((x) => [x.id, t(x.label)])];
          return opts.map(([v, l]) => `<option value="${esc(v)}" ${v === pref ? "selected" : ""}>${esc(l)}</option>`).join("");
        })()}</select></div>
    </div>`;
    if (!this._hass.user?.is_admin) return device;
    this._loadNotify(p);
    return `<div class="setgrid">${device}<div class="setcol">${this._suspendCard(p)}${this._muteCard()}</div></div>`
      + `<div class="setgrid">${this._backupCard()}${this._txtBackupCard()}</div>`
      + this._adminSettings(p);
  }

  // the panel "photograph" (TXT): the central unit's configuration for re-programming
  // after a reset. Not yet built — shown disabled so the row is complete.
  _txtBackupCard() {
    return `<div class="card ncard">
      <h3><ha-icon icon="mdi:file-document-outline"></ha-icon><span>${t("Backup centrale")}</span></h3>
      <div class="nrow"><ha-icon icon="mdi:file-document-outline"></ha-icon>
        <span><b>${t("Fotografia della centrale (TXT)")}</b><br><small>${t("Un file di testo con la configurazione della centrale (zone, aree, uscite, scenari…) da usare come promemoria per riprogrammarla dopo un reset. Non contiene codici né PIN.")}</small></span>
        <button class="small" data-txt-export><ha-icon icon="mdi:download"></ha-icon>${t("Esporta")}</button>
      </div>
    </div>`;
  }

  // a ZIP backup of the Home Assistant data (floor plans, favourites, colours,
  // cameras, options): download it before reinstalling
  _backupCard() {
    return `<div class="card ncard">
      <h3><ha-icon icon="mdi:content-save-outline"></ha-icon><span>${t("Backup (ZIP)")}</span></h3>
      <div class="nrow"><ha-icon icon="mdi:folder-zip-outline"></ha-icon>
        <span><b>${t("Esporta backup (ZIP)")}</b><br><small>${t("Salva piantine, preferiti, colori, telecamere e le impostazioni dell'integrazione. Utile prima di reinstallare o aggiornare. Non contiene password.")}</small></span>
        <button class="small" data-export><ha-icon icon="mdi:download"></ha-icon>${t("Esporta")}</button>
      </div>
      <div class="nrow"><ha-icon icon="mdi:folder-upload-outline"></ha-icon>
        <span><b>${t("Ripristina da backup (ZIP)")}</b><br><small>${t("Carica uno ZIP esportato per ripristinare piantine, preferiti, colori, telecamere e impostazioni. Dopo il ripristino serve un riavvio.")}</small></span>
        <button class="small" data-import><ha-icon icon="mdi:upload"></ha-icon>${t("Ripristina")}</button>
        <input type="file" accept=".zip,application/zip" data-import-file hidden>
      </div>
    </div>`;
  }

  _adminSettings(p) {
    this._loadNotify(p);
    const n = this._notify;
    if (!n) return `<div class="muted">${t("Caricamento…")}</div>`;
    if (n.error) return `<div class="card muted">${t("Riavvia Home Assistant per attivare le notifiche.")}</div>${this._tabsCard(p)}`;
    const phones = Object.keys(this._hass.services?.notify || {}).filter((s) => s.startsWith("mobile_app_")).sort();
    const nice = (s) => s.replace(/^mobile_app_/, "").replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
    const EV = [
      ["triggered", "mdi:alarm-light", "Allarme scattato", "Critica: suona anche col telefono in silenzioso. Con la zona e la foto della telecamera."],
      ["tamper", "mdi:shield-alert", "Sabotaggio", "Critica, come l'allarme. Di una zona, un'area, la centrale o una periferica."],
      ["armed", "mdi:shield-lock", "Allarme inserito", "Con la modalità e chi l'ha inserito."],
      ["disarmed", "mdi:shield-off-outline", "Allarme disinserito", "Con chi l'ha disinserito."],
      ["faults", "mdi:alert", "Guasti", "Mancanza rete, batteria, GSM…"],
    ];
    if (!phones.length) return `<div class="card muted">${t("Nessun telefono con l'app Home Assistant.")}</div>${this._tabsCard(p)}`;
    const any = Object.values(n.phones).some((ev) => ev.length);
    return `<div class="card ncard">
      <h3><ha-icon icon="mdi:bell-ring-outline"></ha-icon><span>${t("Notifiche")}</span></h3>
      <div class="ntable" style="--cols:${EV.length}">
        <div class="nh"></div>${EV.map(([, icon, title]) => `<div class="nh" title="${esc(t(title))}"><ha-icon icon="${icon}"></ha-icon><span>${esc(t(title))}</span></div>`).join("")}
        ${phones.map((s) => {
          const id = `notify.${s}`, on = new Set(n.phones[id] || []);
          return `<div class="nph"><ha-icon icon="mdi:cellphone"></ha-icon>${esc(nice(s))}</div>
            ${EV.map(([ev]) => `<label class="ncell"><input type="checkbox" data-nphone="${esc(id)}" value="${ev}" ${on.has(ev) ? "checked" : ""}></label>`).join("")}`;
        }).join("")}
      </div>
      <div class="nlegend">${EV.map(([, icon, title, sub]) => `<div><ha-icon icon="${icon}"></ha-icon><b>${esc(t(title))}</b> · ${esc(t(sub))}</div>`).join("")}</div>
    </div>${this._notifyToolsCard(phones, nice, EV, any)}${this._tabsCard(p)}`;
  }

  // a test of one notification (as the real one) to everyone who has it or to one phone,
  // and maintenance: notifications silenced for an hour (not the alarm going off)
  _notifyToolsCard(phones, nice, EV, any) {
    const n = this._notify;
    const ev = this._ntEv || "triggered", to = this._ntTo || "";
    const asking = this._testAsk && Date.now() < this._testAsk;
    return `<div class="card ncard">
      <h3><ha-icon icon="mdi:send"></ha-icon><span>${t("Prova notifiche")}</span></h3>
      <div class="ntest">
        <select data-ntev>${EV.map(([v, , title]) => `<option value="${v}" ${v === ev ? "selected" : ""}>${esc(t(title))}</option>`).join("")}</select>
        <select data-ntto><option value="">${t("Tutti quelli abilitati")}</option>
          ${phones.map((sv) => `<option value="notify.${esc(sv)}" ${to === `notify.${sv}` ? "selected" : ""}>${esc(nice(sv))}</option>`).join("")}</select>
        <button class="small ${asking ? "confirm" : ""}" data-notifytest ${any || to ? "" : "disabled"}>
          <ha-icon icon="${asking ? "mdi:alert-circle-outline" : "mdi:send"}"></ha-icon>${t(asking ? "Tocca di nuovo per confermare" : "Invia una prova")}</button>
      </div>
      <div class="muted nsmall">${t("Arriva come «🧪 PROVA», anche con le notifiche silenziate. «Tutti» = chi l'ha spuntata; un telefono = solo lui.")}${["triggered", "tamper"].includes(ev) ? ` <b>${t("Suona come un allarme vero, anche col telefono in silenzioso.")}</b>` : ""}</div>
    </div>`;
  }

  // maintenance: notifications silenced for a while (not the alarm going off)
  _muteCard() {
    const n = this._notify;
    if (!n || n.error) return "";
    const until = n.muteUntil ? new Date(n.muteUntil) : null;
    const muted = until && until > new Date();
    const hhmm = muted ? until.toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit" }) : "";
    const mins = this._muteMinutes || 60;
    const opts = [[15, "15 minuti"], [30, "30 minuti"], [60, "1 ora"], [120, "2 ore"], [240, "4 ore"], [480, "8 ore"]];
    return `<div class="card ncard">
      <h3><ha-icon icon="mdi:wrench-clock"></ha-icon><span>${t("Manutenzione")}</span></h3>
      <div class="nrow"><ha-icon icon="${muted ? "mdi:bell-off" : "mdi:bell-outline"}"></ha-icon>
        <span><b>${muted ? `${t("Notifiche silenziate fino alle")} ${hhmm}` : t("Silenzia notifiche")}</b><br>
          <small>${t("Tutte tranne l'allarme scattato. Utile durante lavori o prove.")}</small></span>
        ${muted ? "" : `<select class="startsel" data-nmute-min>${opts.map(([m, l]) => `<option value="${m}" ${m === mins ? "selected" : ""}>${esc(t(l))}</option>`).join("")}</select>`}
        <button class="small" data-nmute="${muted ? 0 : mins}"><ha-icon icon="${muted ? "mdi:bell-ring-outline" : "mdi:bell-sleep"}"></ha-icon>${t(muted ? "Riattiva" : "Silenzia")}</button>
      </div>
    </div>`;
  }

  // which tabs each person sees (people with an HA user; the Dashboard always)
  _tabsCard(p) {
    const tabs = [{ id: "pannello", label: "Pannello", icon: "mdi:shield-home-outline" },
      ...this._tabs(p, true).filter((tab) => tab.id !== "notifiche")];
    const people = Object.entries(this._hass.states).filter(([id, s]) => id.startsWith("person.") && s?.attributes?.user_id)
      .map(([id, s]) => ({ entity_id: id, attributes: s.attributes }))
      .sort((a, b) => this._name(a.entity_id).localeCompare(this._name(b.entity_id), "it"));
    if (!people.length || !tabs.length) return "";
    const hidden = p.hidden_tabs || {};
    return `<div class="card ncard">
      <h3><ha-icon icon="mdi:tab"></ha-icon><span>${t("Schede visibili")}</span></h3>
      <div class="ntable" style="--cols:${tabs.length}">
        <div class="nh"></div>${tabs.map((tab) => `<div class="nh" title="${esc(t(tab.label))}"><ha-icon icon="${tab.icon}"></ha-icon><span>${esc(t(tab.label))}</span></div>`).join("")}
        ${people.map((pr) => {
          const uid = pr.attributes.user_id, off = new Set(hidden[uid] || []);
          return `<div class="nph"><ha-icon icon="mdi:account"></ha-icon>${esc(this._name(pr.entity_id))}</div>
            ${(() => {
              // "Pannello": admins always have it; with "administrators only" the others never do;
              // without the panel the other tabs mean nothing: shown greyed out
              const admin = (p.admin_users || []).includes(uid);
              const noPanel = !admin && (p.admin_only || off.has("pannello"));
              return tabs.map((tab) => {
                if ((tab.id === "pannello" && (admin || p.admin_only)) || (tab.id === "allarme" && admin)) {
                  return `<label class="ncell"><input type="checkbox" disabled ${admin ? "checked" : ""}></label>`;
                }
                const dis = tab.id !== "pannello" && noPanel;
                return `<label class="ncell"><input type="checkbox" data-tabuser="${esc(uid)}" value="${tab.id}" ${off.has(tab.id) ? "" : "checked"} ${dis ? "disabled" : ""}></label>`;
              }).join("");
            })()}`;
        }).join("")}
      </div>
      <div class="muted">${t("Senza «Pannello» la persona non vede niente del pannello. Senza «Dashboard» non può inserire né disinserire dal pannello e lo apre sulla prima scheda che ha. Gli amministratori vedono sempre pannello e Dashboard.")}${p.admin_only ? ` ${t("Ora il pannello è solo per gli amministratori (opzioni dell'integrazione).")}` : ""}</div>
    </div>`;
  }

  async _setHiddenTabs(uid, tab, visible) {
    const p = this._p;
    const map = { ...(p.hidden_tabs || {}) };
    const set = new Set(map[uid] || []);
    if (visible) set.delete(tab); else set.add(tab);
    map[uid] = [...set];
    p.hidden_tabs = map;
    this._sig = ""; this._maybeRender();
    try {
      await this._hass.connection.sendMessagePromise({ type: "inim_alarm/set_hidden_tabs", entry_id: p.entry_id, user_id: uid, tabs: map[uid] });
    } catch (err) {
      this._toast(`${t("Scelta non salvata")}: ${err?.message || t("errore")}`);
    }
  }

  async _saveNotify() {
    const p = this._p;
    try {
      await this._hass.connection.sendMessagePromise({ type: "inim_alarm/notify_set", entry_id: p.entry_id, phones: this._notify.phones });
    } catch (err) {
      this._toast(`${t("Scelta non salvata")}: ${err?.message || t("errore")}`);
    }
  }

  _camerasTab(p) {
    const ordered = this._cameras(p);
    const on = new Set(ordered);
    // the enabled ones first, in their order (arrows to move them), then the others alphabetically
    const row = (id, i) => `
      <div class="camrow"><label><input type="checkbox" data-camtoggle="${esc(id)}" ${on.has(id) ? "checked" : ""}>
        <span>${esc(this._name(id))}</span></label>
        ${on.has(id) ? `<span class="cammv">
          <button data-cammove="${esc(id)}" data-step="-1" ${i === 0 ? "disabled" : ""} title="${t("Su")}"><ha-icon icon="mdi:chevron-up"></ha-icon></button>
          <button data-cammove="${esc(id)}" data-step="1" ${i === ordered.length - 1 ? "disabled" : ""} title="${t("Giù")}"><ha-icon icon="mdi:chevron-down"></ha-icon></button>
        </span>` : ""}</div>`;
    const list = [...ordered.map(row), ...this._allCameras().filter((id) => !on.has(id)).map((id) => row(id, -1))].join("");
    const tiles = [...on].map((id) => this._camTile(p, id, true)).join("");
    // which cameras to use and the camera for each zone: shared settings, admins only
    const admin = this._hass.user?.is_admin;
    return `<div class="layout">
      <div class="main">
        ${admin ? `<div class="hint"><ha-icon icon="mdi:star"></ha-icon><span>${t("Le telecamere con la stella compaiono anche nella <b>Dashboard</b> e nella schermata d'allarme.")}</span></div>` : ""}
        ${tiles ? `<div class="camgrid">${tiles}</div>` : `<div class="card muted">${t(admin ? "Nessuna telecamera abilitata: sceglile dall'elenco." : "Nessuna telecamera abilitata.")}</div>`}
        ${admin && on.size ? this._zoneCamsCard(p, [...on]) : ""}
      </div>
      ${admin ? `<div class="sidecol"><div class="card side">
        <h3><ha-icon icon="mdi:cctv"></ha-icon><span>${t("Telecamere da usare")}</span></h3>
        <div class="events camlist">${list}</div>
      </div></div>` : ""}</div>`;
  }

  // the camera to show for an alarm (see below for the order)
  _alarmCamera(p, what) {
    const enabled = new Set(this._cameras(p));
    const favCams = (p.favorites || []).filter((id) => enabled.has(id));
    const zone = (p.zones || []).find((z) => what && what.toLowerCase().includes(this._zoneName(z).toLowerCase()));
    const areaOf = (id) => {
      const e = this._hass.entities?.[id];
      return e?.area_id || this._hass.devices?.[e?.device_id]?.area_id || null;
    };
    // 0) the camera chosen by hand for the zone ("" = none)
    const manual = zone && (p.zone_cameras || {})[zone.state];
    if (manual === "") return null;
    if (manual && this._s(manual)) return manual;
    // 1) the closest camera on the same floor plan as the zone
    this._loadPlans(p);
    if (zone) {
      for (const plan of this._plans || []) {
        const zp = plan.zones?.[zone.state];
        if (!zp) continue;
        const cams = Object.entries(plan.zones).filter(([id]) => enabled.has(id));
        if (cams.length) {
          const d = ([, [x, y]]) => (x - zp[0]) ** 2 + (y - zp[1]) ** 2;
          return cams.sort((a, b) => d(a) - d(b))[0][0];
        }
      }
    }
    // 2) a camera in the same HA area as the zone, 3) the first starred one
    const area = zone && areaOf(zone.state);
    const near = area && this._cameras().find((c) => areaOf(c) === area);
    return near || favCams[0] || null;
  }

  // refresh the camera snapshots without redrawing the page: only the ones on screen,
  // only while the page is visible. New snapshots for the cameras on screen, all together: each one is loaded aside and
  // swapped in when ready (no blank frame); a camera still loading is not asked again
  _camRefresh() {
    if (document.hidden || !this.shadowRoot) return;
    const h = window.innerHeight, w = window.innerWidth;
    this._camBusy = this._camBusy || new Set();
    const ids = new Set([...this.shadowRoot.querySelectorAll("img[data-cam]")].filter((img) => {
      const r = img.getBoundingClientRect();
      return r.bottom > 0 && r.top < h && r.right > 0 && r.left < w && img.complete;   // not while the first one loads
    }).map((img) => img.dataset.cam));
    ids.forEach((id) => {
      const pic = this._s(id)?.attributes.entity_picture;
      if (!pic || this._camBusy.has(id)) return;
      this._camBusy.add(id);
      const url = this._camUrl(pic);
      const pre = new Image();
      pre.onload = async () => {
        // swap in the decoded picture itself: changing an <img>'s src shows a
        // black frame while the new one decodes
        try { await pre.decode(); } catch { /* shown anyway */ }
        this._camBusy.delete(id);
        this._camSrc = this._camSrc || {};
        this._camSrc[id] = { pic, src: url, ok: true };
        this.shadowRoot.querySelectorAll(`img[data-cam="${CSS.escape(id)}"]`).forEach((img, i) => {
          const n = i ? pre.cloneNode() : pre;
          n.className = img.className; n.classList.add("ok");
          n.dataset.cam = id; n.alt = "";
          img.replaceWith(n);
        });
      };
      pre.onerror = () => this._camBusy.delete(id);
      pre.src = url;
    });
  }

  // first picture of each camera: hide its spinner when it arrives
  _camWire(root) {
    const old = this._oldCams || [];
    this._oldCams = null;
    root.querySelectorAll("img[data-cam]").forEach((img) => {
      const i = old.findIndex((o) => o.dataset.cam === img.dataset.cam);
      if (i < 0) return;
      const [o] = old.splice(i, 1);
      o.className = `${img.className} ok`;
      img.replaceWith(o);
    });
    root.querySelectorAll("img[data-cam]").forEach((img) => {
      const done = () => {
        img.classList.add("ok");
        const c = this._camSrc?.[img.dataset.cam];
        if (c && img.src.endsWith(c.src.slice(-20))) c.ok = true;
      };
      if (img.complete && img.naturalWidth) done();
      else {
        img.addEventListener("load", done, { once: true });
        img.addEventListener("error", () => img.classList.add("err"), { once: true });
      }
    });
  }

  // last 24 h of a temperature, from the recorder (fetched at most every 5 min)
  _loadHistory(ids) {
    if (!ids.length || this._histLoading || Date.now() - (this._histAt || 0) < 300000) return;
    this._histLoading = true;
    const start = new Date(Date.now() - 86400000).toISOString();
    this._hass.connection.sendMessagePromise({
      type: "history/history_during_period", start_time: start, entity_ids: ids,
      minimal_response: true, no_attributes: true, significant_changes_only: false,
    }).then((res) => {
      this._hist = {};
      for (const [id, rows] of Object.entries(res || {})) {
        this._hist[id] = rows.map((r) => [(r.lu || r.lc || 0) * 1000, parseFloat(r.s)]).filter((r) => !Number.isNaN(r[1]));
      }
      this._histAt = Date.now();
      this._sig = ""; this._maybeRender();
    }).catch(() => { this._histAt = Date.now(); }).finally(() => { this._histLoading = false; });
  }

  _spark(id) {
    const pts = (this._hist || {})[id] || [];
    const cur = parseFloat(this._s(id)?.state);
    const all = Number.isNaN(cur) ? pts : [...pts, [Date.now(), cur]];
    if (all.length < 2) return `<div class="spark"></div>`;
    const t0 = Date.now() - 86400000, vals = all.map((r) => r[1]);
    let lo = Math.min(...vals), hi = Math.max(...vals);
    if (hi - lo < 1) { const m = (hi + lo) / 2; lo = m - 0.5; hi = m + 0.5; }
    // a step line: a temperature holds its value until the next reading
    let d = "";
    all.forEach(([ts, v], i) => {
      const x = Math.max(0, (ts - t0) / 864000).toFixed(2), y = (28 - ((v - lo) / (hi - lo)) * 26).toFixed(2);
      d += i ? ` H${x} V${y}` : `M${x} ${y}`;
    });
    d += " H100";
    return `<div class="spark"><svg viewBox="0 0 100 30" preserveAspectRatio="none"><path d="${d}" vector-effect="non-scaling-stroke"/></svg>
      <span>${Math.min(...vals).toFixed(1)}° – ${Math.max(...vals).toFixed(1)}° · 24 h</span></div>`;
  }

  // the panel's wiring (native): for each device ("espansione:5", "centrale:1"...)
  // its clamps and what is on them, as rows for the Periferiche cards
  _wiring(p) {
    const KINDS = { centrale: ["Centrale", 10], scheda: ["Uscite della centrale", 5], espansione: ["Espansione", 5, "expansion"], tastiera: ["Tastiera", 2, "keypad"],
      modulo: ["Modulo domotico", 4, "domotic"], virtuale: ["Terminali virtuali", 15] };
    const ORDER = Object.keys(KINDS);
    const devs = new Map();
    const add = ([kind, dev, term, dbl], row) => {
      const key = `${kind}:${dev}`;
      if (!devs.has(key)) devs.set(key, { kind, dev, rows: new Map() });
      const rows = devs.get(key).rows;
      if (!rows.has(term)) rows.set(term, []);
      rows.get(term)[dbl ? 1 : 0] = row;
    };
    for (const z of p.zones || []) if (z.pos && z.state) add(z.pos, { zone: true, id: z.state });
    for (const o of p.outputs || []) if (o.pos && o.entity) add(o.pos, { zone: false, id: o.entity });
    // outputs programmed in the panel but not in Home Assistant (not on PrimeLAN, other user)
    for (const o of p.hidden_outputs || []) if (o.pos) add(o.pos, { zone: false, hidden: true, name: o.name });
    const out = new Map();
    if (!devs.size) return out;
    const per = this._per?.entry === p.entry_id ? this._per.items || [] : [];
    const hiddenRow = (label, name) => `<div class="wrow free hid" data-hidrow>
      <span class="wt">${label}</span><ha-icon class="wi" icon="mdi:lightbulb-off-outline"></ha-icon>
      <span class="wn" title="${esc(name)}">${esc(name)}<span class="wnote">${t("Uscita programmata nella centrale ma non in Home Assistant: l'utente scelto in «Utente per le uscite» non la può comandare.")}</span></span></div>`;
    const BOARD = ["Relè", "Uscita1", "Uscita2", "+Aux1", "+Aux2"];
    let kindNow = "";
    const clamp = (term, dbl = false) => kindNow === "scheda" ? BOARD[term - 1] : `T${String(term).padStart(2, "0")}${dbl ? "D" : ""}`;
    const line = (term, r, dbl) => {
      if (r.hidden) return hiddenRow(clamp(term), r.name);
      const st = this._s(r.id)?.state;
      const na = !st || st === "unavailable" || st === "unknown";
      const on = st === "on";
      const icon = r.zone ? (on ? "mdi:alert-circle" : "mdi:shield-check-outline") : (on ? "mdi:lightbulb-on" : "mdi:lightbulb-outline");
      // a zone at rest says it with its green shield: words only for what needs a look
      const label = na ? "—" : r.zone ? (on ? t("allarme") : "") : (on ? "ON" : "OFF");
      const cls = na ? "" : r.zone ? (on ? "bad" : "ok") : (on ? "on" : "");
      const name = this._short(r.id);
      return `<div class="wrow" data-more="${esc(r.id)}"><span class="wt">${clamp(term, dbl)}</span>
        <ha-icon class="wi ${cls}" icon="${icon}"></ha-icon><span class="wn" title="${esc(name)}">${esc(name)}</span>
        ${label ? `<span class="ws ${cls} ${r.zone ? "" : "pill"}">${label}</span>` : ""}</div>`;
    };
    [...devs.values()].sort((a, b) => ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind) || a.dev - b.dev).forEach((d) => {
      const [title, size, perKind] = KINDS[d.kind];
      kindNow = d.kind;
      const pname = perKind ? (per.find((x) => x.kind === perKind && x.index === d.dev)?.name || "") : "";
      const head = d.kind === "centrale" || d.kind === "scheda" ? t(title) : d.kind === "virtuale" ? `${t(title)} ${d.dev}`
        : `${t(title)} ${String(d.dev).padStart(2, "0")}${pname ? ` <span class="muted">${esc(pname)}</span>` : ""}`;
      // home automation modules: the inputs are the module's buttons
      const mode = d.kind === "modulo" ? per.find((x) => x.kind === "domotic" && x.index === d.dev)?.mode : "";
      const buttons = { light_2_buttons_2_relays: ["Pulsante 1", "Pulsante 2"], light_1_button_1_relay: ["Pulsante 1"],
        smart_shutter: ["Salita", "Discesa"] }[mode] || [];
      let rows = "";
      for (let term = 1; term <= size; term++) {
        const [a, b] = d.rows.get(term) || [];
        if (!a && !b && term <= buttons.length) {
          rows += `<div class="wrow free btn"><span class="wt">T${String(term).padStart(2, "0")}</span>
            <ha-icon class="wi" icon="${mode === "smart_shutter" ? (term === 1 ? "mdi:arrow-up-bold-box-outline" : "mdi:arrow-down-bold-box-outline") : "mdi:gesture-tap-button"}"></ha-icon>
            <span class="wn">${t(buttons[term - 1])}</span></div>`;
          continue;
        }
        if (!a && !b) {
          if (d.kind !== "virtuale") rows += `<div class="wrow free"><span class="wt">${clamp(term)}</span><span class="wn">—</span></div>`;
          continue;
        }
        if (a) rows += line(term, a, false);
        if (b) rows += line(term, b, true);
      }
      out.set(`${d.kind}:${d.dev}`, { kind: d.kind, dev: d.dev, head, rows });
    });
    return out;
  }

  // a name without the device's name in front ("Centrale Inim Antiapertura centrale" -> "Antiapertura centrale")
  _short(id) {
    const name = this._name(id);
    const dev = this._hass.devices?.[this._hass.entities?.[id]?.device_id];
    const prefix = (dev?.name_by_user || dev?.name || "").trim();
    return prefix && name.startsWith(prefix + " ") ? name.slice(prefix.length + 1) : name;
  }

  // last 7 days of the battery's voltage and internal resistance (fetched at most every 10 min)
  _loadSysHist(ids) {
    if (!ids.length || this._sysHistLoading || Date.now() - (this._sysHistAt || 0) < 600000) return;
    this._sysHistLoading = true;
    this._hass.connection.sendMessagePromise({
      type: "history/history_during_period", start_time: new Date(Date.now() - 7 * 86400000).toISOString(),
      entity_ids: ids, minimal_response: true, no_attributes: true, significant_changes_only: false,
    }).then((res) => {
      this._sysHist = {};
      for (const [id, rows] of Object.entries(res || {})) {
        this._sysHist[id] = rows.map((r) => [(r.lu || r.lc || 0) * 1000, parseFloat(r.s)]).filter((r) => !Number.isNaN(r[1]));
      }
      this._sysHistAt = Date.now();
      this._sig = ""; this._maybeRender();
    }).catch(() => { this._sysHistAt = Date.now(); }).finally(() => { this._sysHistLoading = false; });
  }

  // a 7-day step chart with its min and max
  _sysChart(id, label, unit, digits) {
    if (!id) return "";
    const pts = (this._sysHist || {})[id] || [];
    const cur = parseFloat(this._s(id)?.state);
    const all = Number.isNaN(cur) ? pts : [...pts, [Date.now(), cur]];
    const head = `<div class="schead"><span>${esc(t(label))}</span><span class="muted">${t("Ultimi 7 giorni")}</span></div>`;
    if (all.length < 2) return `<div class="schart" data-more="${esc(id)}">${head}<div class="muted">${t(this._sysHist ? "Ancora pochi dati" : "Caricamento…")}</div></div>`;
    const span = 7 * 86400000, t0 = Date.now() - span, vals = all.map((r) => r[1]);
    let lo = Math.min(...vals), hi = Math.max(...vals);
    const pad = Math.max((hi - lo) * 0.15, unit === "V" ? 0.1 : 2);
    lo -= pad; hi += pad;
    let d = "";
    all.forEach(([ts, v], i) => {
      const x = Math.max(0, (ts - t0) / span * 100).toFixed(2), y = (58 - ((v - lo) / (hi - lo)) * 56).toFixed(2);
      d += i ? ` H${x} V${y}` : `M${x} ${y}`;
    });
    d += " H100";
    const f = (v) => v.toFixed(digits).replace(".", ",");
    const days = [6, 5, 4, 3, 2, 1, 0].map((n) => `<span>${new Date(Date.now() - n * 86400000).toLocaleDateString(LOCALE(), { weekday: "narrow" })}</span>`).join("");
    return `<div class="schart" data-more="${esc(id)}">${head}
      <svg viewBox="0 0 100 60" preserveAspectRatio="none"><path d="${d}" vector-effect="non-scaling-stroke"/></svg>
      <div class="sdays">${days}</div>
      <div class="muted">${t("min")} ${f(Math.min(...vals))} ${unit} · ${t("max")} ${f(Math.max(...vals))} ${unit}</div></div>`;
  }

  // part: only one of its sections (stato, batteria, alimentatore) without its title, for the Dashboard
  _systemTab(p, part = null) {
    const sys = p.system || {};
    const flags = sys.flags || {}, vals = sys.values || {};
    const on = (id) => this._s(id)?.state === "on";
    const num = (key) => { const v = parseFloat(this._s(vals[key])?.state); return Number.isNaN(v) ? null : v; };
    const fmt = (key, unit, digits = 0) => {
      const v = num(key);
      return v === null ? "—" : `${v.toFixed(digits).replace(".", ",")}<span>${unit}</span>`;
    };
    // status: the panel's flags, then its faults (red when on)
    const FLAG_ICONS = { panel_open: "mdi:package-variant", panel_dislodged: "mdi:wall", tamper_readers: "mdi:nfc-variant",
      tamper_keypads: "mdi:dialpad", tamper_expansions: "mdi:expansion-card", tamper_nexus: "mdi:cellphone-wireless", service_jumper: "mdi:wrench", programming: "mdi:cog",
      battery_disconnected: "mdi:battery-off-outline", battery_inefficient: "mdi:battery-alert-variant-outline" };
    const item = (id, icon) => {
      const bad = on(id);
      const now = bad ? this._s(id)?.attributes?.in_corso : undefined;
      const tag = now === true ? ` · ${t("in corso")}` : now === false ? ` · ${t("finito")}` : "";
      return `<div class="sflag ${bad ? (now === false ? "mem" : "bad") : "ok"}" data-more="${esc(id)}">
        <ha-icon icon="${bad ? (now === false ? "mdi:history" : "mdi:alert-circle") : icon}"></ha-icon><span>${esc(this._short(id))}${tag}</span></div>`;
    };
    const flagItems = Object.entries(flags).map(([k, id]) => item(id, FLAG_ICONS[k] || "mdi:check-circle-outline"));
    const faultItems = (p.faults || []).map((id) => item(id, "mdi:check-circle-outline"));
    // battery: charging, resting or running on battery
    const out = num("battery_current_out"), chg = num("battery_charge_current");
    const noBattery = on(flags.battery_disconnected);
    const [bState, bIcon, bCls] = noBattery ? ["Batteria non presente", "mdi:battery-off-outline", "bad"]
      : out > 0 ? ["Su batteria", "mdi:battery-arrow-down", "warn"]
      : chg > 0 ? ["In carica", "mdi:battery-charging", "ok"] : ["A riposo", "mdi:battery", "ok"];
    const current = out > 0 ? fmt("battery_current_out", "mA") : chg > 0 ? fmt("battery_charge_current", "mA") : `0<span>mA</span>`;
    const tile = (label, key, unit, digits) => vals[key] ? `<div class="svalue" data-more="${esc(vals[key])}"><span class="sl">${t(label)}</span><span class="sv">${fmt(key, unit, digits)}</span></div>` : "";
    this._loadSysHist([vals.battery_voltage, vals.battery_resistance].filter(Boolean));
    const outputs = [["AUX1", "aux1"], ["AUX2", "aux2"], ["AUX3", "aux3"], ["Bus", "bus"]]
      .filter(([, k]) => vals[`${k}_voltage`] || vals[`${k}_current`])
      .map(([label, k]) => `<div class="psrow" data-more="${esc(vals[`${k}_current`] || vals[`${k}_voltage`])}">
        <span class="sl">${label}</span><span class="sv">${fmt(`${k}_voltage`, "V", 1)}</span><span class="sv">${fmt(`${k}_current`, "mA")}</span></div>`).join("");
    const power = ["output_voltage", "switching_voltage", "charger_temperature"].some((k) => vals[k]);
    const parts = {};
    parts.stato = (() => {
        // the panel not reachable (Prime/STUDIO connected, link suspended, a drop):
        // say so, instead of "no problems" over empty values
        if (this._s(this._alarmId(p))?.state === "unavailable") {
          const info = this._downInfo(p);
          const why = info.label === "Collegamento sospeso"
            ? t("Letture e comandi sono fermi finché il collegamento non riprende.")
            : t("La centrale non risponde in questo momento, per esempio perché Prime/STUDIO è collegato o la connessione è appena caduta.");
          return `<div class="card rerr"><ha-icon icon="${info.icon}"></ha-icon>
            <div><b>${t(info.label)}</b><div class="muted">${why}</div>
            <div class="rretry"><span class="spin"></span>${t("Riprovo da solo tra poco…")}</div></div></div>`;
        }
        const all = [...Object.values(flags), ...(p.faults || [])], bad = all.filter(on).length, open = this._sysAll;
        const items = [...flagItems, ...faultItems].filter((h, i) => open || on(all[i]));
        return `<div class="ssum ${bad ? "bad" : ""}" data-sysall>
          <ha-icon icon="${bad ? "mdi:alert-circle" : "mdi:shield-check"}"></ha-icon>
          <b>${bad ? `${bad} ${t(bad === 1 ? "problema" : "problemi")}` : t("Nessun problema")}</b>
          <span class="muted">${all.length} ${t("controlli")}</span>
          ${this._tab === "centrale" && !this._card ? `<button class="small" data-sysrefresh ${this._sysRefreshing ? "disabled" : ""}><ha-icon icon="mdi:refresh"></ha-icon>${t("Aggiorna")}</button>` : ""}
          <ha-icon icon="${open ? "mdi:chevron-up" : "mdi:chevron-down"}" style="color:var(--secondary-text-color)"></ha-icon></div>
          ${items.length ? `<div class="sgrid">${items.join("")}</div>` : ""}
          ${(p.faults || []).some(on) && p.panel.reset_memories ? `<button class="small" data-press="${esc(p.panel.reset_memories)}">${t("Cancella memorie")}</button>` : ""}`;
      })();
    parts.batteria = vals.battery_voltage ? `
      <div class="card sbat">
        <div class="sbstate ${bCls}"><ha-icon icon="${bIcon}"></ha-icon>${t(bState)}</div>
        <div class="svals">
          ${tile("Tensione", "battery_voltage", "V", 1)}
          <div class="svalue" ${(out > 0 ? vals.battery_current_out : vals.battery_charge_current) ? `data-more="${esc(out > 0 ? vals.battery_current_out : vals.battery_charge_current)}"` : ""}><span class="sl">${t(out > 0 ? "Erogata" : "Carica")}</span><span class="sv">${current}</span></div>
          ${tile("Temperatura", "battery_temperature", "°C")}
          ${tile("Resistenza interna", "battery_resistance", "mΩ")}
        </div>
        <div class="scharts">
          ${this._sysChart(vals.battery_voltage, "Tensione", "V", 1)}
          ${this._sysChart(vals.battery_resistance, "Resistenza interna", "mΩ", 0)}
        </div>
      </div>` : "";
    parts.alimentatore = power || outputs ? `
      <div class="card spow">
        <div class="svals">
          ${tile("Uscita", "output_voltage", "V", 1)}
          ${tile("Corrente", "output_current", "mA")}
          ${tile("Switching", "switching_voltage", "V", 1)}
          ${tile("Caricabatterie", "charger_temperature", "°C")}
          ${tile("Diodo", "diode_temperature", "°C")}
        </div>
        ${outputs ? `<div class="prows"><div class="psrow phead"><span></span><span>${t("Tensione")}</span><span>${t("Corrente")}</span></div>${outputs}</div>` : ""}
      </div>` : "";
    // scenarios: what each one does to every area, as Prime/STUDIO programs it
    const prog = this._loadProgramming(p);
    const scen = prog?.scenarios ? Object.entries(prog.scenarios).sort((a, b) => Number(a[0]) - Number(b[0])) : [];
    if (scen.length) {
      const MODE = { total: ["Totale", "tot"], partial: ["Parziale", "par"], instant: ["Istantaneo", "ist"], disarmed: ["Disinserito", "dis"] };
      const areasP = (p.partitions || []).slice().sort((a, b) => a.partition_id - b.partition_id);
      const legend = Object.values(MODE).map(([l, c]) => `<span class="smode ${c}">${t(l)}</span>`).join("");
      const head = areasP.map((a) => `<th class="sca"><span>${esc(a.name || `${t("Area")} ${a.partition_id}`)}</span></th>`).join("");
      parts.scenari = `<div class="card sscen">
        <div class="slegend">${legend}<span class="smode none">${t("Invariata")}</span></div>
        <div class="sctwrap"><table class="sct"><thead><tr><th></th>${head}<th></th></tr></thead><tbody>
        ${scen.map(([sid, sc]) => {
          const btn = p.panel.scenario_buttons?.[sid];
          const eff = [["on", "Attiva"], ["off", "Al ripristino attiva"]].filter(([k]) => (sc[k] || []).length)
            .map(([k, l]) => `<div class="pgeff">${t(l)}: ${sc[k].map(esc).join(", ")}</div>`).join("");
          return `<tr><td class="scn">${btn ? this._star(p, `scen:${sid}`) : ""}<span>${esc(sc.name)}${eff}</span></td>${
            areasP.map((a) => {
              const m = MODE[sc.modes?.[a.partition_id]];
              return `<td class="scc"><span class="smode ${m ? m[1] : "none"}" title="${esc(`${a.name || ""}: ${m ? t(m[0]) : t("Invariata")}`)}">${m ? t(m[0]).charAt(0) : "–"}</span></td>`;
            }).join("")}<td class="scb">${btn ? `<button class="small" data-icon="mdi:play" data-press="${esc(btn)}" title="${t("Attiva")}"><ha-icon icon="mdi:play"></ha-icon></button>` : ""}</td></tr>`;
        }).join("")}
        </tbody></table></div>
      </div>`;
    }
    // phone book (numbers the panel calls / sends SMS to)
    const book = (prog?.phonebook || []).filter((x) => x.number);
    if (book.length) {
      const sms = book.some((x) => x.sms !== undefined);   // a Prime option
      // the events that call each number
      const calls = (x) => {
        const evs = prog.phone_events?.[x.index];
        return Array.isArray(evs) && evs.length && typeof evs[0] === "string"
          ? ` ${this._infoBtn(`phone:${x.index}`, `${x.name} · ${t("Eventi")}`, evs.map((e) => [e, "", "item"]))}` : "";
      };
      parts.rubrica = `<div class="card"><table class="pbook"><thead><tr><th></th><th>${t("Nome")}</th><th>${t("Numero")}</th>
        <th>${t("Tipo")}</th>${sms ? `<th>${t("Ricevi SMS")}</th>` : ""}</tr></thead><tbody>${book.map((x) => `<tr>
        <td class="pbn">${x.index}</td><td>${esc(x.name)}${calls(x)}</td><td class="pbnum">${esc(x.number)}</td>
        <td>${esc(t(x.type))}</td>${sms ? `<td>${x.sms ? `<ha-icon icon="mdi:check"></ha-icon>` : ""}</td>` : ""}</tr>`).join("")}</tbody></table></div>`;
    }
    // user codes (no PIN), readers and sirens, as Prime/STUDIO programs them
    const aNames = (ids) => {
      const all = (p.partitions || []).map((a) => a.partition_id);
      if (ids?.length && all.length && all.every((x) => ids.includes(x))) return t("tutte");
      return (ids || []).map((id) => (p.partitions || []).find((a) => a.partition_id === id)?.name || `${t("Area")} ${id + 1}`).join(", ") || t("nessuna");
    };
    const kv = (label, value) => value ? `<div class="pgrow"><span>${t(label)}</span><b>${esc(value)}</b></div>` : "";
    const codes = prog?.codes || [];
    if (codes.length) {
      // menus and outputs can be long lists: a button each, opening them in a popup
      const listBtn = (key, title, items, label, icon) => items.length
        ? this._infoBtn(key, title, items.map((x) => [x, "", "item"]), `${t(label)} (${items.length})`, icon) : "";
      parts.codici = `<div class="pgrid2">${codes.map((c, i) => `<div class="card pgc">
        <div class="pgt"><ha-icon icon="mdi:account-key-outline"></ha-icon><span>${esc(c.name)}</span>
          ${c.enabled === false ? `<i class="pgoff">${t("disabilitato")}</i>` : ""}</div>
        ${kv("Aree", aNames(c.areas))}${kv("Opzioni", (c.options || []).map((o) => t(o)).join(", "))}
        ${(c.menus || []).length || (c.outputs || []).length || (c.keys || []).length ? `<div class="pgbtns">
          ${listBtn(`code${i}:menu`, `${c.name} · ${t("Menu")}`, (c.menus || []).map((o) => t(o)), "Menu", "mdi:menu")}
          ${listBtn(`code${i}:out`, `${c.name} · ${t("Uscite")}`, c.outputs || [], "Uscite", "mdi:toggle-switch-outline")}
          ${listBtn(`code${i}:keys`, `${c.name} · ${t("Tasti F dopo il PIN")}`, c.keys || [], "Tasti F", "mdi:dialpad")}</div>` : ""}
      </div>`).join("")}</div>`;
    }
    const keysP = prog?.keys || [];
    if (keysP.length) {
      parts.chiavi = `<div class="pgrid2">${keysP.map((c) => `<div class="card pgc">
        <div class="pgt"><ha-icon icon="mdi:key-outline"></ha-icon><span>${esc(c.name)}</span>
          ${c.enabled === false ? `<i class="pgoff">${t("disabilitato")}</i>` : ""}</div>
        ${kv("Aree", aNames(c.areas))}${kv("Opzioni", (c.options || []).map((o) => t(o)).join(", "))}
        ${(c.functions || []).length ? `<div class="pgkeys">${c.functions.map((k) => `<span>${esc(k)}</span>`).join("")}</div>` : ""}
      </div>`).join("")}</div>`;
    }
    const progEv = prog?.prog_events || [];
    if (progEv.length) {
      parts.evprog = `<div class="card pgc">${progEv.map((e) =>
        `<div class="pgrow"><span>${e.name ? esc(e.name) : `${t("Evento")} ${e.index}`}</span><b class="pgf">${esc(e.formula)}${
          [["on", "Attiva"], ["off", "Al ripristino attiva"], ["calls", "Chiama"]].filter(([k]) => (e[k] || []).length)
            .map(([k, l]) => `<div class="pgeff">${t(l)}: ${e[k].map(esc).join(", ")}</div>`).join("")}</b></div>`).join("")}</div>`;
    }
    const readers = prog?.readers || [];
    if (readers.length) {
      const LED = { Rosso: "#e53935", Giallo: "#fbc02d", Verde: "#43a047", Blu: "#1e88e5" };
      parts.lettori = `<div class="pgrid2">${readers.map((r) => `<div class="card pgc">
        <div class="pgt"><ha-icon icon="mdi:nfc-variant"></ha-icon><span>${esc(r.name)}</span></div>
        ${kv("Aree", aNames(r.areas))}
        ${Object.entries(r.functions || {}).filter(([, f]) => f && f !== "—").map(([led, f]) =>
          `<div class="pgrow"><span><i class="pgled" style="background:${LED[led] || "#888"}"></i>${t(led)}</span><b>${esc(f)}</b></div>`).join("")}
      </div>`).join("")}</div>`;
    }
    const sirens = prog?.sirens || [];
    if (sirens.length) {
      parts.sirene = `<div class="pgrid2">${sirens.map((sv) => `<div class="card pgc">
        <div class="pgt"><ha-icon icon="mdi:alarm-light-outline"></ha-icon><span>${esc(sv.name)}</span></div>
        ${Object.entries(sv.events || {}).map(([title, evs]) =>
          `<div class="pgrow"><span>${t(title)}</span><b>${evs.length ? evs.map(esc).join("<br>") : t("nessun evento")}</b></div>`).join("")}
      </div>`).join("")}</div>`;
    }
    if (part) return parts[part] || "";
    // each section: its title with the ⭐ (also on the Dashboard)
    const NOSTAR = ["scenari", "rubrica", "codici", "chiavi", "lettori", "sirene", "evprog"];
    return [["stato", "Stato"], ["batteria", "Batteria"], ["alimentatore", "Alimentatore"], ["scenari", "Scenari"], ["rubrica", "Rubrica"],
      ["codici", "Codici utente"], ["chiavi", "Chiavi"], ["lettori", "Lettori"], ["sirene", "Sirene"],
      ["evprog", "Eventi programmabili"]].filter(([k]) => parts[k])
      // scenarios have a star each, the programming lists none: no star on those titles
      .map(([k, title]) => `<h2 class="gh">${NOSTAR.includes(k) ? "" : this._star(p, `sys:${k}`)}<span>${t(title)}</span></h2>${parts[k]}`).join("")
      // the programming still being read from the panel: say so, the sections follow
      + (!prog && this._prog?.loading && this._hass.user?.is_admin
        ? `<div class="card proglo"><span class="spin"></span>${t("Lettura della programmazione dalla centrale…")}</div>` : "")
      + (!prog && this._prog?.error ? `<div class="card proglo muted">${t("Programmazione non letta")}: ${esc(this._prog.error)}</div>` : "");
  }

  // opening the Centrale page: status and power supply read now
  _refreshStatus() {
    const p = this._p;
    if (!p?.entry_id || this._card || this._sysRefreshing) return;
    this._sysRefreshing = true; this._sig = ""; this._maybeRender();
    this._hass?.connection.sendMessagePromise({ type: "inim_alarm/refresh_status", entry_id: p.entry_id }).catch(() => {})
      .finally(() => { this._sysRefreshing = false; this._sig = ""; this._maybeRender(); });
  }

  // panel programming (area times, scenario modes, output options, keypad
  // areas, phone book): read once for administrators, shown in info popups
  _loadProgramming(p) {
    if (!this._hass.user?.is_admin || !p?.entry_id) return null;
    const cur = this._prog;
    if (cur?.entry === p.entry_id && (cur.loading || Date.now() - cur.at < (cur.error ? 60000 : 600000))) return cur.data || null;
    this._prog = { ...(cur?.entry === p.entry_id ? cur : {}), entry: p.entry_id, loading: true, at: Date.now() };
    this._hass.connection.sendMessagePromise({ type: "inim_alarm/programming", entry_id: p.entry_id })
      .then((data) => { this._prog = { entry: p.entry_id, at: Date.now(), data }; })
      .catch((err) => { this._prog = { entry: p.entry_id, at: Date.now(), error: err?.message || String(err) }; })
      .finally(() => { this._sig = ""; this._maybeRender(); });
    return cur?.entry === p.entry_id ? cur.data || null : null;
  }

  // an info button that opens a read-only popup (title, [[label, value], ...])
  _infoBtn(key, title, rows, label = "", icon = "mdi:information-outline") {
    this._perInfo = this._perInfo || {};
    this._perInfo[key] = [title, rows];
    return label
      ? `<button class="small" data-perinfo="${esc(key)}"><ha-icon icon="${icon}"></ha-icon>${esc(label)}</button>`
      : `<span class="pinfo" data-perinfo="${esc(key)}" title="${t("Dettagli")}"><ha-icon icon="${icon}"></ha-icon></span>`;
  }

  _loadPeripherals(p, refresh = false) {
    const cur = this._per;
    if (cur?.loading) return;
    if (!refresh && cur?.entry === p.entry_id && Date.now() - cur.at < (cur.error ? 5000 : 60000)) return;
    this._per = { ...(cur?.entry === p.entry_id ? cur : {}), entry: p.entry_id, loading: true, at: Date.now() };
    this._hass.connection.sendMessagePromise({ type: "inim_alarm/peripherals", entry_id: p.entry_id, refresh })
      .then((res) => {
        this._per = { entry: p.entry_id, at: Date.now(), items: res.peripherals || [] };
        // shown at once from the last reading, refreshed in the background: ask again shortly
        if (res.refreshing) {
          this._per.at = Date.now() - 55000;
          this._retryRead("per", () => this._tab === "periferiche" && this._loadPeripherals(this._p || p));
        }
      })
      .catch((err) => {
        this._per = { ...this._per, loading: false, error: err?.message || String(err), at: Date.now() };
        this._retryRead("per", () => this._tab === "periferiche" && this._loadPeripherals(this._p || p));
      })
      .finally(() => { this._sig = ""; this._maybeRender(); });
  }

  // a read that failed (panel not reachable): try again in 5 s by itself, even
  // if nothing on the page changes meanwhile (no redraw would ask again)
  _retryRead(key, read) {
    this._retryTimers = this._retryTimers || {};
    clearTimeout(this._retryTimers[key]);
    this._retryTimers[key] = setTimeout(() => {
      delete this._retryTimers[key];
      if (this.isConnected && !document.hidden) read();
    }, 5000);
  }

  // the panel's 80 icons: read once (on opening the tab), redrawn one by one
  _loadIcons(p, refresh = false, again = false) {
    const cur = this._icons;
    if (cur?.loading || (!refresh && !again && cur?.entry === p.entry_id && (cur.items || (cur.error && Date.now() - cur.at < 5000)))) return;
    // asked again (background refresh on the server): keep showing what we have
    this._icons = again && cur?.items ? { ...cur, loading: true } : { entry: p.entry_id, loading: true };
    this._hass.connection.sendMessagePromise({ type: "inim_alarm/icons", entry_id: p.entry_id, refresh })
      .then((res) => {
        this._icons = { entry: p.entry_id, items: res.icons || {}, users: res.users || {} };
        // shown at once from the last reading, refreshed in the background: ask again shortly
        if (res.refreshing) this._retryRead("icons", () => this._tab === "icone" && this._loadIcons(this._p || p, false, true));
      })
      .catch((err) => {
        this._icons = { entry: p.entry_id, error: err?.message || String(err), at: Date.now() };
        this._retryRead("icons", () => this._tab === "icone" && this._loadIcons(this._p || p));
      })
      .finally(() => { this._sig = ""; this._maybeRender(); });
  }

  _iconsTab(p) {
    this._loadIcons(p);
    const ic = this._icons || {};
    const refresh = `<button class="small" data-iconrefresh ${ic.loading ? "disabled" : ""}><ha-icon icon="mdi:refresh"></ha-icon>${t("Aggiorna")}</button>`;
    if (!ic.items) {
      return ic.error
        ? this._readError("Icone non lette", ic.error, refresh)
        : `<div class="card muted">${t("Lettura delle icone…")}</div>`;
    }
    const tiles = Object.keys(ic.items).map(Number).sort((a, b) => a - b).map((n) => {
      const rows = ic.items[n];
      const empty = !rows.some((r) => r.includes("#"));
      const users = (ic.users || {})[n] || [];
      const who = users.length ? `<em title="${esc(users.map(iconUserText).join("\n"))}"><span>${esc(users[0].kind === "shortcut" ? shortcutName(Number(users[0].name))
        : users[0].kind === "output_on" ? `${users[0].name} (ON)` : users[0].kind === "output_off" ? `${users[0].name} (OFF)` : users[0].name)}</span>${users.length > 1 ? `<b>+${users.length - 1}</b>` : ""}</em>` : "";
      return `<button class="itile ${empty ? "empty" : ""} ${users.length ? "used" : ""}" data-iconedit="${n}">${iconSvg(rows)}<span>${n}</span>${who}</button>`;
    }).join("");
    return `<div class="hint"><ha-icon icon="mdi:image-edit-outline"></ha-icon><span>${t("Le icone che la centrale mostra sulle tastiere. Toccane una per ridisegnarla: viene scritta nella centrale quando premi Salva.")}</span></div>
      <div class="igrid">${tiles}</div><div style="margin-top:10px">${refresh}</div>`;
  }

  // the next page of the log (older events), or with `top` the newest ones again
  _loadLog(p, top = false) {
    const cur = this._log?.entry === p.entry_id ? this._log : null;
    if (cur?.loading || (cur && !top && cur.next === null)) return;
    const first = !cur?.items;
    const log = this._log = cur || { entry: p.entry_id, next: 0 };
    log.loading = true; log.error = null;
    const seen = this._s(p.panel.log_events)?.attributes.events?.[0]?.timestamp;
    const { from, to } = this._logDays || {};
    const start = first && to ? { until: to } : { offset: top && !first ? 0 : log.next };
    this._hass.connection.sendMessagePromise({ type: "inim_alarm/log", entry_id: p.entry_id, ...start })
      .then((res) => {
        // an event logged meanwhile moves the pages by one: what is already here is left out
        const key = (e) => `${e.id}|${e.timestamp}|${e.type}`;
        const known = new Set((log.items || []).map(key));
        const fresh = (res.events || []).filter((e) => !known.has(key(e)));
        log.items = top && !first ? [...fresh, ...log.items] : [...(log.items || []), ...fresh];
        if (first || top) log.seen = seen;
        // older than the first day asked for: nothing more to read
        const last = (res.events || []).at(-1);
        if (first || !top) { log.next = from && last && last.timestamp.slice(0, 10) < from ? null : res.next; log.pages = (log.pages || 0) + 1; }
      })
      .catch((err) => {
        log.error = err?.message || String(err); log.errorAt = Date.now();
        this._retryRead("log", () => this._tab === "registro" && this._log === log && this._loadLog(this._p || p, top));
      })
      .finally(() => { log.loading = false; this._sig = ""; this._maybeRender(); if (first && log.items) this._loadLogStart(p); });
  }

  // the oldest day the panel still has: the calendar starts there
  _loadLogStart(p) {
    const starts = this._logStarts = this._logStarts || {};
    if (p.entry_id in starts) return;
    starts[p.entry_id] = null;
    this._hass.connection.sendMessagePromise({ type: "inim_alarm/log_start", entry_id: p.entry_id })
      .then((res) => { starts[p.entry_id] = res.day || null; this._sig = ""; this._maybeRender(); })
      .catch(() => { delete starts[p.entry_id]; });   // asked again the next time the log is opened
  }

  // the days to show ("YYYY-MM-DD", the panel's own): read again from there
  _setLogDays(from, to) {
    const min = this._logStarts?.[this._p?.entry_id];
    if (min) { if (from && from < min) from = min; if (to && to < min) to = min; }
    if (from && to && from > to) [from, to] = [to, from];
    this._logDays = from || to ? { from, to } : null;
    this._log = null;
    this._sig = ""; this._maybeRender();
  }

  _openLog() {
    this._logDays = null;
    this._log = null;   // from the newest event
    this._tab = "registro";
    this._sig = ""; this._maybeRender();
    const sc = this._scroller(); if (sc) sc.scrollTop = 0;
  }

  _logTab(p) {
    if (this._log?.entry !== p.entry_id) { this._log = null; this._loadLog(p); }
    const log = this._log;
    if (log.error && !log.loading && Date.now() - log.errorAt > 6000) this._loadLog(p);   // the page was hidden meanwhile
    const newest = this._s(p.panel.log_events)?.attributes.events?.[0]?.timestamp;
    const { from, to } = this._logDays || {};
    // with a last day the new events are not in the list
    if (log.items && !to && !log.loading && !log.error && newest && newest !== log.seen) this._loadLog(p, true);
    const now = new Date(), max = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
    // the date as written in Home Assistant's language, not in the browser's: the
    // browser's own field lies invisible on top of it and opens the calendar
    const min = this._logStarts?.[p.entry_id];
    const written = (v) => esc(new Date(`${v}T12:00`).toLocaleDateString(LOCALE(), { day: "2-digit", month: "2-digit", year: "numeric" }));
    const pick = (key, label, v) => `<label>${t(label)}<span class="dpick"><span>${v ? written(v) : "––/––/––––"}</span><ha-icon icon="mdi:calendar"></ha-icon>
      <input type="date" data-logday="${key}" ${min ? `min="${min}"` : ""} max="${max}" value="${v || ""}"></span></label>`;
    const days = `<div class="evdates">${pick("from", "Dal", from)}${pick("to", "Al", to)}${from || to
        ? `<button class="small" data-logclear title="${t("Togli le date")}" aria-label="${t("Togli le date")}"><ha-icon icon="mdi:close"></ha-icon></button>` : ""}${min ? `<span class="evsince">${t("Eventi dal")} ${written(min)}</span>` : ""}</div>`;
    const filters = `${days}<div class="evf">${EVENT_FILTERS.map(([k, label]) =>
      `<button class="evbtn ${this._evFilter === k ? "sel" : ""}" data-evf="${k}">${t(label)}</button>`).join("")}</div>`;
    if (!log.items) {
      return log.error ? this._readError("Registro non letto", log.error, "")
        : `<div class="card evlog">${filters}<div class="evend muted"><span class="spin"></span>${t(to ? "Ricerca degli eventi…" : "Lettura del registro…")}</div></div>`;
    }
    const evRe = EVENT_FILTERS.find(([k]) => k === this._evFilter)?.[2];
    const shown = log.items.filter((e) => (!evRe || evRe.test(e.type || ""))
      && (!from || e.timestamp.slice(0, 10) >= from) && (!to || e.timestamp.slice(0, 10) <= to));
    const dayOf = (d) => d.toLocaleDateString(LOCALE(), { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    const today = new Date(), yesterday = new Date(today); yesterday.setDate(today.getDate() - 1);
    const names = { [dayOf(today)]: `${t("Oggi")} · `, [dayOf(yesterday)]: `${t("Ieri")} · ` };
    let day = "";
    const rows = shown.map((e) => {
      const d = new Date(e.timestamp), k = eventKind(e.type), dd = isNaN(d) ? "" : dayOf(d);
      const head = dd && dd !== day ? `<div class="evday">${names[dd] || ""}${esc(dd)}</div>` : "";
      day = dd || day;
      return `${head}<div class="ev ${k.important ? "imp" : ""}" style="--k:${k.color}"><ha-icon icon="${k.icon}"></ha-icon>
        <span class="t">${isNaN(d) ? "" : esc(d.toLocaleTimeString(LOCALE(), { hour: "2-digit", minute: "2-digit", second: "2-digit" }))}</span>
        <span class="w">${esc(e.type)}</span>
        <span class="l">${esc([e.location, e.agent].filter(Boolean).join(" · "))}</span></div>`;
    }).join("");
    // a filter with few matches must not read the whole log by itself: after
    // some pages without anything new to show it waits for a tap
    const mark = `${this._evFilter}|${shown.length}`;
    if (log.mark !== mark) { log.mark = mark; log.markPage = log.pages; }
    const wait = evRe && log.pages - log.markPage >= 5;
    const foot = log.next === null ? `<div class="evend muted">${t(from || to ? (shown.length ? (from ? "Fine del periodo" : "Fine del registro") : "Nessun evento in questo periodo") : shown.length ? "Fine del registro" : "Nessun evento di questo tipo nel registro")}</div>`
      : log.error ? this._readError("Registro non letto", log.error, "")
      : wait && !log.loading ? `<div class="evend"><button class="small" data-logmore><ha-icon icon="mdi:history"></ha-icon>${t("Cerca più indietro")}</button></div>`
      : `<div class="evend muted" data-logend><span class="spin"></span>${t("Altri eventi…")}</div>`;
    return `<div class="card evlog">${filters}<div class="events">${rows}</div>${foot}</div>`;
  }

  // the end of the list in sight: read the next page
  _watchLogEnd() {
    this._logObs?.disconnect(); this._logObs = null;
    const end = this._tab === "registro" && this.shadowRoot.querySelector("[data-logend]");
    if (!end || this._log?.loading) return;
    this._logObs = new IntersectionObserver((seen) => {
      if (seen.some((x) => x.isIntersecting) && this._p && this._tab === "registro") this._loadLog(this._p);
    });
    this._logObs.observe(end);
  }

  _periphTab(p) {
    this._loadPeripherals(p);
    const per = this._per || {};
    const items = per.items;
    const refresh = `<button class="small" data-perrefresh ${per.loading ? "disabled" : ""}><ha-icon icon="mdi:refresh"></ha-icon>${t("Aggiorna")}</button>`;
    if (!items) {
      return per.error
        ? this._readError("Periferiche non lette", per.error, refresh)
        : `<div class="card muted">${t("Lettura delle periferiche…")}</div>`;
    }
    if (!items.length) return `<div class="card muted">${t("Nessuna periferica sul bus")}</div>`;
    const bad = items.filter((x) => x.fault).length;
    const summary = `<div class="ssum ${bad ? "bad" : ""}">
      <ha-icon icon="${bad ? "mdi:alert-circle" : "mdi:check-network-outline"}"></ha-icon>
      <b>${bad ? `${bad} ${t(bad === 1 ? "problema" : "problemi")}` : t("Nessun problema")}</b>
      <span class="muted">${items.length} ${t("periferiche")}</span>${refresh}</div>`;
    const admin = this._hass.user?.is_admin;
    const prog = this._loadProgramming(p);
    this._progKeypads = prog?.keypads || null;
    this._progKeypadDetails = prog?.keypad_details || null;
    this._progAreaName = (pid) => (p.partitions || []).find((a) => a.partition_id === Number(pid))?.name || `${t("Area")} ${pid}`;
    // what is wired where (native): in each card, the panel's own on top, the virtual ones at the end
    const wiring = this._wiring(p);
    const WKIND = { expansion: "espansione", keypad: "tastiera", domotic: "modulo" };
    const clamps = (key) => wiring.has(key) ? `<div class="pclamps">${wiring.get(key).rows}</div>` : "";
    const virt = [1, 2].filter((n) => wiring.has(`virtuale:${n}`));
    const virtCards = virt.map((n) => `<div class="pcard"><div class="phd"><ha-icon icon="mdi:cloud-outline"></ha-icon>
      <span class="pn">${t("Terminali virtuali")} ${n}</span></div>${clamps(`virtuale:${n}`)}</div>`).join("");
    const board = wiring.has("centrale:1") || wiring.has("scheda:1") || virt.length ? `<h2 class="gh"><span>${t("Centrale")}</span></h2>
      <div class="pgrid top">${wiring.has("centrale:1") || wiring.has("scheda:1") ? `<div class="pcard"><div class="phd"><ha-icon icon="mdi:shield-home-outline"></ha-icon><span class="pn">${esc(p.model || t("Centrale"))}</span></div>
        ${clamps("centrale:1")}${wiring.has("scheda:1") ? `<div class="wsub">${t("Uscite della centrale")}</div>${clamps("scheda:1")}` : ""}</div>` : ""}${virtCards}</div>` : "";
    // the kinds with one or two devices (sirens, isolators, readers, probes,
    // Nexus) side by side, as columns
    const SIDE = ["probe", "siren", "isolator", "reader", "nexus"];
    const group = ([kind, title]) => {
      const list = items.filter((x) => x.kind === kind);
      if (!list.length) return "";
      const card = (x) => this._periphCard(x, this._star(p, `per:${x.kind}:${x.index}`), "",
        WKIND[kind] ? clamps(`${WKIND[kind]}:${x.index}`) : "");
      const head = `<h2 class="gh"><span>${t(title)}</span><span class="n">${list.length}</span></h2>`;
      // side row: one column per device, the title over the first one of its kind
      if (SIDE.includes(kind)) return list.map((x, i) =>
        `<div class="pcol">${i ? `<h2 class="gh ghide" aria-hidden="true"><span>&nbsp;</span></h2>` : head}<div class="pcolcards">${card(x)}</div></div>`).join("");
      return `${head}<div class="pgrid">${list.map(card).join("")}</div>`;
    };
    const side = PERIPH_KINDS.filter(([kind]) => SIDE.includes(kind)).map(group).join("");
    const groups = PERIPH_KINDS.filter(([kind]) => !SIDE.includes(kind)).map(group).join("")
      + (side ? `<div class="prow">${side}</div>` : "");
    return summary + board + groups;
  }

  // one peripheral: drawing, name, state, then firmware, voltage and the rest
  _periphCard(x, star = "", mv = "", clamps = "") {
    const kind = x.kind;
    const one = (PERIPH_KINDS.find((k) => k[0] === kind) || [])[2] || "";
    const num = (v, d) => (v === null || v === undefined ? null : Number(v).toFixed(d).replace(".", ","));
    const name = x.name || `${t(one)} ${x.index}`;
    const state = kind === "isolator" ? (x.isolated ? t("Linea isolata") : "OK") : (x.fault ? t("Anomalia") : "OK");
    // sirens: alarm and fault (red when on), IN and the LED (green when on, as in Prime/STUDIO)
    const pill = ([k, label, cls]) => `<span class="pstate ${x.states[k] ? cls : ""}"><i></i>${t(label)}</span>`;
    // two rows: alarm and fault, then the IN-OUT states (as in Prime/STUDIO)
    const states = x.states ? `<div class="pstates">${[["alarm", "Allarme", "bad"], ["fault", "Guasto", "bad"]].map(pill).join("")}</div>
      <div class="pstates"><span class="psl">IN-OUT</span>${[["input", "IN", "on"], ["led", "LED", "on"]].map(pill).join("")}</div>` : "";
    const rows = [
      x.firmware ? `<span>Firmware</span><b>${esc(x.firmware)}</b>` : "",
      x.voltage != null && x.battery == null ? `<span>${t("Tensione")}</span><b>${num(x.voltage, 2)} V</b>` : "",
      x.line_voltage != null ? `<span>${t("Tensione linea")}</span><b>${num(x.line_voltage, 2)} V</b>` : "",
      x.battery != null ? `<span>${t("Tensione batteria")}</span><b>${num(x.battery, 2)} V</b>` : "",
      x.temperature != null ? `<span>${t("Temperatura")}</span><b>${num(x.temperature, 1)} °C</b>` : "",
      x.foam_left != null ? `<span>FOAM ${t("sx / dx")}</span><b>${Math.min(30, x.foam_left)} / ${Math.min(30, x.foam_right)}</b>` : "",
      x.tamper_level != null ? `<span>Tamper</span><b>${x.tamper_level}</b>` : "",
      x.current != null ? `<span>${t("Corrente")}</span><b>${x.current} mA</b>` : "",
      x.operator ? `<span>${t("Operatore")}</span><b>${esc(x.operator)}</b>` : "",
      x.signal != null ? `<span>${t("Segnale")}</span><b>${x.signal}%${x.signal_dbm != null ? ` <i>${x.signal_dbm} dBm</i>` : ""}</b>` : "",
      x.technology ? `<span>${t("Rete")}</span><b>${esc(x.technology)}</b>` : "",
      kind === "nexus" ? `<span>${t("Credito")}</span><b>${x.credit ? esc(x.credit) : "—"}</b>` : "",
    ].join("");
    // details in a popup (read only): shutter times, the Nexus SMS commands
    const key = `${kind}:${x.index}`;
    this._perInfo = this._perInfo || {};
    const secs = (ms) => `${num(ms / 1000, 1)} s`;
    const action = (c) => ({ scenario: `${t("Inserimento")}: ${c.target_name || ""}`, output: `${t("Attiva uscita")}: ${c.target_name || ""}`,
      stop_alarms: t("Ferma allarmi"), clear_calls: t("Cancella telefonate") }[c.action] || "—");
    const btns = [];
    if (x.up_time != null) {
      this._perInfo[`${key}:times`] = [`${name} · ${t("Tempi")}`, [[t("Salita"), secs(x.up_time)], [t("Discesa"), secs(x.down_time)],
        ...(x.extra_time ? [[t("Tempo aggiuntivo"), secs(x.extra_time)]] : [])]];
      btns.push(`<button class="small" data-perinfo="${key}:times"><ha-icon icon="mdi:timer-outline"></ha-icon>${t("Tempi")}</button>`);
    }
    const kpAreas = kind === "keypad" && this._progAreaName ? this._progKeypads?.[x.index] : null;
    if (kpAreas) {
      btns.push(this._infoBtn(`${key}:areas`, `${name} · ${t("Aree")}`,
        kpAreas.map((pid) => [this._progAreaName(pid), "✓"]), t("Aree"), "mdi:shield-home-outline"));
    }
    const kpDet = kind === "keypad" ? this._progKeypadDetails?.[x.index] : null;
    if (kpDet && (kpDet.keys?.length || kpDet.options?.length)) {
      btns.push(this._infoBtn(`${key}:keys`, `${name} · ${t("Tasti")}`,
        [...(kpDet.options?.length ? [[t("Opzioni"), kpDet.options.map((o) => t(o)).join(", ")]] : []),
          ...(kpDet.keys || []).map((k) => { const i = k.indexOf(": "); return [k.slice(0, i), k.slice(i + 2)]; })],
        t("Tasti"), "mdi:keyboard-outline"));
    }
    if (x.sms_commands?.length) {
      this._perInfo[`${key}:sms`] = [t("Comandi SMS"), x.sms_commands.map((c) => [c.text, action(c), "code"])];
      btns.push(`<button class="small" data-perinfo="${key}:sms"><ha-icon icon="mdi:message-text-outline"></ha-icon>${t("Comandi SMS")} (${x.sms_commands.length})</button>`);
    }
    const sms = btns.length ? `<div class="pbtns">${btns.join("")}</div>` : "";
    // tamper and missing, from the panel's status masks (status = [missing, tamper]); red when on
    const tamper = Array.isArray(x.status) && kind !== "isolator"
      ? `<div class="pstates">${[[1, "Sabotaggio"], [0, "Scomparsa"]].map(([i, label]) =>
        `<span class="pstate ${x.status[i] ? "bad" : ""}"><i></i>${t(label)}</span>`).join("")}</div>` : "";
    // home automation modules: [FUNCTION] mode, on one line
    const fun = x.function ? `<div class="pfun"><span class="ptag">${t({ shutter: "Avvolgibile", light: "Luce", generic: "Generica" }[x.function] || x.function)}</span>${
      x.mode ? esc(t({ smart_shutter: "Tapparella Smart", light_1_button_1_relay: "1 pulsante e 1 relè", light_2_buttons_2_relays: "2 pulsanti e 2 relè" }[x.mode] || x.mode)) : ""}</div>` : "";
    return `<div class="pcard ${x.fault ? "bad" : ""} ${x.states?.led ? "lit" : ""}">${mv}
      <div class="phd">${periphSvg(kind)}<span class="pn">${esc(name)}</span>
        <span class="pst ${x.fault ? "bad" : "ok"}">${state}</span>${star}</div>
      ${tamper}${states}${fun}${rows ? `<div class="pkv">${rows}</div>` : ""}${clamps}${sms}</div>`;
  }

  _climateTab(p) {
    return `${this._hass.user?.is_admin ? `<div class="hint"><ha-icon icon="mdi:star"></ha-icon><span>${t("I termostati con la stella compaiono anche nella <b>Dashboard</b>.")}</span></div>` : ""}
      <div class="tgrid">${this._thermoTiles(p, true)}</div>
      <h2 class="gh">${this._star(p, THERMO_GRAPH)}<span>${t("Ultime 24 ore")}</span></h2>
      <div class="slot" data-card="${THERMO_GRAPH}"></div>`;
  }

  _cardsTab(p, kind) {
    const items = kind === "radio" ? (p.radio || []) : (p.terminals || []);
    let intro = "";
    // SmartLiving: only a % per zone, no line state, so nothing to say about tampers
    if (kind === "terminali" && items.some((it) => this._s(it.resistance)?.attributes?.stato !== undefined)) {
      const bad = items.filter((it) => this._tampered(it));
      const open = items.filter((it) => {
        const a = this._s(it.resistance)?.attributes || {};
        return !this._tampered(it) && [a.stato, a.stato_zona_2].some((st) => st && st !== "riposo");
      }).length;
      intro = `<div class="card ${bad.length ? "" : "okbox"}">${bad.length
        ? `<h3><ha-icon icon="mdi:alert-outline"></ha-icon>${t("Terminali sabotati")} <span class="n">${bad.length}</span></h3>
           <div class="chips">${bad.map((t) => `<button class="chip red" data-more="${esc(t.resistance)}"><ha-icon icon="mdi:alert-circle"></ha-icon>${esc(this._name(t.resistance).replace(/^Terminali\s+/, ""))} · ${esc(this._s(t.resistance).attributes.stato)}</button>`).join("")}</div>`
        : `<ha-icon icon="mdi:check-circle"></ha-icon><div class="okt"><b>${t("Nessun sabotaggio sui terminali")}</b>${open
            ? `<span>${open} ${t(open === 1 ? "terminale con la zona aperta" : "terminali con la zona aperta")}</span>` : ""}</div>`}</div>`;
    }
    const slot = (it) => {
      const key = kind === "radio" ? `radio:${it.field}` : `term:${it.resistance}`;
      return `<div class="slot fs" data-card="${esc(key)}">${this._star(p, key)}</div>`;   // the ⭐: also on the Dashboard
    };
    // native terminals: one group per device (panel, expansion, keypad...), as in Periferiche
    if (kind === "terminali" && items.some((it) => it.pos)) {
      const KINDS = { centrale: [0, "Centrale"], tastiera: [1, "Tastiera"], espansione: [2, "Espansione"], modulo: [3, "Modulo domotico"], virtuale: [4, "Terminali virtuali"] };
      const groups = new Map();
      for (const it of items) {
        const [k, dev] = it.pos || ["altro", 0];
        const key = `${k}:${dev}`;
        if (!groups.has(key)) groups.set(key, { k, dev, items: [] });
        groups.get(key).items.push(it);
      }
      const closed = this._termClosed();
      const byClamp = (list) => list.slice().sort((a, b) => (a.pos?.[2] ?? 0) - (b.pos?.[2] ?? 0) || (a.pos?.[3] ? 1 : 0) - (b.pos?.[3] ? 1 : 0));
      const header = (key, title, n) => `<h2 class="gh tgh ${closed.includes(key) ? "shut" : ""}" data-tgroup="${esc(key)}"><ha-icon icon="mdi:chevron-down"></ha-icon><span>${esc(title)}</span><span class="n">${n}</span></h2>`;
      const sorted = [...groups.values()].sort((a, b) => (KINDS[a.k]?.[0] ?? 9) - (KINDS[b.k]?.[0] ?? 9) || a.dev - b.dev);
      let keypadsDone = false;
      const html = sorted.map((g) => {
        // the keypads: one section, all their clamps side by side (each card already says
        // "Tastiera 01 T01")
        if (g.k === "tastiera") {
          if (keypadsDone) return "";
          keypadsDone = true;
          const pads = sorted.filter((x) => x.k === "tastiera").flatMap((x) => byClamp(x.items));
          return header("tastiere", t("Tastiere"), pads.length)
            + (closed.includes("tastiere") ? "" : `<div class="cgrid ${kind}">${pads.map(slot).join("")}</div>`);
        }
        const key = `${g.k}:${g.dev}`;
        const title = g.k === "centrale" ? t("Centrale") : g.k === "altro" ? t("Altri")
          : g.k === "virtuale" ? `${t(KINDS[g.k][1])} ${g.dev}` : `${t(KINDS[g.k]?.[1] || g.k)} ${String(g.dev).padStart(2, "0")}`;
        return header(key, title, g.items.length) + (closed.includes(key) ? "" : `<div class="cgrid ${kind}">${byClamp(g.items).map(slot).join("")}</div>`);
      }).join("");
      return `${intro}${html}`;
    }
    return `${intro}<div class="cgrid ${kind}">${items.map(slot).join("")}</div>`;
  }

  // the Terminali groups closed in this browser
  _termClosed() {
    try { return JSON.parse(localStorage.getItem("inim-term-closed") || "[]"); } catch (e) { return []; }
  }

  // HA's own history graph of all the thermostats (as on the dashboard)
  _graphCard(p) {
    const box = document.createElement("div");
    let inner = null;
    Object.defineProperty(box, "hass", { set: (h) => { if (inner) inner.hass = h; } });
    (window.loadCardHelpers ? window.loadCardHelpers() : Promise.reject(new Error("no helpers"))).then((helpers) => {
      inner = helpers.createCardElement({
        type: "history-graph", hours_to_show: 24,
        entities: (p.thermostats || []).map((th) => ({ entity: th.entity, name: th.name || undefined })),
      });
      inner.hass = this._hass;
      box.appendChild(inner);
    }).catch(() => { box.innerHTML = `<div class="card muted">${t("Card non disponibile")}</div>`; });
    this._cards.set(THERMO_GRAPH, box);
    return box;
  }

  _placeCards() {
    const p = this._p;
    this.shadowRoot.querySelectorAll(".slot[data-card]").forEach((slot) => {
      const key = slot.dataset.card;
      let card = this._cards.get(key);
      if (!card && key === THERMO_GRAPH) card = this._graphCard(p);
      if (!card && key.startsWith("live:")) { card = this._liveCard(key.slice(5)); this._cards.set(key, card); }
      if (!card) {
        const [kind, id] = [key.slice(0, key.indexOf(":")), key.slice(key.indexOf(":") + 1)];
        const tag = kind === "radio" ? "inim-radio-card" : "inim-zone-gauge";
        if (!customElements.get(tag)) { slot.innerHTML = `<div class="card muted">${t("Card non disponibile")}</div>`; return; }
        card = document.createElement(tag);
        if (kind === "radio") {
          const r = (p.radio || []).find((x) => x.field === id) || {};
          card.setConfig({ field: id, battery: r.battery, name: r.name });
        } else {
          card.setConfig({ entity: id, compact: true });
        }
        this._cards.set(key, card);
      }
      card.hass = this._hass;
      slot.appendChild(card);
    });
  }

  _wire() {
    const root = this.shadowRoot;
    this._camWire(root);
    // the tab bar keeps its scroll position across redraws (on a phone it scrolls sideways)
    const bar = root.querySelector(".tabs");
    if (bar) {
      // a freshly drawn bar can be narrower for a moment (icons not sized yet): the browser then
      // clamps scrollLeft, so the wanted position is kept apart and put back before measuring
      const want = this._tabsScroll || 0;
      let settled = false;
      bar.scrollLeft = want;
      bar.addEventListener("scroll", () => { if (settled) this._tabsScroll = bar.scrollLeft; }, { passive: true });
      bar.addEventListener("touchstart", () => { settled = true; }, { passive: true, once: true });
      // the selected tab always fully in view, without moving the bar when it already is
      const reveal = () => {
        const sel = bar.isConnected && bar.querySelector(".tab.sel");
        if (!sel) return;
        if (!settled) bar.scrollLeft = want;
        const br = bar.getBoundingClientRect(), sr = sel.getBoundingClientRect();
        if (sr.left < br.left) bar.scrollLeft -= br.left - sr.left + 8;
        else if (sr.right > br.right) bar.scrollLeft += sr.right - br.right + 8;
        this._tabsScroll = bar.scrollLeft;
      };
      requestAnimationFrame(() => requestAnimationFrame(reveal));
      setTimeout(() => { reveal(); settled = true; }, 300);
    }
    // filter rows that scroll sideways on a phone keep their place across redraws
    [[".zfilters", "_zfScroll"], [".pfloors", "_pfScroll"]].forEach(([sel, key]) => {
      const row = root.querySelector(sel);
      if (!row) return;
      row.scrollLeft = this[key] || 0;
      row.addEventListener("scroll", () => { this[key] = row.scrollLeft; }, { passive: true });
    });
    // so do the settings tables (notifications, visible tabs) when a box is ticked
    this._ntScroll = this._ntScroll || {};
    root.querySelectorAll(".ntable").forEach((tbl, i) => {
      tbl.scrollLeft = this._ntScroll[i] || 0;
      tbl.addEventListener("scroll", () => { this._ntScroll[i] = tbl.scrollLeft; }, { passive: true });
    });
    const menu = root.querySelector("ha-menu-button");
    if (menu) { menu.hass = this._hass; menu.narrow = this._narrow; }
    root.querySelector("select.entry")?.addEventListener("change", (e) => {
      this._entry = Number(e.target.value);
      this._askedEntry = null;
      try { localStorage.setItem("inim-panel-entry", this._p?.entry_id || ""); } catch (err) { /* no storage */ }
      this._sig = ""; this._maybeRender();
    });
    root.querySelectorAll("span[data-cover], .srow .zmain[data-more]").forEach((el) => el.addEventListener("click", (e) => {
      e.stopPropagation();
      InimCoverDialog.open(this._hass, el.dataset.cover || el.dataset.more);
    }));
    root.querySelector("[data-sysrefresh]")?.addEventListener("click", (e) => {
      e.stopPropagation();
      this._refreshStatus();
    });
    root.querySelectorAll("[data-hidrow]").forEach((el) => el.addEventListener("click", () => el.classList.toggle("open")));
    // Terminali: a group's title opens or closes it (remembered in this browser)
    root.querySelectorAll("[data-tgroup]").forEach((el) => el.addEventListener("click", () => {
      const key = el.dataset.tgroup, closed = this._termClosed();
      const next = closed.includes(key) ? closed.filter((k) => k !== key) : [...closed, key];
      try { localStorage.setItem("inim-term-closed", JSON.stringify(next)); } catch (e) { /* only for this view */ }
      this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-logall]").forEach((el) => el.addEventListener("click", () => this._openLog()));
    root.querySelectorAll("[data-logday]").forEach((el) => el.addEventListener("click", () => {
      try { el.showPicker(); } catch (e) { /* the browser opens it by itself */ }
    }));
    root.querySelectorAll("[data-logday]").forEach((el) => el.addEventListener("change", () => {
      // a year being typed (0002…) is not a date yet
      if (el.value && el.value < "2000") return;
      const days = { ...(this._logDays || {}), [el.dataset.logday]: el.value || undefined };
      this._setLogDays(days.from, days.to);
    }));
    root.querySelector("[data-logclear]")?.addEventListener("click", () => this._setLogDays());
    root.querySelector("[data-logmore]")?.addEventListener("click", () => {
      if (!this._log || !this._p) return;
      this._log.markPage = this._log.pages;
      this._loadLog(this._p);
      this._sig = ""; this._maybeRender();
    });
    this._watchLogEnd();
    root.querySelector("[data-perrefresh]")?.addEventListener("click", (e) => {
      e.stopPropagation();
      if (this._p) this._loadPeripherals(this._p, true);
      this._sig = ""; this._maybeRender();
    });
    root.querySelector("[data-iconrefresh]")?.addEventListener("click", (e) => {
      e.stopPropagation(); if (this._p) this._loadIcons(this._p, true); this._sig = ""; this._maybeRender();
    });
    root.querySelectorAll("[data-iconedit]").forEach((el) => el.addEventListener("click", (e) => {
      e.stopPropagation();
      const n = Number(el.dataset.iconedit), p = this._p;
      if (!p || !this._icons?.items) return;
      InimIconDialog.open(this._hass, p.entry_id, n, this._icons.items[n], (this._icons.users || {})[n] || [], (no, rows) => {
        if (this._icons?.items) { this._icons.items[no] = rows; this._sig = ""; this._maybeRender(); }
      });
    }));
    root.querySelectorAll("[data-thermo]").forEach((el) => el.addEventListener("click", (e) => {
      if (e.target.closest("[data-fav], .mv, [data-press]")) return;
      e.stopPropagation();
      InimThermoDialog.open(this._hass, el.dataset.thermo, el.dataset.thermosensor);
    }));
    root.querySelectorAll("[data-perinfo]").forEach((el) => el.addEventListener("click", (e) => {
      e.stopPropagation();
      const info = this._perInfo?.[el.dataset.perinfo];
      if (info) InimInfoDialog.open(info[0], info[1]);
    }));
    root.querySelector("[data-sysall]")?.addEventListener("click", () => { this._sysAll = !this._sysAll; this._sig = ""; this._maybeRender(); });
    root.querySelectorAll("[data-more]").forEach((el) => el.addEventListener("click", (e) => {
      if (e.target.closest("[data-press]") || el.closest(".srow")) return;
      const id = el.dataset.more;
      if (id) this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: id }, bubbles: true, composed: true }));
    }));
    // clear memories / include all: the first tap asks, a second one within 4 s does it
    const confirmLook = (el, on) => {
      if (!el.dataset.label) el.dataset.label = el.textContent.trim();
      el.classList.toggle("confirm", !!on);
      el.innerHTML = on ? `<ha-icon icon="mdi:alert-circle-outline"></ha-icon>${t("Tocca di nuovo per confermare")}`
        : `<ha-icon icon="${el.dataset.icon || "mdi:eraser"}"></ha-icon>${esc(el.dataset.label)}`;
    };
    root.querySelectorAll("[data-press]").forEach((el) => {
      const pending = this._pressAsk && this._pressAsk.id === el.dataset.press && Date.now() < this._pressAsk.until;
      confirmLook(el, pending);
      el.addEventListener("click", (e) => {
        e.stopPropagation();
        const id = el.dataset.press;
        if (this._pressAsk && this._pressAsk.id === id && Date.now() < this._pressAsk.until) {
          this._pressAsk = null;
          this._hass.callService("button", "press", { entity_id: id });
          el.classList.remove("confirm");
          el.innerHTML = `<ha-icon icon="mdi:check"></ha-icon>${t("Fatto")}`;
          return;
        }
        this._pressAsk = { id, until: Date.now() + 4000 };
        confirmLook(el, true);
        clearTimeout(this._pressAskT);
        this._pressAskT = setTimeout(() => {
          this._pressAsk = null;
          this.shadowRoot?.querySelectorAll(`[data-press="${id}"]`).forEach((b) => confirmLook(b, false));
        }, 4000);
      });
    });
    // arm/disarm: hold for 1.2 s (a filling bar), so a stray tap on a wall tablet does nothing
    // alarm modes: a tap is enough (the popup is already a second step, and on the tablet
    // nobody presses them by mistake)
    root.querySelectorAll("button.act[data-service]").forEach((el) => el.addEventListener("click", (e) => {
      e.stopPropagation();
      this._action(el.dataset.service);
    }));
    root.querySelectorAll("[data-holdtoggle]").forEach((el) => holdButton(el, () => {
      if (!this._reorder) this._send(el.dataset.holdtoggle, el.dataset.what || "", "homeassistant", "toggle", true);
    }, () => { if (!this._reorder) { nudge(null, el); this._toast(t("Tieni premuto per confermare")); } }, 700));
    root.querySelectorAll("[data-holdset]").forEach((el) => el.addEventListener("click", (e) => {
      e.stopPropagation();
      this._toggleHold(el.dataset.holdset);
    }));
    root.querySelector("[data-fold=events]")?.addEventListener("click", () => {
      this._eventsHidden = !this._eventsHidden;
      try { localStorage.setItem("inim-panel-events-hidden", this._eventsHidden ? "1" : "0"); } catch (e) { /* no storage */ }
      this._saveUi("eventsHidden", this._eventsHidden);
      this._sig = ""; this._maybeRender();
    });
    root.querySelector("[data-fold=open]")?.addEventListener("click", () => {
      this._openHidden = !this._openHidden;
      try { localStorage.setItem("inim-panel-open-hidden", this._openHidden ? "1" : "0"); } catch (e) { /* no storage */ }
      this._saveUi("openHidden", this._openHidden);
      this._sig = ""; this._maybeRender();
    });
    root.querySelectorAll("[data-fold=mem], [data-fold=byp], [data-fold=flt]").forEach((el) => el.addEventListener("click", () => {
      const k = el.dataset.fold;
      if (this._boxFolds.has(k)) this._boxFolds.delete(k); else this._boxFolds.add(k);
      try { localStorage.setItem("inim-panel-box-folds", JSON.stringify([...this._boxFolds])); } catch (e) { /* no storage */ }
      this._saveUi("boxFolds", [...this._boxFolds]);
      this._sig = ""; this._maybeRender();
    }));
    root.querySelector("[data-fold=week]")?.addEventListener("click", () => {
      this._weekHidden = !this._weekHidden;
      try { localStorage.setItem("inim-panel-week-hidden", this._weekHidden ? "1" : "0"); } catch (e) { /* no storage */ }
      this._saveUi("weekHidden", this._weekHidden);
      this._sig = ""; this._maybeRender();
    });
    root.querySelectorAll(".wseg").forEach((el) => el.addEventListener("click", () => {
      this._weekTip = el.dataset.tip;
      const tip = root.querySelector(".wtip"); if (tip) tip.textContent = this._weekTip;
    }));
    root.querySelector("[data-fold=house]")?.addEventListener("click", () => {
      this._houseHidden = !this._houseHidden;
      try { localStorage.setItem("inim-panel-house-hidden", this._houseHidden ? "1" : "0"); } catch (e) { /* no storage */ }
      this._sig = ""; this._maybeRender();
    });
    root.querySelectorAll("[data-dfloor]").forEach((el) => el.addEventListener("click", (e) => {
      e.stopPropagation();
      this._planIdx = Number(el.dataset.dfloor); this._savePlanView(); this._sig = ""; this._maybeRender();
    }));
    // "Aree" heading: tap to hide/show the areas (remembered on this device)
    root.querySelector("[data-fold=areas]")?.addEventListener("click", () => {
      this._areasHidden = !this._areasHidden;
      try { localStorage.setItem("inim-panel-areas-hidden", this._areasHidden ? "1" : "0"); } catch (e) { /* no storage */ }
      this._saveUi("areasHidden", this._areasHidden);
      this._sig = ""; this._maybeRender();
    });
    root.querySelector("[data-saver]")?.addEventListener("click", (e) => {
      e.stopPropagation();
      this._saving = false; this._lastTouch = Date.now();
      this._sig = ""; this._maybeRender();
    });
    root.querySelector("[data-start]")?.addEventListener("change", (e) => {
      try { localStorage.setItem("inim-panel-start", e.target.value); } catch (err) { /* no storage */ }
    });
    root.querySelector("[data-suspend-duration]")?.addEventListener("change", (e) => {
      this._hass.callService("select", "select_option", { entity_id: this._p.panel.link_suspend_duration, option: e.target.value })
        .catch((err) => this._toast(`${t("Errore")}: ${err?.message || err}`));
    });
    root.querySelectorAll("[data-suspend]").forEach((el) => el.addEventListener("click", async () => {
      const on = el.dataset.suspend === "on";
      if (on && !window.confirm(t("Sospendere il collegamento con la centrale? Finché è sospeso l'allarme non viene controllato da Home Assistant."))) return;
      try {
        await this._hass.callService("switch", on ? "turn_on" : "turn_off", { entity_id: this._p.panel.link_suspend });
      } catch (err) {
        this._toast(`${t("Errore")}: ${err?.message || err}`);
      }
    }));
    root.querySelector("[data-saver-on]")?.addEventListener("change", () => {
      this._saverOn = !this._saverOn;
      try { localStorage.setItem("inim-panel-saver", this._saverOn ? "1" : "0"); } catch (e) { /* no storage */ }
      this._sig = ""; this._maybeRender();
    });
    root.querySelector("[data-simple-icons]")?.addEventListener("change", () => {
      SIMPLE_ZONE_ICONS = !SIMPLE_ZONE_ICONS;
      this._saveUi("zoneIcons", SIMPLE_ZONE_ICONS ? "simple" : "name");
      this._sig = ""; this._maybeRender();
    });
    root.querySelector("[data-sound]")?.addEventListener("change", () => {
      this._sound = !this._sound;
      try { localStorage.setItem("inim-panel-sound", this._sound ? "1" : "0"); } catch (e) { /* no storage */ }
      this._unlockAudio();
      this._sig = ""; this._maybeRender();
    });
    root.querySelectorAll("button.key").forEach((el) => el.addEventListener("click", () => this._key(el.dataset.key)));
    root.querySelectorAll("button.tab, button.sound[data-tab]").forEach((el) => el.addEventListener("click", () => {
      // where the bar must sit for the touched tab to be fully visible, worked out before the redraw
      // so the new bar is drawn already in place (no shift a moment later)
      if (bar && el.classList.contains("tab")) {
        const br = bar.getBoundingClientRect(), sr = el.getBoundingClientRect();
        let x = bar.scrollLeft;
        if (sr.left < br.left) x -= br.left - sr.left + 8;
        else if (sr.right > br.right) x += sr.right - br.right + 8;
        this._tabsScroll = Math.max(0, Math.min(x, bar.scrollWidth - bar.clientWidth));
      }
      this._tab = el.dataset.tab;
      if (this._tab === "registro") this._log = null;   // from the newest event
      if (this._tab === "centrale") this._refreshStatus();
      // the settings are not a place to come back to
      if (this._tab !== "notifiche") try { localStorage.setItem("inim-panel-last-tab", this._tab); } catch (e) { /* no storage */ }
      this._sig = ""; this._maybeRender();
    }));
    root.querySelector(".ov-disarm")?.addEventListener("click", () => this._action("alarm_disarm"));
    root.querySelector("[data-ovhide]")?.addEventListener("click", () => { this._overlayHidden = true; this._sig = ""; this._maybeRender(); });
    // the chosen filter stays in sight when the row scrolls sideways (phone)
    const evRow = root.querySelector(".evf"), evSel = evRow?.querySelector(".sel");
    if (evRow && evSel && evRow.scrollWidth > evRow.clientWidth) evRow.scrollLeft = evSel.offsetLeft - evRow.offsetLeft - 8;
    root.querySelectorAll("[data-evf]").forEach((el) => el.addEventListener("click", () => {
      // keep the list as tall as it was: switching filter doesn't move the page
      // (mobile; on a wide screen the list fills the side column anyway)
      const box = root.querySelector(".events:not(.camlist)");
      if (box && this._narrow) this._evMinH = Math.max(this._evMinH || 0, box.offsetHeight);
      this._evFilter = el.dataset.evf;
      // remembered, like the other choices of the panel
      try { localStorage.setItem("inim-panel-ev-filter", this._evFilter); } catch (e) { /* no storage */ }
      this._saveUi("evFilter", this._evFilter);
      this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-outf]").forEach((el) => el.addEventListener("click", (e) => {
      e.stopPropagation();
      this._outFilter = el.dataset.outf;
      try { localStorage.setItem("inim-panel-out-filter", this._outFilter); } catch (e2) { /* no storage */ }
      this._saveUi("outFilter", this._outFilter);
      this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-walk]").forEach((el) => el.addEventListener("click", async () => {
      const p = this._p, act = el.dataset.walk;
      if (act === "start") this._walkStart(p);
      else if (act === "stop") { this._walkStop(p); this._walkShown = true; }
      else if (act === "close") this._walkDone = null;
      else if (act === "copy") {
        try { await navigator.clipboard.writeText(this._walkDone?.text || ""); this._toast(t("Copiato")); } catch (e) { this._toast(t("Copia non riuscita")); }
        return;
      }
      this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("button.filter").forEach((el) => el.addEventListener("click", () => {
      this._zoneFilter = el.dataset.filter; this._sig = ""; this._maybeRender();
      try { localStorage.setItem("inim-panel-zone-filter", this._zoneFilter); } catch (e) { /* no storage */ }
    }));
    root.querySelectorAll("[data-failpick]").forEach((el) => el.addEventListener("change", () => {
      const f = this._armFail; if (!f) return;
      if (el.checked) f.pick.add(el.dataset.failpick); else f.pick.delete(el.dataset.failpick);
      this._sig = ""; this._maybeRender();
    }));
    const fw = root.querySelector("dialog.flowdlg");
    if (fw) {
      try { fw.showModal(); } catch (e) { fw.setAttribute("open", ""); }
      const wclose = () => {
        if (this._flow?.phase === "run") this._flow.hidden = true; else { this._flow = null; this._armFail = null; }
        this._sig = ""; this._maybeRender();
      };
      fw.addEventListener("cancel", (e) => { e.preventDefault(); wclose(); });
      fw.addEventListener("click", (e) => { if (e.target === fw) wclose(); });   // tap outside
      fw.querySelectorAll("[data-flowclose]").forEach((el) => el.addEventListener("click", wclose));
    }
    const fd = root.querySelector("dialog.faildlg");
    if (fd) {
      try { fd.showModal(); } catch (e) { fd.setAttribute("open", ""); }
      const fclose = () => { this._armFail = null; this._sig = ""; this._maybeRender(); };
      fd.addEventListener("cancel", (e) => { e.preventDefault(); fclose(); });
      fd.addEventListener("click", (e) => { if (e.target === fd) fclose(); });   // tap outside
    }
    root.querySelectorAll("[data-fail]").forEach((el) => el.addEventListener("click", () => {
      const f = this._armFail;
      this._armFail = null;
      if (this._flow) {
        if (f && el.dataset.fail === "retry") this._flow = { phase: "run", service: f.service, at: Date.now(), excluding: true };
        else { this._flow = null; this._armDlg = false; }
      }
      if (f && el.dataset.fail === "retry") this._excludeAndRetry(f);
      this._sig = ""; this._maybeRender();
    }));
    this._wirePlan(root);
    root.querySelectorAll("[data-camtoggle]").forEach((el) => el.addEventListener("change", () => this._toggleCamera(el.dataset.camtoggle)));
    root.querySelectorAll("[data-cammove]").forEach((el) => el.addEventListener("click", (e) => {
      e.preventDefault(); this._moveCamera(el.dataset.cammove, Number(el.dataset.step));
    }));
    root.querySelectorAll("[data-tabuser]").forEach((el) => el.addEventListener("change", () => this._setHiddenTabs(el.dataset.tabuser, el.value, el.checked)));
    root.querySelectorAll("[data-nphone]").forEach((el) => el.addEventListener("change", () => {
      const id = el.dataset.nphone;
      const set = new Set(this._notify.phones[id] || []);
      if (el.checked) set.add(el.value); else set.delete(el.value);
      this._notify.phones = { ...this._notify.phones, [id]: [...set] };
      this._sig = ""; this._maybeRender();
      this._saveNotify();
    }));
    root.querySelector("[data-ntev]")?.addEventListener("change", (e) => { this._ntEv = e.target.value; this._testAsk = 0; this._sig = ""; this._maybeRender(); });
    root.querySelector("[data-ntto]")?.addEventListener("change", (e) => { this._ntTo = e.target.value; this._testAsk = 0; this._sig = ""; this._maybeRender(); });
    // the first tap asks, a second one within 4 s sends
    root.querySelector("[data-notifytest]")?.addEventListener("click", async () => {
      if (!(this._testAsk && Date.now() < this._testAsk)) {
        this._testAsk = Date.now() + 4000;
        clearTimeout(this._testAskT);
        this._testAskT = setTimeout(() => { this._testAsk = 0; this._sig = ""; this._maybeRender(); }, 4000);
        this._sig = ""; this._maybeRender();
        return;
      }
      this._testAsk = 0; this._sig = ""; this._maybeRender();
      const msg = { type: "inim_alarm/notify_test", entry_id: this._p.entry_id, event: this._ntEv || "triggered" };
      if (this._ntTo) msg.target = this._ntTo;
      try {
        const r = await this._hass.connection.sendMessagePromise(msg);
        this._toast(r.sent ? `${t("Notifica di prova inviata")}: ${r.sent}` : t("Nessun telefono ha questa notifica attiva"));
      } catch (err) { this._toast(`${t("Notifica non inviata")}: ${err?.message || ""}`); }
    });
    root.querySelector("[data-export]")?.addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      try {
        await this._downloadFile(`/api/inim_alarm/backup/${this._p.entry_id}`, "inim-backup.zip");
        this._toast(t("Backup scaricato"));
      } catch (err) {
        this._toast(`${t("Export non riuscito")}: ${err?.message || t("errore")}`);
      } finally { btn.disabled = false; }
    });
    root.querySelector("[data-txt-export]")?.addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      try {
        await this._downloadFile(`/api/inim_alarm/panel-export/${this._p.entry_id}`, "inim-centrale.txt");
        this._toast(t("Fotografia scaricata"));
      } catch (err) {
        this._toast(`${t("Export non riuscito")}: ${err?.message || t("errore")}`);
      } finally { btn.disabled = false; }
    });
    root.querySelector("[data-import]")?.addEventListener("click", () => {
      root.querySelector("[data-import-file]")?.click();
    });
    root.querySelector("[data-import-file]")?.addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      e.target.value = "";
      if (!file) return;
      if (!confirm(t("Ripristinare da questo backup? Le piantine, i preferiti, i colori, le telecamere e le impostazioni verranno sovrascritti. Serve un riavvio dopo."))) return;
      const btn = root.querySelector("[data-import]");
      if (btn) btn.disabled = true;
      try {
        const body = await file.arrayBuffer();
        const token = this._hass.auth?.data?.access_token;
        const res = await fetch(`/api/inim_alarm/restore/${this._p.entry_id}`, {
          method: "POST",
          headers: { "Content-Type": "application/zip", ...(token ? { authorization: `Bearer ${token}` } : {}) },
          body,
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const out = await res.json();
        this._toast(`${t("Backup ripristinato")}. ${t("Riavvia Home Assistant per applicarlo.")} (${out.restored || 0} ${t("file")})`);
      } catch (err) {
        this._toast(`${t("Ripristino non riuscito")}: ${err?.message || t("errore")}`);
      } finally { if (btn) btn.disabled = false; }
    });
    root.querySelector("[data-nmute-min]")?.addEventListener("change", (e) => {
      this._muteMinutes = Number(e.target.value);
      this._sig = ""; this._maybeRender();
    });
    root.querySelector("[data-nmute]")?.addEventListener("click", async (e) => {
      const minutes = Number(e.currentTarget.dataset.nmute);
      try {
        const r = await this._hass.connection.sendMessagePromise({ type: "inim_alarm/notify_mute", entry_id: this._p.entry_id, minutes });
        this._notify.muteUntil = r.mute_until;
        this._sig = ""; this._maybeRender();
        // back to normal on its own: redraw when the hour is over
        clearTimeout(this._muteT);
        if (r.mute_until) this._muteT = setTimeout(() => { this._sig = ""; this._maybeRender(); }, new Date(r.mute_until) - Date.now() + 1000);
      } catch (err) { this._toast(`${t("Scelta non salvata")}: ${err?.message || t("errore")}`); }
    });
    root.querySelectorAll("[data-zonecam]").forEach((el) => el.addEventListener("change", () => this._setZoneCamera(el.dataset.zonecam, el.value)));
    root.querySelectorAll("[data-reorder]").forEach((b) => b.addEventListener("click", () => {
      this._reorder = !this._reorder; this._sig = ""; this._maybeRender();
    }));
    root.querySelectorAll("[data-move]").forEach((el) => el.addEventListener("click", (e) => {
      e.stopPropagation();
      this._moveFavorite(el.dataset.move, Number(el.dataset.dir));
    }));
    root.querySelectorAll("[data-toggle]").forEach((el) => el.addEventListener("click", (e) => {
      e.stopPropagation();
      if (this._reorder) return;
      // excluding / including a zone changes the protection: the first tap asks ("Conferma"),
      // a second one within 4 s sends it, as for clearing memories
      if (el.dataset.confirm) {
        const id = el.dataset.toggle;
        if (!(this._toggleAsk === id && Date.now() < this._toggleAskUntil)) {
          this._toggleAsk = id; this._toggleAskUntil = Date.now() + 4000;
          el.dataset.label ??= el.textContent.trim();
          el.classList.add("confirm"); el.textContent = t("Conferma");
          clearTimeout(this._toggleAskT);
          this._toggleAskT = setTimeout(() => {
            this._toggleAsk = null;
            el.classList.remove("confirm"); el.textContent = el.dataset.label;
            this._sig = ""; this._maybeRender();   // (the button may have been drawn again meanwhile)
          }, 4000);
          return;
        }
        this._toggleAsk = null; clearTimeout(this._toggleAskT);
      }
      this._send(el.dataset.toggle, el.dataset.what || "", "homeassistant", "toggle", el.classList.contains("otile"));
    }));
    root.querySelectorAll("[data-timeredit]").forEach((el) => el.addEventListener("click", (e) => {
      if (this._reorder || e.target.closest("[data-toggle], [data-fav], [data-move]")) return;
      InimTimerDialog.open(this._hass, el.dataset.timeredit, Number(el.dataset.timerno));
    }));
    root.querySelectorAll("[data-fav]").forEach((el) => el.addEventListener("click", (e) => {
      e.stopPropagation();
      this._toggleFavorite(el.dataset.fav);
    }));
    root.querySelectorAll("[data-cover]").forEach((el) => el.addEventListener("click", (e) => {
      e.stopPropagation();
      this._hass.callService("cover", el.dataset.cover, { entity_id: el.dataset.id });
      el.classList.remove("sent"); void el.offsetWidth; el.classList.add("sent");
    }));
  }

  async _send(id, what, domain, service, ackOnCall = false) {
    this._busy.set(id, { at: Date.now(), lu: this._hass.states[id]?.last_updated, what });
    this._sig = ""; this._maybeRender();
    this._toast(`${t("Comando inviato")}: ${what}`);
    setTimeout(() => { this._sig = ""; this._maybeRender(); }, 10500);
    try {
      await this._hass.callService(domain, service, { entity_id: id });
      // outputs: HA returns only once the panel took the command; pulse outputs (gates, garage) never change state
      if (ackOnCall) { this._busy.delete(id); this._sig = ""; this._maybeRender(); }
    } catch (err) {
      this._busy.delete(id);
      this._toast(`${t("Comando non riuscito")}: ${err?.message || what}`);
      this._sig = ""; this._maybeRender();
    }
  }

  // move a favorite before/after the next one of its own kind (output, shutter, thermostat)
  async _moveFavorite(id, dir) {
    const p = this._p;
    const kind = (x) => x.split(".")[0] === "camera" ? "camera" : x.split(".")[0] === "cover" ? "cover"
      : (p.thermostats || []).some((th) => th.entity === x) ? "thermo"
      : (p.timers || []).some((tm) => tm.active === x) ? "timer" : "output";
    const list = [...(p.favorites || [])];
    const same = list.filter((x) => kind(x) === kind(id));
    const i = same.indexOf(id), j = i + dir;
    if (i < 0 || j < 0 || j >= same.length) return;
    const a = list.indexOf(id), b = list.indexOf(same[j]);
    [list[a], list[b]] = [list[b], list[a]];
    p.favorites = list;
    this._sig = ""; this._maybeRender();
    try {
      await this._hass.connection.sendMessagePromise({ type: "inim_alarm/set_favorites", entry_id: p.entry_id, entities: list });
    } catch (err) {
      this._toast(`${t("Preferiti non salvati")}: ${err?.message || t("errore")}`);
    }
  }

  async _toggleHold(id) {
    const p = this._p;
    const list = new Set(p.hold || []);
    if (list.has(id)) list.delete(id); else list.add(id);
    p.hold = [...list];
    this._sig = ""; this._maybeRender();
    try {
      await this._hass.connection.sendMessagePromise({ type: "inim_alarm/set_hold", entry_id: p.entry_id, entities: p.hold });
    } catch (err) {
      this._toast(`${t("Scelta non salvata")}: ${err?.message || t("errore")}`);
    }
  }

  async _toggleFavorite(id) {
    const p = this._p;
    const list = new Set(p.favorites || []);
    if (list.has(id)) list.delete(id); else list.add(id);
    p.favorites = [...list];
    this._sig = ""; this._maybeRender();
    try {
      await this._hass.connection.sendMessagePromise({ type: "inim_alarm/set_favorites", entry_id: p.entry_id, entities: p.favorites });
    } catch (err) {
      this._toast(`${t("Preferiti non salvati")}: ${err?.message || t("errore")}`);
    }
  }

  _toast(message) {
    // the same message again within 3 s (double tap, double event): once is enough
    if (this._lastToast === message && Date.now() - this._lastToastAt < 3000) return;
    this._lastToast = message; this._lastToastAt = Date.now();
    this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }));
  }

  _action(service) {
    const p = this._p;
    const id = this._alarmId(p);
    const ap = this._s(id);
    if (!ap) return;
    const needs = ap.attributes.code_format && (service === "alarm_disarm" || ap.attributes.code_arm_required);
    const label = service === "alarm_disarm" ? "disinserire" : "inserire";
    if (needs) {
      this._pending = { service, label, id };
      this._code = "";
      this._sig = "";
      this._maybeRender();
      return;
    }
    this._call(service, id);
  }

  _key(k) {
    if (k === "cancel") { this._pending = null; this._code = ""; }
    else if (k === "ok") {
      const { service, id } = this._pending;
      const code = this._code;
      this._pending = null; this._code = "";
      this._call(service, id, code);
    } else if (this._code.length < 8) this._code += k;
    this._sig = "";
    this._maybeRender();
  }

  // exclude the chosen open zones, wait for the panel to take it, arm again
  async _excludeAndRetry(f) {
    const p = this._p;
    const ids = (p.zones || []).filter((z) => z.bypass && f.pick.has(this._zoneName(z))).map((z) => z.bypass);
    if (!ids.length) { this._toast(t("Zone non trovate")); return; }
    this._toast(`${t("Esclusione di")} ${ids.length} ${t(ids.length === 1 ? "zona" : "zone")}…`);
    try {
      await this._hass.callService("switch", "turn_on", { entity_id: ids });
      const until = Date.now() + 15000;
      while (Date.now() < until && !ids.every((id) => this._s(id)?.state === "on")) {
        await new Promise((r) => setTimeout(r, 500));
      }
    } catch (err) {
      this._toast(`${t("Comando non riuscito")}: ${err?.message || ""}`);
      return;
    }
    this._call(f.service, f.id, f.code);
  }

  async _call(service, id, code) {
    this._error = "";
    // an arm the panel refuses (open zones) is offered again with those zones excluded
    this._armReq = service === "alarm_disarm" ? null : { service, id, code, at: Date.now() };
    if (service !== "alarm_disarm") {
      this._flow = { phase: "run", service, at: Date.now() };
      if (this._card && this._config?.compact) this._armDlg = true;
    }
    try {
      await this._hass.callService("alarm_control_panel", service, { entity_id: id, ...(code ? { code } : {}) });
    } catch (e) {
      this._error = e?.message || t("Comando non riuscito");
    }
    this._sig = "";
    this._maybeRender();
  }
}

const STYLE = `
  :host {
    --inim-ok: var(--success-color, #43a047);
    --inim-armed: var(--error-color, #db4437);
    --inim-partial: var(--warning-color, #ffa600);
    --inim-alarm: #e53935;
    --inim-card: var(--ha-card-background, var(--card-background-color, rgba(127,127,127,.08)));
    --inim-hover: color-mix(in srgb, var(--primary-text-color) 8%, transparent);
    display: block; min-height: 100%; overflow-x: clip;
    background: var(--primary-background-color);
    color: var(--primary-text-color);
    font-family: var(--paper-font-body1_-_font-family, inherit);
  }
  /* the phone app draws the page under its status and navigation bars: the panel keeps clear of them */
  .toolbar { display: flex; align-items: center; box-sizing: border-box;
    height: calc(var(--header-height, 56px) + var(--safe-area-inset-top, 0px));
    border: 0 solid transparent; border-width: 0 var(--safe-area-inset-right, 0px) 0 var(--safe-area-inset-left, 0px);
    padding: var(--safe-area-inset-top, 0px) 12px 0; gap: 8px; background: var(--app-header-background-color, var(--primary-color));
    color: var(--app-header-text-color, #fff); position: sticky; top: 0; z-index: 5; }   /* above the stars and buttons of the cards (2–3) */
  .toolbar ~ .content { border: 0 solid transparent;
    border-width: 0 var(--safe-area-inset-right, 0px) var(--safe-area-inset-bottom, 0px) var(--safe-area-inset-left, 0px); }
  .title { font-size: 20px; flex: 1; }
  select.entry { background: transparent; color: inherit; border: 1px solid currentColor; border-radius: 8px; padding: 4px 8px; }
  .content { max-width: none; margin: 0; padding: 16px 24px; display: flex; flex-direction: column; gap: 16px; }
  .card { background: var(--inim-card); border-radius: var(--ha-card-border-radius, 12px);
    box-shadow: var(--ha-card-box-shadow, none); border: 1px solid var(--divider-color, transparent); padding: 16px; }
  .muted { color: var(--secondary-text-color); }
  .err { color: var(--error-color); }
  h2 { margin: 4px 0 -6px; font-size: 16px; font-weight: 500; color: var(--secondary-text-color); text-transform: uppercase; letter-spacing: .05em; }
  h3 { margin: 0 0 12px; font-size: 16px; font-weight: 500; display: flex; align-items: center; gap: 8px; cursor: default; }
  h3 ha-icon { --mdc-icon-size: 20px; color: var(--secondary-text-color); }
  h3 .n { margin-left: auto; font-size: 13px; background: var(--secondary-background-color); border-radius: 10px; padding: 1px 8px; }

  .hero { display: flex; align-items: center; gap: 24px; padding: 20px 24px; flex-wrap: wrap;
    background: linear-gradient(135deg, color-mix(in srgb, var(--c) 22%, transparent), transparent), var(--inim-card); }
  .hero-text { flex: 1 1 260px; min-width: 0; }
  .hero { position: relative; }
  .gsm { position: absolute; top: 10px; right: 12px; display: inline-flex; align-items: center; gap: 3px; font-size: 12px; cursor: pointer;
    color: var(--secondary-text-color); }
  .gsm ha-icon { --mdc-icon-size: 18px; }
  .gsm.warnv { color: var(--inim-partial); }
  .inimcard.compact .gsm { display: none; }
  .since { font-size: 14px; font-weight: 400; color: var(--secondary-text-color); margin-left: 6px; white-space: nowrap; }
  .ring { position: relative; width: 96px; height: 96px; border-radius: 50%; display: grid; place-items: center; flex: none; cursor: pointer;
    background: color-mix(in srgb, var(--c) 18%, transparent); border: 3px solid var(--c); color: var(--c); }
  .ring ha-icon { --mdc-icon-size: 52px; }
  .state { font-size: 30px; font-weight: 600; color: var(--c); }
  .summary { margin-top: 4px; color: var(--secondary-text-color); font-size: 15px; }
  .model { margin-top: 6px; font-size: 12px; color: var(--secondary-text-color); opacity: .8; letter-spacing: .02em; }
  .blink .ring { animation: pulse 1s infinite; }
  .arming .ring::after { content: ""; position: absolute; inset: -8px; border-radius: 50%; border: 3px solid transparent;
    border-top-color: var(--c); border-right-color: var(--c); animation: spin 1.2s linear infinite; }
  @keyframes pulse { 50% { box-shadow: 0 0 0 14px color-mix(in srgb, var(--inim-alarm) 25%, transparent); } }

  .actions { display: flex; gap: 10px; flex: none; flex-wrap: wrap; }
  .act-hint { flex: none; max-width: 420px; opacity: .7; font-size: 13px; line-height: 1.35; }
  /* leave room under the GSM badge in the top right corner */
  .hero:has(> .gsm) > .actions { margin-top: 22px; }
  .inimcard.compact .hero > .actions { margin-top: 0; }
  @media (max-width: 600px) { .hero:has(> .gsm) > .actions { margin-top: 0; } }
  button { font: inherit; cursor: pointer; }
  .act { --b: var(--inim-armed); box-sizing: border-box; width: 96px; height: 88px; display: flex; flex-direction: column; align-items: center; justify-content: center;
    gap: 6px; padding: 8px 4px; border-radius: 16px; font-size: 14px; font-weight: 500; color: var(--primary-text-color);
    background: color-mix(in srgb, var(--b) 14%, transparent); border: 1px solid color-mix(in srgb, var(--b) 40%, transparent);
    transition: transform .1s, background .15s; }
  .act:not(:disabled):active { transform: scale(.96); }
  .act { position: relative; overflow: hidden; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; touch-action: manipulation; }
  .act > * { position: relative; z-index: 1; }
  .act::after { content: ""; position: absolute; inset: 0; background: var(--b); opacity: .45; transform: scaleY(0); transform-origin: bottom; }
  .act.holding::after { animation: fillup .7s linear forwards; }
  .act.on::after { display: none; }
  @keyframes fillup { to { transform: scaleY(1); } }
  .sound { background: transparent; border: none; color: inherit; padding: 8px; border-radius: 50%; display: grid; place-items: center; }
  .sound ha-icon { --mdc-icon-size: 22px; }
  .sound { cursor: pointer; opacity: .8; }
  .sound.sel { opacity: 1; background: color-mix(in srgb, var(--app-header-text-color, #fff) 16%, transparent); }
  .ptitle { display: none; align-items: center; gap: 8px; font-size: 20px; font-weight: 500; margin: 2px 0 -4px; }
  .ptitle ha-icon { --mdc-icon-size: 22px; color: var(--secondary-text-color); }
  @media (max-width: 700px) { .ptitle { display: flex; } }
  .area-name { display: flex; align-items: center; gap: 6px; }
  .area-name ha-icon { --mdc-icon-size: 16px; color: var(--secondary-text-color); flex: none; }
  .chip.new { animation: pop .5s ease-out; }
  @keyframes pop { 0% { transform: scale(.6); opacity: 0; } 70% { transform: scale(1.08); opacity: 1; } 100% { transform: scale(1); } }
  .changed .ring { animation: ringin .6s ease-out; }
  .changed .state { animation: fadein .6s ease-out; }
  @keyframes ringin { 0% { transform: scale(.7); opacity: .3; } 100% { transform: scale(1); opacity: 1; } }
  @keyframes fadein { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
  .setgrid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: start; margin-bottom: 16px; }
  .setgrid > .card, .setcol > .card { margin: 0 !important; }
  .setcol { display: flex; flex-direction: column; gap: 16px; }
  @media (max-width: 900px) { .setgrid { grid-template-columns: 1fr; } }
  .rerr { display: flex; align-items: center; gap: 16px; }
  .rerr > ha-icon { --mdc-icon-size: 40px; color: var(--warning-color, #ff9800); flex: none; }
  .rerr > div { flex: 1; display: flex; flex-direction: column; gap: 4px; }
  .rretry { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--secondary-text-color); }
  .suspbar { display: flex; align-items: center; gap: 12px; margin: 0 0 12px; padding: 10px 14px; border-radius: 12px; background: var(--error-color, #db4437); color: #fff; }
  .suspbar ha-icon { --mdc-icon-size: 28px; flex: none; }
  .suspbar span { flex: 1; }
  .suspbtn { flex: none; border: 0; border-radius: 10px; padding: 8px 14px; font: inherit; font-weight: 600; cursor: pointer; background: #fff; color: var(--error-color, #db4437); }
  .suspbtn.red { background: var(--error-color, #db4437); color: #fff; }
  .saver { position: fixed; inset: 0; z-index: 9; background: #000; color: #ddd; display: grid; place-items: center; cursor: pointer; }
  /* fade in only when it starts: every redraw (a zone changing) must not show the panel through it again */
  .saver.fade { animation: fadein 1.2s ease-out; }
  .sv-box { text-align: center; transition: transform 2s ease-in-out; }
  .sv-clock { font-size: 140px; font-weight: 200; line-height: 1; letter-spacing: .02em; color: #e8e8e8; }
  .sv-date { font-size: 22px; color: #888; margin-top: 8px; text-transform: capitalize; }
  .sv-state { margin-top: 36px; display: inline-flex; align-items: center; gap: 12px; font-size: 30px; font-weight: 500;
    color: var(--c); padding: 10px 26px; border-radius: 40px; border: 2px solid color-mix(in srgb, var(--c) 60%, transparent); }
  .sv-state ha-icon { --mdc-icon-size: 34px; }
  .sv-sub { margin-top: 14px; color: #999; font-size: 18px; }
  .sv-hint { margin-top: 48px; color: #555; font-size: 13px; }
  .act span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
  .act ha-icon { --mdc-icon-size: 32px; color: var(--b); }
  .act.on { background: var(--b); border-color: var(--b); color: #fff; cursor: default; }
  .act.on ha-icon { color: #fff; }
  .act.disarm { width: 128px; }
  .act:disabled { opacity: .45; cursor: default; }
  .act:not(:disabled):not(.on):hover { background: color-mix(in srgb, var(--b) 26%, transparent); }

  .keypad { display: flex; flex-direction: column; align-items: center; gap: 10px; }
  .kp-title { color: var(--secondary-text-color); }
  .kp-code { font-size: 28px; letter-spacing: 8px; min-height: 36px; }
  .kp-grid { display: grid; grid-template-columns: repeat(3, 84px); gap: 10px; }
  .key { height: 56px; border-radius: 28px; border: 1px solid var(--divider-color); background: var(--secondary-background-color);
    color: var(--primary-text-color); font-size: 22px; }
  .key.muted { font-size: 14px; }
  .key.ok { background: var(--primary-color); color: var(--text-primary-color, #fff); font-size: 16px; }

  .areas { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; align-items: start; }
  .area .small { margin-top: 6px; padding: 3px 10px; font-size: 12px; }
  .area { --a: var(--inim-ok); position: relative; border-radius: 12px; padding: 8px 12px 8px 28px; cursor: pointer;
    background: var(--inim-card); border: 1px solid var(--divider-color); }
  .area::before { content: ""; position: absolute; left: 11px; top: 13px; width: 9px; height: 9px; border-radius: 50%; background: var(--a); }
  .area.armed { --a: var(--inim-armed); }
  .area.alarm { --a: var(--inim-alarm); background: color-mix(in srgb, var(--inim-alarm) 14%, transparent); }
  .area-name { font-weight: 600; font-size: 15px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }
  .area-name .aname { overflow: hidden; text-overflow: ellipsis; min-width: 0; }
  .area-name .pinfo { flex: none; margin-left: auto; }
  .area-arm { margin-top: 2px; font-size: 13px; color: var(--secondary-text-color); }
  .area-arm b { color: var(--primary-text-color); }
  .okline { display: flex; align-items: center; gap: 8px; padding: 10px 14px; border-radius: 12px; font-size: 14px;
    background: color-mix(in srgb, var(--inim-ok) 12%, transparent); border: 1px solid color-mix(in srgb, var(--inim-ok) 35%, transparent); }
  .okline ha-icon { color: var(--inim-ok); --mdc-icon-size: 20px; }
  .hint { display: flex; align-items: center; gap: 8px; padding: 10px 14px; border-radius: 12px; font-size: 14px;
    color: var(--secondary-text-color); border: 1px dashed var(--divider-color); }
  .hint ha-icon { --mdc-icon-size: 20px; color: var(--inim-partial); }
  .otile { position: relative; }
  .otile .pinfo { position: absolute; top: 7px; left: 38px; margin: 0; width: 28px; height: 28px; display: grid; place-items: center; border-radius: 50%; z-index: 2; }
  .otile .pinfo ha-icon { --mdc-icon-size: 18px !important; width: 18px !important; height: 18px !important; margin: 0 !important; background: none !important; align-self: auto !important; }
  .star { position: absolute; top: 6px; left: 6px; width: 30px; height: 30px; display: grid; place-items: center; border-radius: 50%;
    cursor: pointer; color: var(--secondary-text-color); }
  .star ha-icon { --mdc-icon-size: 20px !important; margin: 0 !important; color: inherit !important; }
  .star.on { color: var(--inim-partial); }
  .slot.fs { position: relative; --inim-head-pad: 28px; } .slot.fs > .star { left: auto; right: 6px; z-index: 2; }
  .slot.fs > .mv { position: absolute; top: 6px; right: 6px; z-index: 2; }
  .srow .star { position: static; flex: none; margin-right: -4px; }
  .otile .star ~ ha-icon:not(.hicon) { align-self: flex-end; }   /* the star on the left, the icon on the right */
  .hint.two { display: grid; grid-template-columns: auto 1fr; row-gap: 6px; }
  .hint ha-icon.hhand { color: var(--primary-color); }
  .holdset { position: absolute; bottom: 6px; right: 6px; width: 28px; height: 28px; display: grid; place-items: center; border-radius: 50%;
    cursor: pointer; color: var(--secondary-text-color); opacity: .55; }
  .holdset ha-icon { --mdc-icon-size: 18px !important; margin: 0 !important; color: inherit !important; }
  .holdset.on { color: var(--primary-color); opacity: 1; background: color-mix(in srgb, var(--primary-color) 14%, transparent); }
  .otile.hold { overflow: hidden; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; touch-action: manipulation; }
  .otile.hold > :not(.mv) { position: relative; z-index: 1; }
  .otile.hold::after { content: ""; position: absolute; inset: 0; background: var(--inim-partial); opacity: .35; transform: scaleX(0); transform-origin: left; }
  .otile.hold.holding::after { animation: fillx .7s linear forwards; }
  @keyframes fillx { to { transform: scaleX(1); } }
  .otile .hicon { --mdc-icon-size: 15px !important; margin: 0 !important; opacity: .55; flex: none; }
  /* the plan fits the screen: as wide as it can, never taller than the window */
  .plan { position: relative; width: fit-content; max-width: 100%; margin: 0 auto; border-radius: 12px; overflow: hidden;
    border: 1px solid var(--divider-color); background: #fff; user-select: none; }
  .plan img { display: block; max-width: 100%; max-height: var(--ph, calc(100vh - 220px)); width: auto; height: auto; min-width: 120px; pointer-events: none; }
  .pl-main { display: flex; gap: 10px; align-items: flex-start; justify-content: center; }
  .pmain { flex: 1 1 auto; min-width: 0; display: flex; justify-content: center; }
  .thumbs { flex: 0 0 22%; display: flex; flex-direction: column; gap: 10px; }
  .thumbs .plan { cursor: pointer; margin: 0; transition: border-color .15s; }
  .thumbs .plan:hover { border-color: var(--primary-color); }
  .thumbs .plan img { max-height: calc((var(--ph, 600px) - (var(--pn, 3) - 1) * 10px) / var(--pn, 3)); }
  .thumbs .pdot { width: 12px; height: 12px; border-width: 1px; pointer-events: none; }
  .thumbs .pdot ha-icon, .thumbs .plab { display: none; }
  .pname { position: absolute; left: 6px; top: 6px; font-size: 11px; padding: 1px 7px; border-radius: 6px; background: rgba(0,0,0,.6); color: #fff; }
  .pl-grid { display: grid; grid-template-columns: repeat(2, auto); gap: 10px; align-items: start; justify-content: center; }
  .pl-grid .plan { margin: 0; }
  .pl-grid .plan img { max-height: calc((var(--ph, 600px) - 10px) / 2); }
  .pl-grid .pdot { width: 22px; height: 22px; }
  .pl-grid .pdot ha-icon { --mdc-icon-size: 13px; }
  /* 3D: the floors in perspective, one above the other; the dots stand up to face you */
  .pl-3d { height: var(--ph, 600px); min-height: 360px; perspective: 3200px; display: flex; align-items: center; justify-content: center; overflow: hidden; isolation: isolate;
    user-select: none; touch-action: none; position: relative; }
  .pl-3d .stage { position: relative; width: min(36%, calc(var(--ph, 600px) * .62)); aspect-ratio: 1.45; transform-style: preserve-3d;
    transform: scale(var(--zoom, 1)) rotateX(60deg) rotateZ(var(--rz, -28deg)); transition: transform .08s linear; cursor: grab; }
  .pl-3d .stage.one { width: min(70%, calc(var(--ph, 600px) * 1.25)); }
  .pl-3d .stage.one .lvl.focus { transform: none; }
  .pl-3d .lvl { transition: transform .35s ease, opacity .35s ease; }
  .pl-3d .stage.focused .lvl.dim { opacity: .1; pointer-events: none; }
  .pl-3d .stage.focused .lvl.focus { transform: translateZ(0) scale(1.8); }
  .b3d { position: absolute; top: 8px; left: 8px; z-index: 2; display: flex; gap: 8px; }
  .b3d .small { margin-top: 0; display: inline-flex; align-items: center; gap: 6px; background: var(--inim-card); }
  .b3d ha-icon { --mdc-icon-size: 16px; }
  .pl-3d .lvl { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; transform-style: preserve-3d;
    transform: translateZ(calc(var(--z) * min(20vh, 165px))); cursor: pointer; }
  .pl-3d .plan { margin: 0; max-width: 100%; max-height: 100%; box-shadow: 0 18px 40px rgba(0,0,0,.45); transform-style: preserve-3d;
    overflow: visible; border-radius: 6px; }
  .pl-3d .plan img { max-height: 100%; max-width: 100%; opacity: .94; border-radius: 6px; }
  .pl-3d .lvl:hover .plan img { opacity: 1; }
  .pl-3d .pdot { width: 20px; height: 20px; border-width: 1.5px; transform-origin: 50% 100%;
    transform: translate(-50%, -100%) rotateZ(calc(var(--rz, -28deg) * -1)) rotateX(-60deg); }
  .pl-3d .pdot ha-icon { --mdc-icon-size: 12px; }
  .pl-3d .plab { font-size: 10px; top: 50%; left: 100%; margin: 0 0 0 4px; transform: translateY(-50%); }
  .pl-3d .lname { position: absolute; left: 0; top: 0; transform-origin: 0 100%;
    transform: translateY(-100%) rotateZ(calc(var(--rz, -28deg) * -1)) rotateX(-60deg);
    font-size: 13px; font-weight: 500; white-space: nowrap; padding: 2px 8px; border-radius: 8px; background: rgba(0,0,0,.6); color: #fff; }
  @media (max-width: 700px) {
    .pl-3d .stage { width: 74%; }
    .pl-3d .stage.one { width: 100%; }
    .pl-3d .lvl { transform: translateZ(calc(var(--z) * 95px)); }
    .pl-3d .pdot { width: 14px; height: 14px; }
    .pl-3d .pdot ha-icon { display: none; }
    .pl-3d .lname { font-size: 11px; padding: 1px 6px; }
  }
  /* Casa 3D: the canvas fills the room, the zones are placed on it by Walls3D */
  .pl-w3 { position: relative; height: var(--ph, 600px); min-height: 360px; overflow: hidden; touch-action: none; user-select: none; isolation: isolate; }
  .pl-w3.w3lost .pdot, .pl-w3.w3lost [data-fanrot] { visibility: hidden; }
  .pl-we { position: relative; height: var(--ph, 600px); min-height: 320px; touch-action: none; user-select: none; }
  .pl-we .wec { position: absolute; inset: 0; width: 100%; height: 100%; cursor: crosshair; }
  .wedit .ptools { flex-wrap: wrap; gap: 8px; }
  .wedit .ptools .small { margin-top: 0; display: inline-flex; align-items: center; gap: 6px; }
  .wedit .ptools ha-icon { --mdc-icon-size: 16px; }
  .wsize { display: inline-flex; gap: 2px; }
  .wdot { display: inline-block; width: var(--d); height: var(--d); border-radius: 50%; background: currentColor; }
  .wsens { display: flex; align-items: center; gap: 10px; margin: 10px 0 4px; font-size: 14px; }
  .wsens input { flex: 1; max-width: 260px; accent-color: var(--primary-color); }
  .wsens .small { margin-top: 0; }
  .wedit label.small { margin-top: 0; display: inline-flex; align-items: center; gap: 6px; cursor: pointer; }
  .whot { margin-top: 10px; }
  .whot summary { cursor: pointer; display: flex; align-items: center; gap: 8px; font-weight: 500; }
  .whot summary .muted { font-weight: 400; margin-left: auto; }
  .whotl { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 2px 12px; margin-top: 8px; }
  .whotl .nrow { padding: 4px 0; }
  .wprev3 { margin-top: 10px; } .wprev3 .muted { font-size: 13px; }
  /* wide: the 2D on the left, the 3D preview in a column on the right that stays in view;
     narrow: the 3D floats in the top right corner of the 2D */
  .wsplit { position: relative; display: grid; grid-template-columns: minmax(0, 1fr) min(40%, 460px); gap: 12px; align-items: start; }
  .wsplit > .pl-we { min-width: 0; }
  .wfmodes { flex-basis: 100%; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 4px; }
  .wfmodes .muted { margin-right: 4px; }
  .wpane { margin: 0; padding: 12px 16px; }
  .wside { position: sticky; top: 8px; display: flex; flex-direction: column; gap: 10px; }
  .wlegend { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 6px 12px; padding: 10px 12px; font-size: 13px;
    background: var(--card-background-color, #1c1c1c); border-radius: 12px; }
  .wlg { display: flex; align-items: center; gap: 8px; } .wlg i { width: 14px; height: 14px; border-radius: 50%; flex: none; box-sizing: border-box; }
  .wsplit .wprev3 { margin: 0; padding: 4px 6px 6px; box-sizing: border-box;
    background: var(--card-background-color, #1c1c1c); border-radius: 12px; box-shadow: 0 2px 12px rgba(0, 0, 0, .4); }
  .wsplit .wprev3 .pl-w3.small { height: 320px; min-height: 0; }
  .wsplit:not(:has(.wside > *)) { grid-template-columns: minmax(0, 1fr); }
  @media (max-width: 700px) {
    .wsplit { display: block; } .wside { position: static; margin-top: 10px; }
    .wsplit .wprev3 { position: absolute; top: 8px; right: 8px; z-index: 3; width: 48%; }
    .wsplit .wprev3 .pl-w3.small { height: 170px; }
    /* Aspetto, Stanze rosse: the 3D above the choices, staying in view while they scroll */
    .wsplit.wl2 { display: flex; flex-direction: column-reverse; align-items: stretch; gap: 10px; }
    .wsplit.wl2 .wside { position: sticky; top: 0; z-index: 3; margin: 0; }
    .wsplit.wl2 .wprev3 { position: static; width: 100%; }
    .wsplit.wl2 .wprev3 .pl-w3.small { height: 220px; }
  }
  .wprev3 .pl-w3.small { display: block; box-sizing: border-box; width: 100%; max-width: 100%; height: 380px; min-height: 260px; margin: 4px 0 0;
    background: linear-gradient(180deg, #8cc8ee 0%, #d6ecf8 100%); border-radius: 12px; }
  .wtabs { display: flex; gap: 4px; flex-wrap: wrap; margin: 10px 0 6px; border-bottom: 1px solid var(--divider-color); }
  .wtab { display: inline-flex; align-items: center; gap: 6px; padding: 8px 12px; border: 0; background: none; color: var(--secondary-text-color);
    font: inherit; font-size: 14px; cursor: pointer; border-bottom: 2px solid transparent; margin-bottom: -1px; }
  .wtab ha-icon { --mdc-icon-size: 18px; }
  .wtab.sel { color: var(--primary-color); border-bottom-color: var(--primary-color); font-weight: 500; }
  .wpanes { margin-top: 10px; }
  .wpanes .wcnt { opacity: .75; font-weight: 400; }
  .wpanes .wchev { --mdc-icon-size: 16px; margin-left: 2px; }
  .wlook { display: flex; align-items: center; gap: 8px; margin-top: 8px; font-size: 14px; }
  .wlook span { margin-right: 6px; min-width: 110px; }
  .wsw2 { width: 28px; height: 28px; border-radius: 50%; border: 2px solid var(--divider-color); cursor: pointer; padding: 0; }
  .wsw2.sel { border-color: var(--primary-color); box-shadow: 0 0 0 2px var(--primary-color); }
  .pl-w3 { background: linear-gradient(180deg, #8cc8ee 0%, #d6ecf8 100%); border-radius: 12px; }
  /* the dashboard's house: the floor in 3D, the other floors small beside it */
  .dhouse { margin-bottom: 8px; }
  .dhouse.two { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 10px; }
  .dmain { position: relative; }
  .dhouse .pl-w3 { height: 320px; min-height: 0; }
  .dhouse .d2 { height: 320px; min-height: 0; display: flex; align-items: center; justify-content: center; }
  .dhouse .d2 .plan { --ph: 320px; }
  .dfloors { position: absolute; top: 8px; left: 8px; display: flex; flex-wrap: wrap; gap: 4px; z-index: 2; max-width: calc(100% - 16px); }
  .dfloors button { all: unset; cursor: pointer; padding: 3px 10px; border-radius: 12px; font-size: 12px; color: #1c2533; background: rgba(255, 255, 255, .75); }
  .dfloors button.sel { background: var(--primary-color); color: #fff; }
  .dhouse.three { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(0, .45fr) minmax(0, 1fr); gap: 10px; }
  .dthumbs.col { grid-template-columns: 1fr; grid-auto-rows: min(160px, calc((320px - (var(--n, 3) - 1) * 10px) / var(--n, 3))); }
  .dcams { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; align-content: start; }
  .dname { position: absolute; top: 8px; left: 8px; padding: 2px 10px; border-radius: 12px; font-size: 12px; background: rgba(0, 0, 0, .45); color: #fff; pointer-events: none; }
  .dthumbs { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); grid-auto-rows: 165px; gap: 10px; }
  .dthumbs .plan { margin: 0; height: 100%; cursor: pointer; display: flex; align-items: center; justify-content: center; overflow: hidden; }
  .dthumbs .plan img { max-height: 100%; max-width: 100%; }
  .dthumbs .pdot { width: 12px; height: 12px; border-width: 1px; pointer-events: none; }
  .dthumbs .pdot ha-icon, .dthumbs .plab { display: none; }
  @media (max-width: 700px) { .dhouse.two, .dhouse.three { grid-template-columns: 1fr; } .dthumbs, .dthumbs.col { grid-template-columns: repeat(3, minmax(0, 1fr)); grid-auto-rows: 110px; } }
  .housecard { display: block; padding: 0; overflow: hidden; }
  .housecard .pl-w3 { min-height: 0; border-radius: var(--ha-card-border-radius, 12px); }
  .housecard .pl-casa { padding: 8px; box-sizing: border-box; }
  .wkinds { grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); }
  .wkinds .nrow { gap: 10px; }
  /* sensors: the whole name, the two menus beside it (below it when there is no room) */
  .wkinds.wzs { grid-template-columns: repeat(auto-fill, minmax(min(100%, 460px), 1fr)); }
  .wzs .nrow { flex-wrap: wrap; row-gap: 6px; }
  .wkinds.wzs .wkn { flex: 1 1 150px; min-width: 150px; white-space: normal; overflow: visible; }
  .wkinds .wkn { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .wkinds select { flex: none; width: 140px; padding: 5px 8px; border-radius: 8px; font: inherit; font-size: 13px;
    background: var(--card-background-color); color: var(--primary-text-color); border: 1px solid var(--divider-color); }
  .wimp { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-top: 10px; }
  .wmodel { display: inline-flex; align-items: center; gap: 6px; font-weight: 500; }
  .wfit { margin-top: 8px; align-items: center; }
  .whelp { margin-top: 8px; font-size: 14px; }
  .wmore { margin-top: 6px; } .wmore summary { cursor: pointer; font-size: 13px; }
  .wfit .plb ha-icon { --mdc-icon-size: 18px; }
  .wsw { width: 18px; height: 18px; border-radius: 4px; border: 1px solid var(--divider-color); flex: none; }
  .pl-casa .pmain.pl-w3 { display: block; align-self: stretch; }
  .pl-w3 .w3c { position: absolute; inset: 0; width: 100%; height: 100%; cursor: grab; }
  .pl-w3 .pdot { left: 0 !important; top: 0 !important; width: 24px; height: 24px; border-width: 1.5px; }
  .pl-w3 .pdot:not([style*="translate("]) { visibility: hidden; }
  .pl-w3 .pdot ha-icon { --mdc-icon-size: 14px; }
  .pl-w3 .plab { font-size: 11px; }
  .pl-w3 .pdot[data-p3drag] { cursor: grab; touch-action: none; }
  .pfan { position: absolute; left: 0; top: 0; width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center;
    background: var(--primary-color); color: #fff; cursor: grab; touch-action: none; z-index: 1001; box-shadow: 0 1px 4px rgba(0,0,0,.4); }
  .pfan ha-icon { --mdc-icon-size: 16px; }
  .plan.cur { outline: 3px solid var(--primary-color); outline-offset: -3px; }
  @media (max-width: 700px) {
    .pl-main { flex-direction: column; align-items: stretch; }
    .thumbs { flex-direction: row; flex-wrap: wrap; }
    .pl-main .big .pdot, .pl-single .pdot, .pl-grid .pdot { width: 15px; height: 15px; border-width: 1px; }
    .pl-main .big .pdot ha-icon, .pl-single .pdot ha-icon, .pl-grid .pdot ha-icon { --mdc-icon-size: 9px; }
    .pl-w3 .pdot { width: 15px; height: 15px; border-width: 1px; }
    .pl-w3 .pdot ha-icon { display: none; }
    .pl-w3 .pdot.ring::before { inset: -4px; -webkit-mask: radial-gradient(circle closest-side, transparent 9px, #000 9.5px); mask: radial-gradient(circle closest-side, transparent 9px, #000 9.5px); }
    .plab { font-size: 10px; }
    .thumbs .plan { flex: 1; }
    .thumbs .plan img { max-height: 110px; margin: 0 auto; }
    .pl-grid { grid-template-columns: 1fr; }
  }
  .pbar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: -6px 0 -8px; min-height: 32px; }
  .pbar .filters { align-items: center; }
  .playout { display: inline-flex; border: 1px solid var(--divider-color); border-radius: 8px; overflow: hidden; }
  .plb { width: 32px; height: 30px; display: grid; place-items: center; border: none; background: transparent; cursor: pointer; color: var(--secondary-text-color); }
  .plb + .plb { border-left: 1px solid var(--divider-color); }
  .plb.sel { color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 12%, transparent); }
  .plb ha-icon { --mdc-icon-size: 18px; }
  .pedit { all: unset; box-sizing: border-box; width: 34px; height: 34px; border-radius: 50%; display: grid; place-items: center; cursor: pointer;
    color: var(--secondary-text-color); margin-left: auto; }
  .pedit:hover { background: var(--inim-hover); color: var(--primary-text-color); }
  .pedit ha-icon { --mdc-icon-size: 20px; }
  .pbar .pedit { margin-left: 4px; }
  .ptitle .tctrl { margin-left: auto; display: inline-flex; align-items: center; gap: 4px; font-size: 14px; font-weight: 400; }
  .ptitle .tctrl .pedit { margin-left: 0; }
  @media (max-width: 700px) { .pbar .pedit, .pbar .playout { display: none; } .pbar:not(:has(.filter)) { display: none; } }
  .pdot { position: absolute; transform: translate(-50%, -50%); width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center;
    cursor: pointer; color: #fff; border: 2px solid #fff; box-shadow: 0 1px 4px rgba(0,0,0,.45); touch-action: none; }
  .pdot ha-icon { --mdc-icon-size: 17px; }
  .pdot.ok { background: var(--inim-ok); }
  .pdot.open { background: var(--inim-alarm); animation: pdot 1.4s infinite; }
  .pdot.mem { background: var(--inim-partial); }
  .pdot.byp { background: #8a8f98; }
  .pdot.pcam { background: #455a64; border-radius: 8px; }
  @keyframes pdot { 0% { box-shadow: 0 0 0 0 rgba(229,57,53,.7); } 70% { box-shadow: 0 0 0 14px rgba(229,57,53,0); } 100% { box-shadow: 0 0 0 0 rgba(229,57,53,0); } }
  .plab { position: absolute; top: 100%; margin-top: 3px; white-space: nowrap; font-size: 11px; padding: 1px 6px; border-radius: 6px;
    background: rgba(0,0,0,.65); color: #fff; pointer-events: none; opacity: 0; transition: opacity .15s; }
  .pdot:hover .plab, .pdot.open .plab, .plan.editing .plab { opacity: 1; }
  .plan.editing .pdot { cursor: grab; }
  /* the ring of a zone's areas, outside its white border */
  .pdot.ring::before { content: ""; position: absolute; inset: -7px; border-radius: 50%; background: var(--ring); pointer-events: none;
    -webkit-mask: radial-gradient(circle closest-side, transparent 17.5px, #000 18px); mask: radial-gradient(circle closest-side, transparent 17.5px, #000 18px); }
  .pdot.dim { opacity: .25; }
  .pdot.dim .plab { display: none; }
  .pfans { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
  .pfans path { fill: rgba(128,128,128,.22); stroke: rgba(128,128,128,.45); stroke-width: .15; }
  .pfans path.on { fill: color-mix(in srgb, var(--inim-alarm, #db4437) 35%, transparent); stroke: var(--inim-alarm, #db4437); }
  .pfans path.dim { opacity: .25; }
  /* the fan's handle: a small white diamond, not to be taken for a sensor */
  .pfh { position: absolute; transform: translate(-50%, -50%) rotate(45deg); width: 11px; height: 11px; border-radius: 2px; background: #fff;
    border: 2px solid var(--primary-color); box-shadow: 0 1px 3px rgba(0,0,0,.45); cursor: grab; touch-action: none; z-index: 1; }
  .pfans line { stroke: var(--primary-color); stroke-width: .25; stroke-dasharray: .8 .6; }
  .alegend { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 8px; }
  .achip { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 16px; font-size: 13px; cursor: pointer;
    border: 1px solid var(--divider-color); background: var(--card-background-color); user-select: none; }
  .achip i { width: 12px; height: 12px; border-radius: 50%; flex: none; }
  .achip.sel { border-color: var(--primary-color); box-shadow: 0 0 0 1px var(--primary-color) inset; font-weight: 500; }
  .achip input[type=color] { width: 22px; height: 22px; padding: 0; border: none; background: none; cursor: pointer; }
  .pchip { cursor: grab; touch-action: none; user-select: none; }
  .ghost { position: fixed; z-index: 20; pointer-events: none; transform: translate(-50%, -50%); opacity: .9; }
  .planempty { display: flex; flex-direction: column; align-items: center; gap: 12px; text-align: center; padding: 32px; }
  .pstart { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; }
  .planempty > ha-icon { --mdc-icon-size: 48px; color: var(--secondary-text-color); }
  .ptop { display: flex; justify-content: flex-end; }
  .ptop .small { margin-top: 0; display: inline-flex; align-items: center; gap: 4px; }
  .ptop ha-icon { --mdc-icon-size: 16px; }
  .planedit { display: flex; flex-direction: column; gap: 10px; }
  .ptools { display: flex; flex-wrap: nowrap; gap: 6px; align-items: center; }
  /* rename / add floor / delete: icons only, so the tools fit on one line */
  .ticon { all: unset; box-sizing: border-box; flex: none; width: 38px; height: 38px; border-radius: 50%; display: grid; place-items: center;
    cursor: pointer; color: var(--primary-color); border: 1px solid var(--divider-color); }
  .ticon:hover { background: var(--inim-hover); }
  .ticon ha-icon { --mdc-icon-size: 20px; }
  .ticon.del { color: var(--inim-alarm); }
  .ptools .small, .upl { margin-top: 0; }
  .upl { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; }
  .grow { flex: 1; }
  .camrow { display: flex; align-items: center; gap: 10px; padding: 9px 4px; border-top: 1px solid var(--divider-color); font-size: 14px; }
  .camrow label { display: flex; align-items: center; gap: 10px; flex: 1; min-width: 0; cursor: pointer; }
  .cammv { display: flex; gap: 2px; flex: none; }
  .cammv button { width: 30px; height: 30px; border-radius: 8px; border: 1px solid var(--divider-color); background: transparent;
    color: var(--primary-text-color); display: flex; align-items: center; justify-content: center; cursor: pointer; padding: 0; }
  .cammv button ha-icon { --mdc-icon-size: 18px; }
  .cammv button:disabled { opacity: .3; cursor: default; }
  .camrow:first-child { border-top: none; }
  .camrow input { width: 18px; height: 18px; accent-color: var(--primary-color); flex: none; }
  .ncard { display: flex; flex-direction: column; gap: 12px; }
  .ncard + .ncard { margin-top: 16px; }
  .ntable { display: grid; grid-template-columns: minmax(130px, 1.4fr) repeat(var(--cols), minmax(56px, 1fr)); align-items: center; overflow-x: auto; }
  .ntable > * { padding: 10px 6px; border-bottom: 1px solid var(--divider-color); }
  .nh { display: flex; flex-direction: column; align-items: center; gap: 4px; font-size: 12px; text-align: center; color: var(--secondary-text-color); }
  .nh ha-icon { --mdc-icon-size: 20px; }
  .nph { display: flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 500; }
  .nph ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); }
  .ncell { display: flex; justify-content: center; cursor: pointer; }
  .ncell input { width: 20px; height: 20px; accent-color: var(--primary-color); }
  .nlegend { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--secondary-text-color); }
  .nlegend ha-icon { --mdc-icon-size: 14px; margin-right: 4px; vertical-align: -2px; }
  .nlegend b { font-weight: 500; color: var(--primary-text-color); }
  .ncard [data-notifytest] { align-self: flex-start; display: inline-flex; align-items: center; gap: 6px; margin-top: 0; }
  .ncard [data-notifytest] ha-icon { --mdc-icon-size: 16px; }
  @media (max-width: 700px) { .nh span { display: none; } .ntable { grid-template-columns: minmax(110px, 1.6fr) repeat(var(--cols), minmax(40px, 1fr)); } }
  .ngrid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; align-items: start; }
  .nrow { display: flex; align-items: center; gap: 12px; padding: 10px 4px; border-top: 1px solid var(--divider-color); cursor: pointer; font-size: 14px; }
  .nrow input { width: 18px; height: 18px; accent-color: var(--primary-color); flex: none; }
  .ntest { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .ntest select { flex: 1 1 150px; min-width: 0; padding: 8px 10px; border-radius: 10px; border: 1px solid var(--divider-color);
    background: var(--inim-card); color: var(--primary-text-color); font: inherit; font-size: 14px; }
  .ntest .small { margin-top: 0; }
  .nsmall { font-size: 12.5px; margin-top: 8px; line-height: 1.4; }
  .nsub { margin-top: 18px; }
  .nmute { display: flex; align-items: center; gap: 12px; padding: 10px 12px; border-radius: 12px; border: 1px solid var(--divider-color); }
  .nmute > ha-icon { color: var(--secondary-text-color); flex: none; }
  .nmute > span { flex: 1; min-width: 0; font-size: 14px; }
  .nmute small { color: var(--secondary-text-color); }
  .nmute .small { margin-top: 0; flex: none; }
  .nmute.on { border-color: var(--inim-partial); background: color-mix(in srgb, var(--inim-partial) 12%, transparent); }
  .nmute.on > ha-icon, .nmute.on b { color: var(--inim-partial); }
  div.nrow { cursor: default; }
  div.nrow > span { flex: 1; min-width: 0; }
  .startsel { flex: none; max-width: 45%; padding: 6px 8px; border-radius: 8px; border: 1px solid var(--divider-color);
    background: var(--inim-card); color: var(--primary-text-color); font: inherit; font-size: 14px; }
  .nrow ha-icon { color: var(--secondary-text-color); flex: none; }
  .nrow b { font-weight: 500; }
  .nrow small { color: var(--secondary-text-color); font-size: 12px; }
  .ngrid [data-notifytest] { margin-top: 12px; display: inline-flex; align-items: center; gap: 6px; }
  .ngrid [data-notifytest] ha-icon { --mdc-icon-size: 16px; }
  .zcams { display: flex; flex-direction: column; gap: 8px; }
  .zcgrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 4px 16px; }
  .zcrow { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 5px 0; border-bottom: 1px solid var(--divider-color); font-size: 14px; }
  .zcrow span { min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .zcrow select { flex: none; max-width: 55%; padding: 4px 6px; border-radius: 8px; border: 1px solid var(--divider-color);
    background: var(--inim-card); color: var(--secondary-text-color); font: inherit; font-size: 13px; }
  .zcrow select.set { color: var(--primary-color); border-color: var(--primary-color); }
  .camgrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 10px; }
  .camtile { position: relative; border-radius: 12px; overflow: hidden; cursor: pointer; background: var(--inim-card); border: 1px solid var(--divider-color); }
  .camtile .star, .camtile .mv { z-index: 2; background: rgba(0,0,0,.35); border-radius: 50%; color: #fff; }
  .camtile .mv { border-radius: 8px; padding: 2px; }
  .camimg { display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: cover; background: #000; }
  .camwrap { position: relative; background: #000; }
  .camimg.err { opacity: 0; }
  .camspin { position: absolute; inset: 0; display: grid; place-items: center; pointer-events: none; }
  .camspin::after { content: ""; width: 26px; height: 26px; border-radius: 50%; border: 3px solid rgba(255,255,255,.2);
    border-top-color: rgba(255,255,255,.85); animation: spin .9s linear infinite; }
  .camimg.ok + .camspin, .camimg.err + .camspin { display: none; }
  .camimg.none { display: grid; place-items: center; color: var(--secondary-text-color); background: var(--inim-hover); }
  .camname { position: absolute; left: 0; right: 0; bottom: 0; padding: 6px 10px; font-size: 13px; color: #fff;
    background: linear-gradient(transparent, rgba(0,0,0,.6)); }
  .ov-cam { position: relative; width: min(640px, 90vw); border-radius: 12px; overflow: hidden; cursor: pointer; border: 2px solid rgba(255,255,255,.6); }
  .ov-cam span { position: absolute; left: 8px; bottom: 6px; font-size: 13px; color: #fff; text-shadow: 0 1px 3px #000; }
  .ov-cams { position: relative; display: flex; justify-content: center; }
  .ov-cam .slot, .ov-cam .livebox { display: block; }
  .ov-cam .livebox ha-card, .ov-cam .livebox hui-picture-entity-card { border-radius: 0; border: none; }
  .ov-lab { position: absolute; left: 8px; bottom: 6px; font-size: 13px; color: #fff; text-shadow: 0 1px 3px #000; z-index: 1; pointer-events: none; }
  .ov-lab .live { background: #e53935; color: #fff; font-size: 11px; padding: 1px 6px; border-radius: 4px; margin-right: 4px; text-shadow: none; }
  .ov-shot { position: absolute; right: -12px; bottom: -12px; width: min(220px, 34vw); border-radius: 10px; overflow: hidden; cursor: pointer;
    border: 2px solid #fff; box-shadow: 0 4px 16px rgba(0,0,0,.5); background: #000; }
  .ov-shot img { display: block; width: 100%; }
  .ov-shot .ov-lab { font-size: 11px; left: 0; right: 0; bottom: 0; padding: 3px 6px; background: rgba(0,0,0,.6); text-shadow: none; }
  .week { display: flex; flex-direction: column; gap: 6px; }
  .wkrow, .wscale { display: grid; grid-template-columns: 64px 1fr; align-items: center; gap: 10px; }
  .wscale { grid-template-columns: 64px repeat(4, 1fr) 0; font-size: 11px; color: var(--secondary-text-color); }
  .wday { font-size: 13px; color: var(--secondary-text-color); text-transform: capitalize; }
  .wbar { position: relative; height: 18px; border-radius: 4px; background: var(--inim-hover); overflow: hidden; }
  .wseg { position: absolute; top: 0; bottom: 0; cursor: pointer; }
  .wseg:hover { filter: brightness(1.25); }
  .wnow { position: absolute; top: -2px; bottom: -2px; width: 2px; background: var(--primary-text-color); opacity: .6; }
  .wtip { font-size: 13px; color: var(--secondary-text-color); min-height: 18px; margin-top: 4px; }
  .wlegend { display: flex; flex-wrap: wrap; gap: 12px; font-size: 12px; color: var(--secondary-text-color); }
  .wlegend i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 5px; vertical-align: -1px; }
  .faildlg .chip { cursor: pointer; }
  .faildlg .chip input { margin: 0 4px 0 0; accent-color: var(--inim-alarm); }
  .small.primary { background: var(--primary-color); color: var(--text-primary-color, #fff); border-color: var(--primary-color); }
  .small:disabled { opacity: .5; }
  h2.rhead { display: flex; align-items: center; gap: 8px; }
  h2.rhead > span { flex: 1; }
  .rbtn { display: inline-flex; align-items: center; gap: 4px; text-transform: none; letter-spacing: 0; font-weight: 500; }
  .rbtn.sel { background: var(--primary-color); color: var(--text-primary-color, #fff); border-color: var(--primary-color); }
  .rbtn ha-icon { --mdc-icon-size: 18px; }
  .rbtn { width: 32px; height: 32px; padding: 0; justify-content: center; border-radius: 50%; }
  .mv { position: absolute; top: 6px; right: 6px; display: flex; gap: 2px; z-index: 2; }
  .srow .mv { position: static; order: 9; }
  .mvb { width: 22px; height: 22px; border-radius: 6px; display: grid; place-items: center; cursor: pointer;
    color: var(--secondary-text-color); border: 1px solid var(--divider-color); background: var(--inim-card); }
  .mvb:hover { color: var(--primary-color); border-color: var(--primary-color); }
  .mvb ha-icon { --mdc-icon-size: 16px; }
  .srow:has(.mv) .sbtns { display: none; }
  .srow .sicon { --mdc-icon-size: 24px; color: var(--secondary-text-color); flex: none; }
  /* timers: one card each, the week as 0-24 h bars */
  .tmgrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 12px; align-items: stretch; }
  .tmcard { position: relative; border-radius: 16px; padding: 14px; background: var(--ha-card-background, var(--card-background-color));
    border: 1px solid var(--divider-color); box-sizing: border-box; display: flex; flex-direction: column; gap: 10px; }
  .tmcard.tm-edit { cursor: pointer; }
  .tmcard.tm-edit:hover { border-color: var(--primary-color); }
  .tmcard.tm-off .tmweek, .tmcard.tm-off .tmastro { opacity: .45; }
  .tmhead { display: flex; align-items: center; gap: 10px; }
  .tmhead .star { position: static; flex: none; }
  .tmhead .mv { position: static; order: 9; }
  .tmbadge { display: inline-flex; align-items: center; gap: 5px; margin-top: 3px; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600;
    color: var(--success-color, #43a047); background: color-mix(in srgb, var(--success-color, #43a047) 16%, transparent); }
  .tmbadge i { width: 6px; height: 6px; border-radius: 50%; background: currentColor; animation: tmpulse 1.6s ease-in-out infinite; }
  @keyframes tmpulse { 50% { opacity: .35; } }
  .tmname { flex: 1; min-width: 0; }
  .tmname .zname { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .tmsw { all: unset; flex: none; cursor: pointer; width: 44px; height: 26px; border-radius: 13px; position: relative;
    background: color-mix(in srgb, var(--primary-text-color) 22%, transparent); transition: background .2s; }
  .tmsw .knob { position: absolute; top: 3px; left: 3px; width: 20px; height: 20px; border-radius: 50%; background: #fff; transition: left .2s; }
  .tmsw.on { background: var(--success-color, #43a047); }
  .tmsw.on .knob { left: 21px; }
  .tmsw[disabled] { opacity: .5; cursor: default; }
  .tmsw .spin { position: absolute; inset: 5px; margin: auto; }
  .tmweek { display: flex; flex-direction: column; gap: 5px; }
  .tmday { display: grid; grid-template-columns: 30px 1fr auto; align-items: center; gap: 8px; font-size: 12px; color: var(--secondary-text-color); }
  .tmday b { font-weight: 500; }
  .tmday.today b { color: var(--primary-color); }
  .tmbar { position: relative; height: 8px; border-radius: 4px; background: color-mix(in srgb, var(--primary-text-color) 9%, transparent); overflow: hidden; }
  .tmbar i { position: absolute; top: 0; bottom: 0; border-radius: 4px; background: var(--primary-color); }
  .tmcard.tm-act .tmday.today .tmbar i { background: var(--success-color, #43a047); }
  .tmbar em { position: absolute; top: -2px; bottom: -2px; width: 2px; margin-left: -1px; background: var(--primary-text-color); opacity: .8; }
  .tmtxt { min-width: 84px; text-align: right; font-variant-numeric: tabular-nums; white-space: pre; }
  .tmscale { display: flex; justify-content: space-between; padding: 0 92px 0 38px; font-size: 10px; color: var(--secondary-text-color); opacity: .7; }
  .tmastro { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 14px; }
  .tmastro span { display: inline-flex; align-items: center; gap: 6px; padding: 6px 10px; border-radius: 10px;
    background: color-mix(in srgb, var(--primary-text-color) 7%, transparent); }
  .tmastro ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); }
  .tmastro .arrow { --mdc-icon-size: 16px; }
  .tmempty { font-size: 13px; color: var(--secondary-text-color); }
  .tmexs { display: flex; flex-direction: column; gap: 3px; padding-top: 6px; border-top: 1px dashed var(--divider-color); }
  .tmex { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--secondary-text-color); }
  .tmex ha-icon { --mdc-icon-size: 14px; color: var(--warning-color, #ffa600); }
  .tmex b { font-weight: 500; color: var(--primary-text-color); }
  .tmex.more { padding-left: 20px; }
  .ttile .star + .tname { padding-left: 28px; }
  h2.gh { display: flex; align-items: center; gap: 4px; }
  h2.fold { display: flex; align-items: center; gap: 6px; cursor: pointer; user-select: none; }
  h2.fold ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); }
  h2.fold .foldn { font-size: 12px; font-weight: 400; color: var(--secondary-text-color); }
  h2.gh .star { position: static; margin-left: -6px; }
  .model span[data-more] { cursor: pointer; }
  .warnv { color: var(--inim-partial); font-weight: 600; }

  .area-state { margin-top: 2px; font-size: 13px; color: var(--secondary-text-color); }

  /* the areas and the zones side by side (half and half) */
  .grid2.az { align-items: flex-start; }
  .grid2 > .azcol { flex: 1 1 300px; min-width: 0; display: flex; flex-direction: column; gap: 12px; }
  .azcol > h2.fold { margin-top: 0; }
  .grid2 > .azok { flex-basis: 100%; }
  .okside { display: none; }
  @media (min-width: 1100px) { .okside { display: block; } }   /* the green "nothing to report" line: a row of its own, under the rest */
  .grid2 { display: flex; flex-wrap: wrap; gap: 16px; }
  .grid2 > .card { flex: 1 1 300px; min-width: 0; }
  .narrow .grid2 { grid-template-columns: 1fr; }
  .layout { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; align-items: start; }
  .main { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
  @media (min-width: 1100px) {
    .layout { grid-template-columns: minmax(0, 1fr) minmax(320px, 26%); }
    /* the log is as tall as the left column and scrolls inside */
    .sidecol { position: relative; align-self: stretch; min-height: 300px; }
    /* dashboard: the green "nothing to report" line on top of the log, the log a fixed height */
    .sidecol.dash { align-self: start; min-height: 0; display: flex; flex-direction: column; gap: 12px; }
    .sidecol.dash .sidebox { position: relative; height: 540px; }
    .sidecol.dash .sidebox > .side { position: absolute; inset: 0; display: flex; flex-direction: column; }
    .sidecol.dash .sidebox.short { height: auto; } .sidecol.dash .sidebox.short > .side { position: static; }
    .okmain { display: none !important; }
    .wkside { margin: 0; display: flex; flex-direction: column; gap: 10px; } .wkside > h2 { margin: 0; }
    .sidecol > .side { position: absolute; inset: 0; display: flex; flex-direction: column; }
    .side .events { flex: 1; min-height: 0; overflow-y: auto; scrollbar-width: thin; }
  }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; }
  .chip { display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px 6px 8px; border-radius: 16px; border: none;
    font-size: 14px; color: var(--primary-text-color); }
  .chip ha-icon { --mdc-icon-size: 18px; }
  .chip.red { background: color-mix(in srgb, var(--inim-alarm) 18%, transparent); }
  .chip.red ha-icon { color: var(--inim-alarm); }
  .chip.orange { background: color-mix(in srgb, var(--inim-partial) 20%, transparent); }
  .chip.orange ha-icon { color: var(--inim-partial); }
  .chip.grey { background: var(--secondary-background-color); }
  .chip .cx { opacity: .7; font-weight: 400; }
  .small { margin-top: 12px; padding: 6px 14px 6px 10px; border-radius: 16px; border: 1px solid color-mix(in srgb, var(--primary-color) 35%, transparent);
    background: color-mix(in srgb, var(--primary-color) 8%, transparent); color: var(--primary-color); font-size: 13px; font-weight: 500;
    display: inline-flex; align-items: center; gap: 6px; align-self: flex-start; cursor: pointer; transition: background .15s, color .15s, border-color .15s; }
  .small ha-icon { --mdc-icon-size: 16px; }
  .pill.confirm { background: color-mix(in srgb, var(--inim-alarm) 16%, transparent); border-color: var(--inim-alarm); color: var(--inim-alarm); }
  .small.confirm { background: color-mix(in srgb, var(--inim-alarm) 16%, transparent); border-color: var(--inim-alarm); color: var(--inim-alarm); }

  .events { display: flex; flex-direction: column; }
  .evfold { display: grid; place-items: center; width: 28px; height: 28px; border-radius: 50%; cursor: pointer; color: var(--secondary-text-color); margin-left: 4px; }
  .evfold ha-icon { --mdc-icon-size: 22px; }
  h3.bfold { cursor: pointer; user-select: none; }
  .card.shut h3 { margin-bottom: 0; }
  .card.shut { align-self: start; }
  .ev { display: grid; grid-template-columns: 30px 92px 1fr; gap: 1px 10px; padding: 8px 4px; border-top: 1px solid var(--divider-color); align-items: start; }
  .ev:first-child { border-top: none; }
  .ev > ha-icon { --mdc-icon-size: 20px; color: var(--k); grid-row: span 2; width: 28px; height: 28px; display: grid; place-items: center;
    border-radius: 50%; background: color-mix(in srgb, var(--k) 16%, transparent); }
  .ev .t { color: var(--secondary-text-color); font-size: 12px; grid-row: span 2; padding-top: 5px; }
  .ev .w { font-size: 14px; }
  .ev .l { color: var(--secondary-text-color); font-size: 12px; grid-column: 3; }
  .ev.imp { background: color-mix(in srgb, var(--k) 8%, transparent); border-radius: 8px; }
  .ev.imp .w { color: var(--k); font-weight: 500; }
  .area b.tmem { color: var(--inim-partial); }
  .evdates { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 12px; margin-bottom: 12px; font-size: 14px; color: var(--secondary-text-color); }
  .evdates label { display: flex; align-items: center; gap: 6px; }
  .evsince { font-size: 12px; }
  .dpick { position: relative; display: inline-flex; align-items: center; gap: 6px; padding: 5px 8px; border-radius: 8px;
    border: 1px solid var(--divider-color); color: var(--primary-text-color); font-variant-numeric: tabular-nums; }
  .dpick ha-icon { --mdc-icon-size: 16px; color: var(--secondary-text-color); }
  .dpick:focus-within { border-color: var(--primary-color); }
  .dpick input { position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; padding: 0; border: 0; opacity: 0; cursor: pointer; }
  .evf { display: flex; gap: 4px; margin: -4px -4px 8px; padding: 0 4px 2px; overflow-x: auto; scrollbar-width: none; }
  .evf::-webkit-scrollbar { display: none; }
  .evf .evbtn { flex: none; white-space: nowrap; }
  .rhead .outf { display: inline-flex; flex: none; gap: 4px; font-size: 12px; font-weight: 400; text-transform: none; letter-spacing: 0; }
  .outnone { margin: 4px 0 12px; }
  .evbtn { padding: 3px 10px; border-radius: 12px; border: 1px solid var(--divider-color); background: transparent;
    color: var(--secondary-text-color); font-size: 12px; font-weight: 400; }
  .evbtn.sel { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
  h3 span[data-more], h3 span[data-logall] { cursor: pointer; }
  .evlog .evf { margin-bottom: 4px; }
  .evday { padding: 14px 4px 6px; font-size: 13px; font-weight: 600; color: var(--secondary-text-color); }
  .evday::first-letter { text-transform: uppercase; }
  .evend { display: flex; align-items: center; justify-content: center; gap: 8px; padding: 16px 4px 6px; }
  .badge { margin-left: 2px; min-width: 18px; height: 18px; padding: 0 5px; box-sizing: border-box; border-radius: 9px; font-size: 11px;
    display: inline-grid; place-items: center; background: var(--inim-alarm); color: #fff; font-weight: 600; }
  .badge.orange { background: var(--inim-partial); }
  .badge.walk { background: var(--primary-color); }
  .overlay { position: fixed; inset: 0; z-index: 10; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px;
    background: radial-gradient(circle at center, color-mix(in srgb, var(--inim-alarm) 55%, #000) 0%, color-mix(in srgb, var(--inim-alarm) 25%, #000) 70%);
    color: #fff; text-align: center; animation: ovflash 1.4s ease-in-out infinite; }
  .overlay { padding: calc(24px + var(--safe-area-inset-top, 0px)) 24px calc(24px + var(--safe-area-inset-bottom, 0px)); }
  @keyframes ovflash { 50% { filter: brightness(1.25); } }
  .ov-ring { width: 140px; height: 140px; border-radius: 50%; display: grid; place-items: center; border: 4px solid #fff;
    animation: pulse 1s infinite; }
  .ov-ring ha-icon { --mdc-icon-size: 76px; color: #fff; }
  .ov-title { font-size: 48px; font-weight: 700; letter-spacing: .1em; }
  .ov-what { font-size: 22px; opacity: .95; max-width: 90vw; }
  .ov-disarm { margin-top: 12px; display: inline-flex; align-items: center; gap: 12px; padding: 18px 40px; border-radius: 40px; border: none;
    background: #fff; color: var(--inim-alarm); font-size: 22px; font-weight: 700; }
  .ov-disarm ha-icon { --mdc-icon-size: 32px; }
  .ov-code { font-size: 32px; letter-spacing: 10px; min-height: 40px; }
  .overlay .key { background: rgba(255,255,255,.15); color: #fff; border-color: rgba(255,255,255,.35); }
  .overlay .key.ok { background: #fff; color: var(--inim-alarm); }
  .ov-hide { margin-top: 8px; background: transparent; border: 1px solid rgba(255,255,255,.5); color: #fff; border-radius: 16px; padding: 6px 16px; font-size: 13px; }
  .tabs { flex: 1; min-width: 0; align-self: stretch; display: flex; overflow-x: auto; scrollbar-width: none; padding-right: 4px; }
  .tabs::-webkit-scrollbar { display: none; }
  .tab { position: relative; flex: none; display: inline-flex; align-items: center; gap: 6px; padding: 0 14px; border: none; border-radius: 0;
    background: transparent; color: var(--app-header-text-color, #fff); opacity: .7; font-size: 14px; cursor: pointer; }
  .tab ha-icon { --mdc-icon-size: 20px; display: inline-flex; flex: none; width: var(--mdc-icon-size); height: var(--mdc-icon-size); }
  .tab::after { content: ""; position: absolute; left: 8px; right: 8px; bottom: 0; height: 2px; border-radius: 2px; background: transparent; }
  .tab.sel { opacity: 1; font-weight: 500; }
  .tab.sel::after { background: var(--app-header-text-color, #fff); }
  @media (max-width: 700px) {
    .toolbar { padding: var(--safe-area-inset-top, 0px) 4px 0; gap: 0; }
    .tab { padding: 0 13px; }
    .tab span { display: none; }
    .tab ha-icon { --mdc-icon-size: 24px; }
    .tab .badge { position: absolute; top: 9px; right: 3px; margin: 0; min-width: 16px; height: 16px; font-size: 10px; padding: 0 4px; }
  }

  .filters { display: flex; gap: 6px; flex-wrap: wrap; }
  /* phone: the zone filters on one line, scrolling sideways */
  @media (max-width: 700px) {
    .zfilters { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; margin: 0 -12px; padding: 0 12px; }
    .zfilters::-webkit-scrollbar { display: none; }
    .zfilters .filter { flex: none; padding: 6px 10px; }
    /* plan: layout buttons and Modifica on the first line, the floors on one sideways-scrolling line below */
    .pbar .pfloors { order: 2; flex: 1 0 100%; flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; margin: 0 -12px; padding: 0 12px; }
    .pbar .pfloors:empty { display: none; }
    .pbar .pfloors::-webkit-scrollbar { display: none; }
    .pbar .pfloors .filter, .pbar .pfloors .mvb { flex: none; }
    .pbar .pfloors .filter { padding: 6px 10px; }
  }
  .filter { padding: 6px 12px; border-radius: 16px; border: 1px solid var(--divider-color); background: transparent;
    color: var(--primary-text-color); font-size: 13px; }
  .filter span { color: var(--secondary-text-color); margin-left: 2px; }
  .filter.sel { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
  .filter.sel span { color: inherit; opacity: .8; }
  .zlist { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
  .zgrid { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 1fr); gap: 12px; align-items: start; }
  .zcol { min-width: 0; display: flex; flex-direction: column; gap: 12px; }
  .zgrid .zlist { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .zw-hist { position: sticky; top: 8px; max-height: calc(100vh - 140px); overflow-y: auto; }
  .zw-start { all: unset; cursor: pointer; flex: none; margin-left: auto; display: inline-flex; align-items: center; gap: 4px; padding: 6px 12px; border-radius: 16px; font-size: 13px; border: 1px solid var(--primary-color); color: var(--primary-color); }
  .zw-start.on { background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .zw-start ha-icon { --mdc-icon-size: 18px; }
  .zw-bar { align-items: center; }
  .zw-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; }
  .zw-title ha-icon { color: var(--primary-color); --mdc-icon-size: 20px; }
  .zw-h { margin: 4px 0 -4px; font-size: 14px; font-weight: 500; }
  .zw-h span { color: var(--secondary-text-color); font-weight: 400; margin-left: 4px; }
  .zw-n { display: inline-block; min-width: 20px; margin-right: 6px; padding: 0 5px; border-radius: 10px; text-align: center; font-size: 12px; background: var(--primary-color); color: #fff; }
  .zrow.wmiss { opacity: .6; }
  .zw-dhead { display: flex; align-items: center; gap: 10px; }
  .zw-dhead > ha-icon { color: var(--primary-color); }
  .zw-dhead .zmain { flex: 1; min-width: 0; }
  .zw-dmiss { display: flex; flex-wrap: wrap; gap: 4px; }
  .zw-dl { font-size: 12px; color: var(--secondary-text-color); margin: 10px 0 4px; }
  .zw-dmiss.ok span { color: var(--inim-ok); background: color-mix(in srgb, var(--inim-ok) 15%, transparent); }
  .zw-dmiss b { font-weight: 600; margin-right: 5px; }
  .zw-dmiss i { font-style: normal; opacity: .75; margin-left: 2px; font-variant-numeric: tabular-nums; }
  .zw-dmiss span { font-size: 12px; padding: 2px 8px; border-radius: 10px; background: var(--secondary-background-color, rgba(127,127,127,.15)); }
  .zw-hh { display: flex; align-items: center; gap: 8px; font-weight: 500; margin-bottom: 4px; }
  .zw-hh ha-icon { --mdc-icon-size: 20px; color: var(--primary-color); }
  .zw-hh span { margin-left: auto; font-size: 12px; font-weight: 400; color: var(--secondary-text-color); }
  .zw-day { font-size: 11px; text-transform: uppercase; letter-spacing: .05em; color: var(--secondary-text-color); margin: 12px 0 4px; }
  .zw-row { display: flex; align-items: center; gap: 10px; padding: 6px; margin: 0 -6px; border-radius: 10px; cursor: pointer; }
  .zw-row:hover { background: var(--inim-hover, rgba(127,127,127,.1)); }
  .zw-ic { flex: none; width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center;
    color: var(--inim-ok); background: color-mix(in srgb, var(--inim-ok) 16%, transparent); }
  .zw-ic ha-icon { --mdc-icon-size: 17px; }
  .zw-row.on .zw-ic { color: var(--inim-alarm); background: color-mix(in srgb, var(--inim-alarm) 18%, transparent); }
  .zw-tx { flex: 1; min-width: 0; display: flex; flex-direction: column; line-height: 1.25; }
  .zw-z { font-size: 13px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .zw-s { font-size: 12px; color: var(--secondary-text-color); }
  .zw-s b { font-weight: 400; }
  .zw-a { margin-left: 6px; color: var(--ac); }
  .zw-t { flex: none; font-size: 12px; color: var(--secondary-text-color); font-variant-numeric: tabular-nums; }
  @media (max-width: 1100px) { .zgrid .zlist { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  @media (max-width: 850px) { .zgrid { grid-template-columns: 1fr; } .zw-hist { position: static; max-height: 360px; } }
  @media (max-width: 600px) { .zgrid .zlist { grid-template-columns: 1fr; } }
  .slist { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(300px, 100%), 1fr)); gap: 8px; }
  .zrow, .srow { display: flex; align-items: center; gap: 12px; padding: 10px 12px; border-radius: 12px; cursor: pointer;
    background: var(--inim-card); border: 1px solid var(--divider-color); }
  .zrow > ha-icon { --mdc-icon-size: 24px; color: var(--inim-ok); flex: none; }
  .zrow.red > ha-icon { color: var(--inim-alarm); }
  .zrow.red { background: color-mix(in srgb, var(--inim-alarm) 10%, transparent); }
  .zrow.grey > ha-icon { color: var(--secondary-text-color); }
  .zmain { flex: 1; min-width: 0; }
  .zname { font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .zname.zhas { display: flex; align-items: center; min-width: 0; }
  .zname.zhas > span { overflow: hidden; text-overflow: ellipsis; min-width: 0; }
  .zname.zhas .pinfo { flex: none; }
  .zsub { font-size: 13px; color: var(--secondary-text-color); }
  .memo { color: var(--inim-partial); font-weight: 500; }
  .pill { flex: none; padding: 5px 12px; border-radius: 14px; border: 1px solid var(--divider-color); background: transparent;
    color: var(--primary-text-color); font-size: 12px; }
  .pill.on { background: var(--secondary-background-color); }

  .ogrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 8px; }
  /* Dashboard: one compact row per output (icon + name; the colour says on/off) */
  .ogrid.mini { grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 6px; }
  .otile.mini { flex-direction: row; align-items: center; gap: 10px; padding: 8px 12px; min-height: 0; }
  .otile.mini ha-icon { --mdc-icon-size: 22px; margin: 0; flex: none; }
  /* Dashboard: the icon in a round tinted circle, like the shutters and the cards (soft) */
  .otile.mini ha-icon.oic { width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center;
    background: color-mix(in srgb, var(--secondary-text-color) 15%, transparent); }
  .otile.mini.on ha-icon.oic { background: color-mix(in srgb, var(--inim-partial) 22%, transparent); }
  .otile.mini .oname { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .otile.mini .ostate { flex: none; font-size: 11px; }
  .otile.mini .mv { top: 50%; transform: translateY(-50%); right: 6px; }
  .spin { display: inline-block; width: 10px; height: 10px; margin-right: 6px; vertical-align: -1px; border-radius: 50%;
    border: 2px solid currentColor; border-right-color: transparent; animation: spin .8s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
  .pill.busy { color: var(--primary-color); border-color: var(--primary-color); opacity: 1; }
  .otile.busy { opacity: 1; border-color: var(--primary-color); }
  .otile { display: flex; flex-direction: column; align-items: flex-start; gap: 2px; padding: 12px; border-radius: 12px; text-align: left;
    background: var(--inim-card); border: 1px solid var(--divider-color); color: var(--primary-text-color); }
  .otile ha-icon { --mdc-icon-size: 26px; color: var(--secondary-text-color); margin-bottom: 4px; }
  .otile.on { background: color-mix(in srgb, var(--inim-partial) 16%, transparent); }
  .otile.on ha-icon { color: var(--inim-partial); }
  .otile:disabled { opacity: .5; }
  .oname { font-weight: 500; font-size: 14px; max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .ostate { font-size: 12px; color: var(--secondary-text-color); }
  .sbtns { display: flex; flex: none; border-radius: 999px; overflow: hidden;
    background: color-mix(in srgb, var(--primary-text-color) 7%, transparent); }
  .sbtns[inert] { opacity: .4; }
  .sbtns button { width: 46px; height: 38px; border: none; background: transparent; color: var(--primary-text-color);
    display: grid; place-items: center; cursor: pointer; -webkit-tap-highlight-color: transparent; }
  .sbtns button + button { border-left: 1px solid var(--divider-color); }
  .sbtns button ha-icon { --mdc-icon-size: 24px; }
  .sbtns button:hover { background: var(--inim-hover); }
  .sbtns button:active { background: color-mix(in srgb, var(--primary-color) 25%, transparent); }
  .sbtns button.sent { animation: sent .9s ease-out; }
  .sbtns button.on { color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 18%, transparent); }
  /* mini window: the shade covers it from the top as much as the shutter is closed */
  .shade { position: relative; flex: none; width: 22px; height: 26px; border: 2px solid var(--secondary-text-color);
    border-radius: 4px; overflow: hidden; background: color-mix(in srgb, var(--primary-color) 22%, transparent); }
  .shade i { position: absolute; left: 0; right: 0; top: 0; height: calc(100% - var(--pos) * 1%);
    background: repeating-linear-gradient(to bottom, var(--secondary-text-color) 0 3px, transparent 3px 4px); opacity: .85; }
  .srow .shp { flex: none; width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center; cursor: pointer;
    background: color-mix(in srgb, var(--secondary-text-color) 15%, transparent); color: var(--secondary-text-color); }
  .srow .shp ha-icon { --mdc-icon-size: 22px; }
  .srow .shp.open { color: var(--state-cover-open-color, #ff9800); background: color-mix(in srgb, var(--state-cover-open-color, #ff9800) 20%, transparent); }
  .srow .shp.cmv { color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 20%, transparent); }
  .srow .shp.cmv ha-icon { animation: covmv 1s ease-in-out infinite; }
  @keyframes covmv { 50% { opacity: .45; } }
  .srow.moving .zsub { color: var(--primary-color); }
  @keyframes sent { 0% { background: color-mix(in srgb, var(--primary-color) 45%, transparent); color: var(--primary-color); }
    100% { background: transparent; } }
  .round { width: 38px; height: 38px; border-radius: 50%; border: 1px solid var(--divider-color); background: transparent;
    color: var(--primary-text-color); display: grid; place-items: center; }
  .round ha-icon { --mdc-icon-size: 20px; }

  .tgrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 8px; }
  /* Centrale tab */
  .sgrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(165px, 1fr)); gap: 8px; }
  .sflag { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 12px; cursor: pointer;
    background: var(--inim-card); border: 1px solid var(--divider-color); font-size: 14px; }
  .sflag ha-icon { --mdc-icon-size: 20px; flex: none; }
  .sflag.ok ha-icon { color: var(--inim-ok); }
  .sflag.bad { border-color: var(--inim-alarm); background: color-mix(in srgb, var(--inim-alarm) 12%, var(--inim-card)); }
  .sflag.bad ha-icon { color: var(--inim-alarm); }
  .sflag.mem { border-color: var(--inim-partial); background: color-mix(in srgb, var(--inim-partial) 12%, var(--inim-card)); }
  .sflag.mem ha-icon { color: var(--inim-partial); }
  .sflag span { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sbstate { display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px 4px 8px; border-radius: 999px; font-size: 14px; font-weight: 500;
    background: color-mix(in srgb, var(--inim-ok) 16%, transparent); color: var(--inim-ok); margin-bottom: 12px; }
  .sbstate.bad { background: color-mix(in srgb, var(--inim-alarm, #db4437) 18%, transparent); color: var(--inim-alarm, #db4437); }
  .sbstate.warn { background: color-mix(in srgb, var(--inim-warn, #ff9800) 18%, transparent); color: var(--inim-warn, #ff9800); }
  .sbstate ha-icon { --mdc-icon-size: 18px; }
  .svals { display: grid; grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); gap: 8px 16px; }
  .svalue { display: flex; flex-direction: column; cursor: pointer; }
  .sl { font-size: 13px; color: var(--secondary-text-color); }
  .sv { font-size: 22px; font-weight: 500; }
  .sv span { font-size: 13px; font-weight: 400; color: var(--secondary-text-color); margin-left: 3px; }
  .scharts { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; margin-top: 16px; }
  .schart { cursor: pointer; }
  .schead { display: flex; justify-content: space-between; font-size: 13px; margin-bottom: 4px; }
  .schart svg { width: 100%; height: 70px; display: block; overflow: visible; }
  .schart path { fill: none; stroke: var(--primary-color); stroke-width: 2; }
  .sdays { display: flex; justify-content: space-between; font-size: 11px; color: var(--secondary-text-color); margin: 2px 0 4px; }
  .schart .muted { font-size: 12px; }
  .prows { margin-top: 14px; }
  .psrow { display: grid; grid-template-columns: 1fr 1fr 1fr; align-items: baseline; padding: 6px 0; border-top: 1px solid var(--divider-color); cursor: pointer; }
  .psrow.phead { border-top: none; cursor: default; font-size: 12px; color: var(--secondary-text-color); padding-top: 0; }
  .psrow .sv { font-size: 17px; }
  .pgbtns { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
  .pgeff { font-family: var(--paper-font-body1_-_font-family, inherit); font-weight: 400; font-size: 12px; color: var(--secondary-text-color); margin-top: 2px; }
  .pgbtns .small { margin-top: 0; }
  @media (max-width: 600px) {
    .pgbtns { flex-wrap: nowrap; gap: 4px; }
    .pgbtns .small { flex: 1 1 0; min-width: 0; justify-content: center; padding: 4px 6px; font-size: 12px; white-space: nowrap; }
    .pgbtns .small ha-icon { --mdc-icon-size: 15px; }
  }
  .proglo { display: flex; align-items: center; gap: 10px; margin-top: 16px; color: var(--secondary-text-color); }
  @media (max-width: 600px) {
    .sgrid { grid-template-columns: 1fr 1fr; gap: 6px; }
    .sflag { padding: 8px 10px; gap: 8px; font-size: 13px; align-items: center; min-height: 40px; }
    .sflag ha-icon { --mdc-icon-size: 18px; }
    .sflag span { white-space: normal; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; line-height: 1.25; }
  }
  .ssum { display: flex; align-items: center; gap: 10px; padding: 12px 14px; border-radius: 12px; cursor: pointer;
    background: color-mix(in srgb, var(--inim-ok) 12%, var(--inim-card)); border: 1px solid color-mix(in srgb, var(--inim-ok) 40%, transparent); }
  .ssum ha-icon { color: var(--inim-ok); --mdc-icon-size: 22px; }
  .ssum b { font-weight: 500; flex: 1; }
  .ssum .muted { font-size: 13px; }
  .ssum.bad { background: color-mix(in srgb, var(--inim-alarm) 10%, var(--inim-card)); border-color: color-mix(in srgb, var(--inim-alarm) 40%, transparent); }
  .ssum.bad ha-icon { color: var(--inim-alarm); }
  .ssum + .sgrid { margin-top: 8px; }
  .ssum .small { margin: 0 0 0 4px; }
  h2.gh .n { margin-left: 8px; min-width: 22px; height: 22px; padding: 0 6px; box-sizing: border-box; display: inline-grid; place-items: center;
    border-radius: 999px; font-size: 12px; font-weight: 600; letter-spacing: 0; color: var(--primary-text-color);
    background: color-mix(in srgb, var(--primary-text-color) 12%, transparent); vertical-align: middle; }
  .pgrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 8px; }
  .pcard { padding: 12px 14px; border-radius: 12px; background: var(--inim-card); border: 1px solid var(--divider-color); }
  .pcard.bad { border-color: var(--inim-alarm); background: color-mix(in srgb, var(--inim-alarm) 10%, var(--inim-card)); }
  .phd { display: flex; align-items: center; gap: 8px; }
  .pico { width: 36px; height: 36px; flex: none; fill: none; stroke: var(--secondary-text-color); stroke-width: 1.6; stroke-linejoin: round; stroke-linecap: round; }
  .pico .f { fill: color-mix(in srgb, var(--primary-color) 25%, transparent); stroke: var(--primary-color); }
  .pico .d { fill: var(--primary-color); stroke: none; }
  .pico .t { stroke: var(--primary-color); }
  .pcard.bad .pico, .pcard.bad .pico .t { stroke: var(--inim-alarm); }
  .pn { flex: 1; min-width: 0; font-weight: 500; line-height: 1.25; overflow-wrap: anywhere;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .pst { font-size: 12px; padding: 2px 8px; border-radius: 999px; flex: none; }
  .pst.ok { background: color-mix(in srgb, var(--inim-ok) 16%, transparent); color: var(--inim-ok); }
  .pst.bad { background: color-mix(in srgb, var(--inim-alarm) 16%, transparent); color: var(--inim-alarm); }
  .phd .star { margin-left: 2px; }
  .pstates { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 8px; }
  .pstates + .pstates { margin-top: 5px; }
  .psl { font-size: 11px; color: var(--secondary-text-color); align-self: center; margin-right: 2px; min-width: 42px; }
  .pstate { display: inline-flex; align-items: center; gap: 5px; font-size: 11px; padding: 2px 8px; border-radius: 999px;
    color: var(--secondary-text-color); border: 1px solid var(--divider-color); }
  .pstate i { width: 7px; height: 7px; border-radius: 50%; background: var(--divider-color); }
  .pstate.on { color: var(--inim-ok); border-color: var(--inim-ok); }
  .pstate.on i { background: var(--inim-ok); box-shadow: 0 0 6px var(--inim-ok); }
  .pcard.lit .pico .f { fill: var(--inim-ok); stroke: var(--inim-ok); filter: drop-shadow(0 0 4px var(--inim-ok)); }
  .pcard.lit .pico .t { stroke: var(--inim-ok); }
  .pstate.bad { color: var(--inim-alarm); border-color: var(--inim-alarm); }
  .pstate.bad i { background: var(--inim-alarm); }
  .pstate.warn { color: var(--inim-partial); border-color: var(--inim-partial); }
  .pstate.warn i { background: var(--inim-partial); }
  .pkv { display: grid; grid-template-columns: auto 1fr; gap: 3px 12px; margin-top: 8px; font-size: 13px; }
  .pkv span { color: var(--secondary-text-color); }
  .pkv b { font-weight: 500; text-align: right; }
  .pkv i { font-style: normal; color: var(--secondary-text-color); font-weight: 400; }
  .pbtns { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
  .sscen .slegend { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
  .pbook { width: 100%; border-collapse: collapse; font-size: 14px; }
  .pgrid2 { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 10px; }
  .pgc { padding: 12px 14px; display: flex; flex-direction: column; gap: 4px; }
  .pgt { display: flex; align-items: center; gap: 8px; font-weight: 600; margin-bottom: 4px; }
  .pgt ha-icon { --mdc-icon-size: 20px; color: var(--secondary-text-color); }
  .pgoff { margin-left: auto; font-style: normal; font-size: 12px; color: var(--inim-alarm); }
  .pgrow { display: flex; gap: 10px; font-size: 13px; line-height: 1.35; }
  .pgrow > span { flex: none; width: 92px; color: var(--secondary-text-color); display: flex; align-items: center; gap: 6px; }
  .pgrow > b { font-weight: 500; min-width: 0; overflow-wrap: anywhere; }
  .pgf { font-family: var(--code-font-family, monospace); font-size: 12px; }
  .pgled { width: 10px; height: 10px; border-radius: 50%; display: inline-block; flex: none; }
  .pgkeys { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
  .pgkeys span { font-size: 11px; padding: 2px 7px; border-radius: 10px; background: var(--secondary-background-color, rgba(127,127,127,.12)); }
  .pbook td { padding: 6px 4px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
  .pbook th { text-align: left; font-size: 12px; font-weight: 500; color: var(--secondary-text-color); padding: 0 4px 6px; }
  .pbook ha-icon { --mdc-icon-size: 18px; color: var(--primary-color); }
  .pbook .pbn { width: 24px; color: var(--secondary-text-color); }
  .pbook .pbnum { font-variant-numeric: tabular-nums; white-space: nowrap; }
  .sctwrap { overflow-x: auto; }
  .sct { border-collapse: collapse; width: 100%; font-size: 13px; }
  .sct th.sca { height: 92px; vertical-align: bottom; padding: 0 1px 4px; }
  .sct th.sca span { writing-mode: vertical-rl; transform: rotate(180deg); white-space: nowrap; font-weight: 500; font-size: 11px; color: var(--secondary-text-color); }
  .sct td { padding: 3px 1px; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
  .sct td.scn { display: flex; align-items: center; gap: 2px; min-width: 110px; font-weight: 500; white-space: nowrap; }
  .sct td.scn .star { position: static; width: 26px; height: 26px; flex: none; }
  .sct td.scc { text-align: center; }
  .sct td.scc .smode { display: inline-grid; place-items: center; width: 20px; height: 20px; padding: 0; border-radius: 6px; font-weight: 600; font-size: 11px; }
  .sct td.scb { text-align: right; }
  .sct td.scb button { padding: 4px 8px; }
  .sscrow { padding: 8px 0; border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
  .sschd { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 6px; }
  .sscname { font-weight: 600; }
  .sscareas { display: flex; flex-wrap: wrap; gap: 4px; }
  .smode { font-size: 12px; padding: 2px 8px; border-radius: 10px; white-space: nowrap; background: rgba(127,127,127,.12); color: var(--secondary-text-color); }
  .smode.tot { background: rgba(229,57,53,.18); color: #e53935; }
  .smode.ist { background: rgba(251,140,0,.18); color: #fb8c00; }
  .smode.par { background: rgba(253,216,53,.22); color: #c6a700; }
  .smode.dis { background: rgba(67,160,71,.16); color: #43a047; }
  .smode.none { opacity: .55; }
  .pinfo { display: inline-flex; align-items: center; margin-left: 6px; cursor: pointer; color: var(--secondary-text-color); vertical-align: middle; }
  .pinfo ha-icon { --mdc-icon-size: 16px; }
  .pinfo:hover { color: var(--primary-color); }
  .pfun { display: flex; align-items: center; gap: 8px; margin-top: 8px; font-size: 13px; }
  .ptag { text-transform: uppercase; font-size: 11px; font-weight: 600; letter-spacing: .04em; padding: 2px 8px; border-radius: 999px;
    color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 15%, transparent); }
  .ttile { position: relative; padding: 14px; border-radius: 12px; cursor: pointer; background: var(--inim-card); border: 1px solid var(--divider-color); }
  .tname { font-size: 14px; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .tval { font-size: 32px; font-weight: 300; margin-top: 4px; }
  .tval span { font-size: 16px; color: var(--secondary-text-color); margin-left: 2px; }
  .igrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(112px, 1fr)); gap: 8px; }
  .itile { all: unset; box-sizing: border-box; cursor: pointer; display: flex; flex-direction: column; align-items: center; gap: 6px; padding: 10px 8px 8px;
    border-radius: 12px; background: var(--inim-card); border: 1px solid var(--divider-color); }
  .itile:hover { border-color: var(--primary-color); }
  .itile .isvg { width: 84px; display: block; }
  .itile span { font-size: 12px; color: var(--secondary-text-color); }
  .itile.empty { opacity: .55; }
  .itile em { font-style: normal; font-size: 11px; color: var(--primary-color); max-width: 100%; display: flex; gap: 3px; white-space: nowrap; }
  .itile em span { overflow: hidden; text-overflow: ellipsis; }
  .itile em b { flex: none; font-weight: 600; }
  .tmode { display: inline-block; margin-top: 4px; padding: 2px 8px; border-radius: 999px; font-size: 12px; font-weight: 500;
    background: color-mix(in srgb, var(--secondary-text-color) 14%, transparent); color: var(--secondary-text-color); }
  .tmode.heat { color: #ef6c00; background: color-mix(in srgb, #ef6c00 14%, transparent); }
  .tmode.cool { color: #039be5; background: color-mix(in srgb, #039be5 14%, transparent); }
  .spark { margin-top: 6px; min-height: 52px; }
  .spark svg { width: 100%; height: 36px; display: block; overflow: visible; }
  .spark path { fill: none; stroke: var(--primary-color); stroke-width: 2; stroke-linejoin: round; }
  .spark span { font-size: 11px; color: var(--secondary-text-color); }

  .pclamps { margin-top: 8px; font-size: 13px; }
  .wsub { margin-top: 10px; font-size: 12px; font-weight: 600; color: var(--secondary-text-color); }
  .prow { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 0 8px; align-items: stretch; }
  .pcol { display: flex; flex-direction: column; }
  .pcol > h2.gh { margin-bottom: 10px; }
  .pcol > h2.ghide { visibility: hidden; }
  .pcolcards { flex: 1; display: grid; gap: 8px; grid-auto-rows: 1fr; }
  .pgrid.top { grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); align-items: start; }
  .wgrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 8px; margin-bottom: 16px; }
  .wcard { padding: 10px 12px; }
  .tgh { cursor: pointer; user-select: none; display: flex; align-items: center; gap: 6px; }
  .tgh ha-icon { --mdc-icon-size: 20px; transition: transform .15s; }
  .tgh.shut ha-icon { transform: rotate(-90deg); }
  .tgh .n { font-size: 12px; padding: 0 7px; border-radius: 9px; background: rgba(127,127,127,.2); font-weight: 500; }
  .wh { font-weight: 600; margin-bottom: 6px; }
  .wrow { display: flex; align-items: center; gap: 8px; padding: 5px 0; border-top: 1px solid var(--divider-color); cursor: pointer; min-width: 0; }
  .wrow.free { cursor: default; color: var(--secondary-text-color); opacity: .6; }
  .wrow.free.btn { opacity: .85; }
  .wt { font-family: var(--code-font-family, monospace); font-size: 12px; min-width: 34px; flex: none; color: var(--secondary-text-color); }
  .wi { --mdc-icon-size: 18px; flex: none; color: var(--secondary-text-color); }
  /* one line, dots when it does not fit (the whole name: hover, or a tap) */
  .wn { flex: 1; min-width: 0; line-height: 1.3; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .wrow.hid.open .wn { white-space: normal; overflow-wrap: anywhere; }
  .wrow.hid { cursor: pointer; }
  .wnote { display: none; font-size: 12px; color: var(--secondary-text-color); margin-top: 2px; }
  .wrow.hid.open .wnote { display: block; }
  .ws { font-size: 12px; flex: none; color: var(--secondary-text-color); }
  .ws.pill { font-weight: 600; min-width: 34px; text-align: center; padding: 2px 8px; border-radius: 10px;
    background: rgba(127, 127, 127, .18); }
  .ws.pill.on { background: var(--warning-color, #ffa000); color: #000; }
  .wi.ok, .ws.ok { color: var(--success-color, #43a047); }
  .wi.bad, .ws.bad { color: var(--error-color, #db4437); }
  .wi.on, .ws.on { color: var(--warning-color, #ffa000); }
  .cgrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 8px; }
  .cgrid.terminali { grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); }
  .cgrid > * { min-width: 0; overflow: hidden; }
  .okbox { display: flex; align-items: center; gap: 8px; }
  /* title in bold, the detail smaller underneath */
  .okt { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
  .okt b { font-weight: 500; }
  .okt span { font-size: 13px; color: var(--secondary-text-color); }
  .okbox ha-icon { color: var(--inim-ok); }

  @media (max-width: 1100px) { .zlist { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
  @media (max-width: 850px) { .zlist { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  :host(inim-alarm-card) { min-height: 0; background: none; }
  ha-card.inimcard { display: flex; flex-direction: column; gap: 12px; padding: 0; background: none; border: none; box-shadow: none; container-type: inline-size; }
  /* compact: as small as a mushroom card, for crowded dashboards */
  .inimcard.compact .hero { padding: 10px 12px; gap: 8px 10px; }
  .inimcard.compact .hero-text { flex: 1 1 0; }
  .inimcard.compact .ring { width: 40px; height: 40px; border-width: 2px; }
  /* icon_style: soft (tinted circle), filled (solid circle, white icon), outline (ring only) */
  .inimcard.is-soft .ring { border-color: transparent; }
  .inimcard.is-filled .ring { background: var(--c); border-color: var(--c); color: #fff; }
  .inimcard.is-outline .ring { background: transparent; }
  .inimcard.is-white .ring { background: #fff; border-color: #fff; box-shadow: 0 1px 3px rgba(0,0,0,.25); }
  .inimcard.compact .ring ha-icon { --mdc-icon-size: 22px; }
  .inimcard.compact .state { font-size: 15px; line-height: 1.25; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .inimcard.compact .since, .inimcard.compact .model { display: none; }
  .inimcard.compact .summary { font-size: 12px; margin-top: 1px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .inimcard.compact .actions { width: 100%; gap: 6px; flex-wrap: nowrap; }
  .inimcard.compact .act { flex: 1 1 0; min-width: 0; width: auto; height: 40px; flex-direction: row; gap: 6px; padding: 0 6px;
    border-radius: 12px; font-size: 12px; }
  .inimcard.compact .act ha-icon { --mdc-icon-size: 20px; }
  .inimcard.compact .act span { display: none; }
  .inimcard.compact .act:only-child:not(.arm) span { display: inline; }
  .inimcard.compact .act.holding::after { animation-name: fillx; transform-origin: left; transform: scaleX(0); }
  /* compact card: the arming modes (and the code) in a popup */
  dialog.armdlg { border: none; border-radius: 20px; padding: 16px; width: min(92vw, 380px); box-sizing: border-box;
    background: var(--ha-dialog-surface-background, var(--mdc-theme-surface, var(--primary-background-color, #1c1c1c))); color: var(--primary-text-color); box-shadow: 0 10px 40px rgba(0,0,0,.5); }
  dialog.armdlg::backdrop { background: rgba(0,0,0,.55); }
  .dlg-head { display: flex; align-items: center; justify-content: space-between; font-size: 18px; font-weight: 600; margin-bottom: 14px; }
  .dlg-x { all: unset; cursor: pointer; width: 36px; height: 36px; display: grid; place-items: center; border-radius: 50%; color: var(--secondary-text-color); }
  .dlg-acts { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .dlg-acts .act { width: auto; height: 88px; }
  .dlg-sub { display: flex; align-items: center; gap: 6px; margin: -6px 0 14px; padding: 6px 10px 6px 8px; width: fit-content;
    border-radius: 999px; font-size: 13px; color: var(--secondary-text-color); }
  .dlg-sub ha-icon { --mdc-icon-size: 18px; }
  .dlg-sub.nudge { animation: subnudge 1.4s ease; }
  .dlg-sub.nudge ha-icon { animation: subpress .5s ease 2; }
  @keyframes subnudge { 0%, 100% { background: transparent; color: var(--secondary-text-color); }
    12%, 75% { background: var(--primary-color); color: var(--text-primary-color, #fff); } }
  @keyframes subpress { 50% { transform: translateY(3px) scale(.85); } }
  .act.nudge { animation: actnudge .35s ease; }
  @keyframes actnudge { 25% { transform: translateX(-4px); } 75% { transform: translateX(4px); } }
  .flow { display: flex; flex-direction: column; align-items: center; text-align: center; padding: 8px 0 6px; }
  .flow .fring { position: relative; width: 104px; height: 104px; border-radius: 50%; display: grid; place-items: center;
    background: color-mix(in srgb, var(--b, var(--inim-alarm)) 16%, transparent); color: var(--b, var(--inim-alarm)); margin-bottom: 14px; }
  .flow .fring > ha-icon { --mdc-icon-size: 52px; }
  .flow.run .fring::after { content: ""; position: absolute; inset: -6px; border-radius: 50%;
    border: 3px solid transparent; border-top-color: var(--b); animation: fspin 1s linear infinite; }
  @keyframes fspin { to { transform: rotate(360deg); } }
  .flow.ok .fring { background: var(--b); color: #fff; animation: fpop .4s ease; }
  @keyframes fpop { 0% { transform: scale(.7); } 70% { transform: scale(1.06); } 100% { transform: scale(1); } }
  .flow .fcheck { position: absolute; right: -2px; bottom: -2px; width: 34px; height: 34px; border-radius: 50%; display: grid; place-items: center;
    background: var(--inim-ok); color: #fff; border: 3px solid var(--ha-dialog-surface-background, var(--mdc-theme-surface, var(--primary-background-color, #1c1c1c))); }
  .flow .fcheck ha-icon { --mdc-icon-size: 20px; }
  .flow .ft { font-size: 20px; font-weight: 600; }
  .flow .fs { margin-top: 4px; font-size: 15px; color: var(--secondary-text-color); }
  .flow.ok .fs { font-size: 18px; color: var(--primary-text-color); }
  .flow.err .fring { --b: var(--inim-alarm); }
  dialog.armdlg .fbtns { display: flex; justify-content: flex-end; gap: 8px; margin-top: 8px; }
  dialog.armdlg .failh { color: var(--inim-alarm); display: flex; align-items: center; gap: 8px; margin: 0 0 12px; font-size: 17px; }
  dialog.armdlg .chips { margin-bottom: 14px; }
  dialog.armdlg .chip { cursor: pointer; }
  dialog.armdlg .chip input { margin: 0 4px 0 0; accent-color: var(--inim-alarm); }
  dialog.armdlg .keypad { background: none; border: none; padding: 0; }
  .faildlg .failh { color: var(--inim-alarm); display: flex; align-items: center; gap: 8px; margin: 0 0 12px; font-size: 17px; }
  .faildlg .failh ha-icon { color: var(--inim-alarm); }
  .faildlg .chips { margin-bottom: 14px; }
  .faildlg .fbtns { display: flex; justify-content: flex-end; gap: 8px; }
  /* compact card, armed: the whole card pulses red, easy to spot from afar (blink: false turns it off) */
  /* armed: a red veil fades in and out over the card (opacity only: smooth, and a redraw
     doesn't restart it thanks to the delay taken from the clock). blink: false turns it off */
  .hero.armblink { isolation: isolate; background: var(--inim-card); }   /* armed: no colour wash under the red blink (it turned muddy) */
  .hero.armblink::before { content: ""; position: absolute; inset: 0; border-radius: inherit; z-index: -1; pointer-events: none;
    background: #f00; opacity: 0; animation: armblink 1.6s ease-in-out var(--ad, 0s) infinite; }
  @keyframes armblink { 0%, 100% { opacity: 0; } 50% { opacity: var(--blk, .32); } }
  /* compact card: plain background (no colour wash); armed, the whole card fades to full red and back */
  .inimcard.compact .hero { background: var(--inim-card); }
  .inimcard.compact .hero.armblink { --blk: .6; }
  @container (max-width: 640px) {
    .hero { padding: 14px; gap: 14px; }
    .ring { width: 56px; height: 56px; border-width: 2px; } .ring ha-icon { --mdc-icon-size: 30px; }
    .state { font-size: 21px; }
    .summary { font-size: 14px; }
    .model { display: none; }
    .actions { width: 100%; gap: 8px; } .act { flex: 1; width: auto; height: 72px; font-size: 12px; } .act ha-icon { --mdc-icon-size: 26px; }
    .since { display: block; margin: 2px 0 0; font-size: 13px; }
    .kp-grid { grid-template-columns: repeat(3, minmax(64px, 84px)); }
  }
  @media (max-width: 600px) {
    .zlist, .cgrid { grid-template-columns: minmax(0, 1fr); }
    .srow { gap: 10px; padding: 8px 8px 8px 12px; }
    .ogrid, .tgrid, .cgrid.terminali { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .content { padding: 12px; gap: 12px; }
    .grid2 { grid-template-columns: 1fr; gap: 12px; }
    .card { padding: 12px; }
    .hero { padding: 12px; gap: 10px 12px; }
    .hero-text { flex: 1 1 0; }
    .ring { width: 48px; height: 48px; border-width: 2px; } .ring ha-icon { --mdc-icon-size: 26px; }
    .state { font-size: 20px; }
    .summary { font-size: 13px; margin-top: 2px; }
    .model { font-size: 11px; margin-top: 3px; }
    .actions { width: 100%; gap: 6px; } .act { flex: 1; width: auto; height: 58px; gap: 3px; font-size: 12px; border-radius: 12px; } .act ha-icon { --mdc-icon-size: 22px; }
    .since { display: block; margin: 1px 0 0; font-size: 12px; }
    .areas { grid-template-columns: 1fr 1fr; }
    .area-state { font-size: 12px; }
  }
`;

if (!customElements.get("inim-alarm-panel")) customElements.define("inim-alarm-panel", InimAlarmPanel);

// The same alarm screen as a Lovelace card, for any dashboard:
//   type: custom:inim-alarm-card
//   pin: false        # the alarm panel without PIN (default: the one with PIN)
//   entry: 1          # second Inim panel, if there is more than one (default: 0)
//   details: false    # without the line with model, firmware, voltage, scenario and GSM
//   compact: true     # small, like a mushroom card (icon, state, buttons in one row)
//   blink: false      # no red blinking while armed (on by default)
//   icon_style: filled  # compact: soft, filled (solid circle, white icon), white or outline (default: ring)
class InimAlarmCard extends InimAlarmPanel {
  constructor() {
    super();
    this._card = true;
    this._tab = "allarme";
  }
  setConfig(config) {
    this._config = config || {};
    this._entry = Number(this._config.entry) || 0;
    this._sig = "";
    if (this._hass) this._maybeRender();
  }
  getCardSize() { return 3; }
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }
  static getStubConfig() { return { pin: true }; }
}
const IT_UI = (document.documentElement.lang || "it").startsWith("it");
if (!customElements.get("inim-alarm-card")) {
  customElements.define("inim-alarm-card", InimAlarmCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "inim-alarm-card",
    name: IT_UI ? "Inim Prime - Allarme" : "Inim Prime - Alarm",
    description: IT_UI
      ? "Stato dell'allarme, chi l'ha inserito e i pulsanti da tenere premuti (con o senza PIN)."
      : "Alarm state, who armed it and the hold-to-confirm buttons (with or without PIN).",
    preview: true,
  });
}

// The Casa 3D as a Lovelace card: the house in 3D, turned and zoomed with a finger or the mouse
//   type: custom:inim-house-card
//   floor: Interrato   # optional: only this floor (its name, or its number from 1);
//                      # without it, the floor shown big and the others small beside it (tap one to see it)
//   height: 420        # optional, in px
//   entry: 1           # second Inim panel, if there is more than one (default: 0)
class InimHouseCard extends InimAlarmPanel {
  constructor() {
    super();
    this._card = true;
    this._houseCard = true;
    this._tab = "piantina";
  }
  setConfig(config) {
    this._config = config || {};
    this._entry = Number(this._config.entry) || 0;
    this._sig = "";
    if (this._hass) this._maybeRender();
  }
  _savePlanView() {}   // the floor picked on the card stays on the card
  _fitPlan() {
    const wrap = this.shadowRoot.querySelector(".planwrap");
    if (wrap) wrap.style.setProperty("--ph", `${Number(this._config?.height) || 420}px`);
  }
  getCardSize() { return 8; }
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }
  static getStubConfig() { return {}; }
}
if (!customElements.get("inim-house-card")) {
  customElements.define("inim-house-card", InimHouseCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "inim-house-card",
    name: IT_UI ? "Inim Prime - Casa 3D" : "Inim Prime - House 3D",
    description: IT_UI
      ? "La casa in 3D con i sensori e le stanze rosse: tutti i piani o uno solo (floor)."
      : "The house in 3D with the sensors and the red rooms: all floors or one (floor).",
    preview: false,
  });
}

// One Inim output as a Lovelace card, to put anywhere:
//   type: custom:inim-output-card
//   entity: switch.uscite_giardino
//   name: Cancello giardino   # optional (default: the output's name)
//   icon: mdi:gate            # optional (default: from the name)
//   hold: true                # optional: long press to switch it (default: as chosen in the Uscite tab)
//   compact: true             # optional: small, like a mushroom card (round icon, name only)
//   icon_style: filled        # compact: soft (default), filled (solid circle, white icon), white (white circle, coloured icon) or outline
//   color: orange             # optional: icon colour when on (HA colour name or #hex)
//   blink: binary_sensor.zone_basculante   # optional: the card blinks red while this is on/open
//   badge: switch.uscite_carraio_timer     # optional: a small badge on the icon while this is on
//   badge_icon: mdi:timer-outline          # optional: the badge's icon (default: a timer)
// Outputs switched with a tap open their details with a long press.
let inimPanelsPromise = null;
class InimOutputCard extends HTMLElement {
  setConfig(config) {
    if (!config?.entity) throw new Error(IT_UI ? "Manca entity (es. switch.uscite_giardino)" : "Missing entity (e.g. switch.uscite_giardino)");
    this._config = config;
    this._render();
  }

  set hass(hass) {
    // redraw when the output, the blink sensor or the badge entity change
    const ids = [this._config?.entity, this._config?.blink, this._config?.badge].filter(Boolean);
    const old = ids.map((id) => this._hass?.states[id]);
    this._hass = hass;
    window.inimAlarmWatch?.(this, hass);
    if (!this._panelHold) this._loadHold();
    const st = hass.states[this._config?.entity];
    if (this._busyAt && st && st.last_updated !== this._busyLu) this._busyAt = 0;
    if (ids.some((id, i) => hass.states[id] !== old[i]) || !this.shadowRoot) this._render();
  }

  // the outputs chosen for long press in the panel (Uscite tab), shared by all users
  _loadHold() {
    this._panelHold = new Set();
    inimPanelsPromise = inimPanelsPromise || this._hass.connection.sendMessagePromise({ type: "inim_alarm/dashboard_entities" }).catch(() => ({ panels: [] }));
    inimPanelsPromise.then((r) => {
      const out = (r.panels || []).flatMap((p) => (p.outputs || []).map((o) => ({ ...o, hold: (p.hold || []).includes(o.entity) })))
        .find((o) => o.entity === this._config?.entity);
      this._out = out || null;
      this._panelHold = new Set(out?.hold ? [out.entity] : []);
      this._render();
    });
  }

  _holdOn() {
    return typeof this._config?.hold === "boolean" ? this._config.hold : this._panelHold?.has(this._config?.entity);
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const id = this._config.entity, st = this._hass.states[id];
    const on = st?.state === "on", na = !st || st.state === "unavailable";
    const busy = this._busyAt && Date.now() - this._busyAt < 10000;
    const name = this._config.name || this._out?.name || st?.attributes.friendly_name || id;
    const icon = this._config.icon || (st?.attributes.icon !== "mdi:electric-switch" && st?.attributes.icon) || outputIcon(name, id, on);
    const hold = this._holdOn();
    const sub = busy ? (IT_UI ? "Invio…" : "Sending…") : na ? (IT_UI ? "Non disponibile" : "Unavailable")
      : hold ? (IT_UI ? "Tieni premuto" : "Hold") : on ? (IT_UI ? "Acceso" : "On") : (IT_UI ? "Spento" : "Off");
    const compact = Boolean(this._config.compact);
    const isOn = (eid) => ["on", "open", "opening", "unlocked"].includes(this._hass.states[eid]?.state);
    const blink = this._config.blink && isOn(this._config.blink);       // e.g. the garage door is open
    const badge = this._config.badge && isOn(this._config.badge);       // e.g. the gate's timer is on
    const color = this._config.color ? (/^(#|rgb|var\()/.test(this._config.color) ? this._config.color : `var(--${this._config.color}-color, ${this._config.color})`) : "";
    this.shadowRoot.innerHTML = `<style>
      :host { display: block; }
      ha-card { height: 100%; }
      ${color ? `:host { --ic: ${color}; }` : ""}
      button { all: unset; box-sizing: border-box; position: relative; overflow: hidden; display: flex; align-items: center; gap: 12px; width: 100%; height: 100%;
        min-height: 56px; padding: 12px 16px; border-radius: var(--ha-card-border-radius, 12px); cursor: pointer;
        user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; touch-action: manipulation; }
      button:disabled { opacity: .5; cursor: default; }
      button.on { background: color-mix(in srgb, var(--state-switch-on-color, #ffb300) 16%, transparent); }
      button > * { position: relative; z-index: 1; }
      .ic { --mdc-icon-size: 26px; color: var(--secondary-text-color); flex: none; }
      button.on .ic { color: var(--state-switch-on-color, #ffb300); }
      .tx { display: flex; flex-direction: column; min-width: 0; }
      .nm { font-weight: 500; font-size: 15px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--primary-text-color); }
      .sb { font-size: 12px; color: var(--secondary-text-color); }
      button::after { content: ""; position: absolute; inset: 0; background: var(--state-switch-on-color, #ffb300); opacity: .3; transform: scaleX(0); transform-origin: left; }
      button.holding::after { animation: fillx .7s linear forwards; }
      @keyframes fillx { to { transform: scaleX(1); } }
      .spin { width: 12px; height: 12px; border: 2px solid currentColor; border-right-color: transparent; border-radius: 50%; display: inline-block;
        animation: sp .8s linear infinite; vertical-align: -2px; margin-right: 4px; }
      @keyframes sp { to { transform: rotate(360deg); } }
      ${color ? `button.on .ic { color: var(--ic); }` : ""}
      /* compact: like a mushroom entity card (round icon, name only) */
      .cp { padding: 8px 12px; gap: 10px; }
      .cp .shp { position: relative; flex: none; width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center;
        background: color-mix(in srgb, var(--secondary-text-color) 15%, transparent); }
      .cp.on .shp { background: color-mix(in srgb, var(--ic, var(--state-switch-on-color, #ffb300)) 25%, transparent); }
      .cp .ic { --mdc-icon-size: 22px; }
      .cp .nm { font-size: 14px; font-weight: 600; }
      .cp .sb { font-size: 11px; }
      .cp .sb { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
      /* icon_style: filled = solid circle with a white icon, outline = ring only */
      .is-filled .cp .shp { background: color-mix(in srgb, var(--secondary-text-color) 55%, transparent); }
      .is-filled .cp .ic, .is-filled .cp.on .ic { color: #fff; }
      .is-filled .cp.on .shp { background: var(--ic, var(--state-switch-on-color, #ff9800)); }
      .is-outline .cp .shp { background: transparent; box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--secondary-text-color) 60%, transparent); }
      .is-outline .cp.on .shp { box-shadow: inset 0 0 0 2px var(--ic, var(--state-switch-on-color, #ff9800)); }
      /* while pressed: the circle turns blue in every style; a long press fills it like a clock */
      .cp .shp { transition: background-color .12s; }
      .cp:active .shp, .cp.holding .shp { background: var(--primary-color) !important; box-shadow: none !important; }
      .cp:active .ic, .cp.holding .ic { color: #fff !important; }
      .cp.holding .shp { background: conic-gradient(var(--primary-color) calc(var(--hp) * 1%), color-mix(in srgb, var(--primary-color) 35%, transparent) 0) !important;
        animation: hp .7s linear forwards; }
      @keyframes hp { from { --hp: 0; } to { --hp: 100; } }
      /* white = white circle, coloured icon (grey when off) */
      .is-white .cp .shp, .is-white .cp.on .shp { background: #fff; box-shadow: 0 1px 3px rgba(0,0,0,.25); }
      .is-white .cp .ic { color: #8a8f98; }
      .is-white .cp.on .ic { color: var(--ic, var(--state-switch-on-color, #ff9800)); }
      .bdg { position: absolute; right: -4px; top: -4px; width: 18px; height: 18px; border-radius: 50%; display: grid; place-items: center;
        background: var(--blue-color, #2196f3); color: #fff; --mdc-icon-size: 12px; }
      .shp, .icw { position: relative; flex: none; display: grid; place-items: center; }
      ha-card.blink { animation: soft-blink 1.2s infinite; }
      @keyframes soft-blink { 50% { background-color: rgba(255, 0, 0, .6); } }
      /* long-press outputs: a small hand at the right, as on the panel tiles */
      .cp .hand { margin-left: auto; flex: none; --mdc-icon-size: 18px; color: var(--secondary-text-color); opacity: .7; }
    </style>
    <ha-card class="${blink ? "blink" : ""} ${["filled", "outline", "white"].includes(this._config.icon_style) ? `is-${this._config.icon_style}` : ""}" style="animation-delay:-${Date.now() % 1200}ms"><button class="${on ? "on" : ""} ${compact ? "cp" : ""}" ${na || busy ? "disabled" : ""}>
      ${(() => {
        const b = badge ? `<ha-icon class="bdg" icon="${esc(this._config.badge_icon || "mdi:timer-outline")}"></ha-icon>` : "";
        return compact
          ? `<span class="shp"><ha-icon class="ic" icon="${esc(icon)}"></ha-icon>${b}</span>`
          : `<span class="icw"><ha-icon class="ic" icon="${esc(icon)}"></ha-icon>${b}</span>`;
      })()}
      <div class="tx"><span class="nm">${esc(name)}</span>${compact && !busy && !na ? "" : `<span class="sb">${busy ? `<span class="spin"></span>` : ""}${sub}</span>`}</div>
      ${compact && hold ? `<ha-icon class="hand" icon="mdi:gesture-tap-hold"></ha-icon>` : ""}
    </button></ha-card>`;
    const btn = this.shadowRoot.querySelector("button");
    const run = () => this._toggle();
    if (hold) holdButton(btn, run, () => this._hint(), 700);
    else {
      // a tap switches it; a long press opens the details (like hold_action: more-info)
      let timer = null, long = false;
      const start = () => { long = false; timer = setTimeout(() => { long = true; this._more(); }, 600); };
      const stop = () => clearTimeout(timer);
      btn.addEventListener("pointerdown", start);
      ["pointerup", "pointerleave", "pointercancel"].forEach((t) => btn.addEventListener(t, stop));
      btn.addEventListener("contextmenu", (e) => e.preventDefault());
      btn.addEventListener("click", () => { if (!long) run(); });
    }
  }

  _more() {
    this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: this._config.entity }, bubbles: true, composed: true }));
  }

  _hint() {
    let sb = this.shadowRoot.querySelector(".sb");
    if (!sb) {   // compact card: no second line until it is needed
      sb = document.createElement("span"); sb.className = "sb";
      this.shadowRoot.querySelector(".tx")?.appendChild(sb);
    }
    sb.textContent = this._config?.compact ? (IT_UI ? "Tieni premuto" : "Hold it")
      : (IT_UI ? "Tieni premuto per confermare" : "Hold to confirm");
    clearTimeout(this._hintT);
    // the hint goes away by itself (not while the button is being held)
    const clear = () => { this.shadowRoot.querySelector("button.holding") ? (this._hintT = setTimeout(clear, 500)) : this._render(); };
    this._hintT = setTimeout(clear, 2500);
  }

  async _toggle() {
    const id = this._config.entity;
    this._busyAt = Date.now(); this._busyLu = this._hass.states[id]?.last_updated;
    this._render();
    setTimeout(() => this._render(), 10500);
    try {
      await this._hass.callService("homeassistant", "toggle", { entity_id: id });
      this._busyAt = 0; this._render();
    } catch (err) {
      this._busyAt = 0; this._render();
    }
  }

  getCardSize() { return 1; }
  getGridOptions() { return { columns: 6, min_columns: 3, rows: 1, min_rows: 1 }; }
  static getStubConfig(hass) {
    return { entity: Object.keys(hass?.states || {}).find((id) => id.startsWith("switch.uscite_")) || "switch.uscite_" };
  }
}
if (!customElements.get("inim-output-card")) {
  customElements.define("inim-output-card", InimOutputCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "inim-output-card",
    name: IT_UI ? "Inim Prime - Uscita" : "Inim Prime - Output",
    description: IT_UI
      ? "Un'uscita della centrale (cancello, luce…), con o senza pressione lunga."
      : "One output of the panel (gate, light…), with or without long press.",
    preview: true,
  });
}

// The alarm screen over any dashboard with an Inim card (outputs, zones, radio…): the cards call
// window.inimAlarmWatch(this, hass); one full-screen popup per page, hidden while no card is on screen.
class InimAlarmPopup extends InimAlarmPanel {
  constructor() {
    super();
    this._card = true;
    this._popup = true;
    this._tab = "allarme";
  }
  connectedCallback() {
    this.style.cssText = "position:fixed;top:0;left:0;width:0;height:0;z-index:9999";
    super.connectedCallback();
  }
  // more-info from the popup: it lives outside HA's tree, so ask HA's root element
  dispatchEvent(ev) {
    if (ev.type === "hass-more-info") return document.querySelector("home-assistant")?.dispatchEvent(ev) ?? false;
    return super.dispatchEvent(ev);
  }
}
// ---------- Lovelace card: one shutter, small (like a mushroom card) ----------
//   type: custom:inim-cover-card
//   entity: cover.tenda_sala
//   name: Sala                 # optional
//   icon_style: filled         # optional: soft (default), filled (solid circle, white icon), white (white circle, coloured icon) or outline
// Tap the name for the details; up/down on the right (when the card is narrow there are no
// buttons and a tap on the icon opens or closes it). The position is the one
// HA estimates (the module gives no feedback): it shows the shutter moving after each command.
class InimCoverCard extends HTMLElement {
  setConfig(config) {
    if (!config?.entity) throw new Error(IT_UI ? "Manca entity (es. cover.tenda_sala)" : "Missing entity (e.g. cover.living_room)");
    this._config = config;
    this._render();
  }

  set hass(hass) {
    const old = this._hass?.states[this._config?.entity];
    this._hass = hass;
    window.inimAlarmWatch?.(this, hass);
    if (hass.states[this._config?.entity] !== old || !this.shadowRoot) this._render();
    InimCoverDialog.update(hass);
    InimThermoDialog.update(hass);
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const id = this._config.entity, st = this._hass.states[id];
    const na = !st || st.state === "unavailable";
    const pos = st?.attributes.current_position;
    const known = typeof pos === "number";
    const dir = st?.state === "opening" ? 1 : st?.state === "closing" ? -1 : 0;
    const name = this._config.name || st?.attributes.friendly_name || id;
    const sub = na ? t("Non disponibile")
      : dir ? `${t(dir > 0 ? "In apertura…" : "In chiusura…")}${known ? ` ${pos}%` : ""}`
      : !known ? (st.state === "closed" ? t("Chiusa") : st.state === "open" ? t("Aperta") : "")
      : pos <= 0 ? t("Chiusa") : pos >= 100 ? t("Aperta") : `${t("Aperta")} ${pos}%`;
    const cls = dir ? "mv" : (known ? pos > 0 : st?.state === "open") ? "open" : "";
    const stop = (st?.attributes.supported_features || 0) & 8;
    this.shadowRoot.innerHTML = `<style>
      :host { display: block; }
      ha-card { height: 100%; position: relative; overflow: hidden; container-type: inline-size; }
      .row { display: flex; align-items: center; gap: 10px; padding: 8px 8px 8px 12px; min-height: 40px; }
      /* narrow (half a column on a phone or tablet): no buttons, the icon opens / closes it */
      @container (max-width: 250px) { .row .btns { display: none; } .row { padding-right: 12px; } }
      .shp { flex: none; width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center; cursor: pointer;
        background: color-mix(in srgb, var(--secondary-text-color) 15%, transparent); color: var(--secondary-text-color); }
      .shp ha-icon { --mdc-icon-size: 22px; }
      .shp.open { color: var(--state-cover-open-color, #ff9800); background: color-mix(in srgb, var(--state-cover-open-color, #ff9800) 20%, transparent); }
      .shp.mv { color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 20%, transparent); }
      .shp.mv ha-icon { animation: mv 1s ease-in-out infinite; }
      @keyframes mv { 50% { opacity: .45; } }
      /* icon_style: filled = solid circle with a white icon, outline = ring only */
      .is-filled .shp { background: color-mix(in srgb, var(--secondary-text-color) 55%, transparent); color: #fff; }
      .is-filled .shp.open { background: var(--state-cover-open-color, #ff9800); color: #fff; }
      .is-filled .shp.mv { background: var(--primary-color); color: #fff; }
      .is-outline .shp { background: transparent; box-shadow: inset 0 0 0 2px currentColor; }
      .is-white .shp { background: #fff; color: #8a8f98; box-shadow: 0 1px 3px rgba(0,0,0,.25); }
      /* while pressed (narrow card: the icon opens / closes): blue in every style */
      .shp:active { background: var(--primary-color) !important; color: #fff !important; box-shadow: none !important; }
      .is-white .shp.open { background: #fff; color: var(--state-cover-open-color, #ff9800); }
      .is-white .shp.mv { background: #fff; color: var(--primary-color); }
      .tx { flex: 1 1 0; min-width: 0; display: flex; flex-direction: column; cursor: pointer; }
      .nm { font-size: 14px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
      .sb { font-size: 12px; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
      .mv ~ .tx .sb { color: var(--primary-color); }
      .btns { flex: none; display: flex; border-radius: 999px; overflow: hidden; background: color-mix(in srgb, var(--primary-text-color) 7%, transparent); }
      .btns[inert] { opacity: .4; }
      .btns button { all: unset; width: 38px; height: 36px; display: grid; place-items: center; cursor: pointer; -webkit-tap-highlight-color: transparent; }
      .btns button + button { border-left: 1px solid var(--divider-color); }
      .btns button ha-icon { --mdc-icon-size: 22px; }
      .btns button.on { color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 18%, transparent); }
      .btns button:active { background: color-mix(in srgb, var(--primary-color) 30%, transparent); }
      /* thin bar at the bottom: how open it is */
      .bar { position: absolute; left: 0; bottom: 0; height: 3px; width: ${known ? pos : 0}%; background: var(--state-cover-open-color, #ff9800); opacity: .7; }
      .row.mv + .bar { background: var(--primary-color); }
    </style>
    <ha-card class="${["filled", "outline", "white"].includes(this._config.icon_style) ? `is-${this._config.icon_style}` : ""}">
      <div class="row ${dir ? "mv" : ""}">
        <span class="shp ${cls}" data-icon><ha-icon icon="${coverIcon(pos, dir)}"></ha-icon></span>
        <div class="tx" data-more><span class="nm">${esc(name)}</span>${sub ? `<span class="sb">${sub}</span>` : ""}</div>
        <div class="btns" ${na ? "inert" : ""}>
          <button class="${dir > 0 ? "on" : ""}" data-svc="open_cover" title="${t("Su")}"><ha-icon icon="mdi:chevron-up"></ha-icon></button>
          ${stop ? `<button data-svc="stop_cover" title="${t("Stop")}"><ha-icon icon="mdi:stop"></ha-icon></button>` : ""}
          <button class="${dir < 0 ? "on" : ""}" data-svc="close_cover" title="${t("Giù")}"><ha-icon icon="mdi:chevron-down"></ha-icon></button>
        </div>
      </div>
      ${known ? `<div class="bar"></div>` : ""}
    </ha-card>`;
    const more = () => InimCoverDialog.open(this._hass, id);
    this.shadowRoot.querySelectorAll("[data-more]").forEach((el) => el.addEventListener("click", more));
    // the icon: details when the buttons are there; when narrow (no buttons) it opens a closed
    // shutter and closes an open one (a moving one goes the other way)
    this.shadowRoot.querySelector("[data-icon]")?.addEventListener("click", () => {
      const btns = this.shadowRoot.querySelector(".btns");
      if (na || (btns && getComputedStyle(btns).display !== "none")) { more(); return; }
      const opening = dir ? dir < 0 : !(known ? pos > 0 : st?.state === "open");
      this._hass.callService("cover", opening ? "open_cover" : "close_cover", { entity_id: id });
    });
    this.shadowRoot.querySelectorAll("[data-svc]").forEach((el) => el.addEventListener("click", (e) => {
      e.stopPropagation();
      this._hass.callService("cover", el.dataset.svc, { entity_id: id });
    }));
  }

  getCardSize() { return 1; }
  getGridOptions() { return { columns: 6, rows: 1, min_columns: 4 }; }
  static getStubConfig(hass) {
    return { entity: Object.keys(hass?.states || {}).find((id) => id.startsWith("cover.")) || "cover." };
  }
}
if (!customElements.get("inim-cover-card")) {
  customElements.define("inim-cover-card", InimCoverCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "inim-cover-card",
    name: IT_UI ? "Inim Prime - Tapparella" : "Inim Prime - Shutter",
    description: IT_UI
      ? "Una tapparella, piccola: posizione stimata e su/giù."
      : "One shutter, small: estimated position and up/down.",
    preview: true,
  });
}

if (!customElements.get("inim-alarm-popup")) customElements.define("inim-alarm-popup", InimAlarmPopup);
const inimWatched = new Set();
let inimPopup = null;
window.inimAlarmWatch = (card, hass) => {
  inimWatched.add(card);
  [...inimWatched].forEach((c) => { if (!c.isConnected) inimWatched.delete(c); });
  if (!inimPopup) inimPopup = document.createElement("inim-alarm-popup");
  if (!inimPopup.isConnected) document.body.appendChild(inimPopup);
  if (hass && inimPopup._hass !== hass) inimPopup.hass = hass;
  clearTimeout(inimPopup._gone);
  // the dashboard was left: no Inim card on screen any more
  inimPopup._gone = setTimeout(() => {
    [...inimWatched].forEach((c) => { if (!c.isConnected) inimWatched.delete(c); });
    if (!inimWatched.size) inimPopup.remove();
  }, 5000);
};
