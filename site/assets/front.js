import { sources, pdf, storyId } from "./forestry.js";
import { escHtml as h } from "./state.js";
import { cantonName } from "./i18n.js";

const copy = {
  en: {
    topic:"Forest Ordinance", title:"One article.", accent:"A tenfold gap.",
    lead:"What’s the smallest loan a Swiss forestry project can get? Article 63 says **CHF 10,000** in German and Italian. In French, it says **CHF 1,000**.",
    read:"Check the evidence", share:"Share story",
    caption:"Official texts", hint:"Each excerpt opens its Fedlex PDF.", caveat:"The texts differ. Which amount do cantons actually use?",
    more:"More leads", all:"All 41 provisions", next:"What to ask", press:"Reporter’s notes",
    cards:[
      ["Media access","Can an agency withhold the 50% fee reduction?","The Italian consolidation retains an exception that disappeared from the 2023 amendment."],
      ["Vocational training","Two years of experience, or three?","The microtechnology ordinance sets different requirements for trainers. The split goes back to the original publication."],
      ["Investment funds","A CHF 20 million ceiling becomes a floor","The German and French versions say “at most”. The Italian says “at least”. All three appear in the 2013 amendment."]
    ],
    ask:"Ask a cantonal forestry office for its minimum loan amount and the guidance it follows. Has it ever declined a request between CHF 1,000 and CHF 9,999?",
    about:"This independent project compares Swiss legislation across languages. AI review flagged 41 provisions for legal review, including some cantonal constitutions. A textual difference alone cannot establish a legal error.",
    contact:"Federal Chancellery publication contact", data:"Download review CSV", copy:"Copy citation", link:"Copy link", save:"Save image", done:"Copied", close:"Close", native:"Share via device", tip:"Source links and the snapshot date are included in the citation.", open:"Open the full comparison", section:"Swiss law in three languages",
  },
  de: {
    topic:"Waldverordnung", title:"Ein Artikel.", accent:"Faktor zehn.",
    lead:"Wie hoch ist das kleinste Darlehen für ein Waldprojekt? Laut Artikel 63 sind es auf Deutsch und Italienisch **10 000 Franken**. Auf Französisch sind es **1000 Franken**.",
    read:"Belege prüfen", share:"Teilen",
    caption:"Amtliche Texte", hint:"Jeder Auszug öffnet das PDF auf Fedlex.", caveat:"Welchen Betrag wenden die Kantone tatsächlich an?",
    more:"Weitere Fälle", all:"Alle 41 Bestimmungen", next:"Frage für die Recherche", press:"Für die Medien",
    cards:[
      ["Medienzugang","Darf die Behörde die Gebührenermässigung von 50 % verweigern?","Die italienische Fassung enthält weiterhin eine Ausnahme, die in der Änderung von 2023 fehlt."],
      ["Berufsbildung","Zwei oder drei Jahre Berufserfahrung?","Für Berufsbildner in der Mikrotechnik weichen die Anforderungen schon in der ursprünglichen Publikation voneinander ab."],
      ["Anlagefonds","20 Millionen Franken als Ober- oder Untergrenze?","Auf Deutsch und Französisch steht «höchstens», auf Italienisch «mindestens». Bereits die Änderung von 2013 enthält diesen Unterschied."]
    ],
    ask:"Fragen Sie ein kantonales Forstamt nach dem Mindestbetrag und den Weisungen dazu. Wurden Gesuche zwischen 1000 und 9999 Franken abgelehnt?",
    about:"Dieses unabhängige Projekt vergleicht Schweizer Gesetzestexte. Die KI-Auswertung markierte 41 Bestimmungen zur juristischen Prüfung, auch aus Kantonsverfassungen. Ein Textunterschied allein belegt keinen Rechtsfehler.",
    contact:"Publikationskontakt der Bundeskanzlei", data:"CSV herunterladen", copy:"Zitat kopieren", link:"Link kopieren", save:"Bild speichern", done:"Kopiert", close:"Schliessen", native:"Über Gerät teilen", tip:"Das Zitat enthält Quellenlinks und Stichtag.", open:"Vollständiger Vergleich", section:"Schweizer Recht in drei Sprachen",
  },
  fr: {
    topic:"Ordonnance sur les forêts", title:"Un article.", accent:"Du simple au décuple.",
    lead:"Quel est le montant minimal d’un prêt forestier en Suisse ? L’article 63 indique **10 000 francs** en allemand et en italien. En français, il indique **1 000 francs**.",
    read:"Voir les sources", share:"Partager",
    caption:"Textes officiels", hint:"Chaque extrait ouvre le PDF sur Fedlex.", caveat:"Quel montant les cantons appliquent-ils en pratique ?",
    more:"Autres pistes", all:"Les 41 dispositions", next:"Question à poser", press:"Pour la presse",
    cards:[
      ["Accès des médias","Une autorité peut-elle refuser la réduction de 50 % ?","La version italienne consolidée conserve une exception absente de la modification de 2023."],
      ["Formation professionnelle","Deux ou trois ans d’expérience ?","En microtechnique, les exigences pour les formateurs diffèrent déjà dans la publication originale."],
      ["Fonds de placement","20 millions de francs, plafond ou plancher ?","Le français et l’allemand indiquent « au plus », l’italien « au moins ». La différence figure dans la modification de 2013."]
    ],
    ask:"Demandez à un service forestier cantonal le seuil appliqué et les directives suivies. A-t-il refusé des demandes entre 1 000 et 9 999 francs ?",
    about:"Ce projet indépendant compare les textes législatifs suisses. L’analyse par IA a relevé 41 dispositions à vérifier, dont certaines constitutions cantonales. Un écart de texte ne suffit pas à établir une erreur juridique.",
    contact:"Contact pour les publications de la Chancellerie fédérale", data:"Télécharger le CSV", copy:"Copier la citation", link:"Copier le lien", save:"Enregistrer l’image", done:"Copié", close:"Fermer", native:"Options de partage", tip:"La citation inclut les liens et la date de référence.", open:"Comparaison complète", section:"Le droit suisse en trois langues",
  },
  it: {
    topic:"Ordinanza sulle foreste", title:"Un articolo.", accent:"Dieci volte tanto.",
    lead:"Qual è il mutuo minimo per un progetto forestale svizzero? L’articolo 63 indica **10 000 franchi** in tedesco e italiano. In francese ne indica **1000**.",
    read:"Verifica le fonti", share:"Condividi",
    caption:"Testi ufficiali", hint:"Ogni estratto apre il PDF su Fedlex.", caveat:"Quale importo applicano i Cantoni nella pratica?",
    more:"Altri spunti", all:"Tutte le 41 disposizioni", next:"Domanda da porre", press:"Per la stampa",
    cards:[
      ["Accesso dei media","Si può negare la riduzione del 50%?","Il testo italiano consolidato conserva un’eccezione assente nella modifica del 2023."],
      ["Formazione professionale","Due o tre anni di esperienza?","Per i formatori in microtecnica i requisiti divergono già nella pubblicazione originale."],
      ["Fondi d’investimento","20 milioni di franchi, massimo o minimo?","In tedesco e francese si legge «al massimo», in italiano «almeno». La differenza risale alla modifica del 2013."]
    ],
    ask:"Chiedete a un ufficio forestale cantonale quale soglia e quali direttive applica. Sono state respinte domande tra 1000 e 9999 franchi?",
    about:"Questo progetto indipendente confronta i testi legislativi svizzeri. L’analisi IA ha individuato 41 disposizioni da verificare, incluse alcune costituzioni cantonali. Una differenza testuale da sola non dimostra un errore giuridico.",
    contact:"Contatto per le pubblicazioni della Cancelleria federale", data:"Scarica CSV", copy:"Copia citazione", link:"Copia link", save:"Salva immagine", done:"Copiato", close:"Chiudi", native:"Condividi tramite dispositivo", tip:"La citazione include le fonti e la data.", open:"Confronto completo", section:"Il diritto svizzero in tre lingue",
  },
};

// The masthead date is the date of the deployed commit, stamped by pages.yml (as ASSET_VERSION
// is); a local checkout shows today's date.
const EDITION = "dev";
const locales = {en:"en-GB", de:"de-CH", fr:"fr-CH", it:"it-CH"};
// The story's federal texts come from the 2026-12-10 Fedlex snapshot; the citation names that date.
const SNAPSHOT = "2026-12-10";
function edition(lang, iso = EDITION) {
  const d = iso === "dev" ? new Date() : new Date(iso + "T12:00:00Z");
  return {iso: d.toISOString().slice(0,10),
    text: new Intl.DateTimeFormat(locales[lang], {day:"numeric", month:"short", year:"numeric", timeZone:"UTC"}).format(d)};
}

// Cantonal lead: the eight acts citing the federal job-creation reserves act (ABRG, SR 823.33),
// confirmed by hand in results/cantons/stale/verdicts.csv and checked on LexFind on 2026-12-20.
const ABRG = [
  ["BL","813","2010","https://bl.clex.ch/data/813/de"],
  ["FR","866.3.3","2003","https://bdlf.fr.ch/data/866.3.3/de"],
  ["GL","VIII C/33/2","2006","https://gesetze.gl.ch/data/VIII-C.33.2/de"],
  ["GL","VIII C/33/3","2006","https://gesetze.gl.ch/data/VIII-C.33.3/de"],
  ["JU","823.33","1989","https://rsju.jura.ch/fr/viewdocument.html?idn=20155&id=26612"],
  ["JU","823.331","1992","https://rsju.jura.ch/fr/viewdocument.html?idn=20155&id=26611"],
  ["UR","70.1621","1990","https://rechtsbuch.ur.ch/data/70.1621/de"],
  ["VD","823.15","2001","https://prestations.vd.ch/pub/blv-publication/actes/consolide/823.15?id=1f285b44-9a0c-4436-b40b-0a221dc9541f"],
];
const cantonal = {
  en: {rubric:"Cantonal law · Stale references", title:"A federal tax break ended in 2016. Six cantons still have laws built on it.",
    lead:"Basel-Landschaft, Fribourg, Glarus, Jura, Uri and Vaud grant tax relief to companies that set aside reserves under the 1985 federal act on job-creation reserves (ABRG). The federal act has not applied since 1 January 2016. All eight cantonal acts are still in force, and none has been amended since.",
    ask:"An outdated reference is not necessarily a legal error. Ask a cantonal tax office whether any company still holds such reserves, and why the act has not been repealed.",
    acts:"The eight acts", since:"version of", open:"See the references", all:"All stale references"},
  de: {rubric:"Kantonales Recht · Veraltete Verweise", title:"Ein Steuerprivileg des Bundes endete 2016. Sechs Kantone stützen sich weiter darauf.",
    lead:"Basel-Landschaft, Freiburg, Glarus, Jura, Uri und Waadt gewähren Unternehmen Steuervergünstigungen, die Reserven nach dem Bundesgesetz von 1985 über die Bildung steuerbegünstigter Arbeitsbeschaffungsreserven (ABRG) bilden. Das Bundesgesetz ist seit dem 1. Januar 2016 nicht mehr anwendbar. Alle acht kantonalen Erlasse sind in Kraft und seither nicht geändert worden.",
    ask:"Ein veralteter Verweis ist nicht zwingend ein Rechtsfehler. Fragen Sie eine kantonale Steuerverwaltung, ob noch Unternehmen solche Reserven halten und warum der Erlass nicht aufgehoben wurde.",
    acts:"Die acht Erlasse", since:"Fassung von", open:"Verweise ansehen", all:"Alle veralteten Verweise"},
  fr: {rubric:"Droit cantonal · Renvois obsolètes", title:"Un allégement fiscal fédéral a pris fin en 2016. Six cantons s’y réfèrent encore.",
    lead:"Bâle-Campagne, Fribourg, Glaris, le Jura, Uri et Vaud accordent des allégements fiscaux aux entreprises qui constituent des réserves selon la loi fédérale de 1985 sur la constitution de réserves de crise bénéficiant d’allégements fiscaux. La loi fédérale ne s’applique plus depuis le 1er janvier 2016. Les huit actes cantonaux sont toujours en vigueur et n’ont pas été modifiés depuis.",
    ask:"Un renvoi obsolète n’est pas forcément une erreur juridique. Demandez à une administration fiscale cantonale si des entreprises détiennent encore de telles réserves et pourquoi l’acte n’a pas été abrogé.",
    acts:"Les huit actes", since:"version du", open:"Voir les renvois", all:"Tous les renvois obsolètes"},
  it: {rubric:"Diritto cantonale · Rinvii obsoleti", title:"Un’agevolazione fiscale federale è finita nel 2016. Sei Cantoni vi si richiamano ancora.",
    lead:"Basilea Campagna, Friburgo, Glarona, Giura, Uri e Vaud concedono agevolazioni fiscali alle imprese che costituiscono riserve secondo la legge federale del 1985 sulla costituzione di riserve di crisi beneficianti di agevolazioni fiscali. La legge federale non si applica più dal 1° gennaio 2016. Gli otto atti cantonali sono tuttora in vigore e da allora non sono stati modificati.",
    ask:"Un rinvio obsoleto non è necessariamente un errore giuridico. Chiedete a un’amministrazione cantonale delle contribuzioni se vi sono ancora imprese con tali riserve e perché l’atto non è stato abrogato.",
    acts:"Gli otto atti", since:"versione del", open:"Vedi i rinvii", all:"Tutti i rinvii obsoleti"},
};

const related = [["152.31","15", "CH-f5d86969bbdccb"], ["412.101.221.90","12","CH-204e9dadebbd74"], ["951.311","122b","CH-4a3b81ec0f4e3b"]];
const arrow = '<span aria-hidden="true">↗</span>';
const icon = '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.6 10.5L15.4 6.5M8.6 13.5l6.8 4"/></svg>';

export function renderFront(root,ctx) {
 const {lang,t}=ctx;
 const s=copy[lang], c=cantonal[lang], ed=edition(lang), evidence="#/findings?view=reviewed&id="+storyId;
 const card="./assets/forest-card"+(lang==="en"?"":"-"+lang)+".png";
 const collection=lang==="it"||lang==="fr"?"RS":"SR";
 document.title=s.title+" "+s.accent+" · Lean Swiss Law";
 const reference=s.topic+" · "+collection+" 921.01 · Art. 63 (3)";
 const link=new URL("./?lang="+lang,location.href).href;
 const citation=[reference,"Lean Swiss Law · "+edition(lang,SNAPSHOT).text,...sources.map(([l,b,v,a,p])=>l.toUpperCase()+" — "+b+v+a+"\n"+pdf(l,p)),s.caveat,link+evidence].join("\n\n");
 root.innerHTML=`<div class="container desk">
   <div class="edition"><span>${s.section}</span><time datetime="${ed.iso}">${ed.text}</time></div>
   <article class="scoop">
     <div class="scoop-copy">
       <div class="rubric">${s.topic} &nbsp; / &nbsp; Art. 63 (3)</div>
       <h1>${s.title}<em>${s.accent}</em></h1>
       <p class="standfirst">${s.lead.replace(/\*\*(.*?)\*\*/g,"<strong>$1</strong>")}</p>
       <div class="actions"><a class="press-btn" href="${evidence}">${s.read} <span>→</span></a>
       <button class="press-btn subtle" id="share-story">${icon} ${s.share}</button></div>
     </div>
     <figure class="proof">
        <img src="./assets/alps.webp" width="1536" height="1024" fetchpriority="high" alt="">
        <div class="paper">
          <div class="paper-id"><span>${s.caption}</span><span>${collection} 921.01 · Art. 63 (3)</span></div>
          ${sources.map(([l,b,v,a,p])=>`<a class="quote" lang="${l}" href="${pdf(l,p)}" target="_blank" rel="noopener noreferrer"><b>${l.toUpperCase()}</b><span>${b}<mark>${v}</mark>${a}</span>${arrow}</a>`).join("")}
        </div>
        <figcaption>${s.hint}</figcaption>
     </figure>
   </article>
   <section class="stories">
     <div class="section-head"><h2>${s.more}</h2><a href="#/findings?view=reviewed">${s.all} →</a></div>
     <div class="story-grid">${s.cards.map(([label,title,desc],i)=>`<a href="#/findings?view=reviewed&id=${related[i][2]}">
       <div class="rubric">${label}</div><h3>${title}</h3><p>${desc}</p>
       <div class="story-ref">${collection} ${related[i][0]} · Art. ${related[i][1]} ${arrow}</div></a>`).join("")}</div>
   </section>
   <section class="canton-lead">
     <div><div class="rubric">${c.rubric} · ${collection} 823.33</div><h2>${c.title}</h2><p>${c.lead}</p><p>${c.ask}</p>
       <div class="actions"><a class="press-btn" href="#/findings?view=stale&q=823.33">${c.open} →</a>
       <a class="press-btn subtle" href="#/findings?view=stale">${c.all} →</a></div></div>
     <div><div class="rubric">${c.acts}</div><ul>${ABRG.map(([ct,n,y,u])=>`<li><a href="${h(u)}" target="_blank" rel="noopener noreferrer"><b>${ct} ${h(n)}</b><span>${h(cantonName(ct,lang))} · ${c.since} ${y}</span>${arrow}</a></li>`).join("")}</ul></div>
   </section>
   <section id="map-teaser" hidden></section>
   <section class="brief"><div><div class="rubric">${s.press} · ${collection} 921.01</div><h2>${s.caveat}</h2><p>${s.ask}</p><a href="#/authority/federal-chancellery-publication">${s.contact} →</a></div>
    <div><div class="rubric">${h(t("nav_method"))}</div><p>${s.about}</p><a href="#/explore">${h(t("nav_overview"))} →</a> &nbsp; <a href="./data/downloads/corrections.csv" download>${s.data} ↓</a></div></section>
   <dialog id="share-kit" aria-labelledby="share-title"><form method="dialog"><button aria-label="${s.close}">×</button></form>
     <h2 id="share-title">${s.share}</h2><p>${reference}</p>
     <img src="${card}" loading="lazy" alt="${s.lead.replaceAll("**","")}">
     <div class="actions"><button class="press-btn" id="copy-link">${s.link}</button>
     <button class="press-btn subtle" id="copy-cite">${s.copy}</button>
     <a class="press-btn subtle" href="${card}" download="lean-swiss-law-921-01.png">${s.save} ↓</a>
     ${navigator.share?`<button class="press-btn subtle" id="native-share">${s.native}</button>`:""}</div>
     <p role="status">${s.tip}</p><textarea readonly hidden aria-label="${s.copy}"></textarea>
   </dialog>
 </div>`;
 const teaser=root.querySelector("#map-teaser");
 const showMap=async()=>{
   try {
     const [mod, geo, lakes, index, {atlasText}] = await Promise.all([
       import("./atlasGeo.js"), ctx.loadCantonMap(), ctx.loadLanguageMap(), ctx.loadAtlas(), import("./atlasText.js")
     ]);
     if (!teaser.isConnected) return;
     const a=atlasText(lang);
     teaser.innerHTML=`<div><div class="rubric">${a("intro")}</div>
       <h2>${a("teaser")}</h2><p>${a("teaserText")}</p>
       <div class="actions"><a class="press-btn" href="#/explore?focus=map">${a("open")} →</a>
       <a class="press-btn subtle" href="#/explore">${h(t("nav_coverage"))} →</a></div></div>
       <figure><a href="#/explore?focus=map" aria-label="${a('open')}">${mod.geography({index,geo,lakes,s:a,lang,mini:true})}</a>
       <figcaption>${a("parsed")} · ${mod.geoSource(geo)}</figcaption></figure>`;
     teaser.hidden=false;
   } catch { /* The main navigation always links to the atlas. */ }
 };
 if ('IntersectionObserver' in window) {
   const observer = new IntersectionObserver(items=>{
     if (!teaser.isConnected || items.some(item=>item.isIntersecting)) {
       observer.disconnect();
       if (teaser.isConnected) showMap();
     }
   }, {rootMargin:'350px'});
   observer.observe(root.querySelector('.stories'));
 } else showMap();
 const dialog=root.querySelector("dialog"), status=dialog.querySelector("[role=status]");
 root.querySelector("#share-story").onclick=()=>dialog.showModal();
 dialog.onclick=e=>{if(e.target===dialog)dialog.close()};
 async function copyText(value,label){
   const fallback=dialog.querySelector("textarea");
   try {await navigator.clipboard.writeText(value);fallback.hidden=true;status.textContent=label+" ✓ "+s.done;}
   catch {fallback.value=value;fallback.hidden=false;fallback.select();status.textContent=label;}
 }
 root.querySelector("#copy-link").onclick=()=>copyText(link,s.link);
 root.querySelector("#copy-cite").onclick=()=>copyText(citation,s.copy);
 const share=root.querySelector("#native-share");
 if(share)share.onclick=async()=>{
   try {await navigator.share({title:s.title+" "+s.accent,text:s.lead.replaceAll("**",""),url:link});}
   catch(e){if(e.name!=="AbortError")copyText(link,s.link);}
 };
}
