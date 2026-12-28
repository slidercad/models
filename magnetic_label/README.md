# Magnetic Label

Text label with magnets in the back, for steel toolbox drawers, shelves and racks.

## Features

- Raised, engraved or flush letters in any font on your computer
- Plate sized to the text, or a fixed size so a set of labels matches
- Optional raised frame
- Magnets spaced along the back for you, or placed where you want them
- Two-color printing with or without a multi-material printer

## Measuring and Fit

Pick your magnets under **Magnet**. If yours measure differently from the listed size, add their real size to the [Magnet Disc](../specs/magnet_disc/) spec and pick that.

Lower **Clearance** for a tighter press fit, or raise it if you plan to glue the magnets in.

## Parameters

### Auto Size

With this on, the plate leaves the padding free between the text and the frame on every side. With it off, text is never shrunk to fit: the sliders stop where it would run into the frame or the edge, and longer words than that are an error. Use a smaller **Font Size**, a larger plate, or turn it on.

### Base Thickness

The plate gets thicker than this when the magnets need it. Engraved and flush letters cut into the plate too, so they add to the thickness. The slider starts at the thinnest plate that has room for them. To go thinner, lower **Min Floor Thickness** first.

### Magnets

The plate has to be a little taller than the magnets, and sizes that do not fit are greyed out. If a plate is too narrow for the magnets you asked for, it gets as many as fit side by side.

## Printing

### Two Colors on Any Printer

1. Set **Mode** to `embossed`.
2. In the slicer, add a color change at the layer where the plate ends and the letters begin.

The letters and the frame come out in the second color.

### Two Colors with a Multi-Material Printer

1. Set **Mode** to `flush` and export a STEP file.
2. Open it in the slicer as a single object with multiple parts.
3. Give the plate and the letters different filaments.
4. Lay the label face down. On a textured sheet this gives a smooth face with no visible letter edges.

## Notes

To make a whole set at once, list the texts in `BATCH_LABELS` near the top of `magnetic_label.py`, change the last line to `main(export="stl")`, and run the file.
