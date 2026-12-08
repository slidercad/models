# Parametric Rack Panels

Blank and vented front panels for 19-inch EIA-310 and 10-inch racks, built with `build123d`.

---

## Features

- **Any Rack, From One Spec**: The rack comes from the shared [Equipment Rack spec](../specs/equipment_rack/), and every dimension that has to agree with it is read from there:
  - **Width**: the panel is the rack's full panel width (482.6 mm for 19-inch, 254 mm for 10-inch).
  - **Height**: whole rack units of the rack's unit height, less `core.height_clearance` so neighbouring panels never bind.
  - **Ear slots**: on the rack's rail holes, sized for its screws.
  - **Ribs**: as long as the space between the rails allows.

  Switch the rack and the panel follows. A rack that is not in the list can be measured and saved in the spec, and then every rack model can use it.
- **Ear Slots**: `mounting.holes` picks the usual pair per unit (`outer`) or every rail hole (`all`). Slots are the screw diameter plus `mounting.clearance` tall, and `mounting.travel` longer than that across the ear to take up rail spacing tolerance.
- **Stiffening Ribs**: Top and bottom ribs on the back face stop a long printed panel from bowing. They end `stiffeners.rail_clearance` short of the rail opening on each side, so the panel still slides in.
- **Ventilation**: `vents.style = "slots"` cuts vertical slots between the ears, kept `vents.margin` clear of the ribs and the rail opening.
- **Rail Preview**: The rack's front rails are shown behind the panel as reference geometry, so you can see the ears land on the holes. They are never exported.

---

## Presets

- **1U Blank Panel** *(default)*: 1U blank panel with stiffening ribs, for a 19-inch rack with M6 cage nuts.
- **2U Vented Panel** (`presets.json` → `2u_vented_panel`): 2U panel with vertical ventilation slots.
- **10-inch 1U Vented Panel** (`presets.json` → `10_inch_1u_vented_panel`): picks the Equipment Rack spec's `ten_inch_m6_cage_nuts` preset by reference. The width, slot positions and rib length all come from it, and correcting that rack in the spec updates this preset too.

---

## Parameter Reference (`RackPanelParams`)

| Group / Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `rack` | Equipment Rack spec | 19-inch EIA-310, M6 cage nuts | The rack the panel fits, shown as a preset picker. Open the Equipment Rack spec to add a rack |
| `core.units` | `int` | `1` | Panel height in rack units |
| `core.thickness` | `float` | `3.0` | Front plate thickness in mm |
| `core.height_clearance` | `float` | `0.8` | Total height taken off the panel in mm (EIA-310 panels are 0.79 mm short) |
| `core.corner_radius` | `float` | `1.0` | Rounding on the panel's corners in mm |
| `mounting.holes` | `str` | `"outer"` | `"outer"`: top and bottom rail hole of each unit. `"all"`: every rail hole |
| `mounting.clearance` | `float` | `0.5` | Slot height over the rack screw diameter in mm |
| `mounting.travel` | `float` | `3.0` | Extra slot length across the ear in mm |
| `stiffeners.enabled` | `bool` | `True` | Add stiffening ribs behind the panel |
| `stiffeners.depth` | `float` | `8.0` | How far the ribs stand off the back face in mm |
| `stiffeners.thickness` | `float` | `2.4` | Rib thickness in mm |
| `stiffeners.rail_clearance` | `float` | `1.0` | Gap between each rib end and the rail opening in mm |
| `vents.style` | `str` | `"none"` | `"none"` for a blank panel, `"slots"` for ventilation slots |
| `vents.slot_width` | `float` | `3.0` | Width of each ventilation slot in mm |
| `vents.web` | `float` | `3.0` | Plastic between neighbouring slots in mm |
| `vents.margin` | `float` | `4.0` | Solid border around the slots in mm |

---

## Printing

The model is built standing in the rack, front face toward −Y. Lay it on its front face in the slicer: the ribs then point up and print without supports. A 19-inch panel is 482.6 mm wide, wider than most print beds; print a 10-inch panel, or split a 19-inch one in your slicer.

## Usage

```bash
python3 rack_panel.py
```

```python
from rack_panel import CoreParams, RackPanelParams, VentParams, create_rack_panel

params = RackPanelParams(core=CoreParams(units=2), vents=VentParams(style="slots"))
panel = create_rack_panel(params)
```
