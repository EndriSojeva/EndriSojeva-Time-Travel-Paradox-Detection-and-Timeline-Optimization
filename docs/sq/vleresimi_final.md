# Optimizimi dhe vlerësimi final

**Shqip** · [English](../final_evaluation.md) · [Raporti teknik](raporti.md)

## Riparimi ekzakt me ILP

ILP përdor një ndryshore binare për çdo ngjarje që mund të hiqet dhe
minimizon shumën e kostove të heqjes. Kur dy ngjarje japin vlera të
papajtueshme për të njëjtin fakt, të paktën njëra duhet të hiqet. Ngjarjet
e mbrojtura mbeten në vijën kohore. Riparimi zbatohet me operacionet e
projektit dhe kontrollohet sërish nga detektori.

Te [unaza me 14 konflikte](../../data/examples/conflict_ring_14.json),
shtatë konflikte në çifte të veçuara kërkojnë të paktën shtatë heqje.
Heqja e çdo ngjarjeje të dytë i zgjidh të 14 konfliktet dhe kushton 7.
Kjo jep një provë të pavarur të minimumit që kontrollon zgjidhjen e ILP-së.

Modeli ILP mbulon katalogë me heqje të pavarura, pa lidhje ose ndërhyrje,
me tarifa të plota dhe një alternativë të kërkuar. Për katalogë jashtë
këtij modeli, ose kur zgjidhësi nuk mund të japë një rezultat të
verifikueshëm, projekti përdor Branch-and-Bound dhe regjistron metodën
e përdorur në `method_used`.

## Rregullat shtesë

Te cilësimet e skenarit, **Kontrollo praninë e dyfishtë** gjen raste kur
i njëjti entitet figuron i pranishëm në vende të ndryshme në të njëjtën
kohë. **Politika e cikleve** lejon zbatimin e rregullave të zakonshme mbi
ciklet ose ndalimin e të gjitha cikleve. Të dyja kontrollet aktivizohen
për skenarin përkatës dhe mund të deklarohen në JSON.

## Matjet e zbulimit

Detektori ripërdor validimin fillestar dhe kontrollon pohimet e gjendjes
vetëm te ngjarjet që i përmbajnë. Në profilin me 20 000 ngjarje, thirrjet
e `get_event` ranë nga **40 000 në 20 016**. Në grafin me **200 000 ngjarje
dhe 600 000 lidhje**, mediana e zbulimit të plotë ishte **3,988 s** në
versionin bazë dhe **2,931 s** në versionin e përmirësuar. Të dyja versionet
gjetën ciklet dhe shkeljet e vendosura paraprakisht në tri prova. Koha për
provat sipas udhëtimit u mat veçmas. Kohët vlejnë për këto ekzekutime
në të njëjtën makinë.

Në një provë të veçantë me zinxhir të rrallë, detektori përpunoi **1 000 000
ngjarje dhe 1 000 007 lidhje** për **13,342 s**. Procesi arriti kulm rezident
**1 536,57 MiB**. U gjetën tetë shkeljet dhe tetë komponentët ciklikë të
vendosur paraprakisht, pa alarme të rreme dhe pa raste të humbura.
[Prova me një milion ngjarje](../../results/final/detection-million.json)

## Krahasimi i katër zgjidhësve

Tabela jep medianat e tri provave mbi unazën me 14 konflikte. Të katër
metodat kishin 800 prova ndryshimesh, 20 sekonda dhe një alternativë.

| Metoda | Kosto e vlefshme | Kufiri i poshtëm | Prova ndryshimesh | Koha mediane (ms) |
| --- | ---: | ---: | ---: | ---: |
| Greedy | 7 | — | 77 | 45,5 |
| Beam Search | 7 | — | 368 | 180,3 |
| Branch-and-Bound | — | 7 | 800 | 564,5 |
| ILP | 7 | 7 | 7 | 18,2 |

Matjet përfshijnë edhe një provë me afat zero dhe një rast me ndërhyrje të
renditura ku kërkesa për ILP përdor Branch-and-Bound.

Te **Analiza e performancës → Riparimi**, grupi i zgjeruar mat katër
metodat për secilin rast dhe përfshin skenarë me 50, 100 dhe 200 ngjarje.
Skenarët e mëdhenj kanë edhe ngjarje konteksti jashtë katalogut të
ndryshimeve. Kjo lejon të dallosh madhësinë e grafit nga numri i
ndryshimeve të mundshme. [Matjet](../../results/final/repair-performance.json)

[Matjet bazë](../../results/final/detection-baseline.json) ·
[Matjet e përmirësuara](../../results/final/detection-current.json) ·
[Krahasimi i katër metodave](../../results/final/repair.json)

Komandat e riprodhimit janë te [udhëzuesi i eksperimentit](../final_evaluation.md#reproduction).
Në Streamlit, hap **Unaza me 14 konflikte** te **Riparimi i vijës kohore** dhe
kliko **Krahaso të katër algoritmet**. Numri i provave të ILP-së tregon
ndryshimet e kontrolluara gjatë zbatimit të planit. Zgjidhësi kryen
kërkimin e vet mbi modelin binar.
