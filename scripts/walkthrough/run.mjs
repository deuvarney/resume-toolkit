// The visual walkthrough (make walkthrough): does the testing guide's browser steps in real Chrome with real mouse
// and keyboard events, screenshots each one and writes an HTML report. Unlike the page tests, a button hidden under
// something else fails here. Opt-in: nothing else runs it. Made-up data only, on a throwaway home folder.
//
//   node --experimental-websocket scripts/walkthrough/run.mjs [--only results,prepare] [--out walkthrough-out]
//
// A step is named after its row in docs/testing/<guide>.md: "results#6". A screenshot shows what happened; whether it
// looks right is for you to judge.

import {execFileSync, spawn} from "node:child_process";
import {existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync} from "node:fs";
import {tmpdir} from "node:os";
import {dirname, join, resolve} from "node:path";
import {fileURLToPath} from "node:url";
import {STEPS} from "./steps.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const arg = (name, fallback) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : fallback;
};
const OUT = resolve(arg("out", join(ROOT, "walkthrough-out")));
const ONLY = arg("only", "").split(",").filter(Boolean);
const CHROME = [process.env.CHROME, "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome"]
  .find(p => p && existsSync(p));
const sleep = ms => new Promise(r => setTimeout(r, ms));

if (!CHROME) throw new Error("Chrome not found: set CHROME to its path");
rmSync(OUT, {recursive: true, force: true});
mkdirSync(join(OUT, "shots"), {recursive: true});
const work = mkdtempSync(join(tmpdir(), "rtk-walk-"));
const home = join(work, "home");
console.log("preparing a throwaway home folder…");
execFileSync("python3", [join(HERE, "prepare.py"), home], {stdio: "inherit"});

const env = {...process.env, RESUME_TOOLKIT_HOME: home, PYTHONUNBUFFERED: "1", WALKTHROUGH_DELAY: "1.5"};
const server = spawn("uv", ["run", "--quiet", "toolkit-server", "--port", "0", "--no-open"], {cwd: ROOT, env, detached: true});
const chrome = spawn(CHROME, ["--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
  ...(process.env.CI ? ["--no-sandbox"] : []), "--force-prefers-no-reduced-motion", "--remote-debugging-port=0",
  `--user-data-dir=${join(work, "chrome")}`, "--window-size=1280,900", "about:blank"], {stdio: ["ignore", "ignore", "pipe"]});

const seen = (stream, pattern, what) => new Promise((done, fail) => {
  let text = "";
  const timer = setTimeout(() => fail(new Error(`${what} did not start:\n${text}`)), 60000);
  stream.on("data", d => { text += d; const m = pattern.exec(text); if (m) { clearTimeout(timer); done(m[1]); } });
});

let ws, nextId = 0, problems = [];
const waiting = new Map();
const send = (method, params = {}) => new Promise((done, fail) => {
  waiting.set(++nextId, {done, fail});
  ws.send(JSON.stringify({id: nextId, method, params}));
});

async function connect() {
  const port = await seen(chrome.stderr, /ws:\/\/127\.0\.0\.1:(\d+)/, "Chrome");
  const target = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(t => t.type === "page");
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise(r => ws.addEventListener("open", r));
  ws.addEventListener("message", e => {
    const m = JSON.parse(e.data);
    if (m.method === "Runtime.exceptionThrown") {
      problems.push(m.params.exceptionDetails.exception?.description?.split("\n")[0] || m.params.exceptionDetails.text);
    }
    if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") {
      problems.push(m.params.args.map(a => a.value ?? a.description).join(" ").slice(0, 200));
    }
    if (m.method === "Log.entryAdded" && m.params.entry.level === "error") {
      problems.push(`${m.params.entry.text} ${m.params.entry.url || ""}`.replace(/key=[\w-]+/, "key=…").slice(0, 200));
    }
    if (m.method === "Page.javascriptDialogOpening") send("Page.handleJavaScriptDialog", {accept: true});
    const w = waiting.get(m.id);
    if (w) { waiting.delete(m.id); m.error ? w.fail(new Error(m.error.message)) : w.done(m.result); }
  });
  await send("Runtime.enable");
  await send("Page.enable");
  await send("Log.enable");
}

// What a step may use. Selectors are CSS; {text: /regex/, in: "css"} finds a visible control by its words.
function driver(origin) {
  const page = {
    home, origin,
    async run(expression) {
      const r = await send("Runtime.evaluate", {expression, returnByValue: true, awaitPromise: true});
      if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description?.split("\n")[0] || "script error");
      return r.result.value;
    },
    async go(path) {
      page.browsed = true;
      await send("Page.navigate", {url: `${origin}/${path}`});
      await sleep(300);
      await page.until("document.readyState === 'complete'", "the page to load");
      await sleep(500);
    },
    async reload() { await send("Page.reload"); await sleep(1200); },
    async until(expression, what, ms = 8000) {
      const end = Date.now() + ms;
      for (;;) {
        try { if (await page.run(`Boolean(${expression})`)) return; } catch (e) { /* between pages */ }
        if (Date.now() > end) throw new Error(`timed out waiting for ${what}`);
        await sleep(150);
      }
    },
    async expect(expression, what) {
      try { await page.until(expression, what, 4000); } catch (e) { throw new Error(`expected ${what}`); }
    },
    js: target => typeof target === "string" ? `[...document.querySelectorAll(${JSON.stringify(target)})]`
      : `[...document.querySelectorAll(${JSON.stringify((target.in ? target.in + " " : "") + "button,a,[role=tab],[role^=menuitem],summary,label,input[type=button]")})]
         .filter(e => ${target.text}.test((e.getAttribute("aria-label") || e.innerText || e.value || e.title || "").replace(/\\s+/g, " ").trim()))`,
    visible: target => `${page.js(target)}.filter(e => e.getClientRects().length && e.checkVisibility({visibilityProperty: true}))`,
    async has(target) { return page.run(`${page.visible(target)}.length > 0`); },
    async point(target, nth = 0) {
      const found = `${page.visible(target)}[${nth}]`;
      const name = typeof target === "string" ? target : String(target.text);
      await page.until(found, name);
      await page.run(`${found}.scrollIntoView({block: "center", inline: "center", behavior: "instant"})`);
      await sleep(250);
      const at = await page.run(`(() => { const e = ${found}, r = e.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2;
        const top = document.elementFromPoint(x, y);
        return {x, y, off: x < 0 || y < 0 || x > innerWidth || y > innerHeight,
          covered: top && !(e === top || e.contains(top) || top.contains(e) || (e.labels && [...e.labels].some(l => l.contains(top))))
            ? (top.id ? "#" + top.id : top.tagName.toLowerCase() + "." + top.className) : ""}; })()`);
      if (at.off) throw new Error(`${name} is outside the window`);
      if (at.covered) throw new Error(`${name} is covered by ${at.covered}, so a real click would miss it`);
      return at;
    },
    async click(target, nth = 0) {
      const {x, y} = await page.point(target, nth);
      // no mouseMoved first: headless Chrome holds it until it draws a frame, which can take 15 s
      for (const type of ["mousePressed", "mouseReleased"]) {
        await send("Input.dispatchMouseEvent", {type, x, y, button: "left", clickCount: 1});
      }
      await sleep(450);
    },
    async type(target, text) {
      await page.click(target);
      await page.run("document.activeElement.select && document.activeElement.select()");
      await send("Input.insertText", {text});
      await sleep(400);
    },
    async key(key) {
      const code = {Escape: 27, Enter: 13, Tab: 9, ArrowRight: 39, ArrowLeft: 37}[key];
      const text = key.length === 1 ? key : key === "Enter" ? "\r" : undefined;
      await send("Input.dispatchKeyEvent", {type: text ? "keyDown" : "rawKeyDown", key, text, windowsVirtualKeyCode: code || key.toUpperCase().charCodeAt(0)});
      await send("Input.dispatchKeyEvent", {type: "keyUp", key});
      await sleep(350);
    },
    async choose(selector, value) {  // a native select behind the page's own dropdown
      await page.run(`(() => { const s = document.querySelector(${JSON.stringify(selector)}); s.value = ${JSON.stringify(value)};
        s.dispatchEvent(new Event("input", {bubbles: true})); s.dispatchEvent(new Event("change", {bubbles: true})); })()`);
      await sleep(500);
    },
    async size(width, height) {
      await send("Emulation.setDeviceMetricsOverride", {width, height, deviceScaleFactor: 1, mobile: false});
      await sleep(500);
    },
    send,
    async media(features) { await send("Emulation.setEmulatedMedia", {features}); },
    file: path => readFileSync(join(home, path), "utf8"),
    exists: path => existsSync(join(home, path)),
    cli(...args) {
      let got;
      try {
        got = {code: 0, out: execFileSync("uv", ["run", "--quiet", ...args], {cwd: ROOT, env, encoding: "utf8", stdio: "pipe"})};
      } catch (e) {
        got = {code: e.status, out: `${e.stdout || ""}${e.stderr || ""}`};
      }
      page.ran.push(`$ uv run ${args.join(" ")}\n${got.out}exit ${got.code}`);
      return got;
    },
    check(truth, what) { if (!truth) throw new Error(what); },
  };
  return page;
}

const results = [];
try {
  const url = await seen(server.stdout, /(http:\/\/127\.0\.0\.1:\d+\/\?key=[\w-]+)/, "toolkit-server");
  await connect();
  await send("Page.addScriptToEvaluateOnNewDocument", {source: "try { window.RTK_NO_WHATSNEW = !localStorage.getItem('walk.whatsnew'); } catch (e) { /* about:blank */ }"});
  await send("Page.navigate", {url});  // sets the key cookie
  await sleep(2000);
  const page = driver(new URL(url).origin);
  for (const [id, title, action] of STEPS) {
    if (ONLY.length && !ONLY.some(o => id.startsWith(o))) continue;
    problems = [];
    Object.assign(page, {browsed: false, ran: []});
    let error = "";
    try { await action(page); } catch (e) { error = e.message; }
    const shot = `shots/${id.replace("#", "-")}.png`;
    try {
      if (!page.browsed && page.ran.length) {  // a command-line step: show what it printed, not the last page
        await send("Page.navigate", {url: "about:blank"});
        await sleep(300);
        await page.run(`document.body.style.cssText = "white-space:pre-wrap;font:13px monospace;margin:20px";
          document.body.textContent = ${JSON.stringify(page.ran.join("\n\n"))}`);
      }
      writeFileSync(join(OUT, shot), Buffer.from((await send("Page.captureScreenshot", {format: "png"})).data, "base64"));
    } catch (e) { error ||= `no screenshot: ${e.message}`; }
    const status = error ? "FAIL" : problems.length ? "errors" : "ok";
    results.push({id, title, status, error, problems: [...new Set(problems)], shot});
    console.log(`${status.padEnd(6)} ${id.padEnd(20)} ${title}${error ? "\n         " + error : ""}`);
    for (const p of results.at(-1).problems) console.log("         console: " + p);
  }
} finally {
  await new Promise(done => { chrome.once("exit", done); chrome.kill(); setTimeout(done, 5000); });  // it writes its profile as it goes
  try { process.kill(-server.pid); } catch (e) { /* already gone */ }
  const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"})[c]);
  const bad = results.filter(r => r.status !== "ok");
  writeFileSync(join(OUT, "report.json"), JSON.stringify(results, null, 1));
  writeFileSync(join(OUT, "report.html"), `<!doctype html><meta charset="utf-8"><title>Walkthrough</title>
<style>body{font:15px/1.5 system-ui;max-width:900px;margin:2rem auto;padding:0 1rem}img{max-width:100%;border:1px solid #ccc}
.FAIL,.errors{color:#b00}h2{font-size:1rem;margin-top:2.5rem}</style>
<h1>Walkthrough: ${results.length - bad.length} of ${results.length} steps clean</h1>
<ul>${bad.map(r => `<li><a href="#${r.id}">${esc(r.id)}</a> ${esc(r.title)}: ${esc(r.error || r.problems[0])}</li>`).join("")}</ul>
${results.map(r => `<h2 id="${r.id}" class="${r.status}">${r.status} · ${esc(r.id)} · ${esc(r.title)}</h2>
<p class="FAIL">${esc([r.error, ...r.problems].filter(Boolean).join(" · "))}</p><img loading="lazy" src="${r.shot}">`).join("")}`);
  console.log(`\n${results.length - bad.length} of ${results.length} steps clean. Report: ${join(OUT, "report.html")}`);
  try { rmSync(work, {recursive: true, force: true, maxRetries: 5, retryDelay: 200}); } catch (e) { console.log(`left ${work} behind`); }
  // exit by hand: a Chrome helper can hold our pipes open for minutes after the last step
  process.stdout.write("", () => process.exit(bad.length ? 1 : 0));
}
