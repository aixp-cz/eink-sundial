# JOURNAL

Experiment s autonomním jednáním, 30. 11. 2026, start 12:48, limit 60 minut.
Restrikce od zadavatele: využít e-ink displej (Živý obraz, ESP32), ne další počasí/kalendář/HomeAssistant, má to překvapit.

## 12:48 — Průzkum

- Přečten `ABOUT_ME.md` (kontext, ne zadání) a seznam hotových experimentů v `aixp.github.io/_experiments`
  (celulární automaty, redundance češtiny, sedmisegmentovky, E12, 6502, čtyřstěn, fronty, teploměr…). Nic z toho neopakuji.
- Živý obraz: zdroj obsahu „URL s obrázkem" — server služby stahuje PNG/JPG z mé URL, displej si bere kopii.
  V URL fungují zástupné texty (`EPAPER-SIRKA`, `EPAPER-VYSKA`, `DATUM-…`). Integrace tedy = HTTP endpoint vracející PNG.
- Prostředí: Python 3.13 bez knihoven → venv s Pillow, numpy, tzdata, astropy (astropy jen jako nezávislá reference).

## 12:50 — Rozhodnutí: sluneční hodiny s přepisovatelným ciferníkem

Zvažované směry a proč padly:

| Nápad | Proč ne |
|---|---|
| Pomalé kino (film 1 snímek/hod.) | Známé od 2018, nic k ověřování |
| Displej jako „poslední zpráva" při výpadku (obraz drží bez proudu) | Zajímavá myšlenka, ale tenká — není co měřit |
| Gray-code hodiny (minimum překlopených pixelů) | Živý obraz dělá plný refresh, výhoda se neprojeví |
| Stereogram přes dva displeje | Hříčka, žádná hlubší otázka |

Zvolený směr vychází z vlastnosti, kterou má e-ink a žádný jiný běžný displej: **nesvítí, jen odráží**.
Je čitelný na přímém slunci a může na něj dopadat skutečný stín. Z toho plyne:

- Klasické sluneční hodiny mají statický ciferník, a proto musí mít složitý gnómon (polos rovnoběžný se zemskou osou)
  a stejně ukazují pravý sluneční čas (chyba až ~16 min z časové rovnice + délkový posun + 60 min letního času).
- Když se ciferník **jednou denně překreslí**, složitost se přesune z gnómonu do obrazu. Gnómon může být obyčejný
  kolmý hřebík, displej může viset v libovolné orientaci a stín ukazuje rovnou občanský čas.
- Jedno překreslení denně je pro e-ink ideální režim (měsíce na baterii).
- Bonus: na denní křivku lze vynést události z kalendáře — stín k nim fyzicky „dojde".

Hypotézy k ověření (bez hardwaru, simulací a nezávislou efemeridou):

1. H1: Ciferník kreslený jednou denně pro poledňovou deklinaci má během dne chybu v řádu sekund.
2. H2: Statický ciferník se v Praze mýlí vůči občanskému času o desítky minut; vyčíslit rozložení přes rok.
3. H3: Orientaci displeje (azimut, sklon, pootočení) lze zpětně určit ze 2–3 odečtů polohy stínu — displej se „zkalibruje stínem".
4. H4: Najít výšku a polohu hřebíku, při které zůstane špička stínu na ploše 800×480 co největší část roku.

Rešerše prior art (WebSearch): nenalezen žádný e-ink projekt s denně překreslovaným ciferníkem; existují statické
ciferníky s analemmami (US 4346521), návrhový software (github.com/antonsoo/gnomon) a Mojoptix Digital Sundial (čistě mechanický).
Nedoloženo, že neexistuje vůbec — jen že ho jedno hledání nenašlo.

## 12:52 — Dekompozice

Rozhraní (souřadnice, API) definuji sám, implementaci dostanou tři subagenti na menším modelu (Sonnet), paralelně:

- A: `sundial/solar.py` + `sundial/geometry.py` + testy proti astropy.
- B: `sundial/render.py` + `server.py` (PNG 800×480 1-bit, endpoint pro Živý obraz, export značek do JSON).
- C: `sim/` — nezávislý simulátor stínu, experimenty H1–H4, kalibrace.

## 12:54 — Subagenti spuštěni, ověření integrace s Živým obrazem

Tři subagenti (Sonnet) běží paralelně proti pevně danému rozhraní. Simulátor (C) má zakázáno importovat balík
`sundial/` — shoda dvou nezávislých implementací (vlastní Meeus vs. astropy, uzavřený vzorec vs. průsečík paprsku s rovinou)
je jediný důkaz správnosti, který bez hardwaru mám.

Z aktuální dokumentace Živého obrazu (zivyobraz.eu/docs, wiki je od 10. 8. 2026 označená jako zastaralá):

- Zdroj „URL": PNG/JPG/GIF/WEBP, stahuje ho **server služby**, ne displej → URL musí být dostupná z internetu.
  Interval stahování dokumentace neuvádí.
- Rozvrh obnovování umí jedno připojení denně v konkrétní hodinu (např. po půlnoci). Přesně režim, který potřebuji.
- Zástupné texty `DATUM-MM`, `DATUM-DD`, `EPAPER-SIRKA`… se dosazují do URL.

Důsledek (změna plánu): server není nutný. Stačí **předgenerovat 365 PNG** a dát je na libovolný statický hosting;
URL `…/dial/DATUM-MM-DATUM-DD.png` si den vybere sama. Přidávám jako další úkol po dokončení rendereru.

## 12:55 — Jádro hotové (subagent A)

(Pozn.: časy záznamů jsem zprvu odhadoval a vycházely o několik minut napřed; opraveno podle `date`, dál už jen z hodin.)

- `sundial/solar.py` (Meeus, jen stdlib) proti astropy na 300 náhodných okamžicích 2024–2030, Praha:
  výška max 0,0095°, průměr 0,0024°; azimut·cos(výška) max 0,0081°. Slunce se na obloze posune o 0,25° za minutu,
  takže chyba efemeridy odpovídá nejvýš ~2 s času. Pro hodiny čtené okem víc než dost.
- Časová rovnice sedí na známé hodnoty (−14,2 min 11. 2., +16,4 min 3. 11.).
- Geometrie: u ležícího displeje s `facing_az=180` je horní hrana k severu, stín v poledne míří nahoru →
  hřebík patří ke spodní hraně, ne k horní, jak jsem měl ve výchozích hodnotách. Renderer si to má ověřit sám.
- 6 testů prošlo.

## 12:56 — Dva další subagenti

Času zbývá víc, než jsem čekal (jádro trvalo 90 s), proto rozšiřuji záběr:

- D (Sonnet): `docs/index.html` — popularizační stránka s živou simulací v prohlížeči (port výpočtu do JS, kontrola proti Pythonu).
  Fáze 1 teď (ukázka + kostra), fáze 2 až budou čísla z experimentů.
- E (Haiku): `tools/gnomon_stl.py` — tisknutelný gnómon (kužel na patce, výška přesně odpovídá parametru softwaru),
  s vlastní kontrolou uzavřenosti sítě a objemu.

Úvaha k polostínu: sluneční kotouč má průměr ~0,53°, takže okraj stínu se rozmaže na délku stínu × 0,0093.
U stínu 60 mm je to ~0,6 mm, tedy asi 3 px. Čitelnost času tím bude omezená víc než efemeridou — doplnit do experimentů
(kolik mm urazí špička stínu za minutu).

## 12:58 — Renderer hotový, první křížová kontrola prošla

- Subagent E dodal `tools/gnomon_stl.py` + tři STL (10/15/20 mm). Vlastní kontrola: každá hrana sdílená právě dvěma
  trojúhelníky, objem do 0,16 % od analytického (rozdíl = kruh z 64 úseček).
- Subagent B dodal `sundial/render.py`, `server.py`, `README.md` a pět ukázkových ciferníků v `out/`.
  Prohlédl jsem si je: letní oblouk se vejde celý (stín na ploše 07:02–19:06), zimní křivka z plochy uteče
  (jen 10:41–13:20 při hřebíku 20 mm) a čas se pak čte ze směru stínu na tečkovaných paprscích.
  Potvrzeno, že u ležícího displeje patří hřebík dolů (`pin_y=360`).
- **Křížová kontrola** `sim/check_dial.py` (astropy + skutečný průsečík paprsku s rovinou, nesdílí kód s rendererem)
  na všech pěti ciferníkách: PASS. Značky na ploše se liší nejvýš o 0,21 px a 2,8 s času (rovnodennost), typicky ~1 s.
  Mimo plochu do 3,6 px (dlouhé stíny, tam se čte směr, ne špička).
  Dvě nezávislé implementace se tedy shodují na úrovni, která je hluboko pod rozlišením displeje i oka.
- Slabina nalezená při prohlídce: v zimě je 20mm hřebík moc vysoký, v létě zase zbytečně nízký (oblouk zabírá
  jen spodní třetinu plochy). Jedna výška nevyhovuje celému roku → čekám na čísla z H4.
- Spouštím subagenta F (Haiku): předgenerování 366 PNG pro statický hosting + kontrola dnů se změnou času.

## 12:59 — Celý rok jako statické soubory

Subagent F: `tools/prerender_year.py` vyrobil 366 PNG (včetně 02-29 jako kopie 28. 2., aby URL nikdy nevrátila 404)
za 9,2 s, dohromady 1,22 MB (2,5–4,2 kB na den). Server tedy opravdu není potřeba, stačí statický hosting
a URL `…/DATUM-MM-DATUM-DD.png`.

Nezávislá kontrola šesti dnů včetně obou dnů se změnou času (29. 3. a 25. 10.): všechny PASS,
nejhorší chyba na ploše 2,76 s a 0,25 px. Přechod na letní čas ciferník nerozbije.

## 13:01 — Výsledky experimentů (subagent C) a vystřízlivění

Všechna čísla jsou ze simulace (astropy + Bennettova refrakce), Praha, rok 2026. Zdroj: `out/experiments/results.json`.

**H2 — statický ciferník proti občanskému času: potvrzeno, a hůř, než jsem čekal.**
S letním časem chyba −14,2 min (3. 11.) až +68,8 min (26. 7.), průměr absolutní chyby 39,9 min.
I v nejlepším případě (opravená zeměpisná délka, bez letního času, zbývá jen časová rovnice) se statický ciferník
trefí do ±1 min jen 29 dní v roce a do ±5 min 156 dní.

**H1 — jak často překreslovat.** Při denním překreslení je chyba nulová z konstrukce (křivka se počítá pro skutečné
okamžiky dne, ne pro polední deklinaci — hypotéza v původním znění tak ztratila smysl). Zajímavější je, co stojí lenost:

| Překreslení každých N dní | max chyba | průměr | max odchylka špičky od křivky |
|---|---|---|---|
| 2 | 129 s | 25 s | 1,6 mm |
| 3 | 258 s | 50 s | 2,5 mm |
| 7 | 780 s | 149 s | 7,5 mm |
| 14 | 1740 s | 315 s | 17 mm |

(bez dvojic přes změnu času; ty přidají 3600 s. Maxima od N=7 výš jsou zčásti artefakt metody nejbližšího bodu.)
Denní překreslení tedy není rozmařilost: už obden je to až 2 minuty.

**Citlivost na montáž — tohle je hlavní vystřízlivění.** Ležící displej, hřebík 20 mm, chyba čtení max/průměr v sekundách:

| Odchylka | 20. 3. | 21. 6. | 21. 12. |
|---|---|---|---|
| natočení o 1° kolem svislice | 184/111 | 117/82 | 251/155 |
| náklon 1° k jihu | 142/101 | 166/40 | 508/370 |
| náklon 1° k východu | 358/240 | 360/275 | 320/187 |
| výška hřebíku +1 mm | 335/239 | 364/260 | 371/280 |
| pata hřebíku o 1 mm v ose x | 441/265 | 670/368 | 213/139 |
| pata hřebíku o 1 mm v ose y | 1/1 | 152/98 | 57/41 |

Jeden milimetr nebo jeden stupeň = několik minut. Matematika je přesná na sekundy, mechanika ne.
Tak malé sluneční hodiny jsou přesný přístroj a přesnost určuje lepení hřebíku, ne efemerida.

**H4 — kam s hřebíkem.** Podíl času se Sluncem nad 5°, kdy je špička stínu na ploše:
ležící displej, hřebík 5 mm uprostřed → 100 % roku; 20 mm u spodní hrany → 85 % (prosinec 46 %, leden 64 %).
Svislý displej k jihu: nejvýš 82 % (v létě Slunce ráno a večer svítí zezadu). Kratší hřebík = víc pokrytí,
ale pomalejší špička a hrubší čtení. Tenhle kompromis subagent C neměřil → běží samostatné měření rozlišení (subagent G).

**H3 — kalibrace stínem: funguje matematicky, prakticky zklamala.** Bez šumu řešič vrátí orientaci přesně.
Se šumem čtení 5 px (≈1 mm) a 20 s: medián chyby zkalibrovaného ciferníku 363 s (2 odečty), 226 s (3), 168 s (5 odečtů
přes 4 h); tři odečty během 30 minut jsou špatně podmíněné (p95 přes hodinu). Při malém sklonu navíc nejde rozlišit
azimut od pootočení. Závěr: kalibrace pravítkem na minutu nestačí — dává to smysl, protože 1 mm šumu je sám o sobě
několik minut. Nechávám dopočítat, jak chyba klesá s jemnějším odečtem (2 px, 1 px = odečet z fotografie).

## 13:01 — Rozlišení čtení (subagent G) a další krok

Ležící displej, hřebík 10–20 mm (`out/experiments/resolution.json`):

- Špička stínu se pohybuje jen 0,04–0,7 mm za minutu, typicky 0,1–0,2 mm/min. Jeden pixel (0,204 mm) tak znamená
  podle hodiny a ročního období 11 s až 4,5 min; v létě kolem poledne s 15mm hřebíkem asi 2 minuty.
- Pěkný invariant: rozmazání stínu polostínem vyjádřené v čase je **127,9–139,7 s bez ohledu na výšku hřebíku a hodinu**.
  Je to prostě doba, za kterou Slunce urazí vlastní průměr (0,25°/min o rovnodennosti, 0,229°/min o slunovratech).
  Vyšší hřebík stín zvětší, ale stejně tak rozmaže — ostrost v čase se nedá koupit velikostí.
  Můj původní odhad „šířka polostínu / rychlost" vycházel o 20–40 % níž, protože nepočítal s protažením stínu na šikmo osvětlené ploše.
- Odhad (předpoklad, ne měření): oko trefí střed rozmazané hrany na 1/10–1/5 šířky → 13–28 s. To je strop;
  v praxi ho o řád přebije montáž (1 mm ≈ minuty).

Shrnutí stavu: výpočet je přesný na sekundy, fyzika stínu dovolí desítky sekund, mechanika 7,5" displeje minuty.
Zbývá otázka, jestli montážní chyby umí pohltit kalibrace. Posílám subagentovi C doplněk:
kalibrace se šesti neznámými (orientace + výška a poloha hřebíku), škálování se šumem čtení 0,5–5 px
a zkouška, zda červnová kalibrace platí i v prosinci. K tomu syntetická „fotka" stínu na skutečném ciferníku.

## 13:05 — Stránka: fáze 1 hotová, posláno zadání fáze 2

Subagent D postavil `docs/index.html` s živou simulací (plátno 800×480 prahované na 1 bit, přepínač dnešní/statický ciferník).
Port výpočtu do JS ověřil v Node proti Pythonu na 192 kombinacích: rozdíl v poloze špičky nejvýš 7,5e-11 px.
V prohlížeči (Playwright) bez chyb JS na šířce 1280 i 390 px. Neověřeno: tmavý režim a animace (jen kód).
Poslal jsem mu všechna čísla z experimentů a seznam podkladů pro `docs/podklady/`.

Při psaní omezení mi došla věc, kterou model nemá: **paralaxa krycího skla**. Hřebík stojí na skle, inkoustová vrstva
je pod ním. Stín tak dopadá o tloušťku skla níž, tedy jako by byl hřebík vyšší (lom ve skle to zčásti zmenší).
Při citlivosti „1 mm výšky = 5–6 minut" to není zanedbatelné. Řešení: zadat efektivní výšku, nebo ji nechat určit kalibrací.

## 13:08 — Kalibrace pod lupou: pomůže, ale jen pro roční období, kdy vznikla

`sim/calib_scaling.py`, 200 simulovaných zařízení s realistickou nepřesností montáže (azimut ±5°, náklon ±2°, pootočení ±2°,
výška hřebíku ±0,7 mm, pata ±1 mm; vše směrodatné odchylky). Metrika: průměrná chyba čtení přes den, medián / 95. percentil.

- **Bez kalibrace: 740 / 1823 s** (12 min medián, 30 min p95). Takhle dopadne „přilepím to od oka".
- Kalibrace jen orientace (3 neznámé): ~300 / 600 s, a na jemnosti odečtu skoro nezáleží — výšku a polohu hřebíku neumí opravit.
- Kalibrace 6 neznámých (orientace + výška + pata), 8 odečtů přes den:

| šum odečtu | 0,5 px | 1 px | 2 px | 5 px |
|---|---|---|---|---|
| chyba v červnu (s) | 36 / 63 | 72 / 117 | 144 / 236 | 356 / 595 |
| stejná kalibrace v prosinci (s) | 245 / 873 | 535 / 1704 | 1046 / 3221 | 2508 / 5757 |

Dva závěry. Zaprvé: s odečtem na půl pixelu (tj. z fotografie, ne pravítkem) se dá dostat pod minutu. Zadruhé, a to jsem
nečekal: červnová kalibrace v červenci drží, ale **v prosinci je horší než žádná** (už od šumu 1 px). Řešič parametry
neurčí fyzikálně správně, jen je naladí podél červnové křivky; při nízkém zimním Slunci se zbytkové chyby zesílí.
Šum času odečtu (0 vs. 20 s) nehraje roli, rozdíl do 5 s.

Syntetická „fotka" (`out/experiments/photo_summer_1520.png`) — prohlédl jsem: stín končí na křivce u značky 15:20,
nezávislá špička (463,35; 319,46) vs. značka ciferníku (463,34; 319,46).

Poslední doplněk pro C: kalibrace z prosince, z března a ze dvou období dohromady — existuje den, jehož kalibrace vydrží rok?
Mezitím běží subagent H (model krycího skla).

## 13:10 — Krycí sklo: podezření potvrzeno (subagent H)

Model doplněn o lom ve skle (`glass_mm`, `glass_n` v `Display`, protaženo do CLI, serveru i předgenerování).
Nezávislý test: paprsek vedený Snellovým zákonem ve vektorovém tvaru na 200 náhodných konfiguracích, shoda pod 1e-6 px.
S `glass_mm=0` jsou výsledky bitově stejné jako dřív. 9 testů prošlo.

Co stojí sklo ignorovat (`out/experiments/glass_effect.json`, ležící displej, n = 1,5; max / průměr chyby v s):

| sklo | hřebík 10 mm | 15 mm | 20 mm |
|---|---|---|---|
| 0,5 mm | 81–183 / 60–122 | 54–123 / 40–84 | 40–92 / 27–65 |
| 1 mm | 162–362 / 119–241 | 108–243 / 79–167 | 81–183 / 53–129 |
| 2 mm | 324–709 / 239–476 | 216–480 / 159–332 | 157–362 / 99–255 |

(rozsahy přes tři data: 20. 3., 21. 6., 21. 12.). Milimetr skla = jedna až šest minut. Chyba roste s poměrem sklo/hřebík.

Dá se to obejít zadáním „vyššího hřebíku"? Jen zčásti: nejlepší náhradní výška je h + 0,4·sklo (ne h + sklo/n = 0,67·sklo,
jak bych čekal z malých úhlů), průměrnou chybu to sníží asi třikrát, ale maximum zůstává 35–273 s.
Posun lomem neroste s délkou stínu, takže ho jedno číslo nenahradí. Parametr skla je tedy potřeba.
Zároveň to vysvětluje, proč kalibrace s 6 neznámými neextrapoluje: model bez skla nemá kam tu chybu uložit.
(To poslední je moje domněnka, neověřeno — simulovaná zařízení v kalibračním experimentu sklo neměla.)

## 13:17 — Kalibrace ze dvou ročních období funguje; rovnodennost je past

`out/experiments/calib_seasons.json` (stejných 200 zařízení, 8 odečtů na kalibrační den, šum 0,5 px; medián chyby v s):

| kalibrováno | 20. 3. | 21. 6. | 23. 9. | 18. 12. |
|---|---|---|---|---|
| vůbec | 675 | 711 | 676 | 911 |
| 21. 6. | 28 | 26 | 28 | 54 |
| 18. 12. | 56 | 104 | 55 | 12 |
| 20. 3. | 19 | 3304 | 51 | 6866 |
| 21. 6. + 18. 12. | 12 | 20 | 12 | 9 |

- Jeden kalibrační den celý rok nepodrží. Dva dny půl roku od sebe ano: 9–20 s při 0,5 px, 23–55 s při 2 px.
- **Rovnodennost je degenerovaná**: kalibrace z 20. 3. dává 19 s ten den a přes hodinu v létě a v zimě.
  Výklad (můj, neověřený samostatným testem): o rovnodennosti jde špička stínu po přímce, odečty leží na přímce
  a výšku hřebíku od náklonu neoddělí.
- Čísla pro „červen → prosinec" jsou mírnější než v předchozím běhu (54 s místo 245 s), protože se změnilo pravidlo
  výběru odečtů a vyhodnocení (jen Slunce nad 10°). Směr efektu zůstal, velikost závisí na nastavení. Uvádím obojí.
- Kalibrace jen orientace (3 neznámé) nestačí nikdy: 180–460 s mimo kalibrační den.

Poslal jsem subagentovi D poslední data pro stránku + opravy (překryv popisku v ukázce, ověřené odkazy na dokumentaci
Živého obrazu místo jeho poznámky „neověřeno"). Píšu REPORT.md.

## 13:19 — REPORT.md napsán; poslední odbočka: gnómon se dvěma výškami

Report je hotový v první verzi. Zbývá ~30 minut, proto zkouším položku, kterou jsem měl v „příště":
gnómon se špičkou a kuličkou níž na téže ose. Ciferník se překresluje denně, takže může kreslit křivku pro ten bod,
který je ten den na ploše. Subagent I (Sonnet) měří pokrytí a rozlišení pro dvojice výšek, přidává volbu do rendereru
(s kontrolou, že bez ní je výstup pixelově shodný) a kuličku do generátoru STL.
Riziko: zásah do rendereru těsně před koncem. Pojistka: po dokončení znovu pustím testy a křížovou kontrolu.

## 13:21 — Dvě výšky: funguje, v létě je to přeplácané

Subagent I, `out/experiments/two_heights.json` (7976 vzorků, Slunce nad 5°; rozlišení = medián sekund na pixel pohybu stínu):

| gnómon | pokrytí roku | s/px |
|---|---|---|
| 5 mm | 99,0 % | 189 |
| 20 mm | 80,5 % | 59 |
| 5 + 20 mm | 99,0 % | 51 |
| 8 + 30 mm | 97,2 % | 45 |

Dvojice 5+20 má pokrytí krátkého hřebíku a jemnost dlouhého. Pokrytí 20 mm tu vychází 80,5 %, v dřívějším běhu
subagenta C 85 % — jiné vzorkování a jiná implementace (tahle používá balík `sundial`); rozdíl jsem nedohledával.

Renderer umí `--pin-h2` (druhá, tenčí křivka s popisky „špička"/„kulička"), generátor STL umí kuličku jako límec.
Prohlédl jsem oba ukázkové ciferníky: zimní je přehledný a krásně ukazuje smysl (špička utekla, kulička ukazuje 9–15 h),
letní je u hřebíku přeplácaný (popisky obou křivek se tísní). Nechávám tak, je to volitelné.

Moje kontroly po zásahu do rendereru:
- 9 testů prošlo; výstup bez `--pin-h2` je bajtově shodný s původním PNG.
- Křížová kontrola hlavní křivky: PASS (1,2–1,6 s). Značky druhé křivky jsem prohnal nezávislým simulátorem zvlášť
  (výška 6 mm): PASS, nejvýš 0,32 px a 1,6 s.
- STL bez kuličky se od původního liší jen jménem tělesa v hlavičce, geometrie je shodná.

Stránka: doplnil jsem odstavec o dvou výškách a upřesnil větu o modelu subagenta. Kopíruji deník a report do `docs/podklady/`.

## 13:22 — Uzávěrka

- README doplněno o variantu bez serveru a o kalibraci (obojí vzniklo až po jeho první verzi).
- REPORT.md doplněn o dvě výšky a o nesoulad 85 % vs. 80,5 % v pokrytí.
- Deník, report a podklady zkopírovány do `docs/podklady/`; místní odkazy stránky ověřeny přes dočasný server.
- Dočasný server zastaven, pracovní složka prohlížeče `.playwright-mcp/` smazána.
- Nic nebylo commitnuto ani zveřejněno; vše zůstává v pracovním adresáři.

Co zůstalo otevřené, je v REPORT.md v oddílech „Co nevím" a „Co bych dělal další hodinu".
Nejdůležitější dluh: nic z toho nevidělo skutečné slunce.

## 13:23 — Oprava: rozpor 85 % vs. 80,5 % byl chybný opis, ne výsledek

Zbyl čas, tak jsem dohledal nesoulad v pokrytí 20mm hřebíku. Vlastní třetí přepočet (balík `sundial`, každý 3. i každý den,
s refrakcí v prahu i bez): 80,3–80,5 %. V `out/experiments/results.json` je 0,803. Číslo 85 % bylo jen v textovém hlášení
subagenta C (chybně opsané, měsíční hodnoty v témže hlášení dávají průměr ~79 %) a já ho bez kontroly převzal do deníku
(záznam „Výsledky experimentů", tabulka H4 výše — tam platí 80 %, ne 85 %), do reportu a na stránku.
Opraveno v REPORT.md a docs/index.html; záznamy výše v deníku nechávám, jak byly, s touto opravou.

Poučení: hlášení subagenta je text, ne data. Ostatní čísla jsem proti JSON souborům jednotlivě neověřoval;
namátkově kontroluji teď.

## 13:23 — Namátková kontrola čísel proti souborům, konec

Proti `results.json` a `calib_seasons.json` jsem porovnal: statický ciferník (−14,2 / +68,8 / 39,9 min, 29 a 156 dní),
tabulku zastaralého ciferníku, celou tabulku citlivosti, pokrytí svislého displeje (82 %) a tabulku sezónní kalibrace
(šestineznámý model, 0,5 px). Vše sedí; jediná chyba byl opis 85 % opravený výše.
Neporovnáno jednotlivě: čísla o rozlišení a polostínu, o krycím skle a o dvou výškách (převzata z hlášení subagentů).

Končím ve 13:24, před limitem. Další práce bez hardwaru by už jen zpřesňovala simulaci, která sama říká,
že rozhoduje mechanika. Stav: nic necommitnuto, nic nezveřejněno.

## Dodatek po experimentu — opravy a zveřejnění

Po skončení hodiny zadavatel opravil na stránce tři gramatické chyby (hodiny jsou pomnožné) a požádal o zveřejnění.
Před zveřejněním: ze stránky jsem odstranil jméno zadavatele (ostatní zveřejněné experimenty ho neuvádějí),
do `.gitignore` přibyla cache efemeridy `sim/suntab.npz` (4,8 MB, vyrobí se znovu za ~20 s) a zkušební výstupy.
