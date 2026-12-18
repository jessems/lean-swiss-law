// "From source to finding": how the data is ingested and processed, with the numbers of each stage.
// Every number comes from data/pipeline.json (tools/build_site_pipeline.py, from the committed results).
import { escHtml } from "./state.js";
import { fmtNum, fmtBytes, cantonName } from "./i18n.js";

const L = { en: 0, de: 1, fr: 2, it: 3 };

// [en, de, fr, it]; {name} is replaced by a formatted number in bold.
const T = {
  title: ["From source to finding", "Von der Quelle zum Befund", "De la source au constat", "Dalla fonte al riscontro"],
  intro: [
    "How the texts are collected, what is done to them and how many items pass each step. The federal and cantonal layers run separately and never share a total.",
    "Wie die Texte gesammelt und verarbeitet werden und wie viele Einheiten jeden Schritt durchlaufen. Bund und Kantone laufen getrennt und teilen nie eine Summe.",
    "Comment les textes sont collectés et traités, et combien d’éléments passent chaque étape. Les couches fédérale et cantonale sont séparées et ne partagent jamais de total.",
    "Come i testi vengono raccolti e trattati e quanti elementi superano ogni fase. Il livello federale e quello cantonale sono separati e non condividono mai un totale.",
  ],
  federal: ["Federal law", "Bundesrecht", "Droit fédéral", "Diritto federale"],
  cantonal: ["Cantonal law (26 cantons)", "Kantonales Recht (26 Kantone)", "Droit cantonal (26 cantons)", "Diritto cantonale (26 Cantoni)"],
  snapshot: ["Snapshot {d}", "Stand {d}", "État au {d}", "Stato al {d}"],
  // federal steps
  f1: ["Ingest", "Erfassen", "Collecte", "Raccolta"],
  f1n: ["acts in force", "Erlasse in Kraft", "actes en vigueur", "atti in vigore"],
  f1a: [
    "A SPARQL query to Fedlex lists every federal act in force in SR 1–9 (treaties, SR 0, are excluded).",
    "Eine SPARQL-Abfrage bei Fedlex listet alle geltenden Bundeserlasse der SR 1–9 (Staatsverträge, SR 0, ausgenommen).",
    "Une requête SPARQL à Fedlex liste tous les actes fédéraux en vigueur du RS 1–9 (traités, RS 0, exclus).",
    "Una query SPARQL a Fedlex elenca tutti gli atti federali in vigore della RS 1–9 (trattati, RS 0, esclusi).",
  ],
  f1b: [
    "{xml} Akoma Ntoso XML files downloaded: {planned} acts × German, French, Italian. {noxml} act has no XML in all three languages.",
    "{xml} Akoma-Ntoso-XML-Dateien heruntergeladen: {planned} Erlasse × Deutsch, Französisch, Italienisch. {noxml} Erlass hat kein XML in allen drei Sprachen.",
    "{xml} fichiers XML Akoma Ntoso téléchargés : {planned} actes × allemand, français, italien. {noxml} acte n’a pas de XML dans les trois langues.",
    "{xml} file XML Akoma Ntoso scaricati: {planned} atti × tedesco, francese, italiano. {noxml} atto non ha XML in tutte e tre le lingue.",
  ],
  f1c: [
    "HTTP GET only, at most 2 requests per second, every file cached.",
    "Nur HTTP-GET, höchstens 2 Anfragen pro Sekunde, jede Datei zwischengespeichert.",
    "HTTP GET uniquement, au plus 2 requêtes par seconde, chaque fichier mis en cache.",
    "Solo HTTP GET, al massimo 2 richieste al secondo, ogni file in cache.",
  ],
  f2: ["Parse", "Zerlegen", "Analyse", "Analisi"],
  f2n: ["provisions (nodes)", "Bestimmungen (Knoten)", "dispositions (nœuds)", "disposizioni (nodi)"],
  f2a: [
    "Each XML file becomes a tree of articles, paragraphs and letters, with each node's identifier (eId) and whether it is in force or a repealed stub.",
    "Jede XML-Datei wird zu einem Baum aus Artikeln, Absätzen und Buchstaben, mit der Kennung (eId) jedes Knotens und ob er gilt oder ein aufgehobener Platzhalter ist.",
    "Chaque fichier XML devient un arbre d’articles, d’alinéas et de lettres, avec l’identifiant (eId) de chaque nœud et son état : en vigueur ou abrogé.",
    "Ogni file XML diventa un albero di articoli, capoversi e lettere, con l’identificatore (eId) di ogni nodo e il suo stato: in vigore o abrogato.",
  ],
  f2b: [
    "German {de} · French {fr} · Italian {it}. {empty} acts have an empty German body and are left out: {parsed} acts go on.",
    "Deutsch {de} · Französisch {fr} · Italienisch {it}. {empty} Erlasse haben einen leeren deutschen Text und fallen weg: {parsed} Erlasse gehen weiter.",
    "Allemand {de} · français {fr} · italien {it}. {empty} actes ont un corps allemand vide et sont écartés : {parsed} actes continuent.",
    "Tedesco {de} · francese {fr} · italiano {it}. {empty} atti hanno un testo tedesco vuoto e sono esclusi: proseguono {parsed} atti.",
  ],
  f3: ["Generate", "Erzeugen", "Génération", "Generazione"],
  f3n: ["SR index entries", "Einträge im SR-Register", "entrées de l’index RS", "voci dell’indice RS"],
  f3a: [
    "Python writes every act as Lean data, one module per act and language, plus the index of SR numbers used for the link check. The output is deterministic: the same input gives byte-identical files.",
    "Python schreibt jeden Erlass als Lean-Daten, ein Modul pro Erlass und Sprache, dazu das Register der SR-Nummern für die Verweisprüfung. Die Ausgabe ist deterministisch: gleiche Eingabe, byte-gleiche Dateien.",
    "Python écrit chaque acte en données Lean, un module par acte et par langue, plus l’index des numéros RS utilisé pour le contrôle des liens. La sortie est déterministe : même entrée, fichiers identiques à l’octet près.",
    "Python scrive ogni atto come dati Lean, un modulo per atto e lingua, più l’indice dei numeri RS usato per il controllo dei rinvii. L’output è deterministico: stesso input, file identici byte per byte.",
  ],
  f4: ["Prove", "Beweisen", "Preuve", "Dimostrazione"],
  f4n: ["theorems checked by the Lean kernel", "vom Lean-Kernel geprüfte Theoreme", "théorèmes vérifiés par le noyau Lean", "teoremi verificati dal kernel Lean"],
  f4a: [
    "Each theorem states the exact result for one act and the kernel recomputes it (decide +kernel): structure across languages {structure}, footnote links {links}, numbering {numbering}, calendar dates {dates}. One wrong item and the build fails.",
    "Jedes Theorem nennt das genaue Ergebnis für einen Erlass, der Kernel rechnet es nach (decide +kernel): Struktur über die Sprachen {structure}, Fussnotenverweise {links}, Nummerierung {numbering}, Kalenderdaten {dates}. Ein falscher Eintrag, und der Build scheitert.",
    "Chaque théorème énonce le résultat exact pour un acte et le noyau le recalcule (decide +kernel) : structure entre les langues {structure}, liens en note {links}, numérotation {numbering}, dates {dates}. Un seul élément faux et la compilation échoue.",
    "Ogni teorema enuncia il risultato esatto per un atto e il kernel lo ricalcola (decide +kernel): struttura tra le lingue {structure}, rinvii in nota {links}, numerazione {numbering}, date {dates}. Un solo elemento errato e la compilazione fallisce.",
  ],
  f5: ["Results", "Ergebnisse", "Résultats", "Risultati"],
  f5n: ["acts with a headline finding", "Erlasse mit Hauptbefund", "actes avec un constat principal", "atti con un riscontro principale"],
  f5a: [
    "Structure, counted per language pair: {missing} times a provision of one language is absent in another, {rl} times it is repealed in one but in force in another. {kept} of these are kept apart (annexes, transitional and amending provisions, generated identifiers, conflicting duplicates); the rest, {pairs} language-pair rows on {prov} provisions, are the headline.",
    "Struktur, gezählt pro Sprachpaar: {missing}-mal fehlt eine Bestimmung einer Sprache in einer anderen, {rl}-mal ist sie in einer aufgehoben, in einer anderen in Kraft. {kept} davon werden getrennt geführt (Anhänge, Übergangs- und Änderungsbestimmungen, erzeugte Kennungen, widersprüchliche Duplikate); der Rest, {pairs} Zeilen pro Sprachpaar zu {prov} Bestimmungen, ist der Hauptbefund.",
    "Structure, comptée par paire de langues : {missing} fois une disposition d’une langue manque dans une autre, {rl} fois elle est abrogée dans l’une mais en vigueur dans l’autre. {kept} sont tenues à part (annexes, dispositions transitoires et modificatrices, identifiants générés, doublons contradictoires) ; le reste, {pairs} lignes par paire de langues sur {prov} dispositions, forme le constat principal.",
    "Struttura, contata per coppia di lingue: {missing} volte una disposizione di una lingua manca in un’altra, {rl} volte è abrogata in una ma in vigore in un’altra. {kept} sono tenute a parte (allegati, disposizioni transitorie e di modifica, identificatori generati, duplicati in conflitto); il resto, {pairs} righe per coppia di lingue su {prov} disposizioni, è il riscontro principale.",
  ],
  f5b: [
    "Numbering: {articles} articles and {lists} lists checked, {nf} gaps, repeats or wrong orders. Links: {links} footnote links to SR acts, {rep} of them to a repealed act. Dates: {dates} dates read, {imp} impossible (“31 September 2008”, in all three languages).",
    "Nummerierung: {articles} Artikel und {lists} Aufzählungen geprüft, {nf} Lücken, Wiederholungen oder falsche Reihenfolgen. Verweise: {links} Fussnotenverweise auf SR-Erlasse, {rep} davon auf einen aufgehobenen Erlass. Daten: {dates} Daten gelesen, {imp} unmöglich („31. September 2008“, in allen drei Sprachen).",
    "Numérotation : {articles} articles et {lists} énumérations contrôlés, {nf} lacunes, répétitions ou ordres erronés. Liens : {links} liens en note vers des actes RS, dont {rep} vers un acte abrogé. Dates : {dates} dates lues, {imp} impossibles (« 31 septembre 2008 », dans les trois langues).",
    "Numerazione: {articles} articoli e {lists} elenchi controllati, {nf} lacune, ripetizioni o ordini errati. Rinvii: {links} rinvii in nota ad atti RS, {rep} dei quali a un atto abrogato. Date: {dates} date lette, {imp} impossibili («31 settembre 2008», in tutte e tre le lingue).",
  ],
  f5c: [
    "Not proved (Python only): figures compared in {fp} provisions, {fd} with a difference; plain-text references. These stay unverified candidates.",
    "Nicht bewiesen (nur Python): Zahlen in {fp} Bestimmungen verglichen, {fd} mit Unterschied; Verweise im Fliesstext. Sie bleiben ungeprüfte Kandidaten.",
    "Non prouvé (Python seulement) : chiffres comparés dans {fp} dispositions, {fd} avec une différence ; renvois dans le texte. Ils restent des candidats non vérifiés.",
    "Non dimostrato (solo Python): cifre confrontate in {fp} disposizioni, {fd} con una differenza; rinvii nel testo. Restano candidati non verificati.",
  ],
  // cantonal steps
  c1: ["Ingest", "Erfassen", "Collecte", "Raccolta"],
  c1n: ["language versions with structure", "Sprachfassungen mit Gliederung", "versions linguistiques structurées", "versioni linguistiche strutturate"],
  c1a: [
    "Rendering of the official portals by {repo} ({licence}, commit {commit}, {date}): {n} versions, cantons {list}.",
    "Wiedergabe der amtlichen Portale durch {repo} ({licence}, Commit {commit}, {date}): {n} Fassungen, Kantone {list}.",
    "Rendu des portails officiels par {repo} ({licence}, commit {commit}, {date}) : {n} versions, cantons {list}.",
    "Resa dei portali ufficiali da parte di {repo} ({licence}, commit {commit}, {date}): {n} versioni, Cantoni {list}.",
  ],
  c1b: [
    "Official portals read directly: LexWork API {lw} ({lwlist}), Ticino HTML {ti}, Geneva HTML {ge}, Neuchâtel HTML {ne}, Vaud Akoma Ntoso {vd}. GET only, robots.txt obeyed, at most 1 request per second (Geneva every 5 s), every page cached.",
    "Amtliche Portale direkt gelesen: LexWork-API {lw} ({lwlist}), Tessin HTML {ti}, Genf HTML {ge}, Neuenburg HTML {ne}, Waadt Akoma Ntoso {vd}. Nur GET, robots.txt befolgt, höchstens 1 Anfrage pro Sekunde (Genf alle 5 s), jede Seite zwischengespeichert.",
    "Portails officiels lus directement : API LexWork {lw} ({lwlist}), Tessin HTML {ti}, Genève HTML {ge}, Neuchâtel HTML {ne}, Vaud Akoma Ntoso {vd}. GET uniquement, robots.txt respecté, au plus 1 requête par seconde (Genève toutes les 5 s), chaque page en cache.",
    "Portali ufficiali letti direttamente: API LexWork {lw} ({lwlist}), Ticino HTML {ti}, Ginevra HTML {ge}, Neuchâtel HTML {ne}, Vaud Akoma Ntoso {vd}. Solo GET, robots.txt rispettato, al massimo 1 richiesta al secondo (Ginevra ogni 5 s), ogni pagina in cache.",
  ],
  c1c: [
    "Plain text without structure: {pdf} versions, of which {copy} PDF extracts in the rendering, {zh} Zurich PDFs downloaded ({zhbytes}), {opdf} other official PDFs and {opage} official pages of acts the rendering lacks.",
    "Reiner Text ohne Gliederung: {pdf} Fassungen, davon {copy} PDF-Auszüge in der Wiedergabe, {zh} Zürcher PDF heruntergeladen ({zhbytes}), {opdf} weitere amtliche PDF und {opage} amtliche Seiten von Erlassen, die der Wiedergabe fehlen.",
    "Texte brut sans structure : {pdf} versions, dont {copy} extraits de PDF dans le rendu, {zh} PDF zurichois téléchargés ({zhbytes}), {opdf} autres PDF officiels et {opage} pages officielles d’actes absents du rendu.",
    "Testo semplice senza struttura: {pdf} versioni, di cui {copy} estratti PDF nella resa, {zh} PDF zurighesi scaricati ({zhbytes}), {opdf} altri PDF ufficiali e {opage} pagine ufficiali di atti assenti dalla resa.",
  ],
  c1d: [
    "Structure read from the layout of PDFs (type size, bold, position: tools/pdf_layout.py): {zh} Zurich and {ju} Jura versions from the official PDFs, {sz} Schwyz versions from LexFind's copies of its PDFs (sz.ch itself is not crawled: its website asks AI crawlers not to); {sup} acts that {supc} cantons publish only as PDF, or that the portals of Bern and Graubünden (which do not answer this server) list in force while the rendering lacks them, from LexFind's copies of the official PDFs ({items} of them without article headings, by their numbered items); {portal} acts the rendering lacks or marks repealed while the portal lists them in force, from the portal's structured record or official page. Calibrated on {cal} acts that also have an official structured text: the same numbering findings for {eq}. The items reader was read blind by three AI models on {ij} sampled acts: the same top-level items for {ia} ({ilo}–{ihi} %); of {nj} acts it found nothing in, the council found nothing in {na}.",
    "Gliederung aus dem Layout von PDF gelesen (Schriftgrösse, Fettdruck, Position: tools/pdf_layout.py): {zh} Zürcher und {ju} jurassische Fassungen aus den amtlichen PDF, {sz} Schwyzer Fassungen aus den LexFind-Kopien seiner PDF (sz.ch selbst wird nicht abgerufen: seine Website bittet KI-Crawler darum); {sup} Erlasse, die {supc} Kantone nur als PDF veröffentlichen oder die die Portale von Bern und Graubünden (die diesem Server nicht antworten) als in Kraft führen, während sie der Wiedergabe fehlen, aus den LexFind-Kopien der amtlichen PDF ({items} davon ohne Artikelüberschriften, nach ihren nummerierten Ziffern); {portal} Erlasse, die in der Wiedergabe fehlen oder als aufgehoben gelten, während das Portal sie als in Kraft führt, aus dem strukturierten Datensatz oder der amtlichen Seite des Portals. Kalibriert an {cal} Erlassen, die auch amtlich gegliedert vorliegen: dieselben Nummerierungsbefunde bei {eq}. Der Ziffernleser wurde von drei KI-Modellen blind an {ij} Stichproben-Erlassen nachgelesen: dieselben obersten Ziffern bei {ia} ({ilo}–{ihi} %); von {nj} Erlassen, in denen er nichts fand, fand der Rat in {na} ebenfalls nichts.",
    "Structure lue dans la mise en page des PDF (corps, gras, position : tools/pdf_layout.py) : {zh} versions zurichoises et {ju} jurassiennes tirées des PDF officiels, {sz} versions schwytzoises tirées des copies LexFind de ses PDF (sz.ch n’est pas exploré : son site le demande aux robots d’IA) ; {sup} actes que {supc} cantons publient seulement en PDF, ou que les portails de Berne et des Grisons (qui ne répondent pas à ce serveur) indiquent en vigueur alors qu’ils manquent dans la reproduction, tirés des copies LexFind des PDF officiels (dont {items} sans intitulés d’articles, lus par leurs chiffres numérotés) ; {portal} actes absents de la reproduction ou marqués abrogés alors que le portail les indique en vigueur, tirés de la notice structurée ou de la page officielle du portail. Calibrée sur {cal} actes qui ont aussi un texte officiel structuré : mêmes constats de numérotation pour {eq}. Le lecteur de chiffres a été relu à l’aveugle par trois modèles d’IA sur {ij} actes tirés au sort : mêmes chiffres de premier niveau pour {ia} ({ilo}–{ihi} %) ; sur {nj} actes où il n’a rien trouvé, le conseil n’a rien trouvé non plus dans {na}.",
    "Struttura letta dall’impaginazione dei PDF (corpo, grassetto, posizione: tools/pdf_layout.py): {zh} versioni zurighesi e {ju} giurassiane dai PDF ufficiali, {sz} versioni svittesi dalle copie LexFind dei suoi PDF (sz.ch non viene esplorato: il suo sito lo chiede ai crawler IA); {sup} atti che {supc} cantoni pubblicano solo in PDF, o che i portali di Berna e dei Grigioni (che non rispondono a questo server) indicano in vigore mentre mancano nella riproduzione, dalle copie LexFind dei PDF ufficiali (di cui {items} senza intestazioni di articoli, letti dalle loro cifre numerate); {portal} atti assenti dalla riproduzione o segnati abrogati mentre il portale li indica in vigore, dalla scheda strutturata o dalla pagina ufficiale del portale. Calibrata su {cal} atti che hanno anche un testo ufficiale strutturato: stessi riscontri di numerazione per {eq}. Il lettore delle cifre è stato riletto alla cieca da tre modelli di IA su {ij} atti estratti a sorte: stesse cifre di primo livello per {ia} ({ilo}–{ihi} %); su {nj} atti in cui non ha trovato nulla, il consiglio non ha trovato nulla in {na}.",
  ],
  c2: ["Parse", "Zerlegen", "Analyse", "Analisi"],
  c2n: ["articles in numbered sequences", "Artikel in nummerierten Folgen", "articles en séquences numérotées", "articoli in sequenze numerate"],
  c2a: [
    "Each structured version becomes the sequence of its articles (or §), paragraphs and letters, and text segments tagged with their article: body, note, title, ingress, repeal clause.",
    "Jede gegliederte Fassung wird zur Folge ihrer Artikel (oder §), Absätze und Buchstaben und zu Textabschnitten mit ihrem Artikel: Haupttext, Fussnote, Titel, Ingress, Aufhebungsklausel.",
    "Chaque version structurée devient la séquence de ses articles (ou §), alinéas et lettres, et des segments de texte rattachés à leur article : corps, note, titre, préambule, clause d’abrogation.",
    "Ogni versione strutturata diventa la sequenza dei suoi articoli (o §), capoversi e lettere, e segmenti di testo legati al loro articolo: corpo, nota, titolo, ingresso, clausola abrogativa.",
  ],
  c2b: [
    "The {pdf} plain-text versions are cleaned of page headers, side headings and footnote calls; they go through the date check and both reference checks (federal acts, acts of the same canton), not the numbering check.",
    "Die {pdf} Fassungen in reinem Text werden von Kopfzeilen, Randtiteln und Fussnotenzeichen bereinigt; sie durchlaufen die Datumsprüfung und beide Verweisprüfungen (Bundeserlasse, Erlasse desselben Kantons), nicht die Nummerierungsprüfung.",
    "Les {pdf} versions en texte brut sont nettoyées des en-têtes, titres marginaux et appels de note ; elles passent le contrôle des dates et les deux contrôles des renvois (actes fédéraux, actes du même canton), pas celui de la numérotation.",
    "Le {pdf} versioni in testo semplice sono ripulite da intestazioni, titoli marginali e richiami di nota; passano il controllo delle date e i due controlli dei rinvii (atti federali, atti dello stesso cantone), non quello della numerazione.",
  ],
  c3: ["Official status", "Amtlicher Status", "Statut officiel", "Stato ufficiale"],
  c3n: ["cantons with an official status source", "Kantone mit amtlicher Statusquelle", "cantons avec une source officielle de statut", "Cantoni con una fonte ufficiale dello stato"],
  c3a: [
    "Which acts are in force, and since when others are repealed, comes from the canton, never from the rendering: {lw} LexWork portal indexes with repeal dates (Bern's and Graubünden's as last read: their portals no longer answer this server); Ticino's index of acts in force with {copies} archived copies ({first} to {last}) and {old} states of its earlier numbering, so {left} acts that left the collection are known, with a window instead of a date; the Geneva and Vaud pages (in force only; for the few acts they publish only as PDF, LexFind's flag); the official page of each Zurich and Jura act. Neuchâtel and Schwyz publish no index we can read: their status comes from LexFind, the joint index of the cantonal collections, which agrees with the official indexes on {lfa} of {lfn} acts where both are read.",
    "Welche Erlasse gelten und seit wann andere aufgehoben sind, kommt vom Kanton, nie aus der Wiedergabe: {lw} Register von LexWork-Portalen mit Aufhebungsdaten (Bern und Graubünden im zuletzt gelesenen Stand: ihre Portale antworten diesem Server nicht mehr); das Tessiner Verzeichnis der geltenden Erlasse mit {copies} archivierten Kopien ({first} bis {last}) und {old} Ständen der früheren Nummerierung, so dass {left} ausgeschiedene Erlasse bekannt sind, mit Zeitfenster statt Datum; die Seiten von Genf und Waadt (nur geltende; für die wenigen Erlasse, die sie nur als PDF veröffentlichen, die Angabe von LexFind); die amtliche Seite jedes Zürcher und jurassischen Erlasses. Neuenburg und Schwyz veröffentlichen kein für uns lesbares Verzeichnis: ihr Status stammt aus LexFind, dem gemeinsamen Verzeichnis der kantonalen Sammlungen, das bei {lfa} von {lfn} Erlassen, die in beiden gelesen werden, mit den amtlichen Verzeichnissen übereinstimmt.",
    "Quels actes sont en vigueur, et depuis quand d’autres sont abrogés, vient du canton, jamais du rendu : {lw} index de portails LexWork avec dates d’abrogation (ceux de Berne et des Grisons dans leur dernier état lu : leurs portails ne répondent plus à ce serveur) ; l’index tessinois des actes en vigueur avec {copies} copies archivées ({first} au {last}) et {old} états de l’ancienne numérotation, d’où {left} actes sortis du recueil, avec une fenêtre au lieu d’une date ; les pages de Genève et Vaud (en vigueur seulement ; pour les quelques actes publiés seulement en PDF, l’indication de LexFind) ; la page officielle de chaque acte zurichois et jurassien. Neuchâtel et Schwytz ne publient pas d’index que nous puissions lire : leur statut vient de LexFind, l’index commun des recueils cantonaux, qui concorde avec les index officiels pour {lfa} des {lfn} actes lus des deux côtés.",
    "Quali atti sono in vigore, e da quando altri sono abrogati, viene dal Cantone, mai dalla resa: {lw} indici di portali LexWork con date di abrogazione (quelli di Berna e dei Grigioni nell’ultimo stato letto: i loro portali non rispondono più a questo server); l’elenco ticinese degli atti in vigore con {copies} copie archiviate (dal {first} al {last}) e {old} stati della numerazione precedente, da cui {left} atti usciti dalla raccolta, con una finestra invece di una data; le pagine di Ginevra e Vaud (solo in vigore; per i pochi atti pubblicati solo in PDF, l’indicazione di LexFind); la pagina ufficiale di ogni atto zurighese e giurassiano. Neuchâtel e Svitto non pubblicano un indice leggibile per noi: il loro stato viene da LexFind, l’indice comune delle raccolte cantonali, che concorda con gli indici ufficiali per {lfa} dei {lfn} atti letti da entrambe le parti.",
  ],
  c3b: [
    "{rows} status records: {inforce} in force, {repealed} repealed. Of {compared} acts in both, the rendering's flag disagrees for {dis}.",
    "{rows} Statuseinträge: {inforce} in Kraft, {repealed} aufgehoben. Von {compared} Erlassen in beiden weicht die Markierung der Wiedergabe bei {dis} ab.",
    "{rows} enregistrements de statut : {inforce} en vigueur, {repealed} abrogés. Sur {compared} actes présents des deux côtés, le rendu diverge pour {dis}.",
    "{rows} registrazioni di stato: {inforce} in vigore, {repealed} abrogati. Su {compared} atti presenti in entrambi, la resa diverge per {dis}.",
  ],
  c3c: ["No status source: {none}.", "Ohne Statusquelle: {none}.", "Sans source de statut : {none}.", "Senza fonte di stato: {none}."],
  c4: ["Prove", "Beweisen", "Preuve", "Dimostrazione"],
  c4n: ["theorems checked by the Lean kernel", "vom Lean-Kernel geprüfte Theoreme", "théorèmes vérifiés par le noyau Lean", "teoremi verificati dal kernel Lean"],
  c4a: [
    "Numbering {num}, calendar dates {dates}, references to federal acts {fed}, references to acts of the same canton {can}, two languages of one act (Bern, Fribourg, Valais, Graubünden) {bil}.",
    "Nummerierung {num}, Kalenderdaten {dates}, Verweise auf Bundeserlasse {fed}, Verweise auf Erlasse desselben Kantons {can}, zwei Sprachen eines Erlasses (Bern, Freiburg, Wallis, Graubünden) {bil}.",
    "Numérotation {num}, dates {dates}, renvois aux actes fédéraux {fed}, renvois aux actes du même canton {can}, deux langues d’un même acte (Berne, Fribourg, Valais, Grisons) {bil}.",
    "Numerazione {num}, date {dates}, rinvii ad atti federali {fed}, rinvii ad atti dello stesso Cantone {can}, due lingue di uno stesso atto (Berna, Friburgo, Vallese, Grigioni) {bil}.",
  ],
  c5: ["Results", "Ergebnisse", "Résultats", "Risultati"],
  c5n: ["cantonal acts on the coverage page", "kantonale Erlasse auf der Abdeckungsseite", "actes cantonaux sur la page de couverture", "atti cantonali nella pagina di copertura"],
  c5a: [
    "Numbering: {articles} articles, {nf} gaps, repeats or wrong orders. Dates: {dates} dates read, {imp} impossible.",
    "Nummerierung: {articles} Artikel, {nf} Lücken, Wiederholungen oder falsche Reihenfolgen. Daten: {dates} Daten gelesen, {imp} unmöglich.",
    "Numérotation : {articles} articles, {nf} lacunes, répétitions ou ordres erronés. Dates : {dates} dates lues, {imp} impossibles.",
    "Numerazione: {articles} articoli, {nf} lacune, ripetizioni o ordini errati. Date: {dates} date lette, {imp} impossibili.",
  ],
  c5b: [
    "Federal references: {found} found, {resolved} identified, {ok} correct, {flagged} findings (cited act or article repealed or absent, act outside the federal corpus); {kept} kept apart (repeal clauses, preambles, citing act not in force). In plain text: {pfound} found, {pflagged} flagged.",
    "Bundesverweise: {found} gefunden, {resolved} zugeordnet, {ok} korrekt, {flagged} Befunde (zitierter Erlass oder Artikel aufgehoben oder nicht vorhanden, Erlass ausserhalb des Bundeskorpus); {kept} getrennt geführt (Aufhebungsklauseln, Ingresse, zitierender Erlass nicht in Kraft). Im reinen Text: {pfound} gefunden, {pflagged} markiert.",
    "Renvois fédéraux : {found} trouvés, {resolved} identifiés, {ok} corrects, {flagged} constats (acte ou article cité abrogé ou absent, acte hors du corpus fédéral) ; {kept} tenus à part (clauses d’abrogation, préambules, acte citant plus en vigueur). En texte brut : {pfound} trouvés, {pflagged} signalés.",
    "Rinvii federali: {found} trovati, {resolved} identificati, {ok} corretti, {flagged} riscontri (atto o articolo citato abrogato o assente, atto fuori dal corpus federale); {kept} tenuti a parte (clausole abrogative, ingressi, atto citante non in vigore). In testo semplice: {pfound} trovati, {pflagged} segnalati.",
  ],
  c5c: [
    "References to the same canton's acts: {found} found in {acts} versions, {resolved} identified, {ok} correct, {flagged} to an act repealed, not found or no longer listed.",
    "Verweise auf Erlasse desselben Kantons: {found} gefunden in {acts} Fassungen, {resolved} zugeordnet, {ok} korrekt, {flagged} auf einen aufgehobenen, nicht gefundenen oder nicht mehr verzeichneten Erlass.",
    "Renvois aux actes du même canton : {found} trouvés dans {acts} versions, {resolved} identifiés, {ok} corrects, {flagged} vers un acte abrogé, introuvable ou plus répertorié.",
    "Rinvii ad atti dello stesso Cantone: {found} trovati in {acts} versioni, {resolved} identificati, {ok} corretti, {flagged} a un atto abrogato, non trovato o non più elencato.",
  ],
  c5d: [
    "Two languages of one act: {acts} acts, {prov} provisions compared; {corr} differences confirmed by the second reader ({second}).",
    "Zwei Sprachen eines Erlasses: {acts} Erlasse, {prov} Bestimmungen verglichen; {corr} Unterschiede vom zweiten Leser ({second}) bestätigt.",
    "Deux langues d’un même acte : {acts} actes, {prov} dispositions comparées ; {corr} différences confirmées par le second lecteur ({second}).",
    "Due lingue di uno stesso atto: {acts} atti, {prov} disposizioni confrontate; {corr} differenze confermate dal secondo lettore ({second}).",
  ],
  c5e: [
    "Coverage: {pairs} cantonal acts, of which {read} read with structure, {pdf} as plain text, {cat} known from a catalogue only (the official site shows them no longer in force) and {file} not read (a title and a line, or a scan). Not run: numbering in {mnum} acts, dates and references in {mdates}; nothing to check: numbering in {nnum} acts (no article headings, no numbered items), dates in {ndates}.",
    "Abdeckung: {pairs} kantonale Erlasse, davon {read} mit Gliederung gelesen, {pdf} als reiner Text, {cat} nur aus einem Katalog bekannt (die amtliche Website führt sie nicht mehr als in Kraft) und {file} nicht gelesen (ein Titel und eine Zeile, oder ein Scan). Nicht gelaufen: Nummerierung bei {mnum} Erlassen, Daten und Verweise bei {mdates}; nichts zu prüfen: Nummerierung bei {nnum} Erlassen (keine Artikelüberschriften, keine nummerierten Ziffern), Daten bei {ndates}.",
    "Couverture : {pairs} actes cantonaux, dont {read} lus avec leur structure, {pdf} en texte brut, {cat} connus par un catalogue seulement (le site officiel ne les indique plus en vigueur) et {file} non lus (un titre et une ligne, ou un scan). Non exécutés : numérotation pour {mnum} actes, dates et renvois pour {mdates} ; rien à vérifier : numérotation pour {nnum} actes (ni intitulés d’articles ni chiffres numérotés), dates pour {ndates}.",
    "Copertura: {pairs} atti cantonali, di cui {read} letti con la struttura, {pdf} in testo semplice, {cat} noti solo da un catalogo (il sito ufficiale non li indica più in vigore) e {file} non letti (un titolo e una riga, o una scansione). Non eseguiti: numerazione per {mnum} atti, date e rinvii per {mdates}; niente da verificare: numerazione per {nnum} atti (né intestazioni di articoli né cifre numerate), date per {ndates}.",
  ],
  table: ["Sources and counts per canton", "Quellen und Zahlen pro Kanton", "Sources et chiffres par canton", "Fonti e cifre per Cantone"],
  colCanton: ["Canton", "Kanton", "Canton", "Cantone"],
  colText: ["Text from", "Text aus", "Texte de", "Testo da"],
  colStatus: ["Status from", "Status aus", "Statut de", "Stato da"],
  colListed: ["Listed in force", "Verzeichnet in Kraft", "Répertoriés en vigueur", "Elencati in vigore"],
  colRead: ["Read with structure", "Mit Gliederung gelesen", "Lus avec structure", "Letti con struttura"],
  colVersions: ["Language versions", "Sprachfassungen", "Versions linguistiques", "Versioni linguistiche"],
  colPdf: ["Plain text", "Reiner Text", "Texte brut", "Testo semplice"],
  colOther: ["Catalogue / not read", "Katalog / nicht gelesen", "Catalogue / non lus", "Catalogo / non letti"],
  tableNote: [
    "Listed in force: the official index, where the canton publishes one. Read with structure and plain text count acts; language versions count each language read with structure. Coverage page has the act-by-act list.",
    "Verzeichnet in Kraft: das amtliche Register, wo der Kanton eines veröffentlicht. Mit Gliederung gelesen und reiner Text zählen Erlasse; Sprachfassungen zählen jede mit Gliederung gelesene Sprache. Die Abdeckungsseite hat die Liste Erlass für Erlass.",
    "Répertoriés en vigueur : l’index officiel, si le canton en publie un. Lus avec structure et texte brut comptent des actes ; les versions linguistiques comptent chaque langue lue avec structure. La page de couverture donne la liste acte par acte.",
    "Elencati in vigore: l’indice ufficiale, se il Cantone ne pubblica uno. Letti con struttura e testo semplice contano atti; le versioni linguistiche contano ogni lingua letta con struttura. La pagina di copertura ha l’elenco atto per atto.",
  ],
  coverageLink: ["Coverage, act by act", "Abdeckung, Erlass für Erlass", "Couverture, acte par acte", "Copertura, atto per atto"],
};

const SRC = {
  arfa: ["rendering", "Wiedergabe", "rendu", "resa"],
  lexwork: ["LexWork API", "LexWork-API", "API LexWork", "API LexWork"],
  "ti-html": ["official HTML", "amtliches HTML", "HTML officiel", "HTML ufficiale"],
  "ge-html": ["official HTML", "amtliches HTML", "HTML officiel", "HTML ufficiale"],
  "ne-html": ["official HTML", "amtliches HTML", "HTML officiel", "HTML ufficiale"],
  "vd-akn": ["official Akoma Ntoso", "amtliches Akoma Ntoso", "Akoma Ntoso officiel", "Akoma Ntoso ufficiale"],
  pdf: ["PDF text", "PDF-Text", "texte PDF", "testo PDF"],
  blocked: ["not crawled (copy)", "nicht abgerufen (Kopie)", "non exploré (copie)", "non esplorato (copia)"],
};
const STATUS = {
  lexwork: ["LexWork index", "LexWork-Register", "index LexWork", "indice LexWork"],
  "ti-index": ["official index + archive", "amtl. Verzeichnis + Archiv", "index officiel + archives", "elenco ufficiale + archivio"],
  page: ["official pages (in force)", "amtliche Seiten (in Kraft)", "pages officielles (en vigueur)", "pagine ufficiali (in vigore)"],
  "": ["–", "–", "–", "–"],
};

export function renderPipeline(mount, d, lang) {
  const i = L[lang] ?? 0;
  const n = (x) => fmtNum(x, lang);
  const s = (key, vars = {}) =>
    escHtml(T[key][i]).replace(/\{(\w+)\}/g, (m, k) => (k in vars ? `<strong>${escHtml(vars[k])}</strong>` : m));
  const f = d.federal;
  const c = d.cantonal;
  const ing = c.ingest;
  const chk = c.checks;
  const fedTheorems = Object.values(f.theorems).reduce((a, b) => a + b, 0);
  const canTheorems =
    chk.numbering.theorems + chk.dates.theorems + chk.fedrefs.theorems + chk.canrefs.theorems + chk.bilingual.theorems;
  const pdfBy = ing.pdf_by_source;
  const step = (num, title, big, unit, lines) => `<li class="pl-step">
      <div class="pl-badge" aria-hidden="true">${num}</div>
      <div class="pl-body">
        <h4>${s(title)}</h4>
        <p class="pl-big"><span>${escHtml(n(big))}</span> ${s(unit)}</p>
        ${lines.map((l) => `<p>${l}</p>`).join("")}
      </div>
    </li>`;

  const federal = [
    step(1, "f1", f.in_force, "f1n", [
      s("f1a"),
      s("f1b", { xml: n(f.xml_files), planned: n(f.planned), noxml: n(f.no_xml) }),
      s("f1c"),
    ]),
    step(2, "f2", f.nodes_total, "f2n", [
      s("f2a"),
      s("f2b", { de: n(f.nodes.de), fr: n(f.nodes.fr), it: n(f.nodes.it), empty: n(f.empty), parsed: n(f.parsed) }),
    ]),
    step(3, "f3", f.index_entries, "f3n", [s("f3a")]),
    step(4, "f4", fedTheorems, "f4n", [
      s("f4a", {
        structure: n(f.theorems.structure),
        links: n(f.theorems.links),
        numbering: n(f.theorems.numbering),
        dates: n(f.theorems.dates),
      }),
    ]),
    step(5, "f5", f.structure.headline_acts, "f5n", [
      s("f5a", {
        missing: n(f.structure.missing),
        rl: n(f.structure.repealed_live),
        kept: n(f.structure.kept_apart),
        pairs: n(f.structure.headline_pairs),
        prov: n(f.structure.headline_provisions),
      }),
      s("f5b", {
        articles: n(f.numbering.articles),
        lists: n(f.numbering.lists),
        nf: n(f.numbering.findings),
        links: n(f.links.total),
        rep: n(f.links.repealed),
        dates: n(f.dates.dates),
        imp: n(f.dates.impossible),
      }),
      s("f5c", { fp: n(f.tierb.figure_provisions), fd: n(f.tierb.figure_differences) }),
    ]),
  ].join("");

  const bySrc = ing.by_source;
  const lwList = ing.cantons_by_source.lexwork.join(", ");
  const cantonal = [
    step(1, "c1", ing.structured_versions, "c1n", [
      s("c1a", {
        repo: c.rendering.repo,
        licence: c.rendering.licence,
        commit: c.rendering.commit_short.slice(0, 7),
        date: c.rendering.commit_date,
        n: n(bySrc.arfa),
        list: ing.cantons_by_source.arfa.join(", "),
      }),
      s("c1b", {
        lw: n(bySrc.lexwork),
        lwlist: lwList,
        ti: n(bySrc["ti-html"]),
        ge: n(bySrc["ge-html"]),
        ne: n(bySrc["ne-html"]),
        vd: n(bySrc["vd-akn"]),
      }),
      s("c1c", {
        pdf: n(ing.pdf_versions),
        copy: n(pdfBy["pdf-copy"] || 0),
        zh: n(ing.zh_pdfs),
        zhbytes: fmtBytes(ing.zh_pdf_bytes),
        opdf: n((pdfBy["ju-pdf"] || 0) + (pdfBy["lexwork-pdf"] || 0) + (pdfBy["lexfind-pdf"] || 0)),
        opage: n((pdfBy.lexwork || 0) + (pdfBy["ne-html"] || 0)),
      }),
      s("c1d", {
        zh: n(ing.layout["ZH/de"] || 0),
        ju: n(ing.layout["JU/fr"] || 0),
        sz: n(ing.layout["SZ/de"] || 0),
        sup: n(ing.layout_supplement?.acts || 0),
        supc: n(ing.layout_supplement?.cantons || 0),
        items: n(ing.layout_supplement?.items || 0),
        portal: n(ing.layout_supplement?.portal || 0),
        cal: n(ing.layout_calibration.acts),
        eq: n(ing.layout_calibration.findings_equal),
        ij: n(ing.items_council.items.judged),
        ia: n(ing.items_council.items.agree),
        ilo: ing.items_council.items.wilson_low,
        ihi: ing.items_council.items.wilson_high,
        nj: n(ing.items_council.nothing.judged),
        na: n(ing.items_council.nothing.agree),
      }),
    ]),
    step(2, "c2", chk.numbering.articles, "c2n", [s("c2a"), s("c2b", { pdf: n(ing.pdf_versions) })]),
    step(3, "c3", c.status.cantons, "c3n", [
      s("c3a", {
        lw: n(c.status.lexwork.length),
        copies: n(c.status.ti.copies),
        first: c.status.ti.first_copy,
        last: c.status.ti.last_copy,
        old: n(c.status.ti.old_states),
        left: n(c.status.ti.left_the_collection),
        lfa: n(c.status.lexfind_agreement.agree),
        lfn: n(c.status.lexfind_agreement.acts),
      }),
      s("c3b", {
        rows: n(c.status.rows),
        inforce: n(c.status.in_force),
        repealed: n(c.status.repealed),
        compared: n(c.status.compared),
        dis: n(c.status.disagree),
      }),
      ...(c.status.none.length ? [s("c3c", { none: c.status.none.join(", ") })] : []),
    ]),
    step(4, "c4", canTheorems, "c4n", [
      s("c4a", {
        num: n(chk.numbering.theorems),
        dates: n(chk.dates.theorems),
        fed: n(chk.fedrefs.theorems),
        can: n(chk.canrefs.theorems),
        bil: n(chk.bilingual.theorems),
      }),
    ]),
    step(5, "c5", c.coverage.pairs, "c5n", [
      s("c5a", {
        articles: n(chk.numbering.articles),
        nf: n(chk.numbering.findings),
        dates: n(chk.dates.dates),
        imp: n(chk.dates.impossible),
      }),
      s("c5b", {
        found: n(chk.fedrefs.found),
        resolved: n(chk.fedrefs.resolved),
        ok: n(chk.fedrefs.ok),
        flagged: n(chk.fedrefs.flagged),
        kept: n(chk.fedrefs.kept_apart),
        pfound: n(chk.fedrefs.pdf.found),
        pflagged: n(chk.fedrefs.pdf.flagged),
      }),
      s("c5c", {
        found: n(chk.canrefs.found),
        acts: n(chk.canrefs.acts),
        resolved: n(chk.canrefs.resolved),
        ok: n(chk.canrefs.ok),
        flagged: n(chk.canrefs.flagged),
      }),
      s("c5d", {
        acts: n(chk.bilingual.acts),
        prov: n(chk.bilingual.provisions),
        corr: n(chk.bilingual.corroborated),
        second: c.second_reader.repo,
      }),
      s("c5e", {
        pairs: n(c.coverage.pairs),
        read: n(c.coverage.text.read || 0),
        pdf: n(c.coverage.text.pdfText || 0),
        cat: n(c.coverage.text.catalogue || 0),
        file: n((c.coverage.text.file || 0) + (c.coverage.text.absent || 0) + (c.coverage.text.noXML || 0)),
        mnum: n((c.coverage.missing || {}).numbering || 0),
        mdates: n((c.coverage.missing || {}).dates || 0),
        nnum: n((c.coverage.nothing || {}).numbering || 0),
        ndates: n((c.coverage.nothing || {}).dates || 0),
      }),
    ]),
  ].join("");

  const dash = "–";
  const cell = (x) => `<td class="num">${x == null ? dash : escHtml(n(x))}</td>`;
  const rows = c.per_canton
    .map(
      (r) => `<tr>
        <th scope="row"><strong>${escHtml(r.code)}</strong> ${escHtml(cantonName(r.code, lang))}</th>
        <td>${escHtml(r.text.map((x) => (SRC[x] || [x])[i] ?? x).join(", "))}${r.languages.length ? ` <span class="faint">${escHtml(r.languages.join("/").toUpperCase())}</span>` : ""}</td>
        <td>${escHtml((STATUS[r.status] || [r.status])[i] ?? r.status)}</td>
        ${cell(r.listed)}${cell(r.read)}${cell(r.versions)}${cell(r.pdf)}${cell(r.other)}
      </tr>`,
    )
    .join("");

  mount.innerHTML = `<section class="panel pl" id="method-pipeline">
      <h2>${s("title")}</h2>
      <p class="muted" style="margin-top:0">${s("intro")}</p>
      <div class="pl-lanes">
        <div class="pl-lane">
          <h3>${s("federal")} <span class="faint pl-date">${s("snapshot", { d: f.snapshot })}</span></h3>
          <ol class="pl-steps">${federal}</ol>
        </div>
        <div class="pl-lane">
          <h3>${s("cantonal")} <span class="faint pl-date">${s("snapshot", { d: c.snapshot })}</span></h3>
          <ol class="pl-steps">${cantonal}</ol>
        </div>
      </div>
      <details class="pl-details">
        <summary>${s("table")}</summary>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th scope="col">${s("colCanton")}</th><th scope="col">${s("colText")}</th><th scope="col">${s("colStatus")}</th>
              <th scope="col" class="num">${s("colListed")}</th><th scope="col" class="num">${s("colRead")}</th>
              <th scope="col" class="num">${s("colVersions")}</th><th scope="col" class="num">${s("colPdf")}</th>
              <th scope="col" class="num">${s("colOther")}</th></tr></thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
        <p class="faint" style="font-size:0.8rem">${s("tableNote")} <a href="#/explore">${s("coverageLink")} →</a></p>
      </details>
    </section>`;
}
