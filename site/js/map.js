/* A real map of California (US Census outlines) with one dot per restaurant. */
import { calm, h, load } from "./common.js";

const NS = "http://www.w3.org/2000/svg";
const s = (tag, props = {}, ...children) => {
  const node = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(props)) node.setAttribute(key, value);
  node.append(...children);
  return node;
};

/* West edge, north edge and width of each view, in map units (100 per degree of latitude).
   A narrow screen gets a wider frame, so that the city names beside the coast still fit. */
const VIEWS = [
  { name: "All of California", box: [-60, -20, 930], narrow: [-150, -20, 1060] },
  { name: "Los Angeles", box: [452, 762, 92], areas: ["Los Angeles area"] },
  { name: "San Francisco Bay", box: [118, 392, 150], areas: ["San Francisco Bay Area"] },
];
const CITIES = [ /* name, position, which side the label goes, whether it is written over water */
  ["San Francisco", -122.52, 37.77, "w", true], ["Sacramento", -121.49, 38.58, "e"], ["Los Angeles", -118.24, 34.05, "e"],
  ["San Diego", -117.26, 32.72, "w", true], ["Santa Barbara", -119.75, 34.38, "w", true], ["Eureka", -124.16, 40.8, "e"],
  /* the rest only appear when there is room */
  ["Palm Springs", -116.54, 33.83, "e"], ["Monterey", -121.95, 36.6, "w", true], ["Redding", -122.39, 40.59, "e"],
  ["Lake Tahoe", -119.98, 38.94, "e", true],
];
const ALWAYS = 6, NARROW = 480;
const point = (lng, lat) => [(lng + 124.6) * Math.cos((37.2 * Math.PI) / 180) * 100, (42.1 - lat) * 100];

export async function drawMap(place, restaurants, { height = 1.06 } = {}) {
  const outline = await load("california-map.json");
  const svg = s("svg", { role: "img", "aria-label": "Map of California with a dot for each restaurant" });
  svg.append(
    s("path", { d: outline.land, class: "land" }), s("path", { d: outline.borders, class: "county" }),
    s("path", { d: outline.edge, class: "coast" }));
  const cities = CITIES.map(([name, lng, lat, side, water]) => {
    const [x, y] = point(lng, lat);
    const label = s("text", { class: water ? "city water" : "city", x, y, "text-anchor": side === "w" ? "end" : "start" }, name);
    label.side = side === "w" ? -1 : 1;
    label.at = [x, y];
    return label;
  });
  const dots = new Map();
  const layer = s("g");
  for (const r of restaurants) {
    const dot = s("circle", { cx: r.x, cy: r.y, class: "dot" });
    dot.restaurant = r;
    dots.set(r.id, dot);
    layer.append(dot);
  }
  svg.append(layer, ...cities);

  const tip = h("div", { class: "tip", hidden: true });
  const buttons = VIEWS.map((view) => {
    const count = view.areas ? restaurants.filter((r) => view.areas.includes(r.area)).length : restaurants.length;
    return h("button", { type: "button", class: "chip", "aria-pressed": "false", onclick: () => go(view) }, `${view.name} (${count})`);
  });
  const stage = h("div", { class: "map-stage" }, svg, tip);
  place.replaceChildren(h("div", { class: "chips map-views", role: "group", "aria-label": "Zoom" }, buttons), stage);

  const frameOf = (view) => (stage.clientWidth < NARROW && view.narrow) || view.box;
  let current = VIEWS[0], box = [...frameOf(current)], frame;
  const paint = () => {
    const width = stage.clientWidth || 600, tall = Math.min(width * height, 760), unit = box[2] / width;
    svg.setAttribute("viewBox", `${box[0]} ${box[1]} ${box[2]} ${tall * unit}`);
    svg.style.height = `${tall}px`;
    const zoomed = box[2] < 300, narrow = width < NARROW;
    cities.forEach((label, i) => label.classList.toggle("spare", narrow && i >= ALWAYS));
    for (const dot of dots.values()) dot.setAttribute("r", unit * (dot.classList.contains("lit") ? (zoomed ? 7.5 : 6) : zoomed ? 5 : 3.2));
    for (const label of cities) {
      label.setAttribute("font-size", unit * (narrow ? 13 : 14));
      label.setAttribute("x", label.at[0] + label.side * unit * 12);
      label.setAttribute("y", label.at[1] + unit * 5);
      label.setAttribute("stroke-width", unit * 3.5);
    }
    svg.style.setProperty("--ring", unit * 1.6);
    svg.style.setProperty("--hair", unit * 0.8);
  };
  function go(view) {
    current = view;
    buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(VIEWS[i] === view)));
    cancelAnimationFrame(frame);
    const from = [...box], start = performance.now(), time = calm ? 1 : 650;
    const step = (now) => {
      const t = Math.min(1, (now - start) / time), ease = 1 - (1 - t) ** 3;
      box = from.map((value, i) => value + (frameOf(view)[i] - value) * ease);
      paint();
      if (t < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
  }

  /* Point at a dot (or near it) to read its name; click to open its card. */
  const nearest = (event) => {
    const area = svg.getBoundingClientRect(), unit = box[2] / area.width;
    const x = box[0] + (event.clientX - area.left) * unit, y = box[1] + (event.clientY - area.top) * unit;
    let best = null, distance = (14 * unit) ** 2;
    for (const dot of dots.values()) {
      const away = (dot.restaurant.x - x) ** 2 + (dot.restaurant.y - y) ** 2 - (dot.classList.contains("lit") ? 1e-6 : 0);
      if (away < distance) [best, distance] = [dot, away];
    }
    return best;
  };
  svg.addEventListener("pointermove", (event) => {
    const dot = nearest(event);
    svg.style.cursor = dot ? "pointer" : "";
    tip.hidden = !dot;
    if (!dot) return;
    const { card } = dot.restaurant, area = stage.getBoundingClientRect(), at = dot.getBoundingClientRect();
    tip.replaceChildren(h("b", {}, card.name), `${card.location}, rated ${card.rating}`);
    const left = Math.min(at.left - area.left + 14, area.width - tip.offsetWidth - 4);
    tip.style.translate = `${Math.max(4, left)}px ${Math.max(4, at.top - area.top - tip.offsetHeight - 8)}px`;
  });
  svg.addEventListener("pointerleave", () => { tip.hidden = true; });
  svg.addEventListener("click", (event) => {
    const dot = nearest(event);
    if (dot) location.href = `restaurants.html#${dot.restaurant.id}`;
  });

  new ResizeObserver(() => { box = [...frameOf(current)]; paint(); }).observe(stage);
  buttons[0].setAttribute("aria-pressed", "true");
  paint();
  return {
    light(ids) {
      const wanted = new Set(ids);
      for (const [id, dot] of dots) {
        dot.classList.toggle("lit", wanted.has(id));
        if (wanted.has(id)) layer.append(dot);
      }
      paint();
    },
  };
}
