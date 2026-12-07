# Eksperimenti i optimizimit

[English](../optimization_results.md) · [Dokumentimi shqip](../../README.sq.md) · [Raporti teknik](raporti.md)

Profili i plotë përdor pesë prova për çdo kombinim ngarkese dhe algoritmi.
Secila palë përdor të njëjtin skenar, të njëjtat vlera fillestare të gjeneratorit,
katalog, kufij kërkimi dhe mjedis Python në Windows. Ekzekutime të veçanta matin
kulmin e alokimeve në Python dhe të memories rezidente. Kohët e njëpasnjëshme
ndryshuan edhe për përshkime me kod identik, prandaj analiza e optimizimit përdor
nëntë palë kohësh pa gjurmim për çdo konfigurim. Secili version ekzekutohet në
një proces të përgatitur paraprakisht. Radha alternohet brenda konfigurimit
dhe madhësia e grupit është e njëjtë për të dyja versionet.

Versioni bazë është `a25252e38a9c19f27a1479d15e04218a85f9f109`, mbi të cilin
vendoset infrastruktura matëse e memories rezidente nga `4fcc239`. Versioni
i optimizuar është `b1f49b39549608be8ff446b0999535f1acbfd26a`. Të dyja versionet
përdorin të njëjtën infrastrukturë matëse. Gjurma diagnostikuese çaktivizohet
gjatë matjes së kohës.

Optimizimi kapërcen ndërtimin e komponentëve të lidhur fort dhe të shtigjeve
dëshmuese për kandidatët jokonsistentë me rregulla të integruara. Kandidatët
e vlefshëm marrin provat e plota. Rregullat e integruara kontrollohen si më parë
dhe rregullat e personalizuara kalojnë nëpër zbulimin e plotë. Emrat e
fushave të ngjarjeve llogariten një herë. Branch-and-Bound ripërdor kufirin
e sipërm deri kur ndryshojnë alternativat e mbajtura.

DFS dhe Tarjan ruajnë përshkimet iterative lineare. Gjeneratori vazhdon të
tërheqë vlera të rastësishme në të njëjtën radhë. Ndryshimet vazhdojnë të
prodhojnë kopje të pavarura të grafit me historikun e tyre. Grafet dhe
raportet nuk mbahen në një cache të përhershëm.

Për ta riprodhuar eksperimentin, përdor dy kopje të burimit në të njëjtën
makinë. Përdor `--profile full --repetitions 5 --process-memory` dhe
`PYTHONHASHSEED=42` në të dyja. Kur vendos infrastrukturën matëse mbi versionin
bazë, regjistro commit-in bazë si SHA të burimit të paketës. Krahaso dosjet nga
rrënja e projektit me komandat vijuese.

```powershell
.\.venv\Scripts\python.exe -m experiments.paired_timing path/to/baseline path/to/optimized results/paired.csv
.\.venv\Scripts\python.exe -m experiments.compare_runs results/before results/after results/comparison --timing results/paired.csv
```

Krahasimi bashkon provat sipas konfigurimit dhe numrit të provës, verifikon
hyrjen dhe cilësimet, dhe kontrollon saktësinë, koston e riparimit, statusin
dhe numëruesit e vendimeve. Për secilin konfigurim llogaritet ndryshimi
mes medianave. Figura përmbledh ndryshimet me një medianë të dytë mes
konfigurimeve. Rezultatet e rasteve individuale shpjegojnë efektet e
madhësisë së hyrjes dhe kufijve.

## Rezultatet e matura

| Algoritmi dhe ngarkesa | Para | Pas | Ulja e kohës | Kontrolli i saktësisë |
| --- | ---: | ---: | ---: | --- |
| DFS, mediana e ngarkesave | — | — | 1,03% | Shtigje dhe kontrolle strukturore identike në profilin e plotë. |
| Tarjan, mediana e ngarkesave | — | — | −0,09% | E njëjta ndarje në komponentë kundrejt NetworkX. |
| Zbulimi, 2 000 ngjarje, p = 0,025, seed 42 | 120,340 ms | 112,988 ms | 6,11% | Të njëjtat rezultate për rregullat dhe strukturën. |
| Greedy, skenari me kosto konkurruese | 3,025 ms | 2,635 ms | 12,88% | Kosto 6, rezultat heuristik. |
| Branch-and-Bound, skenari me kosto konkurruese | 10,284 ms | 9,762 ms | 5,08% | Kosto 5, verifikuesi i pavarur dhe prova ekzakte përputhen. |
| Branch-and-Bound, pesë konflikte | 398,024 ms | 355,088 ms | 10,79% | Kosto 27 me 1 000 prova dhe optimalitet të paprovuar. |

Medianat e uljes së kohës mes konfigurimeve ishin 15,00% për zbulimin, 12,93%
për Greedy dhe 10,70% për Branch-and-Bound. Kodi i DFS dhe Tarjan shërbeu si
referencë për ndryshueshmërinë e matjeve. Mediana e kulmit të alokimeve të
gjurmuara në Python u ul me 0,52% për Greedy dhe 1,18% për Branch-and-Bound.
Ndryshimi median absolut i memories rezidente ishte nën 0,4% për metodat e
matura. Këto mostra përfshijnë koston e interpretuesit dhe të hyrjes dhe
japin pak evidencë për një ulje domethënëse të kulmit rezident.

Të 84 konfigurimet u përputhën në rezultate dhe numërues vendimesh. Secili
version kaloi të 300 kontrollet e zbulimit. Te skenari me kosto konkurruese,
metoda ekzakte bëri 40 prova ndryshimesh, pranoi 21 vija kohore të dallueshme
dhe regjistroi 8 zgjerime ekzakte, 11 shkurtime nga kufiri i kostos dhe 3 nga
dominimi. Konfigurimi me pesë konflikte pranoi 380 vija kohore të dallueshme
deri në kufirin e provave. Këta numra vlejnë për katalogët dhe kufijtë e matur.

Shih [provat bazë](../../results/reference/baseline_raw.csv),
[provat e optimizuara](../../results/reference/raw.csv),
[kohët e çiftuara](../../results/reference/paired_timing.csv),
[krahasimin në CSV](../../results/reference/comparison.csv)
dhe [figurën krahasuese](../../results/reference/figures/optimization_comparison.png).
