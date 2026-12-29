// Added by toolkit-server to each page it serves, right after shared.js. The pages read and write files through
// the browser's File System Access API; this provides the same API over the server, already connected to the
// home folder, so their own code (writing rows, backups, undo, saving settings, page data) runs unchanged and
// in any browser. It also adds the "Toolkit" tab. window.RTK_SERVER is set just before this file.
(function () {
  "use strict";
  var cfg = window.RTK_SERVER;
  if (!cfg) return;

  function api(method, url, body) {
    var headers = method === "GET" || method === "HEAD" ? {} : {"X-RTK": "1"};
    return fetch(url, {method: method, headers: headers, body: body, credentials: "same-origin", cache: "no-store"});
  }
  function failed(res) {
    return res.json().catch(function () { return {}; }).then(function (j) {
      var e = new Error(j.error || "the server said " + res.status);
      if (res.status === 404) e.name = "NotFoundError";
      throw e;
    });
  }
  var ok = function (res) { return res.ok ? res : failed(res); };
  cfg.api = api;

  var q = encodeURIComponent;
  var join = function (dir, name) { return dir ? dir + "/" + name : name; };
  var granted = function () { return Promise.resolve("granted"); };

  function fileHandle(path) {
    return {
      kind: "file", name: path.split("/").pop(), __server: path,
      getFile: function () {
        return api("GET", "/api/file?path=" + q(path)).then(ok).then(function (res) {
          var modified = Number(res.headers.get("X-Modified")) || Date.now();
          return res.text().then(function (text) {
            return {name: path.split("/").pop(), size: text.length, type: "", lastModified: modified,
              text: function () { return Promise.resolve(text); },
              arrayBuffer: function () { return Promise.resolve(new TextEncoder().encode(text).buffer); }};
          });
        });
      },
      createWritable: function () {
        var chunks = [];
        return Promise.resolve({
          write: function (d) { chunks.push(d && d.type === "write" ? d.data : d); return Promise.resolve(); },
          truncate: function () { chunks = []; return Promise.resolve(); },
          close: function () { return api("PUT", "/api/file?path=" + q(path), new Blob(chunks)).then(ok); },
          abort: function () { return Promise.resolve(); }
        });
      },
      queryPermission: granted, requestPermission: granted,
      isSameEntry: function (other) { return Promise.resolve(!!other && other.__server === path); }
    };
  }

  function dirHandle(path) {
    var list = function (dir) { return api("GET", "/api/list?dir=" + q(dir)).then(ok).then(function (r) { return r.json(); }); };
    var h = {
      kind: "directory", name: path ? path.split("/").pop() : cfg.home, __serverdir: path,
      getFileHandle: function (name, opts) {
        var full = join(path, name);
        return api("GET", "/api/file?path=" + q(full)).then(function (res) {
          if (res.ok) return fileHandle(full);
          if (res.status === 404 && opts && opts.create) return api("PUT", "/api/file?path=" + q(full), "").then(ok).then(function () { return fileHandle(full); });
          return failed(res);
        });
      },
      getDirectoryHandle: function (name, opts) {
        var full = join(path, name);
        var make = opts && opts.create ? api("POST", "/api/folder?path=" + q(full)).then(ok) : list(full);
        return make.then(function () { return dirHandle(full); });
      },
      entries: function () {
        var names = null, i = 0;
        return {
          next: function () {
            return (names ? Promise.resolve() : list(path).then(function (n) { names = n; })).then(function () {
              if (i >= names.length) return {value: undefined, done: true};
              var name = names[i++];
              return {value: [name, fileHandle(join(path, name))], done: false};
            });
          },
          [Symbol.asyncIterator]: function () { return this; }
        };
      },
      queryPermission: granted, requestPermission: granted,
      isSameEntry: function (other) { return Promise.resolve(!!other && other.__serverdir === path); }
    };
    h[Symbol.asyncIterator] = h.entries;
    return h;
  }

  // "Choose file…" picks among the server's own files: the pages name each picker by the kind it is for.
  function pick(opts) {
    var kind = String((opts && opts.id) || "").replace(/^rtk-/, "");
    var path = cfg.files[kind];
    if (path) return Promise.resolve(fileHandle(path));
    var e = new Error("toolkit-server already uses the files in your home folder");
    return Promise.reject(e);
  }
  window.showDirectoryPicker = function () { return Promise.resolve(dirHandle("")); };
  window.showOpenFilePicker = function (opts) { return pick(opts).then(function (h) { return [h]; }); };
  window.showSaveFilePicker = pick;

  // The pages keep their connections in IndexedDB (shared.js). Here they are always the server's: the home
  // folder, plus any file the config keeps outside it. Server handles are never stored.
  var entries = window.idbEntries, put = window.idbPut, del = window.idbDel;
  window.idbEntries = function (store) {
    return entries(store).then(function (list) {
      if (store !== "handles") return list;
      var mine = [["home", dirHandle("")]];
      Object.keys(cfg.files).forEach(function (kind) { if (cfg.files[kind].charAt(0) === "/") mine.push([kind, fileHandle(cfg.files[kind])]); });
      return mine;
    });
  };
  window.idbPut = function (store, key, v) { return store === "handles" ? Promise.resolve(null) : put(store, key, v); };
  window.idbDel = function (store, key) { return store === "handles" ? Promise.resolve(null) : del(store, key); };

  // The files are the server's own, so there is nothing to connect: no Files tab (its backups and Restore are
  // linked from the Toolkit page) and no buttons for connecting or disconnecting.
  var style = document.createElement("style");
  style.textContent = "#tab-files, .tab[href$='#files'], #openfilespage, #homecard, .ftable .acts, .ftable th:last-child, #conn button, .hint.mode .linkbtn { display: none !important; }";
  document.head.append(style);

  function addTab() {
    var nav = document.querySelector("nav.tabs");
    if (!nav || nav.querySelector("a[href='toolkit.html']")) return;
    var a = document.createElement("a");
    a.className = "tab"; a.href = "toolkit.html"; a.textContent = "Toolkit";
    if (document.body.getAttribute("data-page") === "toolkit") a.setAttribute("aria-current", "page");
    nav.append(a);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", addTab); else addTab();
})();
