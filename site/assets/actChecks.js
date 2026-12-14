// "Checks run" panel for federal and cantonal act pages. It reads the same per-act cells
// as Explore, so an empty findings list can be told apart from a check that never ran.
import { escHtml as h, buildHash } from "./state.js";
import { fmtNum } from "./i18n.js";
import { coverageText } from "./coverageText.js";

const text = {
  title: ["Checks run on this act", "Prüfungen dieses Erlasses", "Contrôles de cet acte", "Controlli su questo atto"],
  note: [
    "A check without signals is no guarantee that the languages agree. “Not run” means the check never looked at this act.",
    "Eine Prüfung ohne Hinweis garantiert keine Übereinstimmung. «Nicht geprüft» heisst, die Prüfung lief für diesen Erlass nicht.",
    "Un contrôle sans alerte ne garantit pas la concordance. « Non vérifié » signifie que le contrôle n’a pas porté sur cet acte.",
    "Un controllo senza segnalazioni non garantisce la concordanza. «Non verificato» significa che il controllo non ha esaminato questo atto.",
  ],
  open: ["Open in Explore", "In «Entdecken» öffnen", "Ouvrir dans Explorer", "Apri in Esplora"],
  snapshot: ["Snapshot", "Stand", "Relevé", "Rilevamento"],
};

export async function mountActChecks(el, ctx, code, number) {
  if (!el) return;
  const { lang } = ctx;
  const i = Math.max(0, ["en", "de", "fr", "it"].indexOf(lang));
  const tx = (k) => text[k][i];
  const s = coverageText(lang);
  let data;
  try {
    data = await ctx.loadActChecks(code);
  } catch {
    el.remove();
    return;
  }
  const cells = data.acts[number];
  if (!cells || !el.isConnected) {
    el.remove();
    return;
  }
  const status = (n) =>
    n > 0
      ? ["signals", fmtNum(n, lang) + " · " + s("signals")]
      : n === 0
        ? ["clean", s("clean")]
        : n === -1
          ? ["missing", s("missing")]
          : n === -3
            ? ["noInput", s("noInput")]
            : ["na", s("na")];
  const rows = data.tests
    .map((test, k) => {
      const [cls, label] = status(cells[k]);
      return `<li class="ac-${cls}"><span>${h(s(test))}</span><b>${h(label)}</b></li>`;
    })
    .join("");
  const href = buildHash("explore", { scope: code, search: number, act: code + "/" + number });
  el.innerHTML = `<div class="ac-head"><h2>${h(tx("title"))}</h2><a href="${h(href)}">${h(tx("open"))} →</a></div>
    <ul class="ac-list">${rows}</ul>
    <p class="muted ac-note">${h(tx("note"))} ${h(tx("snapshot"))} ${h(data.snapshot)}.</p>`;
}
