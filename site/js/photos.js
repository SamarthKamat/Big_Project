import { $, $$, h, load } from "./common.js";

const form = $("#filters"), box = form.elements.q, plates = $("#plates"), tally = $("#tally"), detail = $("#detail"), more = $("#more");
const FIRST = 10; // dishes shown before anyone asks for all of them
let all = false;
const IDEAS = ["wooden board", "grill marks", "chopsticks", "cast-iron", "rose petals", "glossy"];

/* Cut a sentence around the words that match and highlight them. Neighbours share one stroke. */
function lit(text, isLit) {
  const pieces = text.split(/([\p{L}\p{N}'’-]+)/u), out = [];
  for (let i = 0; i < pieces.length; i++) {
    if (!(i % 2 && isLit(pieces[i].toLowerCase()))) { out.push(pieces[i]); continue; }
    let stroke = pieces[i];
    while (pieces[i + 1] === " " && isLit(pieces[i + 2].toLowerCase())) { stroke += ` ${pieces[i + 2]}`; i += 2; }
    out.push(h("mark", {}, stroke));
  }
  return out;
}
const recipeText = (r) => [r.name, r.cuisine, ...r.ingredients, ...r.directions].join(" ").toLowerCase();

const [recipes, visits] = await Promise.all([load("recipes.json"), load("visits.json")])
  .catch(() => { tally.textContent = "The photos could not be loaded. Please refresh the page."; return [[], []]; });
for (const r of recipes) { r.seen = r.description.toLowerCase(); r.written = recipeText(r); }

function show() {
  const words = box.value.toLowerCase().split(/\s+/).filter(Boolean), has = (text) => words.every((w) => text.includes(w));
  const seen = recipes.filter((r) => has(r.seen)), written = recipes.filter((r) => has(r.written));
  const found = words.length ? [...seen, ...written.filter((r) => !seen.includes(r))] : recipes;
  $$("#ideas button").forEach((b) => b.setAttribute("aria-pressed", String(b.textContent === box.value)));
  tally.replaceChildren(...(words.length
    ? [h("span", {}, h("b", {}, seen.length), `found by what the photo shows`), h("span", {}, h("b", {}, written.length), "found by the recipe text alone")]
    : [h("span", {}, h("b", {}, recipes.length), "dishes, each described by the AI")]));
  const shown = all ? found : found.slice(0, FIRST);
  more.hidden = shown.length === found.length;
  more.firstElementChild.textContent = `Show all ${found.length} dishes`;
  plates.replaceChildren(...shown.map((r) => h("li", {}, h("button", { type: "button", class: "plate", onclick: () => open(r, words) },
    h("img", { src: r.photo, alt: "", loading: "lazy", width: 720, height: 720 }), h("b", {}, r.name),
    h("span", {}, words.length ? lit(sentenceWith(r.description, words), (w) => words.some((x) => w.includes(x))) : firstSentence(r.description))))));
}
function search() { all = false; show(); }
const sentences = (text) => text.match(/[^.!?]+[.!?]+/g) ?? [text];
const firstSentence = (text) => sentences(text)[0].trim();
const sentenceWith = (text, words) => (sentences(text).find((s) => words.some((w) => s.toLowerCase().includes(w))) ?? firstSentence(text)).trim();

function open(r, words) {
  $("#detail-name").textContent = r.name;
  const small = new Set("a an and are as at be by dish for from has in into is it its of on or over side small surrounded that the their this to top with within which while".split(" "));
  const onlySeen = (word) => word.length > 3 && !small.has(word) && !r.written.includes(word.replace(/(es|s|ed|ing)$/, ""));
  $("#detail-body").replaceChildren(h("div", { class: "dish" },
    h("img", { src: r.photo, alt: r.description, width: 720, height: 720 }),
    h("div", {},
      h("p", { class: "says" }, lit(r.description, onlySeen)),
      h("p", { class: "small" }, "Written by the AI after looking at the photo. Highlighted words appear nowhere in the recipe."),
      h("h3", {}, "Ingredients"), h("ul", {}, r.ingredients.map((x) => h("li", {}, x))),
      h("h3", {}, `Directions (${r.total_time}, serves ${r.servings})`), h("ol", {}, r.directions.map((x) => h("li", {}, x))))));
  detail.showModal();
  detail.scrollTop = 0;
}
$("#close").addEventListener("click", () => detail.close());
detail.addEventListener("click", (e) => { if (e.target === detail) detail.close(); });

$("#ideas").append(...IDEAS.map((idea) => h("button", { type: "button", class: "chip", "aria-pressed": "false", onclick: () => { box.value = box.value === idea ? "" : idea; search(); } }, idea)));
form.addEventListener("input", search);
more.addEventListener("click", () => { all = true; show(); $("button", plates.children[FIRST]).focus(); });
form.addEventListener("submit", (e) => e.preventDefault());
box.value = new URLSearchParams(location.search).get("q") ?? IDEAS[0];
show();

$("#visit-list").append(...visits.filter((v) => v.photos.length).flatMap((v) => v.photos.map((src, i) => h("article", {},
  h("img", { src, alt: v.captions[i], loading: "lazy", width: 960, height: 960 }),
  h("div", {},
    h("h3", {}, v.name), h("p", {}, `“${v.title}”`),
    h("div", { class: "saw" }, h("b", {}, "What the AI saw"), v.captions[i]),
    h("p", { class: "small", style: "margin-top:12px" }, "The diner wrote: ", v.text))))));
