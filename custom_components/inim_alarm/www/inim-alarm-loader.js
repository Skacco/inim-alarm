// The panel's loader: it asks Home Assistant which version of the panel's script is there now
// and loads that one, so an updated panel shows up with a page reload (no restart, no stale
// copy kept by a browser, an app or a proxy on the way)
// (a new address every time: a cache on the way, even the app's own service worker, cannot answer it)
const v = await fetch(`/inim_alarm/panel_version?t=${Date.now()}`, { cache: "no-store" }).then((r) => r.text()).catch(() => String(Date.now()));
await import(`/inim_alarm/inim-alarm-panel.js?v=${encodeURIComponent(v.trim())}`);
