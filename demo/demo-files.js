// A pretend file system for the demo's Files page. Runs right after demo-boot.js, before the page.
//
// The pages read and write real files through the browser's File System Access API (Chrome and Edge only).
// The demo can't touch anyone's disk and must work in every browser, so it provides the same API over a small
// virtual disk kept in this browser (localStorage, in the demo's own namespace): showDirectoryPicker,
// showOpenFilePicker and showSaveFilePicker return handles with getFile / createWritable / getFileHandle /
// getDirectoryHandle / entries, and the pages cannot tell the difference. Connecting "a folder" gives a made-up
// home folder with a settings file, an application log and a ratings file (data/vfs.js, from the sample user),
// so connecting, writing rows, the backups and Restore, and saving preferences all work, for real, on those.
// Nothing leaves the browser. The same idea would give a real user without the API a place to keep files.
(function () {
  "use strict";
  var demo = window.JOBWATCH_DEMO = window.JOBWATCH_DEMO || {};
  var KEY = "jobwatch.vfs";           // through demo-boot's namespaced localStorage
  var store = null, seeding = null, seededHere = false;   // {files: {path: {text, mtime}}, dirs: {path: 1}}

  function persist() { try { localStorage.setItem(KEY, JSON.stringify(store)); } catch (e) { /* kept for this visit only */ } }
  function load() {
    if (store) return;
    try { store = JSON.parse(localStorage.getItem(KEY)); } catch (e) { store = null; }
    if (!store || !store.files) store = {files: {}, dirs: {}, seeded: false};
  }
  function notFound(what) {
    var e = new Error("A requested file or directory could not be found: " + what);
    e.name = "NotFoundError";
    return e;
  }

  // The made-up files, from data/vfs.js (built from the sample user). Loaded once, the first time a file is touched.
  function seed() {
    load();
    if (seededHere) return Promise.resolve();
    if (seeding) return seeding;
    seeding = new Promise(function (ok) {
      var s = document.createElement("script");
      s.src = "data/vfs.js";
      var done = function () {
        s.remove();
        var files = window.DEMO_VFS || {};
        Object.keys(files).forEach(function (path) {
          if (!store.files[path]) store.files[path] = {text: demo.shiftDates ? demo.shiftDates(files[path]) : files[path], mtime: Date.now()};
        });
        seededHere = true;
        store.seeded = true;
        persist();
        ok();
      };
      s.onload = done;
      s.onerror = done;  // no seed files: an empty disk still works
      document.head.append(s);
    });
    return seeding;
  }

  var baseName = function (p) { return p.split("/").pop(); };
  var join = function (dir, name) { return dir ? dir + "/" + name : name; };
  var isDir = function (path) {
    return !path || !!store.dirs[path] || Object.keys(store.files).some(function (f) { return f.indexOf(path + "/") === 0; });
  };
  var textOf = function (data) {
    if (data && typeof data === "object" && data.type === "write") data = data.data;
    if (typeof data === "string") return Promise.resolve(data);
    return data && data.text ? data.text() : Promise.resolve(String(data));
  };

  function fileHandle(path) {
    var h = {
      kind: "file", name: baseName(path), __vfs: path,
      getFile: function () {
        return seed().then(function () {
          var f = store.files[path];
          if (!f) throw notFound(path);
          return {name: baseName(path), size: f.text.length, type: "", lastModified: f.mtime,
            text: function () { return Promise.resolve(f.text); },
            arrayBuffer: function () { return Promise.resolve(new TextEncoder().encode(f.text).buffer); }};
        });
      },
      createWritable: function (opts) {
        return seed().then(function () {
          var chunks = [opts && opts.keepExistingData && store.files[path] ? store.files[path].text : ""];
          return {
            write: function (d) { return textOf(d).then(function (t) { chunks.push(t); }); },
            truncate: function () { chunks = [""]; return Promise.resolve(); },
            close: function () { store.files[path] = {text: chunks.join(""), mtime: Date.now()}; persist(); return Promise.resolve(); },
            abort: function () { return Promise.resolve(); }
          };
        });
      },
      queryPermission: function () { return Promise.resolve("granted"); },
      requestPermission: function () { return Promise.resolve("granted"); },
      isSameEntry: function (other) { return Promise.resolve(!!other && other.__vfs === path); }
    };
    return h;
  }

  function dirHandle(path, name) {
    var children = function () {
      var prefix = path ? path + "/" : "", seen = {}, out = [];
      Object.keys(store.files).concat(Object.keys(store.dirs)).forEach(function (full) {
        if (full.indexOf(prefix) !== 0 || full === path) return;
        var rest = full.slice(prefix.length), seg = rest.split("/")[0];
        if (!seg || seen[seg]) return;
        seen[seg] = true;
        out.push([seg, rest.indexOf("/") >= 0 || store.dirs[join(path, seg)] ? dirHandle(join(path, seg)) : fileHandle(join(path, seg))]);
      });
      return out;
    };
    var h = {
      kind: "directory", name: name || baseName(path), __vfsdir: path,
      getFileHandle: function (n, opts) {
        return seed().then(function () {
          var full = join(path, n);
          if (!store.files[full]) {
            if (!(opts && opts.create)) throw notFound(full);
            store.files[full] = {text: "", mtime: Date.now()};
            persist();
          }
          return fileHandle(full);
        });
      },
      getDirectoryHandle: function (n, opts) {
        return seed().then(function () {
          var full = join(path, n);
          if (!isDir(full)) {
            if (!(opts && opts.create)) throw notFound(full);
            store.dirs[full] = 1;
            persist();
          }
          return dirHandle(full);
        });
      },
      removeEntry: function (n) {
        return seed().then(function () { delete store.files[join(path, n)]; persist(); });
      },
      entries: function () {
        var list = null, i = 0;
        return {
          next: function () {
            return (list ? Promise.resolve() : seed().then(function () { list = children(); })).then(function () {
              return i < list.length ? {value: list[i++], done: false} : {value: undefined, done: true};
            });
          },
          [Symbol.asyncIterator]: function () { return this; }
        };
      },
      queryPermission: function () { return Promise.resolve("granted"); },
      requestPermission: function () { return Promise.resolve("granted"); },
      isSameEntry: function (other) { return Promise.resolve(!!other && other.__vfsdir === path); }
    };
    h[Symbol.asyncIterator] = h.entries;
    return h;
  }

  // Where each file the pages ask for lives (the pages name a picker by an id: "rtk-applications", ...).
  var PATHS = {
    "rtk-applications": "reference/applications.csv", "rtk-rating": "reference/company-ratings.csv",
    "rtk-layoff": "reference/layoffs/manual.csv", "rtk-config": "toolkit.toml", "rtk-pagedata": "marks.json"
  };
  function pickedFile(opts, fallback) {
    var path = PATHS[opts && opts.id] || (opts && opts.suggestedName) || fallback;
    return seed().then(function () {
      if (!store.files[path]) {
        // a new log starts with its header, as the toolkit's own files do
        var kind = String((opts && opts.id) || "").replace(/^rtk-/, "");
        var header = typeof FILES !== "undefined" && FILES[kind] ? FILES[kind].header + "\n" : "";
        store.files[path] = {text: header, mtime: Date.now()};
        persist();
      }
      return fileHandle(path);
    });
  }
  var pickers = {
    showDirectoryPicker: function () { return seed().then(function () { return dirHandle("", "demo-home"); }); },
    showOpenFilePicker: function (opts) { return pickedFile(opts, "file.txt").then(function (h) { return [h]; }); },
    showSaveFilePicker: function (opts) { return pickedFile(opts, "marks.json"); }
  };
  Object.keys(pickers).forEach(function (name) {
    pickers[name].demoVirtual = true;
    try { Object.defineProperty(window, name, {configurable: true, writable: true, value: pickers[name]}); } catch (e) { window[name] = pickers[name]; }
  });

  // The pages keep their connections (these handles) in IndexedDB. A pretend handle can't be stored as it is, so
  // it goes in as a small reference and comes back as a handle again.
  var strip = function (v) { return v && v.__vfs !== undefined ? {__vfsRef: "file", path: v.__vfs} : v && v.__vfsdir !== undefined ? {__vfsRef: "dir", path: v.__vfsdir, name: v.name} : v; };
  var revive = function (v) {
    if (Array.isArray(v)) return v.map(revive);
    if (!v || typeof v !== "object" || !v.__vfsRef) return v;
    load();
    return v.__vfsRef === "dir" ? dirHandle(v.path, v.name) : fileHandle(v.path);
  };
  try {
    ["put", "add"].forEach(function (method) {
      var orig = IDBObjectStore.prototype[method];
      IDBObjectStore.prototype[method] = function (value, key) { return orig.call(this, strip(value), key); };
    });
    var resultDesc = Object.getOwnPropertyDescriptor(IDBRequest.prototype, "result");
    Object.defineProperty(IDBRequest.prototype, "result", {configurable: true, enumerable: resultDesc.enumerable, get: function () { return revive(resultDesc.get.call(this)); }});
  } catch (e) { /* no IndexedDB: connections last for the visit */ }

  // For the demo's own pages (the Answers page, Prepare): the same disk, read and written directly.
  demo.files = {
    strip: strip, revive: revive,
    ready: function () { return seed(); },
    read: function (path) { load(); return store.files[path] ? store.files[path].text : null; },
    write: function (path, text) { load(); store.files[path] = {text: text, mtime: Date.now()}; persist(); },
    remove: function (path) { load(); delete store.files[path]; persist(); },
    list: function (prefix) { load(); return Object.keys(store.files).filter(function (f) { return f.indexOf(prefix || "") === 0; }).sort(); },
    reset: function () { store = {files: {}, dirs: {}, seeded: false}; seeding = null; seededHere = false; persist(); }
  };

  // The demo's folder is pretend, so connect it up front: saving, backups and Restore work without a visit to Files.
  // Once only, so that Disconnect stays disconnected.
  var AUTO = "jobwatch.demo.autoconnected";
  addEventListener("DOMContentLoaded", function () {
    var done = true;
    try { done = !!localStorage.getItem(AUTO); localStorage.setItem(AUTO, "true"); } catch (e) { /* storage blocked */ }
    if (done || !window.idbPut) return;
    seed().then(function () { return window.idbPut("handles", "home", dirHandle("", "demo-home")); })
      .then(function () { if (window.restoreConnections) return window.restoreConnections(); });
  });
})();
