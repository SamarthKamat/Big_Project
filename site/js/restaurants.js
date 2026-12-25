import { $, dollars, h, load, plural } from "./common.js";
import { evidenceView } from "./evidence.js";
import { drawMap } from "./map.js";
import { byRating, matches } from "./questions.js";

const form = $("#filters"), cards = $("#cards"), count = $("#count"), sort = $("#sort"), detail = $("#detail"), more = $("#more");
const FIRST = 20; // cards shown before anyone asks for all of them
let all = false;
const ORDER = {
  rating: byRating,
  price: (a, b) => (a.card.price_range ?? 9) - (b.card.price_range ?? 9) || byRating(a, b),
  name: (a, b) => a.card.name.localeCompare(b.card.name),
};

const [restaurants, visits] = await Promise.all([load("restaurants.json"), load("visits.json").catch(() => [])])
  .catch(() => { count.textContent = "The restaurant list could not be loaded. Please refresh the page."; return [[], []]; });
if (matchMedia("(max-width: 900px)").matches) $("#map-fold").open = false; /* small screens start with the list */
const map = await drawMap($("#map"), restaurants, { height: 1.15 });

for (const area of [...new Set(restaurants.map((r) => r.area))].sort()) $("#area").append(h("option", { value: area }, area));

/* The address bar remembers the search, so a link to it can be shared. */
const start = new URLSearchParams(location.search);
for (const [name, value] of start) {
  const field = form.elements[name];
  if (!field) continue;
  if (name === "complaints") field.checked = value === "true";
  else field.value = value;
}
/* A link may ask for a rating or price between the buttons, for example 4.3. */
const exact = { rating: Number(start.get("rating")) || 0, price: Number(start.get("price")) || 0 };
form.addEventListener("change", (e) => { if (e.target.name in exact) exact[e.target.name] = 0; });

const wanted = () => ({
  q: form.elements.q.value, area: form.elements.area.value, complaints: form.elements.complaints.checked,
  price: exact.price || Number(form.elements.price.value), rating: exact.rating || Number(form.elements.rating.value),
});

function show() {
  const want = wanted(), found = restaurants.filter((r) => matches(r, want)).sort(ORDER[sort.value]);
  const extra = [exact.rating && `rated ${exact.rating} or higher`, exact.price && `${dollars(exact.price)} or less`].filter(Boolean);
  count.textContent = found.length ? `${plural(found.length, "restaurant")}${extra.length ? ", " + extra.join(", ") : ""}` : "Nothing matches. Try fewer words or a higher price.";
  const shown = all ? found : found.slice(0, FIRST);
  more.hidden = shown.length === found.length;
  more.firstElementChild.textContent = `Show all ${found.length} restaurants`;
  cards.replaceChildren(...shown.map((r) => h("li", {}, h("a", { class: "mini", href: `#${r.id}` },
    h("b", {}, r.card.name), h("span", { class: "where" }, r.card.location),
    h("span", { class: "marks" }, `${r.card.rating} out of 5`, h("i", {}, dollars(r.card.price_range))),
    h("span", {}, r.card.food_style), h("span", { class: "famous" }, r.card.signatures.join(", ")),
    want.complaints && h("span", { class: "gripe" }, r.card.shortcomings.join(", "))))));
  map.light(want.q || want.area || want.price || want.rating || want.complaints ? found.map((r) => r.id) : []);
  const link = new URLSearchParams(Object.entries(want).filter(([, v]) => v).map(([k, v]) => [k, String(v)]));
  history.replaceState(null, "", `${location.pathname}${link.size ? "?" + link : ""}${location.hash}`);
}
form.addEventListener("input", () => { all = false; show(); });
more.addEventListener("click", () => { all = true; show(); $("a", cards.children[FIRST]).focus(); });
form.addEventListener("submit", (e) => e.preventDefault());
sort.addEventListener("change", show);
show();

/* -- one restaurant, with the proof next to it --------------------------------------------------- */

function open() {
  const r = restaurants.find((one) => String(one.id) === location.hash.slice(1));
  if (!r) { detail.open && detail.close(); return; }
  $("#detail-name").textContent = r.card.name;
  const visit = visits.find((v) => v.restaurant === r.id);
  $("#detail-body").replaceChildren(
    h("p", { class: "hint" }, "Point at or tap a line on the card to see where it came from."),
    evidenceView({ ...r, top: [`Card ${r.id}`, r.area] }),
    visit && h("div", { class: "visit-note" },
      h("h3", {}, "Someone went there"),
      h("div", { class: "visit" },
        h("div", { class: "visit-photos" }, visit.photos.map((src, i) => h("img", { src, alt: visit.captions[i] ?? "", loading: "lazy", width: 960, height: 960 }))),
        h("div", {}, h("p", {}, h("b", {}, visit.title)), h("p", {}, visit.text), h("p", { class: "small" }, `Rated ${visit.rating} out of 5`)))) || "");
  if (!detail.open) detail.showModal();
  detail.scrollTop = 0;
}
addEventListener("hashchange", open);
$("#close").addEventListener("click", () => detail.close());
detail.addEventListener("click", (e) => { if (e.target === detail) detail.close(); });
detail.addEventListener("close", () => { if (location.hash) history.replaceState(null, "", location.pathname + location.search); });
open();
