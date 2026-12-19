// How the corpus is organised: three tiers of government, a shared subject scheme
// and a zoomable map of every collection. Sizes count acts; colours reuse the
// coverage states, so the map and the ledger below never disagree.
import { escHtml as h } from "./state.js";
import { cantonName, fmtNum } from "./i18n.js";

const L = ["en", "de", "fr", "it"];
const text = {
  title: [
    "How the law is organised",
    "Wie das Recht gegliedert ist",
    "Comment le droit est organisé",
    "Come è organizzato il diritto",
  ],
  lead: [
    "Each level of government keeps its own collection. Every collection is sorted by subject, and most cantons reuse the nine federal subject areas. Size shows the number of acts. Colour shows how far they were checked.",
    "Jede Staatsebene führt eine eigene Sammlung. Jede ist nach Sachgebieten geordnet, und die meisten Kantone übernehmen die neun Bereiche des Bundes. Die Grösse zeigt die Zahl der Erlasse, die Farbe den Prüfstand.",
    "Chaque niveau de l’État tient son propre recueil. Tous sont classés par domaine, et la plupart des cantons reprennent les neuf domaines fédéraux. La taille indique le nombre d’actes, la couleur l’état des contrôles.",
    "Ogni livello dello Stato tiene una propria raccolta. Tutte sono ordinate per materia e la maggior parte dei Cantoni riprende i nove settori federali. La dimensione indica il numero di atti, il colore lo stato dei controlli.",
  ],
  tierFed: ["Confederation", "Bund", "Confédération", "Confederazione"],
  tierCt: ["26 cantons", "26 Kantone", "26 cantons", "26 Cantoni"],
  tierMun: ["≈2,100 municipalities", "≈2100 Gemeinden", "≈2100 communes", "≈2100 Comuni"],
  fedColl: [
    "Classified Compilation (SR)",
    "Systematische Rechtssammlung (SR)",
    "Recueil systématique (RS)",
    "Raccolta sistematica (RS)",
  ],
  fedNote: ["Domestic law, SR 1–9", "Landesrecht, SR 1–9", "Droit interne, RS 1–9", "Diritto interno, RS 1–9"],
  ctColl: [
    "One systematic collection each",
    "Je eine systematische Sammlung",
    "Un recueil systématique chacun",
    "Una raccolta sistematica ciascuno",
  ],
  munColl: ["Municipal regulations", "Gemeindereglemente", "Règlements communaux", "Regolamenti comunali"],
  notCollected: ["Not collected", "Nicht erfasst", "Non recensé", "Non censito"],
  treaties: [
    "International law (SR 0)",
    "Völkerrecht (SR 0)",
    "Droit international (RS 0)",
    "Diritto internazionale (RS 0)",
  ],
  acts: ["acts", "Erlasse", "actes", "atti"],
  checked: ["checked", "geprüft", "vérifiés", "verificati"],
  matrixTitle: [
    "Subject areas across Switzerland",
    "Sachgebiete in der ganzen Schweiz",
    "Domaines dans toute la Suisse",
    "Settori in tutta la Svizzera",
  ],
  matrixHelp: [
    "Rows are collections, columns the nine federal subject areas. Circle area counts acts. Select a circle to open it in the map.",
    "Zeilen sind Sammlungen, Spalten die neun Sachgebiete des Bundes. Die Kreisfläche zählt Erlasse. Kreis wählen, um ihn in der Karte zu öffnen.",
    "Les lignes sont les recueils, les colonnes les neuf domaines fédéraux. L’aire du cercle compte les actes. Sélectionnez un cercle pour l’ouvrir dans la carte.",
    "Le righe sono le raccolte, le colonne i nove settori federali. L’area del cerchio conta gli atti. Seleziona un cerchio per aprirlo nella mappa.",
  ],
  other: ["Unmatched", "Nicht zugeordnet", "Non rattaché", "Non attribuito"],
  otherHelp: [
    "Municipal law kept in the Basel-Stadt collection, and Ticino’s repealed acts under its old numbering",
    "Gemeinderecht in der Sammlung von Basel-Stadt sowie aufgehobene Tessiner Erlasse der alten Nummerierung",
    "Droit communal du recueil de Bâle-Ville et actes tessinois abrogés de l’ancienne numérotation",
    "Diritto comunale nella raccolta di Basilea Città e atti ticinesi abrogati della vecchia numerazione",
  ],
  mixed: [
    "spans two areas, placed under the first named",
    "umfasst zwei Bereiche, beim erstgenannten eingeordnet",
    "couvre deux domaines, classé sous le premier",
    "copre due settori, attribuito al primo",
  ],
  ownScheme: [
    "Orders its divisions differently from the federal collection. Each division is placed here by its subject.",
    "Ordnet die Abteilungen anders als der Bund. Jede Abteilung steht hier bei ihrem Sachgebiet.",
    "Ordonne ses divisions autrement que la Confédération. Chaque division figure ici sous sa matière.",
    "Ordina le divisioni diversamente dalla Confederazione. Ogni divisione figura qui sotto la sua materia.",
  ],
  mapped: [
    "Divisions that span two areas are placed under the first one named. Hover a circle for the canton’s own division names.",
    "Abteilungen mit zwei Bereichen stehen beim erstgenannten. Mit der Maus über einem Kreis erscheinen die Namen des Kantons.",
    "Les divisions couvrant deux domaines figurent sous le premier. Survolez un cercle pour voir les intitulés du canton.",
    "Le divisioni che coprono due settori figurano sotto il primo. Passa sopra un cerchio per vedere i titoli del Cantone.",
  ],
  mapTitle: ["Map of the collections", "Karte der Sammlungen", "Carte des recueils", "Mappa delle raccolte"],
  mapHelp: [
    "Select a block to zoom in. At the lowest level each tile is one act. Select it to see its checks.",
    "Block wählen zum Vergrössern. Auf der untersten Ebene ist jede Kachel ein Erlass. Wählen zeigt seine Prüfungen.",
    "Sélectionnez un bloc pour zoomer. Au dernier niveau, chaque tuile est un acte. Sélectionnez-la pour voir ses contrôles.",
    "Seleziona un blocco per ingrandire. All’ultimo livello ogni tessera è un atto. Selezionala per vederne i controlli.",
  ],
  root: ["Switzerland", "Schweiz", "Suisse", "Svizzera"],
  federal: ["Federal", "Bund", "Fédéral", "Federale"],
  up: ["Up one level", "Eine Ebene höher", "Remonter d’un niveau", "Livello superiore"],
  complete: [
    "All applicable checks",
    "Alle anwendbaren Prüfungen",
    "Tous les contrôles applicables",
    "Tutti i controlli applicabili",
  ],
  partial: ["Partly checked", "Teilweise geprüft", "En partie vérifiés", "Verificati in parte"],
  none: ["No checks run", "Keine Prüfung", "Sans contrôle", "Nessun controllo"],
  error: ["Confirmed error", "Bestätigter Fehler", "Erreur confirmée", "Errore confermato"],
  share: ["Share checked", "Anteil geprüft", "Part vérifiée", "Quota verificata"],
  size: ["Area = number of acts", "Fläche = Zahl der Erlasse", "Aire = nombre d’actes", "Area = numero di atti"],
  unlabelled: ["Group", "Gruppe", "Groupe", "Gruppo"],
  openAct: ["Show this act’s checks", "Prüfungen dieses Erlasses", "Contrôles de cet acte", "Controlli di questo atto"],
  source: ["Systematics", "Systematik", "Systématique", "Sistematica"],
};

const DOMAINS = ["1", "2", "3", "4", "5", "6", "7", "8", "9"];

function tr(lang) {
  const i = Math.max(0, L.indexOf(lang));
  return (k) => text[k][i] ?? text[k][0];
}
const pick = (labels, lang) => (!labels ? "" : labels[lang] || labels.en || labels.de || labels.fr || labels.it || "");

// Division of an act number inside its collection, following the collection's own rule.
export function divisionOf(number, coll) {
  const n = String(number).trim();
  const rule = coll?.rule || "digit";
  for (const p of coll?.prefixes || []) if (n.startsWith(p + " ")) return p;
  if (rule === "letter") return n.charAt(0).toUpperCase();
  if (rule === "roman") return n.split(/\s+/)[0];
  if (rule === "int") return n.split(".")[0];
  if (rule === "range") {
    const v = parseInt(n, 10);
    for (const [lo, hi, key] of coll.ranges || []) if (v >= lo && v <= hi) return key;
    return "?";
  }
  const head = n.split(".")[0];
  if (coll?.long && /^[0-9]{4,}$/.test(head)) return head.slice(0, coll.long);
  const m = n.match(/^[0-9]/);
  return m ? m[0] : n.charAt(0) || "?";
}

// Second level: the number up to its second significant character ("21", "1.1", "A 1").
function subgroupOf(number) {
  const n = String(number).trim();
  let seen = 0;
  for (let i = 0; i < n.length; i++) {
    if (/[0-9A-Za-z]/.test(n[i]) && ++seen === 2) return n.slice(0, i + 1);
  }
  return n;
}

function stats(acts) {
  let complete = 0,
    partial = 0,
    none = 0,
    errors = 0,
    flagged = 0;
  for (const r of acts) {
    if (r.progress === "complete") complete++;
    else if (r.progress === "partial") partial++;
    else none++;
    if (r.checks[0] > 0) errors++;
    if (r.flagged) flagged++;
  }
  return {
    n: acts.length,
    complete,
    partial,
    none,
    errors,
    flagged,
    share: acts.length ? (complete + partial) / acts.length : 0,
  };
}

const naturalKey = (a, b) => String(a).localeCompare(String(b), "en", { numeric: true });

export function buildTree(model, structure, lang) {
  const t = tr(lang);
  const colls = structure?.collections || {};
  const sr2 = structure?.sr2 || {};
  const root = { id: "root", label: t("root"), depth: 0, children: [] };
  const codes = Object.keys(model.groups);
  for (const code of codes) {
    const acts = model.groups[code].acts;
    if (!acts.length) continue;
    const coll = colls[code] || {};
    const jur = {
      id: code,
      code,
      label: code === "CH" ? t("federal") + " · " + (coll.abbr || "SR") : cantonName(code, lang),
      short: code,
      abbr: coll.abbr || "",
      depth: 1,
      children: [],
    };
    const byDiv = new Map();
    for (const r of acts) {
      const d = divisionOf(r.number, coll);
      if (!byDiv.has(d)) byDiv.set(d, []);
      byDiv.get(d).push(r);
    }
    for (const [d, list] of [...byDiv].sort((a, b) => naturalKey(a[0], b[0]))) {
      const info = coll.divisions?.[d];
      const div = {
        id: code + "|" + d,
        code,
        key: d,
        domain: info?.domain || "",
        mixed: !!info?.mixed,
        label: (coll.abbr ? coll.abbr + " " : "") + d,
        name: pick(info?.label, lang),
        depth: 2,
        children: [],
      };
      if (coll.rule === "range" || coll.flat) {
        div.children = list.map((r) => leaf(r, div, 3));
      } else {
        const bySub = new Map();
        for (const r of list) {
          const s = subgroupOf(r.number);
          if (!bySub.has(s)) bySub.set(s, []);
          bySub.get(s).push(r);
        }
        const subs = [...bySub].sort((a, b) => naturalKey(a[0], b[0]));
        if (subs.length === 1) div.children = list.map((r) => leaf(r, div, 3));
        else
          for (const [s, rows] of subs) {
            const name = code === "CH" ? pick(sr2[s.replace(/\D/g, "")], lang) : "";
            const sub = {
              id: div.id + "|" + s,
              code,
              key: s,
              label: (coll.abbr ? coll.abbr + " " : "") + s,
              name,
              depth: 3,
              children: [],
            };
            sub.children = rows.map((r) => leaf(r, sub, 4));
            div.children.push(sub);
          }
      }
      jur.children.push(div);
    }
    root.children.push(jur);
  }
  const fill = (node, parent) => {
    node.parent = parent || null;
    if (node.act) return [node.act];
    const all = node.children.flatMap((c) => fill(c, node));
    node.stats = stats(all);
    node.value = all.length;
    return all;
  };
  fill(root);
  const index = new Map();
  const walk = (n) => {
    index.set(n.id, n);
    n.children?.forEach(walk);
  };
  walk(root);
  return { root, index };
}

function leaf(r, parent, depth) {
  return {
    id: r.key,
    act: r,
    code: r.code,
    label: r.number,
    name: r.title,
    depth,
    value: 1,
    stats: stats([r]),
  };
}

// Squarified treemap (Bruls, Huizing, van Wijk) on a w×h rectangle.
export function squarify(items, x, y, w, h) {
  const out = [];
  const total = items.reduce((a, b) => a + b.value, 0);
  if (!total || w <= 0 || h <= 0) return out;
  const scale = (w * h) / total;
  const rest = items.map((it) => ({ it, a: it.value * scale })).sort((p, q) => q.a - p.a);
  let rx = x,
    ry = y,
    rw = w,
    rh = h;
  const worst = (row, side) => {
    const s = row.reduce((a, b) => a + b.a, 0);
    let max = 0,
      min = Infinity;
    for (const r of row) {
      max = Math.max(max, r.a);
      min = Math.min(min, r.a);
    }
    return Math.max((side * side * max) / (s * s), (s * s) / (side * side * min));
  };
  let i = 0;
  while (i < rest.length) {
    const side = Math.min(rw, rh);
    const row = [rest[i++]];
    while (i < rest.length && worst([...row, rest[i]], side) <= worst(row, side)) row.push(rest[i++]);
    const s = row.reduce((a, b) => a + b.a, 0);
    if (rw >= rh) {
      const cw = s / rh;
      let cy = ry;
      for (const r of row) {
        const ch = r.a / cw;
        out.push({ it: r.it, x: rx, y: cy, w: cw, h: ch });
        cy += ch;
      }
      rx += cw;
      rw -= cw;
    } else {
      const ch = s / rw;
      let cx = rx;
      for (const r of row) {
        const cw = r.a / ch;
        out.push({ it: r.it, x: cx, y: ry, w: cw, h: ch });
        cx += cw;
      }
      ry += ch;
      rh -= ch;
    }
  }
  return out;
}

const tint = (share) => `color-mix(in srgb, var(--teal) ${Math.round(12 + 78 * share)}%, var(--surface))`;
// 100 % only when every act was checked; otherwise one decimal, capped at 99.9 % (as coverage.js).
const pct = (v, lang) => fmtNum(v >= 1 ? 100 : Math.min(99.9, Math.round(v * 1000) / 10), lang) + "%";

function summary(node, lang, t) {
  const st = node.stats;
  const num = (n) => fmtNum(n, lang);
  return [
    node.act
      ? node.code + " " + node.label + " · " + (node.name || "")
      : node.label + (node.name ? " · " + node.name : ""),
    node.act ? t(node.act.progress) : num(st.n) + " " + t("acts") + " · " + pct(st.share, lang) + " " + t("checked"),
    st.errors ? num(st.errors) + " · " + t("error") : "",
  ]
    .filter(Boolean)
    .join(" — ");
}

function tileStyle(node) {
  if (node.act) return "";
  return `background:${tint(node.stats.share)}`;
}

function renderTreemap(el, tree, focusId, lang, t) {
  const focus = tree.index.get(focusId) || tree.root;
  const box = el.querySelector(".st-tm");
  const crumbs = [];
  for (let n = focus; n; n = n.parent) crumbs.unshift(n);
  el.querySelector(".st-crumbs").innerHTML =
    crumbs
      .map((n, i) =>
        i === crumbs.length - 1
          ? `<strong>${h(n.label)}${n.name ? " · " + h(n.name) : ""}</strong>`
          : `<button type="button" data-tm="${h(n.id)}" title="${h(n.name || "")}">${h(n.label)}</button>`,
      )
      .join('<span aria-hidden="true">›</span>') +
    (focus.parent
      ? ` <button type="button" class="st-up" data-tm="${h(focus.parent.id)}" aria-label="${h(t("up"))}">↖</button>`
      : "");
  const width = box.clientWidth || 1000;
  const height = box.clientHeight || 520;
  const rects = squarify(focus.children, 0, 0, width, height);
  const head = 20;
  const html = rects
    .map(({ it, x, y, w, h: hh }) => {
      const big = w > 54 && hh > 30;
      const cls = it.act ? `st-leaf ${it.act.progress}${it.act.checks[0] > 0 ? " st-err" : ""}` : "st-node";
      const label = it.act ? it.label : it.short || it.label;
      let inner = "";
      if (!it.act && it.children?.length && w > 24 && hh > head + 12) {
        const kids = squarify(it.children, 2, big ? head : 2, w - 4, hh - (big ? head : 2) - 2);
        inner = kids
          .map(({ it: k, x: kx, y: ky, w: kw, h: kh }) => {
            const kc = k.act ? `st-kid ${k.act.progress}${k.act.checks[0] > 0 ? " st-err" : ""}` : "st-kid";
            const kl = kw > 46 && kh > 18 && !k.act ? `<span>${h(k.key || k.short || k.label)}</span>` : "";
            const err = !k.act && k.stats.errors ? '<i class="st-dot"></i>' : "";
            return `<span class="${kc}" style="left:${kx}px;top:${ky}px;width:${Math.max(0, kw - 1)}px;height:${Math.max(0, kh - 1)}px;${tileStyle(k)}" title="${h(summary(k, lang, t))}">${kl}${err}</span>`;
          })
          .join("");
      }
      const err = !it.act && it.stats.errors ? '<i class="st-dot"></i>' : "";
      const target = it.act ? `data-act-open="${h(it.id)}"` : `data-tm="${h(it.id)}"`;
      return `<button type="button" class="${cls}" ${target} style="left:${x}px;top:${y}px;width:${Math.max(0, w - 2)}px;height:${Math.max(0, hh - 2)}px;${it.act ? "" : inner ? "" : tileStyle(it)}" title="${h(summary(it, lang, t))}" aria-label="${h(summary(it, lang, t))}">
        ${big ? `<b class="st-label">${h(label)}${it.name && !it.act && w > 110 ? ` <em>${h(it.name)}</em>` : ""}</b>` : ""}${it.act && w > 110 && hh > 52 ? `<small class="st-title">${h(it.name || "")}</small>` : ""}${err}${inner}</button>`;
    })
    .join("");
  box.innerHTML = html;
  box.dataset.focus = focus.id;
  el.querySelector(".st-focus-stats").innerHTML = focus.stats
    ? `<b>${fmtNum(focus.stats.n, lang)}</b> ${t("acts")} · <b>${pct(focus.stats.share, lang)}</b> ${t("checked")}${focus.stats.errors ? ` · <b class="st-bad">${fmtNum(focus.stats.errors, lang)}</b> ${t("error")}` : ""}`
    : "";
}

function matrix(tree, structure, lang, t) {
  const domains = structure?.domains || {};
  const rows = tree.root.children;
  const cell = new Map();
  let max = 1;
  for (const j of rows) {
    for (const d of j.children) {
      const dom = j.code === "CH" ? d.key : d.domain || "other";
      const k = j.code + "|" + dom;
      if (!cell.has(k)) cell.set(k, []);
      cell.get(k).push(d);
    }
  }
  for (const list of cell.values())
    max = Math.max(
      max,
      list.reduce((a, d) => a + d.value, 0),
    );
  const cols = [...DOMAINS, "other"];
  const anyOther = [...cell.keys()].some((k) => k.endsWith("|other"));
  const shown = anyOther ? cols : DOMAINS;
  const short = structure?.short || {};
  const headers = shown
    .map((d) => {
      const full = d === "other" ? t("other") : pick(domains[d], lang);
      const brief = d === "other" ? t("other") : pick(short[d], lang) || full;
      return `<th scope="col" title="${h(d === "other" ? t("otherHelp") : full)}"><span><b>${d === "other" ? "–" : d}</b> ${h(brief)}</span></th>`;
    })
    .join("");
  const body = rows
    .map((j) => {
      const coll = structure?.collections?.[j.code] || {};
      const own = j.code !== "CH" && Object.entries(coll.divisions || {}).some(([k, d]) => d.domain && d.domain !== k);
      const cells = shown
        .map((d) => {
          const list = cell.get(j.code + "|" + d) || [];
          const n = list.reduce((a, x) => a + x.value, 0);
          if (!n) return `<td></td>`;
          const done = list.reduce((a, x) => a + x.stats.complete + x.stats.partial, 0);
          const errs = list.reduce((a, x) => a + x.stats.errors, 0);
          const r = Math.max(3, Math.sqrt(n / max) * 17);
          const target = list.length === 1 ? list[0].id : j.id;
          const names = list
            .map((x) => x.label + (x.name ? " " + x.name : "") + (x.mixed ? " (" + t("mixed") + ")" : ""))
            .join(" · ");
          const label = `${j.label} — ${names} — ${fmtNum(n, lang)} ${t("acts")}, ${pct(done / n, lang)} ${t("checked")}${errs ? ", " + errs + " " + t("error") : ""}`;
          return `<td><button type="button" data-tm="${h(target)}" data-scroll title="${h(label)}" aria-label="${h(label)}">
            <svg viewBox="-18 -18 36 36" aria-hidden="true"><circle r="${r.toFixed(1)}" style="fill:${tint(done / n)}"/>${errs ? `<circle class="st-ring" r="${(r + 2.2).toFixed(1)}"/>` : ""}</svg></button></td>`;
        })
        .join("");
      const name = j.code === "CH" ? t("federal") : cantonName(j.code, lang);
      return `<tr${j.code === "CH" ? ' class="st-fed"' : ""}><th scope="row" title="${h(own ? t("ownScheme") : "")}"><b>${h(j.code)}</b> <span>${h(name)}</span>${coll.abbr ? ` <small>${h(coll.abbr)}</small>` : ""}${own ? ' <sup aria-hidden="true">*</sup>' : ""}</th>${cells}</tr>`;
    })
    .join("");
  return `<div class="st-matrix-wrap"><table class="st-matrix"><thead><tr><td></td>${headers}</tr></thead><tbody>${body}</tbody></table></div>
    <p class="st-note"><sup>*</sup> ${h(t("ownScheme"))} ${h(t("mapped"))}</p>`;
}

function tiers(tree, structure, lang, t) {
  const num = (n) => fmtNum(n, lang);
  const fed = tree.index.get("CH");
  const cts = tree.root.children.filter((c) => c.code !== "CH");
  const ctN = cts.reduce((a, c) => a + c.value, 0);
  const ctDone = cts.reduce((a, c) => a + c.stats.complete + c.stats.partial, 0);
  const bar = (st) =>
    `<span class="st-bar" aria-hidden="true"><span class="complete" style="flex:${st.complete}"></span><span class="partial" style="flex:${st.partial}"></span><span class="none" style="flex:${st.none}"></span></span>`;
  const ctStats = cts.reduce(
    (a, c) => ({
      complete: a.complete + c.stats.complete,
      partial: a.partial + c.stats.partial,
      none: a.none + c.stats.none,
    }),
    { complete: 0, partial: 0, none: 0 },
  );
  const squares = cts
    .map(
      (c) =>
        `<button type="button" data-tm="${h(c.id)}" data-scroll style="flex:${c.value};background:${tint(c.stats.share)}" title="${h(summary(c, lang, t))}" aria-label="${h(summary(c, lang, t))}"><span>${h(c.code)}</span></button>`,
    )
    .join("");
  const fedDivs = fed
    ? fed.children
        .map(
          (d) =>
            `<button type="button" data-tm="${h(d.id)}" data-scroll style="flex:${d.value};background:${tint(d.stats.share)}" title="${h(summary(d, lang, t))}" aria-label="${h(summary(d, lang, t))}"><span>${h(d.key)}</span></button>`,
        )
        .join("")
    : "";
  return `<div class="st-tiers">
    <div class="st-tier">
      <div class="st-tier-head"><span class="st-level">1</span><div><h3>${t("tierFed")}</h3><p>${t("fedColl")}</p></div></div>
      ${fed ? `<div class="st-strip">${fedDivs}</div><p class="st-tier-num"><b>${num(fed.value)}</b> ${t("acts")} · ${pct(fed.stats.share, lang)} ${t("checked")} · ${t("fedNote")}</p>${bar(fed.stats)}` : ""}
      <p class="st-out"><span class="st-hatch"></span>${t("treaties")} · ${t("notCollected")}</p>
    </div>
    <div class="st-tier">
      <div class="st-tier-head"><span class="st-level">2</span><div><h3>${t("tierCt")}</h3><p>${t("ctColl")}</p></div></div>
      <div class="st-strip">${squares}</div>
      <p class="st-tier-num"><b>${num(ctN)}</b> ${t("acts")} · ${pct(ctN ? ctDone / ctN : 0, lang)} ${t("checked")}</p>${bar(ctStats)}
    </div>
    <div class="st-tier st-off">
      <div class="st-tier-head"><span class="st-level">3</span><div><h3>${t("tierMun")}</h3><p>${t("munColl")}</p></div></div>
      <div class="st-strip st-hatch-strip"></div>
      <p class="st-tier-num">${t("notCollected")}</p>
    </div>
  </div>`;
}

export function structureSection(model, structure, lang) {
  const t = tr(lang);
  const tree = buildTree(model, structure, lang);
  const legend = `<div class="st-legend">
      <span><i class="st-sw complete"></i>${t("complete")}</span>
      <span><i class="st-sw partial"></i>${t("partial")}</span>
      <span><i class="st-sw none"></i>${t("none")}</span>
      <span><i class="st-scale"></i>${t("share")} 0 → 100%</span>
      <span><i class="st-dot st-static"></i>${t("error")}</span>
      <span>${t("size")}</span></div>`;
  const html = `<section class="st" id="cv-structure" tabindex="-1">
    <div class="cv-line cv-section-head"><h2>${t("title")}</h2></div>
    <p class="st-lead">${t("lead")}</p>
    ${tiers(tree, structure, lang, t)}
    <div class="st-grid">
      <div class="st-col">
        <h3>${t("matrixTitle")}</h3><p class="st-help">${t("matrixHelp")}</p>
        ${matrix(tree, structure, lang, t)}
      </div>
      <div class="st-col st-mapcol" id="st-map" tabindex="-1">
        <h3>${t("mapTitle")}</h3><p class="st-help">${t("mapHelp")}</p>
        <nav class="st-crumbs" aria-label="${h(t("mapTitle"))}"></nav>
        <div class="st-focus-stats"></div>
        <div class="st-tm" role="group" aria-label="${h(t("mapTitle"))}"></div>
        ${legend}
      </div>
    </div>
  </section>`;
  return { html, tree, t };
}

export function wireStructure(box, tree, lang, t, { focus = "root", onAct, onFocus } = {}) {
  const el = box.querySelector("#cv-structure");
  if (!el) return;
  let current = tree.index.has(focus) ? focus : "root";
  const draw = () => renderTreemap(el, tree, current, lang, t);
  el.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || !el.contains(b)) return;
    if (b.dataset.actOpen) {
      onAct?.(b.dataset.actOpen);
      return;
    }
    if (b.dataset.tm) {
      current = b.dataset.tm;
      draw();
      onFocus?.(current === "root" ? "" : current);
      if ("scroll" in b.dataset) {
        const map = el.querySelector("#st-map");
        if (map.getBoundingClientRect().top < 0 || map.getBoundingClientRect().top > innerHeight * 0.6)
          map.scrollIntoView({ block: "start", behavior: "smooth" });
      }
      el.querySelector(".st-crumbs strong")?.setAttribute("tabindex", "-1");
    }
  });
  let w = 0;
  const ro = new ResizeObserver(() => {
    const nw = el.querySelector(".st-tm").clientWidth;
    if (nw !== w) {
      w = nw;
      draw();
    }
  });
  ro.observe(el.querySelector(".st-tm"));
  draw();
}
