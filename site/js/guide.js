import { $, h } from "./common.js";
import { GLOSSARY } from "./glossary.js";

$("#glossary").append(...GLOSSARY.map((g) => h("div", { id: `word-${g.key}` }, h("dt", {}, g.word), h("dd", {}, g.meaning, h("span", {}, `Like: ${g.like}`)))));

/* A link to one question opens its answer. */
const asked = location.hash && document.getElementById(location.hash.slice(1));
if (asked?.tagName === "DETAILS") asked.open = true;
$("#print").addEventListener("click", () => print());
