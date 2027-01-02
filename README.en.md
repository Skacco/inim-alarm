🇮🇹 [Italiano](README.md) · 🇬🇧 **English**

> Home Assistant integration for Inim Prime and SmartLiving panels, maintained by [Skacco](https://github.com/Skacco).

⭐ If you find this integration useful, star the repository: it helps others find it.

> [!TIP]
> **Alarm panel in the sidebar.** After installing, you'll find **Alarm** in the Home Assistant sidebar: alarm status and commands, areas, zones, favourite outputs, thermostats, radio, terminals and event log on a single page, made for wall tablets too. Nothing to configure. → [Alarm panel](https://github.com/Skacco/inim-alarm/blob/main/README.en.md#alarm-panel-sidebar)
>
> Prefer Home Assistant cards? There's also the **automatic dashboard** (`strategy: custom:inim-alarm`), which can be added to the sidebar in the Options.
>
> **Cards for your own dashboards**, registered by the integration: `custom:inim-zone-gauge` (a terminal's resistance, like Prime/STUDIO's "Tempo reale") and `custom:inim-radio-card` (signal and battery of a wireless detector). → [Terminals](https://github.com/Skacco/inim-alarm#terminali-resistenza-in-tempo-reale) · [Wireless](https://github.com/Skacco/inim-alarm#radio-solo-prime-native) (Italian README)

# Introduction
This custom integration lets Home Assistant communicate with **Inim Prime** and **Inim SmartLiving** alarm panels.

## Inim Prime — integration modes
With Prime panels you use **one of the two** integration modes. You choose during the integration setup.

### Native — local protocol (TCP)
Talks **directly to the panel** on the local protocol port (TCP, default **6004**), with AES encryption. It is the **fast, fully local** channel: it does not go through the cloud or the Web API.
It exposes:
- **zones** (open/closed state, alarm memory, bypass)
- **partitions** (state, arm/disarm, alarm memory)
- **outputs** (switches)
- **timers**
- **thermostats** (temperature sensors)
- **roller shutters** (driven through the panel's command outputs)
- **scenarios** (one button per scenario + "Active scenario" sensor)
- **system faults** and supply voltage
- the panel's **event log** (type, where and who, as in PrimeLAN; commands from Home Assistant show up as user "Home Assistant")

It only needs the local protocol port to be reachable and its password. It does **not** need the PrimeLAN board.

### PrimeLAN — official Inim Web API
Uses the **official Inim Web API** exposed by the **PrimeLAN** network board. It covers zones, partitions, outputs, scenarios, faults and the event log, plus:
- **GSM status** (operator, signal strength, credit)
- **realtime push** (webhook, optional)

It requires the **PrimeLAN network board** installed in the panel.

### Which one to choose
**Native** is the recommended one: local, fast and complete (zones, partitions, outputs, shutters, thermostats, timers, scenarios, faults and the log). Choose **PrimeLAN** if you cannot use the local protocol, or if you need realtime push or dimming of dimmable outputs.

The two modes are no longer used together: if you had Native + PrimeLAN, from 1.6.0 Native is kept (see the release notes).

## Inim SmartLiving
**Inim SmartLiving** panels with a **SmartLAN/SI** or **SmartLAN/G** board, locally (TCP port **5004**): zones, partitions with arm and disarm, zone bypass, outputs, scenarios with the active one and the event log. Pick **SmartLiving** at the start of the setup. The SmartLAN protocol is **not encrypted**: do not expose its port on the Internet (setup and options have "🌐 Check SmartLAN port").

## Firmware compatibility (Prime)
Tested with panels on both **firmware 4.x** and **firmware 5.x**.

The project is **community developed**, **not affiliated with INIM Electronics**, and is meant to **complement — not replace** the official Inim software.

# Disclaimer
This integration is provided **as is** and interacts with a **security/alarm system**.
Use it **at your own risk** and **do not rely on it as the only way to control or monitor** your panel.
The author **accepts no responsibility** for:
- Malfunctions or unexpected behaviour
- Missed or delayed events
- Wrong panel states
- Any damage, loss or security issue arising from the use of the integration
- Unauthorized access

Always verify critical operations directly on the Inim Prime panel or through the official Inim software.

# Security notes
- PrimeLAN's HTTPS implementation uses a dated TLS.
- It is strongly recommended to use this integration **only on a trusted LAN**.
- Never expose the panel directly to the Internet.
- **Do not forward the Native port (default 6004) from the router to the Internet.** Whoever reaches it can send commands to the panel knowing only the connection password, which is the same on every panel out of the box; even without knowing it they can make the panel drop its network connections. The Inim Home app does not need that forwarding. An optional check is available in the connection form (see [Initial setup](#initial-setup)).

> **Before installing**, if you haven't already, set up the panel with Prime/STUDIO: see **[Inim Prime panel setup](#inim-prime-panel-setup)** at the bottom of this page.

# Installation in Home Assistant
This is the recommended way because it handles updates. The integrations store is now built into Home Assistant (Marketplace), so there is nothing else to install.

[![Open this repository in the Marketplace of your Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Skacco&repository=inim-alarm&category=integration)

Or open the **Marketplace**, search for `Inim` (you'll find **Inim Alarm (Prime & SmartLiving)**), open it and press `DOWNLOAD`. On the **first install no restart is needed**: you can add the integration right away (see below). A restart is only required for later **updates**.

## Upgrading from 1.6 or earlier (inim_prime)
This only concerns those who already have the integration installed under the old `inim_prime` domain; a fresh 2.0 install needs nothing special. From 2.0 the integration is called **Inim Alarm** and its domain is `inim_alarm` (previously `inim_prime`). The Marketplace does not update an integration that changes domain: it shows «changed its domain… uninstall it and install it again». There are two ways.

### Simple way: start from scratch
You reconfigure the panel by hand: you lose options, floor plans, favourites and device-based automations (entity-based automations and dashboards stay, if you delete the old integration **before** adding the new one).

1. In `Settings` → `Devices & services` delete the old integration. If it asks «Delete and uninstall?», that is fine here.
2. In the Marketplace open **Inim Alarm**, menu ⋮ → **Uninstall**, then **Install** 2.0 and restart Home Assistant.
3. `Add integration`, search for `Inim Alarm` and reconfigure the panel.

### To keep your configuration: from the terminal
Keeps options, floor plans, favourites and entities (same entity_ids: history, dashboards and automations stay). **Do not use** *Uninstall* or *Delete and uninstall* while the panels are configured: they would delete panels, entities and configuration.

1. From the **terminal** (Terminal & SSH app) install 2.0 next to the old one:
   ```
   wget -O /tmp/inim_alarm.zip https://github.com/Skacco/inim-alarm/releases/download/2.0.1/inim_alarm.zip && mkdir -p /config/custom_components/inim_alarm && unzip -o /tmp/inim_alarm.zip -d /config/custom_components/inim_alarm
   ```
2. In `Settings` → `Devices & services` open the old integration, menu ⋮ of the panel → **Disable** (do not delete it), then restart Home Assistant. If it stays enabled, step 3 fails with «Invalid handler specified».
3. `Add integration`, search for `Inim Alarm` and choose **Move the panels from the previous version**. Configuration, options, devices, entities, floor plans, favourites and the sidebar dashboard are moved.
4. The old integration now has no panels. In the Marketplace open **Inim Alarm**, menu ⋮ → **Uninstall** (deletes the `custom_components/inim_prime` folder), then **Install** 2.0 and restart: from now on updates come from the Marketplace.

To change by hand:
- automations and scripts calling the `inim_prime.*` services: they become `inim_alarm.*`;
- the `inim_prime_alarm_command_result` event: it becomes `inim_alarm_alarm_command_result`;
- hand-made dashboards with `strategy: custom:inim-prime`: it becomes `custom:inim-alarm`;
- saved links: the panel `/inim-prime-pannello` becomes `/inim-alarm`, the dashboard `/inim-prime` becomes `/inim-alarm-plancia`.

# Integration setup in Home Assistant
[![Add the integration to your Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=inim_alarm)

Or go to `Settings` → `Devices & services` → `Add integration`, search for `Inim`.

### Choosing the integration mode
At the start you choose which integration mode to use: **Native only** or **PrimeLAN only**.

### Initial setup
- **Serial number** — paste it (the one copied from Prime/STUDIO). It is not verified by the integration and **cannot be changed later**: it identifies the installation and determines where data is stored. If you don't have it, an alternative is the network MAC.
- **Host** — the panel's IP or hostname (reserve a static IP or a DNS record if you use DHCP).
- **Native** section (if enabled): port (default 6004), protocol password, optional custom PIN.
  - **Check whether the Native port can be reached from the Internet** (optional, off by default): when the form is submitted it asks an external service to try the port on your public address. If the port is reachable, or if the service does not answer, the form stops with a notice; if it is closed the form goes on. The **Check service** field says which one to use (default `https://ifconfig.co`, an "echoip" server). After setup the check is run from **Configure → 🌐 Check Native port**, whenever you like: it shows the result and changes nothing.
  - If the panel does not accept the password, the form says so: "The panel did not accept the Native connection password".
- **PrimeLAN** section (if enabled): `Use HTTPS` (recommended) and the `API Key` generated in Prime/STUDIO.

The first setup asks for **the connection only**. Scan intervals, alarm panel, roller shutters and the other parameters start with default values and can be adjusted at any time from the **Options** (see below) — where scenario/partition names and shutter modules are already loaded.
The first setup can take a while: that is normal, the Inim Prime panel is not very fast 😅.

### End of setup
At the end you will see the devices created by the integration, which you can rename and assign to an Area. Press `Finish`.

# Reconfiguration
To change host, HTTPS, API key, port/password/PIN or to change the integration mode: open the integration, click the three dots on the device (default name `Inim (serial_number)`) and press `Reconfigure`.

## Changing the Native connection password
Moving from the default password to your own is recommended, but do it in this order:

1. **Disable the integration before touching the password**: open the integration → ⋮ menu → **Disable**. This is mandatory. A connection attempt with the wrong password can make the panel restart its network card, which closes **all** network connections for about ten seconds; with the integration running this happens right while you are saving the new password.
2. Change the password on the panel with Prime/STUDIO (1 to 16 characters). Avoid special characters.
3. Enable the integration again. It makes a single attempt with the old password, stops and shows the "The panel refuses the connection password" notice in **Repairs**: it does not keep retrying.
4. Open **Reconfigure**, type the new password in the Native section and submit. The integration starts again and the notice goes away.

## After changes on the panel
When you change the panel configuration (add/rename **zones, outputs, partitions, scenarios, roller shutters**, etc.) the new entities do **not** appear on their own: after you `Upload` from Prime/STUDIO, in HA open the integration → ⋮ menu → **Reload** (or restart Home Assistant). On reload the integration re-reads the panel and creates/updates the entities.

# Options
Click the gear icon next to the panel. You can configure:

## Panel log events fetch limit
Maximum number of events downloaded when new logs are detected. The default value is recommended; the integration automatically downloads more if needed. It is not real time (fetching is asynchronous).

## Scan intervals
How often Home Assistant polls the panel (lower values = more traffic). The screen only shows the fields of the configured modes:

| Field | Native only | PrimeLAN only |
|---|---|---|
| Zones, partitions, outputs | ✅ | ✅ |
| Scenarios, faults, events | ✅ | ✅ |
| GSM | — | ✅ |

Values are in milliseconds; scenarios, faults, events and GSM have a 1000 ms minimum.

⚠️ The **Native** mode supports much lower intervals than PrimeLAN for zones, partitions and outputs (local polling).

## Alarm panel
The integration creates an `alarm_control_panel` entity to arm/disarm the system. A command can be executed in **two ways**, which differ in one important thing: what happens with **open zones/windows**.

- **Scenario**: activates a panel **scenario**. The scenario applies the **panel's checks**, so with an open zone that is not auto-bypassable it **refuses to arm and warns you**. It is the equivalent of sdomotica's behaviour.
- **Partitions** (through Native): acts **directly on the partitions**, **forcing the arming** (it bypasses the scenario check). Auto-bypassable zones are bypassed; non auto-bypassable ones are still reported/blocked by the panel. It is **almost instant** (all local). It lets you **mix modes** (some partitions in Total, others in Instant in the same command), which many scenarios don't do.

### How to configure it
The options open with a **menu**: *General parameters*, *Scan intervals*, *Alarm panel*, — **only if the panel has shutter modules** — *Roller shutters*, and **💾 Save and exit**. Each section edits an in-memory copy and goes back to the menu; **nothing is written until you press “💾 Save and exit”**. The **X** at the top closes without saving. So there is one single save and one single cancel: going back never saves anything halfway.

In *Alarm panel* (with scenarios available: Native or PrimeLAN) there is **one single screen with one group per command**, with the same names as Home Assistant and in the same order (*Home* / *Away* / *Night* / *Vacation* / *Disarmed*). Each group has:
- a **dropdown**: the **panel scenarios by name**, or **Custom partitions…** (only if the Native mode is also enabled); empty (the X) = command not offered in the panel;
- right below, a **collapsed section** “↳ Vacation: custom partitions and outputs” with **one row per partition** (*Disarmed* / Total / Partial / Instant) plus **Output activation**. It applies **only** if you picked *Custom partitions…* in the dropdown; otherwise it is ignored.

You immediately see what is set for all commands and do everything on one screen. Press **“Next”** to go back to the menu, where you save with **💾 Save and exit**. A partition has **one single mode** per command (a double state is impossible). Note: Home Assistant does not allow naming a form button “Save”, which is why the forms use “Next”.

Typical example:
- **Away** → scenario *Day armed* (keep the open-windows warning for daily use)
- **Night** → scenario *Night armed*
- **Vacation** → *Custom partitions…*, then in the section below, the mode for each partition (e.g. perimeter *Total*, indoor motion *Instant*, the others *Disarmed*) — it forces arming with a mix scenarios can't replicate
- **Disarmed** → *➜ All partitions disarmed* (recommended: it is the fastest command) or the scenario *Off*

> PrimeLAN only → the dropdowns contain scenarios only (custom partitions need Native).

Partitions not listed stay disarmed. The **state** shown in HA: a partition in alarm → *triggered*; otherwise, if a partitions command matches the current state exactly it shows that, otherwise the active scenario applies, otherwise *disarmed*/*custom bypass*.

**Output activation.** A partitions command can also activate **one or more outputs** (e.g. "Close house" to close the shutters); the panel releases monostable outputs by itself. For scenario commands the scenario itself takes care of it, so the outputs field only applies when the command uses partitions.

**Auto-bypassable zones.** A scenario is not activated if an auto-bypassable zone is open. If you use auto-bypassable zones, configure that command with *Custom partitions…* (requires the Native mode): with PrimeLAN alone there is no alternative.

### Which panel is created
- **Native only** → for each command you choose a scenario or the partitions.
- **PrimeLAN only** → scenarios only (without a disarm scenario the panel is not created).

### Alarm panel with PIN (optional, for a wall tablet)
If you keep an always-on tablet in a free-access room, you can add a **second PIN-protected panel**, leaving the original one without a PIN for phone use.

Enable it in Options → *General parameters* → **Extra alarm panel with PIN** + the **PIN** field. The integration creates a second `alarm_control_panel.…_pin` entity that:
- reflects the **same state** and uses the **same commands** as the normal panel;
- asks for the **PIN only to disarm** (arming stays free); a wrong PIN does nothing.

On the **tablet** put the Alarm Panel card pointed at the **PIN** entity; on the **phone** use the original one. The PIN is a local card lock, not the panel's own code.

## Roller shutters
The Smart shutter module runs the whole travel from a single pulse and has **no stop**: the motor relays are not driven directly (the module takes the relay back and the down travel doesn't work). It is driven through the panel's **outputs** instead. During the travel you can send another command and the shutter immediately takes the new one (e.g. from "open" to "close" without waiting for the end).

**Prerequisite on the panel (INIM/SmartLiving).** Before configuring the integration you must create, on the panel, some **outputs on virtual terminals** — one for each position you want to command — and assign each one the matching **shutter adjustment command**. You need **5 outputs per shutter**, one per command:

- **Open** (fully open)
- **Closed** (fully closed)
- **1/4** (25%)
- **1/2** (50%)
- **3/4** (75%)

It helps to give these outputs recognisable names (e.g. "Open living room blind", "Close living room blind", "Living room blind 1/2", …).

**Configuration in the integration.** Options → **Roller shutters** (the entry appears only if the panel has shutter modules). Each shutter's name is taken automatically from its Mod.dom module (it is the section title, not editable here). For each one choose the command output for every position: **Open** and **Closed** are required, **1/4 · 1/2 · 3/4** are optional and, if set, enable the position slider. The dropdown lists command outputs only: the raw motor terminals (`Mod.dom XX T03/T04`), used only to detect the shutters, cannot be selected. A shutter without the Open/Closed commands is not created.

**Movement.** The module doesn't report its position: after each command Home Assistant simulates the travel (17 s up, 16.5 s down, proportional for 1/4 · 1/2 · 3/4), so the shutter shows *Opening / Closing* and its position moves until it gets there. After a restart the position is unknown until the first command.

## Sidebar
Two switches in *General parameters*: **Show the Alarm panel in the sidebar** (on by default) and **Also show the automatic dashboard in the sidebar** (off by default; the dashboard made of Home Assistant cards, `strategy: custom:inim-alarm`, shown as *Alarm (dashboard)*). **Name in the sidebar** sets the panel entry's name (empty: *Alarm*).

With two or more panels on the same Home Assistant there is one page, with a menu at the top to switch between them (it reopens on the last one chosen). For one entry per panel, turn on **Separate sidebar page for this panel** in that panel's options: it gets an entry of its own, named by **Name in the sidebar** (empty: the panel's name). The switch shows only with more than one panel.

## Hide unused areas
Hides the areas never named on the panel (with the default name like `AREA 013`) and their entities.

## Realtime push (optional, requires PrimeLAN)
It relies on the panel's **outbound HTTP API** ("Gestione Api Http in uscita"), part of the **PrimeLAN** Web API, so it is only available with PrimeLAN mode enabled. When on, the panel sends **events** to Home Assistant via a **local webhook**, so zones, partitions, outputs and faults update **instantly** without waiting for the poll (handy especially if you raise the scan intervals to ease the panel's load). The poll stays on as a reconciliation backstop.

How to enable it:
1. Options → *General parameters* → **Realtime push (local webhook)** → save. The webhook **local URL** appears **at the top** of General parameters (use HA's **local IP**: the panel is on the LAN).
2. In Prime/STUDIO → **PrimeLAN settings → Web API → outbound HTTP API**, create the entries, method **GET**, no authentication, pointing at the webhook URL plus parameters. The panel sends the address **exactly as you write it**: there are no variables and no wildcard, so you need **one entry per object and per event** (for a zone: one entry for «opened» and one for «closed»), with the object's number written by hand.

| Event | Parameters | What the integration does |
|---|---|---|
| Zone opened | `?ev=zone_open&id=<zone>` | zone open right away, then re-read |
| Zone closed | `?ev=zone_close&id=<zone>` | zone closed right away, then re-read |
| Output on | `?ev=output&id=<output>&state=1` | output on right away, then re-read |
| Output off | `?ev=output&id=<output>&state=0` | output off right away, then re-read |
| Area disarmed | `?ev=disarm&area=<area>` | area disarmed right away, then re-read |
| Alarm | `?ev=alarm&area=<area>` | area in alarm right away, then re-read |
| Area armed | `?ev=arm&area=<area>` | re-read only (the address does not tell the mode) |
| Tamper / fault / restore | `?ev=tamper` / `?ev=fault` / `?ev=fault_restore` | re-read of the faults only |

**Where to read the numbers**, in the entities' attributes:
- `<zone>` → `zone_id`, on the zone's open/closed sensor;
- `<output>` → `output_id`, on the output switch;
- `<area>` → `partition_id`, on the area's «State» sensor.

**«Right away»** means the state is taken from the address, without waiting for the panel: an output that stays on for less than a polling cycle is seen too (a pulse needs both entries, on and off). The **re-read** that follows brings back the panel's real state and corrects a badly written entry. If the number is missing or matches no object, the state is left alone and only the re-read runs.

By default the webhook accepts **LAN** requests only (the panel calls it on the local IP). If HA is behind a **reverse proxy** and sees even local requests as «remote» (webhook rejected), enable **«Accept non-local requests»** in General parameters. The **secret id** in the URL is the key: keep it private.

> **Experimental**: which events your panel lets you attach to an entry should be verified in the field.

# Available devices
The integration groups the entities into a few devices.

## Inim Prime panel
Represents the panel.
- **Sensors:** Bypassed zones, Zones alarm memory, Partitions alarm memory, Active scenario.
- **Diagnostics:** Supply voltage, the **fault** sensors (Low battery, Mains fault, Phone line missing, Radio jamming, Tamper, GSM fault, Internet fault, etc.) and the **connection** sensors per integration mode (**Native connection** or **PrimeLAN connection**, `connectivity`): on when the mode's last poll succeeded, with the `ultimo_ok` attribute. Next to them, the **Native/PrimeLAN connection last update** sensors (`timestamp`) expose the same time as a separate entity (handy in cards/graphs) and stay "frozen" on the last good moment when the link drops.
- **Event log** (event entity): tracks the panel logs. It is not real time (see the section on the log card).
- **Buttons:** Clear zone bypasses, Reset partition memories, and the **scenario** buttons.
- **Alarm** (`alarm_control_panel`): scenario-driven arming/disarming (if configured in the options).

## Zones
A single device holding all the zones. For each zone:
- **Binary sensor** (the zone's name) — open/closed state. Setting its type with `Show as` (Door, Window, Motion…) is recommended. The `zone_id` attribute is the zone's number.
- A **double-zone** terminal shows up as two zones, each with its own name and bypass (firmware 4 and 5).
- **State** — one of `standby` / `alarm` / `tamper` / `short_circuit` / `unknown` (shown as Standby, Alarm, Tamper, Short circuit, Unknown).
- **Bypass** (switch) — shows and changes the bypass state.
- **Alarm memory** (diagnostic).

## Partitions
A single device with all the partitions. For each one:
- **Arming state** (select) — `disarmed` / `arm_instant` / `arm_stay` / `arm_away` (shown as Disarmed, Instant, Partial, Total).
- **State** — `ok` / `alarm` / `tamper` (shown as Normal, Alarm, Tamper). The `partition_id` attribute is the partition's number.
- **Reset memory** (button).
- **Alarm memory** (diagnostic).

## Outputs
A single device with all the panel outputs, as switches (`switch`). **Dimmable** outputs become lights (`light`) with brightness **only in PrimeLAN mode**; in Native they are on/off. The `output_id` attribute is the output's number.

## Roller shutters
A single device with the configured shutters (covers with Open/Close and optional position).

## Thermostats
A single device with the thermostats' temperature sensors (Native mode only, if present on the panel).

## Timers
A single device with the panel timers: an "active" binary sensor and an "enabled" switch for each. Created **only if the panel has timers** (like Thermostats, Roller shutters and Outputs).

## GSM
Operator, Signal strength, Credit, Supply voltage.

## Alarm panel (sidebar)
The **Alarm** entry in the sidebar is a single page made for the alarm. It follows the Home Assistant theme and works on desktop, phone and wall tablets. It reads the integration's entities by itself (renamed entities included) and can be hidden or renamed in Options → *General parameters*.

Tabs sit at the top, like Home Assistant dashboards (icons only on a phone, with the tab title below). The page always opens on the **Dashboard**; the ⚙️ at the top right opens **Settings**.

<img width="900" alt="Alarm panel" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-allarme-en.png" />
<img width="300" alt="Alarm panel on a phone" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-mobile-en.png" />

- **Dashboard**: large status with since when and who armed/disarmed (the Home Assistant user, or the keypad/remote from the panel log), panel model and firmware, voltage, active scenario and, with PrimeLAN, GSM operator and signal; Away / Home / Night / Vacation buttons, **held** to confirm (a keypad when the alarm panel has a PIN); areas, open zones, memories, bypassed zones and faults two per row; the **House 3D** of the chosen floor with the other floors small beside it and the favourite cameras; favourite outputs, shutters, thermostats and cameras (*Reorder* sets their order); event log with an *All / Alarms* filter (tap the title for the whole log, read as you scroll; **From** and **To** limit it to a period; the panel keeps the last 4000 events on Prime, 250 to 1000 on SmartLiving depending on the model) and the **last 7 days** under it. Areas, House and log can be folded, remembered per user.
- **Alarm going off**: the panel turns red full screen with the zone, the **live camera** of that zone (plus the snapshot taken at the alarm) and a big *Disarm*. The same screen shows up over any dashboard holding an Inim card.
- **Zones**: all zones with *Open / Bypassed / Memories / Recent* filters, how long since the last change, *Bypass / Unbypass* with a confirmation that the command was sent.
- **Floor plan**: one image per floor, drag zones and cameras onto it, live colours. Four layouts: one floor, one large and the others small, side by side, and **3D** (stacked floors: tap one to enlarge it, pinch or scroll to zoom).
- **House 3D**: the fifth floor plan layout, the house in 3D, turned and zoomed with a finger or the mouse (two fingers, right button, shift or space to move it). Rooms turn red when a zone is open; detectors sit on the walls with their beam (motion, curtain or outdoor), stopped by walls, windows and closed doors. The pencil edits it floor by floor: sensors (dragged on the 3D, beam type, floor); walls, glass walls, columns, windows (normal, tall without shutters, small and high), French windows, doors, armoured door, garage door, openings, stairs up or down, terraces with railing or low wall, pergolas, fences (green mesh, mesh on wooden posts, iron, wooden rail, low wall with railing) with gates and driveway gates, new walls and rooms, *Undo*, a 3D preview and a colour legend; look (facade, shutters, doors, stairs, pergola colours, floor of each room); red rooms. Start from the picture (*Turn into a project*), import an **ArchiFacile** or **Sweet Home 3D** project (no picture needed either: on the Plan tab, *Import project* makes a floor for each level) or start from a blank sheet (*Draw from scratch*).
- **Outputs**: all outputs and shutters; the ⭐ picks the ones shown on the Dashboard, the **hand** the ones switched by **holding** them (gates, doors). Shutters show their estimated position and "Closing… 60%" while moving.
- **Cameras**: which cameras to use and, per zone, which one to show when it raises an alarm (*Automatic*: the nearest on the floor plan).
- **Thermostats** (24 h chart), **Radio** (signal and battery), **Terminals** (resistances and the terminals not at rest).
- **Settings (⚙️)**: alarm sound on this device; **Notifications** (admins only): each phone with the Home Assistant app chooses what it gets (alarm going off as a critical notification with the zone and the camera snapshot, armed, tampering (critical too), disarmed with who did it, faults), tapping one opens the Dashboard; **Visible tabs** per person (admins only).

Only Home Assistant admins can change favourites, long press, cameras, notifications and floor plans. On a wall tablet, the panel goes back to the Dashboard after 2 minutes without touches.

<img width="900" alt="Alarm going off" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-scattato.png" />
<img width="900" alt="3D floor plan" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-piantina-3d.png" />
<img width="900" alt="House 3D" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-casa-3d.png" />
<img width="900" alt="Editing the House 3D: fence, preview and legend" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-casa-editor.png" />
<img width="900" alt="Cameras tab" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-telecamere.png" />
<img width="900" alt="Full Dashboard with favourite cameras" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/pannello-dashboard-intera.png" />

### Cards for your dashboards
The integration registers these cards (no resource to add):

```yaml
type: custom:inim-alarm-card
pin: true          # the alarm panel with PIN (false: the one without)
compact: true      # small, like a mushroom card (optional)
details: false     # no model, firmware, voltage, GSM line (optional)
blink: false       # no red blinking while armed (optional)
icon_style: filled # compact: soft, filled, white or outline (optional)
```

```yaml
type: custom:inim-output-card
entity: switch.uscite_garage
name: GARAGE                          # optional
icon: mdi:garage                      # optional
compact: true                         # small, like a mushroom card (optional)
icon_style: filled                    # compact: soft (tinted circle, default), filled (solid circle, white icon), white (white circle, coloured icon) or outline (ring only)
color: orange                         # icon colour when on (optional)
hold: true                            # hold to switch it (optional, default: as in the Outputs tab)
blink: binary_sensor.zone_basculante  # blinks red while this sensor is open (optional)
badge: switch.uscite_carraio_timer    # timer badge while this entity is on (optional)
```

```yaml
type: custom:inim-cover-card
entity: cover.tenda_sala
name: Living room                     # optional
icon_style: filled                    # as above (optional)
```

```yaml
type: custom:inim-house-card          # the House 3D
floor: Ground floor                   # only this floor, by name or number (optional: without it, the other floors small beside it)
height: 420                           # height in px (optional)
```

The shutter card shows the estimated position and the movement ("Closing… 60%", with a bar at the bottom) and has up/down arrows; when narrow (half a column) the arrows go away and a tap on the icon opens or closes it. Tapping the name opens the details.

The alarm card (and the panel) blinks red while armed; when disarmed the compact one has a single button opening a popup with the modes (and the keypad when a PIN is needed). Outputs switched with a tap open their details with a long press.

<img width="600" alt="Compact cards" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/card-compatte.png" />
<img width="700" alt="Icon styles: soft, filled, outline" src="https://raw.githubusercontent.com/Skacco/inim-alarm/main/docs/card-stili.png" />

# Actions
## Connection drops (`inim_alarm.connection_drops`)
Lists the connection drops recorded in Home Assistant's history, newest first. Run it from **Developer tools → Actions**. One optional field: **Days** (1-365), how far back to look. Empty: 1 day.

```yaml
action: inim_alarm.connection_drops
data:
  days: 2
```

The answer has `dal`, `al`, `totale`, `periodiche` and `altre` and the `cadute` list, each with `inizio`, `periodica` and the duration of each connection that dropped (`native_secondi`, `primelan_secondi`). When the panel restarts its network Native and PrimeLAN drop together: that counts as one drop. When only one of the two dropped, the totals say so in brackets (for example `2 (solo Native 1)`). The history covers what Home Assistant's recorder keeps (10 days by default).

# Recommended configuration
## Rename the devices
Rename zones and partitions with meaningful names (they work by id, so renaming them is safe).
## Disable unused devices
You can disable the entities of zones/partitions you don't use.
## Pick the right type for the zone binary sensors
For each zone open the binary sensor, gear icon, and under `Show as` choose Door, Window, Motion, etc.

## Event log card (no custom cards)
The built-in **Markdown** card can show the log as a table by reading the `events` attribute of the event entity. Create a Markdown card and paste:
```yaml
type: markdown
title: Panel log
entity_id:
  - event.inim_alarm_panel_log_events
content: >
  | Time | Event | Who | How |

  |---|---|---|---|

  {% for e in state_attr('event.inim_alarm_panel_log_events', 'events') or [] -%}

  | {{ as_timestamp(e.timestamp) | timestamp_custom('%d/%m %H:%M:%S') }} | {{ e.type }} | {{ e.location or '' }} | {{ e.agent or '' }} |

  {% endfor %}
```
Replace `event.inim_alarm_panel_log_events` with the id of your panel's event entity. The `events` attribute holds the latest events, each with `timestamp`, `type`, `location` and `agent`; adapt columns and date format as you like. For full width use a **Panel** type view.

### Log in a scrolling box (card-mod)
The log can get long and stretch the view. To wrap it in a **fixed-height box with internal scrolling** (fixed title, scrolling table) use [card-mod](https://github.com/thomasloven/lovelace-card-mod) (installable from HACS). Same Markdown card as above, with `grid_options` and `card_mod` added:
```yaml
type: markdown
title: Panel log
entity_id:
  - event.inim_alarm_panel_log_events
content: >
  | Time | Event | Who | How |

  |---|---|---|---|

  {% for e in state_attr('event.inim_alarm_panel_log_events', 'events') or [] -%}

  | {{ as_timestamp(e.timestamp) | timestamp_custom('%d/%m %H:%M:%S') }} | {{ e.type }} | {{ e.location or '' }} | {{ e.agent or '' }} |

  {% endfor %}
grid_options:
  columns: full
  rows: 8
card_mod:
  style: |
    ha-card {
      height: 100%;
      display: flex;
      flex-direction: column;
    }
    ha-card .card-content {
      overflow-y: auto;
    }
```
`rows` sets the box height (in a sections view, 1 row ≈ 56px: 8 rows ≈ a medium card); `overflow-y: auto` on the content scrolls the table without moving the rest. Increase or decrease `rows` to change the height.

# Inim Prime panel setup
## Requirements
- The **PrimeLAN** mode needs an Inim Prime panel with the **PrimeLAN network board**: without that board PrimeLAN cannot be used (you can buy and install it yourself or through an installer). The board manual is here: [Inim PrimeLAN manual](https://www.manualslib.com/manual/3494645/Inim-Primelan.html?page=4#manual).
- The **Native** mode needs the panel's local protocol port to be reachable (TCP, default **6004**) and the protocol password.

In both cases the panel is configured with the **Prime/STUDIO** software on Windows (download: [Inim Prime/STUDIO](https://archive.org/details/primestudio_4002_setup)).

## Prepare the panel
### Connecting to the panel
Open Prime/STUDIO and click `Open panel connected`, then select `Prime LAN`:

<img width="905" alt="img01" src="https://github.com/user-attachments/assets/9507ebab-88d9-46d6-84a3-f51cedd98854" />

Enter the panel's IP and password and click `Next`.
Once communication is verified, you will see the detected panel, the firmware version and the **serial number**.
It is **STRONGLY RECOMMENDED** to copy the serial number correctly and keep it: you will need it later in the Home Assistant setup.
Then click `Open the panel`.

### Back up the configuration
The first thing to do, if you haven't already, is to copy the panel configuration.
Download the current configuration by clicking the `Download` icon at the top left:

<img width="634" alt="img02" src="https://github.com/user-attachments/assets/14a5bdee-61f4-4811-a8a0-f3a0932b18a2" />

When it finishes click `Save`, choose a name and `OK`.
If something goes wrong you can restore it by opening (`Open`) the saved configuration and pressing the `Upload` icon.

### Check the network settings
After the backup, click `Control panel parameters` in the left panel:

<img width="265" alt="img03" src="https://github.com/user-attachments/assets/6f3d5703-8dd9-416a-8562-cd8c72a93674" />

Then `IP connection parameters`:

<img width="693" alt="img04" src="https://github.com/user-attachments/assets/283bb9bc-3dec-4172-b275-bf16d8bb2944" />

Check whether `Obtain an IP address automatically` is enabled.
If it is, the panel uses parameters obtained from DHCP: Home Assistant needs a static IP (or at least a hostname). If you want to keep DHCP, reserve a static IP for the panel on your DHCP server (usually the router). If you prefer to disable DHCP, set the parameters and note down the IP address, which you will use in the integration setup.
After the changes, upload the updated configuration with `Upload`:

<img width="557" alt="img05" src="https://github.com/user-attachments/assets/cbf3c2b3-b2b0-44d0-8ddf-d0ca6fd3612c" />

### Update the firmware
Updating the panel firmware is recommended, by clicking here (top right):

<img width="112" alt="img06" src="https://github.com/user-attachments/assets/79168438-cfd7-42e8-93f4-d3dfaf3d19d9" />

### Configure PrimeLAN (PrimeLAN mode only)
With the panel updated, click `PrimeLAN settings` in the left panel:

<img width="298" alt="img07" src="https://github.com/user-attachments/assets/1d949b2c-cdca-49a8-b6c6-d9b8feb2ed98" />

Before working on it, load the current configuration with the download icon at the top left (it can take a while), then click `Web API` at the top right:

<img width="915" alt="img09" src="https://github.com/user-attachments/assets/c6742134-35d5-4fe2-b3bb-e82b51f3140d" />

Enable `API HTTP/HTTPS enable`, then `Generates` to create a new API Key.
You will need the API Key in the Home Assistant setup. It gives access to most of the panel's functions: if you think it has been compromised, regenerate it (remembering to upload the configuration afterwards).
Select which `Code` the Web API will use for its operations. A code dedicated to this purpose only is recommended.
Enabling `Only Allow connections via HTTPS` is recommended, to encrypt communications (the protocol is dated, but on a LAN it is fine).
The `Not allow disalarm` option is up to you: when enabled, some operations will fail, and at the moment the integration does not handle this case well.
When done, click `Upload` to load the new configuration.

# Credits
This project is built on the work of [Pitscheider](https://github.com/Pitscheider) (GPL-3.0), author of the original communication library for Prime panels.

# Trademarks
INIM and Inim Prime are trademarks or registered trademarks of INIM Electronics S.r.l.
This project is **not affiliated with, endorsed or supported by INIM Electronics S.r.l.**

# License
This project is released under the **GNU General Public License v3.0 (GPL-3.0)**.
You are free to use, modify and redistribute it under the terms of the GPL-3.0 license. See the `LICENSE` file for details.
