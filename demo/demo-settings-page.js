// The Settings page (settings.html): the guide ("Next steps": show it, reset it) and a reset for everything the visitor
// changed in the demo. The theme switch is static markup in the page (shared.js draws it).
// Text is only ever put in with textContent, never as HTML.
(function () {
  "use strict";
  var demo = window.JOBWATCH_DEMO;
  if (!demo) return;
  // this script comes before demo.js in the page, so the helper is looked up when it is used, not at load
  var el = function () { return demo.el.apply(null, arguments); };
  var $ = function (id) { return document.getElementById(id); };
  var plural = function (n, w) { return n + " " + w + (n === 1 ? "" : "s"); };
  var toastTimer = null;
  function toast(msg) {
    var t = $("ans-toast");
    t.textContent = msg; t.classList.add("show");
    clearTimeout(toastTimer); toastTimer = setTimeout(function () { t.classList.remove("show"); }, 3500);
    if (demo.activity) demo.activity.add(msg);
  }

  // A two-step button: the first click asks, the second does it. The question names what will be lost.
  function confirmButton(label, question, go, attrs) {
    var box = el("span", {class: "set-ask"}), open = false;
    var draw = function () {
      var main = el("button", {type: "button", class: "btn sm"}, label);
      main.setAttribute("data-ask", attrs || "");
      if (!open) { main.addEventListener("click", function () { open = true; draw(); }); box.replaceChildren(main); return; }
      var yes = el("button", {type: "button", class: "btn primary sm", "data-confirm": attrs || ""}, "Yes, " + label.replace(/…$/, "").replace(/^Reset/, "reset"));
      var no = el("button", {type: "button", class: "btn quiet sm", "data-cancel": attrs || ""}, "Cancel");
      yes.addEventListener("click", function () { open = false; go(); draw(); });
      no.addEventListener("click", function () { open = false; draw(); });
      box.replaceChildren(el("span", {class: "set-question", role: "alert"}, question), yes, no);
    };
    draw();
    return box;
  }

  // everything the visitor changed: the pretend disk, the saved marks and notes, the guide, the theme
  function resetEverything() {
    try { demo.files.reset(); } catch (e) { /* no disk yet */ }
    try { for (var i = localStorage.length - 1; i >= 0; i--) localStorage.removeItem(localStorage.key(i)); } catch (e) { /* none */ }
    try { indexedDB.deleteDatabase("jobwatch-files"); } catch (e) { /* none */ }
    (demo.goHome || function () { location.href = "index.html"; })();
  }

  function guideCard(state) {
    var summary = state.open + " to do · " + state.done + " done · " + state.setAside + " set aside";
    var show = el("input", {type: "checkbox", id: "set-next-show", checked: state.hidden ? null : "", "aria-describedby": "set-next-show-d"});
    show.addEventListener("change", function () { demo.setNextHidden(!show.checked); toast(show.checked ? "The Next steps button is shown" : "The Next steps button is hidden"); });
    var openList = el("button", {type: "button", class: "btn sm", id: "set-next-open"}, "Open the list");
    openList.addEventListener("click", function () { if (demo.openNext) demo.openNext(); });
    return el("section", {class: "ans-card set-card", "data-set": "next", "aria-labelledby": "set-next-h"},
      el("div", {class: "ans-head"}, el("h3", {id: "set-next-h"}, "What to do next")),
      el("div", {class: "set-row"}, el("div", {class: "set-text"}, el("label", {for: "set-next-show"}, el("strong", {}, "Show the Next steps button")),
        el("p", {id: "set-next-show-d"}, "The button in the banner that opens a short list of what to do next.")), show),
      el("div", {class: "set-row"}, el("div", {class: "set-text"}, el("strong", {}, "Your list"), el("p", {id: "set-next-summary"}, summary)),
        el("span", {class: "set-actions"}, openList,
          confirmButton("Reset the list…", "Forget what is done and set aside, and show the tour again?", function () {
            demo.resetGuide().then(function () { toast("The list is reset"); start(); });
          }, "list"))));
  }
  function welcomeCard() {
    var again = el("button", {type: "button", class: "btn sm", id: "set-welcome"}, "Show the welcome");
    again.addEventListener("click", function () { if (demo.showWelcome) demo.showWelcome(); });
    return el("section", {class: "ans-card set-card", "data-set": "welcome", "aria-labelledby": "set-welcome-h"},
      el("div", {class: "ans-head"}, el("h3", {id: "set-welcome-h"}, "Welcome and how it works")),
      el("div", {class: "set-row"}, el("div", {class: "set-text"}, el("strong", {}, "The welcome walkthrough"),
        el("p", {}, "What the project is for, in short animated steps, with a preview of what is coming. It opened on your first visit.")), again),
      el("div", {class: "set-row"}, el("div", {class: "set-text"}, el("strong", {}, "For developers"),
        el("p", {}, "Architecture, workflows, diagrams and what is coming.")),
        el("a", {class: "btn sm", href: "engineering.html"}, "Engineering page")));
  }
  function newsCard() {
    var open = el("button", {type: "button", class: "btn sm", id: "set-whatsnew"}, "What's new");
    open.addEventListener("click", function () {
      if (window.RTKWhatsNew) return window.RTKWhatsNew.open();
      var tag = document.createElement("script");
      tag.src = "whats-new.js";
      tag.onload = function () { window.RTKWhatsNew.open(); };
      document.head.append(tag);
    });
    return el("section", {class: "ans-card set-card", "data-set": "whatsnew", "aria-labelledby": "set-whatsnew-h"},
      el("div", {class: "ans-head"}, el("h3", {id: "set-whatsnew-h"}, "What's new")),
      el("div", {class: "set-row"}, el("div", {class: "set-text"}, el("strong", {}, "This version"),
        el("p", {}, "A short slideshow of what was added, with pictures.")), open));
  }
  function dataCard() {
    return el("section", {class: "ans-card set-card", "data-set": "data", "aria-labelledby": "set-data-h"},
      el("div", {class: "ans-head"}, el("h3", {id: "set-data-h"}, "Your changes")),
      el("div", {class: "set-row"}, el("div", {class: "set-text"}, el("strong", {}, "Start over"),
        el("p", {}, "Answers you edited, files you connected, marks, notes and settings are all kept in this browser only. This clears them and takes you back to the start.")),
        confirmButton("Reset the demo…", "Clear every change you made in this browser, including your answers?", resetEverything, "demo")));
  }
  function render(state) {
    var main = $("set-main");
    main.querySelectorAll('[data-set="welcome"], [data-set="next"], [data-set="data"]').forEach(function (n) { n.remove(); });
    main.append(welcomeCard(), newsCard(), guideCard(state), dataCard());
  }
  function start() { demo.guideState().then(render); }
  function init() { if (demo.guideState) start(); else setTimeout(init, 50); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
