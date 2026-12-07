# Eksperimenti i zgjeruar i shkallëzimit

**Shqip** · [English](../scaling_results.md)

Krahasimi përdor tri prova për skenar, të njëjtën makinë, të njëjtat biblioteka
dhe të njëjtat hyrje. Versioni bazë është `5851ae7`, ndërsa versioni me
përmirësimet është `a21aa58`. Të dyja matjet përdorin programin e
eksperimentit nga commit-i `7cc369b`. [Mjedisi bazë](../../results/scaling/baseline/environment.json) ·
[Mjedisi i versionit të përmirësuar](../../results/scaling/current/environment.json)

## Skenarët dhe verifikimi

- **Zbulimi.** Grafet e rralla me 2 000 deri në 100 000 ngjarje përdorin
  lidhje përpara me hapa 1, 2 dhe 5, tetë lidhje prapa në kohë dhe tetë
  konflikte të gjendjes për graf. Kontrollohen shtigjet e DFS, komponentët
  e Tarjan kundrejt NetworkX dhe shkeljet e detektorit kundrejt rasteve të
  vendosura paraprakisht. Matja mbulon zbulimin bazë. Pamja e provave
  për secilin udhëtim ka përpunim të veçantë.
- **Riparimi.** Dy raste demonstrimi dhe tri unaza me konflikte të ndërthurura
  përdorin të njëjtin katalog, deri në 800 prova ndryshimesh, 20 sekonda
  kërkim dhe një alternativë për kthim në të dyja versionet. Kur unaza ka
  numër çift ngjarjesh, çiftet e veçuara kërkojnë heqjen e të paktën
  gjysmës së ngjarjeve. Heqja e çdo ngjarjeje të dytë e arrin këtë minimum.
  Për katalogë deri në gjashtë ndryshime përdoret edhe kërkimi shterues.
- **Burimet.** Koha përjashton ndërtimin e grafit. Alokimet Python maten në
  një ripërsëritje të gjurmuar, ndërsa memoria rezidente matet në një proces
  të veçantë dhe përfshin nisjen e procesit dhe hyrjen. Versionet u
  matën fillimisht në grupe të ndara për memorien dhe numëruesit e kërkimit.
  Për krahasimin e kohës u përdorën procese të ngrohura dhe tri palë
  ekzekutimesh të alternuara.

## Rezultatet e matura

Secili version kaloi 36 kontrolle zbulimi. Detektori i plotë gjeti 96 shkelje
të vendosura paraprakisht në provat e përsëritura, pa alarme të rreme dhe pa
shkelje të humbura. Kohët janë mediana të matjeve të çiftuara. Dy kolonat
e memories i përkasin versionit të përmirësuar.

| Ngjarje | Lidhje | Versioni bazë (ms) | Versioni i përmirësuar (ms) | Kulmi Python (MiB) | Kulmi rezident (MiB) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 000 | 6 000 | 26,44 | 27,49 | 0,44 | 40,89 |
| 10 000 | 30 000 | 146,03 | 140,09 | 2,43 | 56,29 |
| 50 000 | 150 000 | 719,62 | 778,19 | 13,84 | 144,46 |
| 100 000 | 300 000 | 1 724,99 | 1 754,20 | 27,63 | 253,70 |

Koha e zbulimit ndryshon sipas madhësisë dhe provës. Përmirësimi më i qartë
shihet te numri i ndryshimeve që provon kërkimi i riparimit.

| Skenari i riparimit | Prova në versionin bazë | Prova në versionin e përmirësuar | Rezultati i versionit të përmirësuar |
| --- | ---: | ---: | --- |
| Krahasimi i kostove | 40 | 23 | Minimumi 5 u provua në 3 nga 3 prova. |
| Udhëtime të mbivendosura | 8 | 8 | Minimumi 2 u provua në 3 nga 3 prova. |
| Unaza me 6 konflikte | 162 | 76 | Minimumi 3 u provua në 3 nga 3 prova. |
| Unaza me 10 konflikte | 800 | 602 | Minimumi 5 u provua në 3 nga 3 prova. Versioni bazë nuk gjeti zgjidhje brenda buxhetit. |
| Unaza me 14 konflikte | 800 | 800 | U provua kufiri i poshtëm 7. Buxheti u shterua para se të gjendej një riparim i vlefshëm. |

## Riprodhimi

Komandat për të matur të dy versionet nga commit-et e fiksuara janë te [udhëzimi i riprodhimit](../scaling_results.md#reproduction-on-windows).
Në Streamlit, rezultatet janë te **Analiza e performancës → Eksperimenti i zgjeruar i shkallëzimit**.

[CSV i versionit bazë](../../results/scaling/baseline/raw.csv) ·
[CSV i versionit të përmirësuar](../../results/scaling/current/raw.csv) ·
[Përmbledhjet e versionit të përmirësuar](../../results/scaling/current/summary.csv) ·
[Kohët e çiftuara](../../results/scaling/paired_timing.csv)
