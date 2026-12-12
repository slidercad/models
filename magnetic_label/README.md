# Parametric Magnetic Label Generator

A fully parametric 3D printable magnetic label generator built with `build123d`. Designed for toolbox drawers, storage bins, rack panels, and workshop organization.

---

## Features

- **Adaptive Sizing**: Fixed `sizing.width` × `sizing.height` (default 100 × 16 mm), or `sizing.auto_size` to fit the plate to the text plus padding. Text that would run off a fixed plate is reported as an error.
- **Typography Controls**:
  - Font size, font family (e.g. Arial, FreeSans, Helvetica), and styles (`bold`, `regular`, `italic`, `bold_italic`).
  - True geometric vertical centering (`Align.CENTER`) and horizontal alignment (`center`, `left`, `right`).
- **3 Text Rendering Modes**:
  - `embossed`: Raised letters protruding from the front face (ideal for layer-height filament swaps).
  - `debossed`: Recessed letters engraved into the front face.
  - `flush`: Inlay text modeled as mating solid bodies for multi-color AMS 3D printing.
- **Round Press-Fit Magnets**:
  - The magnet size comes from the shared [Magnet Disc spec](../specs/magnet_disc/): pick any size from 2×1 to 15×2 mm (10×2 by default) or 1/4×1/8 in, or add your own measured size there once and pick it here and in every other model that uses magnets.
  - A preview shows the magnets seated in their pockets (reference only, never exported).
  - Configurable press-fit tolerance and sub-flush pocket depth allowance.
  - Symmetrical auto-spacing across the plate or manual magnet count/positions.
  - Automatic base thickness check to guarantee minimum solid floor thickness behind magnets.
- **Perimeter Styling**: Rounded corners (`plate.corner_radius`), top chamfer bevel (`plate.top_chamfer`), and optional raised border rim (`border.enabled`).
- **Master Magnet Toggle**: Enable or disable rear magnet pockets (`magnets.enabled`) without losing the chosen magnet size.
- **Batch Processing**: Supply a Python list of strings to batch-generate and export a whole set of labels in one run.

---

## Presets

- **Default**: 100 × 16 mm plate, 12 mm bold embossed text, 10 × 2 mm magnets.
- **Small Label - 6 × 2 mm Magnets** (`presets.json` → `small_label_6x2_magnets`): auto-sized plate with 8 mm text. It picks the Magnet Disc spec's 6 × 2 mm size by reference, so if you correct that size in the spec, this preset follows.

---

## Quick Start

Open `magnetic_label.py`, adjust `MagneticLabelParams` at the top of the file, and run:

```bash
python3 magnetic_label.py
```

If you have the standalone viewer running (`python -m ocp_viewer` at `http://127.0.0.1:3939`) or the **OCP CAD Viewer** extension open in VS Code, an interactive 3D preview with contrasting colors and metallic magnet placement will display automatically.

---

## Batch Generation

In `magnetic_label.py`, add your labels to `BATCH_LABELS`:

```python
BATCH_LABELS = [
    "M3 BOLTS",
    "M4 BOLTS",
    "M5 BOLTS",
    "LOCK NUTS",
    "WASHERS",
    # Per-label overrides are also supported:
    # ("SPECIAL ITEM", {"font_size": 10.0, "mode": "flush"}),
]
```

Then change the last line of the file to `main(stl=True)`. Running `python3 magnetic_label.py` will generate all labels, export `.stl` files to the gitignored repo-root `exports/` directory, and arrange them stacked in the 3D viewer.

Alternatively, import `batch_generate` into your own scripts:

```python
from magnetic_label import (
    MagneticLabelParams,
    MagnetPocketParams,
    TextParams,
    batch_generate,
)
from specs.magnet_disc import MagnetDiscParams

params = MagneticLabelParams(
    text=TextParams(font_size=10.0),
    magnets=MagnetPocketParams(magnet=MagnetDiscParams(diameter=6.0, thickness=2.0)),
)
batch_generate(["RESISTORS", "CAPACITORS", "DIODES"], defaults=params, do_export_stl=True)
```

---

## 3D Printing & Slicing Tips

### Method 1: Layer-Height Color Swap (Single Extruder / Zero Waste)
* Set `text.mode` to `embossed` (the default).
* Leave `border.enabled` on for a raised framed badge look.
* In your slicer (PrusaSlicer, Bambu Studio, OrcaSlicer), add a **pause** or **color change** where the plate ends and the letters begin: $Z = 3.0\text{ mm}$ by default (the plate thickness, which grows if the magnets need it).
* The printer switches filament and prints the raised letters and outer rim in the accent color with zero purged waste.

### Method 2: Multi-Color Flush Printing (Bambu AMS / Prusa MMU)
* Set `text.mode` to `flush` and run the file with `main(step=True)` as its last line.
* The generator exports a single unified `..._multibody_assembly.step` file.
* Drag the `.step` file into Bambu Studio / OrcaSlicer and select **"Load as single object with multiple parts"**.
* Assign Filament 1 to the Base and Filament 2 to the Text Inlay.
* **Pro-tip**: Flip the label 180° so the front face prints **face-down on a textured PEI plate** for a smooth, flush finish with no visible letter layer lines.
