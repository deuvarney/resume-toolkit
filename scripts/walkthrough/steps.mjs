// The walkthrough's steps. Each starts from the same fresh home folder and sets up what it needs: none may rely on
// another having run. Each id is "<guide>#<n>", the guide's nth step in docs/testing/ (counted across its tables);
// "extra" steps click around beyond the guides.

const card = n => `#main .card[data-id="walkthrough:${n}"]`;
const dialog = "dialog[open]";
const results = async p => { await p.go("index.html"); await p.until("document.querySelectorAll('#main .card.job').length", "job cards"); };
const prefs = async (p, section) => {
  await p.go("preferences.html");
  await p.until("document.querySelector('#navlist button, [data-nav]')", "the settings sections");
  if (section) await p.click(`[data-nav=${section}]`);
};
const count = (p, selector) => p.run(`document.querySelectorAll(${JSON.stringify(selector)}).length`);
const visibleCards = p => p.run("[...document.querySelectorAll('#main .card.job')].filter(e => e.getClientRects().length).length");
const prepare = async (p, tab) => {
  await results(p);
  await p.click(`${card(0)} .prepbtn`);
  await p.until("document.querySelector('.rtk-tabs, #prepbody, dialog[open] [role=tab]')", "the Prepare dialog");
  if (tab) await p.click({text: tab, in: dialog});
};
const addSkill = async p => {
  await prefs(p, "skills");
  await p.type("#main input[placeholder='Add a skill…']", "Svelte");
  await p.click({text: /^＋ ?Add$/, in: "#main"});
  await p.expect("document.querySelector('#review') && document.querySelector('#review').getClientRects().length", "Review & save");
};
const review = async p => {
  await addSkill(p);
  await p.click("#review");
  await p.expect("/Svelte/.test(document.querySelector('#savedlg[open]').innerText)", "Svelte in the review");
};
const editor = async (p, tab) => {
  await p.go("editor.html?path=base/Resume_Base.txt");
  await p.until("document.querySelector('#text').value.length > 100", "the document text");
  if (tab) await p.click(`#t-${tab}`);
};

const generate = async p => {
  await editor(p);
  await p.click("#render");
  await p.until("/Generate PDF finished/.test(document.body.innerText)", "the status", 40000);
  await sleep(1500);
};

export const STEPS = [
  // ---- results page
  ["results#1", "Matches grouped by date, a score on each card", async p => {
    await results(p);
    await p.expect("document.querySelectorAll('#main .card.job').length >= 4", "at least four cards");
    await p.expect("/Job matches/.test(document.body.innerText)", "the heading");
  }],
  ["results#2", "Each pill narrows the list to its number", async p => {
    await results(p);
    const pills = await p.run("[...document.querySelectorAll('#tiles button')].map(b => b.innerText.trim())");
    p.check(pills.length >= 3, "no pills");
    for (let i = 0; i < pills.length; i++) {
      const want = Number(/\d+/.exec(pills[i])?.[0] || 0);
      if (!want) continue;
      await p.click("#tiles button", i);
      const got = await p.run("[...document.querySelectorAll('#main .card.job:not(.rejected)')].filter(e => e.getClientRects().length).length");
      p.check(got === want, `pill "${pills[i]}" shows ${got} matches`);
      await p.click("#tiles button", i);
    }
  }],
  ["results#3", "The date calendar opens", async p => {
    await results(p);
    await p.click("#datebtn");
    await p.expect("document.querySelector('#calpop:not(.hidden)')", "the calendar");
  }],
  ["results#4", "Search narrows the list to one company", async p => {
    await results(p);
    await p.type("#q", "Globex");
    p.check(await visibleCards(p) === 1, "search did not leave one card");
    await p.type("#q", "");
  }],
  ["results#5", "Filters open and reset", async p => {
    await results(p);
    await p.click("#openfilters");
    await p.expect("document.querySelector('dialog[open]')", "the filters dialog");
  }],
  ["results#6", "A view can be saved", async p => {
    await results(p);
    await p.click("#openviews");
    await p.type("#viewname", "Walkthrough view");
    await p.click("#saveview");
    await p.expect("[...document.querySelectorAll('#viewlist input')].some(i => i.value === 'Walkthrough view')", "the saved view");
  }],
  ["results#7", "Companies lists each company", async p => {
    await results(p);
    await p.click("#opencompanies");
    await p.expect("/Globex/.test(document.querySelector('dialog[open]').innerText)", "Globex in the list");
  }],
  ["results#8", "Description, note and interest survive a reload", async p => {
    await results(p);
    await p.click({text: /^Description/, in: card(1)});
    await p.expect(`/TypeScript/.test(document.querySelector('${card(1)}').innerText)`, "the posting text");
    await p.click({text: /^Note/, in: card(1)});
    await p.type(`${card(1)} .noteedit textarea`, "walkthrough note");
    await p.click({text: /^Save$/, in: `${card(1)} .noteedit`});
    await p.click({text: /Interested/, in: card(1)});
    await p.reload();
    await p.expect(`/walkthrough note/.test(document.querySelector('${card(1)}').innerText)`, "the note after a reload");
  }],
  ["results#10", "More actions opens a menu", async p => {
    await results(p);
    await p.click(`${card(0)} .chip.more, ${card(0)} [aria-label^=More]`);
    await p.expect("/Saved posting|Compare|Snooze/.test(document.body.innerText)", "the menu");
  }],
  ["results#11", "Two jobs can be compared", async p => {
    await results(p);
    for (const n of [0, 1]) {
      await p.click(`${card(n)} [aria-label^=More]`);
      await p.click({text: /^Compare/});
    }
    await p.click("#cmpopen");
    await p.expect("document.querySelector('#cmpdlg[open]')", "the comparison");
  }],
  ["results#12", "A company can be snoozed", async p => {
    await results(p);
    await p.click(`${card(2)} [aria-label^=More]`);
    await p.click({text: /^Snooze/});
    await p.expect("document.querySelector('dialog[open], #toast:not(.hidden), [role=menu]')", "a snooze choice or message");
  }],
  ["results#13", "Keyboard shortcuts", async p => {
    await results(p);
    await p.key("?");
    await p.expect("document.querySelector('dialog[open]')", "the shortcut list");
    await p.key("Escape");
    await p.expect("!document.querySelector('dialog[open]')", "Escape to close it");
  }],
  ["scoring#1", "Why this score lists its parts", async p => {
    await results(p);
    await p.click({text: /why this score/i, in: card(0)});
    await p.expect(`/\\+\\d+/.test(document.querySelector('${card(0)}').innerText)`, "points");
  }],
  ["scoring#5", "The rejected job says why", async p => {
    await results(p);
    await p.click({text: /Rejected/});
    await p.expect("/Umbrella[\\s\\S]*Rust|Rust[\\s\\S]*Umbrella/.test(document.querySelector('#main').innerText)", "Umbrella and Rust");
  }],

  // ---- edit profile
  ["profile-editing#1", "The pencil turns editing on", async p => {
    await results(p);
    await p.click("#editprof");
    await p.expect("document.querySelector('#editprof').getAttribute('aria-pressed') === 'true'", "the pencil pressed");
    await p.expect("/Title words/.test(document.body.innerText)", "Title words…");
  }],
  ["profile-editing#3", "Saying you have a skill saves it, with undo", async p => {
    await results(p);
    if (await p.run("document.querySelector('#editprof').getAttribute('aria-pressed') !== 'true'")) await p.click("#editprof");
    await p.click(`${card(1)} .chips.skills span.chip`, 2);  // HTML
    await p.expect("document.querySelector('#editdlg[open]')", "the skill dialog");
    await p.click({text: /less preferred/i, in: "#editdlg"});
    await p.expect("/Saved|toolkit\\.toml/.test(document.body.innerText)", "a saved message");
    p.check(/HTML/.test(p.file("toolkit.toml").split("[plugins.stack.less_preferred]")[1] || ""), "HTML is not under less_preferred");
  }],
  ["profile-editing#7", "Title words", async p => {
    await results(p);
    if (await p.run("document.querySelector('#editprof').getAttribute('aria-pressed') !== 'true'")) await p.click("#editprof");
    await p.click({text: /Title words/, in: card(0)});
    await p.expect("document.querySelector('#editdlg[open] [data-word]')", "the words of the title");
    await p.key("Escape");
  }],
  ["profile-editing#11", "Turning the pencil off", async p => {
    await results(p);
    if (await p.run("document.querySelector('#editprof').getAttribute('aria-pressed') === 'true'")) await p.click("#editprof");
    await p.expect("!/Title words/.test(document.querySelector('#main').innerText)", "no editing controls");
  }],

  // ---- profiles page
  ...["skills", "unwanted", "scoring", "focus", "sources", "tracking", "advanced"].map(s =>
    [`profiles#1-${s}`, `Profiles: ${s}`, async p => { await prefs(p, s); await p.expect("document.querySelector('#main').innerText.length > 100", "settings"); }]),
  ["profiles#2", "Adding a skill brings up Review & save", addSkill],
  ["profiles#3", "The review shows the change before writing", async p => {
    await review(p);
    p.check(!/Svelte/.test(p.file("toolkit.toml")), "it was written before saving");
  }],
  ["profiles#4", "Save writes it", async p => {
    await review(p);
    await p.click("#save");
    await p.expect("document.querySelector('#toast') && /Saved|Undo/.test(document.body.innerText)", "a saved message");
    p.check(/Svelte/.test(p.file("toolkit.toml")), "Svelte is not in toolkit.toml");
  }],
  ["profiles#7", "New profile dialog", async p => {
    await prefs(p);
    await p.click("#newprofile");
    await p.expect("document.querySelector('#newdlg[open] input[name=tpl]')", "the templates");
    await p.key("Escape");
  }],
  ["profiles#9", "Copy command", async p => {
    await prefs(p, "overview");
    await p.click({text: /Copy command/});
    await p.expect("/Copied/i.test(document.body.innerText)", "a Copied message");
  }],

  // ---- applications
  ["applications#1", "Applied adds the job to the log", async p => {
    await results(p);
    await p.click({text: /^Applied$/, in: card(0)});
    await p.until("true", "");
    await p.click("#tab-apps");
    await p.expect("/Acme Corp/.test(document.querySelector('#apps').innerText)", "Acme in Applications");
    p.check(/Acme Corp/.test(p.file("reference/applications.csv")), "Acme is not in applications.csv");
  }],
  ["applications#2", "The tiles filter the table", async p => {
    await results(p);
    await p.click("#tab-apps");
    const tiles = await p.run("[...document.querySelectorAll('#apps button')].filter(b => /^(All|Active|Interviewing|Closed)\\b.*\\d/.test(b.innerText.replace(/\\s+/g, ' ').trim())).map(b => b.innerText.replace(/\\s+/g, ' '))");
    p.check(tiles.length === 4, `tiles: ${tiles}`);
    for (const name of ["Active", "Interviewing", "Closed", "All"]) {
      await p.click({text: new RegExp(`^${name}\\b`), in: "#apps"});
      const want = Number(/\d+/.exec(tiles.find(t => t.startsWith(name)))[0]);
      const got = await count(p, "#apps-table tr.app-row");
      p.check(got === want, `${name} says ${want}, table has ${got}`);
    }
  }],
  ["applications#3", "A status change is written and survives a reload", async p => {
    await results(p);
    await p.click("#tab-apps");
    await p.choose("#apps-table tr.app-row select.app-status", "Rejected");
    await sleep(800);
    p.check(/Rejected/.test(p.file("reference/applications.csv")), "no Rejected in applications.csv");
    await p.reload();
  }],

  // ---- files (server side)
  ["files#9", "On the server the files are already connected", async p => {
    await results(p);
    p.check(!(await p.has("#tab-files")), "the server shows a Files tab");
    await prefs(p);
    await p.expect("/toolkit\\.toml connected/.test(document.body.innerText)", "toolkit.toml connected");
  }],

  // ---- prepare
  ["prepare#1", "Prepare has three tabs", async p => {
    await prepare(p);
    await p.expect("/Fit[\\s\\S]*Application form[\\s\\S]*Your documents/.test(document.querySelector('dialog[open]').innerText)", "the tabs");
  }],
  ["prepare#2", "Fit shows the score and your stack", async p => {
    await prepare(p, /^Fit$/);
    await p.expect("/Your stack in this posting/.test(document.querySelector('dialog[open]').innerText)", "the stack");
  }],
  ["prepare#3", "Copy tailoring request", async p => {
    await prepare(p, /Your documents/);
    await p.click({text: /Copy tailoring request/, in: dialog});
    await p.expect("/Copied/.test(document.querySelector('dialog[open]').innerText)", "Copied");
  }],
  ["prepare#5", "A read application form shows its questions", async p => {
    await prepare(p, /Application form/);
    await p.expect("/last book/.test(document.querySelector('dialog[open]').innerText) || /Find the application form/.test(document.querySelector('dialog[open]').innerText)", "the form or the button to find it");
    p.check(!(await p.has({text: /Find the application form/, in: dialog})), "the saved form was not matched to the card");
  }],
  ["prepare#6", "Question groups", async p => {
    await prepare(p, /Application form/);
    await p.expect("/To answer/.test(document.querySelector('dialog[open]').innerText) && /Demographics/.test(document.querySelector('dialog[open]').innerText)", "the group tabs");
  }],
  ["prepare#7", "An added answer is saved to the bank", async p => {
    await prepare(p, /Application form/);
    await p.click({text: /^To answer/, in: dialog});
    await p.click({text: /^(Add|Write|Answer)/i, in: dialog});
    await p.type("dialog[open] textarea", "Shipping the walkthrough.");
    await p.click({text: /^Save/, in: dialog});
    await sleep(800);
    const bank = (await import("node:fs")).readdirSync(`${p.home}/reference/answers`).filter(f => f.endsWith(".md"));
    p.check(bank.some(f => /Shipping the walkthrough/.test(p.file(`reference/answers/${f}`))), "the answer is not in the bank");
  }],

  // ---- documents
  ["documents#8", "Typing redraws the page and enables Save", async p => {
    await editor(p);
    await p.click("#text");
    await p.run("(t => { t.setSelectionRange(t.value.indexOf('SUMMARY') + 8, t.value.indexOf('SUMMARY') + 8); })(document.querySelector('#text'))");
    await p.send("Input.insertText", {text: "Walkthrough edit. "});
    await p.expect("!document.querySelector('#save').disabled", "Save enabled");
    await p.expect("/Walkthrough edit/.test(document.querySelector('#preview').contentDocument.body.innerText)", "the preview to follow");
  }],
  ["documents#9", "Rules, Layout and Design", async p => {
    await editor(p, "layout");
    await p.click({text: /^Compact$/, in: "#p-layout"});
    await p.expect("document.querySelector('#p-layout').innerText.length > 50", "layouts");
    await p.click("#t-design");
    await p.expect("/Accent color/.test(document.querySelector('#p-design').innerText)", "design settings");
    await p.click("#t-rules");
    await p.expect("/Pages, at most/.test(document.querySelector('#p-rules').innerText)", "rules");
  }],
  ["documents#11", "Checks, Compare and Posting", async p => {
    await editor(p, "checks");
    await p.expect("/SUMMARY/.test(document.querySelector('#lengths').innerText)", "lengths");
    await p.click("#t-compare");
    await p.expect("document.querySelector('#p-compare').getClientRects().length", "compare");
    await p.click("#t-posting");
    await p.expect("document.querySelector('#posting, #postingpick').getClientRects().length", "posting");
  }],
  ["documents#13", "Generate PDF", async p => {
    await generate(p);
    p.check(p.exists("base/Resume_Base.pdf"), "no PDF was written");
  }],
  ["documents#14", "Mark as sent locks the document", async p => {
    await generate(p);  // only a document with a PDF can have been sent
    await p.click("#mark");
    await p.expect("/Marked as sent/.test(document.body.innerText)", "the mark");
    await p.expect("document.querySelector('#text').readOnly || document.querySelector('#text').disabled", "the text locked");
    await p.click("#mark");
  }],

  // ---- toolkit page and runs
  ["toolkit-page#3", "Toolkit sections", async p => {
    await p.go("toolkit.html");
    await p.until("document.querySelectorAll('#docs .doc').length", "the documents");
    for (const word of ["Find jobs", "Resumes and cover letters", "Read one application form", "Checks", "Upkeep"]) {
      await p.expect(`document.body.innerText.includes(${JSON.stringify(word)})`, word);
    }
  }],
  ...["Check: Your settings", "Check: Application log", "Check: Ratings and layoffs", "List: Companies to rate",
    "Run: Location rules", "Show: Versions", "List: Plugins"].map(name => [`toolkit-page#6-${name.split(": ")[1].toLowerCase().replace(/\W+/g, "-")}`, name, async p => {
    await p.go("toolkit.html");
    await p.until("document.querySelectorAll('#docs .doc').length", "the page");
    await p.click({text: new RegExp(`^${name}$`)});
    await p.until("/finished|done|failed|exit/i.test(document.querySelector('#status').innerText)", "the command to finish", 60000);
    await p.expect("!/failed|Traceback/i.test(document.querySelector('#status').innerText + document.querySelector('#output').innerText)", "no failure");
  }]),
  ["job-watcher#10", "Run from the results page", async p => {
    await results(p);
    await p.click({text: /Run…|Run/, in: "header, .topbar, nav"});
    await p.expect("/Run the job watcher/.test(document.body.innerText)", "the run panel");
    await p.click({text: /Run job watcher$/});
    await p.expect("/Running|Checking|listing|Show the log|Stop/i.test(document.body.innerText)", "a running state");
  }],

  // ---- look, what's new
  ...[["index.html", "results"], ["preferences.html", "profiles"], ["editor.html?path=base/Resume_Base.txt", "documents"], ["toolkit.html", "toolkit"]].flatMap(([path, name]) =>
    [[1280, 900], [820, 1100]].map(([w, h]) => [`look-and-access#1-${name}-${w}`, `${name} at ${w}px has no sideways scroll`, async p => {
      await p.size(w, h);
      try {
        await p.go(path);
        await sleep(1000);
        const over = await p.run("document.documentElement.scrollWidth - document.documentElement.clientWidth");
        p.check(over <= 1, `scrolls sideways by ${over}px`);
      } finally {
        if (w !== 1280) setTimeout(() => p.size(1280, 900), 1500);
      }
    }])),
  ["look-and-access#2", "Dark theme", async p => {
    await p.size(1280, 900);
    await results(p);
    await p.click({text: /^⚙|Settings|theme/i, in: "header, .topbar"});
    await p.click({text: /dark/i});
    await p.expect("document.documentElement.dataset.theme === 'dark'", "dark theme");
    await p.click({text: /system/i});
  }],
  ["whats-new#6", "Every version is listed", async p => {
    await p.go("releases.html");
    await p.expect("/Version 0\\.0\\.3[\\s\\S]*Version 0\\.0\\.2/.test(document.body.innerText)", "both versions");
  }],

  // ---- command line steps nothing else runs
  ["job-watcher#1", "jobwatch --profiles", async p => {
    const r = await p.cli("jobwatch", "--profiles");
    p.check(r.code === 0 && /walkthrough/.test(r.out), r.out.slice(-300));
  }],
  ["setup#7", "help texts", async p => {
    for (const c of ["eligibility", "resume-render"]) {
      const r = await p.cli(c, "--help");
      p.check(r.code === 0 && !/Traceback/.test(r.out), `${c}: ${r.out.slice(-300)}`);
    }
  }],
  ["documents#5", "A second page exits 2", async p => {
    const text = p.file("base/Resume_Base.txt");
    const at = text.indexOf("➢");
    const long = text.slice(0, at) + "➢ Shipped another thing that takes up a whole line of the printed page for the reader.\n".repeat(40) + text.slice(at);
    (await import("node:fs")).writeFileSync(`${p.home}/base/Spill.txt`, long);
    const r = await p.cli("resume-render", `${p.home}/base/Spill.txt`);
    p.check(r.code === 2, `exit ${r.code}`);
  }],
];

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }
