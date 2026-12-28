// Demo layer for the GitHub Pages build (scripts/build_demo.py adds it to both pages):
//  - a banner saying what the page is, a "Demo" marker and a guided tour
//  - the run picker: each run type is a profile whose results the build saved; picking one
//    shows its results on every sample day, and "Run job watcher" replays it as a live run
//  - on the preferences page, a note tying the profiles there to the run types
// demo-prepare.js adds the simulated "Prepare application". Nothing here sends anything anywhere.
// Text from job boards is only ever put in with textContent, never as HTML.
(function () {
  "use strict";
  var el = function (tag, attrs) {
    var n = document.createElement(tag), kids = Array.prototype.slice.call(arguments, 2);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    kids.flat(Infinity).forEach(function (k) { if (k != null) n.append(k instanceof Node ? k : String(k)); });
    return n;
  };
  window.JOBWATCH_DEMO = Object.assign(window.JOBWATCH_DEMO || {}, {el: el});

  // Days are written through the boot script's setDay, so dates it already moved are not moved again.
  var setDay = function (key, value) {
    var hook = window.JOBWATCH_DEMO && window.JOBWATCH_DEMO.setDay;
    if (hook) hook(key, value); else window.JOBWATCH[key] = value;
  };
  var isResults = !!document.querySelector(".titlebar");
  var latest = "", RUNS = null, active = "all", runBar = null, runStatus = null, runBlurb = null, sim = null;

  // ---- banner
  var listingsNote = null;
  var tourBtn = el("button", {type: "button", class: "demo-tour", id: "demo-tour-go"}, "Tour this page");
  var more = el("button", {type: "button", class: "demo-more", "aria-expanded": "false", "aria-controls": "demo-detail"}, "What's real?");
  var detail = el("div", {id: "demo-detail", class: "demo-detail", hidden: ""},
    el("ul", {},
      el("li", {}, el("strong", {}, "Real: "), "the page, its filters and the scoring engine. Every run type's results were scored by its own profile. Notes and marks stay in this browser."),
      listingsNote = el("li", {}, el("strong", {}, "Listings: "), "from public company boards. Descriptions are shortened; each title links to the original posting."),
      el("li", {}, el("strong", {}, "Sample days: "), "the boards only show what is open today, so the day split is made up: the newest postings land on the latest day. All dates move forward with the calendar, so the latest day is always today."),
      el("li", {}, el("strong", {}, "Simulated: "), "Run job watcher (saved results, replayed as a run) and Prepare (application questions, a tailored resume and a cover letter, for a made-up user). The real toolkit does both on your own machine."),
      el("li", {}, el("strong", {}, "Files: "), "connecting a folder or file works on a made-up home folder kept in this browser. Nothing touches your disk, and it works in any browser.")));
  more.addEventListener("click", function () {
    var open = detail.hasAttribute("hidden");
    if (open) detail.removeAttribute("hidden"); else detail.setAttribute("hidden", "");
    more.setAttribute("aria-expanded", String(open));
  });
  var bar = el("div", {id: "demo-banner", role: "note"},
    el("div", {class: "demo-inner"},
      el("span", {class: "demo-badge"}, "Demo"),
      el("span", {class: "demo-text"}, el("strong", {}, "Recommendation engine preview."), " A made-up user, scored against live listings."),
      tourBtn, more),
    detail);
  var wrap = document.querySelector(".wrap");  // line the banner up with the page's own width
  if (wrap) bar.style.setProperty("--demo-w", getComputedStyle(wrap).maxWidth);
  document.body.insertBefore(bar, document.body.firstChild);
  document.body.append(el("div", {id: "demo-pill", "aria-hidden": "true"}, "Demo"));

  // ---- the page loads its list of days with its own script tags: this file may run first
  function whenDay(tries) {
    var days = (window.JOBWATCH && window.JOBWATCH.days) || [];
    if (days.length) { latest = days[days.length - 1]; ready(); return; }
    if (tries > 0) setTimeout(function () { whenDay(tries - 1); }, 50);
  }
  whenDay(100);
  function ready() {
    var days = window.JOBWATCH.days;
    listingsNote.lastChild.textContent = " from public company boards, collected " + days[days.length - 1] +
      ". Descriptions are shortened; each title links to the original posting.";
    if (isResults) initRunBar(); else initProfileNote();
  }

  // ---- run types
  var hashDay = function () { return decodeURIComponent(location.hash.slice(1)).split("&")[0]; };
  var onJobsView = function () { var h = hashDay(); return h !== "applications" && h !== "files"; };

  function describe(key) {
    var run = RUNS.runs[key];
    return key === "all"
      ? ["Not a profile: ", run.blurb]
      : ["Profile ", el("code", {}, key), ": ", run.blurb];
  }

  function initRunBar() {
    var titlebar = document.querySelector(".titlebar");
    if (!titlebar) return;
    runStatus = el("p", {class: "demo-run-status", role: "status", "aria-live": "polite"});
    runBlurb = el("p", {class: "demo-run-blurb"});
    var seg = el("div", {class: "demo-seg", role: "radiogroup", "aria-label": "Kind of run"});
    var go = el("button", {type: "button", class: "btn primary", id: "demo-run-go"}, "Run job watcher");
    var learn = el("a", {class: "demo-run-link", href: "preferences.html"}, "See the profiles");
    runBar = el("section", {id: "demo-runbar", "aria-label": "Run types"},
      el("div", {class: "demo-run-row"}, el("span", {class: "demo-run-label"}, "Run type"), seg, go),
      runBlurb, el("p", {class: "demo-run-help"}, "A run type is a profile: the boards it reads and the rules that score them. Switch to compare, or run it to watch the results arrive. ", learn),
      runStatus);
    titlebar.before(runBar);
    loadScript("data/runs.js").then(function () {
      RUNS = window.DEMO_RUNS;
      RUNS.order.forEach(function (key, i) {
        var input = el("input", {type: "radio", name: "demo-run", value: key});
        if (i === 0) input.checked = true;
        input.addEventListener("change", function () { if (!sim) applyRun(key); });
        seg.append(el("label", {}, input, el("span", {}, RUNS.runs[key].label)));
      });
      runBlurb.replaceChildren.apply(runBlurb, describe("all"));
      runStatus.textContent = "Showing: " + RUNS.runs.all.label + " (saved results). Pick another run type to compare.";
      go.addEventListener("click", function () {
        var picked = seg.querySelector("input:checked");
        if (picked) startRun(picked.value);
      });
    }).catch(function () { runBar.remove(); runBar = null; });
  }

  // Switch to a run type's saved results on every sample day, and redraw the view the visitor is on.
  function applyRun(key) {
    var run = RUNS.runs[key];
    active = key;
    Object.keys(run.days).forEach(function (d) { setDay(d, run.days[d]); });
    runBlurb.replaceChildren.apply(runBlurb, describe(key));
    runStatus.textContent = "Showing: " + run.label + " (saved results). Run job watcher replays it as a run.";
    if (onJobsView()) show(hashDay() || latest);
  }

  function startRun(key) {
    if (sim) return;
    var run = RUNS.runs[key], day = latest, data = run.days[day], total = data.jobs.length;
    var tickMs = (window.JOBWATCH_DEMO && window.JOBWATCH_DEMO.tickMs) || 350;
    var hhmm = new Date().toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", hourCycle: "h23"});
    var pages = 3, checkTicks = 12, step = Math.max(1, Math.ceil(total / checkTicks)), n = 0, began = Date.now();
    var go = document.getElementById("demo-run-go");
    var inputs = runBar.querySelectorAll("input");
    function snapshot(phase, done, count, shown, running) {
      var now = Date.now();
      return Object.assign({}, data, {
        jobs: data.jobs.slice(0, shown).map(function (j) { return Object.assign({}, j, {is_new: true}); }),
        runs: data.runs.map(function (r) {
          return Object.assign({}, r, {at: hhmm, status: running ? "running" : "done", seconds: running ? null : Math.round((now - began) / 1000),
            new: Math.round((r.new || 0) * shown / Math.max(1, total))});
        }),
        live: {running: running, phase: phase, done: done, total: count, title_matches: Math.min(total, Math.round(total * done / Math.max(1, count))),
          started: hhmm, updated: now, next_update_by: now + 30000}
      });
    }
    function publish(snap) { setDay(day, snap); sim.current = snap; }
    active = key;
    Object.keys(run.days).forEach(function (d) { setDay(d, run.days[d]); });  // earlier days: this run's saved results
    sim = {day: day, current: null};
    runBlurb.replaceChildren.apply(runBlurb, describe(key));
    // The page keeps a reader's place while cards arrive above them, which would carry the run
    // picker out of view; hold the position unless the visitor scrolls themselves.
    var startY = window.scrollY, userScrolled = false;
    var mark = function () { userScrolled = true; };
    ["wheel", "touchmove", "keydown"].forEach(function (ev) { window.addEventListener(ev, mark, {passive: true}); });
    var hold = function () { if (!userScrolled) window.scrollTo(0, startY); };
    go.disabled = true;
    inputs.forEach(function (i) { i.disabled = true; });
    runStatus.textContent = "Running: " + run.label + "…";
    publish(snapshot("listing", 0, pages, 0, true));
    Promise.resolve(show(day)).then(hold);  // the page's own view loader: re-reads the live snapshot and starts its live banner
    var timer = setInterval(function () {
      n++;
      var finished = false;
      if (n <= pages) publish(snapshot("listing", n, pages, 0, true));
      else {
        var done = Math.min(total, (n - pages) * step);
        finished = done >= total;
        publish(snapshot(finished ? "done" : "checking", done, total, done, !finished));
      }
      if (onJobsView() && (hashDay() === day || !hashDay())) Promise.resolve(poll()).then(hold);  // the page's own refresh
      if (!finished) return;
      clearInterval(timer);
      ["wheel", "touchmove", "keydown"].forEach(function (ev) { setTimeout(function () { window.removeEventListener(ev, mark); }, tickMs * 2); });
      var cards = data.jobs.filter(function (j) { return j.status === "match" || j.status === "less"; }).length;
      runStatus.textContent = "Finished: " + run.label + ". " + total + " job pages checked, " + cards + " recommended.";
      go.disabled = false;
      inputs.forEach(function (i) { i.disabled = false; });
      sim = null;
    }, tickMs);
  }

  // Serve a run type's saved results (or the growing replay snapshot) whenever the page loads a day's data,
  // so a range, a composite view or a late poll never brings back another run type's cards.
  var realLoad = window.loadScript;
  window.loadScript = function (src) {
    var m = /^data\/(\d{4}-\d{2}-\d{2})\.js(\?|$)/.exec(String(src));
    var run = RUNS && RUNS.runs[active];
    if (m && run && run.days[m[1]]) {
      setDay(m[1], sim && sim.day === m[1] ? sim.current : run.days[m[1]]);
      return Promise.resolve();
    }
    return realLoad.apply(this, arguments);
  };

  // ---- preferences page: how the profiles here relate to the run types
  function initProfileNote() {
    var layout = document.querySelector(".layout");
    if (!layout || !document.getElementById("profile")) return;
    loadScript("data/runs.js").then(function () {
      var data = window.DEMO_RUNS, rows = [];
      data.order.forEach(function (key) {
        var run = data.runs[key], btn = null;
        if (key !== "all") {
          btn = el("button", {type: "button", class: "btn sm"}, "Open this profile");
          btn.addEventListener("click", function () {
            var select = document.getElementById("profile");
            select.value = key;
            select.dispatchEvent(new Event("change", {bubbles: true}));
            select.scrollIntoView({block: "center"});
          });
        }
        rows.push(el("tr", {}, el("th", {scope: "row"}, run.label), el("td", {}, key === "all" ? "not a profile" : el("code", {}, key)),
          el("td", {}, run.blurb), el("td", {}, btn)));
      });
      layout.before(el("section", {id: "demo-profilenote", "aria-labelledby": "demo-pn-h"},
        el("h2", {id: "demo-pn-h"}, "Profiles and run types"),
        el("p", {}, "A profile is a saved combination: which sources a run reads, which checks drop jobs, and which scorers rank them (with any setting it overrides). On the results page, each run type is one of the profiles in the Profile list above. ",
          "“All boards” is not a profile: it shows the three runs together, each card with the score its own profile gave it. The profile named default is the base all three build on: they extend it and change only what differs. It is not a run type."),
        el("table", {}, el("thead", {}, el("tr", {}, el("th", {}, "Run type"), el("th", {}, "Profile"), el("th", {}, "What is different"), el("th", {}, ""))), el("tbody", {}, rows))));
    }).catch(function () { /* no run data: no note */ });
  }

  // ---- guided tours
  // A tour is a list of steps: {sel, title, text, before}. `before` runs first (open a tab, pick a section);
  // a step whose target isn't on the page is skipped. One engine serves every page and the Prepare dialog
  // (opts.host: the dialog the tour card must live in, since a modal blocks everything outside it).
  var click = function (sel) { var n = document.querySelector(sel); if (n) n.click(); };
  var TOURS = {
    jobs: [
      {sel: "#demo-runbar", title: "Run types", text: "Each run type is a profile: the boards it reads and the rules that score them. Pick one to see its results on every day, or press Run job watcher to watch a run arrive."},
      {sel: "nav.tabs", title: "Pages", text: "Jobs is this page. Applications tracks where you applied. Files lists connected data (off in the demo). Preferences edits profiles and scoring."},
      {sel: "#datebtn", title: "Days", text: "Choose a day, a range or several days. Jobs are grouped by the day they were posted (or found). The days here are samples that always end today."},
      {sel: "#tiles", title: "Quick filters", text: "Click a pill to narrow the list: new this run, scored 70+, fully remote, not applied yet."},
      {sel: "#openfilters", title: "Filters", text: "More ways to narrow it down: a minimum score, the top of the pay range (with or without a listed salary), remote only, level and more. The demo's salaries are samples, marked on each card."},
      {sel: "#main .card.job .scorebadge", title: "The score", text: "A 0 to 100 fit score for this profile. It rewards the stack you have and the level you want, and docks roles you wouldn't take."},
      {sel: "#main .card.job .why", title: "Why this score", text: "Every point is explained. “why this score” lists each reason, so you can see what moved a job up or down."},
      {sel: "#main .card.job .acts", title: "Actions", text: "Open the posting, read its Description, Prepare an application (questions, resume, cover letter), or add a Note. Mark it Interested or Applied on the right."},
      {sel: "nav.tabs a[href='preferences.html']", title: "Preferences", text: "Open Preferences to see the profiles behind the run types and how their scoring differs."}
    ],
    apps: [
      {sel: "#apps-summary", title: "Your applications", text: "A log of where you applied, with counts by status. In the real toolkit it reads your own applications file; here it is a made-up one."},
      {sel: ".apps-controls", title: "Find and filter", text: "Search by company, role or status, filter by when you applied, and show only the ones that need a follow-up or are due."},
      {sel: "#apps-table", title: "The table", text: "Each row is an application with its status, dates and stages. Change a status or add a follow-up date and the page tracks it."},
      {sel: "#apps-ics", title: "Follow-ups", text: "Download a calendar file with a reminder for every follow-up that is due."},
      {sel: "nav.tabs", title: "Back to the jobs", text: "Jobs takes you back to the recommendations. Marking a job Applied there adds it to this log."}
    ],
    files: [
      {sel: "#main", title: "Files", text: "Every file the pages read or write: your application log, company ratings and settings. Connect a folder (or one file) and marking a job Applied can add the row for you, with a backup of the file first."},
      {sel: "#main .ftable", title: "Status and backups", text: "Each file shows whether it is connected, when it was last read and written, and the versions kept for undo. Restore brings one back, after backing up the current text."},
      {sel: "#main", title: "A made-up folder", text: "In the demo, connecting uses a pretend home folder kept in this browser, with the sample user's files. In the real toolkit it is a folder on your own computer, and nothing is uploaded."}
    ],
    prefs: [
      {sel: "nav.tabs", title: "Pages", text: "The same tabs as the results page. Jobs takes you back to the results."},
      {sel: "#demo-profilenote", title: "Profiles and run types", text: "Each run type on the results page is one of these profiles. This table says which, and what is different about each."},
      {sel: "#profile", title: "Profile", text: "Pick the profile to look at. Everything below shows that profile's settings."},
      {sel: ".toolbar .seg", title: "Where changes go", text: "A change can apply to every profile (the shared base) or to this profile only."},
      {sel: "#q", title: "Search settings", text: "Type to find a setting in any section. “Changed only” hides everything you haven't touched."},
      {sel: ".legend", title: "Colours", text: "The badge on each setting says where its value comes from: the plugin's default, your shared settings, this profile, or an unsaved edit."},
      {sel: "#h-overview", title: "Profile", text: "The first section: what this profile extends, which sources, checks and scorers it uses, and a command to run it.", before: function () { click("[data-nav=overview]"); }},
      {sel: "#h-skills", title: "Skills", text: "What counts as your stack. A job is scored on how many of these it names.", before: function () { click("[data-nav=skills]"); }},
      {sel: "[data-browse=\"skills.my_skills\"]", title: "Browse terms", text: "No need to type every skill. Browse terms opens a catalog of 800+ technologies and practices with search and a letter rail, plus the terms your other profiles use and the skills seen in postings. Most write-in lists have one: unwanted stacks, title words, banned words and more.", before: function () { click("[data-nav=skills]"); }},
      {sel: "#h-unwanted", title: "Unwanted", text: "A stack you lack rejects a job; one you'd rather avoid lists it lower; a title word skips it.", before: function () { click("[data-nav=unwanted]"); }},
      {sel: "#h-scoring", title: "Scoring", text: "Points for pay, remote work and fresh postings, and points off for warnings. This is where run types differ most.", before: function () { click("[data-nav=scoring]"); }},
      {sel: "#h-focus", title: "Role focus", text: "Title bonuses, seniority and the backend-only penalty. The Product run type changes these.", before: function () { click("[data-nav=focus]"); }},
      {sel: "#h-sources", title: "Sources", text: "How much each source asks for per run. Every source keeps its own pacing limits.", before: function () { click("[data-nav=sources]"); }},
      {sel: "#h-tracking", title: "Tracking", text: "How past applications and company ratings count towards a score.", before: function () { click("[data-nav=tracking]"); }},
      {sel: "#h-advanced", title: "Advanced", text: "Everything else the checks and scorers read. Most people never need this.", before: function () { click("[data-nav=advanced]"); }},
      {sel: ".conn", title: "Saving", text: "In the real toolkit, changes save to your own config file after a review, with a backup and undo. The demo can't write files, so it shows the changes to copy instead."}
    ]
  };
  var tour = null;
  function endTour() {
    if (!tour) return;
    var t = tour;
    tour = null;
    t.spot.remove(); t.card.remove();
    window.removeEventListener("resize", t.place); window.removeEventListener("scroll", t.place, true);
    document.removeEventListener("keydown", t.key, true);
    if (t.host) t.host.removeEventListener("cancel", t.noCancel);
    if (t.opts.onEnd) t.opts.onEnd();
    else tourBtn.focus();
  }
  function startTour(steps, opts) {
    if (tour) return;
    opts = opts || {};
    steps = steps.filter(function (s) { return s.before || document.querySelector(s.sel); });
    if (!steps.length) return;
    var host = opts.host || null, i = 0, target = null;
    var spot = el("div", {id: "demo-tour-spot", "aria-hidden": "true"});
    var title = el("h2", {id: "demo-tour-h"}), text = el("p", {}), count = el("span", {class: "demo-tour-count"});
    var back = el("button", {type: "button", class: "btn sm"}, "Back");
    var next = el("button", {type: "button", class: "btn sm primary"}, "Next");
    var close = el("button", {type: "button", class: "demo-tour-x", "aria-label": "Close the tour"}, "✕");
    var card = el("div", {id: "demo-tour-card", role: "dialog", "aria-labelledby": "demo-tour-h"}, close, count, title, text, el("div", {class: "demo-tour-btns"}, back, next));
    (host || document.body).append(spot, card);
    function place() {
      if (!target) return;
      var r = target.getBoundingClientRect(), pad = 6;
      spot.style.left = (r.left - pad) + "px"; spot.style.top = (r.top - pad) + "px";
      spot.style.width = (r.width + pad * 2) + "px"; spot.style.height = (r.height + pad * 2) + "px";
      var w = card.offsetWidth, h = card.offsetHeight;
      var top = r.bottom + 14; if (top + h > innerHeight - 8) top = Math.max(8, r.top - h - 14);
      card.style.top = top + "px";
      card.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.left)) + "px";
    }
    function go(k, dir) {
      if (k < 0 || k >= steps.length) return;
      var s = steps[k];
      if (s.before) s.before();
      var found = document.querySelector(s.sel);
      if (!found) { go(k + (dir || 1), dir); return; }  // not on the page now: skip it
      i = k; target = found;
      title.textContent = s.title; text.textContent = s.text;
      count.textContent = "Step " + (i + 1) + " of " + steps.length;
      back.disabled = i === 0; next.textContent = i === steps.length - 1 ? "Done" : "Next";
      target.scrollIntoView({block: "center"});
      place();
      next.focus();
    }
    next.addEventListener("click", function () { if (i === steps.length - 1) endTour(); else go(i + 1, 1); });
    back.addEventListener("click", function () { go(i - 1, -1); });
    close.addEventListener("click", endTour);
    var key = function (e) {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); endTour(); }
      else if (e.key === "ArrowRight") { e.preventDefault(); next.click(); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); back.click(); }
      else if (e.key === "Tab") {  // keep focus on the tour card
        var f = [close, back, next].filter(function (b) { return !b.disabled; }), at = f.indexOf(document.activeElement);
        e.preventDefault(); f[(at + (e.shiftKey ? -1 : 1) + f.length) % f.length].focus();
      }
    };
    var noCancel = function (e) { e.preventDefault(); };  // Escape ends the tour, not the dialog it is in
    document.addEventListener("keydown", key, true);
    if (host) host.addEventListener("cancel", noCancel);
    window.addEventListener("resize", place); window.addEventListener("scroll", place, true);
    tour = {spot: spot, card: card, place: place, key: key, host: host, noCancel: noCancel, opts: opts};
    go(0, 1);
  }
  // The banner's button tours whatever the visitor is looking at.
  function tourForView() {
    if (!isResults) return TOURS.prefs;
    var view = hashDay();
    return view === "applications" ? TOURS.apps : view === "files" ? TOURS.files : TOURS.jobs;
  }
  tourBtn.addEventListener("click", function () { startTour(tourForView()); });
  window.JOBWATCH_DEMO.startTour = startTour;
})();
