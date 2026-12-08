# Zbulimi i paradokseve të udhëtimit në kohë dhe optimizimi i vijës kohore

[English](README.md) · **Shqip** · [Raporti teknik](docs/sq/raporti.md)

Projekt akademik në Python nga Endri Sojeva. Projekti paraqet ngjarjet dhe marrëdhëniet shkakësore si graf të orientuar. Ai gjen cikle, kontrollon konsistencën me rregulla dhe kërkon një riparim me kosto minimale brenda një katalogu të fundëm ndryshimesh.

Projekti përfshin modelin e grafit, veprime të validuara mbi vijën kohore, dhjetë skenarë ilustrues, pesë notebook-e dhe një ndërfaqe në Streamlit. Një cikël shkakësor mund të jetë konsistent. Te **Zbulimi i paradokseve** mund të shqyrtosh shtigjet e mbyllura që dëshmojnë ciklet dhe provat e konflikteve. Te **Riparimi i vijës kohore** mund të krahasosh algoritmet, të vendosësh kufijtë e kërkimit dhe të shohësh alternativat. Faqet e krahasimit dhe të performancës shfaqin edhe matjet e ruajtura. Shih [metodologjinë](docs/sq/methodology.md) dhe [analizën e kompleksitetit](docs/sq/complexity_analysis.md).

Hap skenarin [**Udhëtime të mbivendosura**](data/examples/overlapping_trips.json) dhe përdor **Provat sipas udhëtimit** për të parë dy shtigje të ndryshme në të njëjtin komponent ciklik. Riparimi ekzakt parandalon një udhëtim me kosto 2 dhe zgjidh të dyja shkeljet.

## Instalimi lokal në Windows

Ekzekuto komandat nga dosja kryesore e projektit në PowerShell, me Python 3.13 x64. Skedari i kufizimeve përcakton versionet e bibliotekave të përdorura për kontrollin e projektit në Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c constraints-win-py313.txt -e '.[dev,ilp]'
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Hap adresën lokale që shfaq Streamlit. Në VS Code, zgjidh interpretuesin nga `.venv` dhe instalo shtesat e rekomanduara Python, Pylance dhe Jupyter. Versionet e tjera të Python të mbështetura nga `pyproject.toml` mund të përdorin të njëjtën komandë instalimi pa opsionin `-c constraints-win-py313.txt`.

Zgjedhësi **Gjuha / Language** në shiritin anësor kalon mes shqipes dhe anglishtes. Skenari aktiv dhe rezultatet ruhen. Shembujt e integruar, shpjegimet e kufizimeve, kontrollet dhe tabelat përshtaten sipas gjuhës së zgjedhur. Fushat JSON, teksti i futur nga përdoruesi dhe skedarët e publikuar të matjeve ruhen në gjuhën dhe formatin burimor.

Përdor opsionin e importimit të vijës kohore në format JSON për të hapur të njëjtin skenar te ndërtuesi i grafit, zbulimi dhe riparimi. Nis nga një [skenar shembull](data/examples/). Fushat `events` dhe `relations` duhet të jenë lista. Kur jepet `event_count`, ai duhet të përputhet me numrin e regjistrimeve të ngjarjeve. Për `required_events` përdor një listë ID-sh, për shembull `["e0"]`. Riparimi ka kufij të veçantë për provat e ndryshimeve, alternativat unike të eksploruara dhe alternativat e kthyera.

Te riparimi mund të përdorësh **Greedy**, **Branch-and-Bound** dhe **Beam Search**. Beam Search mban një numër të konfigurueshëm gjendjesh kandidate për çdo nivel ndryshimi, duke u dhënë përparësi më pak shkeljeve dhe kostos më të ulët të grumbulluar. Rezultati i tij është heuristik. Krahaso të tria metodat me të njëjtin skenar, katalog, mbrojtje dhe kufij për të shqyrtuar rezultatet dhe burimet e matura.

Paneli kryesor tregon skenarin aktiv, ofron lidhje te analiza dhe riparimi dhe hap demonstrimet e referencës. Shfaq rezultatet dhe raportet e shkarkueshme kur analizat për skenarin aktiv janë kryer.

Te faqja **Krahasimi i algoritmeve** mund të ekzekutosh **DFS**, **Tarjan** dhe **Kosaraju** iterativ mbi të njëjtin skenar. Shfaqen medianat e kohës dhe memories nga tri ekzekutime. Dy algoritmet e komponentëve të lidhur fort kontrollohen kundrejt NetworkX. Për DFS kontrollohen prania e ciklit dhe vlefshmëria e shtegut dëshmues. Te faqja **Analiza e performancës** mund të filtrosh dhe shkarkosh matjet e publikuara sipas ngarkesës, algoritmit dhe numrit të ngjarjeve. Matjet e publikuara dhe ato të skenarit aktual paraqiten veçmas.

Te faqja **Ndërtimi i grafit** mund të krijosh një skenar ose të redaktosh një kopje të skenarit aktiv. Ruaj ngjarjet, marrëdhëniet, udhëtimet, ndërhyrjet dhe opsionet e riparimit si regjistrime. Aktivizo katalogun e personalizuar për të përcaktuar çmimet e ndryshimeve. Përdorimi i skenarit e validon draftin dhe e aktivizon për ndërtimin, zbulimin dhe riparimin. Shkarko skenarin JSON për ripërdorim, ose ngarko një skedar ekzistues nga shiriti anësor.

Zbulimi dhe riparimi ofrojnë raporte JSON të shkarkueshme. Raporti i riparimit përmban hyrjen origjinale, algoritmin, katalogun, kufijtë, burimet e matura, provat e shkeljeve, alternativat, kostot e sakta dhe statusin e provës së optimalitetit.

Hap [`intervention_repair.json`](data/examples/intervention_repair.json) për të parë një udhëtim që pengon mbijetesën e paraardhësit. Zbulimi raporton lidhjen në graf dhe parakushtin e deklaruar. Zgjidh një shkelje për të theksuar provat në graf. Shigjeta me pika shënon parakushtin e deklaruar. Krahasimi para dhe pas tregon efektet e ndërhyrjes. Kur hap riparimin nga zbulimi, skenari mbetet aktiv. Me katalogun e shembullit, Branch-and-Bound provon se parandalimi i udhëtimit me kosto 2 është më i lirë se anulimi me kosto 3. Skenarët JSON mund të deklarojnë `interventions` në rend dhe një katalog `repair_edits` me kosto të përcaktuara. Shih [fushat e skenarit dhe shembujt](docs/sq/methodology.md).

Zbulimi dhe riparimi shfaqin kohën e ekzekutimit dhe dy metrika të memories për hyrjen aktive. Riparimi raporton edhe shkurtimin e kërkimit sipas vendimeve të algoritmit ekzakt dhe, për katalogë të vegjël, pjesën e prefikseve të renditura të kapërcyera. Kur kërkimi ndërpritet, shfaqen metrikat e vëzhguara deri te kufiri.

Grafi i vendos çastet e ndryshme nga e majta në të djathtë me hap të barabartë dhe i grupon vertikalisht ngjarjet e të njëjtit çast. Pamja e strukturës shkakësore i grupon sipas lidhshmërisë së grafit. Pamja e konflikteve shfaq ngjarjet e përfshira. Shigjetat me vija të ndërprera shënojnë udhëtimin në kohë, lidhjet e trasha tregojnë shtegun dëshmues të ciklit dhe konturet e kuqe shënojnë ngjarjet në konflikt. Grafi fillestar dhe grafi i riparuar ndajnë të njëjtën vendosje. Katrorët tregojnë ngjarjet e mbrojtura, rombet skajet e lidhjeve të ndryshuara dhe kryqet ngjarjet e hequra në panelin fillestar. Grafet e mëdha paraqiten në faqe me deri në 24 ngjarje dhe 100 lidhje për panel. Zbulimi dhe riparimi analizojnë të gjithë hyrjen.

Aktivizo regjistrimin e pemës së kërkimit për një rast të vogël me Branch-and-Bound. Numrat te nyjat lidhen me vendimet në tabelën poshtë pemës. Për prezantimin përdor [udhëzuesin e demonstrimit](docs/sq/demo_guide.md).

## Notebook-et dhe Kaggle

Përdor mjedisin Python të projektit për skedarët te [`notebooks/`](notebooks/). Notebook-u 01 demonstron operacionet në vijën kohore. Notebook-u 02 shpjegon DFS dhe Tarjan dhe krahason skenarët konsistentë me ata jokonsistentë. Notebook-u 03 demonstron Greedy dhe kërkimin ekzakt, përfshirë rastet pa zgjidhje dhe me kërkim të kufizuar. Notebook-et 04 dhe 05 gjenerojnë tabela dhe figura për krahasimin dhe shkallëzimin. [Notebook-et në Kaggle](https://www.kaggle.com/endrisojeva) përdorin kopje private të fiksuara te commit-e të GitHub. Regjistri i ekzekutimit identifikon kopjen e saktë të burimit. Për krahasime regjistro commit-in e plotë, versionet e bibliotekave dhe vlerat fillestare të gjeneratorit.

## Riprodhimi i matjeve

```powershell
.\.venv\Scripts\python.exe -m experiments.generate_scenarios --size 40 --conflicts 6 --trips 8 --seed 73 --output results/generated.json
.\.venv\Scripts\python.exe -m experiments.benchmark --profile full --repetitions 5 --process-memory --output results/latest
```

Ekzekutoji nga dosja kryesore. Profilet `comparison` dhe `smoke` përdorin ngarkesa më të vogla. [Matjet e referencës](results/reference/) përmbajnë provat individuale, përmbledhjet statistikore, të dhënat për burimin dhe figurat. Git i përjashton përsëritjet e papublikuara. Shih [metodologjinë](docs/sq/methodology.md) dhe [krahasimin para dhe pas optimizimit](docs/sq/optimization_results.md).

[Eksperimenti i zgjeruar i shkallëzimit](docs/sq/scaling_results.md) krahason dy commit-e me grafe të rralla deri në 100 000 ngjarje dhe riparime me konflikte të ndërthurura.

Për të aktivizuar **ILP**, instalo shtesën me `pip install -e '.[dev,ilp]'`.
Te **Unaza me 14 konflikte**, kliko **Krahaso të katër algoritmet**. Tabela
tregon metodën e përdorur, përfshirë rastet kur ILP kalon te Branch-and-Bound.
Shih [vlerësimin final dhe riprodhimin e matjeve](docs/sq/vleresimi_final.md).

## Organizimi i projektit

- [`src/timetravel/`](src/timetravel/) përmban modelin, operacionet me kopjim, zbulimin strukturor dhe logjik, algoritmet e riparimit dhe vizualizimin. Streamlit dhe notebook-et përdorin të njëjtën paketë.
- [`data/examples/`](data/examples/) përmban skenarë sintetikë, ndërsa [`tests/`](tests/) mbulon grafet, rregullat, algoritmet, optimizimin dhe matjet.
- [`experiments/`](experiments/) përmban gjeneratorin e skenarëve dhe programin e matjeve.

Për fazat dhe kriteret e pranimit shih [listën e detyrave të projektit](docs/sq/github_tasks.md). Për një përmbledhje të zbatimit dhe provave shih [raportin teknik](docs/sq/raporti.md).
