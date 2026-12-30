// "What's new" (#166): a few plain lines per version, newest first. A dialog shows the newest once per browser,
// to someone who has used the pages before; releases.html lists them all. Add an entry when cutting a version
// (tests/test_releases.py checks every released version has one).
(function () {
  "use strict";
  var RELEASES = [
    {version: "0.0.3", items: [
      {title: "Edit your profile from a job", text: "Click the pencil, then a skill, a location or a title. Say where you stand once, for every profile or just one.", shot: "profile"},
      {title: "Read a posting against your profile", text: "Open a description: your skills, deal breakers and places are coloured in. Select any words to file them.", shot: "description"},
      {title: "Application questions in Prepare", text: "With the local server: find a job's application form, check it is the same role, and copy, add or edit your answers.", shot: "questions"},
      {title: "Write documents beside the page", text: "Edit a resume or cover letter and watch the printed page change as you type.", shot: "editor"},
      {title: "Check before you send", text: "Length and wording checks, compare with your base resume, see what a posting asks for and mark as sent.", shot: "compare"},
      {title: "Fix a warning where you see it", text: "While editing, warnings, less preferred notes and rejected jobs get a Change button that opens the setting behind them.", shot: "warnings"},
      {title: "Layouts and rules of your own", text: "Pick a layout, tune the design, and keep a set of rules for each kind of job.", shot: "layouts"},
      {title: "Watch a run fill in", text: "With the local server or the demo, start the job watcher and see results arrive.", shot: "run"},
    ]},
    {version: "0.0.2", items: [
      {title: "A Profiles page", text: "Skills, unwanted stacks, scoring and profiles, without editing a file by hand.", shot: ""},
      {title: "A clearer results page", text: "Tabs, a date calendar, follow-ups and application stages.", shot: ""},
      {title: "Nothing gets lost", text: "Failed job pages are retried, and cards show when a job was posted and found.", shot: ""},
    ]},
  ];
  var KEY = "rtk.whatsnew.seen", latest = RELEASES[0].version;
  // the version and a hash of its lines: the dialog comes back when the highlights change, as they do while a version is being built
  var stamp = latest + "." + RELEASES[0].items.map(function (i) { return i.title + i.text + i.shot; }).join("\n").split("").reduce(function (h, c) { return (h * 31 + c.charCodeAt(0)) >>> 0; }, 0).toString(36);

  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    [].concat(kids == null ? [] : kids).forEach(function (c) { n.append(c); });
    return n;
  }
  // the pictures are a file of their own (whats-new-shots.js), loaded only when something shows them
  function withShots(then) {
    if (window.RTK_SHOTS) return then(window.RTK_SHOTS);
    var tag = el("script", {src: "whats-new-shots.js"});
    tag.onload = tag.onerror = function () { then(window.RTK_SHOTS || {}); };
    document.head.append(tag);
  }
  function picture(item) {
    if (!item.shot) return null;
    var img = el("img", {alt: "", "class": "wn-shot"});
    withShots(function (shots) { if (shots[item.shot]) img.src = shots[item.shot]; else img.remove(); });
    return img;
  }
  function slideOf(item) {
    return el("div", {"class": "wn-slide"}, [picture(item), el("h3", {}, item.title), el("p", {}, item.text)].filter(Boolean));
  }
  function folded(item) {
    var slide = slideOf(item);
    slide.querySelector("h3").remove();
    return el("details", {"class": "wn-fold"}, [el("summary", {}, el("h3", {}, item.title)), slide]);
  }
  var CSS_TEXT = "details.settingsmenu{position:relative;display:inline-block}details.settingsmenu>summary{list-style:none;cursor:pointer}details.settingsmenu>summary::-webkit-details-marker{display:none}details.settingsmenu .pop{position:absolute;z-index:8;top:calc(100% + 4px);right:0;left:auto;width:max-content;min-width:220px;padding:var(--s2,8px);background:var(--card);border:1px solid var(--line);border-radius:var(--r,8px);box-shadow:var(--shadow)}" +
    "#whatsnew{width:min(640px,94vw)}#whatsnew .wn-stage{overflow:hidden;min-height:300px}" +
    ".wn-slide h3{margin:var(--s3,12px) 0 4px}.wn-slide p{margin:0 0 var(--s2,8px)}" +
    ".wn-shot{display:block;width:100%;aspect-ratio:16/9;object-fit:cover;object-position:top;border:1px solid var(--line);border-radius:var(--r,8px);background:var(--raise)}" +
    ".wn-nav{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:var(--s2,8px)}" +
    ".wn-dots{display:flex;gap:4px}.wn-dot{width:24px;height:24px;border:0;background:none;padding:0;cursor:pointer;display:grid;place-items:center}" +
    ".wn-dot::after{content:'';width:8px;height:8px;border-radius:99px;background:var(--line);transition:width .3s,background .3s}" +
    ".wn-dot[aria-current=true]::after{width:20px;background:var(--accent)}" +
    "#releases .wn-slide{margin:0 0 var(--s4,24px)}" +
    "#releases .wn-fold{border-bottom:1px solid var(--line)}#releases .wn-fold summary{cursor:pointer;padding:var(--s3,12px) 0}" +
    "#releases .wn-fold summary h3{display:inline;margin:0}#releases .wn-fold .wn-slide{margin:0 0 var(--s3,12px)}" +
    "@media (prefers-reduced-motion:no-preference){" +
    "#whatsnew[open]{animation:wn-pop .35s cubic-bezier(.2,.9,.3,1.2)}" +
    ".wn-slide.from-right{animation:wn-right .4s ease both}.wn-slide.from-left{animation:wn-left .4s ease both}" +
    ".wn-slide .wn-shot{animation:wn-zoom 1.2s ease both}.wn-slide h3,.wn-slide p{animation:wn-up .5s ease .15s both}" +
    "@keyframes wn-pop{from{opacity:0;transform:translateY(16px) scale(.96)}}" +
    "@keyframes wn-right{from{opacity:0;transform:translateX(40px)}}@keyframes wn-left{from{opacity:0;transform:translateX(-40px)}}" +
    "@keyframes wn-zoom{from{transform:scale(1.06)}}@keyframes wn-up{from{opacity:0;transform:translateY(8px)}}}";

  // one feature at a time: Back, Next, the dots or the arrow keys
  function carousel(items, finish) {
    var at = 0, stage = el("div", {"class": "wn-stage", "aria-live": "polite"});
    var back = el("button", {type: "button", "class": "btn", id: "whatsnew-back"}, "Back");
    var next = el("button", {type: "button", "class": "btn primary", id: "whatsnew-next"}, "Next");
    var dots = items.map(function (item, i) {
      var d = el("button", {type: "button", "class": "wn-dot", "aria-label": item.title + " (" + (i + 1) + " of " + items.length + ")"});
      d.addEventListener("click", function () { go(i); });
      return d;
    });
    function go(i) {
      var way = i < at ? "from-left" : "from-right";
      at = Math.max(0, Math.min(items.length - 1, i));
      var slide = slideOf(items[at]);
      slide.classList.add(way);
      stage.replaceChildren(slide);
      dots.forEach(function (d, n) { d.setAttribute("aria-current", String(n === at)); });
      back.disabled = at === 0;
      next.textContent = at === items.length - 1 ? "Got it" : "Next";
    }
    back.addEventListener("click", function () { go(at - 1); });
    next.addEventListener("click", function () { if (at === items.length - 1) finish(); else go(at + 1); });
    var box = el("div", {"class": "wn"}, [stage, el("div", {"class": "wn-nav"}, [back, el("div", {"class": "wn-dots"}, dots), next])]);
    box.addEventListener("keydown", function (e) { if (e.key === "ArrowRight") go(at + 1); if (e.key === "ArrowLeft") go(at - 1); });
    go(0);
    return box;
  }
  // the changelog's address is only known on the published demo; elsewhere it is a file beside the toolkit
  function changelog() {
    var host = /^([^.]+)\.github\.io$/.exec(location.hostname), repo = location.pathname.split("/")[1];
    if (!host || !repo) return el("p", {"class": "t-muted"}, "Every change is listed in CHANGELOG.md.");
    return el("p", {}, el("a", {href: "https://github.com/" + host[1] + "/" + repo + "/blob/main/CHANGELOG.md"}, "Full changelog"));
  }
  function seen(value) {
    try {
      if (value !== undefined) localStorage.setItem(KEY, value);
      return localStorage.getItem(KEY);
    } catch (e) { return stamp; }  // no storage: never show it by itself
  }
  function usedBefore() {
    try { return Object.keys(localStorage).some(function (k) { return k.indexOf("jobwatch.") === 0; }); } catch (e) { return false; }
  }

  // asked now, as this file loads: the pages write their own keys while they start up
  var returning = usedBefore();

  var styled = false;
  function style() {
    if (!styled) document.head.append(el("style", {}, CSS_TEXT));
    styled = true;
  }
  // a gear in the top bar: the theme switch moves into it, with What's new. (The demo has its own Settings page.)
  function settingsMenu() {
    var theme = document.querySelector("[data-theme-switch]");
    if (!theme || window.JOBWATCH_DEMO) return;
    style();
    var link = el("button", {type: "button", "class": "linkbtn", id: "whatsnew-open"}, "What's new in " + latest);
    var menu = el("details", {"class": "menu settingsmenu"}, [el("summary", {"class": "btn icon", "aria-label": "Settings", title: "Settings"}, "⚙")]);
    theme.before(menu);
    menu.append(el("div", {"class": "pop"}, [el("div", {"class": "ph"}, "Theme"), theme, el("hr"), link]));
    link.addEventListener("click", function () { menu.open = false; open(); });
    document.addEventListener("click", function (e) { if (!menu.contains(e.target)) menu.open = false; });
  }

  function open() {
    style();
    var old = document.getElementById("whatsnew");
    if (old) old.remove();
    var close = el("button", {type: "button", "class": "x", "aria-label": "Close"}, "✕");
    var dialog = el("dialog", {id: "whatsnew", "aria-labelledby": "whatsnew-h"}, [
      el("div", {"class": "dlg-head"}, [el("h2", {id: "whatsnew-h"}, "What's new in " + latest), close]),
      el("div", {"class": "dlg-body"})]);
    dialog.lastChild.append(carousel(RELEASES[0].items, function () { dialog.close(); }),
      el("p", {}, el("a", {href: "releases.html"}, "Earlier versions")));
    close.addEventListener("click", function () { dialog.close(); });
    dialog.addEventListener("keydown", function (e) { e.stopPropagation(); });
    document.body.append(dialog);
    dialog.showModal();
    dialog.querySelector("#whatsnew-next").focus();
    seen(stamp);
  }

  function start() {
    var page = document.getElementById("releases");
    if (page) {
      style();
      // the newest version's items are folded, so the page can be skimmed
      RELEASES.forEach(function (r, i) { page.append.apply(page, [el("h2", {}, "Version " + r.version)].concat(r.items.map(i ? slideOf : folded))); });
      page.append(changelog());
      return;
    }
    settingsMenu();
    var was = seen();
    // never on top of another dialog (the demo's welcome); not marked seen, so it comes next time
    var show = function () { if (!document.querySelector("dialog[open]")) open(); };
    // the demo shows it to everyone who hasn't seen it, first visit too: after the welcome and any tour
    var busy = function () { return document.querySelector("dialog[open]") || document.getElementById("demo-tour-card"); };
    var later = function () { if (busy()) setTimeout(later, 500); else open(); };
    if (window.JOBWATCH_DEMO) { if (was !== stamp && !window.RTK_NO_WHATSNEW) setTimeout(later, 600); }
    else if (was === null && !returning) seen(stamp);  // new here: nothing is "new"
    else if (was !== stamp && !window.RTK_NO_WHATSNEW) setTimeout(show, 400);
  }
  window.RTKWhatsNew = {open: open, releases: RELEASES, latest: latest, stamp: stamp};
  if (document.readyState === "loading") addEventListener("DOMContentLoaded", start); else start();
})();
