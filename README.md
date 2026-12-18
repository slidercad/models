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

### Shared Components

Parts that the models above are built from. You can use them in your own models too.

| Component | Description |
| :--- | :--- |
| [Gridfinity Base](components/gridfinity_base/) | Gridfinity feet, with optional magnet pockets and screw holes |
| [Gridfinity Label Holder](components/gridfinity_label_holder/) | Shelf with a snap-in slot for printed labels |
| [Gridfinity Stacking Lip](components/gridfinity_stacking_lip/) | Rim that the next bin stacks onto |
| [Magnet](components/magnet/) | A disc magnet, shown in previews |
| [Pull Tab](components/pull_tab/) | Tab for pulling a lid off |
| [Rack Rails](components/rack_rails/) | The front rails of a rack, shown in previews |

### Shared Specs

A spec holds the size of something real that a model has to fit. If what you have is a different size, measure it and add a preset to the spec. Every model that uses the spec can then pick it.

| Spec | Description |
| :--- | :--- |
| [Equipment Rack](specs/equipment_rack/) | Dimensions of 19-inch and 10-inch racks |
| [Magnet Disc](specs/magnet_disc/) | Sizes of round magnets |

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
from slidercad_models.components.pull_tab import PullTabParams, create_pull_tab
```

---

## License

[Apache License 2.0](LICENSE). You can use, change, print and share everything here, including commercially.
