// The results page itself, with made-up jobs (data.py writes it under generated/site), put into each state by
// clicking it as a person would. Theme and contents are the shipped files', so nothing is copied by hand.
export default {title: "Results page"};

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

function page(steps) {
  const frame = document.createElement("iframe");
  frame.title = "Results page";
  frame.style.cssText = "width:100%;height:85vh;border:0";
  frame.addEventListener("load", async () => {
    const win = frame.contentWindow, doc = frame.contentDocument;
    win.RTK_NO_WHATSNEW = true;
    for (let i = 0; i < 100 && !doc.querySelector("#main .card.job"); i++) await wait(50);
    if (steps) await steps(doc, win);
  });
  frame.src = "site/results.html";
  return frame;
}

const card = (doc) => doc.querySelector("#main .card.job");
const editing = async (doc) => { doc.getElementById("editprof").click(); await wait(200); };

export const JobCards = () => page();
export const EditMode = () => page(editing);
export const SkillDialog = () => page(async (doc) => {
  await editing(doc);
  card(doc).querySelector(".chips.skills span.chip").click();
});
export const TitleWordsDialog = () => page(async (doc) => {
  await editing(doc);
  card(doc).querySelector(".titlewords").click();
});
export const DescriptionHighlights = () => page(async (doc) => {
  await editing(doc);
  card(doc).querySelector(".desc-toggle").click();
});
export const WhatsNew = () => page(async (doc, win) => win.RTKWhatsNew.open());
