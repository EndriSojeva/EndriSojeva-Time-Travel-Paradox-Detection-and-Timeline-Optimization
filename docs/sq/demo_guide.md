# Demonstrimi akademik

[English](../demo_guide.md) · [Dokumentimi shqip](../../README.sq.md) · [Raporti teknik](raporti.md)

Ndiq [instalimin lokal](../../README.sq.md) dhe nise Streamlit nga dosja kryesore e projektit. Mbaji gati [figurat e referencës](../../results/reference/figures/) dhe [notebook-un e riparimit](../../notebooks/03_Timeline_Repair.ipynb).

| Pjesa | Çfarë demonstrohet | Prova |
| --- | --- | --- |
| Modeli i vijës kohore | Te faqja **Ndërtimi i grafit** hap `consistent_loop.json`. Shpjego drejtimin e lidhjeve shkakësore dhe shigjetën e ndërprerë për udhëtimin pas në kohë. | Pamja kronologjike dhe hollësitë e ngjarjeve. |
| Zbulimi | Krahaso ciklin konsistent me `grandfather_paradox.json`. Për çdo kundërthënie identifiko ciklin, rregullin dhe ID-të e ngjarjeve. | Shtegu i mbyllur nga DFS, komponentët nga Tarjan dhe shkeljet e rregullave. |
| Udhëtimet e mbivendosura | Hap [`overlapping_trips.json`](../../data/examples/overlapping_trips.json). Te **Provat sipas udhëtimit**, zgjidh me radhë të dyja udhëtimet. Pastaj ekzekuto Branch-and-Bound. | Dy shtigje në të njëjtin komponent dhe një ndryshim me kosto 2 që zgjidh të dyja shkeljet. Me katalogun e kufizuar te heqja e dy varësive të prekura, kostoja është 6. |
| Optimizimi | Te riparimi hap `repair_tradeoff.json`. Krahaso Greedy dhe Branch-and-Bound duke kërkuar një alternativë. | Greedy gjen kosto 6. Kërkimi ekzakt provon koston 5 brenda katalogut. |
| ILP | Hap `conflict_ring_14.json`, vendos 800 prova dhe kliko **Krahaso të katër algoritmet**. | ILP provon koston 7. Grafi i riparuar rivlerësohet nga i njëjti detektor. |
| Pema e kërkimit | Aktivizo regjistrimin e pemës dhe nis kërkimin ekzakt. Shpjego kufirin e poshtëm, kufirin e sipërm të dhënë nga një zgjidhje e vlefshme dhe një vendim shkurtimi nga tabela. | Nyjat e regjistruara dhe numëruesit e kërkimit. |
| Kufijtë | Lejo një provë ndryshimi dhe dy alternativa për kthim te `contradictory_timeline.json`. Pastaj mbroji të dy raportimet dhe rikthe kufirin e provave. | Kufijtë e barabartë provojnë minimumin para përfundimit të kërkimit të alternativave. Katalogu i mbrojtur s'ka riparim. |
| Vlerësimi | Hap krahasimin e algoritmeve dhe analizën e performancës. Shpjego ndryshueshmërinë e kohës dhe të dyja matjet e memories. | CSV-të e publikuara, të dhënat e mjedisit dhe kontrollet e pavarura në katalogë të vegjël. |
| Riprodhimi | Trego commit-in e versionit në GitHub dhe kopjen e burimit të notebook-ut. Shpjego vlerat fillestare të gjeneratorit, kufijtë dhe përsëritjet. | Kodi i versionuar, testet dhe [metodologjia](methodology.md). |

Prova e kërkimit ekzakt vlen për rregullat, katalogun e ndryshimeve dhe modelin e kostos që u përdorën. Eksperimenti me kufi kandidatësh tregon pse një ndërprerje kërkon status të posaçëm. Për dorëzim përdor kodin e publikuar, figurat dhe notebook-et e testuara.
