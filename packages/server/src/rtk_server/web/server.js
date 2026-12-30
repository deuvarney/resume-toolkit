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
  var notThere = function (path) { var e = new Error(path + " isn't there"); e.name = "NotFoundError"; return e; };
  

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
        return api("GET", "/api/file?probe=1&path=" + q(full)).then(ok).then(function (res) { return res.json(); }).then(function (r) {
          if (r.exists) return fileHandle(full);
          if (opts && opts.create) return api("PUT", "/api/file?path=" + q(full), "").then(ok).then(function () { return fileHandle(full); });
          throw notThere(full);
        });
      },
      getDirectoryHandle: function (name, opts) {
        var full = join(path, name);
        var make = opts && opts.create ? api("POST", "/api/folder?path=" + q(full)).then(ok) :
          api("GET", "/api/list?probe=1&dir=" + q(full)).then(ok).then(function (res) { return res.json(); })
            .then(function (r) { if (r.missing) throw notThere(full); });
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

  style.textContent += [
    "[data-rtk] [hidden]{display:none !important}",
    ".rtk-body{padding:var(--s4) var(--s5);overflow:auto}",
    ".rtk-after{margin:var(--s4) 0 var(--s2)}",
    "#rtk-runbtn .rtk-spin{display:inline-block;width:.85em;height:.85em;margin-right:6px;vertical-align:-.1em;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;animation:rtk-spin .8s linear infinite}",
    "#rtk-runbtn.rtk-busy{animation:rtk-pulse 1.6s ease-out infinite}",
    "@keyframes rtk-spin{to{transform:rotate(360deg)}}",
    "@keyframes rtk-pulse{0%{box-shadow:0 0 0 0 color-mix(in srgb,var(--accent) 60%,transparent)}100%{box-shadow:0 0 0 10px transparent}}",
    "@media (prefers-reduced-motion:reduce){#rtk-runbtn.rtk-busy,#rtk-runbtn .rtk-spin{animation:none}}",
    ".rtk-row{display:flex;flex-wrap:wrap;gap:var(--s2) var(--s3);align-items:center}",
    ".rtk-form{display:grid;gap:var(--s4)}.rtk-form fieldset{border:0;margin:0;padding:0;min-width:0}",
    ".rtk-form legend,.rtk-label{font-weight:600;font-size:var(--fs-small);color:var(--muted);margin-bottom:var(--s2);padding:0}",
    ".rtk-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:var(--s3)}.rtk-grid .ff{margin:0}",
    ".rtk-chip{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line-strong);border-radius:999px;padding:5px 13px;cursor:pointer}",
    ".rtk-chip:has(input:checked){background:var(--accent-soft);border-color:var(--accent);font-weight:600}",
    ".rtk-foot{display:flex;flex-wrap:wrap;gap:var(--s3);align-items:center;justify-content:space-between;border-top:1px solid var(--line);padding-top:var(--s3)}",
    ".rtk-state{font-weight:600}.rtk-state[data-state=ok]{color:var(--good)}.rtk-state[data-state=bad]{color:var(--bad)}",
    ".rtk-out{margin:var(--s2) 0 0;max-height:300px;overflow:auto;padding:var(--s2) var(--s3);background:var(--raise);border:1px solid var(--line);border-radius:var(--r);font:13px/1.55 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}",
    ".rtk-line{padding:2px var(--s2);border-left:3px solid transparent;white-space:pre-wrap;word-break:break-word}",
    "dialog .rtk-out{resize:vertical;max-height:70vh;min-height:90px}",
    ".rtk-line.bad{color:var(--bad);background:var(--bad-soft);border-color:var(--bad)}",
    ".rtk-line.warn{color:var(--warn);background:var(--warn-soft);border-color:var(--warn)}",
    ".rtk-line.good{color:var(--good);border-color:var(--good)}.rtk-line.head{font-weight:700;margin-top:var(--s2)}",
    ".rtk-out table{border-collapse:collapse;width:100%;margin:var(--s2) 0}.rtk-out td{border:1px solid var(--line);padding:3px 6px;vertical-align:top}",
    ".rtk-out tr:first-child td{font-weight:700}"
  ].join("");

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
  var json = function (res) {
    return res.json().then(function (j) { if (!res.ok) { var e = new Error(j.error || res.status); e.status = res.status; throw e; } return j; });
  };
  var get = function (url) { return api("GET", url).then(json); };

  // Command output, colored by what each line says; "| a | b |" lines become a table.
  function lineClass(t) {
    if (/\b(no|0) (errors?|issues?|problems?)\b|no issues/i.test(t)) return "good";
    if (/\b(error|errors|traceback|failed|exception|not one page)\b|^\s*OVER\b/i.test(t)) return "bad";
    if (/\b(warn|warning|skipped|retry|retried|not found|missing|check that)\b/i.test(t)) return "warn";
    if (/\b(ok|saved|passed|copied|valid|finished|found on)\b|✓|^\s*\+ /i.test(t)) return "good";
    if (/^#{1,3} |^[^\s|].*:$/.test(t)) return "head";
    return "";
  }
  function write(box, lines) {
    var table = null;
    box.replaceChildren();
    lines.forEach(function (t) {
      if (/^\|.*\|\s*$/.test(t)) {
        if (/^[|\s:-]+$/.test(t)) return;
        if (!table) { table = el("table"); box.append(table); }
        table.append(el("tr", {}, t.trim().slice(1, -1).split("|").map(function (c) { return el("td", {}, c.trim().replace(/`/g, "")); })));
        return;
      }
      table = null;
      if (!t.trim()) return;
      var text = t.replace(/^#{1,3} |\*\*/g, ""), line = el("div", {"class": "rtk-line " + lineClass(t)}, text);
      // a wrapped line continues under its own indent, so columns stay readable
      var hang = text.length - text.trimStart().length + 4;
      line.style.paddingLeft = "calc(var(--s2) + " + hang + "ch)";
      line.style.textIndent = "-" + hang + "ch";  // the first line starts at the edge; its own spaces indent it
      box.append(line);
    });
  }

  // The header's Run button follows the job watcher: spinning while it runs, saying so if it failed.
  var monitorTimer = null, wasRunning = false;
  function paint(s) {
    var b = document.getElementById("rtk-runbtn");
    if (!b) return false;
    var watcher = s.name === "run" || s.name === "rebuild", on = !!s.running && watcher;
    var failed = !on && wasRunning && watcher && s.code !== 0;
    if (on) wasRunning = true;
    b.classList.toggle("rtk-busy", on);
    if (on) b.replaceChildren(el("span", {"class": "rtk-spin", "aria-hidden": "true"}), "Running…");
    else b.textContent = failed ? "✕ Run failed" : "▶ Run…";
    if (on) { b.setAttribute("aria-label", "Job watcher running: show the log"); b.title = "Show the log"; }
    else { b.removeAttribute("aria-label"); b.removeAttribute("title"); }
    if (!on && !failed) wasRunning = false;
    return on;
  }
  function monitor() {
    clearTimeout(monitorTimer);
    get("/api/command").then(function (s) { if (paint(s)) monitorTimer = setTimeout(monitor, 1500); })
      .catch(function () { if (wasRunning) monitorTimer = setTimeout(monitor, 5000); });
  }

  // One command's state, output and Stop, drawn into the parts given (or its own).
  function runner(done, parts, seen) {
    var p = parts || {
      status: el("span", {role: "status", "class": "rtk-state"}),
      out: el("div", {"class": "rtk-out", tabindex: "0", role: "region", "aria-label": "Command output"}),
      stop: button("Stop", function () {}, "sm danger")
    };
    var box = parts ? null : el("div", {}, [el("div", {"class": "rtk-row"}, [p.status, p.stop]), p.out]);
    p.out.hidden = p.stop.hidden = true;
    p.stop.addEventListener("click", function () { api("POST", "/api/stop").then(json); });
    var say = function (text, state) { p.status.textContent = text; p.status.dataset.state = state || ""; if (p.open) p.open(); };
    function show(s) {
      say(s.running ? "⏳ Running " + (s.name === "run" ? "the job watcher" : s.name) + "…" : s.code === 0 ? "✓ " + s.name + " finished." :
        "✕ " + s.name + " ended with code " + s.code + ".", s.running ? "" : s.code === 0 ? "ok" : "bad");
      p.stop.hidden = !s.running;
      p.out.hidden = !s.output.length;
      var bottom = p.out.scrollTop + p.out.clientHeight >= p.out.scrollHeight - 8;
      write(p.out, s.output);
      if (bottom) p.out.scrollTop = s.running ? p.out.scrollHeight : 0;
      if (seen) seen(s);
    }
    function watch() {
      get("/api/command").then(function (s) {
        if (!s.number) return;
        show(s);
        if (s.running) { if (!box || box.isConnected) setTimeout(watch, 800); } else if (done) done(s);
      }).catch(function (e) { say(e.message, "bad"); });
    }
    function start(body) {
      say("Starting…");
      return api("POST", "/api/command", JSON.stringify(body)).then(json).then(function (s) { show(s); watch(); monitor(); return true; })
        .catch(function (e) {
          if (e.status === 409 && body.name === "render") {
            return ask("This PDF was probably sent", "Your application log has this company. A sent document should stay as it was. " +
              "To make changes, cancel and use Save as a copy in the editor.", "Replace it anyway").then(function (yes) {
              if (yes) return start(Object.assign({}, body, {overwrite: true}));
              say("Nothing was changed.");
            });
          }
          say(e.message, "bad");
        });
    }
    return {box: box, watch: watch, start: start};
  }

  function dialog(id, title, wide) {
    var old = document.getElementById(id);
    if (old) old.remove();
    var body = el("div", {"class": "rtk-body"});
    var close = el("button", {type: "button", "class": "x", "aria-label": "Close"}, "✕");
    var dlg = el("dialog", {id: id, "class": wide === false ? "" : "wide", "data-rtk": "", "aria-labelledby": id + "-h"},
      [el("div", {"class": "dlg-head"}, [el("h2", {id: id + "-h"}, title), close]), body]);
    close.addEventListener("click", function () { dlg.close(); });
    dlg.addEventListener("keydown", function (e) { e.stopPropagation(); });  // the page's shortcuts stay quiet
    document.body.append(dlg);
    dlg.showModal();
    return {el: dlg, body: body};
  }

  function ask(title, text, yes) {
    return new Promise(function (done) {
      var d = dialog("rtk-ask", title, false), answer = false;
      d.body.append(el("p", {}, text), el("div", {"class": "rtk-foot"}, [
        button("Cancel", function () { d.el.close(); }), button(yes, function () { answer = true; d.el.close(); }, "danger")]));
      d.el.addEventListener("close", function () { d.el.remove(); done(answer); });
    });
  }

  // The job watcher's options. start(request) runs it.
  function runForm(run, preset) {
    preset = preset || {};
    var field = function (label, input) { return el("label", {"class": "ff"}, [el("span", {}, label), input]); };
    var chip = function (input, text) { return el("label", {"class": "rtk-chip"}, [input, text]); };
    var profile = el("select", {id: "rtk-profile"});
    var days = el("select", {}, [["", "The profile's"], ["1", "Last day"], ["3", "Last 3 days"], ["7", "Last week"]].map(function (v) {
      return el("option", {value: v[0]}, v[1]);
    }));
    var pages = el("input", {type: "number", min: "1", placeholder: "No limit"});
    var max = el("input", {type: "number", min: "1", placeholder: "No limit"});
    var dry = el("input", {type: "checkbox"});
    dry.checked = !!preset.dry;
    if (preset.dry) pages.value = "3";
    var sources = el("div", {"class": "rtk-row"});
    var boxes = [], mine = {};
    var tick = function () { boxes.forEach(function (b) { b.checked = (mine[profile.value] || []).indexOf(b.value) >= 0; }); };
    var go = el("button", {type: "submit", "class": "btn primary"}, "▶ Run job watcher");
    var note = el("span", {role: "status", "class": "t-muted"});
    var form = el("form", {"class": "rtk-form", id: "run"}, [
      el("div", {"class": "rtk-grid"}, [field("Profile", profile), field("Posted within", days), field("Listing pages per source", pages), field("New jobs per source", max)]),
      el("fieldset", {}, [el("legend", {}, "Sources"), sources]),
      el("div", {"class": "rtk-foot"}, [chip(dry, "Test run (saves nothing)"), note, go])]);
    profile.addEventListener("change", tick);
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var picked = boxes.filter(function (b) { return b.checked; }).map(function (b) { return b.value; });
      note.textContent = picked.length ? "" : "Pick at least one source.";
      if (!picked.length) return;
      run.start({name: "run", profile: profile.value, days: days.value ? Number(days.value) : null, sources: picked.join(","),
        max_pages: pages.value ? Number(pages.value) : null, max_jobs: max.value ? Number(max.value) : null, dry_run: dry.checked});
    });
    get("/api/info").then(function (info) {
      mine = info.profile_sources;
      info.profiles.forEach(function (p) { profile.append(el("option", {value: p}, p)); });
      profile.value = info.default_profile;
      info.sources.forEach(function (name) {
        var box = el("input", {type: "checkbox", value: name});
        boxes.push(box);
        sources.append(chip(box, name));
      });
      tick();
    });
    window.RTKUI.select(profile);
    window.RTKUI.select(days);
    return {form: form, dry: dry};
  }

  function runDialog(preset) {
    var d = dialog("rtk-run", "Run the job watcher");
    var reload = button("Show the new results", function () { location.href = "index.html"; }, "primary");
    reload.hidden = true;
    var made;
    // while something runs there is only its log and Stop, so a second run can't be asked for
    var run = runner(function (s) { reload.hidden = s.name !== "run" || made.dry.checked; }, null, function (s) {
      made.form.hidden = s.running;
      if (s.running) reload.hidden = true;
    });
    made = runForm({start: function (body) {
      return run.start(body).then(function (started) {
        if (started && !body.dry_run && window.rtkWatchRun) { d.el.close(); window.rtkWatchRun(); }
      });
    }}, preset);
    var problems = el("p", {"class": "t-muted"});
    d.body.append(made.form, run.box, el("div", {"class": "rtk-after"}, reload), problems);
    get("/api/problems").then(function (p) {
      if (!p.retry.length && !p.errors.length) return;
      problems.append(p.retry.length + " job page(s) waiting to be retried. ", el("a", {href: "toolkit.html#problems"}, "See run problems"));
    });
    run.watch();  // a run already going shows its progress
  }

  var companyKey = function (n) {
    return (n || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").replace(/\b(the|inc|llc|ltd|corp|corporation|co|company)\b/g, " ").replace(/ /g, "");
  };
  // Prepare, for the one job picked: the saved posting, its application form, and the request for your agent.
  // A document as a page, with any rules profile: the toolkit's own renderer. Choosing here only previews.
  function pagePreview(box, documents) {
    var UI = window.RTKUI;
    if (!UI || !documents.length) return;
    var pick = el("select", {"aria-label": "Document to preview"});
    documents.forEach(function (x) { pick.append(el("option", {value: x.path}, x.company + " \u00b7 " + x.type + (x.variant ? " \u00b7 " + x.variant : ""))); });
    var rules = el("select", {"aria-label": "Rules to preview with"});
    var layout = el("select", {"aria-label": "Layout to preview"});
    var layouts = [];
    var fit = el("p", {"class": "rk-hint", role: "status"});
    var about = el("p", {"class": "rk-hint"});
    var described = {};
    var frame = el("iframe", {title: "Page preview", sandbox: "allow-same-origin", style: "width:100%;height:60vh;border:0;border-radius:8px;background:#e9ebef"});
    var text = "", asked = 0;
    var fail = function (e) { fit.textContent = e.message; };
    function draw() {
      var n = ++asked;
      about.textContent = described[rules.value] || "";
      api("POST", "/api/preview", JSON.stringify({path: pick.value, text: text, rules: rules.value,
        changes: {rules: {}, design: (layouts.filter(function (x) { return x.id === layout.value; })[0] || {}).design || {}}})).then(json).then(function (p) {
        if (n === asked) UI.pagePreview(frame, p.html, function (got) { fit.textContent = UI.fitText(got); });
      }).catch(fail);
    }
    function open() {
      var path = encodeURIComponent(pick.value);
      Promise.all([get("/api/document?path=" + path), get("/api/rules?path=" + path)]).then(function (got) {
        text = got[0].text;
        rules.replaceChildren(el("option", {value: ""}, "No rules chosen"));
        described = {};
        got[1].profiles.forEach(function (r) {
          described[r.id] = r.description || "";
          rules.append(el("option", {value: r.id, title: r.description || ""}, r.name));
        });
        rules.value = got[1].assigned;
        layouts = got[1].layouts || [];
        layout.replaceChildren(el("option", {value: ""}, "The rules' own layout"));
        layouts.forEach(function (x) { layout.append(el("option", {value: x.id, title: x.description || ""}, x.name)); });
        draw();
      }).catch(fail);
    }
    pick.addEventListener("change", open);
    rules.addEventListener("change", draw);
    layout.addEventListener("change", draw);
    var field = function (name, node) { return el("div", {"class": "rk-field", style: "flex:1 1 180px"}, [el("span", {}, name), node]); };
    box.append(el("section", {"class": "rk-panel"}, [el("h3", {}, "Preview with rules"),
      el("div", {"class": "rtk-row"}, [field("Document", pick), field("Rules", rules), field("Layout", layout)]), about, fit, frame]));
    UI.select(pick);
    UI.select(rules);
    UI.select(layout);
    open();
  }

  cfg.prepare = function (job) {
    var d = dialog("rtk-prepare", "Prepare: " + job.title + " at " + job.company);
    var run = runner();
    var copied = el("span", {role: "status", "class": "t-muted"});
    var docs = el("div", {"class": "rtk-row"}, "Looking for your documents…");
    var read = button("Read the application form", function () {
      run.start({name: "fetch", url: job.url || "", company: job.company, title: job.title});
    }, "primary");
    var careers = el("a", {"class": "btn quiet", target: "_blank", rel: "noopener",
      href: "https://www.google.com/search?q=" + encodeURIComponent(job.company + " careers " + job.title)}, "Search for the careers page ↗");
    var row = el("div", {"class": "rtk-row"}, [read]);
    if (job.posting) row.append(el("a", {"class": "btn", href: job.posting, target: "_blank"}, "Open the saved posting"));
    row.append(careers);
    var preview = el("div", {});
    d.body.append(el("p", {"class": "t-muted"}, "Reading the form asks the company's public job board (Greenhouse, Ashby or Lever) about this one job. " +
      "If the link doesn't lead there, it looks for the same title on the company's board."), row, run.box,
      el("p", {"class": "rtk-label"}, "Your documents for " + job.company), docs, preview,
      el("div", {"class": "rtk-foot"}, [button("Copy tailoring request", function () {
        navigator.clipboard.writeText(job.request).then(function () { copied.textContent = "Copied."; },
          function () { copied.textContent = "Couldn't reach the clipboard."; });
      }), copied]));
    get("/api/documents").then(function (list) {
      var mine = list.filter(function (x) { return x.key && x.key === companyKey(job.company); });
      // nothing made for this company yet: preview what you'd start from
      pagePreview(preview, mine.length ? mine : list.filter(function (x) { return x.path.indexOf("base/") === 0; }));
      docs.replaceChildren();
      mine.forEach(function (x) {
        docs.append(el("a", {"class": "btn", href: "editor.html?path=" + encodeURIComponent(x.path)},
          "Edit " + x.type.toLowerCase() + (x.variant ? " (" + x.variant + ")" : "")));
      });
      if (!mine.length) {
        var none = el("button", {type: "button", "class": "btn"}, "Open the document editor");
        none.disabled = true;
        docs.append(none, el("span", {"class": "t-muted"}, "None yet. Copy the tailoring request to have one made."));
      }
    });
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
  cfg.showRun = function () { runDialog(); };
  cfg.ui = {el: el, button: button, ask: ask, write: write, runner: runner, runForm: runForm, get: get};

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
    if (window.markAttention) window.markAttention();
    if (document.getElementById("tab-jobs")) {
      var b = button("▶ Run…", function () { runDialog(); }, "sm primary");
      b.id = "rtk-runbtn";
      nav.after(b);
      monitor();
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", addNav); else addNav();
})();
