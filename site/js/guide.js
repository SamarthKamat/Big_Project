import { $, h } from "./common.js";
import { GLOSSARY } from "./glossary.js";

$("#glossary").append(...GLOSSARY.map((g) => h("div", { id: `word-${g.key}` }, h("dt", {}, g.word), h("dd", {}, g.meaning, h("span", {}, `Like: ${g.like}`)))));
