// The demo's welcome dialog: what the project is for, and an animated walkthrough of what it does. It opens by
// itself on a visitor's first page of the demo, and again from Settings ("Show the welcome"); "Reset the demo"
// forgets that it was seen. The walkthrough plays once, can be paused and stepped through, and does not play by
// itself for people who ask for reduced motion (each scene then shows its finished picture).
(function () {
  "use strict";
  var demo = window.JOBWATCH_DEMO;
  if (!demo || !demo.el) return;
  var el = demo.el;
  var SEEN = "jobwatch.demo.welcomed";

  // ---- the scenes. Each draws a picture (decorative: the caption says the same in words) out of fresh elements,
  // so its animations start over every time it is shown.
  var at = function (node, delay, extra) { node.style.setProperty("--d", delay + "s"); if (extra) node.style.cssText += extra; return node; };
  var div = function (cls, text) { return el("div", {class: cls}, text); };
  var mini = function (title, company) { return el("div", {class: "wm-card"}, el("b", {}, title), el("small", {}, company)); };

  function gather() {
    var stage = div("wm-scene wm-gather");
    ["Greenhouse", "Ashby", "Lever"].forEach(function (name, i) {
      stage.append(at(div("wm-source", name), i * 0.15, "--row:" + i));
    });
    [["Staff Engineer", "Acme"], ["Frontend Engineer", "Globex"], ["Platform Engineer", "Initech"], ["Product Engineer", "Umbrella"],
      ["Data Engineer", "Hooli"], ["Senior Engineer", "Stark"]].forEach(function (job, i) {
      stage.append(at(el("div", {class: "wm-fly"}, mini(job[0], job[1])), 0.5 + i * 0.45, "--row:" + (i % 3) + ";--slot:" + i));
    });
    stage.append(at(div("wm-inbox-label", "Today's new postings"), 0.3));
    return stage;
  }

  function filter() {
    var stage = div("wm-scene wm-filter");
    ["Title", "Location", "Stack"].forEach(function (name, i) { stage.append(at(div("wm-gate", name), i * 0.15, "--col:" + i)); });
    [["Staff Engineer", -1, ""], ["Sales Lead", 0, "not an engineering title"], ["Platform Engineer", -1, ""],
      ["On-site Developer", 1, "not remote in the US"], ["Java Architect", 2, "needs a stack you lack"]].forEach(function (job, i) {
      var out = job[1] >= 0;
      var run = el("div", {class: "wm-run " + (out ? "wm-drop" : "wm-pass")}, el("span", {class: "wm-pill"}, job[0]),
        out ? el("span", {class: "wm-why"}, job[2]) : el("span", {class: "wm-ok"}, "✓"));
      stage.append(at(run, 0.5 + i * 0.7, "--row:" + i + ";--stop:" + (out ? job[1] : 3)));
    });
    return stage;
  }

  function score() {
    var stage = div("wm-scene wm-score");
    var svgNS = "http://www.w3.org/2000/svg", svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", "0 0 120 120");
    ["wm-track", "wm-arc"].forEach(function (cls) {
      var c = document.createElementNS(svgNS, "circle");
      c.setAttribute("cx", "60"); c.setAttribute("cy", "60"); c.setAttribute("r", "50"); c.setAttribute("class", cls);
      svg.append(c);
    });
    stage.append(el("div", {class: "wm-ring"}, svg, el("div", {class: "wm-num"}, at(div("wm-num-v", ""), 0.3), el("small", {}, "fit score"))));
    var why = el("ul", {class: "wm-reasons"});
    [["+40", "your stack is in the posting"], ["+20", "pay range at your level"], ["+17", "title matches your level"], ["+15", "fully remote, posted today"], ["−6", "asks for travel"]].forEach(function (r, i) {
      why.append(at(el("li", {class: r[0][0] === "+" ? "plus" : "minus"}, el("b", {}, r[0]), " " + r[1]), 0.5 + i * 0.5));
    });
    stage.append(why);
    return stage;
  }

  function prepare() {
    var stage = div("wm-scene wm-prepare");
    var paper = at(el("div", {class: "wm-paper wm-resume"}, el("b", {}, "Resume"), div("wm-head")), 0.1);
    [88, 72, 94, 64, 80, 90, 58].forEach(function (w, i) {
      paper.append(at(div("wm-line" + (i === 2 ? " wm-star" : "")), 0.4 + i * 0.22, "--w:" + w + "%"));
    });
    paper.append(at(div("wm-stamp", "1 page ✓"), 2.4));
    var letter = at(el("div", {class: "wm-paper wm-letter"}, el("b", {}, "Cover letter"), [92, 85, 70, 88, 40].map(function (w, i) {
      return at(div("wm-line"), 1.4 + i * 0.2, "--w:" + w + "%");
    })), 1.2);
    var answers = at(el("div", {class: "wm-paper wm-answers"}, el("b", {}, "Form answers"),
      ["Why this company?", "Start date?", "Work authorization?"].map(function (q, i) {
        return at(el("div", {class: "wm-q"}, el("span", {}, q), el("i", {}, "✓")), 2.4 + i * 0.35);
      })), 2.1);
    stage.append(paper, letter, answers);
    return stage;
  }

  function track() {
    var stage = div("wm-scene wm-track-scene");
    var board = div("wm-board");
    ["Applied", "Interview", "Offer"].forEach(function (name, i) {
      board.append(at(el("div", {class: "wm-col"}, el("b", {}, name), div("wm-slot")), i * 0.12));
    });
    board.append(at(el("div", {class: "wm-mover"}, mini("Staff Engineer", "Acme")), 0.5));
    stage.append(board, at(el("div", {class: "wm-toast"}, el("span", {class: "wm-bell"}, "🔔"), " Follow up with Globex: no reply in 14 days"), 1.6),
      at(div("wm-local", "🔒 Your files live on your own computer"), 2.6));
    return stage;
  }

  function agent() {
    var stage = div("wm-scene wm-agent");
    var chat = div("wm-chat");
    [["you", "I want my next job to be a platform role. Set me up."],
      ["ai", "Made a “Platform” profile: infrastructure titles score higher."],
      ["ai", "Raised your pay floor and dropped on-call-heavy roles down the list."],
      ["you", "Now tailor my resume for the top match."]].forEach(function (m, i) {
      chat.append(at(div("wm-msg " + m[0], m[1]), 0.3 + i * 0.9));
    });
    var panel = at(el("div", {class: "wm-paper wm-tune"}, el("b", {}, "Profile: platform"),
      [["Platform titles", 82], ["Your stack", 68], ["Pay", 56], ["On-call", 18]].map(function (s, i) {
        return el("div", {class: "wm-slider"}, el("span", {}, s[0]), at(el("i", {}), 1.2 + i * 0.35, "--w:" + s[1] + "%"));
      }), at(div("wm-stamp", "You approve ✓"), 3.4)), 1);
    stage.append(chat, panel);
    return stage;
  }

  function interview() {
    var stage = div("wm-scene wm-interview");
    stage.append(at(div("wm-msg ai wm-question", "Likely question: “Tell us about a system you made more reliable.”"), 0.3),
      at(el("div", {class: "wm-paper wm-story"}, el("b", {}, "Your story that fits"), div("", "Export service: failures from 3% to under 0.5%")), 1.3),
      at(el("div", {class: "wm-timer"}, el("i", {}), el("span", {}, "2:00 practice")), 2.2));
    return stage;
  }

  function insights() {
    var stage = div("wm-scene wm-insights");
    var chart = el("div", {class: "wm-chart"}, el("b", {}, "Replies by kind of role"));
    [["Platform", 74], ["Full stack", 52], ["Frontend", 33], ["Data", 18]].forEach(function (r, i) {
      chart.append(el("div", {class: "wm-bar"}, el("span", {}, r[0]), at(el("i", {}), 0.4 + i * 0.3, "--w:" + r[1] + "%")));
    });
    stage.append(chart, at(div("wm-toast wm-tip", "💡 Learning Kubernetes would open 14 more matches"), 2));
    return stage;
  }

  function inbox() {
    var stage = div("wm-scene wm-inbox");
    stage.append(at(div("wm-envelope", "✉️"), 0.2),
      at(el("div", {class: "wm-paper wm-mail"}, el("b", {}, "Acme"), div("", "“Can you talk on Tuesday?”")), 1.1),
      at(el("div", {class: "wm-change"}, el("span", {class: "wm-old"}, "Applied"), " → ", el("b", {}, "Interview, Tue"),
        el("span", {class: "wm-approve"}, "Approve")), 2.1));
    return stage;
  }

  function alerts() {
    var stage = div("wm-scene wm-alerts");
    var phone = div("wm-phone");
    [["🔔 3 new matches above 80", "Platform profile"], ["⏰ Follow up today", "Globex, 14 days"], ["📅 Interview tomorrow", "Practice the 3 likely questions"]].forEach(function (n, i) {
      phone.append(at(el("div", {class: "wm-card"}, el("b", {}, n[0]), el("small", {}, n[1])), 0.4 + i * 0.7));
    });
    stage.append(phone);
    return stage;
  }

  // `soon` marks a scene about something that is not built yet (the issue that tracks it): it says so on the picture.
  var SCENES = [
    {name: "Find", draw: gather, title: "1. It reads the job boards for you",
      text: "A run asks public job feeds for new postings and remembers what you have already seen, so a job only shows up once."},
    {name: "Filter", draw: filter, title: "2. It drops what would never work",
      text: "Checks remove the wrong titles, places you can't be hired and stacks you don't have. You write the rules."},
    {name: "Score", draw: score, title: "3. It ranks the rest and says why",
      text: "Every job gets a 0 to 100 fit score, and every point of it is listed, so you know what moved it up or down."},
    {name: "Your AI", draw: agent, title: "4. Bring your own AI agent",
      text: "Point a coding agent at the project and tell it the job you want next. It can build a profile, tune the scoring and tailor your documents, and you approve the changes. What the agent reads goes wherever that agent runs."},
    {name: "Prepare", draw: prepare, title: "5. It helps you prepare a true, one-page application",
      text: "A tailored resume and cover letter from facts you have confirmed, checked to fit one page, plus answers to the form's questions. You press submit."},
    {name: "Track", draw: track, title: "6. It keeps track of where you applied",
      text: "A log with statuses and follow-up reminders, in plain files on your own machine."},
    {name: "Interview prep", draw: interview, soon: "#114", title: "Coming later: practice for the interview",
      text: "Likely questions from the posting, each matched to one of your own true stories."},
    {name: "Insights", draw: insights, soon: "#31", title: "Coming later: learn from your search",
      text: "Which kinds of role answer you, and which skill would open the most doors."},
    {name: "Inbox", draw: inbox, soon: "#115", title: "Coming later: statuses that keep themselves",
      text: "An opt-in reader spots a reply or an invite and proposes the change. Nothing is written until you approve it."},
    {name: "Alerts", draw: alerts, soon: "#110", title: "Coming later: a nudge when it matters",
      text: "Strong new matches, follow-ups and interview reminders, quiet unless you turn them on."},
    {name: "Local AI", draw: agent, soon: "#116", title: "Coming later: guided setup, even fully local",
      text: "A step by step way to connect an agent, including a model that runs entirely on your own machine."}
  ];

  // ---- the dialog
  var reduced = function () { return !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches); };
  var dlg = null;

  function open() {
    if (dlg && dlg.open) return;
    if (dlg) dlg.remove();  // closed a moment ago, its close event not here yet
    try { localStorage.setItem(SEEN, "true"); } catch (e) { /* storage blocked: it shows again next time */ }
    var sceneMs = demo.welcomeMs || 6500;
    var i = 0, playing = !reduced(), timer = null, left = sceneMs, since = 0;
    var stage = el("div", {class: "wm-stage", "aria-hidden": "true"});
    var heading = el("h3", {class: "wm-title"}), text = el("p", {class: "wm-text"});
    var caption = el("div", {class: "wm-caption", "aria-live": "polite"}, heading, text);
    var dots = el("div", {class: "wm-dots", role: "group", "aria-label": "Walkthrough steps: available now"});
    var later = el("div", {class: "wm-dots wm-later", role: "group", "aria-label": "Walkthrough steps: coming later"},
      el("span", {class: "wm-later-label"}, "Coming later"));
    var allDots = [];
    var play = el("button", {type: "button", class: "btn sm", id: "wm-play"});
    var prev = el("button", {type: "button", class: "btn sm", id: "wm-prev"}, "Back");
    var next = el("button", {type: "button", class: "btn sm", id: "wm-next"}, "Next");
    var bar = el("div", {class: "wm-progress", "aria-hidden": "true"}, el("span", {}));
    SCENES.forEach(function (s, k) {
      var dot = el("button", {type: "button", class: "wm-dot"}, s.name);
      dot.addEventListener("click", function () { stop(); show(k); });
      (s.soon ? later : dots).append(dot);
      allDots.push(dot);
    });

    function label() {
      var done = i === SCENES.length - 1 && !playing;
      play.textContent = playing ? "Pause" : done ? "Replay" : "Play";
      box.classList.toggle("wm-paused", !playing && !reduced() && left < sceneMs && !done);
    }
    function arm() {
      clearTimeout(timer);
      since = Date.now();
      timer = setTimeout(function () {
        if (i < SCENES.length - 1) show(i + 1);
        else { playing = false; left = sceneMs; label(); }
      }, left);
    }
    function show(k) {
      i = k; left = sceneMs;
      var s = SCENES[k];
      stage.replaceChildren(s.draw());
      if (s.soon) stage.append(div("wm-soon", "Preview · not built yet · " + s.soon));
      heading.textContent = s.title; text.textContent = s.text;
      allDots.forEach(function (d, n) {
        if (n === k) d.setAttribute("aria-current", "step"); else d.removeAttribute("aria-current");
      });
      prev.disabled = k === 0; next.disabled = k === SCENES.length - 1;
      var fill = el("span", {});
      fill.style.animationDuration = sceneMs + "ms";
      bar.replaceChildren(fill);
      bar.classList.toggle("on", playing);
      if (playing) arm(); else clearTimeout(timer);
      label();
    }
    function stop() { playing = false; clearTimeout(timer); bar.classList.remove("on"); label(); }
    play.addEventListener("click", function () {
      if (playing) {  // pause where it is
        playing = false; clearTimeout(timer); left = Math.max(300, left - (Date.now() - since)); label();
        return;
      }
      playing = true;
      if (box.classList.contains("wm-paused")) { bar.classList.add("on"); arm(); label(); }
      else show(i === SCENES.length - 1 ? 0 : i);
    });
    prev.addEventListener("click", function () { stop(); show(i - 1); });
    next.addEventListener("click", function () { stop(); show(i + 1); });

    var x = el("button", {type: "button", class: "x", "aria-label": "Close the welcome"}, "✕");
    var tour = el("button", {type: "button", class: "btn", id: "wm-tour"}, "Take the page tour");
    var go = el("button", {type: "button", class: "btn primary", id: "wm-go", autofocus: ""}, "Explore the demo");
    var box = el("dialog", {class: "wide", id: "demo-welcome", "aria-labelledby": "wm-h"},
      el("div", {class: "dlg-head"}, el("h2", {id: "wm-h"}, "Welcome to Resume Toolkit"), x),
      el("div", {class: "dlg-body"},
        el("p", {class: "wm-lead"}, "A job search assistant you run yourself: it finds remote software jobs worth applying to, explains why, and helps you prepare each application, with your own AI agent if you like. This demo uses a made-up person, so click anything."),
        stage, bar, caption,
        el("div", {class: "wm-controls"}, el("div", {class: "wm-nav"}, dots, later), el("span", {class: "wm-buttons"}, prev, play, next)),
        el("p", {class: "wm-dev"}, "Technical? ", el("a", {href: "engineering.html"}, "See how it is built"), ": architecture, workflows and what is coming.")),
      el("div", {class: "dlg-foot"}, el("span", {class: "small muted"}, "You can open this again from Settings (⚙)."), el("span", {class: "spacer"}), tour, go));
    dlg = box;
    x.addEventListener("click", function () { box.close(); });
    go.addEventListener("click", function () { box.close(); });
    function discard() {
      clearTimeout(timer);
      box.remove();
      if (dlg === box) dlg = null;
    }
    // not left to the close event: Chrome sends that with a frame, which a headless test browser may never draw
    tour.addEventListener("click", function () {
      box.close();
      discard();
      setTimeout(function () { if (demo.tourThisPage) demo.tourThisPage(); });
    });
    box.addEventListener("close", discard);
    document.body.append(box);
    show(0);
    box.showModal();
  }

  demo.showWelcome = open;
  var seen = false;
  try { seen = !!localStorage.getItem(SEEN); } catch (e) { /* storage blocked */ }
  // A link that opens Prepare or a tour has already chosen what to show, and a link straight to the engineering
  // page is for someone who came to read it: the welcome then waits for their first visit to another page.
  if (!seen && !/[?&](prepare|tour)=1/.test(location.search) && document.body.getAttribute("data-page") !== "engineering") open();
})();
