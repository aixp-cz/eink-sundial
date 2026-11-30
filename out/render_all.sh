cd "$(dirname "$0")/.."
P=.venv/Scripts/python
C="--lat 50.0755 --lon 14.4378 --facing-az 180 --pin-x 400"
$P -m sundial.render --date 2026-06-21 $C --pin-y 360 --out out/dial_flat_summer.png --marks out/dial_flat_summer.json
$P -m sundial.render --date 2026-06-21 $C --pin-y 120 --out out/dial_flat_summer_py120.png
$P -m sundial.render --date 2026-12-21 $C --pin-y 360 --out out/dial_flat_winter.png --marks out/dial_flat_winter.json
$P -m sundial.render --date 2026-03-20 $C --pin-y 360 --out out/dial_flat_equinox.png --marks out/dial_flat_equinox.json
$P -m sundial.render --date 2026-12-21 $C --tilt 90 --pin-y 60 --out out/dial_vertical_south.png --marks out/dial_vertical_south.json
$P -m sundial.render --date 2026-11-30 $C --pin-y 360 --event "12:30 Oběd" --event "14:00 Porada" --out out/dial_today_events.png --marks out/dial_today_events.json
