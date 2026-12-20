// Method & data · Roadmap: what this project checks, how the checks are tested, and what comes next,
// set against the other projects that check law in Lean. Sources: the survey "What do 'law in Lean'
// projects actually catch?" (jessems.com, 2026-12-13) and the READMEs of the repositories it cites,
// read on 2026-12-20. Every claim about another project is from its own README.
import { escHtml as h } from "./state.js";

const READ = "2026-12-20";
const POST = "https://jessems.com/posts/2026-12-13-what-do-law-in-lean-projects-test/";
const MAP = "https://lszoszk.github.io/lean-law-map/";
const gh = (repo, label) => `<a href="https://github.com/${repo}" target="_blank" rel="noopener noreferrer">${h(label || repo.split("/")[1])}</a>`;
const here = (path, label) => `<a href="https://github.com/jessems/lean-swiss-law/blob/main/${path}" target="_blank" rel="noopener noreferrer"><code>${h(label || path)}</code></a>`;

const L = {
  title: ["Roadmap", "Roadmap", "Feuille de route", "Tabella di marcia"],
  lead: [
    "What this project checks today, how the checks themselves are tested, and what comes next, set against the other projects that check law with Lean.",
    "Was dieses Projekt heute prüft, wie die Prüfungen selbst getestet werden und was als Nächstes kommt, im Vergleich mit den anderen Projekten, die Recht mit Lean prüfen.",
    "Ce que ce projet vérifie aujourd’hui, comment les vérifications elles-mêmes sont testées et ce qui suit, comparé aux autres projets qui vérifient le droit avec Lean.",
    "Cosa verifica oggi questo progetto, come sono testate le verifiche stesse e cosa viene dopo, a confronto con gli altri progetti che verificano il diritto con Lean.",
  ],
  source: [
    `Based on the survey <a href="${POST}" target="_blank" rel="noopener noreferrer">What do “law in Lean” projects actually catch?</a> (jessems.com, 13 Dec 2026), which sorts the checks of the projects on the <a href="${MAP}" target="_blank" rel="noopener noreferrer">Lean Law Map</a> into types, and on the READMEs of the repositories it cites, read on ${READ}. Two of them (the Welsh and one Chinese project) are no longer reachable on GitHub.`,
    `Grundlage ist die Übersicht <a href="${POST}" target="_blank" rel="noopener noreferrer">What do “law in Lean” projects actually catch?</a> (jessems.com, 13. Dez. 2026), welche die Prüfungen der Projekte auf der <a href="${MAP}" target="_blank" rel="noopener noreferrer">Lean Law Map</a> nach Typen ordnet, sowie die READMEs der dort zitierten Repositorien, gelesen am ${READ}. Zwei davon (das walisische und ein chinesisches Projekt) sind auf GitHub nicht mehr erreichbar.`,
    `Fondé sur l’état des lieux <a href="${POST}" target="_blank" rel="noopener noreferrer">What do “law in Lean” projects actually catch?</a> (jessems.com, 13 déc. 2026), qui classe par type les vérifications des projets de la <a href="${MAP}" target="_blank" rel="noopener noreferrer">Lean Law Map</a>, et sur les README des dépôts cités, lus le ${READ}. Deux d’entre eux (le projet gallois et un projet chinois) ne sont plus accessibles sur GitHub.`,
    `Basato sulla panoramica <a href="${POST}" target="_blank" rel="noopener noreferrer">What do “law in Lean” projects actually catch?</a> (jessems.com, 13 dic. 2026), che ordina per tipo le verifiche dei progetti della <a href="${MAP}" target="_blank" rel="noopener noreferrer">Lean Law Map</a>, e sui README dei repository citati, letti il ${READ}. Due di essi (il progetto gallese e uno cinese) non sono più raggiungibili su GitHub.`,
  ],
  key: [
    "Lean proves facts about the data it is given. It does not check the step from the official text to that data, or from the statute to a hand-written rule. The methods below test that step from outside.",
    "Lean beweist Aussagen über die Daten, die es erhält. Den Schritt vom amtlichen Text zu diesen Daten, oder vom Gesetz zu einer von Hand geschriebenen Regel, prüft es nicht. Die folgenden Methoden testen diesen Schritt von aussen.",
    "Lean prouve des faits sur les données qu’on lui fournit. Il ne vérifie pas le passage du texte officiel à ces données, ni de la loi à une règle écrite à la main. Les méthodes ci-dessous testent ce passage de l’extérieur.",
    "Lean dimostra fatti sui dati che riceve. Non verifica il passaggio dal testo ufficiale a quei dati, né dalla legge a una regola scritta a mano. I metodi seguenti testano questo passaggio dall’esterno.",
  ],
  h_methods: ["How the checks are tested", "Wie die Prüfungen getestet werden", "Comment les vérifications sont testées", "Come sono testate le verifiche"],
  h_types: ["Types of check", "Arten von Prüfungen", "Types de vérification", "Tipi di verifica"],
  h_next: ["Next steps", "Nächste Schritte", "Prochaines étapes", "Prossimi passi"],
  types_note: [
    "The types follow the survey’s table. “Elsewhere” names one project per type that proves such a finding in Lean.",
    "Die Typen folgen der Tabelle der Übersicht. «Anderswo» nennt pro Typ ein Projekt, das einen solchen Befund in Lean beweist.",
    "Les types suivent le tableau de l’état des lieux. « Ailleurs » cite par type un projet qui prouve un tel constat en Lean.",
    "I tipi seguono la tabella della panoramica. «Altrove» indica per tipo un progetto che dimostra un tale risultato in Lean.",
  ],
  c_method: ["Method", "Methode", "Méthode", "Metodo"],
  c_guards: ["What it catches", "Was sie aufdeckt", "Ce qu’elle détecte", "Cosa rileva"],
  c_else: ["Elsewhere", "Anderswo", "Ailleurs", "Altrove"],
  c_here: ["Here", "Hier", "Ici", "Qui"],
  c_type: ["Check", "Prüfung", "Vérification", "Verifica"],
  g_refs: ["References", "Verweise", "Renvois", "Rinvii"],
  g_text: ["Numbering and text", "Nummerierung und Text", "Numérotation et texte", "Numerazione e testo"],
  g_rules: ["Rules and reasoning", "Regeln und Argumentation", "Règles et raisonnement", "Regole e ragionamento"],
  done: ["Done", "Umgesetzt", "Fait", "Fatto"],
  partly: ["Partly", "Teilweise", "En partie", "In parte"],
  next: ["Next", "Als Nächstes", "Prochainement", "Prossimamente"],
  later: ["Later", "Später", "Plus tard", "Più avanti"],
  no: ["Not planned", "Nicht geplant", "Pas prévu", "Non previsto"],
};
const BADGE = { done: "badge-live", partly: "badge-heuristic", next: "badge-kernel", later: "badge-muted", no: "badge-muted" };

// [method, what it catches, elsewhere, status, here]
const METHODS = [
  [["Trust-base audit", "Prüfung der Vertrauensbasis", "Audit de la base de confiance", "Verifica della base di fiducia"],
   ["A proof that only holds because of <code>sorry</code>, an extra axiom or the compiler (<code>native_decide</code>).", "Einen Beweis, der nur dank <code>sorry</code>, eines zusätzlichen Axioms oder des Compilers (<code>native_decide</code>) gilt.", "Une preuve qui ne tient que grâce à <code>sorry</code>, à un axiome ajouté ou au compilateur (<code>native_decide</code>).", "Una dimostrazione che regge solo grazie a <code>sorry</code>, a un assioma aggiunto o al compilatore (<code>native_decide</code>)."],
   () => `${gh("CoyStan/lean-mexican-law")} (<code>#print axioms</code> gate), ${gh("modikalch42-oss/uk-lean-formalation")}`,
   "done", () => `CI rejects <code>sorry</code>, <code>native_decide</code> and own axioms: ${here("tools/check_lean_source.py")}`],
  [["Mutation tests and planted faults", "Mutationstests und eingebaute Fehler", "Tests de mutation et fautes plantées", "Test di mutazione e errori inseriti"],
   ["A checker that accepts everything: a deliberately wrong fact must make the build fail.", "Einen Prüfer, der alles akzeptiert: eine absichtlich falsche Aussage muss den Build scheitern lassen.", "Un vérificateur qui accepte tout : un fait délibérément faux doit faire échouer la compilation.", "Un verificatore che accetta tutto: un fatto volutamente falso deve far fallire la compilazione."],
   () => `${gh("Kuberwastaken/leanvidhan")} (2,955 of 2,974 broken edits rejected), ${gh("CoyStan/lean-mexican-law")} (8 injected failure modes)`,
   "done", () => `in every CI run: ${here("tools/mutation_test.sh")}, ${here("tools/mutate_cantons.py")}`],
  [["Proofs for all inputs", "Beweise für alle Eingaben", "Preuves pour toutes les entrées", "Dimostrazioni per tutti gli input"],
   ["A checker that computes the wrong thing correctly: its output is proved equal to a plain specification.", "Einen Prüfer, der korrekt das Falsche berechnet: seine Ausgabe wird als gleich einer einfachen Spezifikation bewiesen.", "Un vérificateur qui calcule correctement la mauvaise chose : sa sortie est prouvée égale à une spécification simple.", "Un verificatore che calcola correttamente la cosa sbagliata: il suo output è dimostrato uguale a una specifica semplice."],
   () => `${gh("madeyexz/taiwan-law-lean")} (<code>circular_no_order</code>), ${gh("mancap314/swiss-law-audit")} (tariff monotonicity)`,
   "done", () => `${here("ChLaw/Correct.lean")} (<code>cross_spec</code>), <code>jumps_spec</code>`],
  [["Precision sampling", "Präzision per Stichprobe", "Précision par échantillon", "Precisione per campione"],
   ["Classes full of false positives: a random sample is read and the share of real findings measured.", "Klassen voller Fehlalarme: eine Zufallsstichprobe wird gelesen und der Anteil echter Befunde gemessen.", "Des classes pleines de faux positifs : un échantillon aléatoire est lu et la part de vrais constats mesurée.", "Classi piene di falsi positivi: si legge un campione casuale e si misura la quota di risultati reali."],
   () => `${gh("dg996/dvns-law")} (16 of 22 in its weakest class), ${gh("mancap314/swiss-law-audit")} (176 of 192, Wilson interval)`,
   "partly", () => `fixed random samples judged blind by a three-model council, Wilson intervals; not yet read by lawyers`],
  [["Independent second source", "Unabhängige zweite Quelle", "Seconde source indépendante", "Seconda fonte indipendente"],
   ["Errors of one rendering or one parser, mistaken for errors in the law.", "Fehler einer Darstellung oder eines Parsers, die für Fehler im Recht gehalten werden.", "Des erreurs d’un rendu ou d’un analyseur prises pour des erreurs du droit.", "Errori di una resa o di un parser scambiati per errori del diritto."],
   () => `${gh("Kuberwastaken/leanvidhan")} (four witnesses vote on every doubtful word)`,
   "done", () => `second rendering, official portals and LexFind; the cantonal headline needs both renderings to agree`],
  [["Hand verdict for every published finding", "Handurteil für jeden veröffentlichten Befund", "Verdict manuel pour chaque constat publié", "Verdetto manuale per ogni risultato pubblicato"],
   ["Real but harmless differences, and parser mistakes the sample missed.", "Echte, aber harmlose Unterschiede und Parserfehler, welche die Stichprobe nicht erfasst hat.", "Des différences réelles mais sans effet, et des erreurs d’analyse que l’échantillon a manquées.", "Differenze reali ma innocue, ed errori del parser sfuggiti al campione."],
   () => `${gh("GustavFredrikson/lean-swedish-law")} (verdict for 921 of 924 faults), ${gh("IvanPayan/lean-spanish-law")} (820 read one by one)`,
   "done", () => `reviewed register and stale references: ${here("results/cantons/stale/verdicts.csv", "verdicts.csv")}`],
  [["Error log", "Fehlerprotokoll", "Journal des erreurs", "Registro degli errori"],
   ["Silent corrections: every finding that turned out wrong stays on record.", "Stille Korrekturen: jeder Befund, der sich als falsch erwies, bleibt dokumentiert.", "Les corrections silencieuses : chaque constat qui s’est révélé faux reste consigné.", "Le correzioni silenziose: ogni risultato rivelatosi sbagliato resta documentato."],
   () => `${gh("GustavFredrikson/lean-swedish-law")} (parser false positives in its AI-read verdicts)`,
   "done", () => here("CORRECTIONS.md")],
  [["Recall measurement", "Messung der Trefferquote", "Mesure du rappel", "Misura del richiamo"],
   ["What the checker misses: real faults in a hand-annotated sample that it never reports.", "Was der Prüfer übersieht: echte Fehler in einer von Hand annotierten Stichprobe, die er nie meldet.", "Ce que le vérificateur manque : de vraies fautes d’un échantillon annoté à la main qu’il ne signale pas.", "Ciò che il verificatore non vede: veri errori in un campione annotato a mano che non segnala."],
   () => `${gh("modikalch42-oss/uk-lean-formalation")} (states where recall is traded for precision)`,
   "next", () => `numbering reader calibrated on 332 acts; references not yet`],
  [["Review by lawyers", "Prüfung durch Juristinnen und Juristen", "Relecture par des juristes", "Revisione da parte di giuristi"],
   ["Findings that are textually right but legally beside the point.", "Befunde, die textlich stimmen, rechtlich aber an der Sache vorbeigehen.", "Des constats exacts dans le texte mais hors sujet juridiquement.", "Risultati corretti nel testo ma giuridicamente fuori tema."],
   () => `${gh("IvanPayan/lean-spanish-law")} (samples checked by the author, a jurist), ${gh("Kuberwastaken/leanvidhan")} (asks for one)`,
   "next", () => `none yet`],
  [["Differential testing against an official calculator", "Differenztests gegen einen amtlichen Rechner", "Tests différentiels contre un calculateur officiel", "Test differenziali contro un calcolatore ufficiale"],
   ["A hand-written rule that disagrees with the administration’s own results.", "Eine von Hand geschriebene Regel, die von den Ergebnissen der Verwaltung abweicht.", "Une règle écrite à la main qui contredit les résultats de l’administration.", "Una regola scritta a mano in disaccordo con i risultati dell’amministrazione."],
   () => `${gh("mancap314/swiss-law-audit")} (20 cases against the ESTV calculator), ${gh("benfavre/impots-lean")} (38,500 fuzzed cases against an independent Python model)`,
   "no", () => `this project models no executable rules`],
];

// [type, elsewhere repo, status, here]
const TYPES = [
  ["refs", [
    [["Cited provision does not exist", "Zitierte Bestimmung existiert nicht", "La disposition citée n’existe pas", "La disposizione citata non esiste"], "CoyStan/lean-mexican-law", "done", "cantonal → federal references; federal plain-text references only as candidates"],
    [["Cited law repealed", "Zitiertes Gesetz aufgehoben", "Loi citée abrogée", "Legge citata abrogata"], "GustavFredrikson/lean-swedish-law", "done", "footnote links; stale cantonal references (reviewed)"],
    [["Silent renumbering", "Stille Neunummerierung", "Renumérotation silencieuse", "Rinumerazione silenziosa"], "mammut001/lean-law-cn", "later", "needs article history from Fedlex"],
    [["Wrong date in citation", "Falsches Datum im Zitat", "Date erronée dans la citation", "Data errata nella citazione"], "IvanPayan/lean-spanish-law", "done", "12 cantonal acts; Findings › Wrong dates in citations"],
    [["Deemed reading misses", "Ersatzlesung greift ins Leere", "Lecture substituée sans objet", "Lettura sostitutiva a vuoto"], "JUCK-Kurohasu/law-jp-lean", "no", "rare drafting device in Swiss law"],
    [["Lost legal basis", "Verlorene Rechtsgrundlage", "Base légale perdue", "Base legale perduta"], "mateuszkardas/polish-law-lean", "next", "ordinances whose ingress cites a repealed article"],
    [["Delegation never used", "Nie genutzte Delegation", "Délégation jamais utilisée", "Delega mai usata"], "mateuszkardas/polish-law-lean", "later", ""],
  ]],
  ["text", [
    [["Duplicate number", "Doppelte Nummer", "Numéro en double", "Numero doppio"], "yu2001-s/lean-tw-law", "done", "numbering layer, every canton and federal"],
    [["Number gap", "Nummernlücke", "Lacune de numérotation", "Lacuna di numerazione"], "igberroteran/lean-venezuelan-law", "done", "numbering layer, every canton and federal"],
    [["Unbalanced brackets", "Unausgeglichene Klammern", "Parenthèses non fermées", "Parentesi non chiuse"], "modikalch42-oss/uk-lean-formalation", "next", ""],
    [["Impossible date", "Unmögliches Datum", "Date impossible", "Data impossibile"], "mancap314/swiss-law-audit", "done", "federal and cantonal text checks"],
    [["Language versions disagree", "Sprachfassungen weichen ab", "Les versions linguistiques divergent", "Le versioni linguistiche divergono"], "mancap314/swiss-law-audit", "done", "the core of this project"],
    [["Amendment replay", "Nachvollzug der Änderungen", "Rejeu des modifications", "Ripetizione delle modifiche"], "Kuberwastaken/leanvidhan", "later", "needs the Official Compilation (AS)"],
    [["Quotation check", "Zitatprüfung", "Vérification des citations", "Verifica delle citazioni"], "rafaym1/pakistan-constitution", "partly", "stale references: cited words found in the current official PDF"],
    [["Outdated name", "Veralteter Name", "Nom périmé", "Nome superato"], "lxsmnsyc/ph-law-lean", "next", "renamed federal offices in cantonal law"],
    [["Circular definition", "Zirkuläre Definition", "Définition circulaire", "Definizione circolare"], "madeyexz/taiwan-law-lean", "later", ""],
  ]],
  ["rules", [
    [["Overlapping or impossible rules, properties for all inputs, vote counts", "Überlappende oder unmögliche Regeln, Eigenschaften für alle Eingaben, Stimmenzählung", "Règles qui se chevauchent ou impossibles, propriétés pour toutes les entrées, décomptes de voix", "Regole sovrapposte o impossibili, proprietà per tutti gli input, conteggio dei voti"], "benfavre/impots-lean", "no", "executable Swiss rules exist in swiss-law-audit"],
    [["Deadline already passed", "Frist bereits abgelaufen", "Délai déjà échu", "Termine già scaduto"], "dg996/dvns-law", "later", "transition-clause references are already kept apart"],
    [["Contradiction, priority cycle, readings decide the outcome", "Widerspruch, Vorrangzyklus, Lesarten entscheiden", "Contradiction, cycle de priorité, lectures décisives", "Contraddizione, ciclo di priorità, letture decisive"], "AlejoReyna/LEANstitucion_Mexicana", "no", "needs legal reasoning, not text checks"],
  ]],
];

// [status, title, text]
const NEXT = [
  ["next", ["Lawyers read a sample", "Juristische Stichprobe", "Échantillon lu par des juristes", "Campione letto da giuristi"],
   ["Have a random sample of the reviewed register and of the 55 stale references read by lawyers, and publish the result next to the model council’s figures.", "Eine Zufallsstichprobe aus dem geprüften Register und den 55 veralteten Verweisen von Juristinnen und Juristen lesen lassen und das Ergebnis neben den Zahlen des Modellrats veröffentlichen.", "Faire lire par des juristes un échantillon aléatoire du registre examiné et des 55 renvois obsolètes, et publier le résultat à côté des chiffres du conseil de modèles.", "Far leggere a giuristi un campione casuale del registro esaminato e dei 55 rinvii obsoleti, e pubblicare il risultato accanto alle cifre del consiglio di modelli."]],
  ["next", ["Measure recall of the reference reader", "Trefferquote des Verweislesers messen", "Mesurer le rappel du lecteur de renvois", "Misurare il richiamo del lettore dei rinvii"],
   ["Annotate every reference by hand in a random set of cantonal acts and count what the reader misses or leaves unresolved.", "In einer Zufallsauswahl kantonaler Erlasse jeden Verweis von Hand annotieren und zählen, was der Leser übersieht oder offenlässt.", "Annoter à la main chaque renvoi d’un ensemble aléatoire d’actes cantonaux et compter ce que le lecteur manque ou laisse non résolu.", "Annotare a mano ogni rinvio in un insieme casuale di atti cantonali e contare ciò che il lettore non vede o lascia irrisolto."]],
  ["next", ["Let dates decide in the reference reader", "Daten im Verweisleser entscheiden lassen", "Laisser les dates trancher dans le lecteur de renvois", "Far decidere le date nel lettore dei rinvii"],
   ["The wrong-date check (done: 12 acts) showed 67 citations the reader resolved to the wrong act, 39 of them counted as correct references: a repealed predecessor read as the current act, or a cantonal act read as federal. A written date that matches no act of that name should pick the dated predecessor or leave the citation unresolved.", "Die Prüfung falscher Daten (erledigt: 12 Erlasse) zeigte 67 Zitate, die der Leser dem falschen Erlass zuordnete, 39 davon als korrekte Verweise gezählt: einen aufgehobenen Vorgänger als geltenden Erlass oder einen kantonalen als Bundeserlass. Ein Datum, das zu keinem Erlass dieses Namens passt, soll den datierten Vorgänger wählen oder das Zitat offenlassen.", "La vérification des dates erronées (faite : 12 actes) a montré 67 citations attribuées au mauvais acte, dont 39 comptées comme renvois corrects : un prédécesseur abrogé lu comme l’acte actuel, ou un acte cantonal lu comme fédéral. Une date qui ne correspond à aucun acte de ce nom doit désigner le prédécesseur daté ou laisser la citation non résolue.", "La verifica delle date errate (fatta: 12 atti) ha mostrato 67 citazioni attribuite all’atto sbagliato, 39 delle quali contate come rinvii corretti: un predecessore abrogato letto come atto attuale, o un atto cantonale letto come federale. Una data che non corrisponde ad alcun atto con quel nome deve indicare il predecessore datato o lasciare la citazione irrisolta."]],
  ["next", ["Lost legal basis", "Verlorene Rechtsgrundlage", "Base légale perdue", "Base legale perduta"],
   ["Federal ordinances in force whose ingress (“gestützt auf”) cites an article that has since been repealed.", "Bundesverordnungen in Kraft, deren Ingress («gestützt auf») einen inzwischen aufgehobenen Artikel nennt.", "Ordonnances fédérales en vigueur dont le préambule (« vu ») cite un article abrogé depuis.", "Ordinanze federali in vigore il cui ingresso («visto») cita un articolo nel frattempo abrogato."]],
  ["next", ["Outdated office names", "Veraltete Amtsbezeichnungen", "Noms d’offices périmés", "Nomi di uffici superati"],
   ["Cantonal acts that still name renamed federal offices.", "Kantonale Erlasse, die umbenannte Bundesämter noch unter dem alten Namen nennen.", "Actes cantonaux qui citent encore des offices fédéraux sous leur ancien nom.", "Atti cantonali che citano ancora uffici federali con il vecchio nome."]],
  ["next", ["Fix the VEP misreading; unbalanced brackets", "Lesefehler VEP beheben; unausgeglichene Klammern", "Corriger l’erreur VEP ; parenthèses non fermées", "Correggere l’errore VEP; parentesi non chiuse"],
   ["Teach the reader the history of federal short titles, and add a cheap bracket check to the text layer.", "Dem Leser die Geschichte der Kurztitel des Bundes beibringen und der Textebene eine einfache Klammerprüfung hinzufügen.", "Apprendre au lecteur l’historique des titres abrégés fédéraux et ajouter une vérification simple des parenthèses.", "Insegnare al lettore la storia dei titoli brevi federali e aggiungere una semplice verifica delle parentesi."]],
  ["later", ["Wider stale-reference list", "Breitere Liste veralteter Verweise", "Liste élargie des renvois obsolètes", "Elenco più ampio di rinvii obsoleti"],
   ["Federal acts cited by two cantons, and acts that exist only in the text-only layer.", "Bundeserlasse, auf die zwei Kantone verweisen, und Erlasse, die nur in der Textebene vorliegen.", "Actes fédéraux cités par deux cantons, et actes présents uniquement dans la couche texte.", "Atti federali citati da due Cantoni, e atti presenti solo nel livello testuale."]],
  ["later", ["History: renumbering and amendment replay", "Geschichte: Neunummerierung und Nachvollzug der Änderungen", "Historique : renumérotation et rejeu des modifications", "Storia: rinumerazione e ripetizione delle modifiche"],
   ["Use earlier consolidations and the Official Compilation to find references that now point to a different article, and to replay amendments.", "Frühere Fassungen und die Amtliche Sammlung nutzen, um Verweise zu finden, die heute auf einen anderen Artikel zeigen, und Änderungen nachzuvollziehen.", "Utiliser les versions antérieures et le Recueil officiel pour trouver les renvois qui visent aujourd’hui un autre article, et rejouer les modifications.", "Usare le versioni precedenti e la Raccolta ufficiale per trovare i rinvii che oggi puntano a un altro articolo, e ripetere le modifiche."]],
  ["no", ["Executable rules and legal reasoning", "Ausführbare Regeln und juristische Argumentation", "Règles exécutables et raisonnement juridique", "Regole eseguibili e ragionamento giuridico"],
   ["Out of scope: this project checks texts. For Swiss tax, benefits, inheritance and sentencing rules in Lean, see swiss-law-audit.", "Nicht vorgesehen: dieses Projekt prüft Texte. Für Schweizer Steuer-, Sozialleistungs-, Erb- und Strafzumessungsregeln in Lean siehe swiss-law-audit.", "Hors champ : ce projet vérifie des textes. Pour les règles suisses d’impôt, de prestations, de succession et de peine en Lean, voir swiss-law-audit.", "Fuori ambito: questo progetto verifica testi. Per le regole svizzere su imposte, prestazioni, successioni e pene in Lean, vedi swiss-law-audit."]],
];

export function renderRoadmap(root, { lang }) {
  const i = Math.max(0, ["en", "de", "fr", "it"].indexOf(lang));
  const s = (k) => L[k][i];
  const badge = (st) => `<span class="badge ${BADGE[st]}">${s(st)}</span>`;
  const g = { refs: s("g_refs"), text: s("g_text"), rules: s("g_rules") };
  root.innerHTML = `<div class="container review-intro roadmap">
    <p class="eyebrow">${s("title")} · ${READ}</p>
    <h1>${s("title")}</h1>
    <p>${s("lead")}</p>
    <p class="muted">${s("source")}</p>
    <h2>${s("h_methods")}</h2>
    <p>${s("key")}</p>
    <div class="table-wrap"><table class="data-table rm-table">
      <thead><tr><th scope="col">${s("c_method")}</th><th scope="col">${s("c_guards")}</th><th scope="col">${s("c_else")}</th><th scope="col">${s("c_here")}</th></tr></thead>
      <tbody>${METHODS.map(([name, guards, other, st, us]) => `<tr><th scope="row">${name[i]}</th><td>${guards[i]}</td><td>${other()}</td><td>${badge(st)}<div class="muted" lang="en">${us()}</div></td></tr>`).join("")}</tbody>
    </table></div>
    <h2>${s("h_types")}</h2>
    <p class="muted">${s("types_note")}</p>
    <div class="table-wrap"><table class="data-table rm-table">
      <thead><tr><th scope="col">${s("c_type")}</th><th scope="col">${s("c_else")}</th><th scope="col">${s("c_here")}</th></tr></thead>
      ${TYPES.map(([grp, rows]) => `<tbody><tr class="rm-group"><th colspan="3" scope="colgroup">${g[grp]}</th></tr>
        ${rows.map(([name, repo, st, note]) => `<tr><th scope="row">${name[i]}</th><td>${gh(repo)}</td><td>${badge(st)}${note ? `<div class="muted" lang="en">${h(note)}</div>` : ""}</td></tr>`).join("")}</tbody>`).join("")}
    </table></div>
    <h2>${s("h_next")}</h2>
    <ol class="rm-next">${NEXT.map(([st, title, text]) => `<li>${badge(st)} <strong>${title[i]}</strong><p>${text[i]}</p></li>`).join("")}</ol>
  </div>`;
}
