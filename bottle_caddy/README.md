# Bottle Caddy

Parametric, 100% support-free benchtop and Gridfinity storage caddy for cylindrical bottles—pre-configured for **Team Losi Racing (TLR) 2 oz shock oil 6-packs** (~35.5 mm OD) and adaptable to diff fluids, CA/tire glue, threadlocker, and hobby paint dropper bottles.

## Key Features

- **Flexible Bottle Sizing**: Configure nominal bottle outer diameter, diametral fit clearance, and well wall height.
- **Grid & Staggered Packing**: Choose an aligned `grid` layout or hex-offset `staggered` rows for tighter benchtop footprints. Staggered rows end how you like: `offset` lets odd rows overhang to the right, `trim` drops a well so both X edges stay flush, and `extend` adds a well so odd rows bulge symmetrically on each side.
- **Flat or Gridfinity Base**:
  - Flat base with either a rounded `rectangular` block or contour-hugging `scalloped` outer walls.
  - Auto-sized 42 mm Gridfinity modular base via [`components/gridfinity_base`](../components/gridfinity_base/) (the default 3×2 TLR 2 oz 6-pack fits cleanly inside a **3×2 Gridfinity** footprint at 125.5 × 83.5 mm).
- **Support-Free Ergonomics**: Conical top lead-in chamfers on every well, optional U-shaped label-viewing / finger-grip windows on outer rows, solid drip-catching floor by default (with optional bottom drain holes), and a 15 mm single-well `test_fit` collar mode.

## Presets (`presets.json`)

| Preset | Description |
| :--- | :--- |
| **TLR 2oz Shock Oil 6-Pack (3×2 Flat)** *(default)* | 3×2 flat-base pit caddy for 6 TLR 2 oz shock oil bottles (~35.5 mm OD) with viewing windows and drip-catching floor. |
| **TLR 2oz Shock Oil 6-Pack (Gridfinity 3×2)** | Same 6-bottle layout on a standard 3×2 Gridfinity base (125.5 × 83.5 mm). |
| **TLR 2oz Shock Oil 6-Pack (Staggered Scalloped)** | Compact hex-staggered 6-bottle benchtop tray with contour-hugging scalloped walls. |
| **Bottle Single Test-Fit Collar (15 mm)** | Fast-printing single open-bottom collar to verify bottle diameter and clearance before printing the full caddy. |

## Usage

```bash
python bottle_caddy/bottle_caddy.py
```

Set `EXPORT_STL = True` or `EXPORT_STEP = True` at the top of `bottle_caddy.py` to export into the root `exports/` directory, or open the model directly in **SliderCAD**.
