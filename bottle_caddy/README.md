# Bottle Caddy

Parametric, 100% support-free benchtop and Gridfinity storage caddy for cylindrical bottles—pre-configured for **Team Losi Racing (TLR) 2 oz shock oil 6-packs** (~35 mm OD) and adaptable to diff fluids, CA/tire glue, threadlocker, and hobby paint dropper bottles.

## Key Features

- **Flexible Bottle Sizing**: Configure nominal bottle outer diameter, diametral fit clearance, and well wall height.
- **Grid & Staggered Packing**: Choose an aligned `grid` layout or hex-offset `staggered` rows for tighter benchtop footprints. Staggered rows end how you like: `offset` lets odd rows overhang to the right, `trim` drops a well so both X edges stay flush, and `extend` adds a well so odd rows bulge symmetrically on each side.
- **Flat or Gridfinity Base**:
  - Flat base with either a rounded `rectangular` block or contour-hugging `scalloped` outer walls.
  - Auto-sized 42 mm Gridfinity modular base via [`components/gridfinity_base`](../components/gridfinity_base/) (the default 3×2 TLR 2 oz 6-pack fits cleanly inside a **3×2 Gridfinity** footprint at 125.5 × 83.5 mm).
- **Support-Free Ergonomics**: Conical top lead-in chamfers on every well, optional U-shaped label-viewing / finger-grip windows on outer rows, solid drip-catching floor by default (with optional bottom drain holes), and a 15 mm single-well `test_fit` collar mode.
- **Case Magnets**: Optional magnet pockets in the top face, so two copies of the same caddy close into a carrying case (see below).

## Case Magnets

Turn on **Case Magnets**, print the caddy twice, and flip one onto the other: the bottles reach into both halves and keep them lined up, and the magnets hold them shut. Set the wall height to at least half the bottle height so the case closes, and turn off the viewing windows if you want it fully enclosed.

- **Magnet Size**: Picked from the shared [Magnet Disc spec](../specs/magnet_disc/), 6 × 2 mm by default. If your magnets measure differently, add their real size to the spec once and pick it here and in any other model that uses magnets. **Diametral Clearance** and **Recess** stay on the caddy, because how tightly a magnet sits is this part's decision, not the magnet's.
- **Placement**: The pockets go wherever there is room, in the web where wells meet or in the corners and edges of a rectangular block, with at least 0.8 mm of plastic around each one.
- **Magnet Count**: Auto uses every spot that fits. Each pocket has to land on another pocket when the lid flips, so pockets come in mirror-image sets: on a layout that mirrors both ways, a pocket off both center lines brings three others with it, and one on a center line brings one. Only some counts are therefore possible, and any other count is an error that lists them. A set count takes the outermost combination.
- **Polarity Style**:
  - `matched_pair` (default): push every magnet into one half with the same pole facing up, and every magnet into the other half with the opposite pole up (flip the stack of magnets between halves). The two halves then only close with each other.
  - `interchangeable`: a small dot in a pocket's floor means its magnet goes in the other way up. Load every half the same way and any two copies close together. A pocket on a center line would meet its own twin, which always repels, so this style leaves the center lines empty and has fewer spots and fewer possible counts.
- **Which way to flip**: Grids and honeycombs close whichever way you flip the lid. Layouts that only mirror one way close only along that axis.
- **Layouts**: Staggered rows with `offset` ends and an even number of rows are not the same when mirrored, so they cannot close on a copy of themselves: use `trim` or `extend`. The honeycombs only fit 6 mm magnets with dividers of about 4.2 mm; with the default 2.4 mm dividers, pick the 4 × 2 mm size. A scalloped grid has no room, because its outer walls do not meet between wells.

## Presets (`presets.json`)

| Preset | Description |
| :--- | :--- |
| **2oz Bottle 6-Pack - Flat Base** *(default)* | Flat-base pit caddy sized for 6 TLR brand 2oz shock oil bottles (~35 mm OD) with label-viewing windows |
| **2oz Bottle 6-Pack - 3x2 Gridfinity Base** | Gridfinity-base pit caddy sized for 6 TLR brand 2oz shock oil bottles (~35 mm OD) with label-viewing windows |
| **2oz Bottle 7-Pack - Honeycomb** | Compact hex-staggered 7-bottle benchtop caddy in a 2-3-2 honeycomb with contour-hugging scalloped walls and solid sides, for TLR 2 oz shock oil bottles |
| **2oz Bottle 13-Pack - Magnetic Case** | Hex-staggered 13-bottle caddy in a 4-5-4 honeycomb with scalloped walls and 12 interchangeable 6x2 mm case magnets: print two and close them into a carrying case for TLR 2 oz shock oil bottles |
| **Test Fit Collar - 2oz Bottle** | Fast-printing 35x15mm collar to verify bottle outer diameter and clearance before printing the full caddy. Fits 2oz shock oil bottles. |

## Usage

```bash
python bottle_caddy/bottle_caddy.py
```

Pass `--export stl` or `--export step` (and optional `--preset <key>`) when running `bottle_caddy.py` to export into the root `exports/` directory, or open the model directly in **SliderCAD**.
