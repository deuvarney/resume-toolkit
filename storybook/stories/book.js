// The demo's renderer reads window.DEMO_RULES when it loads, so the data is set before it is imported.
import data from "../generated/book.json";

window.DEMO_RULES = data.book;
export default data;
