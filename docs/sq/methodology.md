# Metodologjia

[English](../methodology.md) · [Dokumentimi shqip](../../README.sq.md) · [Raporti teknik](raporti.md)

Dokumenti është hartuar nga Endri Sojeva. Afati i përcaktuar në dokumentimin burimor është 1 dhjetor 2026.

## Modeli i vijës kohore

`Event` është një regjistrim i pandryshueshëm me ID unike dhe jo të zbrazët.
Fusha `time` është një vit numerik i fundëm ose një çast në një shkallë
të përbashkët. Vendndodhja, entitetet e prekura, pohimet e gjendjes, rëndësia,
kostoja e ndryshimit dhe statusi japin kontekst. `StateChange` pohon vlerën
e një atributi të entitetit pas ngjarjes. Statusi mund të jetë `planned`,
`occurred` ose `prevented`. Ai ruhet si provë për rregullat dhe nuk i
ndryshon vetvetiu lidhjet. Rëndësia dhe kostot janë të fundme dhe
jonegative. Rëndësia ka rol përshkrues dhe kostoja përcaktohet veçmas.

`build_graph` ruan ngjarjet si nyja dhe varësitë si lidhje të orientuara
nga shkaku te pasoja. Lidhja `causal` lejon ngjarje të njëkohshme ose
pasoja më vonë. Lidhja `time_travel` kërkon një mbërritje më të hershme.
Kur një hyrje e vjetër nuk e specifikon llojin, ndërtuesi e nxjerr nga
kohët e skajeve. Riplanifikimi ruan llojet dhe refuzon kohë që shkelin
rregullat e tyre. Çdo çift i renditur lejon një lidhje. Modeli përjashton
lidhjet paralele, kalendarët dhe përhapjen automatike të pohimeve të gjendjes.

## Operacionet dhe kostot

### Ndërhyrjet e renditura dhe katalogët e riparimit

Lista opsionale `interventions` përshkruan efektet e udhëtimeve të emërtuara
te `travel_actions`. Çdo objekt identifikon `travel_action_id` dhe
`event_id`, pastaj cakton `status`, zëvendëson listën `state_changes` ose
i bën të dyja. Ngjarja në cak është mbërritja. Ndërhyrja mund të prekë
ngjarje në atë çast ose më vonë. Motori i zbaton efektet sipas radhës në
listë dhe kontrollon faktet e reja kundrejt varësive dhe parakushteve
origjinale. Efektet shprehen drejtpërdrejt në hyrje.

Grafi ruan regjistrimin origjinal të çdo ngjarjeje të prekur. Anulimi,
parandalimi ose heqja e lidhjes së udhëtimit rikthen gjendjen fillestare
dhe riaplikon efektet e mbetura aktive. Te
[`intervention_repair.json`](../../data/examples/intervention_repair.json),
një ndërhyrje pengon mbijetesën e paraardhësit ndërsa lindja dhe nisja e
pasardhësit mbeten të regjistruara. Zgjidhësi gjen lidhjen shkakësore dhe
parakushtin e deklaruar. Parandalimi kushton 2 dhe rikthen paraardhësin.
Anulimi kushton 3. Ndryshimi i një ngjarjeje të prekur përditëson
regjistrimin e saj fillestar përpara aplikimit të efekteve aktive.

Lista opsionale `repair_edits` zëvendëson katalogun automatik. Çdo hyrje
përmban `kind`, `target` dhe, sipas rastit, `cost`.
`reschedule_event` merr një `value` numerike për kohën e re.
`modify_event` dhe `modify_relation` marrin objektin e plotë zëvendësues
si `value`. Caku i një lidhjeje është listë me dy ID. Kur katalogu mungon,
përdoren opsionet automatike. Lista e zbrazët lejon zero ndryshime. Kur
kostoja mungon, përdoret tarifa standarde e modelit. Tarifat e shprehura
janë të fundme dhe jonegative, kështu që kostoja e grumbulluar është kufi
i poshtëm i vlefshëm.

### Operacionet me kopjim gjatë ndryshimit

Operacionet në `timetravel.operations` marrin një graf të `build_graph`.
Operacioni i vlefshëm kthen `OperationResult(graph, record)` me kopje të
thellë dhe koston. Operacioni i refuzuar ngre `ValueError` dhe lë hyrjen
të paprekur. Grafet e kthyera mund të përdoren si degë të pavarura. Çdo
ndryshim shton një regjistrim të pandryshueshëm te
`graph.graph['timeline_history']`, me vlerat para e pas sipas rastit dhe
lidhjet e hequra në kaskadë. Ky është historiku i auditimit të degës.
Ndryshimet e drejtpërdrejta në strukturat e NetworkX anashkalojnë modelin.

| Operacioni dhe hyrjet | Validimi dhe efekti | Kostoja |
| --- | --- | --- |
| `add_event(event)` | Kërkon ID të papërdorur dhe shton nyjën. | Kostoja e ngjarjes së re. |
| `modify_event(event)` | Kërkon ID ekzistuese, zëvendëson fushat e modeluara dhe rivalidon lidhjet që prekin nyjën. | Kostoja e mëparshme e ngjarjes. |
| `reschedule_event(id, time)` | Kërkon ID ekzistuese, kohë të fundme dhe lidhje incidente të vlefshme. Ndryshon vetëm kohën. | Kostoja e mëparshme e ngjarjes. |
| `remove_event(id)` | Kërkon ID ekzistuese. Heq nyjën dhe lidhjet e saj dhe anulon udhëtimet e emërtuara përkatëse. | Kostoja e mëparshme e ngjarjes, përfshirë kaskadën. |
| `add_relation(relation)` | Kërkon skaje ekzistuese, lloj të vlefshëm për kohët e tyre dhe çift të orientuar të papërdorur. | Kostoja e lidhjes së re. |
| `modify_relation(relation, previous_endpoints=...)` | Kërkon lidhje ekzistuese dhe përditëson koston, llojin ose skajet. Kur lloji mungon, ruhet i vjetri. Udhëtimi i emërtuar duhet të ruajë drejtimin nga më vonë te më herët. | Kostoja e mëparshme e lidhjes. |
| `remove_relation(source, target)` | Kërkon lidhje ekzistuese dhe e heq. Anulon udhëtimin e emërtuar përkatës. | Kostoja e mëparshme e lidhjes. |
| `travel_to_past(action_id, source, target, cost=1)` | Kërkon ID të papërdorur, nisje dhe mbërritje ekzistuese, mbërritje më herët dhe çift të papërdorur. Shton lidhje të emërtuar prapa në kohë. | Kostoja e dhënë, e cila ruhet edhe te lidhja. |
| `cancel_travel(action_id, cost=1)` | Kërkon një udhëtim aktiv të emërtuar, heq lidhjen dhe regjistron anulimin. | Kostoja e dhënë. |
| `prevent_travel(action_id, cost=1)` | Kërkon ID të papërdorur dhe e rezervon si të parandaluar pa krijuar lidhje. | Kostoja e dhënë. |

ID-të e veprimeve i përkasin degës dhe mbeten të rezervuara pas anulimit
ose parandalimit. Udhëtimi lidh ngjarje ekzistuese. Anulimi heq lidhjen,
duke ruajtur skajet dhe ndryshimet e tjera. Parandalimi rezervon një veprim
të emërtuar. Lidhje të tjera mes skajeve mund të deklarohen me ID të
ndryshme. Lidhjet prapa në kohë pa emër mund të hiqen me `remove_relation`.

```python
from timetravel.graph import build_graph
from timetravel.models import Event
from timetravel.operations import cancel_travel, travel_to_past

original = build_graph([Event("arrival", "Arrival", 1840),
                        Event("departure", "Departure", 1920)], [])
trip = travel_to_past(original, "trip-1", "departure", "arrival", cost=2)
alternative = cancel_travel(trip.graph, "trip-1")
assert trip.graph.has_edge("departure", "arrival")
assert not alternative.graph.has_edge("departure", "arrival")
```

`TimelineConstraint` përcakton ndërfaqen e rregullave. Një
`ConstraintViolation` mund të përmbajë klasifikimin shkakësor ose logjik,
ID-të e ngjarjeve përgjegjëse dhe lidhjet e orientuara që shërbejnë si provë.
Skenarët shembull ilustrojnë rezultatet për rregullat e deklaruara.

Kontrollet e fokusuara ekzekutohen me
`python -m pytest tests/test_graph.py tests/test_constraints.py`.
Për të gjitha testet përdor `python -m pytest` nga mjedisi i konfiguruar.

## Zbulimi dhe konsistenca

DFS iterativ mban shtegun aktiv. Kur një lidhje kthehet te një nyjë aktive,
algoritmi kthen pjesën e mbyllur të shtegut. Tarjan iterativ mban indekset e
zbulimit, vlerat `low-link` dhe një stivë të nyjave të pacaktuara për të
gjetur komponentët e lidhur fort. Një komponent është ciklik kur ka disa
nyja ose një lidhje nga një nyjë te vetja. Raporti jep një shteg dëshmues
nga DFS për secilin komponent ciklik, me lidhjet e orientuara. Përshkimi
ndjek rendin e futjes në graf. Përsëritja me të njëjtën hyrje të renditur
jep të njëjtin rezultat. Rirenditja mund të ndryshojë shtegun e kthyer ose
rendin e paraqitjes.

Vija kohore është konsistente kur rregullat e vlerësuara nuk japin
shkelje. Një cikël ose lidhje prapa në kohë jep provë strukturore.
Rregullat zbatohen në mënyrë të pavarur.

- **Gjendja ekskluzive.** Ngjarjet e ndodhura mund të pohojnë vetëm një
  vlerë të dallueshme për çdo çelës `(time, entity, attribute)`. Kohët e
  ndryshme dhe ngjarjet që ende s'kanë ndodhur përjashtohen nga konflikti
  për atë çelës.
- **Parakushti shkakësor.** Çdo lidhje hyrëse e deklaruar për një ngjarje
  të ndodhur kërkon që burimi të ketë ndodhur. Burimi i planifikuar ose i
  parandaluar raportohet bashkë me pasojën dhe lidhjen përgjegjëse.
- **Udhëtimi aktiv.** Një udhëtim aktiv i emërtuar kërkon që të dyja
  ngjarjet në skaje të kenë ndodhur dhe që lidhja e regjistruar të ekzistojë.
  Udhëtimet e parandaluara ose të anuluara hiqen nga kontrolli i udhëtimeve aktive.
- **Parakushtet e shprehura dhe ngjarjet e detyrueshme.** Një hyrje
  `prerequisites` deklaron `event_id` dhe `required_event_id`. Nëse
  ngjarja e varur ka ndodhur, parakushti duhet të ekzistojë dhe të ketë
  ndodhur edhe kur një ndryshim ka hequr lidhjen ose nyjën e parakushtit.
  `required_events` është lista e ID-ve, ndodhja e të cilave është e
  detyrueshme edhe pa ngjarje të varur. Statusi `planned` është i
  pamjaftueshëm. Rregullat mbështeten te deklarimet e skenarit.

Te paradoksi imagjinar i gjyshit, udhëtari ndërhyn para krijimit të familjes.
Skenari e shpreh pasojën përmes `e0`, mbijetesa e paraardhësit e shënuar si
e parandaluar. `e1`, lindja, figuron e ndodhur dhe varet nga `e0` përmes
një lidhjeje. `e2`, nisja, kërkon po ashtu `e0` si parakusht të shprehur.
Raporti identifikon ciklin, varësinë shkakësore dhe parakushtin e ekzistencës
që shkelet. Cikli me versionin A të sinjalit në të dyja datat është
konsistent. Dy pohime të papajtueshme për sinjalin në të njëjtin vit
prodhojnë kundërthënie edhe në një graf aciklik.

```python
from pathlib import Path
from timetravel.detection import detect_paradoxes
from timetravel.scenarios import load_scenario

scenario = load_scenario(Path("data/examples/grandfather_paradox.json"))
report = detect_paradoxes(scenario.graph, scenario.constraints)
assert len(report.cycles) == 1 and not report.consistent
```

Raporti paraqet veçmas komponentët, shtigjet dhe shkeljet, me ID-të e
ngjarjeve dhe të rregullave, shpjegimet dhe lidhjet për riparimin.
Dhënia e `[]` si listë rregullash kërkon vetëm analizë strukturore.
Gjendjet dhe ngjarjet e paregjistruara vlerësohen vetëm sipas rregullave
të shprehura për çastet përkatëse. Rregullat standarde dhe ato shtesë
duhet të përdorin grafin vetëm për lexim. Testet krahasojnë komponentët
me NetworkX në 18 grafe të gjeneruara me vlerë fillestare të caktuar dhe
kontrollojnë një zinxhir dhe një cikël me 2 500 nyja pa rekursion.
Notebook-u 02 jep tabelë dhe grafe për katër kombinimet strukturore
dhe logjike, si demonstrime të saktësisë.

Pamja sipas udhëtimit dhe eksporti JSON trajtojnë veçmas udhëtimet aktive të
emërtuara dhe lidhjet prapa në kohë pa emër. Kur udhëtimi është brenda një
komponenti ciklik, shtegu më i shkurtër i kthimit formon një cikël që
përmban atë udhëtim. Shkeljet numërohen nga një sipas rendit të raportit.
Shkeljet e shtegut kanë lidhje dëshmuese te udhëtimi ose te cikli i tij. Shkeljet e ndërhyrjes
përfshijnë një ngjarje të prekur nga një efekt i deklaruar i udhëtimit.
Udhëtimet e mbivendosura mund të ndajnë një komponent, një pjesë të shtegut
ose një shkelje.

## Riparimi me kosto minimale

Hyrja është një katalog i fundëm vlerash `RepairEdit`. Çdo hyrje përdoret
deri një herë për plan. Një plan i suksesshëm mbaron te vija e parë
konsistente sipas rregullave origjinale. Katalogu standard gjenerohet një
herë nga ngjarjet dhe lidhjet origjinale. Ai lejon heqjen e një ngjarjeje
të pambrojtur, heqjen e një lidhjeje ose anulimin e udhëtimit të emërtuar.
Hyrjet e shprehura mund të zëvendësojnë fushat e ngjarjes, të caktojnë një
kohë të fundme, të ndryshojnë një lidhje ose skajet e saj dhe të parandalojnë
një udhëtim me ID të papërdorur. Kërkimi përdor vetëm vlerat e furnizuara.
Ai refuzon ndryshimin, riplanifikimin ose fshirjen e ngjarjes së mbrojtur.
Ndryshimi i një lidhjeje që e prek atë lejohet. Fshirja heq lidhjet
përkatëse në kaskadë dhe anulon udhëtimet e emërtuara. Kontrolli i
parakushteve të shprehura vazhdon të zbatohet.

Për një plan të vlefshëm me ndryshime $e_1, \ldots, e_d$ dhe grafe të
njëpasnjëshme $G_i$, minimizohet $C = \sum_{i=1}^d c(e_i, G_{i-1})$.
Tarifat janë jonegative. Zëvendësimet dhe heqjet e ngjarjeve e të lidhjeve,
si dhe riplanifikimet, përdorin tarifën e regjistrimit që po ndryshohet në
grafin aktual. Anulimi i emërtuar përdor tarifën e lidhjes ose një tarifë
të dhënë. Parandalimi ka tarifë standarde një. Kërkimi mbledh përfaqësime
racionale ekzakte të kostove dhjetore për të ruajtur saktësinë e barazimeve.

Greedy pranon ulje strikte të numrit të shkeljeve aktive. Ai parapëlqen
ndryshime përmirësuese pa kosto, pastaj uljen më të madhe për njësi kostoje,
uljen më të madhe totale, koston më të vogël dhe rendin e katalogut.
Ruan rezultatin e vlefshëm më të lirë që ka shqyrtuar. Mund të ndalet në
një gjendje ku një ndryshim i ndërmjetëm pa përmirësim do të hapte rrugën
për një riparim.

Branch-and-Bound zgjeron prefikset sipas kufirit të poshtëm të kostos.
Tarifat jonegative e bëjnë koston e grumbulluar një kufi të poshtëm.
Për rregullat e integruara dhe skenarët pa riaplikim të ndërhyrjeve, çdo
konflikt gjendjeje kërkon të paktën një ndryshim të drejtpërdrejtë në një
nga ngjarjet e përfshira. Kostoja më e ulët e mundshme e ndryshimit të
parë kufizon koston e zgjidhjes së konfliktit. Kërkimi i mbledh këto
kosto për konflikte me grupe ngjarjesh të veçuara, kështu që çdo ndryshim
numërohet deri një herë. Një ekzekutim paraprak i kufizuar i Greedy mund
të japë një zgjidhje fillestare. Kur gjenden *K* zgjidhje të ndryshme, një
degë shkurtohet vetëm nëse kufiri i saj i poshtëm e kalon rreptësisht koston
më të madhe të ruajtur. Prefikset me kosto të barabartë vazhdojnë. Renditja
përdor koston, numrin e ndryshimeve dhe rendin e indekseve në katalog.
Nga gjendjet e barasvlershme me të njëjtat ndryshime të mbetura, ruhet
prefiksi me renditjen më të mirë. Për rregullat e personalizuara, të
cilat mund të shqyrtojnë historikun, prefikset mbahen të veçuara.
Alternativat kanë grafe të pavarura dhe gjendje të ndryshme. Secila
përfshin validimin përfundimtar, historikun dhe ndryshimet e ngjarjeve
dhe lidhjeve kundrejt hyrjes.

Shterimi i kufirit të kërkimit ose eliminimi i tij me kufij të vlefshëm
provon minimumin brenda modelit. Kur ai shteron pa gjetur kandidat të
vlefshëm, katalogu rezulton pa zgjidhje. Kur ekzekutimi arrin një kufi,
minimumi i kufijve të prefikseve të pambyllura dhe i kostos më të mirë
të gjetur është kufiri i poshtëm i provuar. Ai përfshin edhe prefiksin e
zgjeruar pjesërisht. Kostoja më e mirë e gjetur është kufiri i sipërm
kur ekziston një riparim i vlefshëm. Kur kufijtë përputhen, kostoja
minimale është provuar edhe nëse renditja e alternativave mbetet e
papërfunduar. Raporti JSON ruan kufijtë si vlera racionale ekzakte.
Hyrja që është tashmë konsistente kthehet si kopje me kosto
zero edhe kur grafi ka cikël.

`candidates_explored` numëron provat e ndryshimeve, përfshirë refuzimet dhe
provat paraprake të Greedy. `expanded` numëron gjendjet jokonsistente të
hapura për zgjerim. `pruned` numëron shkurtimet nga kufiri dhe dominimi,
veprimet pa efekt dhe kandidatët Greedy që hidhen kur nuk përmirësojnë
gjendjen ose kur ajo është vizituar më parë. `invalid` numëron veçmas
operacionet e refuzuara. `greedy_candidates` jep pjesën nga kërkimi
paraprak ose heuristik. Koha kontrollohet mes ndryshimeve. Një kopjim
ose validim mund të përfundojë pas afatit. Kufiri i provave përfshin
veprimet e refuzuara. Kufiri i alternativave të eksploruara numëron
çdo vijë të re të pranuar për kontroll, duke përjashtuar origjinalin
dhe veprimet pa efekt për rregullat e integruara. E njëjta vijë numërohet
një herë në Greedy dhe në kërkimin ekzakt për këto rregulla. Për rregullat
shtesë që mund të varen nga historiku, shtigjet e ndryshme numërohen
veç. Kufiri i kthimit zbatohet vetëm mbi planet e mbajtura.

### Leximi i pemës së kërkimit

Pema shfaq vendimet e regjistruara nga Branch-and-Bound, duke nisur nga
vija origjinale. Çdo lidhje paraqet një ndryshim nga katalogu. Kufiri i
poshtëm i nyjës përfshin koston e grumbulluar dhe kostot e konflikteve
kur zbatohen. Kufiri i sipërm në pemë
është kostoja më e madhe ndër kostot e zgjidhjeve të ruajtura pas
vendimit, kur numri i kërkuar i alternativave është i disponueshëm. Një
kufi i sipërm bosh tregon se janë gjetur më pak alternativa. Një provë
e vlefshme nga Greedy mund ta caktojë atë kufi dhe raportohet veçmas.
Çdo nyjë lidhet me ndryshimin, statusin, kufijtë dhe arsyen në tabelë.

Prefikset e shkurtuara ruajnë arsyen. Nyjat në pritje mund të mbeten
në gjurmë pas arritjes së një kufiri. Zgjidhja më e mirë e theksuar
vjen nga një prefiks ekzakt i regjistruar. Kur rezultati vjen nga
Greedy paraprak ose pasi mbushet gjurma, aplikacioni e tregon pranë
figurës. Kufiri i paraqitjes është 30 nyja dhe vepron pavarësisht
kufirit të kërkimit. Prova mbështetet te numëruesit e plotë dhe te
statusi i rezultatit.

Notebook-u 03 demonstron skenarin me kosto konkurruese (Greedy me
kosto 6, kërkimi ekzakt me kosto 5), një cikël tashmë konsistent
(me kosto 0), rastin me mbrojtje pa zgjidhje dhe një ekzekutim me
kufi kandidatësh. Rezultatet numerike vlejnë për shembujt përkatës.

## Vlerësimi eksperimental

Streamlit mat zbulimin ose riparimin për skenarin aktiv në një proces të
ri. Koha vjen nga thirrja e parë pa gjurmim. Në Windows dhe Linux, i
njëjti proces raporton kulmin e memories rezidente që nga nisja, para
gjurmimit. Një ekzekutim i veçantë mat kulmin e alokimeve në Python me
të njëjtët kufij. Instrumentimi mund të ndryshojë numrin e gjendjeve
të arritura para një kufiri kohor. Kur procesi matës është i
padisponueshëm, analiza ende kryhet dhe metrikat e memories shënohen
si të padisponueshme.

Profili i plotë teston grafe të orientuara aciklike me 10, 100, 500 dhe
2 000 ngjarje. Për secilën madhësi përdoren probabilitetet 0,005 dhe 0,025
për lidhjet përpara dhe vlerat fillestare 42 dhe 73. Programi ruan
veçmas dendësinë faktike të lidhjeve të orientuara. Familje të tjera
shtojnë cikle të veçuara me udhëtime të emërtuara, konflikte në të
njëjtin çast ose lidhje të rastësishme prapa në kohë. Shkeljet e futura
kontrollohen sipas rregullit, ID-ve të përfshira dhe provave me
lidhje të orientuara. Paradoksi i gjyshit shton raste me përgjigje
shkakësore dhe logjike të njohura paraprakisht. CSV-ja dallon shkeljet
që përputhen, alarmet e rreme dhe shkeljet e humbura. Ndarja e NetworkX
në komponentë është kontroll strukturor i pavarur. Për lidhjet e
rastësishme prapa në kohë, NetworkX jep përgjigjen strukturore.
Shembujt e riparimit përfshijnë paradoksin e gjyshit, ciklin e
konsistent, kosto konkurruese, mbrojtje pa zgjidhje dhe kufij të
kohës e të kandidatëve. Testi i riparimit me një deri në pesë
konflikte përdor 10 ngjarje dhe katalog me heqje vetëm të ngjarjeve
në konflikt. Në këtë provë madhësia e katalogut rritet bashkë me
numrin e konflikteve, prandaj ndikimet e tyre maten së bashku.

Metodat në një çift marrin të njëjtin graf, rregulla, kufij dhe katalog.
DFS kërkon një shteg dëshmues dhe Tarjan kthen ndarjen në komponentë.
Kohët krahasojnë punën e tyre në hyrjen e njëjtë, ndërsa daljet kanë
qëllime të ndryshme. Referenca përdor pesë prova kohore për konfigurim
duke alternuar rendin e algoritmeve. Çdo rresht lidh matjen me
`perf_counter` me një ripërsëritje të veçantë me `tracemalloc`.
Kulmi i gjurmuar mbulon alokimet në Python gjatë thirrjes. Memoria
ekzistuese e grafit, alokimet native të pagjurmuara dhe memoria rezidente
e procesit janë jashtë kësaj matjeje. Me `--process-memory`, një proces
i ri rindërton hyrjen nga forma e serializuar dhe e përsërit ngarkesën
pa gjurmim. `peak_resident_bytes` ruan maksimumin nga Windows
`PeakWorkingSetSize` ose Linux `VmHWM` nga `/proc/self/status`, në
bajt. Matja përfshin nisjen e interpretuesit, importet, hyrjen dhe
alokimet rezidente. Ajo përfaqëson të gjithë procesin. Në platformat
e pambështetura ose kur numëruesi mungon, vlera mbetet bosh. Statusi
dhe numri i kandidatëve regjistrohen, sepse gjurmimi mund të
ndryshojë rezultatin kur ka afat. Një afat prej zero sekondash
kontrollon në mënyrë të qëndrueshme rrugën e ndërprerjes. Një afat
pozitiv varet nga makina dhe ngarkesa. Rezultatet në Windows ruajnë
SHA-n e burimit të matur pa ndryshime lokale dhe versionet e
bibliotekave.

`raw.csv` përmban provat individuale. `summary.csv` përmban numërime,
intervale, kuartile dhe mediana për konfigurim. Kostoja mbetet bosh
kur s'kthehet riparim i vlefshëm. Të dhënat individuale ruajnë edhe
vargjet me kostot ekzakte dhjetore. Verifikuesi i pavarur shteron
pemën e prefikseve të renditura të lejuara për katalogë deri në
gjashtë hyrje. Ai ndalet në kalime të pavlefshme ose në konsistencën
e parë. Kjo provon koston për rastet e kontrolluara.

### Çfarë matin dy përqindjet e shkurtimit

- **Kandidati dhe vendimi.** Kandidati është një provë ndryshimi, përfshirë
  provat e pavlefshme dhe ato paraprake të Greedy. Zgjerimi hap ciklin e
  ndryshimeve të një prefiksi jokonsistent. Shkurtimi nga kufiri i kostos
  hedh një prefiks me kosto mbi pragun. Zgjidhjet terminale konsistente
  të hedhura për shkak të kostos numërohen te `terminal_discarded`.
  Dominimi hedh një gjendje të barasvlershme me të njëjtat ndryshime të
  mbetura dhe prefiks pa renditje më të mirë. `pruned` numëron edhe
  veprimet pa efekt dhe hedhjet heuristike. Ndryshimet e pavlefshme
  kanë numërues të veçantë.
- **Pjesa e prefikseve të hedhura nga vendimet ekzakte** llogaritet si
  `(shkurtime nga kostoja + shkurtime nga dominimi) / (shkurtime nga kostoja + shkurtime nga dominimi + zgjerime ekzakte)`.
  Emëruesi përfshin vetëm këto vendime, pa provën paraprake të Greedy,
  zgjidhjet terminale dhe ndryshimet e pavlefshme.
- **Pjesa e hapësirës së papërpunuar të prefikseve e shkurtuar** është
  `pasardhës të kapërcyer / Σ P(M,d)` për `d=1..M`. Raportohet vetëm
  për katalogë deri në tetë ndryshime. Për një prefiks të shkurtuar
  joterminal me `k` zgjedhje të mbetura, nënpema rreptësisht më e
  thellë ka `Σ P(k,d)` pasardhës. Prefikset e shkurtuara janë të
  veçuara. Emëruesi përfshin hapësirën e plotë, me prefikset e pavlefshme
  dhe ato pas konsistencës. Kapërcimet që vijnë drejtpërdrejt nga një
  ndryshim i pavlefshëm, një zgjidhje terminale ose një kufi kontribuojnë
  zero. Kur arrihet kufiri, llogariten vetëm shkurtimet e vëzhguara.
  Vlera bosh shënon emërues të papërcaktuar ose madhësi të pamatur.

### Referenca dhe interpretimi

[Matjet e referencës](../../results/reference/environment.json) regjistrojnë
burimin dhe mjedisin. [Përmbledhja CSV](../../results/reference/summary.csv)
jep performancën e matur dhe [CSV-ja e papërpunuar](../../results/reference/raw.csv)
jep provat individuale. Në skenarin me kosto konkurruese, Greedy kthen 6 dhe
kërkimi ekzakt provon 5, që konfirmohet nga verifikuesi i pavarur. Statusi
dhe kufijtë tregojnë nëse ka provë optimaliteti ose vetëm zgjidhje të
gjetura deri në ndërprerje. Kohët dhe matjet e alokimeve në Windows vlejnë
për ngarkesat specifike të eksperimentit. Sjellja asimptotike trajtohet
te [analiza e kompleksitetit](complexity_analysis.md).
