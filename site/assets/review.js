import { sources as forestQuotes, pdf, storyId } from "./forestry.js";
import { escHtml as h, foldText } from "./state.js";

const copy = {
  en: ["41 provisions flagged for review", "AI review of 393 alerts from the federal collection. The 42 shortlisted findings are candidates for legal review. Some concern cantonal constitutions.", "Media access fees", "The Italian consolidation retains an exception absent from the 2023 amendment.", "Rent supplement · 2027", "CHF 2,200 in the scheduled Italian text, CHF 2,220 in the adjustment ordinance.", "Microtechnology training", "Two years of experience in German and French, three in Italian.", "Plausible differences", "Needs context", "Extraction issues", "Likely equivalent", "All outcomes", "All versions", "Snapshot", "Scheduled", "Search SR, article or wording", "Groups", "Original publication", "View texts", "Previous", "Next", "All reviews", "Review notes in English", "Consolidated PDF"],
  de: ["41 Bestimmungen zur Prüfung", "KI-Auswertung von 393 Hinweisen aus der Bundessammlung. 42 Befunde erfordern eine rechtliche Prüfung. Einige betreffen Kantonsverfassungen.", "Gebühren für Medien", "Die italienische Fassung enthält eine Ausnahme, die in der Änderung von 2023 fehlt.", "Mietzuschlag · 2027", "2 200 CHF im künftigen italienischen Text, 2 220 CHF in der Anpassungsverordnung.", "Ausbildung in Mikrotechnik", "Zwei Jahre Berufspraxis auf Deutsch und Französisch, drei auf Italienisch.", "Mögliche Abweichungen", "Kontext prüfen", "Extraktionsfehler", "Wohl gleichwertig", "Alle Ergebnisse", "Alle Fassungen", "Stichtag", "Künftig", "SR, Artikel oder Wortlaut suchen", "Gruppen", "Amtliche Sammlung", "Texte anzeigen", "Zurück", "Weiter", "Alle Prüfungen", "Prüfhinweise auf Englisch", "Bereinigte Fassung"],
  fr: ["41 dispositions à vérifier", "Analyse par IA de 393 alertes du recueil fédéral. Les 42 constats retenus nécessitent un examen juridique. Certains concernent des constitutions cantonales.", "Émoluments pour les médias", "Le texte italien consolidé conserve une exception absente de la modification de 2023.", "Supplément de loyer · 2027", "2 200 CHF dans la future version italienne, 2 220 CHF dans l’ordonnance d’adaptation.", "Formation en microtechnique", "Deux ans d’expérience en allemand et en français, trois en italien.", "Écarts possibles", "Contexte à vérifier", "Erreurs d’extraction", "Équivalence probable", "Tous les résultats", "Toutes les versions", "Au jour de référence", "À venir", "Rechercher par RS, article ou texte", "Groupes", "Recueil officiel", "Voir les textes", "Précédent", "Suivant", "Tous les examens", "Notes en anglais", "PDF consolidé"],
  it: ["41 disposizioni da verificare", "Analisi IA di 393 segnalazioni della raccolta federale. I 42 risultati selezionati richiedono una verifica giuridica. Alcuni riguardano costituzioni cantonali.", "Emolumenti per i media", "Il testo italiano consolidato mantiene un’eccezione assente nella modifica del 2023.", "Supplemento per la pigione · 2027", "2 200 CHF nel futuro testo italiano, 2 220 CHF nell’ordinanza di adeguamento.", "Formazione in microtecnica", "Due anni di esperienza in tedesco e francese, tre in italiano.", "Possibili differenze", "Contesto da verificare", "Errori di estrazione", "Probabile equivalenza", "Tutti gli esiti", "Tutte le versioni", "Alla data di riferimento", "Future", "Cerca per RS, articolo o testo", "Gruppi", "Raccolta ufficiale", "Mostra testi", "Indietro", "Avanti", "Tutte le verifiche", "Note in inglese", "PDF consolidato"],
};

const featured = [
  ["152.31", "15", "CH-f5d86969bbdccb"],
  ["831.30", "10", "CH-5747dad2589c0e"],
  ["412.101.221.90", "12", "CH-204e9dadebbd74"],
];

export function reviewHighlights({ lang, t }) {
  const s = copy[lang];
  return `<section class="panel review-intro">
    <div class="panel-header"><h2>${s[0]}</h2><a class="btn" href="#/findings?view=reviewed">${h(t("nav_review"))} →</a></div>
    <p class="muted">${s[1]}</p>
    <div class="review-cols">${featured.map(([sr, art, id], i) => `
      <a class="review-example" href="#/findings?view=reviewed&id=${id}">
        <span class="eyebrow">SR ${sr} · Art. ${art}</span><strong>${s[2+2*i]} ↗</strong>
        <span>${s[3+2*i]}</span>
      </a>`).join("")}</div></section>`;
}

const outcomes = ["discrepancy","uncertain","artifact","equivalent",""];
function link(url, label) {
  if (!url?.startsWith("https://fedlex.data.admin.ch/")) return "";
  return `<a href="${h(url)}" target="_blank" rel="noopener noreferrer">${h(label)} ↗</a>`;
}

function heading(r,lang) {
  const code = lang==="fr" || lang==="it" ? "RS" : "SR";
  return code+" "+h(r.sr)+" · "+h(r.eid.replace(/^art_/, "Art. ").replace(/\/para_(\d+)/," ($1)").replaceAll("/"," / ").replaceAll("_"," "));
}

let actLink = () => "";
function card(r, versions, s, expanded, lang) {
  const sources = r.original.map(files => Object.entries(files).map(([l,f]) => link(f.url, l.toUpperCase()+" PDF")).join(" ")).join(" ");
  const prior = (r.prior_review?.pdfs || []).map(u => link(u, u.split("/").at(-3).toUpperCase()+" PDF")).join(" ");
  return `<article class="panel review-item">
    <div class="eyebrow">${s[8+outcomes.indexOf(r.assessment)]} · ${h(r.kind.replaceAll("_"," "))}</div>
    ${expanded ? "" : `<h2>${heading(r,lang)}</h2>`}
    <p lang="en">${h(r.note)}</p>
    ${r.prior_review ? `<p class="muted" lang="en">${h(r.prior_review.note)}</p>` : ""}
    ${sources || prior ? `<div class="review-actions">${s[18]} · ${sources} ${prior}</div>` : ""}
    ${link(r.consolidated_pdf, s[24]+" IT")} ${actLink(r.sr)}
    ${versions.map(v => `<details ${expanded?"open":""}>
      <summary>${v.role==="scheduled"?s[15]:s[14]} · ${h(v.date)} · ${s[19]}</summary>
      <div class="review-cols">${["de","fr","it"].map(l => `<div lang="${l}">${v.id===storyId ? link(pdf(l,forestQuotes.find(q=>q[0]===l)[4]),l.toUpperCase()+" PDF")+" · " : ""}${link(v.files[l],l.toUpperCase()+" XML")}<p>${h(v.evidence[l])}</p></div>`).join("")}</div>
      <a class="mono" href="#/findings?view=reviewed&id=${encodeURIComponent(v.id)}">${h(v.id)}</a>
    </details>`).join("")}
  </article>`;
}

export function renderReview(root, {lang,t}, params, rows, actBySr = new Map()) {
  actLink = sr => actBySr.has(sr) ? `<a class="btn btn-sm" href="#/act/${encodeURIComponent(actBySr.get(sr))}">${h(t("open_act"))} →</a>` : "";
  const s = copy[lang];
  const selected = params.id && rows.find(r=>r.versions.some(v=>v.id===params.id));
  if (selected) {
    root.innerHTML = `<div class="container review-intro">
      <a href="#/findings?view=reviewed">← ${h(t("nav_review"))}</a>
      <h1>${heading(selected,lang)}</h1>
      ${card(selected,selected.versions,s,true,lang)}
      <p class="muted">${s[1]} ${s[23]}.</p>
      <a href="./data/downloads/corrections.csv" download>CSV ↓</a> · <a href="./data/federal-review.json" download>JSON ↓</a>
    </div>`;
    return;
  }
  const focus = params.id || params.sr;
  root.innerHTML = `<div class="container review-intro">
    <p class="eyebrow">${h(t("nav_review"))} · 2026-12-10</p>
    <h1>${s[0]}</h1><p>${s[1]} ${s[23]}.</p>
    <div class="review-actions"><a class="btn btn-sm" download href="./data/downloads/corrections.csv">CSV ↓</a>
      <a class="btn btn-sm" download href="./data/federal-review.json">JSON ↓</a>
      <a href="#/findings?view=candidates">${h(t("nav_findings"))} →</a>
      ${focus?`<a href="#/findings?view=reviewed">${s[22]} →</a>`:""}</div>
    <div class="review-actions">
      <select id="review-outcome" aria-label="${s[12]}">${outcomes.map((k,i)=>`<option value="${k}">${s[i+8]}</option>`).join("")}</select>
      <select id="review-role" aria-label="${s[13]}"><option value="">${s[13]}</option><option value="snapshot">${s[14]}</option><option value="scheduled">${s[15]}</option></select>
      <input id="review-search" type="search" placeholder="${s[16]}" aria-label="${s[16]}">
    </div>
    <p class="muted" role="status" id="review-count"></p>
    <div id="review-cards"></div>
    <div class="review-actions"><button class="btn" id="review-prev">${s[20]}</button><button class="btn" id="review-next">${s[21]}</button></div>
  </div>`;
  const el = key => root.querySelector("#review-"+key);
  const search = el("search"), outcome = el("outcome"), role = el("role");
  if (focus) { search.value = focus; outcome.value = ""; }
  let page = 0;
  const size = 10;
  function draw() {
    const q = foldText(search.value.trim());
    const matched = [];
    for (const row of rows) {
      if (outcome.value && row.assessment!==outcome.value) continue;
      const versions = row.versions.filter(v => !role.value || role.value===v.role);
      if (!versions.length) continue;
      if (q && focus && search.value===focus) {
        if (params.id ? !versions.some(v=>v.id===params.id) : row.sr!==params.sr) continue;
      } else if (q && !foldText([row.sr,row.eid,row.kind,row.note,...versions.flatMap(v=>[v.id,...Object.values(v.evidence)])].join(" ")).includes(q)) continue;
      matched.push(card.bind(null,row,versions,s,false,lang));
    }
    el("count").textContent = s[17]+" · "+matched.length+"   ·   "+(matched.length?page+1:0)+" / "+Math.ceil(matched.length/size);
    el("cards").innerHTML = matched.slice(page*size,(page+1)*size).map(render=>render()).join("");
    el("prev").disabled = page===0;
    el("next").disabled = (page+1)*size>=matched.length;
  }
  for (const input of [search,outcome,role]) input.oninput = () => {page=0;draw();};
  for (const [k,n] of [["prev",-1],["next",1]]) el(k).onclick = () => {page+=n;draw();outcome.scrollIntoView({block:"center"});};
  draw();
}
