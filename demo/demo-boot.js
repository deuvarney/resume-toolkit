// Runs first in <head> on the demo pages (scripts/build_demo.py adds it), before the page's own script.
// The pages keep marks, notes, snoozes and connected-file handles in localStorage and IndexedDB, and
// Chrome shares both between every file:// page. Opened locally, the demo would show the visitor's
// REAL state from their own results page. So the demo gets its own namespace and cannot connect files.
(function () {
  "use strict";
  var PREFIX = "rtk-demo:";
  try {
    var real = window.localStorage;
    // The demo opens in the light theme. Once: a visitor who later picks System or Dark (which clears or changes the
    // stored choice) keeps what they picked.
    try {
      if (!real.getItem(PREFIX + "theme-default")) {
        real.setItem(PREFIX + "theme-default", "1");
        if (real.getItem(PREFIX + "rtk.theme") == null) real.setItem(PREFIX + "rtk.theme", "light");
      }
    } catch (e) { /* storage blocked: the page's own default */ }
    var own = function () {
      var keys = [];
      for (var i = 0; i < real.length; i++) { var k = real.key(i); if (k.indexOf(PREFIX) === 0) keys.push(k); }
      return keys;
    };
    Object.defineProperty(window, "localStorage", {
      configurable: true,
      value: {
        getItem: function (k) { return real.getItem(PREFIX + k); },
        setItem: function (k, v) { real.setItem(PREFIX + k, v); },
        removeItem: function (k) { real.removeItem(PREFIX + k); },
        key: function (i) { var k = own()[i]; return k === undefined ? null : k.slice(PREFIX.length); },
        clear: function () { own().forEach(function (k) { real.removeItem(k); }); },
        get length() { return own().length; }
      }
    });
  } catch (e) { /* storage blocked: the pages already work without it */ }
  try {
    var idb = window.indexedDB;
    Object.defineProperty(window, "indexedDB", {
      configurable: true,
      value: {
        open: function (name, version) { return idb.open(PREFIX + name, version); },
        deleteDatabase: function (name) { return idb.deleteDatabase(PREFIX + name); }
      }
    });
  } catch (e) { /* none: the pages cope */ }
  // No file access in the demo: the pages then show their "not supported" messages instead of
  // offering to connect (or restoring) a real file.
  ["showOpenFilePicker", "showDirectoryPicker", "showSaveFilePicker"].forEach(function (name) {
    try { Object.defineProperty(window, name, { configurable: true, value: undefined }); } catch (e) { /* ignore */ }
  });
  window.JOBWATCH_DEMO = window.JOBWATCH_DEMO || {};

  // ---- dates: show the data as of today.
  // The build fixes its dates to the day it ran. So that a site built a month ago still looks fresh, every
  // date in the data moves forward by the days since then: the latest day becomes today. The build puts the
  // day it ran into ANCHOR; with none (the source file), dates are left alone.
  var ANCHOR = "";
  var DATE_RX = /^(\d{4})-(\d{2})-(\d{2})((?:T\d{2}:\d{2}(?::\d{2})?)?)$/;
  var pad = function (n) { return (n < 10 ? "0" : "") + n; };
  var offset = 0;
  if (ANCHOR) {
    var a = ANCHOR.split("-"), now = new Date();
    var today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) / 86400000;
    offset = Math.max(0, Math.round(today - Date.UTC(+a[0], +a[1] - 1, +a[2]) / 86400000));  // never backwards
  }
  var shiftStr = function (s, by) {
    var m = DATE_RX.exec(s);
    if (!m) return s;
    var d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3] + by));
    return d.getUTCFullYear() + "-" + pad(d.getUTCMonth() + 1) + "-" + pad(d.getUTCDate()) + m[4];
  };
  var shifted = new WeakSet();  // objects already moved: assigning them again must not move them twice
  function deep(v, by) {
    if (typeof v === "string") return shiftStr(v, by);
    if (!v || typeof v !== "object" || shifted.has(v)) return v;
    var out;
    if (Array.isArray(v)) out = v.map(function (x) { return deep(x, by); });
    else { out = {}; Object.keys(v).forEach(function (k) { out[shiftStr(k, by)] = deep(v[k], by); }); }
    shifted.add(out);
    return out;
  }
  if (offset) {
    var store = {};
    var proxy = new Proxy(store, {
      set: function (t, k, v) {
        if (typeof k !== "string") { t[k] = v; return true; }
        if (shifted.has(v)) t[k] = v; else t[shiftStr(k, offset)] = deep(v, offset);
        return true;
      }
    });
    // The page and its data files do window.JOBWATCH = window.JOBWATCH || {} and JOBWATCH[day] = ...
    Object.defineProperty(window, "JOBWATCH", {
      configurable: true,
      get: function () { return proxy; },
      set: function (v) { if (v !== proxy && v && typeof v === "object") Object.keys(v).forEach(function (k) { proxy[k] = v[k]; }); }
    });
    // The run types' saved results (data/runs.js), moved the same way.
    var runsData;
    Object.defineProperty(window, "DEMO_RUNS", { configurable: true, get: function () { return runsData; }, set: function (v) { runsData = deep(v, offset); } });
    // The page asks for data/<day>.js by the moved day; the files are named by the day they were built.
    var srcDesc = Object.getOwnPropertyDescriptor(HTMLScriptElement.prototype, "src");
    Object.defineProperty(HTMLScriptElement.prototype, "src", {
      configurable: true, enumerable: srcDesc.enumerable, get: srcDesc.get,
      set: function (v) {
        srcDesc.set.call(this, String(v).replace(/(data\/)(\d{4}-\d{2}-\d{2})(\.js)/, function (_, p, d, s) { return p + shiftStr(d, -offset) + s; }));
      }
    });
  }
  // Write a day's data without moving its dates again (data this demo built itself, from already-moved data).
  window.JOBWATCH_DEMO.setDay = function (key, value) {
    if (offset) store[key] = value; else window.JOBWATCH[key] = value;
  };
  window.JOBWATCH_DEMO.dateOffset = offset;
  // Dates inside a text (the demo's made-up files) move the same way.
  window.JOBWATCH_DEMO.shiftDates = function (text) {
    return offset ? String(text).replace(/\d{4}-\d{2}-\d{2}/g, function (m) { return shiftStr(m, offset); }) : text;
  };
})();
