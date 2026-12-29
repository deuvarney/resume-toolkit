// Every page layout and rules profile, on the sample user's documents, drawn on the classic format's
// stylesheet by the demo's renderer (content rules are its estimates).
import data from "./book.js";
import "../../demo/demo-preview.js";

export default {title: "Documents"};

const PATHS = {resume: "base/Resume_Base.txt", letter: "base/CoverLetter_Base.txt"};

function page(kind, rules, design, height = "80vh") {
  const made = window.DEMO_PREVIEW.render(PATHS[kind], data[kind], rules, design);
  const frame = window.RTKUI.el("iframe", {title: kind + " page", sandbox: "allow-same-origin", style: "width:100%;border:0;background:#e9ebef;height:" + height});
  // once it is on the page, so the frame has a width to scale to
  requestAnimationFrame(() => window.RTKUI.pagePreview(frame, made.html));
  return frame;
}

function gallery(kind) {
  const grid = window.RTKUI.el("div", {style: "display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px"});
  data.book.layouts[kind].forEach((layout) => {
    grid.append(window.RTKUI.el("figure", {style: "margin:0"}, [
      page(kind, {}, layout.design, "340px"),
      window.RTKUI.el("figcaption", {}, [window.RTKUI.el("strong", {}, layout.name), " " + layout.description])
    ]));
  });
  return grid;
}

export const ResumeLayouts = () => gallery("resume");
export const CoverLetterLayouts = () => gallery("letter");

function one(kind) {
  const layouts = data.book.layouts[kind], profiles = data.book.profiles.filter((p) => p.doc_type === kind);
  return {
    argTypes: {
      layout: {control: "select", options: layouts.map((x) => x.name)},
      rules: {control: "select", options: ["None"].concat(profiles.map((x) => x.name))}
    },
    args: {layout: layouts[0].name, rules: "None"},
    render: (args) => {
      const layout = layouts.find((x) => x.name === args.layout) || layouts[0];
      const profile = profiles.find((x) => x.name === args.rules) || {rules: {}, design: {}};
      return page(kind, profile.rules, Object.assign({}, profile.design, layout.design));
    }
  };
}

export const Resume = one("resume");
export const CoverLetter = one("letter");
