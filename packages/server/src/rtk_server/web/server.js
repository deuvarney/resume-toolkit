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

  style.textContent += ".rtk-out{margin:var(--s2) 0 0;max-height:320px;overflow:auto;padding:var(--s3);background:var(--raise);" +
    "border:1px solid var(--line);border-radius:var(--r);font:12.5px/1.5 var(--mono);white-space:pre-wrap;word-break:break-word}" +
    ".rtk-body{padding:var(--s4) var(--s5);overflow:auto}.rtk-row{display:flex;flex-wrap:wrap;gap:var(--s2) var(--s3);align-items:end}" +
    ".rtk-row .ff{margin:0}[data-rtk] [hidden]{display:none !important}";

  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    [].concat(kids == null ? [] : kids).forEach(function (c) { n.append(c); });
    return n;
  }
  function button(label, run, cls) {
    var b = el("button", {type: "button", "class": "btn " + (cls || "")}, label);
    b.addEventListener("click", run);
    return b;
  }
  var field = function (label, input) { return el("label", {"class": "ff"}, [el("span", {}, label), input]); };
  var json = function (res) { return res.json().then(function (j) { if (!res.ok) throw new Error(j.error || res.status); return j; }); };
  var get = function (url) { return api("GET", url).then(json); };

  function dialog(id, title) {
    var old = document.getElementById(id);
    if (old) old.remove();
    var body = el("div", {"class": "rtk-body"});
    var close = el("button", {type: "button", "class": "x", "aria-label": "Close"}, "✕");
    var dlg = el("dialog", {id: id, "class": "wide", "data-rtk": "", "aria-labelledby": id + "-h"},
      [el("div", {"class": "dlg-head"}, [el("h2", {id: id + "-h"}, title), close]), body]);
    close.addEventListener("click", function () { dlg.close(); });
    dlg.addEventListener("keydown", function (e) { e.stopPropagation(); });  // the page's shortcuts stay quiet
    document.body.append(dlg);
    dlg.showModal();
    return {el: dlg, body: body};
  }

  // One command's status, output and Stop. start(body) runs it; done(status) is told when it ends.
  function runner(done) {
    var status = el("span", {role: "status"});
    var out = el("pre", {"class": "rtk-out", tabindex: "0", "aria-label": "Command output"});
    var stop = button("Stop", function () { api("POST", "/api/stop").then(json); }, "sm danger");
    out.hidden = stop.hidden = true;
    var box = el("div", {}, [el("div", {"class": "rtk-row"}, [status, stop]), out]);
    function show(s) {
      status.textContent = s.running ? "Running " + s.name + "…" : s.code === 0 ? s.name + " finished." : s.name + " ended with code " + s.code + ".";
      stop.hidden = !s.running;
      out.hidden = !s.output.length;
      out.textContent = s.output.join("\n");
      out.scrollTop = out.scrollHeight;
    }
    function watch() {
      get("/api/command").then(function (s) {
        if (!s.number) return;
        show(s);
        if (s.running) { if (box.isConnected) setTimeout(watch, 800); } else if (done) done(s);
      }).catch(function (e) { status.textContent = e.message; });
    }
    return {box: box, watch: watch, start: function (body) {
      status.textContent = "Starting…";
      return api("POST", "/api/command", JSON.stringify(body)).then(json).then(function (s) { show(s); watch(); })
        .catch(function (e) { status.textContent = e.message; });
    }};
  }

  function runDialog(preset) {
    preset = preset || {};
    var d = dialog("rtk-run", "Run the job watcher");
    var profile = el("select", {id: "rtk-profile"});
    var days = el("select", {}, ["", "1", "3", "7"].map(function (v) { return el("option", {value: v}, v || "Profile's own"); }));
    var sources = el("input", {placeholder: "the profile's"});
    var pages = el("input", {type: "number", min: "1", placeholder: "no limit"});
    var dry = el("input", {type: "checkbox"});
    dry.checked = !!preset.dry;
    if (preset.dry) pages.value = "3";
    var reload = button("Reload results", function () { location.href = "index.html"; }, "sm");
    reload.hidden = true;
    var problems = el("p", {"class": "t-muted"});
    var run = runner(function (s) { reload.hidden = s.name !== "run" || dry.checked; });
    d.body.append(el("div", {"class": "rtk-row"}, [field("Profile", profile), field("Days", days), field("Sources (commas)", sources),
      field("Listing pages", pages), field("Test run (saves nothing)", dry),
      button("Run", function () {
        reload.hidden = true;
        run.start({name: "run", profile: profile.value, days: days.value ? Number(days.value) : null, sources: sources.value.trim(),
          max_pages: pages.value ? Number(pages.value) : null, dry_run: dry.checked});
      }, "primary")]), run.box, reload, problems);
    get("/api/info").then(function (info) {
      info.profiles.forEach(function (p) { profile.append(el("option", {value: p}, p)); });
      profile.value = info.default_profile;
    });
    get("/api/problems").then(function (p) {
      if (!p.retry.length && !p.errors.length) return;
      problems.append(p.retry.length + " job page(s) waiting to be retried. ", el("a", {href: "toolkit.html#problems"}, "See run problems"));
    });
    run.watch();  // a run already going shows its progress
  }

  // Prepare, for the one job picked: the saved posting, its application form, and the request for your agent.
  cfg.prepare = function (job) {
    var d = dialog("rtk-prepare", "Prepare: " + job.title + " at " + job.company);
    var run = runner();
    var copied = el("span", {role: "status", "class": "t-muted"});
    var row = el("div", {"class": "rtk-row"});
    if (job.posting) row.append(el("a", {"class": "btn", href: job.posting, target: "_blank"}, "Open the saved posting"));
    var read = button("Read the application form", function () { run.start({name: "fetch", url: job.url}); }, "primary");
    read.disabled = !job.url;
    row.append(read, button("Copy tailoring request", function () {
      navigator.clipboard.writeText(job.request).then(function () { copied.textContent = "Copied."; },
        function () { copied.textContent = "Couldn't reach the clipboard."; });
    }), el("a", {"class": "btn", href: "editor.html"}, "Open the document editor"), copied);
    d.body.append(el("p", {"class": "t-muted"}, "Reading the form asks the company's job board about this one job (Greenhouse, Ashby or Lever)."), row, run.box);
  };

  // After Profiles saves the config: check it, and offer a short test run to see what the rules do.
  function checkConfig() {
    var old = document.getElementById("rtk-check");
    if (old) old.remove();
    var run = runner();
    var box = el("section", {id: "rtk-check", "data-rtk": "", "aria-label": "Config check", "class": "rtk-body"});
    box.append(el("div", {"class": "rtk-row"}, [button("Test run", function () { runDialog({dry: true}); }, "sm"),
      button("Dismiss", function () { box.remove(); }, "sm")]), run.box);
    (document.querySelector("main") || document.body).prepend(box);
    run.start({name: "check"});
  }
  var send = api;
  api = function (method, url, body) {
    var sent = send(method, url, body);
    if (method === "PUT" && url === "/api/file?path=toolkit.toml" && document.body.getAttribute("data-page") === "preferences") {
      sent.then(function (res) { if (res.ok) setTimeout(checkConfig, 0); });
    }
    return sent;
  };
  cfg.api = api;

  function addNav() {
    var nav = document.querySelector("nav.tabs");
    if (!nav) return;
    var page = document.body.getAttribute("data-page");
    [["editor.html", "Documents", "editor"], ["toolkit.html", "Toolkit", "toolkit"]].forEach(function (t) {
      if (nav.querySelector("a[href='" + t[0] + "']")) return;
      var a = el("a", {"class": "tab", href: t[0]}, t[1]);
      if (page === t[2]) a.setAttribute("aria-current", "page");
      nav.append(a);
    });
    if (document.getElementById("tab-jobs")) {
      var b = button("Run…", function () { runDialog(); }, "sm primary");
      b.id = "rtk-runbtn";
      nav.after(b);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", addNav); else addNav();
})();
