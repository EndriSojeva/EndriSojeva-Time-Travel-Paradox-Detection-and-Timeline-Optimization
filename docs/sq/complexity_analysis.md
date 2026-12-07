# Analiza e kompleksitetit

[English](../complexity_analysis.md) · [Dokumentimi shqip](../../README.sq.md) · [Raporti teknik](raporti.md)

Le të jetë *V* numri i ngjarjeve dhe *E* numri i lidhjeve shkakësore. Ndërtimi
dhe ruajtja e grafit kërkojnë hapësirë *O(V + E)* dhe kohë të pritshme
*O(V + E)*, me supozimin se llogaritja e hash-it të identifikuesit merr kohë konstante.

DFS viziton çdo nyjë dhe shqyrton çdo lidhje dalëse më së shumti një herë. Indeksi
i shtegut aktiv gjen fillimin e ciklit në kohë të pritshme konstante. Ndërtimi i
shtegut dëshmues merr *O(V)* në rastin më të keq. Tarjan iterativ viziton çdo nyjë
dhe lidhje një herë. Çdo nyjë futet dhe nxirret një herë nga stiva. Secili algoritëm
kërkon kohë *O(V + E)* dhe hapësirë ndihmëse *O(V)* përtej grafit hyrës.
Ndarja në komponentë të lidhur fort dhe shtigjet dëshmuese zënë *O(V)* hapësirë
të daljes. Gjetja e një shtegu për çdo komponent ciklik ruan këta kufij sepse
komponentët janë të veçuar dhe DFS zgjeron vetëm nyjat e komponentit aktiv.
Gjatë këtij kalimi, lidhjet që dalin nga komponenti shqyrtohen më së shumti një
herë. Enumerimi i të gjitha cikleve të thjeshta mund të prodhojë dalje eksponenciale.

Pamja sipas udhëtimit kryen një kërkim të shtegut më të shkurtër për çdo
udhëtim ciklik kur përgatit grafet ose provat në JSON. Për *T* udhëtime
të tilla, koha shtesë e kërkimit është deri në *O(T(V + E))*, plus
indeksimi dhe paraqitja e shkeljeve të lidhura. Zbulimi bazë dhe kërkimi i
riparimit ruajnë kufijtë e përshkimit.

Le të jenë *S* numri i efekteve të deklaruara mbi entitetet, *A* numri i udhëtimeve
të regjistruara dhe *R* numri i parakushteve të shprehura plus ID-të e detyrueshme.
Validimi dhe rregullat e integruara marrin kohë të pritshme *O(V + E + S + A + R)*,
me hash në kohë konstante dhe tekst me madhësi të kufizuar. Për metatëdhëna dhe
raporte me gjatësi të ndryshueshme, shto kohën në përpjesëtim me madhësinë e tyre.
Indeksi i pohimeve kërkon *O(S)* hapësirë. Gjendjet dhe të dhënat strukturore të
punës kërkojnë *O(V)*. Shkeljet mund të shtojnë *O(E + S + A + R)* hapësirë në
dalje. Rregullat e personalizuara mund të kenë kufij të tjerë.

## Kërkimi i riparimeve

Le të jenë *M* numri i hyrjeve të dallueshme në katalog, *K* kufiri i rezultateve
dhe *D ≤ M* thellësia maksimale e arritur. Greedy bën deri në *M(M+1)/2* prova.
Branch-and-Bound mund të shqyrtojë deri në *P(M) = Σ(d=0..M) M!/(M−d)!*
prefikse të renditura para shkurtimit, ruajtjes së rezultateve të ndërmjetme ose
kufizimit të burimeve. Çdo kalim i vlefshëm kopjon grafin, ndërton çelësin që
identifikon vijën kohore dhe kontrollon kufizimet. Kur ka ndërhyrje të deklaruara,
ai rikthen gjendjen fillestare të ruajtur dhe riaplikon efektet aktive sipas
radhës. Koha shtesë rritet në përpjesëtim me numrin dhe madhësinë e regjistrimeve
të efekteve dhe të gjendjes fillestare. Kopjet e grafit i mbajnë të dy grupet
e regjistrimeve. Çelësi përfshin gjendjen fillestare të ngjarjeve të prekura,
sepse gjendjet që duken të barasvlershme mund të ndryshojnë kur tërhiqet një
udhëtim. Për kandidatët e refuzuar nga rregullat e integruara, mund të
kapërcehet ndërtimi i komponentëve dhe i shtigjeve dëshmuese.

Futja ose heqja e një hyrjeje në grumbullin me përparësi kushton *O(log F)*
krahasime të renditjes kur kufiri i kërkimit ka madhësi *F*. Kufiri i kostos
ripërdoret deri kur ndryshojnë zgjidhjet e mbajtura, përditësim që mund të
shqyrtojë deri në *K* renditje. Prefikset me të njëjtën kosto mbeten të
pranueshme për të zgjidhur barazimet dhe për të gjetur alternativa. Kur Greedy
gjen një zgjidhje, kostoja e saj shërben si kufi i sipërm. Optimaliteti global
mbetet i paprovuar për rezultatin e Greedy.

Në tabelë përdoren madhësitë kulmore të ekzekutimit. Duhet numëruar edhe
hapësira për të dhënat e grafit dhe të rregullave brenda strukturave mbajtëse.

| Simboli | Hapësira e përfaqësuar |
| --- | --- |
| *G* | Një graf, metatëdhënat dhe hapësira e kopjimit, përfshirë strukturat e fqinjësisë në NetworkX, pohimet e gjendjes, udhëtimet dhe historikun e trashëguar. Kur historiku ka deri në *J* hyrje dhe ngarkesë të përgjithshme *W*, përfshirë lidhjet e hequra në kaskadë, hapësira është *O(V + E + S + A + J + W)* për grafe standarde. |
| *Q* | Një çelës me ngjarje, lidhje, udhëtime dhe pohime të gjendjes. Për të dhënat standarde është *O(V + E + S + A)*. Identitetet për rregulla të personalizuara mbajnë edhe një shteg të renditur me gjatësi deri në *D*. |
| *B* | Një raport zbulimi, deri në *O(V + E + S + A + R)* plus teksti me gjatësi të ndryshueshme. Kandidatët jokonsistentë me rregulla të integruara mbajnë vetëm shkeljet. |
| *L* | Një maskë bitësh për ndryshimet e mbetura, *O(1 + M / w)* fjalë makine me gjerësi *w*. |
| *U* | Identitetet unike të vlerësuara plus hyrja fillestare. Çelësat ruhen gjatë gjithë kërkimit. Bashkësia e vizituar nga Greedy i referohet deri në *D+1* prej tyre. |
| *N* | Hyrjet e memoizimit në kërkimin ekzakt me çelësin e vijës, maskën dhe, për rregulla të personalizuara, shtegun. Secila ruan renditjen më të mirë, e cila i referohet një shtegu të renditur. |
| *F* | Numri kulmor i hyrjeve në grumbull, përfshirë ato të vjetruara pas vendimeve të dominimit. |

Një gjendje aktive ka kufirin *H = O(G + Q + B + D + L)*, ku *D* mbulon
shtegun dhe referencat e ndryshimeve. Renditja mban koston si fraksion ekzakt.
Formulat trajtojnë kostot skalare dhe ID-të si vlera me madhësi të kufizuar.
Për saktësi arbitrare përfshi madhësinë maksimale të numëruesit dhe emëruesit
në çdo gjendje dhe renditje të ruajtur, si dhe koston e krahasimit.

- **Greedy** mban një numër konstant gjendjesh me graf, përfshirë origjinalin,
  gjendjen aktuale, provën më të mirë dhe zgjidhjen më të mirë deri atëherë.
  Kufiri i përgjithshëm është *O(M + H + U(Q + D))*. Për rregullat e integruara
  termi i identiteteve mund të shkruhet *UQ*.
- **Branch-and-Bound** përdor
  *O(M + (F + K + 1)H + U(Q + D) + N(Q + D + L))* hapësirë, duke llogaritur
  çelësat si te gjendjet aktive, ashtu edhe te indekset. Tabelat e memoizimit
  dhe të identiteteve mbajnë çelësa e renditje edhe pasi lirohen kopjet e grafit.
  Raportet nuk mbahen në një cache të përhershëm. Diagnostika opsionale shton
  *O(T(D + A_label))* hapësirë për *T* vendime dhe gjatësi maksimale *A_label*
  të etiketës. Gjurma mban shtigjet, tekstin dhe kufijtë, deri në 100 regjistrime
  pa kopje grafesh.
- **Dalja dhe kufijtë.** Kthehen deri në *K* kopje grafesh për përdorim të
  pavarur. Çdo provë ndryshimi ndërton deri në një kandidat. Kufiri i provave
  e mban *F*, *U* dhe *N* brenda numrit të provave plus një. Kufiri i
  alternativave të eksploruara kufizon gjithashtu *U*. Pa kufij, *F*, *U*
  dhe *N* mund të rriten deri në *P(M)* në rastin më të keq. Koha kontrollohet
  mes vendimeve, kështu që një kalim i kushtueshëm mund ta tejkalojë afatin.
  Kufizimet e personalizuara mund të shtojnë kohë dhe hapësirë të tyre.

Në eksperiment, me 2 000 nyja fikse, rritja e probabilitetit të lidhjeve përpara
rriti kohën e vëzhguar të përshkimit. Koha e DFS varet edhe nga sa herët gjendet
një shteg dëshmues. Verifikuesi i pavarur kufizohet në gjashtë ndryshime dhe
llogaritja ekzakte e prefikseve të papërpunuara në tetë. Konfigurimi me pesë
konflikte arriti kufirin e kandidatëve. Këto matje vlejnë për konfigurimet
e përdorura. Kufijtë asimptotikë rrjedhin nga analiza e algoritmeve.
