# Diwan-e-Hisaab logo ("Mohr", the seal)

The owner approved this logo on 2026-12-08 for the rename from KharchaBook to **Diwan-e-Hisaab** (short name **Diwan**). It is not used in the app yet. It goes in with the rename release (Windows 2.9.0, Android 1.1.0).

## Design
- **Tile:** a rounded square with a green gradient from `#14906b` to `#0a5a43`.
- **Seal:** a white ring, and inside it a gold ring (`#c9a227`).
- **Letter:** the Nastaliq letter د (for Diwan).
- **Wordmark:** "Diwan-e-Hisaab" in Inter Display Bold, with "-e-" in `#12805f`. The dark version uses `#2dd4a8` for "-e-". Under it is "دیوانِ حساب" in Noto Nastaliq Urdu Bold.
- **Text as outlines:** all text is stored as outlines, so it looks the same on every PC.
- **Fonts and license:** both fonts use the SIL Open Font License; the license files are in this folder.

## Which file to use
| Use | File |
|---|---|
| 16 and 20 px | `svg/diwan-mark-tiny.svg` (tile and letter only) |
| 24 and 32 px | `svg/diwan-mark-small.svg` (one thick ring) |
| 40 px and larger | `svg/diwan-mark.svg` |
| Windows exe, installer, tray | `diwan.ico` (8 sizes, 16 to 256 px) |
| Android launcher | `android/mipmap-*/`. The adaptive icon uses the foreground, background and monochrome layers; every part fits inside the 66 dp safe circle. |
| Play Store | `android/play-store-512.png` |
| PDF reports | `pdf/report-header-wordmark.png`, `pdf/report-mark-256.png`, `pdf/watermark-mono-green-1024.png` |
| Print, stamp, one colour | `svg/diwan-mark-mono-{green,black,white}.svg` |
| Header with the name | `svg/diwan-wordmark(-dark).svg` |
| Splash, store listing | `svg/diwan-stacked(-dark).svg` |

Open `preview.html` to see every version.

## Rebuild
The scripts are in `source/`.
1. Run `text2path.py`, which needs `fonttools` and `uharfbuzz` plus the two OFL fonts. It writes `glyphs.json`, which is already included here.
2. Run `python -I build.py`, which writes the SVGs, `render-jobs.json` and `preview.html`.
3. Run `node render.cjs <playwright package> <out dir>`, which writes the PNGs with Edge.
4. Build the `.ico` from the `png/mark-*.png` files with Pillow.

The scripts expect the original layout (`fonts/` and `glyphs.json` beside them, output in `final/`). Adjust the paths if you run them from here.
