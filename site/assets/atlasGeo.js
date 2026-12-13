// Geographic layers only describe cantonal collections. Country-wide results
// have a separate axis (SR chapter), never a colour on a canton.
import { escHtml as h } from "./state.js";
import { cantonName, fmtNum } from "./i18n.js";

export const layers = ["listed", "parsed", "coverage", "gaps", "refs", "compared"];
const breaks = {
  parsed: [400, 600, 800, 1000],
  listed: [400, 600, 800, 1000],
  coverage: [80, 90, 95, 99],
  gaps: [1, 2, 4, 8],
  refs: [10, 20, 30, 50],
  compared: [1],
};

export function metric(c, layer) {
  if (c.parsed == null) return null;
  if (layer === "coverage") return c.listed ? (c.matched * 100) / c.listed : null;
  if (layer === "gaps") return c.scope === "unverified" ? null : c.official;
  if (layer === "refs" && c.scope === "unverified") return null;
  if (layer === "compared") return c.compared ?? 0;
  return c[layer];
}

export function valueLabel(c, layer, s, lang) {
  const n = metric(c, layer);
  if (n == null) return s("unknown");
  if (layer === "coverage") return fmtNum(+n.toFixed(1), lang) + "%";
  if (layer === "compared" && !n) return s("noCheck");
  return fmtNum(n, lang);
}

function shade(value, layer) {
  if (value == null) return "na";
  const level = breaks[layer].filter((n) => value >= n).length;
  return layer === "compared" && level ? 4 : level;
}

export function legend(layer, lang, s) {
  const steps = breaks[layer];
  const swatch = (level, label) => `<span><i class="at-tone-${level}"></i>${h(label)}</span>`;
  const units = layer === "coverage" ? "%" : "";
  const parts =
    layer === "compared"
      ? [swatch(0, s("noCheck")), swatch(4, s("compared"))]
      : [0, ...steps].map((n, i) => {
          const top = steps[i];
          const fmt = (x) => fmtNum(x, lang);
          const label =
            top == null
              ? fmt(n) + (units ? "–100" : "+")
              : top === n + 1
                ? fmt(n)
                : layer === "coverage"
                  ? (n ? fmt(n) + "–" : "") + "<" + fmt(top)
                  : n
                    ? fmt(n) + "–" + fmt(top - 1)
                    : "<" + fmt(top);
          return swatch(i, label + units);
        });
  return parts.join("") + swatch("na", s("unknown")) + `<span><i class="at-pin"></i>${s("badDate")}</span>`;
}

const leaders = { AR: [493, 62], AI: [502, 87] };
const nudges = {
  SG: [412, 101],
  BL: [236, 77],
  SZ: [363, 143],
  NW: [321, 164],
  OW: [295, 179],
  NE: [132, 151],
  GE: [45, 296],
  VD: [119, 223],
  ZG: [332, 124],
};
const labels = { BS: [75, 29, 184], GL: [478, 122, 594] };
const datesOf = (c) => Object.values(c.dates || {});

export function geography({ geo, lakes, index, lang, s, layer = "parsed", selected = "", mini = false }) {
  const uid = mini ? "intro" : "atlas";
  const shapes = [],
    marks = [],
    pins = [];
  for (const { id, d, lx, ly } of geo.cantons) {
    const c = index.cantons[id];
    const level = shade(metric(c, layer), layer);
    const date = datesOf(c)[0]?.[0];
    const aria =
      cantonName(id, lang) +
      " · " +
      s(layer) +
      " " +
      valueLabel(c, layer, s, lang) +
      (date ? " · " + date : "");
    const [x, y] = leaders[id] || nudges[id] || [lx, ly];
    const path = `<path id="${uid}-shape-${id}" class="at-land at-tone-${level}" d="${d}"${level === "na" ? ` style="fill:url(#${uid}-hatch)"` : ""}/>`;
    shapes.push(
      mini
        ? path
        : `<g data-ct="${id}" role="button" tabindex="0" aria-label="${h(aria)}" aria-pressed="${id === selected}">${path}</g>`,
    );
    if (date && labels[id]) {
      const [left, top, right] = labels[id];
      const end = id === "BS" ? right : left;
      pins.push(`<g class="at-callout" data-ct="${id}" aria-hidden="true">
        <path d="M${lx} ${ly} L${end} ${top + 5} H${id === "BS" ? left : right}" />
        <circle cx="${lx}" cy="${ly}" r="5.2"/>
        <text x="${left}" y="${top}">${id} · ${h(date)}</text></g>`);
    } else if (!mini) {
      marks.push(`<g class="at-label${leaders[id] ? " at-out" : ""}" data-ct="${id}" aria-hidden="true">
        ${leaders[id] ? `<path d="M${lx} ${ly}L${x - 11} ${y}"/>` : ""}
        <text x="${x}" y="${y + 3.4}" class="at-tone-${level} ${level >= 3 && !leaders[id] ? "at-white" : ""}">${id}${c.scope === "unverified" ? "*" : ""}</text></g>`);
    }
  }
  return `<svg class="at-geo" viewBox="0 0 ${geo.width} ${geo.height}" role="${mini ? "img" : "group"}" aria-label="${s("cantonal")} · ${s(layer)}">
    <defs><pattern id="${uid}-hatch" width="5" height="5" patternTransform="rotate(38)" patternUnits="userSpaceOnUse">
      <rect width="5" height="5" fill="#eeeae0"/><path d="M0 0V5" stroke="#a6a69d" stroke-width="1.4"/></pattern></defs>
    ${shapes.join("")}
    <path class="at-lakes" d="${lakes.lakes_d}"/>
    ${selected ? `<use href="#${uid}-shape-${selected}" class="at-outline"/>` : ""}
    ${marks.join("")}${pins.join("")}
  </svg>`;
}

export function geoSource(geo) {
  return `<a href="${h(geo.source.asset)}" target="_blank" rel="noopener noreferrer">BFS / OFS · ThemaKart ${geo.source.year} ↗</a>`;
}
