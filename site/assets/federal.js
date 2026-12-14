// Federal findings overview & hub (#/findings?view=classes).
// Lists every federal class in three disjoint bands (never summed across), with a hand-written
// SVG bar visual, lazy-loaded lists for classes without another site view, one worked example
// per published class, and a "by act" + authorities entry point.
// Full EN/DE/FR/IT localization. Every number comes from ./data/federal/*.json.

import { compareSr, escHtml, foldText, toCsv } from "./state.js";
import { fmtNum } from "./i18n.js";

const PAGE_SIZE = 50;

const S = {
  en: {
    eyebrow: "Swiss Federal Law · All checks in one view",
    title: "Federal findings",
    lead: "One overview and hub for every check run on Swiss federal legislation in force ({checked} acts checked by the Lean 4 kernel out of {corpus} non-treaty SR 1–9 acts; {dates_acts} acts checked for calendar dates and Tier B heuristics). Snapshot {snapshot}. This page complements — and links into — the dedicated Findings, Numbering, and Authorities views.",
    notice: "Facts about the published Fedlex XML, not judgements on the legislator. Precision was judged by three AI language models voting blind ({models}), not by lawyers. Fedlex is the authoritative text.",
    scope_note: "This page covers federal law only; no cantonal numbers appear here.",
    scope_cantons: "Cantonal layer",
    hub_findings: "Cross-language explorer",
    hub_numbering: "Numbering explorer",
    hub_authorities: "By responsible office",
    hub_browse: "Browse SR 1–9",
    hub_downloads: "All downloads",
    hub_audit: "Audit page",
    print_btn: "Print overview",

    visual_title: "Federal classes at a glance (three separate bands)",
    visual_sub: "Each band uses its own horizontal scale. Counts are never added across classes or bands, because they count different things (ordered language pairs, distinct provisions, or occurrences).",
    visual_desc: "Horizontal bar chart of all federal classes in three independent bands: Published as findings, Unverified candidates, and Counts, not errors. Solid bars are kernel-checked; hatched bars are Python heuristics.",
    hide_visual: "Hide visual",
    show_visual: "Show visual",
    legend_kernel: "Kernel-checked (Lean 4)",
    legend_heuristic: "Python heuristic (not proved)",
    band_scale_note: "Scale max: {max}",

    table_title: "All federal classes",
    table_sub: "Every federal check class side by side. Never sum across rows or bands.",
    band_published: "Published as findings",
    band_published_desc: "Kernel-checked classes at or above the {threshold} % precision threshold (or read directly from official Fedlex XML for impossible dates).",
    band_unverified: "Unverified candidates",
    band_unverified_desc: "Classes whose measured precision is below {threshold} %, or not yet measured. Never mixed into published findings.",
    band_counts: "Counts, not errors",
    band_counts_desc: "Footnote link counts and kept-apart structural or numbering classes, with why each is kept apart.",

    col_class: "Class & explanation",
    col_count: "Count (what is counted)",
    col_acts: "Acts affected",
    col_precision: "Precision (95 % CI, n)",
    col_kernel: "Kernel",
    col_status: "Published as",
    col_links: "List & CSV",

    unit_ordered_pairs: "ordered language pairs",
    unit_distinct_provisions: "distinct provisions",
    unit_occurrences: "occurrences",
    sub_provs: "{n} distinct provisions",
    sub_body_of: "{body} in body (of {compared} compared)",
    sub_body_split: "{m} missing · {r} repealed (body); {all} all contexts",
    sub_other_ctx: "+ {n} in other contexts",
    sub_dup_acts: "{body_acts} with body diffs / {all_acts} dup-eId acts",
    sub_nonbody_ctx: "annex {annex}, trans./final {tf}, amending {am}, preamble {pre}",
    sub_dates_meta: "1 provision across 3 languages (of {dates} dates read)",
    sub_gen_split: "{m} missing + {r} repealed_live (body)",
    sub_lang_tri: "DE {de} / FR {fr} / IT {it}",

    kernel_yes: "Yes (Lean 4)",
    kernel_no: "No (Python)",
    prec_official_xml: "Official Fedlex XML ({n}/{n}, not council-sampled)",
    prec_not_measured: "Not measured",
    prec_not_judged: "Not judged",
    pub_findings: "findings",
    pub_unverified_candidates: "unverified candidates",
    pub_counts_not_errors: "counts, not errors",
    pub_kept_apart: "kept apart",
    pub_other_contexts_only: "other contexts only",
    open_list: "Full list",
    view_below: "List below ↓",
    csv_dl: "CSV",

    zero_note: "Also checked with zero flagged items: footnote links to a target not in the Fedlex index ({links0}; a further {links3} links point to acts in the corpus across {links3_acts} acts), and {zcnt} numbering classes with 0 occurrences in all contexts ({zlist}). Non-body occurrences of body numbering classes ({other_fc} across {other_fc_acts} acts) are shown separately on the Numbering page.",

    lists_title: "Inspect classes without a separate page",
    lists_sub: "Lazy-loaded per class so the overview stays light. Click a class tab to load its rows with Fedlex links.",
    list_loading: "Loading rows…",
    list_error: "Could not load class data.",
    list_search_ph: "Filter by SR, eId, text…",
    list_all_langs: "All languages",
    list_all_sub: "All sub-classes",
    list_showing: "Showing {shown} of {total} rows",
    list_truncated: "Showing the first {shown} of {total} rows to keep browser weight reasonable. Download the full CSV for every row.",
    list_truncated_fig: "Showing the first {shown} of {body} body rows ({all} across all contexts). Download the full CSV for every row.",
    list_csv_view: "Export filtered CSV",
    list_csv_full: "Download full CSV",
    prev: "Previous",
    next: "Next",
    page_of: "Page {cur} / {pages}",
    no_rows: "No matching rows.",
    col_sr: "Act (SR)",
    col_lang: "Lang",
    col_where: "Provision / eId",
    col_detail: "Detail",
    col_target: "Target",
    col_fedlex: "Fedlex",
    col_diff_type: "Type / Odd lang",
    col_figures: "Figures (DE | FR | IT)",
    col_span: "Citation span",
    col_ref_cls: "Candidate class",
    open_citing: "Citing ↗",
    open_target: "Target ↗",

    examples_title: "One worked example per published class",
    examples_sub: "Every example is taken directly from the verified data and published Fedlex XML (snapshot {snapshot}). Not reviewed by a lawyer.",
    ex_open_finding: "Open finding",
    ex_open_act: "Open act",
    ex_open_class: "Class list",
    ex_open_fedlex: "Fedlex",

    byact_title: "By act & responsible office",
    byact_sub: "The {acts} federal acts with at least one published finding across the 8 published classes. Counts are shown per class and never summed across classes.",
    byact_sort: "Sort by class",
    byact_search_ph: "Filter by SR, abbreviation, or title…",
    byact_show_all: "Show all {n} acts",
    byact_show_top: "Show top 20",
    byact_auth_title: "Browse by responsible federal office",
    byact_auth_body: "Fedlex records the responsible federal office for most acts. Open an authority page for a clean per-office report or the Federal Chancellery publication overview.",
    byact_auth_btn: "All federal authorities →",
    byact_chanc_btn: "Federal Chancellery overview →",
    byact_col_act: "Act",
    byact_col_missing: "missing (pairs)",
    byact_col_repealed: "repealed_live (pairs)",
    byact_col_art_gap: "article_gap",
    byact_col_para_gap: "paragraph_gap",
    byact_col_lbl_ord: "label_order",
    byact_col_dup_lbl: "dup_label",
    byact_col_dup_eid: "dup_eid",
    byact_col_date: "impossible_date",
  },
  de: {
    eyebrow: "Schweizer Bundesrecht · Alle Prüfungen auf einen Blick",
    title: "Befunde im Bundesrecht",
    lead: "Eine Übersicht und zentrale Anlaufstelle für alle Prüfungen am geltenden Schweizer Bundesrecht ({checked} Erlasse vom Lean-4-Kern geprüft, von {corpus} Erlassen in Kraft SR 1–9 ohne Staatsverträge; {dates_acts} Erlasse auf Kalenderdaten und Tier-B-Heuristiken geprüft). Stand {snapshot}. Diese Seite ergänzt die Detailansichten Befunde, Nummerierung und Behörden und verlinkt direkt dorthin.",
    notice: "Tatsachen über das veröffentlichte Fedlex-XML, keine Urteile über den Gesetzgeber. Die Präzision wurde von drei KI-Sprachmodellen blind beurteilt ({models}), nicht von Juristinnen oder Juristen. Massgebend ist allein der Text auf Fedlex.",
    scope_note: "Diese Seite betrifft ausschliesslich Bundesrecht; kantonale Zahlen erscheinen hier nicht.",
    scope_cantons: "Kantonale Ebene",
    hub_findings: "Sprachunterschiede durchsuchen",
    hub_numbering: "Nummerierung durchsuchen",
    hub_authorities: "Nach zuständigem Amt",
    hub_browse: "SR 1–9 durchblättern",
    hub_downloads: "Alle Downloads",
    hub_audit: "Audit-Seite",
    print_btn: "Übersicht drucken",

    visual_title: "Klassen im Bundesrecht auf einen Blick (drei getrennte Gruppen)",
    visual_sub: "Jede Gruppe hat ihre eigene horizontale Skala. Zahlen werden nie über Klassen oder Gruppen hinweg addiert, weil sie unterschiedliche Einheiten zählen (geordnete Sprachpaare, einzelne Bestimmungen oder Vorkommen).",
    visual_desc: "Horizontales Balkendiagramm aller Klassen im Bundesrecht in drei getrennten Gruppen: Veröffentlicht als Befunde, Unbestätigte Kandidaten und Zählungen, keine Fehler. Gefüllte Balken sind kerngeprüft; schraffierte Balken sind Python-Heuristiken.",
    hide_visual: "Grafik ausblenden",
    show_visual: "Grafik einblenden",
    legend_kernel: "Kerngeprüft (Lean 4)",
    legend_heuristic: "Python-Heuristik (nicht bewiesen)",
    band_scale_note: "Skala bis: {max}",

    table_title: "Alle Klassen im Bundesrecht",
    table_sub: "Jede Prüfklasse des Bundesrechts nebeneinander. Nie über Zeilen oder Gruppen hinweg summieren.",
    band_published: "Veröffentlicht als Befunde",
    band_published_desc: "Kerngeprüfte Klassen ab der Präzisionsschwelle von {threshold} % (oder direkt aus dem offiziellen Fedlex-XML bei unmöglichen Daten).",
    band_unverified: "Unbestätigte Kandidaten",
    band_unverified_desc: "Klassen mit gemessener Präzision unter {threshold} % oder noch ohne Messung. Nie mit veröffentlichten Befunden vermischt.",
    band_counts: "Zählungen, keine Fehler",
    band_counts_desc: "Fussnotenverweise und getrennt gezählte Struktur- oder Nummerierungsklassen, jeweils mit Begründung.",

    col_class: "Klasse & Erklärung",
    col_count: "Anzahl (was gezählt wird)",
    col_acts: "Betroffene Erlasse",
    col_precision: "Präzision (95-%-KI, n)",
    col_kernel: "Kern",
    col_status: "Veröffentlicht als",
    col_links: "Liste & CSV",

    unit_ordered_pairs: "geordnete Sprachpaare",
    unit_distinct_provisions: "einzelne Bestimmungen",
    unit_occurrences: "Vorkommen",
    sub_provs: "{n} einzelne Bestimmungen",
    sub_body_of: "{body} im Hauptteil (von {compared} verglichen)",
    sub_body_split: "{m} fehlend · {r} aufgehoben (Hauptteil); {all} alle Teile",
    sub_other_ctx: "+ {n} in anderen Teilen",
    sub_dup_acts: "{body_acts} mit Hauptteil-Unterschieden / {all_acts} Doppel-eId-Erlasse",
    sub_nonbody_ctx: "Anhang {annex}, Überg./Schluss {tf}, Änderung {am}, Ingress {pre}",
    sub_dates_meta: "1 Bestimmung in 3 Sprachen (von {dates} gelesenen Daten)",
    sub_gen_split: "{m} missing + {r} repealed_live (Hauptteil)",
    sub_lang_tri: "DE {de} / FR {fr} / IT {it}",

    kernel_yes: "Ja (Lean 4)",
    kernel_no: "Nein (Python)",
    prec_official_xml: "Offizielles Fedlex-XML ({n}/{n}, keine KI-Stichprobe)",
    prec_not_measured: "Nicht gemessen",
    prec_not_judged: "Nicht beurteilt",
    pub_findings: "Befunde",
    pub_unverified_candidates: "unbestätigte Kandidaten",
    pub_counts_not_errors: "Zählung, kein Fehler",
    pub_kept_apart: "getrennt gezählt",
    pub_other_contexts_only: "nur andere Teile",
    open_list: "Vollständige Liste",
    view_below: "Liste unten ↓",
    csv_dl: "CSV",

    zero_note: "Ebenfalls geprüft, mit null Treffern: Fussnotenverweise auf Ziele ausserhalb des Fedlex-Index ({links0}; weitere {links3} Verweise zeigen auf Erlasse im Korpus über {links3_acts} Erlasse) sowie {zcnt} Nummerierungsklassen mit 0 Vorkommen in allen Teilen ({zlist}). Vorkommen von Hauptteil-Nummerierungsklassen in anderen Teilen ({other_fc} in {other_fc_acts} Erlassen) sind separat auf der Seite Nummerierung ausgewiesen.",

    lists_title: "Klassen ohne eigene Unterseite einsehen",
    lists_sub: "Wird erst beim Öffnen eines Reiters geladen, damit die Übersicht schlank bleibt. Jede Zeile verlinkt direkt auf Fedlex.",
    list_loading: "Zeilen werden geladen…",
    list_error: "Klassendaten konnten nicht geladen werden.",
    list_search_ph: "Nach SR, eId, Text filtern…",
    list_all_langs: "Alle Sprachen",
    list_all_sub: "Alle Unterklassen",
    list_showing: "{shown} von {total} Zeilen angezeigt",
    list_truncated: "Es werden die ersten {shown} von {total} Zeilen angezeigt. Die vollständige Liste steht als CSV bereit.",
    list_truncated_fig: "Es werden die ersten {shown} von {body} Hauptteil-Zeilen angezeigt ({all} über alle Teile). Die vollständige Liste steht als CSV bereit.",
    list_csv_view: "Gefiltertes CSV exportieren",
    list_csv_full: "Vollständiges CSV",
    prev: "Zurück",
    next: "Weiter",
    page_of: "Seite {cur} / {pages}",
    no_rows: "Keine passenden Zeilen.",
    col_sr: "Erlass (SR)",
    col_lang: "Sprache",
    col_where: "Stelle / eId",
    col_detail: "Detail",
    col_target: "Ziel",
    col_fedlex: "Fedlex",
    col_diff_type: "Typ / Abweichende Spr.",
    col_figures: "Zahlen (DE | FR | IT)",
    col_span: "Zitierstelle",
    col_ref_cls: "Kandidatenklasse",
    open_citing: "Fundstelle ↗",
    open_target: "Zielerlass ↗",

    examples_title: "Ein konkretes Beispiel pro veröffentlichter Klasse",
    examples_sub: "Jedes Beispiel stammt direkt aus den geprüften Daten und dem veröffentlichten Fedlex-XML (Stand {snapshot}). Nicht juristisch geprüft.",
    ex_open_finding: "Befund öffnen",
    ex_open_act: "Erlass öffnen",
    ex_open_class: "Klassenliste",
    ex_open_fedlex: "Fedlex",

    byact_title: "Nach Erlass & zuständiger Behörde",
    byact_sub: "Die {acts} Bundeserlasse mit mindestens einem veröffentlichten Befund in den 8 veröffentlichten Klassen. Die Zahlen stehen pro Klasse getrennt und werden nie addiert.",
    byact_sort: "Sortieren nach Klasse",
    byact_search_ph: "Nach SR, Abkürzung oder Titel filtern…",
    byact_show_all: "Alle {n} Erlasse anzeigen",
    byact_show_top: "Top 20 anzeigen",
    byact_auth_title: "Nach zuständigem Bundesamt durchsuchen",
    byact_auth_body: "Fedlex verzeichnet für die meisten Erlasse das zuständige Bundesamt. Öffnen Sie eine Behördenseite oder die Übersicht der Bundeskanzlei.",
    byact_auth_btn: "Alle Bundesbehörden →",
    byact_chanc_btn: "Übersicht Bundeskanzlei →",
    byact_col_act: "Erlass",
    byact_col_missing: "missing (Paare)",
    byact_col_repealed: "repealed_live (Paare)",
    byact_col_art_gap: "article_gap",
    byact_col_para_gap: "paragraph_gap",
    byact_col_lbl_ord: "label_order",
    byact_col_dup_lbl: "dup_label",
    byact_col_dup_eid: "dup_eid",
    byact_col_date: "impossible_date",
  },
  fr: {
    eyebrow: "Droit fédéral suisse · Tous les contrôles en une vue",
    title: "Constats en droit fédéral",
    lead: "Une vue d'ensemble et un point d'entrée unique pour tous les contrôles effectués sur le droit fédéral suisse en vigueur ({checked} actes vérifiés par le noyau Lean 4 sur {corpus} actes RS 1–9 hors traités ; {dates_acts} actes vérifiés pour les dates et les heuristiques Tier B). État au {snapshot}. Cette page complète — et renvoie vers — les pages Constats, Numérotation et Autorités.",
    notice: "Faits portant sur le XML publié sur Fedlex, pas des jugements sur le législateur. La précision a été évaluée à l'aveugle par trois modèles de langage d'IA ({models}), non par des juristes. Seul le texte publié sur Fedlex fait foi.",
    scope_note: "Cette page couvre uniquement le droit fédéral ; aucun chiffre cantonal n'y figure.",
    scope_cantons: "Niveau cantonal",
    hub_findings: "Explorateur interlinguistique",
    hub_numbering: "Explorateur numérotation",
    hub_authorities: "Par office compétent",
    hub_browse: "Parcourir RS 1–9",
    hub_downloads: "Téléchargements",
    hub_audit: "Page d’audit",
    print_btn: "Imprimer l'aperçu",

    visual_title: "Toutes les classes fédérales en un coup d'œil (trois bandes séparées)",
    visual_sub: "Chaque bande a sa propre échelle horizontale. Les nombres ne sont jamais additionnés entre classes ou bandes, car ils mesurent des unités différentes (paires de langues ordonnées, dispositions distinctes ou occurrences).",
    visual_desc: "Graphique en barres horizontales de toutes les classes fédérales en trois bandes indépendantes : Publié comme constats, Candidats non vérifiés et Décomptes, pas des erreurs. Barres pleines : noyau Lean ; barres hachurées : heuristiques Python.",
    hide_visual: "Masquer le graphique",
    show_visual: "Afficher le graphique",
    legend_kernel: "Vérifié par le noyau (Lean 4)",
    legend_heuristic: "Heuristique Python (non prouvée)",
    band_scale_note: "Échelle max : {max}",

    table_title: "Toutes les classes du droit fédéral",
    table_sub: "Chaque classe de contrôle du droit fédéral côte à côte. Ne jamais additionner entre lignes ou bandes.",
    band_published: "Publié comme constats",
    band_published_desc: "Classes vérifiées par le noyau au-dessus du seuil de précision de {threshold} % (ou lues directement dans le XML officiel Fedlex pour les dates impossibles).",
    band_unverified: "Candidats non vérifiés",
    band_unverified_desc: "Classes dont la précision mesurée est inférieure à {threshold} % ou non encore mesurée. Jamais mélangées aux constats publiés.",
    band_counts: "Décomptes, pas des erreurs",
    band_counts_desc: "Décomptes de liens en notes de bas de page et classes comptées à part, avec la raison de leur mise à l'écart.",

    col_class: "Classe et explication",
    col_count: "Nombre (unité comptée)",
    col_acts: "Actes concernés",
    col_precision: "Précision (IC 95 %, n)",
    col_kernel: "Noyau",
    col_status: "Publié comme",
    col_links: "Liste et CSV",

    unit_ordered_pairs: "paires de langues ordonnées",
    unit_distinct_provisions: "dispositions distinctes",
    unit_occurrences: "occurrences",
    sub_provs: "{n} dispositions distinctes",
    sub_body_of: "{body} dans le corps (sur {compared} comparées)",
    sub_body_split: "{m} absentes · {r} abrogées (corps) ; {all} tous contextes",
    sub_other_ctx: "+ {n} dans d'autres parties",
    sub_dup_acts: "{body_acts} avec différences dans le corps / {all_acts} actes à eId en double",
    sub_nonbody_ctx: "annexe {annex}, trans./fin. {tf}, modif. {am}, préambule {pre}",
    sub_dates_meta: "1 disposition dans 3 langues (sur {dates} dates lues)",
    sub_gen_split: "{m} missing + {r} repealed_live (corps)",
    sub_lang_tri: "DE {de} / FR {fr} / IT {it}",

    kernel_yes: "Oui (Lean 4)",
    kernel_no: "Non (Python)",
    prec_official_xml: "XML officiel Fedlex ({n}/{n}, sans échantillon IA)",
    prec_not_measured: "Non mesurée",
    prec_not_judged: "Non évaluée",
    pub_findings: "constats",
    pub_unverified_candidates: "candidats non vérifiés",
    pub_counts_not_errors: "décompte, pas une erreur",
    pub_kept_apart: "compté à part",
    pub_other_contexts_only: "autres parties seulement",
    open_list: "Liste complète",
    view_below: "Liste ci-dessous ↓",
    csv_dl: "CSV",

    zero_note: "Également contrôlés avec zéro cas signalé : liens de notes vers une cible absente de l'index Fedlex ({links0} ; {links3} autres liens renvoient vers un acte du corpus dans {links3_acts} actes), et {zcnt} classes de numérotation à 0 occurrence dans tous les contextes ({zlist}). Les occurrences hors corps des classes de numérotation du corps ({other_fc} dans {other_fc_acts} actes) figurent séparément sur la page Numérotation.",

    lists_title: "Inspecter les classes sans page dédiée",
    lists_sub: "Chargement à la demande par classe pour garder la page légère. Chaque ligne contient un lien direct vers Fedlex.",
    list_loading: "Chargement des lignes…",
    list_error: "Impossible de charger les données de cette classe.",
    list_search_ph: "Filtrer par RS, eId, texte…",
    list_all_langs: "Toutes les langues",
    list_all_sub: "Toutes les sous-classes",
    list_showing: "{shown} lignes affichées sur {total}",
    list_truncated: "Affichage des {shown} premières lignes sur {total} pour garder la page rapide. Téléchargez le CSV complet pour tout consulter.",
    list_truncated_fig: "Affichage des {shown} premières lignes du corps sur {body} ({all} tous contextes). Téléchargez le CSV complet pour tout consulter.",
    list_csv_view: "Exporter le CSV filtré",
    list_csv_full: "Télécharger le CSV complet",
    prev: "Précédent",
    next: "Suivant",
    page_of: "Page {cur} / {pages}",
    no_rows: "Aucune ligne correspondante.",
    col_sr: "Acte (RS)",
    col_lang: "Langue",
    col_where: "Disposition / eId",
    col_detail: "Détail",
    col_target: "Cible",
    col_fedlex: "Fedlex",
    col_diff_type: "Type / Langue isolée",
    col_figures: "Chiffres (DE | FR | IT)",
    col_span: "Citation",
    col_ref_cls: "Classe candidate",
    open_citing: "Source ↗",
    open_target: "Cible ↗",

    examples_title: "Un exemple concret par classe publiée",
    examples_sub: "Chaque exemple est tiré directement des données vérifiées et du XML Fedlex publié (état au {snapshot}). Non revu par un juriste.",
    ex_open_finding: "Ouvrir le constat",
    ex_open_act: "Ouvrir l'acte",
    ex_open_class: "Liste de la classe",
    ex_open_fedlex: "Fedlex",

    byact_title: "Par acte et par autorité compétente",
    byact_sub: "Les {acts} actes fédéraux comptant au moins un constat publié dans les 8 classes publiées. Les nombres sont affichés par classe et jamais additionnés entre classes.",
    byact_sort: "Trier par classe",
    byact_search_ph: "Filtrer par RS, abréviation ou titre…",
    byact_show_all: "Afficher les {n} actes",
    byact_show_top: "Afficher le top 20",
    byact_auth_title: "Parcourir par office fédéral compétent",
    byact_auth_body: "Fedlex indique l'office fédéral compétent pour la plupart des actes. Ouvrez une page d'autorité ou la vue d'ensemble de la Chancellerie fédérale.",
    byact_auth_btn: "Toutes les autorités fédérales →",
    byact_chanc_btn: "Vue Chancellerie fédérale →",
    byact_col_act: "Acte",
    byact_col_missing: "missing (paires)",
    byact_col_repealed: "repealed_live (paires)",
    byact_col_art_gap: "article_gap",
    byact_col_para_gap: "paragraph_gap",
    byact_col_lbl_ord: "label_order",
    byact_col_dup_lbl: "dup_label",
    byact_col_dup_eid: "dup_eid",
    byact_col_date: "impossible_date",
  },
  it: {
    eyebrow: "Diritto federale svizzero · Tutti i controlli in una vista",
    title: "Riscontri nel diritto federale",
    lead: "Una panoramica e un punto d'accesso unico per tutti i controlli sul diritto federale svizzero in vigore ({checked} atti verificati dal kernel Lean 4 su {corpus} atti RS 1–9 esclusi i trattati; {dates_acts} atti verificati per le date e le euristiche Tier B). Stato al {snapshot}. Questa pagina integra — e rimanda a — le viste Riscontri, Numerazione e Autorità.",
    notice: "Fatti relativi all'XML pubblicato su Fedlex, non giudizi sul legislatore. La precisione è stata valutata alla cieca da tre modelli linguistici di IA ({models}), non da giuristi. Fa stato esclusivamente il testo pubblicato su Fedlex.",
    scope_note: "Questa pagina riguarda esclusivamente il diritto federale; qui non compaiono cifre cantonali.",
    scope_cantons: "Livello cantonale",
    hub_findings: "Esploratore interlinguistico",
    hub_numbering: "Esploratore numerazione",
    hub_authorities: "Per ufficio competente",
    hub_browse: "Sfoglia RS 1–9",
    hub_downloads: "Download",
    hub_audit: "Pagina di audit",
    print_btn: "Stampa panoramica",

    visual_title: "Tutte le classi federali a colpo d'occhio (tre fasce separate)",
    visual_sub: "Ogni fascia ha la propria scala orizzontale. I numeri non vengono mai sommati tra classi o fasce perché contano unità diverse (coppie ordinate di lingue, disposizioni distinte o occorrenze).",
    visual_desc: "Grafico a barre orizzontali di tutte le classi federali in tre fasce indipendenti: Pubblicato come riscontri, Candidati non verificati e Conteggi, non errori. Barre piene: kernel Lean; barre tratteggiate: euristiche Python.",
    hide_visual: "Nascondi grafico",
    show_visual: "Mostra grafico",
    legend_kernel: "Verificato dal kernel (Lean 4)",
    legend_heuristic: "Euristica Python (non dimostrata)",
    band_scale_note: "Scala max: {max}",

    table_title: "Tutte le classi del diritto federale",
    table_sub: "Ogni classe di controllo del diritto federale affiancata. Non sommare mai tra righe o fasce.",
    band_published: "Pubblicato come riscontri",
    band_published_desc: "Classi verificate dal kernel pari o superiori alla soglia di precisione del {threshold} % (o lette direttamente dall'XML ufficiale Fedlex per le date impossibili).",
    band_unverified: "Candidati non verificati",
    band_unverified_desc: "Classi con precisione misurata sotto il {threshold} % o non ancora misurata. Mai mescolate ai riscontri pubblicati.",
    band_counts: "Conteggi, non errori",
    band_counts_desc: "Conteggi dei rimandi in nota e classi tenute a parte, ciascuna con il motivo della separazione.",

    col_class: "Classe e spiegazione",
    col_count: "Conteggio (cosa si conta)",
    col_acts: "Atti interessati",
    col_precision: "Precisione (IC 95 %, n)",
    col_kernel: "Kernel",
    col_status: "Pubblicato come",
    col_links: "Elenco e CSV",

    unit_ordered_pairs: "coppie ordinate di lingue",
    unit_distinct_provisions: "disposizioni distinte",
    unit_occurrences: "occorrenze",
    sub_provs: "{n} disposizioni distinte",
    sub_body_of: "{body} nel corpo (su {compared} confrontate)",
    sub_body_split: "{m} assenti · {r} abrogate (corpo); {all} tutti i contesti",
    sub_other_ctx: "+ {n} in altre parti",
    sub_dup_acts: "{body_acts} con differenze nel corpo / {all_acts} atti con eId doppi",
    sub_nonbody_ctx: "allegato {annex}, trans./fin. {tf}, modif. {am}, preambolo {pre}",
    sub_dates_meta: "1 disposizione in 3 lingue (su {dates} date lette)",
    sub_gen_split: "{m} missing + {r} repealed_live (corpo)",
    sub_lang_tri: "DE {de} / FR {fr} / IT {it}",

    kernel_yes: "Sì (Lean 4)",
    kernel_no: "No (Python)",
    prec_official_xml: "XML ufficiale Fedlex ({n}/{n}, senza campione IA)",
    prec_not_measured: "Non misurata",
    prec_not_judged: "Non valutata",
    pub_findings: "riscontri",
    pub_unverified_candidates: "candidati non verificati",
    pub_counts_not_errors: "conteggio, non errore",
    pub_kept_apart: "contato a parte",
    pub_other_contexts_only: "solo altre parti",
    open_list: "Elenco completo",
    view_below: "Elenco sotto ↓",
    csv_dl: "CSV",

    zero_note: "Verificati anche con zero occorrenze: rimandi in nota a un atto assente dall'indice Fedlex ({links0}; altri {links3} rimandi puntano ad atti nel corpus su {links3_acts} atti) e {zcnt} classi di numerazione con 0 occorrenze in tutti i contesti ({zlist}). Le occorrenze fuori dal corpo delle classi di numerazione nel corpo ({other_fc} in {other_fc_acts} atti) sono indicate separatamente nella pagina Numerazione.",

    lists_title: "Esplora le classi senza pagina dedicata",
    lists_sub: "Caricamento su richiesta per ogni classe per mantenere leggera la pagina. Ogni riga include un link diretto a Fedlex.",
    list_loading: "Caricamento righe…",
    list_error: "Impossibile caricare i dati della classe.",
    list_search_ph: "Filtra per RS, eId, testo…",
    list_all_langs: "Tutte le lingue",
    list_all_sub: "Tutte le sottoclassi",
    list_showing: "{shown} di {total} righe visualizzate",
    list_truncated: "Visualizzate le prime {shown} di {total} righe per mantenere leggera la pagina. Scarica il CSV completo per tutte le righe.",
    list_truncated_fig: "Visualizzate le prime {shown} di {body} righe del corpo ({all} in tutti i contesti). Scarica il CSV completo per tutte le righe.",
    list_csv_view: "Esporta CSV filtrato",
    list_csv_full: "Scarica CSV completo",
    prev: "Precedente",
    next: "Successivo",
    page_of: "Pagina {cur} / {pages}",
    no_rows: "Nessuna riga corrispondente.",
    col_sr: "Atto (RS)",
    col_lang: "Lingua",
    col_where: "Disposizione / eId",
    col_detail: "Dettaglio",
    col_target: "Destinazione",
    col_fedlex: "Fedlex",
    col_diff_type: "Tipo / Lingua isolata",
    col_figures: "Cifre (DE | FR | IT)",
    col_span: "Citazione",
    col_ref_cls: "Classe candidata",
    open_citing: "Fonte ↗",
    open_target: "Atto citato ↗",

    examples_title: "Un esempio concreto per ogni classe pubblicata",
    examples_sub: "Ogni esempio proviene direttamente dai dati verificati e dall'XML Fedlex pubblicato (stato al {snapshot}). Non rivisto da un giurista.",
    ex_open_finding: "Apri riscontro",
    ex_open_act: "Apri atto",
    ex_open_class: "Elenco classe",
    ex_open_fedlex: "Fedlex",

    byact_title: "Per atto e autorità competente",
    byact_sub: "I {acts} atti federali con almeno un riscontro pubblicato nelle 8 classi pubblicate. I conteggi sono mostrati per classe e mai sommati tra classi.",
    byact_sort: "Ordina per classe",
    byact_search_ph: "Filtra per RS, sigla o titolo…",
    byact_show_all: "Mostra tutti i {n} atti",
    byact_show_top: "Mostra top 20",
    byact_auth_title: "Sfoglia per ufficio federale competente",
    byact_auth_body: "Fedlex registra l'ufficio federale competente per la maggior parte degli atti. Apri una pagina di autorità o la panoramica della Cancelleria federale.",
    byact_auth_btn: "Tutte le autorità federali →",
    byact_chanc_btn: "Panoramica Cancelleria federale →",
    byact_col_act: "Atto",
    byact_col_missing: "missing (coppie)",
    byact_col_repealed: "repealed_live (coppie)",
    byact_col_art_gap: "article_gap",
    byact_col_para_gap: "paragraph_gap",
    byact_col_lbl_ord: "label_order",
    byact_col_dup_lbl: "dup_label",
    byact_col_dup_eid: "dup_eid",
    byact_col_date: "impossible_date",
  },
};

// Class names & one-sentence explanations (+ kept-apart rationale for Band 3) in EN/DE/FR/IT.
// Consistent with #/findings (missing, repealed_live) and #/findings?view=numbering (exact CLASS_LABEL wording).
const CLASS_INFO = {
  en: {
    missing: {
      name: "missing (eId absent in another language)",
      desc: "A structural element in the body (article, paragraph, letter, chapter) is present in one language version and absent in another.",
    },
    repealed_live: {
      name: "repealed_live (stub in one language, text in another)",
      desc: "A body element is an empty repealed stub in one language version while another language version still carries live text.",
    },
    article_gap: {
      name: "Article numbers skip",
      desc: "Within one language version's body, article numbers jump over one or more numbers without a stub (e.g. Art. 4 → Art. 9).",
    },
    paragraph_gap: {
      name: "Paragraph numbers skip",
      desc: "Within one article in the body, paragraph numbers jump over a number (e.g. para. 3 → para. 5).",
    },
    label_order: {
      name: "List order breaks",
      desc: "Within a list in the body, letters or item numbers move backwards instead of ascending.",
    },
    dup_label: {
      name: "List label twice in one list",
      desc: "The same list letter or item number appears more than once in a single list in the body.",
    },
    dup_eid: {
      name: "Same eId on two elements",
      desc: "Two different structural elements in the same body context share an identical XML eId.",
    },
    impossible_date: {
      name: "Impossible calendar date",
      desc: "A date written with a month name in the body does not exist on the Gregorian calendar (SR 817.023.41: “31. September 2008” in DE, FR and IT).",
    },
    article_suffix_gap: {
      name: "Inserted-article suffixes skip",
      desc: "Inserted-article suffixes skip a letter or Latin numeral (e.g. 71a → 71d) in the body.",
    },
    article_suffix_start: {
      name: "Inserted-article suffixes start late",
      desc: "Inserted-article suffixes start at b / ter without an a / bis in the body.",
    },
    paragraph_start: {
      name: "Paragraphs do not start at 1",
      desc: "An article's numbered paragraphs in the body start above 1.",
    },
    paragraph_order: {
      name: "Paragraph order breaks",
      desc: "Paragraph numbers in a body article do not strictly increase (often due to nested or restarted numbering).",
    },
    paragraph_suffix_start: {
      name: "Paragraph suffixes start late",
      desc: "Inserted-paragraph suffixes in the body do not start at bis / a.",
    },
    label_gap: {
      name: "List letters or numbers skip",
      desc: "List letters or numbers in the body skip an entry without leaving a stub.",
    },
    label_start: {
      name: "List does not start at a / 1",
      desc: "A list in the body begins after a or 1 (frequently editorial continuation).",
    },
    dup_paragraph: {
      name: "Paragraph number twice in one article",
      desc: "The same paragraph number appears twice in one body article (often legitimate sub-blocks).",
    },
    tierb_figures: {
      name: "Tier B: figures differ across languages",
      desc: "Python pattern matching flags provisions whose extracted numbers, dates, amounts, percentages or article numbers differ across DE, FR and IT (mostly digit-vs-word noise).",
    },
    tierb_refs_de: {
      name: "Tier B: DE plain-text references (missing/repealed)",
      desc: "German plain-text citations in the body that resolve to a provision absent from the cited act or marked as a repealed stub.",
    },
    tierb_refs_fr: {
      name: "Tier B: FR plain-text references (missing/repealed)",
      desc: "French plain-text citations in the body that resolve to a provision absent from the cited act or marked as a repealed stub.",
    },
    tierb_refs_it: {
      name: "Tier B: IT plain-text references (missing/repealed)",
      desc: "Italian plain-text citations in the body that resolve to a provision absent from the cited act or marked as a repealed stub.",
    },
    links_repealed: {
      name: "Footnote links to acts no longer in force",
      desc: "Tagged footnote links pointing to a federal act repealed on Fedlex. Kept as a count: footnotes routinely cite historical amendments or repealed parent acts.",
    },
    links_outside: {
      name: "Footnote links to acts outside the corpus",
      desc: "Tagged footnote links pointing to an act in force on Fedlex outside SR 1–9 three-language XML. Kept as a count: treaties (SR 0.x), unnumbered acts, or single-language XML are excluded by design.",
    },
    ka_non_body: {
      name: "Kept apart: non-body contexts",
      desc: "Cross-language structural differences in preambles, transitional/final provisions, amending provisions and annexes. Kept apart: non-body sections follow language-specific layout and editorial conventions.",
    },
    ka_generated_id: {
      name: "Kept apart: generated identifiers",
      desc: "Cross-language body differences on Fedlex-generated eIds (bull_uN, lbl_tab, translated-word labels like lbl_5mois). Kept apart: these identifiers come from markup generation rather than designations.",
    },
    ka_dup_conflict: {
      name: "Kept apart: acts with conflicting duplicate eIds",
      desc: "Cross-language body differences inside the 42 acts where a language version reuses one eId on two elements. Kept apart: key-based cross-language matching is ambiguous when keys collide.",
    },
    dup_eid_generated: {
      name: "Generated eId repeated",
      desc: "Repeated generated eIds (lbl_tab, *_uN) in single-language numbering checks. Kept apart: markup placeholders repeat routinely inside tables and lists.",
    },
    dup_eid_restart: {
      name: "Same eId where numbering restarts",
      desc: "An eId reused across sections where numbering restarts (e.g. art_1 in body and final provisions). Kept apart: section restarts are standard legislative structure.",
    },
    article_start: {
      name: "Article sequence does not start at 1",
      desc: "Article sequences starting above 1 in annexes or transitional/final provisions (0 in body). Kept apart: non-body sections often continue or excerpt numbering.",
    },
    label_suffix_start: {
      name: "List suffixes start late",
      desc: "List suffixes not starting at bis in annexes (0 in body). Kept apart: occurs only outside the body.",
    },
  },
  de: {
    missing: {
      name: "missing (eId fehlt in anderer Sprache)",
      desc: "Ein Strukturelement im Hauptteil (Artikel, Absatz, Buchstabe, Kapitel) ist in einer Sprachfassung vorhanden und fehlt in einer anderen.",
    },
    repealed_live: {
      name: "repealed_live (Platzhalter in einer Sprache, Text in anderer)",
      desc: "Ein Element im Hauptteil ist in einer Sprachfassung ein leerer Aufhebungsplatzhalter, enthält in einer anderen aber geltenden Text.",
    },
    article_gap: {
      name: "Artikelnummern springen",
      desc: "Innerhalb einer Sprachfassung überspringen Artikelnummern im Hauptteil eine oder mehrere Nummern ohne Platzhalter (z. B. Art. 4 → Art. 9).",
    },
    paragraph_gap: {
      name: "Absatznummern springen",
      desc: "Innerhalb eines Artikels im Hauptteil überspringen Absatznummern eine Nummer (z. B. Abs. 3 → Abs. 5).",
    },
    label_order: {
      name: "Aufzählung ungeordnet",
      desc: "In einer Aufzählung im Hauptteil laufen Buchstaben oder Ziffern rückwärts statt aufsteigend.",
    },
    dup_label: {
      name: "Aufzählungszeichen doppelt",
      desc: "Derselbe Buchstabe oder dieselbe Ziffer kommt in einer Aufzählung im Hauptteil doppelt vor.",
    },
    dup_eid: {
      name: "Gleiche eId auf zwei Elementen",
      desc: "Zwei verschiedene Strukturelemente im selben Zusammenhang des Hauptteils tragen dieselbe XML-eId.",
    },
    impossible_date: {
      name: "Unmögliches Kalenderdatum",
      desc: "Ein ausgeschriebenes Datum im Hauptteil existiert im gregorianischen Kalender nicht (SR 817.023.41: «31. September 2008» auf DE, FR und IT).",
    },
    article_suffix_gap: {
      name: "Zusätze eingefügter Artikel springen",
      desc: "Zusätze eingefügter Artikel im Hauptteil überspringen einen Buchstaben oder lateinischen Zusatz (z. B. 71a → 71d).",
    },
    article_suffix_start: {
      name: "Zusätze eingefügter Artikel beginnen spät",
      desc: "Zusätze eingefügter Artikel im Hauptteil beginnen bei b / ter ohne a / bis.",
    },
    paragraph_start: {
      name: "Absätze beginnen nicht bei 1",
      desc: "Die nummerierten Absätze eines Artikels im Hauptteil beginnen höher als 1.",
    },
    paragraph_order: {
      name: "Absatzreihenfolge bricht",
      desc: "Absatznummern in einem Artikel des Hauptteils steigen nicht streng an (häufig wegen Unterabschnitten oder Neustarts).",
    },
    paragraph_suffix_start: {
      name: "Absatzzusätze beginnen spät",
      desc: "Zusätze eingefügter Absätze im Hauptteil beginnen nicht bei bis / a.",
    },
    label_gap: {
      name: "Aufzählung springt",
      desc: "Buchstaben oder Ziffern einer Aufzählung im Hauptteil überspringen einen Eintrag ohne Platzhalter.",
    },
    label_start: {
      name: "Aufzählung beginnt nicht bei a / 1",
      desc: "Eine Aufzählung im Hauptteil beginnt nach a oder 1 (oft redaktionelle Fortsetzung).",
    },
    dup_paragraph: {
      name: "Absatznummer doppelt im Artikel",
      desc: "Dieselbe Absatznummer erscheint zweimal in einem Artikel im Hauptteil (oft zulässige Teilblöcke).",
    },
    tierb_figures: {
      name: "Tier B: Zahlen weichen zwischen Sprachen ab",
      desc: "Python-Mustererkennung meldet Bestimmungen, deren erkannte Zahlen, Daten, Beträge, Prozente oder Artikelnummern abweichen (meist Zahlwort vs. Ziffer).",
    },
    tierb_refs_de: {
      name: "Tier B: Deutsche Textverweise (fehlend/aufgehoben)",
      desc: "Deutsche Fliesstextverweise im Hauptteil auf eine Bestimmung, die im zitierten Erlass fehlt oder als aufgehoben markiert ist.",
    },
    tierb_refs_fr: {
      name: "Tier B: Französische Textverweise (fehlend/aufgehoben)",
      desc: "Französische Fliesstextverweise im Hauptteil auf eine Bestimmung, die im zitierten Erlass fehlt oder als aufgehoben markiert ist.",
    },
    tierb_refs_it: {
      name: "Tier B: Italienische Textverweise (fehlend/aufgehoben)",
      desc: "Italienische Fliesstextverweise im Hauptteil auf eine Bestimmung, die im zitierten Erlass fehlt oder als aufgehoben markiert ist.",
    },
    links_repealed: {
      name: "Fussnotenverweise auf aufgehobene Erlasse",
      desc: "Ausgezeichnete Fussnotenverweise auf einen bei Fedlex aufgehobenen Erlass. Getrennt als Zählung: Fussnoten dokumentieren regulär historische Änderungen und frühere Grunderlasse.",
    },
    links_outside: {
      name: "Fussnotenverweise auf Erlasse ausserhalb des Korpus",
      desc: "Ausgezeichnete Fussnotenverweise auf geltende Erlasse ausserhalb des dreisprachigen SR-1–9-Korpus. Getrennt als Zählung: Staatsverträge (SR 0.x), Erlasse ohne SR-Nummer oder ohne dreisprachiges XML sind planmässig ausgeschlossen.",
    },
    ka_non_body: {
      name: "Getrennt gezählt: Teile ausserhalb des Hauptteils",
      desc: "Sprachunterschiede in Ingress, Übergangs- und Schlussbestimmungen, Änderungsbestimmungen und Anhängen. Getrennt gezählt, weil diese Teile oft sprachspezifisch aufgebaut sind.",
    },
    ka_generated_id: {
      name: "Getrennt gezählt: generierte Kennungen",
      desc: "Sprachunterschiede im Hauptteil auf vom XML generierten eIds (bull_uN, lbl_tab, übersetzte Labels wie lbl_5mois). Getrennt gezählt, weil sie nicht aus der Bezeichnung stammen.",
    },
    ka_dup_conflict: {
      name: "Getrennt gezählt: Erlasse mit doppelten eIds",
      desc: "Sprachunterschiede im Hauptteil der 42 Erlasse, in denen eine Sprache dieselbe eId zweimal verwendet. Getrennt gezählt, weil schlüsselbasierte Zuordnung bei doppelten eIds mehrdeutig ist.",
    },
    dup_eid_generated: {
      name: "Generierte eId wiederholt",
      desc: "Wiederholte generierte eIds (lbl_tab, *_uN) in der einsprachigen Prüfung. Getrennt gezählt, da Platzhalter in Tabellen und Listen regulär mehrfach auftreten.",
    },
    dup_eid_restart: {
      name: "Gleiche eId bei neu beginnender Nummerierung",
      desc: "Wiederholte eId zwischen Teilen mit regulärem Nummerierungsneustart (z. B. art_1 im Hauptteil und in Schlussbestimmungen). Getrennt gezählt: übliche Gesetzesstruktur.",
    },
    article_start: {
      name: "Artikelfolge beginnt nicht bei 1",
      desc: "Artikelfolgen ab höherer Nummer in Anhängen oder Schlussbestimmungen (0 im Hauptteil). Getrennt gezählt: ausserhalb des Hauptteils beginnen Auszüge oft mitten in der Zählung.",
    },
    label_suffix_start: {
      name: "Aufzählungszusätze beginnen spät",
      desc: "Aufzählungszusätze in Anhängen, die nicht bei bis beginnen (0 im Hauptteil). Getrennt gezählt: tritt nur ausserhalb des Hauptteils auf.",
    },
  },
  fr: {
    missing: {
      name: "missing (eId absent dans une autre langue)",
      desc: "Un élément structurel du corps (article, alinéa, lettre, chapitre) est présent dans une version linguistique et absent dans une autre.",
    },
    repealed_live: {
      name: "repealed_live (mention abrogée vs texte en vigueur)",
      desc: "Un élément du corps est un espace vide (abrogé) dans une version linguistique alors qu'une autre comporte encore du texte.",
    },
    article_gap: {
      name: "Numéros d'articles sautés",
      desc: "Dans le corps d'une version linguistique, les numéros d'articles sautent un ou plusieurs numéros sans mention d'abrogation (p. ex. art. 4 → art. 9).",
    },
    paragraph_gap: {
      name: "Numéros d'alinéas sautés",
      desc: "Dans un article du corps, les numéros d'alinéas sautent un numéro (p. ex. al. 3 → al. 5).",
    },
    label_order: {
      name: "Ordre de l'énumération rompu",
      desc: "Dans une énumération du corps, les lettres ou chiffres reculent au lieu de progresser.",
    },
    dup_label: {
      name: "Lettre d'énumération en double",
      desc: "Une même lettre ou un même chiffre apparaît deux fois dans une seule énumération du corps.",
    },
    dup_eid: {
      name: "Même eId sur deux éléments",
      desc: "Deux éléments structurels distincts dans le même contexte du corps portent le même identifiant XML eId.",
    },
    impossible_date: {
      name: "Date de calendrier impossible",
      desc: "Une date écrite en toutes lettres dans le corps n'existe pas dans le calendrier grégorien (RS 817.023.41 : « 31 septembre 2008 » en DE, FR et IT).",
    },
    article_suffix_gap: {
      name: "Suffixes d'articles insérés sautés",
      desc: "Les suffixes d'articles insérés dans le corps sautent une lettre ou un suffixe latin (p. ex. 71a → 71d).",
    },
    article_suffix_start: {
      name: "Suffixes d'articles insérés commençant tard",
      desc: "Les suffixes d'articles insérés dans le corps commencent à b / ter sans a / bis.",
    },
    paragraph_start: {
      name: "Alinéas ne commençant pas à 1",
      desc: "Les alinéas numérotés d'un article du corps commencent au-delà de 1.",
    },
    paragraph_order: {
      name: "Ordre des alinéas rompu",
      desc: "Les numéros d'alinéas dans un article du corps ne croissent pas strictement (souvent des sous-blocs ou redémarrages).",
    },
    paragraph_suffix_start: {
      name: "Suffixes d'alinéas commençant tard",
      desc: "Les suffixes d'alinéas insérés dans le corps ne commencent pas à bis / a.",
    },
    label_gap: {
      name: "Lettres ou chiffres d'énumération sautés",
      desc: "Les lettres ou chiffres d'une énumération du corps sautent un élément sans mention d'abrogation.",
    },
    label_start: {
      name: "Énumération ne commençant pas à a / 1",
      desc: "Une énumération du corps débute après a ou 1 (souvent une suite rédactionnelle).",
    },
    dup_paragraph: {
      name: "Numéro d'alinéa en double",
      desc: "Un même numéro d'alinéa apparaît deux fois dans un article du corps (souvent des sous-blocs légitimes).",
    },
    tierb_figures: {
      name: "Tier B : chiffres différents entre langues",
      desc: "Une heuristique Python signale les dispositions dont les nombres, dates, montants, pourcentages ou numéros d'articles diffèrent (surtout mots vs chiffres).",
    },
    tierb_refs_de: {
      name: "Tier B : renvois texte brut DE (absent/abrogé)",
      desc: "Citations en texte brut dans le corps en allemand pointant vers une disposition absente ou abrogée.",
    },
    tierb_refs_fr: {
      name: "Tier B : renvois texte brut FR (absent/abrogé)",
      desc: "Citations en texte brut dans le corps en français pointant vers une disposition absente ou abrogée.",
    },
    tierb_refs_it: {
      name: "Tier B : renvois texte brut IT (absent/abrogé)",
      desc: "Citations en texte brut dans le corps en italien pointant vers une disposition absente ou abrogée.",
    },
    links_repealed: {
      name: "Liens de notes vers des actes abrogés",
      desc: "Liens balisés en notes de bas de page vers un acte fédéral qui n'est plus en vigueur sur Fedlex. Comptés à part : les notes documentent couramment d'anciennes modifications.",
    },
    links_outside: {
      name: "Liens de notes vers des actes hors corpus",
      desc: "Liens balisés vers un acte en vigueur hors corpus XML trilingue RS 1–9. Comptés à part : les traités (RS 0.x), actes sans numéro RS ou sans XML trilingue sont exclus par conception.",
    },
    ka_non_body: {
      name: "Comptés à part : parties hors du corps",
      desc: "Différences structurelles dans les préambules, dispositions transitoires/finales, modifications et annexes. Comptés à part : mise en page souvent propre à chaque langue.",
    },
    ka_generated_id: {
      name: "Comptés à part : identifiants générés",
      desc: "Différences dans le corps portant sur des eId générés par Fedlex (bull_uN, lbl_tab, libellés traduits comme lbl_5mois). Comptés à part : non dérivés des désignations.",
    },
    ka_dup_conflict: {
      name: "Comptés à part : actes à eId en double conflictuels",
      desc: "Différences dans le corps au sein des 42 actes où une langue réutilise le même eId pour deux éléments. Comptés à part : l'appariement par clé est ambigu.",
    },
    dup_eid_generated: {
      name: "eId généré répété",
      desc: "eId générés répétés (lbl_tab, *_uN) lors du contrôle par langue. Comptés à part : ces balises de substitution se répètent normalement dans les tableaux et listes.",
    },
    dup_eid_restart: {
      name: "Même eId où la numérotation recommence",
      desc: "Même eId utilisé dans deux parties où la numérotation repart à 1 (p. ex. art_1 dans le corps et les dispositions finales). Compté à part : structure législative normale.",
    },
    article_start: {
      name: "La suite d'articles ne commence pas à 1",
      desc: "Suites d'articles ne commençant pas à 1 dans les annexes ou dispositions finales (0 dans le corps). Compté à part : hors du corps uniquement.",
    },
    label_suffix_start: {
      name: "Suffixes d'énumération commençant tard",
      desc: "Suffixes d'énumération ne commençant pas à bis dans les annexes (0 dans le corps). Compté à part : hors du corps uniquement.",
    },
  },
  it: {
    missing: {
      name: "missing (eId assente in un'altra lingua)",
      desc: "Un elemento strutturale nel corpo (articolo, capoverso, lettera, capitolo) è presente in una versione linguistica e assente in un'altra.",
    },
    repealed_live: {
      name: "repealed_live (voce abrogata vs testo vigente)",
      desc: "Un elemento nel corpo è un segnaposto abrogato vuoto in una lingua mentre un'altra lingua riporta ancora testo vigente.",
    },
    article_gap: {
      name: "Numeri di articolo saltati",
      desc: "Nel corpo di una versione linguistica i numeri degli articoli saltano uno o più numeri senza segnaposto (es. art. 4 → art. 9).",
    },
    paragraph_gap: {
      name: "Numeri di capoverso saltati",
      desc: "In un articolo del corpo i numeri dei capoversi saltano un numero (es. cpv. 3 → cpv. 5).",
    },
    label_order: {
      name: "Ordine dell'enumerazione interrotto",
      desc: "In un'enumerazione del corpo le lettere o cifre tornano indietro anziché crescere.",
    },
    dup_label: {
      name: "Lettera di enumerazione doppia",
      desc: "La stessa lettera o cifra compare più volte in una singola enumerazione del corpo.",
    },
    dup_eid: {
      name: "Stesso eId su due elementi",
      desc: "Due diversi elementi strutturali nello stesso contesto del corpo condividono lo stesso eId XML.",
    },
    impossible_date: {
      name: "Data di calendario impossibile",
      desc: "Una data scritta per esteso nel corpo non esiste nel calendario gregoriano (RS 817.023.41: «31 settembre 2008» in DE, FR e IT).",
    },
    article_suffix_gap: {
      name: "Suffissi di articoli inseriti saltati",
      desc: "I suffissi degli articoli inseriti nel corpo saltano una lettera o un suffisso latino (es. 71a → 71d).",
    },
    article_suffix_start: {
      name: "Suffissi di articoli inseriti iniziano tardi",
      desc: "I suffissi degli articoli inseriti nel corpo iniziano da b / ter senza a / bis.",
    },
    paragraph_start: {
      name: "Capoversi non iniziano da 1",
      desc: "I capoversi numerati di un articolo del corpo iniziano oltre 1.",
    },
    paragraph_order: {
      name: "Ordine dei capoversi interrotto",
      desc: "I numeri dei capoversi in un articolo del corpo non crescono strettamente (spesso sottoblocchi o ripartenze).",
    },
    paragraph_suffix_start: {
      name: "Suffissi di capoverso iniziano tardi",
      desc: "I suffissi dei capoversi inseriti nel corpo non iniziano da bis / a.",
    },
    label_gap: {
      name: "Lettere o numeri dell'enumerazione saltati",
      desc: "Le lettere o i numeri di un'enumerazione nel corpo saltano una voce senza segnaposto.",
    },
    label_start: {
      name: "Enumerazione non inizia da a / 1",
      desc: "Un'enumerazione nel corpo inizia dopo a o 1 (spesso continuazione redazionale).",
    },
    dup_paragraph: {
      name: "Numero di capoverso doppio",
      desc: "Lo stesso numero di capoverso compare due volte in un articolo del corpo (spesso sottoblocchi legittimi).",
    },
    tierb_figures: {
      name: "Tier B: cifre diverse tra le lingue",
      desc: "Un'euristica Python segnala disposizioni in cui numeri, date, importi, percentuali o numeri d'articolo estratti differiscono (soprattutto parole vs cifre).",
    },
    tierb_refs_de: {
      name: "Tier B: rimandi testo libero DE (assente/abrogato)",
      desc: "Citazioni in testo libero nel corpo in tedesco che puntano a una disposizione assente o abrogata.",
    },
    tierb_refs_fr: {
      name: "Tier B: rimandi testo libero FR (assente/abrogato)",
      desc: "Citazioni in testo libero nel corpo in francese che puntano a una disposizione assente o abrogata.",
    },
    tierb_refs_it: {
      name: "Tier B: rimandi testo libero IT (assente/abrogato)",
      desc: "Citazioni in testo libero nel corpo in italiano che puntano a una disposizione assente o abrogata.",
    },
    links_repealed: {
      name: "Rimandi in nota ad atti non più in vigore",
      desc: "Link taggati nelle note a piè di pagina verso un atto federale abrogato su Fedlex. Contati a parte: le note documentano abitualmente modifiche storiche.",
    },
    links_outside: {
      name: "Rimandi in nota ad atti fuori dal corpus",
      desc: "Link taggati verso atti in vigore fuori dal corpus XML trilingue RS 1–9. Contati a parte: trattati (RS 0.x), atti senza numero RS o senza XML trilingue sono esclusi per progetto.",
    },
    ka_non_body: {
      name: "Contati a parte: parti fuori dal corpo",
      desc: "Differenze strutturali in preamboli, disposizioni transitorie/finali, modifiche e allegati. Contate a parte: impaginazione spesso specifica per lingua.",
    },
    ka_generated_id: {
      name: "Contati a parte: identificatori generati",
      desc: "Differenze nel corpo su eId generati da Fedlex (bull_uN, lbl_tab, etichette tradotte come lbl_5mois). Contate a parte: non derivano dalle designazioni.",
    },
    ka_dup_conflict: {
      name: "Contati a parte: atti con eId doppi conflittuali",
      desc: "Differenze nel corpo nei 42 atti in cui una versione linguistica riutilizza lo stesso eId su due elementi. Contate a parte: il confronto per chiave è ambiguo.",
    },
    dup_eid_generated: {
      name: "eId generato ripetuto",
      desc: "eId generati ripetuti (lbl_tab, *_uN) nel controllo per singola lingua. Contati a parte: segnaposto ripetuti normalmente in tabelle ed elenchi.",
    },
    dup_eid_restart: {
      name: "Stesso eId dove la numerazione ricomincia",
      desc: "Stesso eId usato in sezioni dove la numerazione riparte (es. art_1 nel corpo e nelle disposizioni finali). Contato a parte: struttura legislativa ordinaria.",
    },
    article_start: {
      name: "La serie di articoli non inizia da 1",
      desc: "Serie di articoli che non iniziano da 1 in allegati o disposizioni finali (0 nel corpo). Contata a parte: solo fuori dal corpo.",
    },
    label_suffix_start: {
      name: "Suffissi dell'enumerazione iniziano tardi",
      desc: "Suffissi di enumerazione che non iniziano da bis negli allegati (0 nel corpo). Contati a parte: solo fuori dal corpo.",
    },
  },
};

// Plain-language notes for the 8 worked examples (taken directly from verified data in counts.json,
// fedcons/counts.json, council/fedcons/sample.json, and results/dates_federal/findings.csv).
const EX_NOTES = {
  en: {
    missing: "German numbers the second paragraph as 22 (art_35/para_22), while French and Italian number it paragraph 2 (art_35/para_2).",
    repealed_live: "German and French mark let. b repealed and let. d in force; Italian marks let. d repealed (footnote 'Abrogata ... 19 ago. 2020') and keeps let. b with live text.",
    article_gap: "German and French have a repealed stub article “Art. 5–8” (art_5_8); in the Italian XML “Art. 5 a 8” is plain text inside section 2, so Italian article numbers jump from 4 to 9 (also listed under missing).",
    paragraph_gap: "German and French have paragraphs 1, 2, 3, 4, 5 in Art. 13; Italian jumps from paragraph 3 to 5 (also listed under missing: art_13/para_4 absent in IT).",
    label_order: "German and Italian list items a., b., c., d., e., f.; French lists a., b., c., d., e., d. — the final item drops backwards from e (5) to d (4).",
    dup_label: "German and French list items a. through g.; Italian lists a., b., c., d., d., f., g. — letter d. appears twice in the same list.",
    dup_eid: "German has one element with eId art_86_k/para_1; both the French and Italian XML assign eId art_86_k/para_1 to two distinct paragraphs.",
    impossible_date: "September has 30 days. All three official Fedlex XML versions print “31. September 2008” / “31 septembre 2008” / “31 settembre 2008” in this transitional provision.",
  },
  de: {
    missing: "Im Deutschen trägt der zweite Absatz die Nummer 22 (art_35/para_22), während Französisch und Italienisch ihn als Absatz 2 führen (art_35/para_2).",
    repealed_live: "Deutsch und Französisch markieren Bst. b als aufgehoben und Bst. d als geltend; Italienisch markiert Bst. d als aufgehoben (Fussnote «Abrogata ... 19 ago. 2020») und führt Bst. b mit geltendem Text.",
    article_gap: "Deutsch und Französisch haben einen aufgehobenen Platzhalter-Artikel «Art. 5–8» (art_5_8); im italienischen XML steht «Art. 5 a 8» als Fliesstext im Abschnitt 2, weshalb die Artikelnummern von 4 auf 9 springen (auch unter missing gelistet).",
    paragraph_gap: "Deutsch und Französisch führen in Art. 13 die Absätze 1, 2, 3, 4, 5; Italienisch springt von Absatz 3 auf 5 (auch unter missing gelistet: art_13/para_4 fehlt im IT).",
    label_order: "Deutsch und Italienisch zählen a., b., c., d., e., f.; Französisch zählt a., b., c., d., e., d. — der letzte Buchstabe fällt von e (5) auf d (4) zurück.",
    dup_label: "Deutsch und Französisch zählen a. bis g.; Italienisch zählt a., b., c., d., d., f., g. — der Buchstabe d. kommt in derselben Aufzählung zweimal vor.",
    dup_eid: "Deutsch hat ein Element mit eId art_86_k/para_1; das französische und das italienische XML vergeben art_86_k/para_1 an zwei verschiedene Absätze.",
    impossible_date: "Der September hat 30 Tage. Alle drei offiziellen Fedlex-XML-Fassungen schreiben «31. September 2008» / «31 septembre 2008» / «31 settembre 2008» in dieser Übergangsbestimmung.",
  },
  fr: {
    missing: "La version allemande numérote le deuxième alinéa 22 (art_35/para_22), alors que les versions française et italienne le numérotent 2 (art_35/para_2).",
    repealed_live: "L'allemand et le français indiquent let. b abrogée et let. d en vigueur ; l'italien indique let. d abrogée (note « Abrogata ... 19 ago. 2020 ») et maintient le texte de let. b.",
    article_gap: "L'allemand et le français ont un article abrogé « Art. 5–8 » (art_5_8) ; dans le XML italien, « Art. 5 a 8 » est en texte brut dans la section 2, si bien que les articles sautent de 4 à 9 (déjà signalé sous missing).",
    paragraph_gap: "L'allemand et le français comptent les alinéas 1, 2, 3, 4, 5 à l'art. 13 ; l'italien saute de l'alinéa 3 à 5 (déjà signalé sous missing : art_13/para_4 absent en IT).",
    label_order: "L'allemand et l'italien énumèrent a., b., c., d., e., f. ; le français énumère a., b., c., d., e., d. — la dernière lettre revient en arrière de e (5) à d (4).",
    dup_label: "L'allemand et le français énumèrent a. à g. ; l'italien énumère a., b., c., d., d., f., g. — la lettre d. apparaît deux fois dans la même liste.",
    dup_eid: "L'allemand attribue l'eId art_86_k/para_1 à un seul élément ; les XML français et italien l'attribuent chacun à deux alinéas distincts.",
    impossible_date: "Le mois de septembre compte 30 jours. Les trois versions XML officielles sur Fedlex indiquent « 31. September 2008 » / « 31 septembre 2008 » / « 31 settembre 2008 » dans cette disposition transitoire.",
  },
  it: {
    missing: "Il tedesco numera il secondo capoverso 22 (art_35/para_22), mentre francese e italiano lo numerano 2 (art_35/para_2).",
    repealed_live: "Tedesco e francese indicano la lett. b abrogata e la lett. d vigente; l'italiano indica la lett. d abrogata (nota «Abrogata ... 19 ago. 2020») e mantiene il testo della lett. b.",
    article_gap: "Tedesco e francese hanno un articolo abrogato «Art. 5–8» (art_5_8); nell'XML italiano «Art. 5 a 8» è testo semplice nella sezione 2, quindi gli articoli saltano da 4 a 9 (già elencato in missing).",
    paragraph_gap: "Tedesco e francese hanno i capoversi 1, 2, 3, 4, 5 nell'art. 13; l'italiano salta dal capoverso 3 al 5 (già elencato in missing: art_13/para_4 assente in IT).",
    label_order: "Tedesco e italiano elencano a., b., c., d., e., f.; il francese elenca a., b., c., d., e., d. — l'ultima voce retrocede da e (5) a d (4).",
    dup_label: "Tedesco e francese elencano da a. a g.; l'italiano elenca a., b., c., d., d., f., g. — la lettera d. compare due volte nella stessa lista.",
    dup_eid: "Il tedesco ha un solo elemento con eId art_86_k/para_1; gli XML francese e italiano assegnano art_86_k/para_1 a due capoversi diversi.",
    impossible_date: "Settembre ha 30 giorni. Tutte e tre le versioni XML ufficiali su Fedlex riportano «31. September 2008» / «31 septembre 2008» / «31 settembre 2008» in questa disposizione transitoria.",
  },
};

const INLINE_LIST_ORDER = [
  "impossible_date",
  "links_repealed",
  "links_outside",
  "tierb_figures",
  "tierb_refs_de",
  "tierb_refs_fr",
  "tierb_refs_it",
];

function tr(lang) {
  const d = S[lang] || S.en;
  return (k, vars = {}) =>
    String(d[k] ?? S.en[k] ?? k).replace(/\{(\w+)\}/g, (_, v) => (v in vars ? vars[v] : `{${v}}`));
}

function classMeta(id, lang) {
  return (CLASS_INFO[lang] || CLASS_INFO.en)[id] || CLASS_INFO.en[id] || { name: id, desc: "" };
}

function fmtPct(v, lang) {
  const loc = lang === "de" ? "de-CH" : lang === "fr" ? "fr-CH" : lang === "it" ? "it-CH" : "en-US";
  return new Intl.NumberFormat(loc, { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(v) + " %";
}

function fedlexUrl(eli, lang, eid) {
  const base = `https://www.fedlex.admin.ch/${eli}/${lang}`;
  if (!eid) return base;
  return `${base}#${String(eid).replaceAll("/", "_")}`;
}

function triggerCsv(filename, headers, rows) {
  const csv = toCsv(headers, rows);
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---------------------------------------------------------------------------
// Hand-written SVG horizontal bar visual (three independent bands, never summed)
// ---------------------------------------------------------------------------
function renderBandsSvg(bands, t, lang) {
  const groups = [
    { key: "published", title: t("band_published"), items: bands.published, color: "var(--cb-teal)" },
    { key: "unverified", title: t("band_unverified"), items: bands.unverified, color: "var(--cb-amber)" },
    { key: "counts", title: t("band_counts"), items: bands.counts, color: "var(--cb-slate)" },
  ];

  const W = 900;
  const labelW = 310;
  const rightPad = 95;
  const barMaxW = W - labelW - rightPad;
  const rowH = 22;
  const headH = 28;
  const bandGap = 16;

  let y = 10;
  const chunks = [];

  for (const g of groups) {
    const maxVal = Math.max(1, ...g.items.map((it) => it.count));
    chunks.push(
      `<g class="fed-svg-band" data-band="${g.key}">`,
      `<text x="4" y="${y + 16}" class="fed-svg-band-title">${escHtml(g.title)}</text>`,
      `<text x="${W - 4}" y="${y + 16}" text-anchor="end" class="fed-svg-band-scale">${escHtml(
        t("band_scale_note", { max: fmtNum(maxVal, lang) })
      )}</text>`,
      `<line x1="0" x2="${W}" y1="${y + 22}" y2="${y + 22}" class="fed-svg-rule"/>`
    );
    y += headH;

    for (const it of g.items) {
      const info = classMeta(it.id, lang);
      const shortLbl = info.name.length > 42 ? info.name.slice(0, 41) + "…" : info.name;
      const bw = Math.max(3, (it.count / maxVal) * barMaxW);
      const fill = it.kernel_checked ? g.color : `url(#fed-hatch-${g.key})`;
      const stroke = it.kernel_checked ? "none" : g.color;
      chunks.push(
        `<g class="fed-svg-row">`,
        `<title>${escHtml(info.name)}: ${escHtml(fmtNum(it.count, lang))} (${escHtml(t(`unit_${it.unit}`))})</title>`,
        `<text x="${labelW - 10}" y="${y + 15}" text-anchor="end" class="fed-svg-lbl">${escHtml(shortLbl)}</text>`,
        `<rect x="${labelW}" y="${y + 4}" width="${barMaxW}" height="14" rx="2" class="fed-svg-track"/>`,
        `<rect x="${labelW}" y="${y + 4}" width="${bw.toFixed(1)}" height="14" rx="2" fill="${fill}" stroke="${stroke}" stroke-width="${it.kernel_checked ? 0 : 1.2}"/>`,
        `<text x="${(labelW + bw + 6).toFixed(1)}" y="${y + 15}" class="fed-svg-val">${escHtml(fmtNum(it.count, lang))}</text>`,
        `</g>`
      );
      y += rowH;
    }
    chunks.push(`</g>`);
    y += bandGap;
  }

  const H = y;
  return `
    <svg viewBox="0 0 ${W} ${H}" class="fed-bars-svg" role="img" aria-labelledby="fed-svg-title fed-svg-desc">
      <title id="fed-svg-title">${escHtml(t("visual_title"))}</title>
      <desc id="fed-svg-desc">${escHtml(t("visual_desc"))}</desc>
      <defs>
        <pattern id="fed-hatch-published" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="6" height="6" fill="var(--cb-teal-soft)"/>
          <line x1="0" y1="0" x2="0" y2="6" stroke="var(--cb-teal)" stroke-width="2.2"/>
        </pattern>
        <pattern id="fed-hatch-unverified" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="6" height="6" fill="var(--cb-amber-soft)"/>
          <line x1="0" y1="0" x2="0" y2="6" stroke="var(--cb-amber)" stroke-width="2.2"/>
        </pattern>
        <pattern id="fed-hatch-counts" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="6" height="6" fill="var(--cb-slate-soft)"/>
          <line x1="0" y1="0" x2="0" y2="6" stroke="var(--cb-slate)" stroke-width="2.2"/>
        </pattern>
      </defs>
      ${chunks.join("")}
    </svg>`;
}

// ---------------------------------------------------------------------------
// Format cell helpers for the master table
// ---------------------------------------------------------------------------
function renderCountSub(it, t, lang) {
  const parts = [];
  if (it.id === "missing" || it.id === "repealed_live") {
    parts.push(t("sub_provs", { n: fmtNum(it.distinct_provisions, lang) }));
  } else if (it.id === "impossible_date") {
    parts.push(t("sub_dates_meta", { dates: fmtNum(it.dates_read, lang) }));
  } else if (it.id === "tierb_figures") {
    parts.push(
      t("sub_body_of", {
        body: fmtNum(it.body_count, lang),
        compared: fmtNum(it.provisions_compared, lang),
      })
    );
  } else if (it.id.startsWith("tierb_refs_")) {
    parts.push(
      t("sub_body_split", {
        m: fmtNum(it.body_missing, lang),
        r: fmtNum(it.body_repealed, lang),
        all: fmtNum(it.all_flagged, lang),
      })
    );
  } else if (it.id === "ka_non_body" && it.by_ctx) {
    parts.push(
      t("sub_nonbody_ctx", {
        annex: fmtNum(it.by_ctx.annex, lang),
        tf: fmtNum(it.by_ctx.transitional_final, lang),
        am: fmtNum(it.by_ctx.amending, lang),
        pre: fmtNum(it.by_ctx.preamble, lang),
      })
    );
  } else if (it.id === "ka_generated_id" || it.id === "ka_dup_conflict") {
    parts.push(
      t("sub_gen_split", {
        m: fmtNum(it.missing_body, lang),
        r: fmtNum(it.repealed_live_body, lang),
      })
    );
  } else if (it.by_lang) {
    parts.push(
      t("sub_lang_tri", {
        de: fmtNum(it.by_lang.de || 0, lang),
        fr: fmtNum(it.by_lang.fr || 0, lang),
        it: fmtNum(it.by_lang.it || 0, lang),
      })
    );
    if (it.layer === "numbering" && it.band !== "counts" && it.other_ctx > 0) {
      parts.push(t("sub_other_ctx", { n: fmtNum(it.other_ctx, lang) }));
    }
  }
  return parts.length ? `<div class="faint fed-subline">${escHtml(parts.join(" · "))}</div>` : "";
}

function renderPrecisionCell(it, t, lang) {
  if (it.precision_kind === "council" && it.precision != null) {
    const ci = it.ci95 ? `[${fmtPct(it.ci95[0], lang)}–${fmtPct(it.ci95[1], lang)}]` : "";
    return `<strong>${escHtml(fmtPct(it.precision, lang))}</strong><div class="faint mono fed-subline">${escHtml(ci)} (n=${escHtml(fmtNum(it.judged, lang))})</div>`;
  }
  if (it.precision_kind === "official_xml") {
    return `<span class="fed-subline">${escHtml(t("prec_official_xml", { n: fmtNum(it.judged, lang) }))}</span>`;
  }
  if (it.precision_kind === "not_measured") {
    return `<span class="faint">${escHtml(t("prec_not_measured"))}</span>`;
  }
  return `<span class="faint">${escHtml(t("prec_not_judged"))}</span>`;
}

function renderStatusBadge(it, t) {
  const clsMap = {
    findings: "badge-live",
    unverified_candidates: "badge-heuristic",
    counts_not_errors: "badge-muted",
    kept_apart: "badge-muted",
    other_contexts_only: "badge-muted",
  };
  return `<span class="badge ${clsMap[it.published_as] || "badge-muted"}">${escHtml(
    t(`pub_${it.published_as}`)
  )}</span>`;
}

function renderMasterTable(bands, threshold, t, lang) {
  const groups = [
    { key: "published", title: t("band_published"), desc: t("band_published_desc", { threshold }), items: bands.published },
    { key: "unverified", title: t("band_unverified"), desc: t("band_unverified_desc", { threshold }), items: bands.unverified },
    { key: "counts", title: t("band_counts"), desc: t("band_counts_desc"), items: bands.counts },
  ];

  const tbodies = groups
    .map((g) => {
      const rows = g.items
        .map((it) => {
          const info = classMeta(it.id, lang);
          const actsCell =
            it.id === "ka_dup_conflict"
              ? `${escHtml(fmtNum(it.acts_affected, lang))}<div class="faint fed-subline">${escHtml(
                  t("sub_dup_acts", {
                    body_acts: fmtNum(it.acts_with_body_diffs, lang),
                    all_acts: fmtNum(it.acts_affected, lang),
                  })
                )}</div>`
              : it.acts_affected != null
              ? escHtml(fmtNum(it.acts_affected, lang))
              : "–";

          const listLink = it.inline_list
            ? `<button type="button" class="btn-link fed-jump-list" data-list="${escHtml(it.inline_list)}">${escHtml(t("view_below"))}</button>`
            : `<a href="${escHtml(it.list_href)}">${escHtml(t("open_list"))} →</a>`;

          const csvLink = it.csv_href
            ? `<a href="${escHtml(it.csv_href)}" download>${escHtml(t("csv_dl"))}</a>`
            : "";

          return `<tr>
            <td class="fed-cls-cell">
              <div class="fed-cls-head"><strong>${escHtml(info.name)}</strong> <code class="fed-code">${escHtml(it.id)}</code></div>
              <div class="muted fed-cls-desc">${escHtml(info.desc)}</div>
            </td>
            <td class="num">
              <strong>${escHtml(fmtNum(it.count, lang))}</strong>
              <div class="faint fed-subline">${escHtml(t(`unit_${it.unit}`))}</div>
              ${renderCountSub(it, t, lang)}
            </td>
            <td class="num">${actsCell}</td>
            <td>${renderPrecisionCell(it, t, lang)}</td>
            <td><span class="badge ${it.kernel_checked ? "badge-kernel" : "badge-heuristic"}">${escHtml(
              it.kernel_checked ? t("kernel_yes") : t("kernel_no")
            )}</span></td>
            <td>${renderStatusBadge(it, t)}</td>
            <td class="fed-links-cell">${listLink}${csvLink ? `<div class="fed-subline">${csvLink}</div>` : ""}</td>
          </tr>`;
        })
        .join("");

      return `<tbody class="fed-band-body" data-band="${g.key}">
        <tr class="fed-band-header-row">
          <th colspan="7" scope="colgroup">
            <div class="fed-band-banner">
              <span class="fed-band-dot fed-dot-${g.key}" aria-hidden="true"></span>
              <strong>${escHtml(g.title)}</strong>
              <span class="muted fed-band-desc">${escHtml(g.desc)}</span>
            </div>
          </th>
        </tr>
        ${rows}
      </tbody>`;
    })
    .join("");

  return `
    <div class="table-wrap">
      <table class="data-table fed-master-table">
        <thead>
          <tr>
            <th>${escHtml(t("col_class"))}</th>
            <th class="num">${escHtml(t("col_count"))}</th>
            <th class="num">${escHtml(t("col_acts"))}</th>
            <th>${escHtml(t("col_precision"))}</th>
            <th>${escHtml(t("col_kernel"))}</th>
            <th>${escHtml(t("col_status"))}</th>
            <th>${escHtml(t("col_links"))}</th>
          </tr>
        </thead>
        ${tbodies}
      </table>
    </div>`;
}

// ---------------------------------------------------------------------------
// Worked examples (1 per published class)
// ---------------------------------------------------------------------------
function renderExamples(examples, t, lang) {
  const titleLang = lang === "fr" || lang === "it" ? lang : "de";
  const notes = EX_NOTES[lang] || EX_NOTES.en;
  return `<div class="fed-examples-grid">${examples
    .map((ex) => {
      const info = classMeta(ex.cls, lang);
      const short = (ex.shorts && (ex.shorts[titleLang] || ex.shorts.de || ex.shorts.fr)) || "";
      const actTitle = (ex.titles && (ex.titles[titleLang] || ex.titles.de)) || "";
      const note = notes[ex.cls] || "";
      let metaLine = "";
      let extraHtml = "";
      let fedlexLinksHtml = "";

      if (ex.cls === "missing" || ex.cls === "repealed_live") {
        metaLine = `${ex.where || ex.eid}`;
        fedlexLinksHtml = ["de", "fr", "it"]
          .map((l) => `<a href="${escHtml(ex.fedlex_links[l])}" target="_blank" rel="noopener noreferrer">${l.toUpperCase()} ↗</a>`)
          .join(" · ");
      } else if (ex.cls === "impossible_date") {
        metaLine = ex.items.map((x) => `${x.lang.toUpperCase()}: “${x.written}”`).join(" · ");
        extraHtml = `<ul class="fed-ex-snippets">${ex.items
          .map(
            (x) =>
              `<li lang="${escHtml(x.lang)}"><span class="mono">${escHtml(x.lang.toUpperCase())} (${escHtml(x.where)})</span>: “${escHtml(
                x.excerpt.slice(0, 170)
              )}”</li>`
          )
          .join("")}</ul>`;
        fedlexLinksHtml = ex.items
          .map((x) => `<a href="${escHtml(x.link)}" target="_blank" rel="noopener noreferrer">${x.lang.toUpperCase()} ↗</a>`)
          .join(" · ");
      } else {
        const arrow = ex.to_val ? `${ex.from_val} → ${ex.to_val}` : ex.from_val;
        metaLine = `${ex.lang.toUpperCase()} · ${ex.eid} (${arrow})`;
        if (ex.designations) {
          const lines = ["de", "fr", "it"]
            .map((l) => {
              const dObj = ex.designations[l];
              if (!dObj) return "";
              const val = Object.values(dObj)[0];
              const str = Array.isArray(val)
                ? (Array.isArray(val[0]) ? val[0].join(", ") : val.join(", "))
                : String(val);
              return `<span class="mono">${l.toUpperCase()}</span>: ${escHtml(str)}`;
            })
            .filter(Boolean);
          if (lines.length) {
            extraHtml = `<div class="fed-ex-desig">${lines.join("<br>")}</div>`;
          }
        }
        fedlexLinksHtml = `<a href="${escHtml(ex.fedlex_link)}" target="_blank" rel="noopener noreferrer">${escHtml(
          t("ex_open_fedlex")
        )} (${ex.lang.toUpperCase()}) ↗</a>`;
      }

      return `<article class="fed-example-card">
        <div class="fed-ex-top">
          <span class="badge badge-live">${escHtml(info.name)}</span>
          <code class="fed-code">${escHtml(ex.cls)}</code>
        </div>
        <h3 class="fed-ex-act">
          <a href="#/act/${encodeURIComponent(ex.actid)}">SR ${escHtml(ex.sr)}</a>${short ? ` (${escHtml(short)})` : ""}
        </h3>
        <div class="faint fed-ex-title">${escHtml(actTitle)}</div>
        <div class="mono fed-ex-where">${escHtml(metaLine)}</div>
        <p class="fed-ex-note">${escHtml(note)}</p>
        ${extraHtml}
        <div class="fed-ex-links">
          ${ex.fid ? `<a class="btn btn-sm btn-primary" href="#/finding/${encodeURIComponent(ex.fid)}">${escHtml(t("ex_open_finding"))}</a>` : ""}
          <a class="btn btn-sm" href="#/act/${encodeURIComponent(ex.actid)}">${escHtml(t("ex_open_act"))}</a>
          ${
            ex.cls === "impossible_date"
              ? `<button type="button" class="btn btn-sm fed-jump-list" data-list="impossible_date">${escHtml(t("ex_open_class"))}</button>`
              : `<a class="btn btn-sm" href="${escHtml(ex.list_href)}">${escHtml(t("ex_open_class"))}</a>`
          }
          <span class="fed-ex-fedlex">${fedlexLinksHtml}</span>
        </div>
      </article>`;
    })
    .join("")}</div>`;
}

// ---------------------------------------------------------------------------
// Lazy-loaded list panel for classes with no other page on the site
// ---------------------------------------------------------------------------
function setupInlineLists(root, overview, ctx, t, lang, initialList) {
  const tabsMount = root.querySelector("#fed-list-tabs");
  const bodyMount = root.querySelector("#fed-list-body");
  if (!tabsMount || !bodyMount) return { selectList: () => {} };

  const allItems = [...overview.bands.published, ...overview.bands.unverified, ...overview.bands.counts];
  const byId = Object.fromEntries(allItems.map((x) => [x.id, x]));

  let activeId = INLINE_LIST_ORDER.includes(initialList) ? initialList : "impossible_date";
  let loadSeq = 0;

  function renderTabs() {
    tabsMount.innerHTML = INLINE_LIST_ORDER.map((id) => {
      const item = byId[id];
      const info = classMeta(id, lang);
      const sel = id === activeId;
      return `<button type="button" role="tab" class="tab-btn fed-list-tab" aria-selected="${sel}" data-list="${escHtml(id)}">
        <span>${escHtml(info.name)}</span>
        <span class="mono fed-tab-count">${escHtml(fmtNum(item ? item.count : 0, lang))}</span>
      </button>`;
    }).join("");
    tabsMount.querySelectorAll(".fed-list-tab").forEach((btn) => {
      btn.addEventListener("click", () => selectList(btn.dataset.list, false));
    });
  }

  async function selectList(id, scrollIntoView) {
    if (!INLINE_LIST_ORDER.includes(id)) return;
    activeId = id;
    renderTabs();
    const seq = ++loadSeq;
    bodyMount.innerHTML = `<p class="muted">${escHtml(t("list_loading"))}</p>`;
    if (scrollIntoView) {
      const sec = root.querySelector("#fed-inline-lists");
      if (sec) sec.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    let data;
    try {
      data = await ctx.loadFederalList(id);
    } catch (err) {
      if (seq === loadSeq && document.body.contains(bodyMount)) {
        bodyMount.innerHTML = `<p class="muted">${escHtml(t("list_error"))} (${escHtml(err.message)})</p>`;
      }
      return;
    }
    if (seq !== loadSeq || !document.body.contains(bodyMount)) return;
    renderLoadedList(id, data);
  }

  function renderLoadedList(id, data) {
    const info = classMeta(id, lang);
    const metaItem = byId[id];
    let q = "";
    let langF = "";
    let subF = "";
    let page = 1;

    const truncNotice = data.truncated
      ? `<div class="callout callout-warn" style="margin:0.65rem 0">
          ${escHtml(
            id === "tierb_figures"
              ? t("list_truncated_fig", {
                  shown: fmtNum(data.shown, lang),
                  body: fmtNum(data.total_body, lang),
                  all: fmtNum(data.total_all, lang),
                })
              : t("list_truncated", {
                  shown: fmtNum(data.shown, lang),
                  total: fmtNum(data.total, lang),
                })
          )}
          <a href="${escHtml(data.csv_href)}" download style="margin-left:0.5rem;font-weight:600">${escHtml(t("list_csv_full"))} ↓</a>
        </div>`
      : "";

    const showLangFilter = id === "links_repealed" || id === "links_outside" || id === "tierb_figures";
    const showSubFilter = id.startsWith("tierb_refs_");

    bodyMount.innerHTML = `
      <div class="fed-list-head">
        <div>
          <h3 style="margin:0">${escHtml(info.name)} <code class="fed-code">${escHtml(id)}</code></h3>
          <p class="muted" style="margin:0.2rem 0 0;font-size:0.86rem">${escHtml(info.desc)}</p>
        </div>
        <div class="fed-list-actions">
          ${metaItem ? renderStatusBadge(metaItem, t) : ""}
          <button type="button" class="btn btn-sm" id="fed-l-csv">${escHtml(t("list_csv_view"))}</button>
          <a class="btn btn-sm btn-primary" href="${escHtml(data.csv_href)}" download>${escHtml(t("list_csv_full"))} ↓</a>
        </div>
      </div>
      ${truncNotice}
      <div class="filters-bar fed-list-filters">
        <div class="filter-field" style="flex:1;min-width:12rem">
          <input type="search" id="fed-l-q" placeholder="${escHtml(t("list_search_ph"))}" aria-label="${escHtml(t("list_search_ph"))}">
        </div>
        ${
          showLangFilter
            ? `<div class="filter-field">
                <select id="fed-l-lang" aria-label="${escHtml(t("col_lang"))}">
                  <option value="">${escHtml(t("list_all_langs"))}</option>
                  <option value="de">DE</option>
                  <option value="fr">FR</option>
                  <option value="it">IT</option>
                </select>
              </div>`
            : ""
        }
        ${
          showSubFilter
            ? `<div class="filter-field">
                <select id="fed-l-sub" aria-label="${escHtml(t("col_ref_cls"))}">
                  <option value="">${escHtml(t("list_all_sub"))}</option>
                  <option value="target_missing">target_missing</option>
                  <option value="target_repealed">target_repealed</option>
                </select>
              </div>`
            : ""
        }
      </div>
      <p class="muted" id="fed-l-count" style="font-size:0.84rem;margin:0.4rem 0"></p>
      <div id="fed-l-table"></div>
    `;

    const qEl = bodyMount.querySelector("#fed-l-q");
    const langEl = bodyMount.querySelector("#fed-l-lang");
    const subEl = bodyMount.querySelector("#fed-l-sub");
    const countEl = bodyMount.querySelector("#fed-l-count");
    const tblEl = bodyMount.querySelector("#fed-l-table");

    function filterRows() {
      const qf = foldText(q);
      return (data.rows || []).filter((r) => {
        if (id === "impossible_date") {
          if (qf) {
            const hay = foldText(`${r.sr} ${r.lang} ${r.where} ${r.written} ${r.excerpt}`);
            if (!hay.includes(qf)) return false;
          }
          return true;
        }
        if (id === "links_repealed" || id === "links_outside") {
          // [actid, sr, lang, site, target, eli]
          if (langF && r[2] !== langF) return false;
          if (qf && !foldText(`${r[1]} ${r[3]} ${r[4]}`).includes(qf)) return false;
          return true;
        }
        if (id === "tierb_figures") {
          // [actid, sr, eid, diff_class, odd_lang, diff_types, f_de, f_fr, f_it, eli]
          if (langF && r[4] !== langF) return false;
          if (qf && !foldText(`${r[1]} ${r[2]} ${r[5]} ${r[6]} ${r[7]} ${r[8]}`).includes(qf)) return false;
          return true;
        }
        // tierb_refs_{de,fr,it}: [actid, sr, eid, class, span, target, target_actid, target_sr, eli]
        if (subF && r[3] !== subF) return false;
        if (qf && !foldText(`${r[1]} ${r[2]} ${r[4]} ${r[5]} ${r[7]}`).includes(qf)) return false;
        return true;
      });
    }

    function drawTable() {
      const rows = filterRows();
      const totalPages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
      if (page > totalPages) page = totalPages;
      const slice = rows.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
      countEl.textContent = t("list_showing", {
        shown: fmtNum(slice.length, lang),
        total: fmtNum(rows.length, lang),
      });

      let thead = "";
      let tbody = "";
      if (id === "impossible_date") {
        thead = `<tr><th>${escHtml(t("col_sr"))}</th><th>${escHtml(t("col_lang"))}</th><th>${escHtml(
          t("col_where")
        )}</th><th>${escHtml(t("col_detail"))}</th><th>${escHtml(t("col_fedlex"))}</th></tr>`;
        tbody = slice
          .map(
            (r) => `<tr>
            <td class="mono"><a href="#/act/${encodeURIComponent(r.actid)}">SR ${escHtml(r.sr)}</a></td>
            <td class="mono">${escHtml(r.lang.toUpperCase())}</td>
            <td class="mono">${escHtml(r.where)}</td>
            <td><strong>${escHtml(r.written)}</strong><div class="muted fed-subline" lang="${escHtml(r.lang)}">${escHtml(
              r.excerpt
            )}</div></td>
            <td><a href="${escHtml(r.link)}" target="_blank" rel="noopener noreferrer">Fedlex ↗</a></td>
          </tr>`
          )
          .join("");
      } else if (id === "links_repealed" || id === "links_outside") {
        thead = `<tr><th>${escHtml(t("col_sr"))}</th><th>${escHtml(t("col_lang"))}</th><th>${escHtml(
          t("col_where")
        )}</th><th>${escHtml(t("col_target"))}</th><th>${escHtml(t("col_fedlex"))}</th></tr>`;
        tbody = slice
          .map((r) => {
            const citeUrl = fedlexUrl(r[5], r[2], r[3]);
            const targetUrl = `https://www.fedlex.admin.ch/${r[4]}/${r[2]}`;
            return `<tr>
              <td class="mono"><a href="#/act/${encodeURIComponent(r[0])}">SR ${escHtml(r[1])}</a></td>
              <td class="mono">${escHtml(r[2].toUpperCase())}</td>
              <td class="mono">${escHtml(r[3] || "—")}</td>
              <td class="mono">${escHtml(r[4])}</td>
              <td class="fed-links-cell">
                <a href="${escHtml(citeUrl)}" target="_blank" rel="noopener noreferrer">${escHtml(t("open_citing"))}</a> ·
                <a href="${escHtml(targetUrl)}" target="_blank" rel="noopener noreferrer">${escHtml(t("open_target"))}</a>
              </td>
            </tr>`;
          })
          .join("");
      } else if (id === "tierb_figures") {
        thead = `<tr><th>${escHtml(t("col_sr"))}</th><th>${escHtml(t("col_where"))}</th><th>${escHtml(
          t("col_diff_type")
        )}</th><th>${escHtml(t("col_figures"))}</th><th>${escHtml(t("col_fedlex"))}</th></tr>`;
        tbody = slice
          .map((r) => {
            const deUrl = fedlexUrl(r[9], "de", r[2]);
            const frUrl = fedlexUrl(r[9], "fr", r[2]);
            const itUrl = fedlexUrl(r[9], "it", r[2]);
            return `<tr>
              <td class="mono"><a href="#/act/${encodeURIComponent(r[0])}">SR ${escHtml(r[1])}</a></td>
              <td class="mono">${escHtml(r[2])}</td>
              <td>${escHtml(r[5])}${r[4] ? ` <span class="mono faint">(${escHtml(r[4].toUpperCase())})</span>` : ""}</td>
              <td class="mono fed-figs-cell">DE: ${escHtml(r[6] || "—")} | FR: ${escHtml(r[7] || "—")} | IT: ${escHtml(
                r[8] || "—"
              )}</td>
              <td class="mono">
                <a href="${escHtml(deUrl)}" target="_blank" rel="noopener noreferrer">DE</a> ·
                <a href="${escHtml(frUrl)}" target="_blank" rel="noopener noreferrer">FR</a> ·
                <a href="${escHtml(itUrl)}" target="_blank" rel="noopener noreferrer">IT</a>
              </td>
            </tr>`;
          })
          .join("");
      } else {
        const refLang = data.lang || "de";
        thead = `<tr><th>${escHtml(t("col_sr"))}</th><th>${escHtml(t("col_where"))}</th><th>${escHtml(
          t("col_ref_cls")
        )}</th><th>${escHtml(t("col_span"))}</th><th>${escHtml(t("col_target"))}</th><th>${escHtml(
          t("col_fedlex")
        )}</th></tr>`;
        tbody = slice
          .map((r) => {
            const citeUrl = fedlexUrl(r[8], refLang, r[2]);
            const targetCell = r[7]
              ? `<a href="#/act/${encodeURIComponent(r[6])}">SR ${escHtml(r[7])}</a> <span class="mono faint">${escHtml(r[5])}</span>`
              : `<span class="mono">${escHtml(r[5])}</span>`;
            return `<tr>
              <td class="mono"><a href="#/act/${encodeURIComponent(r[0])}">SR ${escHtml(r[1])}</a></td>
              <td class="mono">${escHtml(r[2])}</td>
              <td><span class="badge badge-heuristic">${escHtml(r[3])}</span></td>
              <td lang="${escHtml(refLang)}">${escHtml(r[4])}</td>
              <td>${targetCell}</td>
              <td><a href="${escHtml(citeUrl)}" target="_blank" rel="noopener noreferrer">${escHtml(
                refLang.toUpperCase()
              )} ↗</a></td>
            </tr>`;
          })
          .join("");
      }

      const colspan = id.startsWith("tierb_refs_") ? 6 : 5;
      tblEl.innerHTML = `
        <div class="table-wrap">
          <table class="data-table">
            <thead>${thead}</thead>
            <tbody>${tbody || `<tr><td colspan="${colspan}" class="muted">${escHtml(t("no_rows"))}</td></tr>`}</tbody>
          </table>
        </div>
        ${
          totalPages > 1
            ? `<div class="pagination">
                <span class="muted">${escHtml(t("page_of", { cur: page, pages: totalPages }))}</span>
                <div style="display:flex;gap:0.4rem">
                  <button type="button" class="btn btn-sm" id="fed-l-prev" ${page <= 1 ? "disabled" : ""}>${escHtml(t("prev"))}</button>
                  <button type="button" class="btn btn-sm" id="fed-l-next" ${page >= totalPages ? "disabled" : ""}>${escHtml(t("next"))}</button>
                </div>
              </div>`
            : ""
        }`;

      const prevBtn = tblEl.querySelector("#fed-l-prev");
      const nextBtn = tblEl.querySelector("#fed-l-next");
      if (prevBtn) prevBtn.addEventListener("click", () => { page = Math.max(1, page - 1); drawTable(); });
      if (nextBtn) nextBtn.addEventListener("click", () => { page = Math.min(totalPages, page + 1); drawTable(); });
    }

    qEl.addEventListener("input", () => { q = qEl.value; page = 1; drawTable(); });
    if (langEl) langEl.addEventListener("change", () => { langF = langEl.value; page = 1; drawTable(); });
    if (subEl) subEl.addEventListener("change", () => { subF = subEl.value; page = 1; drawTable(); });

    bodyMount.querySelector("#fed-l-csv").addEventListener("click", () => {
      const rows = filterRows();
      if (id === "impossible_date") {
        triggerCsv(
          "federal_impossible_dates.csv",
          ["sr", "actid", "lang", "where", "written", "fedlex_link", "excerpt"],
          rows.map((r) => [r.sr, r.actid, r.lang, r.where, r.written, r.link, r.excerpt])
        );
      } else if (id === "links_repealed" || id === "links_outside") {
        triggerCsv(
          `federal_${id}.csv`,
          ["sr", "actid", "lang", "site", "target", "citing_fedlex", "target_fedlex"],
          rows.map((r) => [r[1], r[0], r[2], r[3], r[4], fedlexUrl(r[5], r[2], r[3]), `https://www.fedlex.admin.ch/${r[4]}/${r[2]}`])
        );
      } else if (id === "tierb_figures") {
        triggerCsv(
          "federal_tierb_figures.csv",
          ["sr", "actid", "eid", "diff_class", "odd_lang", "diff_types", "figures_de", "figures_fr", "figures_it", "fedlex_de"],
          rows.map((r) => [r[1], r[0], r[2], r[3], r[4], r[5], r[6], r[7], r[8], fedlexUrl(r[9], "de", r[2])])
        );
      } else {
        const refLang = data.lang || "de";
        triggerCsv(
          `federal_${id}_body.csv`,
          ["sr", "actid", "eid", "class", "span", "target", "target_sr", "fedlex_link"],
          rows.map((r) => [r[1], r[0], r[2], r[3], r[4], r[5], r[7], fedlexUrl(r[8], refLang, r[2])])
        );
      }
    });

    drawTable();
  }

  renderTabs();
  selectList(activeId, false);
  return { selectList };
}

// ---------------------------------------------------------------------------
// "By act" table (per-class published counts, never summed across classes)
// ---------------------------------------------------------------------------
function setupByActSection(root, acts, t, lang) {
  const sortSel = root.querySelector("#fed-act-sort");
  const qEl = root.querySelector("#fed-act-q");
  const toggleBtn = root.querySelector("#fed-act-toggle");
  const mount = root.querySelector("#fed-act-table");
  if (!sortSel || !qEl || !toggleBtn || !mount) return;

  const titleLang = lang === "fr" || lang === "it" ? lang : "de";
  let sortCol = "missing";
  let q = "";
  let showAll = false;

  function draw() {
    const qf = foldText(q);
    let rows = acts.filter((a) => {
      if (!qf) return true;
      const hay = foldText(
        `${a.sr} ${a.shorts.de} ${a.shorts.fr} ${a.shorts.it} ${a.titles.de} ${a.titles.fr} ${a.titles.it}`
      );
      return hay.includes(qf);
    });

    rows = rows.slice().sort((a, b) => {
      if (sortCol === "sr") return compareSr(a.sr, b.sr);
      const diff = (b[sortCol] || 0) - (a[sortCol] || 0);
      if (diff !== 0) return diff;
      return (b.missing || 0) - (a.missing || 0) || (b.dup_eid || 0) - (a.dup_eid || 0) || compareSr(a.sr, b.sr);
    });

    const visible = showAll || qf ? rows : rows.slice(0, 20);
    toggleBtn.hidden = !!qf || rows.length <= 20;
    toggleBtn.textContent = showAll ? t("byact_show_top") : t("byact_show_all", { n: fmtNum(rows.length, lang) });

    const cell = (n, cls) =>
      n > 0 ? `<strong class="${cls || ""}">${escHtml(fmtNum(n, lang))}</strong>` : `<span class="faint">–</span>`;

    const tbody = visible
      .map((a) => {
        const short = a.shorts[titleLang] || a.shorts.de || a.shorts.fr || "";
        const title = a.titles[titleLang] || a.titles.de || "";
        return `<tr>
          <td>
            <a class="mono" style="font-weight:600" href="#/act/${encodeURIComponent(a.actid)}">SR ${escHtml(a.sr)}</a>
            ${short ? ` <strong>(${escHtml(short)})</strong>` : ""}
            <div class="faint fed-subline">${escHtml(title.slice(0, 95))}${title.length > 95 ? "…" : ""}</div>
          </td>
          <td class="num">${cell(a.missing, "fed-num-accent")}</td>
          <td class="num">${cell(a.repealed_live, "fed-num-stub")}</td>
          <td class="num">${cell(a.article_gap)}</td>
          <td class="num">${cell(a.paragraph_gap)}</td>
          <td class="num">${cell(a.label_order)}</td>
          <td class="num">${cell(a.dup_label)}</td>
          <td class="num">${cell(a.dup_eid)}</td>
          <td class="num">${cell(a.impossible_date, "fed-num-accent")}</td>
        </tr>`;
      })
      .join("");

    mount.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>${escHtml(t("byact_col_act"))}</th>
              <th class="num">${escHtml(t("byact_col_missing"))}</th>
              <th class="num">${escHtml(t("byact_col_repealed"))}</th>
              <th class="num">${escHtml(t("byact_col_art_gap"))}</th>
              <th class="num">${escHtml(t("byact_col_para_gap"))}</th>
              <th class="num">${escHtml(t("byact_col_lbl_ord"))}</th>
              <th class="num">${escHtml(t("byact_col_dup_lbl"))}</th>
              <th class="num">${escHtml(t("byact_col_dup_eid"))}</th>
              <th class="num">${escHtml(t("byact_col_date"))}</th>
            </tr>
          </thead>
          <tbody>${tbody || `<tr><td colspan="9" class="muted">${escHtml(t("no_rows"))}</td></tr>`}</tbody>
        </table>
      </div>`;
  }

  sortSel.addEventListener("change", () => { sortCol = sortSel.value; draw(); });
  qEl.addEventListener("input", () => { q = qEl.value; draw(); });
  toggleBtn.addEventListener("click", () => { showAll = !showAll; draw(); });
  draw();
}

// ---------------------------------------------------------------------------
// Main exported renderer
// ---------------------------------------------------------------------------
export async function renderFederalView(root, ctx, params = {}) {
  const { lang } = ctx;
  const t = tr(lang);
  root.innerHTML = `<div class="container"><p class="muted">…</p></div>`;

  let d;
  try {
    d = await ctx.loadFederalOverview();
  } catch (err) {
    root.innerHTML = `<div class="container panel"><h1>${escHtml(t("title"))}</h1><p class="muted">${escHtml(err.message)}</p></div>`;
    return;
  }

  const c = d.corpus;
  const modelsStr = (c.council_models || []).join(", ");

  root.innerHTML = `
    <div class="container fed-page">
      <section class="hero fed-hero">
        <p class="eyebrow">${escHtml(t("eyebrow"))}</p>
        <h1>${escHtml(t("title"))}</h1>
        <p class="lead">${escHtml(
          t("lead", {
            checked: fmtNum(c.acts_checked, lang),
            corpus: fmtNum(c.acts_in_force, lang),
            dates_acts: fmtNum(c.acts_dates_checked, lang),
            snapshot: d.snapshot,
          })
        )}</p>
        <div class="fed-hub-bar no-print">
          <a class="btn btn-sm btn-primary" href="#/findings?view=reviewed">${escHtml(ctx.t("nav_review"))} →</a>
          <a class="btn btn-sm btn-primary" href="#/findings?view=candidates">${escHtml(t("hub_findings"))}</a>
          <a class="btn btn-sm" href="#/findings?view=numbering">${escHtml(t("hub_numbering"))}</a>
          <a class="btn btn-sm" href="#/findings?view=offices">${escHtml(t("hub_authorities"))}</a>
          <a class="btn btn-sm" href="#/explore?focus=structure">${escHtml(t("hub_browse"))}</a>
          <a class="btn btn-sm" href="#/method?view=downloads">${escHtml(t("hub_downloads"))}</a>
          <a class="btn btn-sm" href="./audit.html" id="fed-audit-link">${escHtml(t("hub_audit"))}</a>
          <button type="button" class="btn btn-sm" id="fed-print-btn">${escHtml(t("print_btn"))}</button>
        </div>
      </section>

      <div class="callout callout-warn fed-notice" role="note">
        <p style="margin:0">${escHtml(t("notice", { models: modelsStr }))}</p>
        <p class="muted" style="margin:0.4rem 0 0;font-size:0.86rem">
          ${escHtml(t("scope_note"))} <a href="#/explore?focus=map">${escHtml(t("scope_cantons"))} →</a>
        </p>
      </div>

      <section class="section-block panel" aria-labelledby="fed-vis-heading">
        <div class="panel-header">
          <div>
            <h2 id="fed-vis-heading" style="margin:0">${escHtml(t("visual_title"))}</h2>
            <p class="muted" style="margin:0.25rem 0 0;font-size:0.86rem">${escHtml(t("visual_sub"))}</p>
          </div>
          <button type="button" class="btn btn-sm no-print" id="fed-vis-toggle" aria-expanded="true">${escHtml(
            t("hide_visual")
          )}</button>
        </div>
        <div id="fed-vis-wrap" class="fed-vis-wrap">
          <div class="fed-svg-legend">
            <span><i class="fed-leg-swatch fed-leg-pub"></i>${escHtml(t("band_published"))}</span>
            <span><i class="fed-leg-swatch fed-leg-unv"></i>${escHtml(t("band_unverified"))}</span>
            <span><i class="fed-leg-swatch fed-leg-cnt"></i>${escHtml(t("band_counts"))}</span>
            <span><i class="fed-leg-swatch fed-leg-heur"></i>${escHtml(t("legend_heuristic"))}</span>
          </div>
          ${renderBandsSvg(d.bands, t, lang)}
        </div>
      </section>

      <section class="section-block panel" aria-labelledby="fed-table-heading">
        <h2 id="fed-table-heading" style="margin-top:0">${escHtml(t("table_title"))}</h2>
        <p class="muted" style="margin-top:-0.25rem;font-size:0.88rem">${escHtml(t("table_sub"))}</p>
        ${renderMasterTable(d.bands, c.precision_threshold, t, lang)}
        <p class="muted" style="font-size:0.83rem;margin:0.85rem 0 0">${escHtml(
          t("zero_note", {
            links0: fmtNum(c.links_not_in_index, lang),
            links3: fmtNum(c.links_in_corpus, lang),
            links3_acts: fmtNum(c.links_in_corpus_acts, lang),
            zcnt: fmtNum((c.fedcons_zero_classes || []).length, lang),
            zlist: (c.fedcons_zero_classes || []).join(", "),
            other_fc: fmtNum(c.fedcons_other_ctx_in_body_classes, lang),
            other_fc_acts: fmtNum(c.fedcons_other_ctx_in_body_classes_acts, lang),
          })
        )}</p>
      </section>

      <section class="section-block panel" id="fed-inline-lists" aria-labelledby="fed-lists-heading">
        <h2 id="fed-lists-heading" style="margin-top:0">${escHtml(t("lists_title"))}</h2>
        <p class="muted" style="margin-top:-0.25rem;font-size:0.88rem">${escHtml(t("lists_sub"))}</p>
        <div class="tab-bar fed-list-tabs" role="tablist" id="fed-list-tabs"></div>
        <div id="fed-list-body"></div>
      </section>

      <section class="section-block panel" aria-labelledby="fed-ex-heading">
        <h2 id="fed-ex-heading" style="margin-top:0">${escHtml(t("examples_title"))}</h2>
        <p class="muted" style="margin-top:-0.25rem;font-size:0.88rem">${escHtml(
          t("examples_sub", { snapshot: d.snapshot })
        )}</p>
        ${renderExamples(d.examples || [], t, lang)}
      </section>

      <section class="section-block panel" aria-labelledby="fed-byact-heading">
        <h2 id="fed-byact-heading" style="margin-top:0">${escHtml(t("byact_title"))}</h2>
        <p class="muted" style="margin-top:-0.25rem;font-size:0.88rem">${escHtml(
          t("byact_sub", { acts: fmtNum(c.acts_with_any_published, lang) })
        )}</p>
        <div class="filters-bar no-print">
          <div class="filter-field">
            <label for="fed-act-sort">${escHtml(t("byact_sort"))}</label>
            <select id="fed-act-sort">
              <option value="missing">${escHtml(t("byact_col_missing"))}</option>
              <option value="repealed_live">${escHtml(t("byact_col_repealed"))}</option>
              <option value="dup_eid">${escHtml(t("byact_col_dup_eid"))}</option>
              <option value="paragraph_gap">${escHtml(t("byact_col_para_gap"))}</option>
              <option value="article_gap">${escHtml(t("byact_col_art_gap"))}</option>
              <option value="dup_label">${escHtml(t("byact_col_dup_lbl"))}</option>
              <option value="label_order">${escHtml(t("byact_col_lbl_ord"))}</option>
              <option value="impossible_date">${escHtml(t("byact_col_date"))}</option>
              <option value="sr">SR</option>
            </select>
          </div>
          <div class="filter-field" style="flex:1;min-width:13rem">
            <label for="fed-act-q">${escHtml(t("byact_col_act"))}</label>
            <input type="search" id="fed-act-q" placeholder="${escHtml(t("byact_search_ph"))}">
          </div>
          <button type="button" class="btn btn-sm" id="fed-act-toggle"></button>
        </div>
        <div id="fed-act-table"></div>

        <div class="fed-auth-callout">
          <div>
            <h3 style="margin:0">${escHtml(t("byact_auth_title"))}</h3>
            <p class="muted" style="margin:0.25rem 0 0;font-size:0.88rem">${escHtml(t("byact_auth_body"))}</p>
          </div>
          <div class="fed-auth-btns">
            <a class="btn btn-primary btn-sm" href="#/findings?view=offices">${escHtml(t("byact_auth_btn"))}</a>
            <a class="btn btn-sm" href="#/authority/federal-chancellery-publication">${escHtml(
              t("byact_chanc_btn")
            )}</a>
          </div>
        </div>
      </section>
    </div>`;

  // Wire print button
  const printBtn = root.querySelector("#fed-print-btn");
  if (printBtn) printBtn.addEventListener("click", () => window.print());

  // Wire show/hide visual toggle
  const visBtn = root.querySelector("#fed-vis-toggle");
  const visWrap = root.querySelector("#fed-vis-wrap");
  if (visBtn && visWrap) {
    visBtn.addEventListener("click", () => {
      const hidden = !visWrap.hidden;
      visWrap.hidden = hidden;
      visBtn.setAttribute("aria-expanded", String(!hidden));
      visBtn.textContent = hidden ? t("show_visual") : t("hide_visual");
    });
  }

  // Wire lazy-loaded lists & in-page "List below ↓" jump buttons
  const listCtrl = setupInlineLists(root, d, ctx, t, lang, params.list || "");
  root.querySelectorAll(".fed-jump-list").forEach((btn) => {
    btn.addEventListener("click", () => listCtrl.selectList(btn.dataset.list, true));
  });

  // Wire "By act" table
  setupByActSection(root, d.acts_published || [], t, lang);
}
