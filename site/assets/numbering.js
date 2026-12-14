// Federal numbering and duplicate designations (#/findings?view=numbering): each language version of each federal
// act checked against itself. Data: ./data/fedcons.json (tools/build_site_fedcons.py). Own EN/DE/FR/IT
// strings; numbers only from the data file.

import { escHtml, toCsv } from "./state.js";
import { fmtNum } from "./i18n.js";

const S = {
  en: {
    eyebrow: "Federal law · each language version on its own",
    title: "Numbering and duplicate designations",
    lead: "For each of the {acts} federal acts, the German, French and Italian versions are each checked against themselves: do article numbers, the suffixes of inserted articles (28a, 28b; 5bis, 5ter), paragraph numbers and list letters run without jumps, and does any designation or eId occur twice in the same context? The Lean kernel proves the exact list for every act and language ({theorems} theorems). Snapshot {snapshot}.",
    caution: "A jump is a fact about the published Fedlex XML, not a judgement on the legislator: it is often editorial practice (a provision dropped without a stub, a range written differently in one language). Precision was judged by three AI language models voting blind on a fixed random sample, not by lawyers. Classes below 90 % are shown as unverified candidates.",
    classes: "Classes (body of the acts)",
    cls: "Class",
    body: "Body",
    perlang: "DE / FR / IT",
    onelang: "Not in all three languages",
    withmissing: "of which already a 'missing' difference",
    kept: "Kept apart (other contexts)",
    precision: "Precision (judged)",
    published: "Published as",
    findings_pub: "findings",
    unverified: "unverified candidates",
    keptapart: "kept apart",
    notjudged: "not judged",
    explorer: "Findings in the body",
    allclasses: "All classes",
    alllangs: "All languages",
    onlyspecific: "Only findings not in all three languages",
    act: "Act",
    lang: "Language",
    where: "Where",
    same: "Same finding in",
    missing: "Existing cross-language difference",
    shown: "{shown} of {total} rows shown",
    csv: "Download CSV",
    keptnote: "Kept apart and not judged: repeated generated eIds (lbl_tab, *_uN) and eIds repeated across contexts where numbering restarts (body and final provisions, annexes). Contexts outside the body (preamble, transitional and final provisions, amending provisions, annexes) are counted under 'kept apart' and never added to the body figures.",
    method: "Method: docs/SPEC.md section 8; rule changes in CORRECTIONS.md.",
  },
  de: {
    eyebrow: "Bundesrecht · jede Sprachfassung für sich",
    title: "Nummerierung und doppelte Bezeichnungen",
    lead: "Für jeden der {acts} Bundeserlasse wird die deutsche, französische und italienische Fassung je für sich geprüft: Laufen Artikelnummern, die Zusätze eingefügter Artikel (28a, 28b; 5bis, 5ter), Absatznummern und Buchstaben von Aufzählungen ohne Sprung, und kommt eine Bezeichnung oder eine eId im selben Zusammenhang zweimal vor? Der Lean-Kern beweist die genaue Liste für jeden Erlass und jede Sprache ({theorems} Theoreme). Stand {snapshot}.",
    caution: "Ein Sprung ist eine Tatsache über das veröffentlichte Fedlex-XML, kein Urteil über den Gesetzgeber: Oft ist er redaktionelle Praxis (eine Bestimmung ohne Platzhalter weggelassen, ein Bereich in einer Sprache anders geschrieben). Die Präzision haben drei KI-Sprachmodelle in einer festen Zufallsstichprobe blind beurteilt, nicht Juristinnen oder Juristen. Klassen unter 90 % erscheinen als unbestätigte Kandidaten.",
    classes: "Klassen (Hauptteil der Erlasse)",
    cls: "Klasse",
    body: "Hauptteil",
    perlang: "DE / FR / IT",
    onelang: "Nicht in allen drei Sprachen",
    withmissing: "davon bereits ein 'missing'-Unterschied",
    kept: "Getrennt gezählt (andere Teile)",
    precision: "Präzision (beurteilt)",
    published: "Veröffentlicht als",
    findings_pub: "Befunde",
    unverified: "unbestätigte Kandidaten",
    keptapart: "getrennt gezählt",
    notjudged: "nicht beurteilt",
    explorer: "Befunde im Hauptteil",
    allclasses: "Alle Klassen",
    alllangs: "Alle Sprachen",
    onlyspecific: "Nur Befunde, die nicht in allen drei Sprachen vorkommen",
    act: "Erlass",
    lang: "Sprache",
    where: "Stelle",
    same: "Gleicher Befund in",
    missing: "Bestehender Sprachunterschied",
    shown: "{shown} von {total} Zeilen angezeigt",
    csv: "CSV herunterladen",
    keptnote: "Getrennt gezählt und nicht beurteilt: wiederholte generierte eIds (lbl_tab, *_uN) und eIds, die in Teilen mit neu beginnender Nummerierung wiederkehren (Hauptteil und Schlussbestimmungen, Anhänge). Teile ausserhalb des Hauptteils (Ingress, Übergangs- und Schlussbestimmungen, Änderungen bisherigen Rechts, Anhänge) werden getrennt gezählt und nie zum Hauptteil addiert.",
    method: "Methode: docs/SPEC.md Abschnitt 8; Regeländerungen in CORRECTIONS.md.",
  },
  fr: {
    eyebrow: "Droit fédéral · chaque version linguistique pour elle-même",
    title: "Numérotation et désignations en double",
    lead: "Pour chacun des {acts} actes fédéraux, les versions allemande, française et italienne sont chacune contrôlées pour elles-mêmes : les numéros d'articles, les suffixes des articles insérés (28a, 28b ; 5bis, 5ter), les numéros d'alinéas et les lettres des énumérations se suivent-ils sans saut, et une désignation ou un eId apparaît-il deux fois dans le même contexte ? Le noyau Lean prouve la liste exacte pour chaque acte et chaque langue ({theorems} théorèmes). État au {snapshot}.",
    caution: "Un saut est un fait concernant le XML publié sur Fedlex, pas un jugement sur le législateur : c'est souvent une pratique rédactionnelle (une disposition supprimée sans mention, une plage écrite autrement dans une langue). La précision a été évaluée par trois modèles de langage d'IA votant à l'aveugle sur un échantillon aléatoire fixe, non par des juristes. Les classes sous 90 % sont présentées comme candidats non vérifiés.",
    classes: "Classes (corps des actes)",
    cls: "Classe",
    body: "Corps",
    perlang: "DE / FR / IT",
    onelang: "Pas dans les trois langues",
    withmissing: "dont déjà une différence « missing »",
    kept: "Comptés à part (autres parties)",
    precision: "Précision (évalués)",
    published: "Publié comme",
    findings_pub: "constats",
    unverified: "candidats non vérifiés",
    keptapart: "compté à part",
    notjudged: "non évalué",
    explorer: "Constats dans le corps",
    allclasses: "Toutes les classes",
    alllangs: "Toutes les langues",
    onlyspecific: "Seulement les constats absents d'au moins une langue",
    act: "Acte",
    lang: "Langue",
    where: "Emplacement",
    same: "Même constat en",
    missing: "Différence linguistique existante",
    shown: "{shown} lignes affichées sur {total}",
    csv: "Télécharger le CSV",
    keptnote: "Comptés à part et non évalués : eId générés répétés (lbl_tab, *_uN) et eId répétés dans des parties où la numérotation recommence (corps et dispositions finales, annexes). Les parties hors du corps (préambule, dispositions transitoires et finales, modifications du droit en vigueur, annexes) sont comptées à part et jamais ajoutées aux chiffres du corps.",
    method: "Méthode : docs/SPEC.md section 8 ; changements de règles dans CORRECTIONS.md.",
  },
  it: {
    eyebrow: "Diritto federale · ogni versione linguistica a sé",
    title: "Numerazione e designazioni doppie",
    lead: "Per ciascuno dei {acts} atti federali, le versioni tedesca, francese e italiana sono controllate ciascuna a sé: i numeri degli articoli, i suffissi degli articoli inseriti (28a, 28b; 5bis, 5ter), i numeri dei capoversi e le lettere delle enumerazioni si susseguono senza salti, e una designazione o un eId compare due volte nello stesso contesto? Il kernel di Lean dimostra l'elenco esatto per ogni atto e lingua ({theorems} teoremi). Stato al {snapshot}.",
    caution: "Un salto è un fatto relativo all'XML pubblicato su Fedlex, non un giudizio sul legislatore: spesso è prassi redazionale (una disposizione eliminata senza traccia, un intervallo scritto diversamente in una lingua). La precisione è stata valutata da tre modelli linguistici di IA che hanno votato alla cieca su un campione casuale fisso, non da giuristi. Le classi sotto il 90 % sono indicate come candidati non verificati.",
    classes: "Classi (corpo degli atti)",
    cls: "Classe",
    body: "Corpo",
    perlang: "DE / FR / IT",
    onelang: "Non in tutte e tre le lingue",
    withmissing: "di cui già una differenza 'missing'",
    kept: "Contati a parte (altre parti)",
    precision: "Precisione (valutati)",
    published: "Pubblicato come",
    findings_pub: "risultati",
    unverified: "candidati non verificati",
    keptapart: "contato a parte",
    notjudged: "non valutato",
    explorer: "Risultati nel corpo",
    allclasses: "Tutte le classi",
    alllangs: "Tutte le lingue",
    onlyspecific: "Solo i risultati assenti in almeno una lingua",
    act: "Atto",
    lang: "Lingua",
    where: "Posizione",
    same: "Stesso risultato in",
    missing: "Differenza linguistica esistente",
    shown: "{shown} di {total} righe visualizzate",
    csv: "Scarica CSV",
    keptnote: "Contati a parte e non valutati: eId generati ripetuti (lbl_tab, *_uN) ed eId ripetuti in parti dove la numerazione ricomincia (corpo e disposizioni finali, allegati). Le parti fuori dal corpo (preambolo, disposizioni transitorie e finali, modifiche del diritto vigente, allegati) sono contate a parte e mai sommate alle cifre del corpo.",
    method: "Metodo: docs/SPEC.md sezione 8; modifiche delle regole in CORRECTIONS.md.",
  },
};

const CLASS_LABEL = {
  en: {
    article_gap: "Article numbers skip", article_start: "Article sequence does not start at 1", article_order: "Article order breaks",
    article_suffix_gap: "Inserted-article suffixes skip", article_suffix_start: "Inserted-article suffixes start late", article_suffix_order: "Inserted-article suffixes out of order",
    paragraph_gap: "Paragraph numbers skip", paragraph_start: "Paragraphs do not start at 1", paragraph_order: "Paragraph order breaks",
    paragraph_suffix_gap: "Paragraph suffixes skip", paragraph_suffix_start: "Paragraph suffixes start late", paragraph_suffix_order: "Paragraph suffixes out of order",
    label_gap: "List letters or numbers skip", label_start: "List does not start at a / 1", label_order: "List order breaks",
    label_suffix_gap: "List suffixes skip", label_suffix_start: "List suffixes start late", label_suffix_order: "List suffixes out of order",
    dup_article: "Article designation twice", dup_paragraph: "Paragraph number twice in one article", dup_label: "List label twice in one list",
    dup_eid: "Same eId on two elements", dup_eid_restart: "Same eId where numbering restarts", dup_eid_generated: "Generated eId repeated",
  },
  de: {
    article_gap: "Artikelnummern springen", article_start: "Artikelfolge beginnt nicht bei 1", article_order: "Artikelreihenfolge bricht",
    article_suffix_gap: "Zusätze eingefügter Artikel springen", article_suffix_start: "Zusätze eingefügter Artikel beginnen spät", article_suffix_order: "Zusätze eingefügter Artikel ungeordnet",
    paragraph_gap: "Absatznummern springen", paragraph_start: "Absätze beginnen nicht bei 1", paragraph_order: "Absatzreihenfolge bricht",
    paragraph_suffix_gap: "Absatzzusätze springen", paragraph_suffix_start: "Absatzzusätze beginnen spät", paragraph_suffix_order: "Absatzzusätze ungeordnet",
    label_gap: "Aufzählung springt", label_start: "Aufzählung beginnt nicht bei a / 1", label_order: "Aufzählung ungeordnet",
    label_suffix_gap: "Aufzählungszusätze springen", label_suffix_start: "Aufzählungszusätze beginnen spät", label_suffix_order: "Aufzählungszusätze ungeordnet",
    dup_article: "Artikelbezeichnung doppelt", dup_paragraph: "Absatznummer doppelt im Artikel", dup_label: "Aufzählungszeichen doppelt",
    dup_eid: "Gleiche eId auf zwei Elementen", dup_eid_restart: "Gleiche eId bei neu beginnender Nummerierung", dup_eid_generated: "Generierte eId wiederholt",
  },
  fr: {
    article_gap: "Numéros d'articles sautés", article_start: "La suite d'articles ne commence pas à 1", article_order: "Ordre des articles rompu",
    article_suffix_gap: "Suffixes d'articles insérés sautés", article_suffix_start: "Suffixes d'articles insérés commençant tard", article_suffix_order: "Suffixes d'articles insérés désordonnés",
    paragraph_gap: "Numéros d'alinéas sautés", paragraph_start: "Alinéas ne commençant pas à 1", paragraph_order: "Ordre des alinéas rompu",
    paragraph_suffix_gap: "Suffixes d'alinéas sautés", paragraph_suffix_start: "Suffixes d'alinéas commençant tard", paragraph_suffix_order: "Suffixes d'alinéas désordonnés",
    label_gap: "Lettres ou chiffres d'énumération sautés", label_start: "Énumération ne commençant pas à a / 1", label_order: "Ordre de l'énumération rompu",
    label_suffix_gap: "Suffixes d'énumération sautés", label_suffix_start: "Suffixes d'énumération commençant tard", label_suffix_order: "Suffixes d'énumération désordonnés",
    dup_article: "Désignation d'article en double", dup_paragraph: "Numéro d'alinéa en double", dup_label: "Lettre d'énumération en double",
    dup_eid: "Même eId sur deux éléments", dup_eid_restart: "Même eId où la numérotation recommence", dup_eid_generated: "eId généré répété",
  },
  it: {
    article_gap: "Numeri di articolo saltati", article_start: "La serie di articoli non inizia da 1", article_order: "Ordine degli articoli interrotto",
    article_suffix_gap: "Suffissi di articoli inseriti saltati", article_suffix_start: "Suffissi di articoli inseriti iniziano tardi", article_suffix_order: "Suffissi di articoli inseriti disordinati",
    paragraph_gap: "Numeri di capoverso saltati", paragraph_start: "Capoversi non iniziano da 1", paragraph_order: "Ordine dei capoversi interrotto",
    paragraph_suffix_gap: "Suffissi di capoverso saltati", paragraph_suffix_start: "Suffissi di capoverso iniziano tardi", paragraph_suffix_order: "Suffissi di capoverso disordinati",
    label_gap: "Lettere o numeri dell'enumerazione saltati", label_start: "Enumerazione non inizia da a / 1", label_order: "Ordine dell'enumerazione interrotto",
    label_suffix_gap: "Suffissi dell'enumerazione saltati", label_suffix_start: "Suffissi dell'enumerazione iniziano tardi", label_suffix_order: "Suffissi dell'enumerazione disordinati",
    dup_article: "Designazione di articolo doppia", dup_paragraph: "Numero di capoverso doppio", dup_label: "Lettera di enumerazione doppia",
    dup_eid: "Stesso eId su due elementi", dup_eid_restart: "Stesso eId dove la numerazione ricomincia", dup_eid_generated: "eId generato ripetuto",
  },
};

const MAX_ROWS = 400;

function tr(lang) {
  const d = S[lang] || S.en;
  return (k, vars = {}) => String(d[k] ?? S.en[k] ?? k).replace(/\{(\w+)\}/g, (_, v) => (v in vars ? vars[v] : `{${v}}`));
}

export function clsLabel(c, lang) {
  return (CLASS_LABEL[lang] || CLASS_LABEL.en)[c] || c;
}

function fmtPct(v, lang) {
  const loc = lang === "de" ? "de-CH" : lang === "fr" ? "fr-CH" : lang === "it" ? "it-CH" : "en-US";
  return new Intl.NumberFormat(loc, { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(v) + " %";
}

export function whereText(f) {
  if (f.b !== "") return `${f.key} · ${f.a} → ${f.b}`;
  return f.cls.startsWith("dup_eid") ? f.eid : `${f.key} · ${f.a}`;
}

export async function renderNumberingView(root, ctx, params = {}) {
  const { lang } = ctx;
  const t = tr(lang);
  root.innerHTML = `<div class="container"><p class="muted">…</p></div>`;
  let d;
  try {
    d = await ctx.loadFedcons();
  } catch (err) {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("title"))}</h1><p class="muted">${escHtml(err.message)}</p></div>`;
    return;
  }
  const order = Object.keys(CLASS_LABEL.en).filter((k) => k in d.classes);
  const otherCtx = { en: "other contexts only", de: "nur andere Teile", fr: "autres parties seulement", it: "solo altre parti" }[lang] || "other contexts only";
  const pubLabel = (c) =>
    c.published_as === "findings" ? t("findings_pub")
      : c.published_as === "kept apart" ? t("keptapart")
      : c.published_as === "other contexts only" ? otherCtx
      : t("unverified");
  const rowsHtml = order
    .filter((k) => d.classes[k].total > 0)
    .map((k) => {
      const c = d.classes[k];
      const bl = c.body_by_lang || {};
      const prec = c.precision == null
        ? `<span class="faint">${escHtml(t("notjudged"))}</span>`
        : `${escHtml(fmtPct(c.precision, lang))} <span class="faint mono">[${escHtml(fmtPct(c.wilson[0], lang))}–${escHtml(fmtPct(c.wilson[1], lang))}] (${fmtNum(c.judged, lang)})</span>`;
      const badge = c.published_as === "findings" ? "badge-live"
        : (c.published_as === "kept apart" || c.published_as === "other contexts only") ? "badge-muted"
        : "badge-heuristic";
      return `<tr>
        <td>${escHtml(clsLabel(k, lang))} <span class="faint mono" style="font-size:0.75rem">${escHtml(k)}</span></td>
        <td class="num">${escHtml(fmtNum(c.kept_apart ? 0 : c.body, lang))}</td>
        <td class="num mono">${c.kept_apart ? "–" : ["de", "fr", "it"].map((l) => fmtNum(bl[l] || 0, lang)).join(" / ")}</td>
        <td class="num">${c.kept_apart ? "–" : escHtml(fmtNum((c.cross?.one || 0) + (c.cross?.two || 0), lang))}</td>
        <td class="num">${c.kept_apart ? "–" : escHtml(fmtNum(c.cross?.one_with_missing || 0, lang))}</td>
        <td class="num">${escHtml(fmtNum(c.kept_apart ? c.total : c.total - c.body, lang))}</td>
        <td>${prec}</td>
        <td><span class="badge ${badge}">${escHtml(pubLabel(c))}</span></td>
      </tr>`;
    })
    .join("");

  const classOpts = order
    .filter((k) => d.classes[k].body > 0 && !d.classes[k].kept_apart)
    .map((k) => `<option value="${escHtml(k)}"${params.cls === k ? " selected" : ""}>${escHtml(clsLabel(k, lang))}</option>`)
    .join("");

  root.innerHTML = `
    <div class="container">
      <section class="hero" style="margin-bottom:1.25rem">
        <p class="eyebrow">${escHtml(t("eyebrow"))}</p>
        <h1>${escHtml(t("title"))}</h1>
        <p class="lead">${escHtml(t("lead", { acts: fmtNum(d.acts, lang), theorems: fmtNum(d.theorems, lang), snapshot: d.snapshot }))}</p>
      </section>
      <div class="callout callout-warn" style="margin-bottom:1.25rem">${escHtml(t("caution"))}</div>
      <section class="section-block panel">
        <h2 style="margin-top:0">${escHtml(t("classes"))}</h2>
        <div class="table-wrap"><table class="data-table">
          <thead><tr><th>${escHtml(t("cls"))}</th><th class="num">${escHtml(t("body"))}</th><th class="num">${escHtml(t("perlang"))}</th>
          <th class="num">${escHtml(t("onelang"))}</th><th class="num">${escHtml(t("withmissing"))}</th><th class="num">${escHtml(t("kept"))}</th>
          <th>${escHtml(t("precision"))}</th><th>${escHtml(t("published"))}</th></tr></thead>
          <tbody>${rowsHtml}</tbody></table></div>
        <p class="muted" style="font-size:0.85rem">${escHtml(t("keptnote"))}</p>
      </section>
      <section class="section-block panel">
        <div class="panel-header"><h2 style="margin:0">${escHtml(t("explorer"))}</h2>
          <button class="btn btn-sm" id="fc-csv" type="button">${escHtml(t("csv"))}</button></div>
        <div class="filters" style="display:flex;gap:0.75rem;flex-wrap:wrap;margin:0.75rem 0">
          <select id="fc-cls"><option value="">${escHtml(t("allclasses"))}</option>${classOpts}</select>
          <select id="fc-lang"><option value="">${escHtml(t("alllangs"))}</option>${["de", "fr", "it"].map((l) => `<option value="${l}"${params.lang_f === l ? " selected" : ""}>${l.toUpperCase()}</option>`).join("")}</select>
          <label><input type="checkbox" id="fc-spec"${params.specific === "1" ? " checked" : ""}> ${escHtml(t("onlyspecific"))}</label>
        </div>
        <p class="muted" id="fc-count" style="font-size:0.85rem"></p>
        <div class="table-wrap"><table class="data-table">
          <thead><tr><th>${escHtml(t("act"))}</th><th>${escHtml(t("lang"))}</th><th>${escHtml(t("cls"))}</th><th>${escHtml(t("where"))}</th>
          <th>${escHtml(t("same"))}</th><th>${escHtml(t("missing"))}</th><th>Fedlex</th></tr></thead>
          <tbody id="fc-rows"></tbody></table></div>
        <p class="faint" style="font-size:0.8rem">${escHtml(t("method"))}</p>
      </section>
    </div>`;

  const selCls = root.querySelector("#fc-cls");
  const selLang = root.querySelector("#fc-lang");
  const chk = root.querySelector("#fc-spec");
  const current = () =>
    d.findings.filter(
      (f) =>
        (!selCls.value || f.cls === selCls.value) &&
        (!selLang.value || f.lang === selLang.value) &&
        (!chk.checked || f.langs !== "de,fr,it")
    );
  const draw = () => {
    const rows = current();
    const shown = rows.slice(0, MAX_ROWS);
    root.querySelector("#fc-count").textContent = t("shown", { shown: fmtNum(shown.length, lang), total: fmtNum(rows.length, lang) });
    root.querySelector("#fc-rows").innerHTML = shown
      .map((f) => {
        const c = d.classes[f.cls];
        const badge = c.published_as === "findings" ? "badge-live" : "badge-heuristic";
        return `<tr>
          <td><a href="#/act/${encodeURIComponent(f.actid)}">SR ${escHtml(f.sr)}</a><div class="faint" style="font-size:0.75rem">${escHtml(f.title.slice(0, 90))}</div></td>
          <td class="mono">${escHtml(f.lang.toUpperCase())}</td>
          <td><span class="badge ${badge}">${escHtml(clsLabel(f.cls, lang))}</span></td>
          <td class="mono" style="font-size:0.8rem">${escHtml(whereText(f))}</td>
          <td class="mono">${escHtml(f.langs.toUpperCase())}</td>
          <td class="mono" style="font-size:0.78rem">${escHtml(f.missing_ref)}</td>
          <td><a href="${escHtml(f.link)}" target="_blank" rel="noopener noreferrer">↗</a></td>
        </tr>`;
      })
      .join("");
  };
  [selCls, selLang, chk].forEach((el) => el.addEventListener("change", draw));
  root.querySelector("#fc-csv").addEventListener("click", () => {
    const head = ["sr", "actid", "lang", "class", "key", "from_or_value", "to", "eid", "langs_with_same_finding", "missing_ref", "fedlex_link"];
    const csv = toCsv(head, current().map((f) => [f.sr, f.actid, f.lang, f.cls, f.key, f.a, f.b, f.eid, f.langs, f.missing_ref, f.link]));
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "federal_numbering_findings.csv";
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  draw();
}

const AUTH = {
  en: { title: "Numbering and duplicate designations in these acts", none: "No body finding in the acts of this authority.", all: "All federal numbering findings" },
  de: { title: "Nummerierung und doppelte Bezeichnungen in diesen Erlassen", none: "Kein Befund im Hauptteil der Erlasse dieser Behörde.", all: "Alle Nummerierungsbefunde des Bundesrechts" },
  fr: { title: "Numérotation et désignations en double dans ces actes", none: "Aucun constat dans le corps des actes de cette autorité.", all: "Tous les constats de numérotation du droit fédéral" },
  it: { title: "Numerazione e designazioni doppie in questi atti", none: "Nessun risultato nel corpo degli atti di questa autorità.", all: "Tutti i risultati di numerazione del diritto federale" },
};

/** Authority page: the body findings of the authority's acts, appended to `mount`. */
export async function appendAuthorityNumbering(mount, ctx, actids) {
  if (!mount || !actids || !actids.size) return;
  const { lang } = ctx;
  const t = tr(lang);
  const a = AUTH[lang] || AUTH.en;
  let d;
  try {
    d = await ctx.loadFedcons();
  } catch {
    return;
  }
  if (!document.body.contains(mount)) return;
  const rows = d.findings.filter((f) => actids.has(f.actid));
  const sec = document.createElement("section");
  sec.className = "section-block panel";
  sec.innerHTML = `<h2 style="margin-top:0">${escHtml(a.title)}</h2>
    <div class="callout callout-warn" style="margin-bottom:0.75rem;font-size:0.85rem">${escHtml(t("caution"))}</div>
    ${rows.length ? `<div class="table-wrap"><table class="data-table"><thead><tr><th>${escHtml(t("act"))}</th><th>${escHtml(t("lang"))}</th><th>${escHtml(t("cls"))}</th><th>${escHtml(t("where"))}</th><th>${escHtml(t("same"))}</th><th>Fedlex</th></tr></thead><tbody>
    ${rows.map((f) => {
      const c = d.classes[f.cls];
      const badge = c.published_as === "findings" ? "badge-live" : "badge-heuristic";
      const pub = c.published_as === "findings" ? t("findings_pub") : t("unverified");
      return `<tr><td><a href="#/act/${encodeURIComponent(f.actid)}">SR ${escHtml(f.sr)}</a></td><td class="mono">${escHtml(f.lang.toUpperCase())}</td>
        <td><span class="badge ${badge}" title="${escHtml(pub)}">${escHtml(clsLabel(f.cls, lang))}</span></td><td class="mono" style="font-size:0.8rem">${escHtml(whereText(f))}</td>
        <td class="mono">${escHtml(f.langs.toUpperCase())}</td><td><a href="${escHtml(f.link)}" target="_blank" rel="noopener noreferrer">↗</a></td></tr>`;
    }).join("")}</tbody></table></div>` : `<p class="muted">${escHtml(a.none)}</p>`}
    <p style="margin-bottom:0"><a href="#/findings?view=numbering">${escHtml(a.all)} →</a></p>`;
  const footer = mount.querySelector("footer");
  if (footer) mount.insertBefore(sec, footer);
  else mount.appendChild(sec);
}
