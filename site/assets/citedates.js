// Findings · cantonal citations of federal acts with a date that is not the act's date (data: site/data/cited_dates.json,
// built by tools/cited_dates.py from the federal reference check, LexFind's current texts and a review by hand).
import { escHtml as h, buildHash } from "./state.js";
import { cantonName, fmtNum } from "./i18n.js";

const L = {
  title: ["{n} cantonal acts cite a federal act with the wrong date", "{n} kantonale Erlasse zitieren einen Bundeserlass mit falschem Datum", "{n} actes cantonaux citent un acte fédéral avec une date erronée", "{n} atti cantonali citano un atto federale con una data errata"],
  lead: [
    "In {c} cantons, an act in force names a federal act correctly but gives it a date it does not have: the Criminal Code “of 21 December 1973” (it is of 1937), the Code of Obligations “of 30 March 1991” (1911). Each citation was read in context, and the wrong date is still in the current official text (LexFind copy, {d}).",
    "In {c} Kantonen nennt ein geltender Erlass einen Bundeserlass richtig, gibt ihm aber ein Datum, das er nicht hat: das Strafgesetzbuch «vom 21. Dezember 1973» (es ist von 1937), das Obligationenrecht «vom 30. März 1991» (1911). Jedes Zitat wurde im Zusammenhang gelesen; das falsche Datum steht noch im aktuellen amtlichen Text (Kopie von LexFind, {d}).",
    "Dans {c} cantons, un acte en vigueur cite correctement un acte fédéral mais lui donne une date qu’il n’a pas : le Code pénal « du 21 décembre 1973 » (il date de 1937), le Code des obligations « du 30 mars 1991 » (1911). Chaque citation a été lue dans son contexte ; la date erronée figure toujours dans le texte officiel actuel (copie LexFind, {d}).",
    "In {c} Cantoni un atto in vigore cita correttamente un atto federale ma gli attribuisce una data che non ha: il Codice penale «del 21 dicembre 1973» (è del 1937), il Codice delle obbligazioni «del 30 marzo 1991» (1911). Ogni citazione è stata letta nel suo contesto; la data errata figura ancora nel testo ufficiale attuale (copia LexFind, {d}).",
  ],
  caveat: [
    "A wrong date rarely changes which act is meant: the name settles it. It is a slip that a reader has to correct. The list covers citations whose date the reference reader saw next to the name; it is not complete.",
    "Ein falsches Datum ändert selten, welcher Erlass gemeint ist: der Name entscheidet. Es ist ein Versehen, das die Leserin korrigieren muss. Erfasst sind Zitate, bei denen der Verweisleser das Datum neben dem Namen fand; die Liste ist nicht vollständig.",
    "Une date erronée change rarement l’acte visé : le nom le désigne. C’est une coquille que le lecteur doit corriger. La liste couvre les citations dont le lecteur de renvois a vu la date à côté du nom ; elle n’est pas exhaustive.",
    "Una data errata cambia di rado l’atto inteso: lo designa il nome. È una svista che il lettore deve correggere. L’elenco copre le citazioni di cui il lettore dei rinvii ha visto la data accanto al nome; non è completo.",
  ],
  cited: ["cited as", "zitiert als", "cité comme", "citato come"],
  actual: ["actual date", "tatsächliches Datum", "date réelle", "data effettiva"],
  wrong_date: ["Wrong date, right act", "Falsches Datum, richtiger Erlass", "Date erronée, bon acte", "Data errata, atto giusto"],
  predecessor: ["Cites an earlier federal act, since repealed", "Zitiert einen früheren, inzwischen aufgehobenen Bundeserlass", "Cite un acte fédéral antérieur, abrogé depuis", "Cita un atto federale precedente, nel frattempo abrogato"],
  predecessorNote: [
    "The date is that of the federal act this one replaced. These citations point to repealed law; our reference reader had mostly read them as citing the current act.",
    "Das Datum ist jenes des Bundeserlasses, den dieser ersetzt hat. Diese Zitate verweisen auf aufgehobenes Recht; unser Verweisleser hatte sie meist dem geltenden Erlass zugeordnet.",
    "La date est celle de l’acte fédéral que celui-ci a remplacé. Ces citations visent du droit abrogé ; notre lecteur de renvois les avait le plus souvent attribuées à l’acte actuel.",
    "La data è quella dell’atto federale sostituito da questo. Queste citazioni rinviano a diritto abrogato; il nostro lettore dei rinvii le aveva per lo più attribuite all’atto attuale.",
  ],
  misread: ["Not findings about the cantonal text", "Keine Befunde zum kantonalen Text", "Pas des constats sur le texte cantonal", "Non risultati sul testo cantonale"],
  misreadNote: [
    "Mostly, the date showed that our reference reader took the wrong act: a cantonal act of the same name, or a later federal act. They are listed so that a fix to the reader can be checked.",
    "Meist zeigte das Datum, dass unser Verweisleser den falschen Erlass annahm: einen kantonalen Erlass gleichen Namens oder einen späteren Bundeserlass. Sie sind aufgeführt, damit eine Korrektur des Lesers überprüft werden kann.",
    "Le plus souvent, la date a montré que notre lecteur de renvois avait pris le mauvais acte : un acte cantonal du même nom, ou un acte fédéral postérieur. Ils sont listés pour qu’une correction du lecteur puisse être vérifiée.",
    "Per lo più la data ha mostrato che il nostro lettore dei rinvii aveva preso l’atto sbagliato: un atto cantonale con lo stesso nome o un atto federale successivo. Sono elencati per poter verificare una correzione del lettore.",
  ],
  successor: ["a later federal act", "ein späterer Bundeserlass", "un acte fédéral postérieur", "un atto federale successivo"],
  cantonal_act: ["a cantonal act of the same name", "ein kantonaler Erlass gleichen Namens", "un acte cantonal du même nom", "un atto cantonale con lo stesso nome"],
  not_an_error: ["not an error", "kein Fehler", "pas une erreur", "non un errore"],
  unclear: ["unclear", "unklar", "incertain", "incerto"],
  pdf: ["Official PDF", "Amtliches PDF", "PDF officiel", "PDF ufficiale"],
  map: ["In the map", "Auf der Karte", "Sur la carte", "Sulla mappa"],
  method: ["How this list was made", "Wie die Liste entstand", "Méthode", "Metodo"],
  methodText: [
    "Source: every reference of the federal reference check in a cantonal act in force that was resolved to a federal act whose title carries a date, where the citation writes a date in the name or right after it and that date is not the act’s. {t} citations in {a} acts, each read by hand. Every citing act was looked up on LexFind on {d}: in force, and whether the cited words with the date are in the current official PDF.",
    "Quelle: alle Verweise der Prüfung der Bundesverweise in geltenden kantonalen Erlassen, die einem Bundeserlass mit Datum im Titel zugeordnet wurden, bei denen das Zitat im Namen oder direkt danach ein Datum nennt, das nicht jenes des Erlasses ist. {t} Zitate in {a} Erlassen, jedes von Hand gelesen. Jeder zitierende Erlass wurde am {d} auf LexFind nachgeschlagen: in Kraft, und ob die zitierten Worte mit dem Datum im aktuellen amtlichen PDF stehen.",
    "Source : tous les renvois du contrôle des renvois fédéraux dans les actes cantonaux en vigueur, attribués à un acte fédéral dont le titre porte une date, lorsque la citation écrit une date dans le nom ou juste après et que cette date n’est pas celle de l’acte. {t} citations dans {a} actes, chacune lue à la main. Chaque acte citant a été consulté sur LexFind le {d} : en vigueur, et présence des mots cités avec la date dans le PDF officiel actuel.",
    "Fonte: tutti i rinvii del controllo dei rinvii federali negli atti cantonali in vigore attribuiti a un atto federale con una data nel titolo, quando la citazione scrive una data nel nome o subito dopo e tale data non è quella dell’atto. {t} citazioni in {a} atti, ciascuna letta a mano. Ogni atto citante è stato consultato su LexFind il {d}: in vigore, e presenza delle parole citate con la data nel PDF ufficiale attuale.",
  ],
};
const MISREAD = ["successor", "cantonal_act", "unclear", "not_an_error"];

export function renderCitedDates(root, { lang }, params, data) {
  const i = Math.max(0, ["en", "de", "fr", "it"].indexOf(lang));
  const s = (k) => L[k][i];
  const num = (n) => fmtNum(n, lang);
  const T = data.total;
  const fill = (str) => str.replace("{n}", num(T.wrong_date_acts)).replace("{c}", num(T.wrong_date_cantons))
    .replace("{t}", num(T.citations)).replace("{a}", num(T.acts)).replaceAll("{d}", T.checked);
  const fmt = (iso) => new Intl.DateTimeFormat({ en: "en-GB", de: "de-CH", fr: "fr-CH", it: "it-CH" }[lang] || "en-GB",
    { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(iso + "T12:00:00Z"));
  const title = (t) => t[lang] || t.de || t.fr || t.it || t.original || "";
  const quote = (a) => {
    const at = a.excerpt.indexOf(a.cited_text);
    if (at < 0) return h(a.excerpt);
    return h(a.excerpt.slice(0, at)) + "<mark>" + h(a.cited_text) + "</mark>" + h(a.excerpt.slice(at + a.cited_text.length));
  };
  const item = (a, full) => `<li class="stl-act">
      <div><b>${h(a.canton)} ${h(a.number)}</b>${a.where ? " " + h(a.where) : ""} · ${h(title(a.title))}</div>
      <div class="muted">${h(cantonName(a.canton, lang))} · SR ${h(a.sr)} · ${s("cited")} <strong>${fmt(a.cited_date)}</strong>, ${s("actual")} ${fmt(a.act_date)}${MISREAD.includes(a.verdict) ? ` · ${s(a.verdict)}` : ""}
        ${a.official_pdf ? ` · <a href="${h(a.official_pdf)}" target="_blank" rel="noopener noreferrer">${s("pdf")} ↗</a>` : ""}
        · <a href="${h(buildHash("explore", { canton: a.canton, list: a.canton, filter: "all", q: a.number, exact: "1" }))}">${s("map")} →</a></div>
      ${full ? `<blockquote lang="${h(a.lang)}">${quote(a)}</blockquote>` : ""}
      ${a.note ? `<p class="muted" lang="en">${h(a.note)}</p>` : ""}
    </li>`;
  const list = (sel, full) => `<ul class="stl-acts">${sel.map((a) => item(a, full)).join("")}</ul>`;
  const by = (v) => data.items.filter((a) => (Array.isArray(v) ? v.includes(a.verdict) : a.verdict === v));
  root.innerHTML = `<div class="container review-intro stale">
    <p class="eyebrow">${s("wrong_date")} · ${h(T.checked)}</p>
    <h1>${fill(s("title"))}</h1>
    <p>${fill(s("lead"))}</p>
    <p class="muted">${s("caveat")}</p>
    <div class="review-actions"><a class="btn btn-sm" download href="./data/downloads/cited_dates.csv">CSV ↓</a>
      <a class="btn btn-sm" download href="./data/cited_dates.json">JSON ↓</a></div>
    <article class="panel review-item"><h2>${s("wrong_date")} · ${num(T.wrong_date)}</h2>${list(by("wrong_date"), true)}</article>
    <article class="panel review-item"><h2>${s("predecessor")} · ${num(T.predecessor)}</h2><p class="muted">${s("predecessorNote")}</p>
      <details><summary>${num(T.predecessor)}</summary>${list(by("predecessor"), true)}</details></article>
    <article class="panel review-item"><h2>${s("misread")} · ${num(by(MISREAD).length)}</h2><p class="muted">${s("misreadNote")}</p>
      <details><summary>${num(by(MISREAD).length)}</summary>${list(by(MISREAD), false)}</details></article>
    <details class="panel"><summary>${s("method")}</summary><p>${fill(s("methodText"))}</p></details>
  </div>`;
}
