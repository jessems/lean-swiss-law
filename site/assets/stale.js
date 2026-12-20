// Findings · cantonal acts that still cite long-repealed federal law (data: site/data/stale.json,
// built by tools/stale_refs.py from the federal reference check, LexFind's current texts and a review).
import { escHtml as h, buildHash, foldText } from "./state.js";
import { cantonName, fmtNum } from "./i18n.js";

const L = {
  title: ["{n} cantonal acts still cite repealed federal law", "{n} kantonale Erlasse verweisen auf aufgehobenes Bundesrecht", "{n} actes cantonaux renvoient à du droit fédéral abrogé", "{n} atti cantonali rinviano a diritto federale abrogato"],
  lead: [
    "These provisions are in force today and still apply, or point to, a federal act repealed at least {y} years ago. Each case was checked against the canton’s current official text (LexFind copy, {d}) and read in context. In {a} of the {n} acts the canton has amended the act since the federal repeal.",
    "Diese Bestimmungen gelten heute und wenden ein Bundesgesetz oder eine Verordnung an, die seit mindestens {y} Jahren aufgehoben ist, oder verweisen darauf. Jeder Fall wurde am aktuellen amtlichen Text geprüft (Kopie von LexFind, {d}) und im Zusammenhang gelesen. Bei {a} der {n} Erlasse hat der Kanton den Erlass nach der Aufhebung geändert.",
    "Ces dispositions sont en vigueur et appliquent un acte fédéral abrogé depuis au moins {y} ans, ou y renvoient. Chaque cas a été vérifié dans le texte officiel actuel (copie LexFind, {d}) et lu dans son contexte. Pour {a} des {n} actes, le canton a modifié l’acte après l’abrogation fédérale.",
    "Queste disposizioni sono in vigore e applicano un atto federale abrogato da almeno {y} anni, o vi rinviano. Ogni caso è stato verificato nel testo ufficiale attuale (copia LexFind, {d}) e letto nel suo contesto. Per {a} dei {n} atti il Cantone ha modificato l’atto dopo l’abrogazione federale.",
  ],
  caveat: [
    "A stale reference is not automatically a legal error: courts may read it as pointing to the successor law. It shows where a text was not updated. The selection covers federal acts cited by at least three cantons; it is not a complete list.",
    "Ein veralteter Verweis ist nicht automatisch ein Rechtsfehler: Gerichte können ihn auf das Nachfolgegesetz beziehen. Er zeigt, wo ein Text nicht nachgeführt wurde. Ausgewählt sind Bundeserlasse, auf die mindestens drei Kantone verweisen; die Liste ist nicht vollständig.",
    "Un renvoi obsolète n’est pas forcément une erreur juridique : les tribunaux peuvent le lire comme visant la loi qui a pris le relais. Il montre où un texte n’a pas été mis à jour. La sélection porte sur les actes fédéraux cités par au moins trois cantons ; la liste n’est pas exhaustive.",
    "Un rinvio obsoleto non è per forza un errore giuridico: i tribunali possono riferirlo alla legge successiva. Mostra dove un testo non è stato aggiornato. La selezione riguarda gli atti federali citati da almeno tre Cantoni; l’elenco non è completo.",
  ],
  repealed: ["repealed", "aufgehoben", "abrogé", "abrogato"],
  cantons: ["cantons", "Kantone", "cantons", "Cantoni"],
  confirmed: ["Canton’s own provision", "Eigene Bestimmung des Kantons", "Disposition propre du canton", "Disposizione propria del Cantone"],
  shared_agreement: ["Intercantonal agreement (same text in every party)", "Interkantonale Vereinbarung (gleicher Text bei allen Parteien)", "Accord intercantonal (même texte chez chaque partie)", "Accordo intercantonale (stesso testo per ogni parte)"],
  not_an_error: ["Not an error (preamble or history)", "Kein Fehler (Ingress oder Geschichte)", "Pas une erreur (préambule ou historique)", "Non un errore (preambolo o storia)"],
  our_misreading: ["Our misreading (fixed)", "Unser Lesefehler (behoben)", "Erreur de lecture de notre part (corrigée)", "Nostro errore di lettura (corretto)"],
  since: ["current version since", "geltende Fassung seit", "version en vigueur depuis", "versione in vigore dal"],
  amended: ["amended after the repeal", "nach der Aufhebung geändert", "modifié après l’abrogation", "modificato dopo l’abrogazione"],
  refs: ["references", "Verweise", "renvois", "rinvii"],
  ref1: ["reference", "Verweis", "renvoi", "rinvio"],
  map: ["In the map", "Auf der Karte", "Sur la carte", "Sulla mappa"],
  pdf: ["Official PDF", "Amtliches PDF", "PDF officiel", "PDF ufficiale"],
  search: ["Search canton, act or text", "Kanton, Erlass oder Text suchen", "Rechercher canton, acte ou texte", "Cerca Cantone, atto o testo"],
  all: ["All verdicts", "Alle Bewertungen", "Tous les verdicts", "Tutte le valutazioni"],
  shown: ["federal acts shown", "Bundeserlasse angezeigt", "actes fédéraux affichés", "atti federali mostrati"],
  shown1: ["federal act shown", "Bundeserlass angezeigt", "acte fédéral affiché", "atto federale mostrato"],
  method: ["How this list was made", "Wie die Liste entstand", "Méthode", "Metodo"],
  methodText: [
    "Source: the federal reference check over all cantonal acts (class “act repealed”, citing act in force, federal act repealed at least {y} years before the snapshot), grouped by federal act and kept when acts of three or more cantons cite it. Every citing act was looked up on LexFind on {d}: in force, current version date, and whether the cited words are still in the current official PDF. Each reference was then read and sorted by hand. Rows marked “our misreading” led to three fixes in the reference reader.",
    "Quelle: die Prüfung der Bundesverweise in allen kantonalen Erlassen (Klasse «Erlass aufgehoben», verweisender Erlass in Kraft, Bundeserlass seit mindestens {y} Jahren vor dem Stichtag aufgehoben), gruppiert nach Bundeserlass und aufgenommen, wenn Erlasse aus drei oder mehr Kantonen darauf verweisen. Jeder verweisende Erlass wurde am {d} auf LexFind nachgeschlagen: in Kraft, Datum der geltenden Fassung und ob die zitierten Worte im aktuellen amtlichen PDF stehen. Danach wurde jeder Verweis von Hand gelesen und eingeordnet. Die als «Lesefehler» markierten Fälle führten zu drei Korrekturen im Verweisleser.",
    "Source : le contrôle des renvois fédéraux dans tous les actes cantonaux (classe « acte abrogé », acte citant en vigueur, acte fédéral abrogé depuis au moins {y} ans à la date du relevé), regroupés par acte fédéral et retenus lorsque des actes de trois cantons ou plus le citent. Chaque acte citant a été consulté sur LexFind le {d} : en vigueur, date de la version actuelle et présence des mots cités dans le PDF officiel actuel. Chaque renvoi a ensuite été lu et classé à la main. Les cas « erreur de lecture » ont conduit à trois corrections du lecteur de renvois.",
    "Fonte: il controllo dei rinvii federali in tutti gli atti cantonali (classe «atto abrogato», atto citante in vigore, atto federale abrogato da almeno {y} anni alla data del rilevamento), raggruppati per atto federale e mantenuti quando atti di tre o più Cantoni lo citano. Ogni atto citante è stato consultato su LexFind il {d}: in vigore, data della versione attuale e presenza delle parole citate nel PDF ufficiale attuale. Ogni rinvio è stato poi letto e classificato a mano. I casi «errore di lettura» hanno portato a tre correzioni del lettore dei rinvii.",
  ],
};
const ORDER = ["confirmed", "shared_agreement", "not_an_error", "our_misreading"];

export function renderStale(root, { lang }, params, data) {
  const i = Math.max(0, ["en", "de", "fr", "it"].indexOf(lang));
  const s = (k) => L[k][i];
  const num = (n) => fmtNum(n, lang);
  const T = data.total;
  const fill = (str) =>
    str.replace("{n}", num(T.confirmed)).replace("{n}", num(T.confirmed)).replace("{a}", num(T.confirmed_amended_after_repeal))
      .replaceAll("{y}", num(T.min_age_years)).replaceAll("{d}", T.checked);
  const title = (t) => t[lang] || t.de || t.fr || t.it || t.original || "";
  const act = (a) => `<li class="stl-act">
      <div><b>${h(a.canton)} ${h(a.number)}</b> · ${h(title(a.title))}</div>
      <div class="muted">${h(cantonName(a.canton, lang))} · ${s("since")} ${h(a.current_since)}${a.amended_after_repeal ? ` · <strong>${s("amended")}</strong>` : ""} · ${num(a.refs.length)} ${s(a.refs.length === 1 ? "ref1" : "refs")}
        ${a.official_pdf || a.lexfind_pdf ? ` · <a href="${h(a.official_pdf || a.lexfind_pdf)}" target="_blank" rel="noopener noreferrer">${s("pdf")} ↗</a>` : ""}
        · <a href="${h(buildHash("explore", { canton: a.canton, list: a.canton, filter: "all", q: a.number, exact: "1" }))}">${s("map")} →</a></div>
      <blockquote lang="${h(a.lang)}">${h(a.refs[0].excerpt)}</blockquote>
      ${a.note ? `<p class="muted" lang="en">${h(a.note)}</p>` : ""}
    </li>`;
  const group = (g, verdict) => {
    const acts = g.acts.filter((a) => (verdict ? a.verdict === verdict : true));
    if (!acts.length) return "";
    return ORDER.filter((v) => acts.some((a) => a.verdict === v))
      .map((v) => `<details ${v === "confirmed" ? "open" : ""}><summary>${s(v)} · ${num(acts.filter((a) => a.verdict === v).length)}</summary>
        <ul class="stl-acts">${acts.filter((a) => a.verdict === v).map(act).join("")}</ul></details>`)
      .join("");
  };
  root.innerHTML = `<div class="container review-intro stale">
    <p class="eyebrow">${s("confirmed")} · ${h(T.checked)}</p>
    <h1>${fill(s("title"))}</h1>
    <p>${fill(s("lead"))}</p>
    <p class="muted">${s("caveat")}</p>
    <div class="review-actions"><a class="btn btn-sm" download href="./data/downloads/stale_references.csv">CSV ↓</a>
      <a class="btn btn-sm" download href="./data/stale.json">JSON ↓</a></div>
    <div class="review-actions">
      <select id="stale-verdict">${['<option value="">' + s("all") + "</option>", ...ORDER.map((v) => `<option value="${v}"${v === "confirmed" ? " selected" : ""}>${s(v)}</option>`)].join("")}</select>
      <input id="stale-search" type="search" placeholder="${s("search")}" aria-label="${s("search")}">
    </div>
    <p class="muted" role="status" id="stale-count"></p>
    <div id="stale-groups"></div>
    <details class="panel"><summary>${s("method")}</summary><p>${fill(s("methodText"))}</p></details>
  </div>`;
  const sel = root.querySelector("#stale-verdict"), q = root.querySelector("#stale-search");
  if (params.verdict !== undefined && (params.verdict === "" || ORDER.includes(params.verdict))) sel.value = params.verdict;
  if (params.q) q.value = params.q;
  const draw = () => {
    const v = sel.value, f = foldText(q.value.trim());
    const shown = data.federal
      .map((g) => ({ ...g, acts: g.acts.filter((a) => (!v || a.verdict === v) && (!f || foldText([g.sr, g.title, a.canton, a.number, title(a.title), cantonName(a.canton, lang), ...a.refs.map((r) => r.excerpt)].join(" ")).includes(f))) }))
      .filter((g) => g.acts.length);
    root.querySelector("#stale-count").textContent = `${num(shown.length)} ${s(shown.length === 1 ? "shown1" : "shown")}`;
    root.querySelector("#stale-groups").innerHTML = shown
      .map((g) => `<article class="panel review-item">
        <div class="eyebrow">SR ${h(g.sr)} · ${s("repealed")} ${h(g.repealed)}${g.cantons.length ? ` · ${num(g.cantons.length)} ${s("cantons")}: ${g.cantons.map(h).join(", ")}` : ""}</div>
        <h2>${h(g.title)}</h2>${group(g, "")}</article>`)
      .join("");
  };
  sel.onchange = q.oninput = draw;
  draw();
}
