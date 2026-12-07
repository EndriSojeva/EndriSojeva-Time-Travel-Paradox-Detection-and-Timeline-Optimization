# Demonstrimi akademik

[English](../demo_guide.md) · [Dokumentimi shqip](../../README.sq.md) · [Raporti teknik](raporti.md)

Ndiq [instalimin lokal](../../README.sq.md) dhe nise Streamlit nga dosja kryesore e projektit. Mbaji gati [figurat e referencës](../../results/reference/figures/) dhe [notebook-un e riparimit](../../notebooks/03_Timeline_Repair.ipynb).

| Pjesa | Çfarë demonstrohet | Prova |
| --- | --- | --- |
| Modeli i vijës kohore | Te faqja **Ndërtimi i grafit** hap `consistent_loop.json`. Shpjego drejtimin e lidhjeve shkakësore dhe shigjetën e ndërprerë për udhëtimin pas në kohë. | Pamja kronologjike dhe hollësitë e ngjarjeve. |
| Zbulimi | Krahaso ciklin konsistent me `grandfather_paradox.json`. Për çdo kundërthënie identifiko ciklin, rregullin dhe ID-të e ngjarjeve. | Shtegu i mbyllur nga DFS, komponentët nga Tarjan dhe shkeljet e rregullave. |
| Optimizimi | Te riparimi hap `repair_tradeoff.json`. Krahaso Greedy dhe Branch-and-Bound duke kërkuar një alternativë. | Greedy gjen kosto 6. Kërkimi ekzakt provon koston 5 brenda katalogut. |
| Pema e kërkimit | Aktivizo regjistrimin e pemës dhe nis kërkimin ekzakt. Shpjego kufirin e poshtëm, kufirin e sipërm të dhënë nga një zgjidhje e vlefshme dhe një vendim shkurtimi nga tabela. | Nyjat e regjistruara dhe numëruesit e kërkimit. |
| Kufijtë | Përsërite me një provë të vetme ndryshimi për `contradictory_timeline.json`. Pastaj mbroji të dy raportimet dhe rikthe kufirin e provave. | Në rastin e parë gjendet një riparim i vlefshëm pa provë optimaliteti. Në të dytin katalogu i mbrojtur s'ka riparim. |
| Vlerësimi | Hap krahasimin e algoritmeve dhe analizën e performancës. Shpjego ndryshueshmërinë e kohës dhe të dyja matjet e memories. | CSV-të e publikuara, të dhënat e mjedisit dhe kontrollet e pavarura në katalogë të vegjël. |
| Riprodhimi | Trego commit-in e versionit në GitHub dhe kopjen e burimit të notebook-ut. Shpjego vlerat fillestare të gjeneratorit, kufijtë dhe përsëritjet. | Kodi i versionuar, testet dhe [metodologjia](methodology.md). |

Prova e kërkimit ekzakt vlen për rregullat, katalogun e ndryshimeve dhe modelin e kostos që u përdorën. Eksperimenti me kufi kandidatësh tregon pse një ndërprerje kërkon status të posaçëm. Për dorëzim përdor kodin e publikuar, figurat dhe notebook-et e testuara.
