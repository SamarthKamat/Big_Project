/* One way of filtering, used by the questions on the home page and the search on the Restaurants page. */
import { dollars } from "./common.js";
import { FIELDS } from "./evidence.js";

/* Everything on a card as one line of plain lowercase text. */
const words = (r) => (r.words ??= FIELDS.map(([f]) => [r.card[f]].flat().join(" ")).join(" ").toLowerCase());

/* A comma in the search means "or": "vegan, plant-based" finds either. */
export function matches(r, { q = "", price = 0, rating = 0, area = "", complaints = false } = {}) {
  const either = q.toLowerCase().split(",").map((part) => part.trim().split(/\s+/).filter(Boolean)).filter((part) => part.length);
  return (!either.length || either.some((all) => all.every((word) => words(r).includes(word))))
    && (!price || (r.card.price_range && r.card.price_range <= price))
    && (!rating || r.card.rating >= rating)
    && (!area || r.area === area)
    && (!complaints || r.card.shortcomings.length > 0);
}

export const byRating = (a, b) => b.card.rating - a.card.rating || a.card.price_range - b.card.price_range || a.card.name.localeCompare(b.card.name);

export const QUESTIONS = [
  { ask: `Seafood for ${dollars(2)} or less, rated 4.3 or higher?`, want: { q: "seafood", price: 2, rating: 4.3 } },
  { ask: `The best food for a single ${dollars(1)}?`, want: { price: 1, rating: 4.7 } },
  { ask: "Somewhere quiet to talk?", want: { q: "quiet, hushed, serene, tranquil, intimate" } },
  { ask: "Anything plant-based?", want: { q: "vegan, plant-based, vegetarian" } },
  { ask: "What do people complain about?", want: { complaints: true } },
];

export const asLink = (want) => "restaurants.html?" + new URLSearchParams(Object.entries(want).map(([k, v]) => [k, String(v)]));
