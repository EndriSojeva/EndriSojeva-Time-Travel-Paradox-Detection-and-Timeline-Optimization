# Raport teknik i projektit

**Zbulimi i paradokseve të udhëtimit në kohë dhe optimizimi i vijës kohore**

**Autor i projektit** Endri Sojeva

[Dokumentimi shqip](../../README.sq.md) · [English project documentation](../../README.md)

## Përmbledhje

Projekti modelon një histori si graf të orientuar, kontrollon një sekuencë
udhëtimesh dhe shpjegon çdo konflikt me ngjarjet dhe varësitë përgjegjëse.
Kur ka kundërthënie, kthen plane ndryshimesh dhe vija kohore të validuara
me kostot përkatëse. Branch-and-Bound provon koston minimale kur kërkimi
përfundon brenda katalogut dhe rregullave të skenarit. Streamlit paraqet
modelin, provat, alternativat dhe matjet në shqip ose anglisht.
[Kodi i paketës](../../src/timetravel/) · [Aplikacioni](../../app.py)

## Kërkesat akademike dhe provat

| Kërkesa | Si është zbatuar dhe ku tregohet |
| --- | --- |
| 1. Paraqit ngjarjet dhe varësitë si graf. | Çdo ngjarje është një nyjë me ID. Lidhjet drejtohen nga shkaku te pasoja. Shih grafet në ndërtues ose notebook-un e parë. [Modeli i grafit](../../src/timetravel/graph.py) · [Notebook 01](../../notebooks/01_Graph_Representation.ipynb) |
| 2. Paraqit marrëdhëniet shkakësore. | Modeli dallon lidhjet shkakësore nga udhëtimet drejt së kaluarës. Ngjarjet mund të mbajnë kohë, vendndodhje, entitete, gjendje, status, rëndësi dhe kosto. [Modeli i të dhënave](../../src/timetravel/models.py) · [Metodologjia](methodology.md) |
| 3. Zbulo ciklet dhe kundërthëniet. | Analiza strukturore gjen ciklet. Rregullat kontrollojnë gjendjet e papajtueshme, varësitë, udhëtimet aktive dhe parakushtet. [Zbulimi](../../src/timetravel/detection.py) · [Kufizimet](../../src/timetravel/constraints.py) |
| 4. Kontrollo vlefshmërinë e sekuencës së udhëtimeve. | Skenari ruan udhëtimet dhe zbaton ndërhyrjet sipas rendit të deklaruar. Zbulimi kontrollon faktet pas ndërhyrjes dhe raporton konsistencën. [Ngarkimi i skenarëve](../../src/timetravel/scenarios.py) · [Shembulli i ndërhyrjes](../../data/examples/intervention_repair.json) |
| 5. Identifiko ngjarjet përgjegjëse. | Raporti i shkeljes jep rregullin, ID-të, lidhjet dhe parakushtin kur ekziston. Zgjedhja e shkeljes në Streamlit thekson provat në graf. [Raportimi](../../src/timetravel/reporting.py) · [Paradoksi i gjyshit](../../data/examples/grandfather_paradox.json) |
| 6. Gjej vija kohore alternative të vlefshme. | Riparimi rivlerëson kandidatët dhe kthen alternativa të dallueshme me grafe të pavarura. Mund të kufizosh sa alternativa eksplorohen dhe sa kthehen. [Riparimi](../../src/timetravel/repair.py) · [Notebook 03](../../notebooks/03_Timeline_Repair.ipynb) |
| 7. Minimizo koston totale. | Branch-and-Bound kërkon mbi një katalog të fundëm me kosto jonegative. Kostoja dhe statusi i optimalitetit shfaqen për çdo rezultat. [Riparimi](../../src/timetravel/repair.py) · [Testet e riparimit](../../tests/test_repair.py) |
| 8. Krahaso disa qasje. | Krahasimi strukturor ekzekuton DFS, Tarjan dhe Kosaraju. Riparimi krahason Greedy, Beam Search, Branch-and-Bound dhe ILP me të njëjtat hyrje e kufij dhe regjistron metodën e përdorur. [Algoritmet](../../src/timetravel/algorithms/) · [Vlerësimi final](vleresimi_final.md) |
| 9. Analizo kohën dhe hapësirën. | Analiza jep kufijtë e përshkimit, validimit dhe kërkimit. Matjet japin kohën, kulmin e alokimeve Python dhe kulmin rezident të procesit. [Kompleksiteti](complexity_analysis.md) · [Metodologjia e matjeve](methodology.md#vlerësimi-eksperimental) |
| 10. Testo skenarë gjithnjë e më kompleksë. | Zbulimi u mat deri në 1 000 000 ngjarje në një graf të rrallë. Branch-and-Bound provoi koston 5 pas 602 provash në unazën me 10 konflikte. ILP provoi koston 7 në unazën me 14 konflikte. [Matjet e zgjeruara](scaling_results.md) · [Vlerësimi final](vleresimi_final.md) |

## Hyrjet dhe daljet e profesorit

| Hyrja | Ku deklarohet |
| --- | --- |
| Numri i ngjarjeve dhe koha | `events`, `time` dhe `event_count` opsional, që kontrollohet kundrejt listës. |
| Varësitë dhe udhëtimet | `relations`, `travel_actions` dhe `interventions` në skenar. |
| Entitetet dhe kostot | `entities`, `modification_cost` dhe tarifat e katalogut `repair_edits`. |
| Kufizimet | `prerequisites`, `required_events`, `cycle_policy` dhe `no_double_presence`. |
| Kufiri i alternativave | **Maksimumi i alternativave të eksploruara** në riparim. Ruhet te `repair.configuration.limits.max_explored_alternatives`. |

| Pikat e detyrës | Ku shihet prova |
| --- | --- |
| 1–4. Konsistenca, paradokset, ngjarjet dhe prova shkakësore | **Zbulimi i paradokseve** dhe `detection.consistent`, `cycles`, `violations`, `travel_evidence` në eksport. |
| 5–6. Vija e riparuar dhe kostoja totale | Grafi pas riparimit, lista e ndryshimeve dhe `repair.alternatives[].cost` në raport. |
| 7 dhe 13. Vijat e eksploruara dhe provat e ndryshimeve | `repair.counters.alternatives_explored` dhe `candidates_explored` paraqiten veçmas. |
| 8, 9, 15 dhe 16. Koha dhe memoria | Te `detection.measurement` dhe `repair.measurement` ruhen koha, alokimet e gjurmuara Python dhe kulmi rezident kur matet. |
| 11. Zbulimet e sakta | CSV-të e eksperimentit japin `correctly_detected_paradoxes`, `false_positive_paradoxes` dhe `missed_paradoxes` për raste me përgjigje të njohura. |
| 12. Numri i ngjarjeve | `events_analyzed` në raport dhe `events` në matjet e shkallëzimit. |
| 14. Kostoja minimale | `repair.minimum_cost` dhe `minimum_cost_proven`. Kur kërkimi kufizohet, kontrollo edhe `cost_lower_bound` dhe `cost_upper_bound`. |
| 17. Shkallëzimi | **Analiza e performancës** dhe matjet e publikuara për madhësi të ndryshme. |
| 18. Hapësira e shkurtuar | `exact_prefix_discard_share_pct` për vendimet ekzakte dhe `raw_prefix_space_pruned_pct` për hapësirën e plotë të prefikseve kur katalogu është i vogël. |

Pika 10 e listës së daljeve është titulli i metrikave. [Kodi i raportimit](../../src/timetravel/reporting.py) · [CSV-të e shkallëzimit](../../results/scaling/current/raw.csv)

## Rastet kryesore

- **Cikël i vlefshëm.** Te `consistent_loop.json`, një udhëtim krijon një shteg të mbyllur dhe pohimet e ngjarjeve mbeten të pajtueshme. Ky rast demonstron dallimin mes strukturës së grafit dhe rezultatit të validimit. [Skenari](../../data/examples/consistent_loop.json)
- **Paradoksi i gjyshit.** Te `grandfather_paradox.json`, mbijetesa e paraardhësit figuron e parandaluar, ndërsa lindja dhe nisja e udhëtarit figurojnë të ndodhura. Raporti identifikon ciklin, varësinë e shkelur dhe parakushtin që udhëtari të ekzistojë. [Skenari](../../data/examples/grandfather_paradox.json)
- **Ndërhyrje e kthyeshme.** Te `intervention_repair.json`, efekti i udhëtimit zbatohet mbi gjendjen e paraardhësit. Kur udhëtimi parandalohet, gjendja fillestare rikthehet dhe vija kohore rivlerësohet. Parandalimi kushton 2 dhe anulimi 3. [Skenari](../../data/examples/intervention_repair.json)
- **Kosto konkurruese.** Te `repair_tradeoff.json`, me një alternativë të kthyer, Greedy gjen kosto 6. Beam Search me gjerësi 4 gjen kosto 5 si rezultat heuristik. Branch-and-Bound provon koston 5 në katalogun e shembullit. [Skenari](../../data/examples/repair_tradeoff.json) · [Testet e riparimit](../../tests/test_repair.py)

## Matjet dhe interpretimi

Eksperimenti i referencës ruan 420 prova individuale. Secili version në
krahasimin para dhe pas optimizimit kaloi 300 kontrolle zbulimi. Në versionin
e optimizuar u regjistruan 55 zbulime të sakta të shkeljeve, pa zbulime të
rreme ose shkelje të humbura në rastet e matura. Grafet e referencës arritën
2 000 ngjarje dhe 49 990 lidhje. Krahasimi i çiftuar gjeti ulje mediane të
kohës 15,00% për zbulimin, 12,93% për Greedy dhe 10,70% për Branch-and-Bound.
Matjet janë të versionit `b1f49b39549608be8ff446b0999535f1acbfd26a` kundrejt
versionit bazë të dokumentuar. Beam Search dhe Kosaraju mund të maten në
krahasimin për skenarin aktiv në Streamlit. [Matjet individuale](../../results/reference/raw.csv) ·
[Mjedisi i matjeve](../../results/reference/environment.json) · [Analiza e optimizimit](optimization_results.md)

Një eksperiment i veçantë shtrin zbulimin në grafe të rralla deri në 100 000
ngjarje dhe krahason riparimin në konflikte të ndërthurura. [Eksperimenti i zgjeruar i shkallëzimit](scaling_results.md)

DFS, Tarjan dhe Kosaraju kanë kohë *O(V + E)* për përshkimin strukturor,
ku *V* janë nyjat dhe *E* lidhjet. Kostoja e kërkimit ekzakt mund të rritet
me shpejtësi me madhësinë e katalogut. Shkurtimi nga kufiri i kostos dhe
nga dominimi ul numrin e degëve të shqyrtuara. Te skenari me pesë konflikte,
kërkimi arriti 1 000 prova dhe gjeti koston 27 me optimalitet të paprovuar.
Kjo është arsyeja pse raporti i riparimit jep veçmas koston, numrin e
provave, alternativat e eksploruara, shkurtimet dhe statusin e provës.
[Kompleksiteti](complexity_analysis.md) · [Rezultatet e optimizimit](optimization_results.md)

## Provë e punuar dhe kufijtë

Te **Udhëtime të mbivendosura**, udhëtimi A pengon hapjen e arkivit, ndërsa
të dyja nisjet figurojnë të kryera dhe varen nga hapja. **Provat sipas
udhëtimit** tregojnë një shteg për secilin udhëtim dhe lidhjen e shkelur.
Heqja e dy varësive në katalog kushton 3 + 3 = 6. Parandalimi i udhëtimit A
kushton 2, rikthen hapjen dhe i plotëson të dyja varësitë. Çdo riparim
duhet të përdorë të paktën një ndryshim dhe tarifa më e ulët në katalog
është 2. Kjo provon minimumin për rastin. [Skenari](../../data/examples/overlapping_trips.json)

Nëse kërkimi ndërpritet, kufiri i poshtëm vlen për çdo plan të mundshëm
brenda katalogut. Kufiri i sipërm shfaqet kur sistemi ka gjetur një plan
të vlefshëm. Dy efektet mbi të njëjtën fushë zbatohen sipas rendit të
deklaruar në skenar. ILP trajton heqjet e ngjarjeve pa lidhje dhe me
kosto të plota, ndërsa skenarët me varësi nga rendi kalojnë te
Branch-and-Bound. [Vlerësimi final](vleresimi_final.md)

## Rendi i demonstrimit

1. Hap `consistent_loop.json` dhe shpjego drejtimin e lidhjeve dhe kuptimin e një cikli konsistent.
2. Kalo te `grandfather_paradox.json` dhe zgjidh një shkelje për të treguar ngjarjet, lidhjen përgjegjëse dhe parakushtin.
3. Hap `intervention_repair.json`, shfaq gjendjet para dhe pas ndërhyrjes dhe ekzekuto riparimin.
4. Krahaso Greedy, Beam Search dhe Branch-and-Bound te `repair_tradeoff.json`. Te pema e kërkimit trego një degë të shkurtuar dhe arsyen.
5. Te faqja **Analiza e performancës** filtro matjet sipas numrit të ngjarjeve dhe shpjego dy metrikat e memories dhe kufijtë e eksperimentit. [Udhëzuesi i demonstrimit](demo_guide.md)

## Përfundim

Projekti demonstron zinxhirin nga hyrja e skenarit deri te analiza e grafit,
raportimi i provave dhe riparimi me alternativa të validuara. Përfundimet
mbështeten në rregullat e deklaruara dhe në ndryshimet që lejon katalogu i
skenarit. Prova e kostos minimale paraqitet për kërkimet ekzakte që e
përfundojnë atë provë. Kjo e bën të mundur të shpjegohet gjatë mbrojtjes se
cilat pohime rrjedhin nga modeli, cilat nga prova dhe cilat nga matjet.
[Metodologjia](methodology.md) · [Dokumentimi dhe instalimi](../../README.sq.md)
