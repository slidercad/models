# SliderCAD Models

The official model library for [SliderCAD](https://slidercad.com): parametric parts for 3D printing, written in Python with [build123d](https://build123d.readthedocs.io/). Open a model in SliderCAD to adjust it with sliders and export it, or run it as an ordinary Python script.

---

## Models

| Model | Description |
| :--- | :--- |
| [Bottle Caddy](bottle_caddy/) | Holds round bottles on a flat or Gridfinity base, and can close into a magnetic case |
| [C-Clip](c_clip/) | Snaps onto a rod or shaft to keep parts from sliding along it |
| [Can Lid](can_lid/) | Snap-on lid for drink and food cans |
| [Gridfinity Bin](gridfinity_bin/) | Storage bin with snap-in labels, scoops and dividers |
| [Magnetic Label](magnetic_label/) | Text label with magnets in the back |
| [Rack Bracket](rack_bracket/) | L-shaped bracket for holding equipment in a 19-inch or 10-inch rack |
| [Rack Panel](rack_panel/) | Blank or vented front panel for a 19-inch or 10-inch rack |
| [Shaft End Cap](shaft_end_cap/) | Push-on cap that stops spools sliding off a rod |
| [Spacer](spacer/) | Straight, L, T and cross spacers for drawers and enclosures |
| [T-Slot Cable Clip](tslot_cable_clip/) | Quarter-turn or snap-in cable clip, zip-tie saddle, and flush slot cover |
| [T-Slot Corner Gusset](tslot_gusset/) | 90° bracket for joining two T-slot extrusions |
| [T-Slot End Cap](tslot_end_cap/) | Friction-fit end cap for single and multi-unit T-slot extrusions |
| [T-Slot Joining Plate](tslot_joining_plate/) | Flat straight, L, T or cross plate for joining T-slot extrusions |
| [T-Slot Nut](tslot_nut/) | Slide-in or drop-in T-nut for a jam (thin) nut, another nut, a heat-set insert, or a printed thread |
| [T-Slot Panel Mount Block](tslot_panel_mount_block/) | Holds a panel flush with a T-slot frame using a quarter-turn lug |
| [T-Slot Tube & Box Mount](tslot_tube_box_mount/) | Holds a round tube, power brick or small enclosure on a T-slot extrusion |
| [T-Slot Utility Hook](tslot_hook/) | Quarter-turn or bolted hook for hanging cables, hoses and tools from an extrusion |

### Shared Components

Parts that the models above are built from. You can use them in your own models too.

| Component | Description |
| :--- | :--- |
| [Gridfinity Base](components/gridfinity_base/) | Gridfinity feet, with optional magnet pockets and screw holes |
| [Gridfinity Label Holder](components/gridfinity_label_holder/) | Shelf with a snap-in slot for printed labels |
| [Gridfinity Stacking Lip](components/gridfinity_stacking_lip/) | Rim that the next bin stacks onto |
| [Pull Tab](components/pull_tab/) | Tab for pulling a lid off |
| [Rack Rails](components/rack_rails/) | The front rails of a rack, shown in previews |
| [T-Slot Extrusion](components/tslot_extrusion/) | Length of T-slot extrusion, shown in previews or printed as a test bar |
| [T-Slot Quarter-Turn Lug](components/tslot_quarter_turn_lug/) | Locking insert that drops into a T-slot and turns 90° |

### Shared Specs

A spec holds the size of something real that a model has to fit. If what you have is a different size, measure it and add a preset to the spec. Every model that uses the spec can then pick it.

| Spec | Description |
| :--- | :--- |
| [Equipment Rack](specs/equipment_rack/) | Dimensions of 19-inch and 10-inch racks |
| [Heat-Set Insert](specs/heat_set_insert/) | Sizes of brass threaded inserts and the holes they go in |
| [Machine Screw](specs/machine_screw/) | Thread, pilot and head dimensions for metric and inch machine screws |
| [Magnet Disc](specs/magnet_disc/) | Sizes of round magnets |
| [Nut](specs/nut/) | Sizes of jam, hex and square nuts |
| [T-Slot Profile](specs/tslot_profile/) | Slot dimensions and usual bolt size of common T-slot extrusions |

### Shared Helpers

Code helpers shared across models (`__role__ = "helper"`).

| Helper | Description |
| :--- | :--- |
| [`helpers/fasteners.py`](helpers/fasteners.py) | Fastener hole cutouts, the listed nuts and inserts, and printed internal threads |
| [`helpers/tslot.py`](helpers/tslot.py) | T-slot cross-section geometry, auto-sized T-slot bolts, alignment tabs and slot spacing |
| [`helpers/limits.py`](helpers/limits.py) | Slider limits that stop where a model can no longer be built |

---

## Using the Models

### In SliderCAD

1. Install [SliderCAD](https://github.com/slidercad/slidercad).
2. Choose **Download SliderCAD starter models** during setup, or clone this repository and add the folder in **Manage Libraries**.
3. Pick a model, adjust it and export it.

### From Python

```bash
pip install build123d slidercad ocp-vscode
python gridfinity_bin/gridfinity_bin.py
```

This shows the model in the [OCP CAD Viewer](https://marketplace.visualstudio.com/items?itemName=bernhard-42.ocp-cad-viewer) extension for VS Code. To save a file instead, add `--export stl --no-show`. Files go to the `exports/` folder, and `--preset <key>` picks a preset.

---

## Using Components in Your Own Library

List this library in your own `library.json`, and you can import its components and specs without copying them:

```json
{
  "requires": [
    { "id": "slidercad_models", "source": "github.com/slidercad/models" }
  ]
}
```

```python
from slidercad_models.components.pull_tab import PullTabParams, create as create_pull_tab
```

---

## License

[Apache License 2.0](LICENSE). You can use, change, print and share everything here, including commercially.
