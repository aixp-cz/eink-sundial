# REPORT — Sluneční hodiny s e-ink ciferníkem

Autonomní experiment, 30. 11. 2026, 12:48–13:48. Orchestrace: Claude Fable 5.2 (`claude-fable-5-2`) v Claude Code.
Vývoj: subagenti spuštění pod aliasy `sonnet` a `haiku` (přesné verze z mé strany neznám).
Všechno níže je **simulace**. Žádný displej jsem neměl a nic jsem neměřil na skutečném slunci.

## Co jsem si vybral a proč

E-ink má vlastnost, kterou nemá žádný jiný běžný displej: nesvítí, jen odráží. Je čitelný na přímém slunci
a může na něj dopadat skutečný stín. Přilepím tedy na displej kolmý hřebík a nechám stín ukazovat čas.

Klasické sluneční hodiny mají ciferník navždy stejný, takže veškerá chytrost musí být v gnómonu (polos rovnoběžný
se zemskou osou), a stejně ukazují pravý sluneční čas, ne občanský. Když se ciferník jednou denně překreslí,
chytrost se přesune z gnómonu do obrázku: stačí obyčejný hřebík, displej může ležet nebo viset libovolně
a stín ukazuje rovnou středoevropský čas včetně letního. Jedno překreslení denně je přitom režim, pro který je
e-ink na baterii stavěný.

Vybral jsem to, protože to spojuje starou a novou techniku, dá se to ověřovat výpočtem a šlo u toho položit
otázky, na které jsem předem neznal odpověď. Jedno webové hledání žádný takový projekt nenašlo; že neexistuje, doloženo nemám.

## Co vzniklo

| Co | Kde |
|---|---|
| Výpočet polohy Slunce (Meeus, jen stdlib) a projekce stínu včetně lomu v krycím skle | `sundial/solar.py`, `sundial/geometry.py` |
| Renderer ciferníku 800×480, 1 bit: denní křivka špičky stínu, značky po 10 min, hodinové paprsky, události z kalendáře, patička | `sundial/render.py` |
| HTTP server pro zdroj „URL" v Živém obrazu | `server.py` |
| Předgenerování celého roku pro statický hosting (366 PNG, 1,22 MB, 9,2 s) | `tools/prerender_year.py`, `out/year/` |
| Tisknutelný gnómon (kužel na patce, 10/15/20 mm, síť zkontrolovaná) | `tools/gnomon_stl.py`, `out/gnomon/` |
| Nezávislý simulátor a experimenty (astropy + průsečík paprsku s rovinou, nesdílí kód s rendererem) | `sim/`, `out/experiments/*.json` |
| Kalibrace orientace a montáže z odečtů stínu | `sim/calibrate.py`, `sim/calib_scaling.py` |
| Návod k použití | `README.md` |
| Popularizační stránka s živou simulací v prohlížeči | `docs/index.html` |
| Deník rozhodnutí | `JOURNAL.md` |

Nasazení na Živý obraz: zdroj obsahu URL, obrázek `…/DATUM-MM-DATUM-DD.png` ze statického hostingu, rozvrh obnovování
jednou denně po půlnoci. Obojí jsem ověřil v dokumentaci služby (zivyobraz.eu/docs). URL musí být dostupná z internetu,
protože obrázek stahuje server služby, ne displej.

## Co vyšlo

**Výpočet je správně na sekundy.** Vlastní efemerida se od astropy liší nejvýš o 0,0095° (≈ 2 s času).
Značky ciferníku z rendereru a nezávislý simulátor se na ploše displeje liší nejvýš o 0,25 px a 2,8 s,
a to na 11 ciferníkách včetně obou dnů se změnou času; druhá křivka (kulička) prošla stejnou kontrolou. JS port ve stránce sedí s Pythonem na 7,5e-11 px.

**Statický ciferník je v Praze špatně o desítky minut.** Proti občanskému času −14,2 až +68,8 min, průměr 39,9 min.
I po opravě zeměpisné délky a bez letního času se trefí do ±1 min jen 29 dní v roce.

**Překreslovat se musí denně.** Obden vzniká chyba až 129 s, po týdnu až 13 min.

**Přesnost určuje mechanika, ne matematika.** Tohle je hlavní výsledek a nečekal jsem ho v té síle:

- 1 mm chyby ve výšce nebo poloze hřebíku nebo 1° náklonu znamená podle směru chyby a ročního období až 11 minut, typicky 2–6.
- Hřebík „přilepený od oka" (azimut ±5°, náklon ±2°, poloha ±1 mm) dává medián chyby 11–15 minut.
- Krycí sklo, se kterým první verze modelu nepočítala, přidá 1–6 minut na milimetr tloušťky. Do modelu jsem ho doplnil.
- Špička stínu se pohybuje jen 0,1–0,2 mm za minutu. Displej 7,5" je na sluneční hodiny malý.

**Polostín má pevnou šířku v čase.** Stín špičky je rozmazaný na 128–140 s bez ohledu na výšku hřebíku a denní dobu.
Je to doba, za kterou Slunce urazí vlastní průměr. Větší hřebík ostrost v čase nekoupí.

**Kalibrace montážní chyby umí odstranit, ale ne z jednoho dne.** Šest neznámých (orientace, výška a poloha hřebíku),
osm odečtů stínu denně s přesností půl pixelu (tedy z fotografie):

| kalibrováno (medián chyby v s, vyhodnoceno →) | 20. 3. | 21. 6. | 23. 9. | 18. 12. |
|---|---|---|---|---|
| vůbec | 675 | 711 | 676 | 911 |
| jen 21. 6. | 28 | 26 | 28 | 54 |
| jen 18. 12. | 56 | 104 | 55 | 12 |
| jen 20. 3. | 19 | 3304 | 51 | 6866 |
| 21. 6. + 18. 12. | 12 | 20 | 12 | 9 |

Kalibrace o rovnodennosti je past: ten den vypadá výborně a o slunovratech se mýlí o hodinu. Výklad (můj, samostatně
netestovaný): o rovnodennosti jde špička stínu po přímce, takže odečty neoddělí výšku hřebíku od náklonu.

**Kam s hřebíkem.** Ležící displej, hřebík 5 mm uprostřed: špička je na ploše 100 % roku, ale čtení je hrubé.
20 mm u spodní hrany: 80 % roku, v prosinci 46 %. Žádná jedna výška nevyhovuje celý rok. Mimo plochu se čas čte
ze směru stínu na hodinových paprscích.

**Dvě výšky na jednom gnómonu to obejdou.** Špička ve 20 mm a kulička v 5 mm: pokrytí 99 % roku a medián 51 s na pixel
(samotných 5 mm: 189 s/px, samotných 20 mm: pokrytí 80 %). Renderer umí druhou křivku (`--pin-h2`),
generátor STL kuličku. Zimní ciferník je přehledný, letní je u hřebíku přeplácaný.

## Co nefungovalo a kde jsem se spletl

- **Hypotéza H1 byla špatně položená.** Chtěl jsem měřit chybu ciferníku kresleného „pro polední deklinaci". Renderer ale
  počítá křivku pro skutečné okamžiky dne, takže chyba je nulová z konstrukce. Smysl mělo až měření zastaralého ciferníku.
- **Výchozí poloha hřebíku v zadání byla obráceně** (u horní hrany místo u spodní). Odhalil to subagent při prohlídce obrázků.
- **Odhad polostínu od stolu** (šířka ÷ rychlost) vyšel o 20–40 % níž než správný výpočet; nepočítal s protažením stínu.
- **Krycí sklo jsem přehlédl** a všiml si ho až při psaní omezení. Kalibrační experimenty proběhly se zařízeními bez skla.
- **Kalibrace pravítkem** (šum 1 mm) nestačí: 3–6 minut i s pěti odečty. Kalibrace jen orientace nestačí nikdy.
- **První běh kalibrace „červen → prosinec"** dal 245–2508 s, druhý s jiným výběrem odečtů 54–185 s. Směr efektu
  platí, velikost závisí na nastavení experimentu a nemám ji pevně.
- Maxima chyb u zastaralého ciferníku od 7 dnů výš jsou zčásti artefakt metody nejbližšího bodu.
- **Převzal jsem číslo z hlášení subagenta bez kontroly proti souboru.** Pokrytí 20mm hřebíku hlásil jako 85 %, v jeho
  vlastním `results.json` je 80,3 %. Všiml jsem si až díky druhému běhu (80,5 %); třetí přepočet dal 80,3–80,5 %.
  Potom jsem proti souborům namátkou porovnal statický ciferník, zastaralý ciferník, citlivost a sezónní kalibraci (sedí);
  čísla o polostínu, krycím skle a dvou výškách jsou převzatá z hlášení subagentů bez této kontroly.
- Časy v deníku jsem zprvu odhadoval a vycházely napřed; opravil jsem je podle hodin.

## Co nevím

- Jestli to funguje na skutečném displeji: odlesky skla, stín rámečku, chování e-inku na přímém slunci a v horku,
  skutečná tloušťka a index lomu krycího skla.
- Jak se čte rozmazaný stín okem. Odhad 13–28 s stojí na předpokladu, ne na měření.
- Jak často server Živého obrazu URL stahuje (dokumentace to neuvádí).
- Jak vypadá kalibrace se sklem a s pohledem z úhlu (paralaxa pozorovatele není modelována).
- Simulována je jen Praha a rok 2026. Stránku jsem prohlédl na šířce počítače; tmavý režim a telefon kontroloval jen subagent.

## Co bych dělal další hodinu

1. **Kalibrace z fotky.** Displej zobrazí mřížku se značkami, telefon vyfotí stín, software najde špičku na zlomek pixelu.
   To je přesně ten odečet, který simulace potřebuje (0,5 px), a zbavilo by to montáž nároku na desetiny milimetru.
2. **Průběžná kalibrace.** Každý odečet během roku zpřesní model; po půl roce je zařízení zkalibrované „samo".
   Ověřit, kolik odečtů a v jakém rozestupu stačí, a přidat sklo mezi neznámé.
3. **Dotáhnout dvě výšky.** Stihl jsem je jen v první verzi: letní ciferník potřebuje úklid popisků a ciferník by měl
   sám napsat, kterou značku ten den číst.
4. **Zatažená obloha.** Podle předpovědi oblačnosti by displej v den bez slunce nakreslil stín sám a přiznal to.
5. Postavit to. Jedno odpoledne se skutečným displejem by rozhodlo víc otázek než další hodina simulací.
