// Pure routing, search, filtering, sorting, CSV, and treemap layout utilities.
// Kept DOM-free so they can be imported both by the browser app and by node --test.

export function escHtml(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function foldText(s) {
  return String(s ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}

export function parseHash(hashStr) {
  const raw = (hashStr || "#/").replace(/^#/, "");
  const [pathPart, queryPart = ""] = raw.split("?");
  const cleanPath = (pathPart || "/").replace(/\/+$/, "") || "/";
  const params = {};
  if (queryPart) {
    for (const pair of queryPart.split("&")) {
      if (!pair) continue;
      const eq = pair.indexOf("=");
      const k = decodeURIComponent(eq >= 0 ? pair.slice(0, eq) : pair);
      const v = decodeURIComponent(eq >= 0 ? pair.slice(eq + 1) : "");
      if (k) params[k] = v;
    }
  }
  const segs = cleanPath.split("/").filter(Boolean);
  if (segs.length === 0) return { route: "home", id: "", params };
  if (segs[0] === "coverage") return { route: "coverage", id: "", params };
  if (segs[0] === "map") return { route: "map", id: "", params };
  if (segs[0] === "explore") return { route: "explore", id: "", params };
  if (segs[0] === "browse") return { route: "browse", id: "", params };
  if (segs[0] === "authorities") return { route: "authorities", id: "", params };
  if (segs[0] === "authority" && segs[1]) return { route: "authority", id: decodeURIComponent(segs[1]), params };
  if (segs[0] === "review") return { route: "review", id: "", params };
  if (segs[0] === "findings") return { route: "findings", id: "", params };
  if (segs[0] === "federal") return { route: "federal", id: "", params };
  if (segs[0] === "numbering") return { route: "numbering", id: "", params };
  if (segs[0] === "act" && segs[1]) return { route: "act", id: decodeURIComponent(segs[1]), params };
  if (segs[0] === "finding" && segs[1]) return { route: "finding", id: decodeURIComponent(segs[1]), params };
  if (segs[0] === "cantons") return { route: "cantons", id: "", params };
  if (segs[0] === "canton" && segs[1]) {
    return { route: "canton", id: decodeURIComponent(segs[1]).toUpperCase(), params };
  }
  if (segs[0] === "cact" && segs[1] && segs[2]) {
    const ct = decodeURIComponent(segs[1]).toUpperCase();
    const num = decodeURIComponent(segs.slice(2).join("/"));
    return { route: "cact", canton: ct, number: num, id: `${ct.toLowerCase()}/${num}`, params };
  }
  if (segs[0] === "cfinding" && segs[1] && segs[2] && segs[3]) {
    const ct = decodeURIComponent(segs[1]).toUpperCase();
    const num = decodeURIComponent(segs[2]);
    const fid = decodeURIComponent(segs[3]);
    return { route: "cfinding", canton: ct, number: num, id: fid, params };
  }
  if (segs[0] === "method") return { route: "method", id: "", params };
  if (segs[0] === "downloads") return { route: "downloads", id: "", params };
  return { route: "home", id: "", params };
}

export function buildHash(path, params = {}) {
  const clean = path.startsWith("/") ? path : `/${path}`;
  const entries = Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined);
  entries.sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
  if (entries.length === 0) return `#${clean}`;
  const qs = entries.map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`).join("&");
  return `#${clean}?${qs}`;
}

export function compareSr(a, b) {
  const pa = String(a || "").split(".");
  const pb = String(b || "").split(".");
  const n = Math.max(pa.length, pb.length);
  for (let i = 0; i < n; i++) {
    const sa = pa[i] ?? "";
    const sb = pb[i] ?? "";
    if (sa !== sb) return sa < sb ? -1 : 1;
  }
  return 0;
}

export function scoreFederalAct(r, q, tokens) {
  const sr = r[1];
  const srLow = sr.toLowerCase();
  const sDe = foldText(r[3]);
  const sFr = foldText(r[4]);
  const sIt = foldText(r[5]);
  const tDe = foldText(r[6]);
  const tFr = foldText(r[7]);
  const tIt = foldText(r[8]);

  let score = 0;
  if (srLow === q || `sr ${srLow}` === q) {
    score = 1000;
  } else if (sDe === q || sFr === q || sIt === q) {
    score = 900;
  } else if (srLow.startsWith(q) || `sr ${srLow}`.startsWith(q)) {
    score = 800 - Math.min(80, Math.abs(srLow.length - q.length));
  } else if (
    (sDe && sDe.startsWith(q)) ||
    (sFr && sFr.startsWith(q)) ||
    (sIt && sIt.startsWith(q))
  ) {
    score = 720;
  } else {
    const hay = `sr ${srLow} ${sDe} ${sFr} ${sIt} ${tDe} ${tFr} ${tIt}`;
    for (const tok of tokens) {
      if (!hay.includes(tok)) return 0;
    }
    if (tDe.includes(q) || tFr.includes(q) || tIt.includes(q)) {
      score = 500;
    } else {
      score = 300;
    }
  }
  score += Math.min(20, r[10] + r[11] > 0 ? 15 : 0);
  return score;
}

export function authorityName(inst, lang = "en") {
  if (!inst) return "";
  const labels = inst.labels || {};
  return labels[lang] || labels.de || labels.fr || labels.it || labels.en || inst.id || "";
}

export function authorityAbbr(inst, lang = "en") {
  if (!inst) return "";
  const alts = inst.alt_labels || {};
  return alts[lang] || alts.de || alts.fr || alts.it || alts.en || "";
}

// Search institutions across all languages (de, fr, it, en, rm), abbreviations, and id
export function searchAuthorities(institutions, query, limit = 6) {
  const q = foldText(query);
  if (!q || !Array.isArray(institutions)) return [];
  const tokens = q.split(/\s+/).filter(Boolean);
  const scored = [];

  for (let i = 0; i < institutions.length; i++) {
    const inst = institutions[i];
    const idLow = foldText(inst.id);
    const labelVals = Object.values(inst.labels || {}).map(foldText).filter(Boolean);
    const altVals = Object.values(inst.alt_labels || {}).map(foldText).filter(Boolean);

    let score = 0;
    if (altVals.some((a) => a === q)) {
      score = 960;
    } else if (labelVals.some((l) => l === q)) {
      score = 920;
    } else if (idLow === q) {
      score = 840;
    } else if (altVals.some((a) => a.startsWith(q))) {
      score = 760;
    } else if (labelVals.some((l) => l.startsWith(q))) {
      score = 680;
    } else {
      const hay = [idLow, ...altVals, ...labelVals].join(" ");
      let ok = true;
      for (const tok of tokens) {
        if (!hay.includes(tok)) {
          ok = false;
          break;
        }
      }
      if (!ok) continue;
      score = labelVals.some((l) => l.includes(q)) ? 540 : 360;
    }
    score += Math.min(20, (inst.hl_unique || 0) > 0 ? 15 : 0);
    scored.push({ score, inst });
  }

  scored.sort((a, b) => {
    if (b.score !== a.score) return b.score - a.score;
    return (b.inst.hl_unique || 0) - (a.inst.hl_unique || 0) || (b.inst.acts_checked || 0) - (a.inst.acts_checked || 0);
  });
  return scored.slice(0, limit).map((x) => x.inst);
}

// Search index rows: [actid, sr, sr1, s_de, s_fr, s_it, t_de, t_fr, t_it, nodes, hl_m, hl_r, ka, dup]
export function searchActs(indexRows, query, limit = 15) {
  const q = foldText(query);
  if (!q) return [];
  const tokens = q.split(/\s+/).filter(Boolean);
  const scored = [];

  for (let i = 0; i < indexRows.length; i++) {
    const r = indexRows[i];
    const score = scoreFederalAct(r, q, tokens);
    if (score > 0) scored.push({ score, row: r });
  }

  scored.sort((a, b) => {
    if (b.score !== a.score) return b.score - a.score;
    return compareSr(a.row[1], b.row[1]);
  });
  return scored.slice(0, limit).map((x) => x.row);
}

// Cantonal search index rows: [actid, canton, number, slug, cls, t_de, t_fr, t_it, nodes_max, hl, f_total]
export function scoreCantonAct(r, q, tokens) {
  const ct = r[1].toLowerCase();
  const num = r[2].toLowerCase();
  const ctNumSpace = `${ct} ${num}`;
  const ctNumSlash = `${ct}/${num}`;
  const tDe = foldText(r[5]);
  const tFr = foldText(r[6]);
  const tIt = foldText(r[7]);

  let score = 0;
  if (ctNumSpace === q || ctNumSlash === q) {
    score = 1010;
  } else if (ctNumSpace.startsWith(q) || ctNumSlash.startsWith(q)) {
    score = 860 - Math.min(60, Math.abs(ctNumSpace.length - q.length));
  } else if (num === q) {
    score = 780;
  } else if (num.startsWith(q)) {
    score = 710 - Math.min(60, Math.abs(num.length - q.length));
  } else {
    const hay = `${ct} ${num} ${ctNumSlash} ${tDe} ${tFr} ${tIt}`;
    for (const tok of tokens) {
      if (!hay.includes(tok)) return 0;
    }
    if (tokens.length >= 2 && tokens[0] === ct && (tDe.includes(tokens.slice(1).join(" ")) || tFr.includes(tokens.slice(1).join(" ")) || tIt.includes(tokens.slice(1).join(" ")))) {
      score = 620;
    } else if (tDe.includes(q) || tFr.includes(q) || tIt.includes(q)) {
      score = 490;
    } else {
      score = 310;
    }
  }
  score += r[9] > 0 ? 15 : r[10] > 0 ? 8 : 0;
  return score;
}

export function searchCantonActs(cantonRows, query, limit = 15) {
  const q = foldText(query);
  if (!q || !cantonRows || !cantonRows.length) return [];
  const tokens = q.split(/\s+/).filter(Boolean);
  const scored = [];
  for (let i = 0; i < cantonRows.length; i++) {
    const r = cantonRows[i];
    const score = scoreCantonAct(r, q, tokens);
    if (score > 0) scored.push({ score, row: r });
  }
  scored.sort((a, b) => {
    if (b.score !== a.score) return b.score - a.score;
    if (a.row[1] !== b.row[1]) return a.row[1] < b.row[1] ? -1 : 1;
    return compareSr(a.row[2], b.row[2]);
  });
  return scored.slice(0, limit).map((x) => x.row);
}

export function searchAllActs(fedRows, cantonRows, query, limit = 15) {
  const q = foldText(query);
  if (!q) return [];
  const tokens = q.split(/\s+/).filter(Boolean);
  const cantonFirst = /^(be|fr|vs|gr)[\s/]+\d/.test(q);
  const scored = [];
  if (fedRows) {
    for (let i = 0; i < fedRows.length; i++) {
      const r = fedRows[i];
      const score = scoreFederalAct(r, q, tokens);
      if (score > 0) scored.push({ kind: "federal", score, row: r, key: r[1] });
    }
  }
  if (cantonRows) {
    for (let i = 0; i < cantonRows.length; i++) {
      const r = cantonRows[i];
      const score = scoreCantonAct(r, q, tokens);
      if (score > 0) scored.push({ kind: "canton", score, row: r, key: `${r[1]} ${r[2]}` });
    }
  }
  scored.sort((a, b) => {
    if (cantonFirst && a.kind !== b.kind) return a.kind === "canton" ? -1 : 1;
    if (b.score !== a.score) return b.score - a.score;
    return compareSr(a.key, b.key);
  });
  return scored.slice(0, limit);
}

// Headline findings rows: [fid, actid, sr, sr1, cls, src, dst, odd, odd_role, eid, kind, des, ctx, link, insts]
export function filterHeadlineFindings(rows, filters) {
  const cls = filters.cls || "";
  const pair = filters.pair || "";
  const odd = filters.odd || "";
  const sr1 = filters.sr1 || "";
  const ctx = filters.ctx || "";
  const auth = filters.auth || "";
  const q = foldText(filters.q || "");

  const out = [];
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    if (cls && r[4] !== cls) continue;
    if (pair && `${r[5]}-${r[6]}` !== pair) continue;
    if (odd && r[7] !== odd) continue;
    if (sr1 && r[3] !== sr1) continue;
    if (ctx && r[12] !== ctx) continue;
    if (auth) {
      const insts = r[14] || [];
      if (auth === "none") {
        if (insts.length !== 0) continue;
      } else if (!insts.includes(auth)) {
        continue;
      }
    }
    if (q) {
      const hay = `${r[2]} ${r[9]} ${r[11]} ${r[10]}`.toLowerCase();
      if (!hay.includes(q)) continue;
    }
    out.push(r);
  }
  return out;
}

// Kept-apart rows: [actid, sr, cls, src, dst, eid, kind, des, ctx, reason, link, insts]
export function filterKeptApartRows(rows, filters) {
  const cls = filters.cls || "";
  const pair = filters.pair || "";
  const reason = filters.reason || "";
  const auth = filters.auth || "";
  const q = foldText(filters.q || "");

  const out = [];
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    if (cls && r[2] !== cls) continue;
    if (pair && `${r[3]}-${r[4]}` !== pair) continue;
    if (reason) {
      if (reason === "non_body") {
        if (!String(r[9] || "").startsWith("non_body:")) continue;
      } else if (reason.startsWith("non_body:") || reason === "generated_id" || reason === "dup_conflict") {
        if (r[9] !== reason) continue;
      } else if (r[8] !== reason) {
        continue;
      }
    }
    if (auth) {
      const insts = r[11] || [];
      if (auth === "none") {
        if (insts.length !== 0) continue;
      } else if (!insts.includes(auth)) {
        continue;
      }
    }
    if (q) {
      const hay = `${r[1]} ${r[5]} ${r[7]} ${r[6]}`.toLowerCase();
      if (!hay.includes(q)) continue;
    }
    out.push(r);
  }
  return out;
}

export function sortRows(rows, colIdx, dir = "asc", isSr = false, isNum = false) {
  const mult = dir === "desc" ? -1 : 1;
  return rows.slice().sort((a, b) => {
    const va = a[colIdx];
    const vb = b[colIdx];
    let c = 0;
    if (isSr) {
      c = compareSr(va, vb);
    } else if (isNum) {
      c = Number(va) - Number(vb);
    } else {
      const sa = String(va ?? "");
      const sb = String(vb ?? "");
      c = sa < sb ? -1 : sa > sb ? 1 : 0;
    }
    return c * mult;
  });
}

export function csvEscape(val) {
  const s = String(val ?? "");
  if (s.includes(",") || s.includes('"') || s.includes("\n") || s.includes("\r")) {
    return `"${s.replaceAll('"', '""')}"`;
  }
  return s;
}

export function toCsv(headers, rows) {
  const lines = [headers.map(csvEscape).join(",")];
  for (let i = 0; i < rows.length; i++) {
    lines.push(rows[i].map(csvEscape).join(","));
  }
  return lines.join("\r\n") + "\r\n";
}

// Squarified treemap layout for rectangles [{ value, ... }] within (x, y, w, h).
// Returns array of { item, x, y, w, h }.
export function squarify(items, x, y, w, h) {
  const valid = items.filter((it) => it.value > 0).sort((a, b) => b.value - a.value);
  const total = valid.reduce((s, it) => s + it.value, 0);
  if (!valid.length || total <= 0 || w <= 0 || h <= 0) return [];

  const areaScale = (w * h) / total;
  const scaled = valid.map((it) => ({ item: it, area: it.value * areaScale }));
  const rects = [];

  let rx = x;
  let ry = y;
  let rw = w;
  let rh = h;
  let idx = 0;

  function worst(row, side) {
    if (!row.length || side <= 0) return Infinity;
    let sum = 0;
    let minA = Infinity;
    let maxA = 0;
    for (const r of row) {
      sum += r.area;
      if (r.area < minA) minA = r.area;
      if (r.area > maxA) maxA = r.area;
    }
    const s2 = sum * sum;
    const w2 = side * side;
    return Math.max((w2 * maxA) / s2, s2 / (w2 * minA));
  }

  function layoutRow(row) {
    const sum = row.reduce((s, r) => s + r.area, 0);
    if (rw >= rh) {
      const colW = rh > 0 ? sum / rh : 0;
      let cy = ry;
      for (const r of row) {
        const ch = colW > 0 ? r.area / colW : 0;
        rects.push({ item: r.item, x: rx, y: cy, w: colW, h: ch });
        cy += ch;
      }
      rx += colW;
      rw = Math.max(0, rw - colW);
    } else {
      const rowH = rw > 0 ? sum / rw : 0;
      let cx = rx;
      for (const r of row) {
        const cw = rowH > 0 ? r.area / rowH : 0;
        rects.push({ item: r.item, x: cx, y: ry, w: cw, h: rowH });
        cx += cw;
      }
      ry += rowH;
      rh = Math.max(0, rh - rowH);
    }
  }

  while (idx < scaled.length) {
    const shortSide = Math.min(rw, rh);
    const row = [scaled[idx]];
    let curWorst = worst(row, shortSide);
    idx++;
    while (idx < scaled.length) {
      const next = scaled[idx];
      row.push(next);
      const nextWorst = worst(row, shortSide);
      if (nextWorst <= curWorst) {
        curWorst = nextWorst;
        idx++;
      } else {
        row.pop();
        break;
      }
    }
    layoutRow(row);
  }
  return rects;
}
