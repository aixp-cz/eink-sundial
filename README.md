# E-ink sluneční hodiny

Na displeji e-ink (Živý obraz, ESP32, typicky 7,5" 800x480, 1 bit, rozteč pixelu 0,204 mm) je kolmo k ploše přilepený hřebík. Server každý den překreslí číselník tak, aby špička stínu hřebíku ukazovala občanský čas (Europe/Prague včetně letního času). Časová rovnice, rozdíl zeměpisné délky, letní čas i orientace displeje jsou zahrnuty v kresbě: křivka je dráha špičky stínu pro dnešní datum a značky na ní jsou po 10 minutách (delší po 30 min a po hodině, hodiny číslované).

Tečkované paprsky z paty hřebíku míří ke špičce stínu v celých hodinách. Když je stín dlouhý (zima) a špička opustí displej, čas se dá číst podle směru stínu; číslo hodiny je u okraje, kde paprsek displej opouští. Spodních 34 px je patička: datum, pravé poledne, časová rovnice, východ, západ a doba, kdy špička stínu leží na ploše.

## Spuštění

```
.venv/Scripts/python server.py              # 127.0.0.1:8765
.venv/Scripts/python server.py --host 0.0.0.0 --port 8765
```

Jen standardní knihovna + Pillow (a tzdata na Windows). Nápověda je na `/`, obrázek na `/dial.png`, značky (JSON pro ověření) na `/dial.json`.

CLI bez serveru:

```
.venv/Scripts/python -m sundial.render --date 2026-06-21 --lat 50.0755 --lon 14.4378 \
  --facing-az 180 --tilt 0 --pin-x 400 --pin-y 360 --pin-h 20 \
  --out out/dial.png --marks out/dial.json --event "14:00 Porada"
```

Ukázky (`out/`): `dial_flat_summer`, `dial_flat_winter`, `dial_flat_equinox`, `dial_vertical_south`, `dial_today_events` (PNG + JSON).

## Nastavení v Živém obraze

V administraci zařízení zvolte zdroj obrazu "URL" a zadejte adresu serveru dostupnou z internetu (server musí být za reverzní proxy nebo s přesměrovaným portem; z lokálního stroje samotného ji služba nestáhne):

```
http://HOST:8765/dial.png?lat=50.0755&lon=14.4378&w=EPAPER-SIRKA&h=EPAPER-VYSKA&az=180&tilt=0&px=400&py=360&ph=20
```

Zástupné hodnoty `EPAPER-SIRKA` / `EPAPER-VYSKA` Živý obraz nahradí rozměrem displeje; jakákoli neplatná hodnota parametru se nahradí výchozí. Obraz je 1bitové PNG bez odstínů šedi.

### Varianta bez serveru

Ciferník závisí jen na datu, takže ho lze na celý rok vyrobit předem a nahrát na libovolný statický hosting:

```
.venv/Scripts/python tools/prerender_year.py --year 2026 --lat 50.0755 --lon 14.4378 \
  --facing-az 180 --tilt 0 --pin-x 400 --pin-y 360 --pin-h 15 --out out/year
```

Vznikne 366 souborů `MM-DD.png` (pro rok 2026 dohromady 1,22 MB). V Živém obraze pak stačí URL
`https://VAS-HOSTING/dial/DATUM-MM-DATUM-DD.png`; zástupné texty `DATUM-MM` a `DATUM-DD` služba nahradí aktuálním datem.
V rozvrhu obnovování nastavte jedno připojení denně krátce po půlnoci. Soubory platí pro jeden rok a jedno umístění hřebíku.

## Kalibrace

Podle simulace se hřebík přilepený od oka mýlí o 11–15 minut (medián). `sim/calibrate.py` a `sim/calib_scaling.py`
umějí z odečtů polohy špičky stínu dopočítat orientaci displeje i skutečnou výšku a polohu hřebíku.
Jeden kalibrační den nestačí na celý rok a kalibrace o rovnodennosti je nepoužitelná; funguje kalibrace ze dvou dnů
zhruba půl roku od sebe s odečtem na zlomek pixelu (z fotografie). Podrobnosti a čísla jsou v `REPORT.md`.
Kalibrace zatím není napojená na renderer jinak než ručním zadáním nalezených parametrů.

## Parametry

| parametr | význam | výchozí |
|---|---|---|
| `lat`, `lon` | zeměpisná šířka / délka (°) | 50.0755, 14.4378 |
| `tz` | časová zóna | Europe/Prague |
| `date` | datum `YYYY-MM-DD` | dnes v `tz` |
| `w`, `h` | rozměr displeje (px) | 800, 480 |
| `pitch` | rozteč pixelu (mm) | 0.204 |
| `az` | azimut, kam displej směřuje (° od severu; 180 = jih) | 180 |
| `tilt` | sklon (0 = vodorovně, 90 = svisle na zdi) | 0 |
| `roll` | natočení displeje v jeho rovině (°) | 0 |
| `px`, `py` | pata hřebíku (px od levého horního rohu aktivní plochy) | w/2, 120 |
| `ph` | výška hřebíku nad plochou (mm) | 20 |
| `glass` | tloušťka krycího skla mezi špičkou hřebíku (patou) a vrstvou e-inku (mm) | 0 |
| `gn` | index lomu krycího skla | 1.5 |
| `ev` | událost `HH:MM\|Popis`, lze opakovat | - |

## Hřebík se dvěma výškami (volitelné)

Na stejné ose může být kromě špičky (výška `--pin-h`) i kulička/límec ve výšce `--pin-h2` (např. 6 mm; STL: `tools/gnomon_stl.py --bead-z 6 --bead-d 2.5`). Číselník pak kreslí i druhou, tenkou křivku (stín kuličky) s ticky po půlhodině a malými hodinami; křivky jsou popsány „špička" a „kulička". Vysoká špička čte jemně, ale v zimě stín opouští displej; nízká kulička zůstává na ploše, ale pohybuje se pomaleji. Čte se ta křivka, která je ten den na ploše. Bez `--pin-h2` je výstup beze změny; v marks JSON přibude `marks2` a `pin_h2_mm`. Srovnání pokrytí a rozlišení: `tools/two_heights.py`, `out/experiments/two_heights.json`.

## Montáž hřebíku

Hřebík (špendlík, tenký drát) musí stát kolmo k ploše displeje. Pata je v pixelu `px`, `py` měřeném od levého horního rohu aktivní plochy (1 px = 0,204 mm; od rohu tedy `px * 0,204` mm doprava a `py * 0,204` mm dolů). Výška nad plochou musí odpovídat `ph` (výchozí 20 mm); chyba ve výšce zkresluje všechny polohy úměrně. Vodorovný displej orientujte horním okrajem na sever (`az=180` znamená, že "nahoře" je sever).

Vodorovně ležící displej s `az=180`: stín padá od slunce, tedy na sever, na displeji směrem nahoru. Pata proto patří do spodní části (doporučeno `py=360`, ne 120): v létě je stín u paty krátký (poledne ~49 px), v zimě dlouhý (poledne ~330 px) a při `py=120` by v zimě špička vždy ležela mimo displej. Při `py=120` se v létě vejde jen zlomek křivky.
Svisle na jižní stěně (`tilt=90`, `az=180`, např. `py=60`) je křivka malá a leží pod patou.

## Krycí sklo

Hřebík stojí na krycím skle, ale číselník je kreslen ve vrstvě e-inku o `glass` mm níž. Paprsek ze špičky hřebíku dopadne na povrch skla, láme se (Snellův zákon, index `gn`) a do vrstvy e-inku dojde o `glass * tan(θr)` dál od paty, kde `sin θr = sin θi / gn`. Hodnotu `glass` (CLI `--glass-mm`, `--glass-n`) zadejte, pokud je displej pod sklem; výchozí 0 znamená bez korekce. Číselník je nutné číst pohledem kolmo na displej; paralaxa šikmo pohledu není zahrnuta.

## Omezení

- Funguje jen na přímém slunci; ve stínu nebo za mraků není žádný stín.
- Při nízkém slunci (zima, ráno, večer) špička stínu opouští displej; pak jde číst jen směr stínu podle tečkovaných paprsků.
- Slunce za displejem nebo téměř podél plochy (úhel k normále > 88°) se nekreslí.
- Poloha slunce je geometrická s korekcí lomu; přesnost je řádu minut, omezená hlavně přesností montáže hřebíku (kolmost, výška, poloha paty) a orientace displeje.
- Čtení času z tečkovaného paprsku je méně přesné než ze špičky na křivce.
- Paralaxa šikmého pohledu přes krycí sklo se neopravuje: číselník čtěte pohledem kolmo na displej.
- Nevyzkoušeno na skutečném zařízení.
