// "What to do next": a short, ordered list of the next useful things, so a visitor with many pages in front of them
// has one place to start instead of a dozen choices. It sits in the banner as "Next steps" with a count, and opens
// a panel: one "Start here" action, a few "Then" ones, and a small log of what was just done.
//
// The steps come from state the demo already has (the matches, the question queue, draft answers, applications that
// need a follow-up, the files, which pages were visited), so each one disappears when it is done. Nothing here is
// stored on a server. It is a prototype of a guide the real pages could carry (see the issue it was filed under).
(function () {
  "use strict";
  var demo = window.JOBWATCH_DEMO;
  if (!demo) return;
  var el = function () { return demo.el.apply(null, arguments); };
  var LS = {tour: "jobwatch.demo.tour", prepared: "jobwatch.demo.prepared", visited: "jobwatch.demo.visited", dismissed: "jobwatch.demo.next.dismissed", activity: "jobwatch.demo.activity", seen: "jobwatch.demo.next.seen", done: "jobwatch.demo.next.done", hidden: "jobwatch.demo.next.hidden"};
  var get = function (k, d) { try { var v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } };
  var set = function (k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* kept for this visit */ } };

  // ---- a small log of what was done, and flags other parts of the demo set
  var activity = {
    add: function (text) {
      var list = get(LS.activity, []);
      list.unshift({at: Date.now(), text: String(text)});
      set(LS.activity, list.slice(0, 8));
      refreshBadge();
    },
    list: function () { return get(LS.activity, []); }
  };
  var flag = function (key) { set(LS[key], true); refreshBadge(); };
  demo.activity = activity;
  demo.flag = flag;

  // ---- which pages were looked at
  var page = document.body.getAttribute("data-page") || (document.querySelector(".titlebar") ? "jobs" : "prefs");
  function visit() {
    var hash = decodeURIComponent(location.hash.slice(1)).split("&")[0];
    var view = page === "jobs" ? (hash === "applications" ? "apps" : hash === "files" ? "files" : "jobs") : page;
    var seen = get(LS.visited, {});
    if (!seen[view]) { seen[view] = true; set(LS.visited, seen); }
  }

  // ---- the data the steps read (the pages load only some of it)
  var loaded = {};
  function loadOnce(src) {
    if (!loaded[src]) loaded[src] = new Promise(function (ok) {
      var s = document.createElement("script");
      s.src = src;
      s.onload = s.onerror = function () { s.remove(); ok(); };
      document.head.append(s);
    });
    return loaded[src];
  }
  function ensureData() {
    var J = function () { return window.JOBWATCH || (window.JOBWATCH = {}); };
    var days = function () { return J().days || []; };
    var chain = days().length ? Promise.resolve() : loadOnce("data/index.js");
    return chain.then(function () {
      var latest = days()[days().length - 1], jobs = latest && !J()[latest] ? loadOnce("data/" + latest + ".js") : Promise.resolve();
      var apps = J().applications ? Promise.resolve() : loadOnce("data/applications.js");
      return Promise.all([jobs, apps, demo.files && demo.files.ready ? demo.files.ready() : null]);
    }).then(function () { var d = days(); return {latest: d[d.length - 1], J: J()}; });
  }

  // ---- the steps, most useful first. Each one disappears when its condition no longer holds.
  var DAY_MS = 86400000;
  function followUps(apps) {
    if (!apps || !apps.rows) return 0;
    var rules = apps.rules || {}, days = rules.stale_pending_days || 30, statuses = rules.stale_pending_statuses || ["Pending"], now = Date.now();
    return apps.rows.filter(function (r) {
      var when = Date.parse(r.updated || r.applied);
      return statuses.indexOf(r.status) >= 0 && (isNaN(when) || (now - when) / DAY_MS > days);
    }).length;
  }
  function steps(ctx) {
    var out = [], visited = get(LS.visited, {}), marks = get("jobwatch.marks", {});
    var cards = (ctx.latest && ctx.J[ctx.latest] ? ctx.J[ctx.latest].jobs : []).filter(function (j) { return j.status === "match"; });
    var strong = cards.filter(function (j) { return (j.score || 0) >= 50; });
    var A = demo.answers, queued = 0, drafts = 0, base = "";
    if (A && demo.files && demo.files.list) {
      var skipped = get("jobwatch.answers.skipped", []);
      queued = A.queue().filter(function (r) { return skipped.indexOf(r.type) < 0; }).length;
      var seen = {};
      ["shared", "backend", "product", "fintech"].forEach(function (p) {
        A.load(p).forEach(function (it) { if (/draft/i.test(A.getField(it.entry, "Status")) && !seen[it.file + it.title]) { seen[it.file + it.title] = 1; drafts++; } });
      });
      base = demo.files.read(A.BASE.resume) || "";
    }
    var follow = followUps(ctx.J.applications), reads = get("jobwatch.fileactivity", {});
    var connected = Object.keys(reads).some(function (k) { return reads[k] && reads[k].read; });
    var add = function (id, title, why, action, extra) { out.push(Object.assign({id: id, title: title, why: why, action: action}, extra || {})); };

    if (!get(LS.tour, false)) add("tour", "Take the one-minute tour", "It points out what is on each page, so you know what the buttons are for.", {label: "Start the tour", run: "tour"});
    if (strong.length && !Object.keys(marks).length && !visited.matches) {
      var top = strong.slice().sort(function (a, b) { return (b.score || 0) - (a.score || 0); })[0];
      add("matches", "Look at your best matches", strong.length + " of today's matches score 50 or more. The top one is " + top.title + " at " + top.company + " (" + top.score + "). Mark the ones you like Interested, or Skip the rest.",
        {label: "Show them", href: "index.html#" + ctx.latest + "&score=50"});
    }
    if (!get(LS.prepared, false)) add("prepare", "See what Prepare makes for a job", "Prepare answers the application's questions, tailors your resume and drafts a cover letter, from your own answers and base resume.", {label: "Open it on the top match", href: "index.html?prepare=1#" + (ctx.latest || "")});
    if (queued) add("queue", "Answer " + queued + " waiting question" + (queued === 1 ? "" : "s"), "Forms ask these and the toolkit won't guess. Answer once and every later form uses it.", {label: "Open the queue", href: "answers.html#queue"}, {count: queued});
    if (drafts) add("drafts", "Review " + drafts + " draft answer" + (drafts === 1 ? "" : "s"), "Drafts are written for you but not yet read by you. Approve them, or put them in your own words.", {label: "Open the answer bank", href: "answers.html#bank"}, {count: drafts});
    if (follow) add("followups", follow + " application" + (follow === 1 ? " needs" : "s need") + " a follow-up", "They have gone quiet for more than a month. A short nudge often gets a reply.", {label: "See them", href: "index.html#applications"}, {count: follow});
    if (A && base.length > 3650) add("resume", "Your base resume is over one page", base.length.toLocaleString() + " characters; one page holds about 3,650.", {label: "Edit it", href: "answers.html#documents"});
    if (!connected) add("files", "Connect a folder so changes are saved to files", "Marks, answers and settings can be written to your own files, with a backup first. Here it is a pretend folder.", {label: "Connect files", href: "index.html#files"});
    if (!visited.prefs) add("prefs", "Check the profiles behind the run types", "Each profile is a set of boards and scoring rules. Profiles shows what differs, and lets you change it.", {label: "Open Profiles", href: "preferences.html"});
    return out;
  }

  // ---- the panel
  var btn = null, badge = null, dlg = null, current = [];
  var lastCtx = null;
  function refresh() {
    return ensureData().then(function (ctx) {
      lastCtx = ctx;
      var visited = get(LS.visited, {}), all = steps(ctx).filter(function (s) { return !visited[s.id]; }), open = {}, dismissed = get(LS.dismissed, []), seen = get(LS.seen, []), done = get(LS.done, {});
      // a step that was on the list and no longer is has been done; it comes back off that list if it turns up again
      all.forEach(function (s) { open[s.id] = true; if (seen.indexOf(s.id) < 0) seen.push(s.id); delete done[s.id]; });
      seen.forEach(function (id) { if (!open[id] && !done[id]) done[id] = Date.now(); });
      set(LS.seen, seen); set(LS.done, done);
      current = all.filter(function (s) { return dismissed.indexOf(s.id) < 0; });
      return current;
    });
  }
  // finished steps, newest first, each with how to do it again
  var DONE = {
    tour: ["Took the tour", "Take it again", {run: "tour"}],
    matches: ["Looked at your best matches", "Look again", function (c) { return {href: "index.html#" + c.latest + "&score=50"}; }],
    prepare: ["Tried Prepare", "Open it again", function (c) { return {href: "index.html?prepare=1#" + (c.latest || "")}; }],
    queue: ["Answered the waiting questions", "Open the queue", {href: "answers.html#queue"}],
    drafts: ["Reviewed the draft answers", "Open the answer bank", {href: "answers.html#bank"}],
    followups: ["Followed up on quiet applications", "See applications", {href: "index.html#applications"}],
    resume: ["Brought the base resume down to one page", "Edit it", {href: "answers.html#documents"}],
    files: ["Connected your files", "Open Files", {href: "index.html#files"}],
    prefs: ["Looked at the profiles", "Open Profiles", {href: "preferences.html"}]
  };
  function doneItems() {
    var done = get(LS.done, {}), ctx = lastCtx || {};
    return Object.keys(done).filter(function (id) { return DONE[id]; }).sort(function (a, b) { return done[b] - done[a]; }).map(function (id) {
      var d = DONE[id];
      return {id: id, title: d[0], label: d[1], action: typeof d[2] === "function" ? d[2](ctx) : d[2], at: done[id]};
    });
  }
  // start over: forget what was done, set aside and visited, and show the tour again
  function resetGuide() {
    [LS.tour, LS.prepared, LS.visited, LS.dismissed, LS.activity, LS.seen, LS.done].forEach(function (k) { try { localStorage.removeItem(k); } catch (e) { /* none */ } });
    return refresh().then(refreshBadge);
  }
  function refreshBadge() {
    if (!btn) return;
    refresh().then(function (list) {
      badge.textContent = list.length > 9 ? "9+" : String(list.length);
      badge.hidden = !list.length;
      if (dlg && dlg.open) render();   // an open panel follows the state: counts and rows never go stale
      btn.setAttribute("aria-label", "Next steps" + (list.length ? ", " + list.length + " to do" : ", all caught up"));
    });
  }
  function act(s) {
    if (dlg && dlg.open) dlg.close();
    // opening a step's page counts as doing it (a queue is not emptied by opening it), so the step leaves the list
    if (s.id) { var v = get(LS.visited, {}); v[s.id] = true; set(LS.visited, v); }
    if (s.action.run === "tour") { if (demo.tourThisPage) demo.tourThisPage(); return; }
    location.href = s.action.href;
  }
  function stepRow(s, first) {
    var go = el("button", {type: "button", class: first ? "btn primary" : "btn sm", "data-next-go": s.id}, s.action.label);
    go.addEventListener("click", function () { act(s); });
    var later = el("button", {type: "button", class: "btn quiet sm", "data-next-skip": s.id}, "Not now");
    later.addEventListener("click", function () { set(LS.dismissed, get(LS.dismissed, []).concat(s.id)); render(); refreshBadge(); });
    return el(first ? "div" : "li", {class: first ? "next-first" : "next-row", "data-step": s.id},
      first ? el("p", {class: "next-eyebrow"}, "Start here") : null,
      el(first ? "h3" : "h4", {}, s.title), el("p", {class: "next-why"}, s.why),
      el("div", {class: "next-actions"}, go, later));
  }
  function ago(t) {
    var m = Math.round((Date.now() - t) / 60000);
    return m < 1 ? "just now" : m < 60 ? m + " min ago" : m < 1440 ? Math.round(m / 60) + " h ago" : Math.round(m / 1440) + " d ago";
  }
  function render() {
    var body = dlg.querySelector(".dlg-body"), dismissed = get(LS.dismissed, []);
    var recent = activity.list();
    // replaceChildren() writes the word "null" for a null argument, so the parts that aren't shown are filtered out
    body.replaceChildren.apply(body, [
      current.length ? stepRow(current[0], true) : el("div", {class: "next-first done"}, el("h3", {}, "You're all caught up"), el("p", {class: "next-why"}, "Nothing is waiting. Run another job watcher, check Applications, or tour a page again.")),
      current.length > 1 ? el("section", {class: "next-then"}, el("h3", {}, "Then"), el("ul", {}, current.slice(1, 5).map(function (s) { return stepRow(s, false); })),
        current.length > 5 ? el("p", {class: "next-more"}, "and " + (current.length - 5) + " more once these are done") : null) : null,
      dismissed.length ? el("p", {class: "next-more"}, plural(dismissed.length, "step") + " set aside. ", (function () {
        var b = el("button", {type: "button", class: "linkbtn", id: "next-undismiss"}, "Show them again");
        b.addEventListener("click", function () { set(LS.dismissed, []); refresh().then(render); refreshBadge(); });
        return b;
      })()) : null,
      doneItems().length ? el("details", {class: "next-done"}, el("summary", {}, "Done (" + doneItems().length + ")"), el("ul", {}, doneItems().map(function (it) {
        var again = el("button", {type: "button", class: "btn quiet sm", "data-next-redo": it.id, title: it.label}, "Do it again");
        again.addEventListener("click", function () { act({action: Object.assign({label: it.label}, it.action)}); });
        return el("li", {"data-done": it.id}, el("span", {class: "next-tick", "aria-hidden": "true"}, "✓"), el("span", {class: "next-done-title"}, it.title), el("span", {class: "next-ago"}, ago(it.at)), again);
      }))) : null,
      recent.length ? el("details", {class: "next-recent"}, el("summary", {}, "Done recently"), el("ul", {}, recent.map(function (r) { return el("li", {}, r.text, el("span", {class: "next-ago"}, ago(r.at))); }))) : null,
      el("p", {class: "next-note"}, "One thing at a time. The list is ordered by what helps most, and it shortens as you go.")
    ].filter(Boolean));
  }
  var plural = function (n, w) { return n + " " + w + (n === 1 ? "" : "s"); };
  function open() {
    if (!dlg) {
      var x = el("button", {class: "x", type: "button", "aria-label": "Close"}, "✕");
      var foot = el("div", {class: "dlg-foot"}), confirming = false;
      var fillFoot = function () {
        var close = el("button", {class: "btn primary", type: "button"}, "Close");
        close.addEventListener("click", function () { dlg.close(); });
        if (confirming) {
          var yes = el("button", {class: "btn sm", type: "button", "data-next-reset-yes": ""}, "Yes, start over");
          var no = el("button", {class: "btn quiet sm", type: "button", "data-next-reset-no": ""}, "Cancel");
          yes.addEventListener("click", function () { confirming = false; resetGuide().then(function () { return refresh(); }).then(function () { render(); fillFoot(); }); });
          no.addEventListener("click", function () { confirming = false; fillFoot(); });
          foot.replaceChildren(el("span", {class: "next-confirm", role: "alert"}, "Start over? Done and set-aside steps are forgotten and the tour comes back."), yes, no);
          return;
        }
        var reset = el("button", {class: "btn quiet sm", type: "button", "data-next-reset": ""}, "Reset the list…");
        reset.addEventListener("click", function () { confirming = true; fillFoot(); });
        foot.replaceChildren(reset, el("a", {class: "btn quiet sm", href: "settings.html", "data-next-settings": ""}, "Settings"), el("span", {class: "spacer"}), close);
      };
      dlg = el("dialog", {id: "demo-next", "aria-labelledby": "demo-next-h"},
        el("div", {class: "dlg-head"}, el("h2", {id: "demo-next-h"}, "What to do next"), x),
        el("div", {class: "dlg-body"}), foot);
      dlg.addEventListener("close", function () { confirming = false; fillFoot(); });
      fillFoot();
      x.addEventListener("click", function () { dlg.close(); });
      dlg.addEventListener("click", function (e) { if (e.target === dlg) dlg.close(); });
      document.body.append(dlg);
    }
    refresh().then(function () { render(); dlg.showModal(); });
  }
  function start() {
    var inner = document.querySelector("#demo-banner .demo-inner"), tour = document.getElementById("demo-tour-go");
    visit();
    window.addEventListener("hashchange", function () { visit(); refreshBadge(); });
    // coming back to the page, or another tab changing the answers, changes what is left
    window.addEventListener("storage", function () { refreshBadge(); });
    window.addEventListener("focus", refreshBadge);
    window.addEventListener("pageshow", refreshBadge);
    document.addEventListener("visibilitychange", function () { if (!document.hidden) refreshBadge(); });
    if (!inner) return;
    badge = el("span", {class: "demo-next-n", hidden: ""});
    btn = el("button", {type: "button", class: "demo-next", id: "demo-next-go", "aria-haspopup": "dialog"}, "Next steps", badge);
    btn.addEventListener("click", open);
    inner.insertBefore(btn, tour || inner.lastChild);
    btn.hidden = !!get(LS.hidden, false);
    demo.openNext = open;
    refreshBadge();
  }
  // for the Settings page and the tests
  demo.resetGuide = resetGuide;
  demo.setNextHidden = function (hidden) { set(LS.hidden, !!hidden); if (btn) btn.hidden = !!hidden; };
  demo.nextDone = function () { return refresh().then(function () { return doneItems().map(function (d) { return {id: d.id, title: d.title, label: d.label, href: d.action.href || null, run: d.action.run || null}; }); }); };
  demo.guideState = function () {
    return refresh().then(function () { return {open: current.length, setAside: get(LS.dismissed, []).length, done: doneItems().length, hidden: !!get(LS.hidden, false)}; });
  };
  // what the panel would list now (for tests and other parts of the demo)
  demo.nextSteps = function () {
    return refresh().then(function (list) { return list.map(function (s) { return {id: s.id, title: s.title, href: s.action.href || null, run: s.action.run || null, count: s.count || 0}; }); });
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
