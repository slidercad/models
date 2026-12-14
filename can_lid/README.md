# Can Lid

Parametric snap-on storage lid for rolled-rim aluminum beverage cans (soda, sparkling water, slim cans) and steel food/soup cans. Supports both flexible filaments (**TPU** stretch-fit) and rigid plastics (**PLA / PETG / PCTG** with compliant flexure relief slots).

## Key Features

- **Rolled-Rim Retention**: Configurable `rim_diameter`, `rim_height`, `fit_tolerance` (negative for TPU stretch-fit, positive for rigid clearance), and under-rim `snap_bead`.
- **Flexible or Rigid Printing**: Default solid skirt for TPU stretch-fit, or enable `flex_slots` for compliant cantilever relief slots with strain-relief roots in rigid filaments.
- **Ergonomic Pull Tab**: Composes [`components/pull_tab`](../components/pull_tab/) for a flared lift tab with traction ribs and optional hanging hole.
- **Optional Extras**: Inner splash-guard countersink ring (`inner_seal`), top nesting rim (`stacking_rim`), and a quick-print hollow `test_ring` mode for checking rim fit before printing a full lid.

## Presets (`presets.json`)

| Preset | Description |
| :--- | :--- |
| **Beverage Can 12/16 oz (202 End)** *(default, verified in Prusament TPU95A)* | 54 mm rim standard soda, beer, and sparkling water cans (TPU stretch-fit). |
| **Beverage Can 12/16 oz (Rigid PLA/PETG)** | 54 mm rim standard beverage can with 6 skirt flexure slots for rigid plastics. |
| **Slim / Sleek Beverage Can (200 End)** | 50 mm rim sleek 12 oz seltzer and 8.4 oz energy drink cans. |
| **Standard Food Can 14.5-15 oz (300x407)** | 75 mm rim standard vegetable, bean, and soup cans (medium pull tab). |

## Usage

```bash
python can_lid/can_lid.py
```

Pass `--export stl` or `--export step` (and optional `--preset <key>`) when running `can_lid.py` to export into the root `exports/` directory, or open the model directly in **SliderCAD**.
