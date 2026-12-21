# Offline checks

From the repository root, install the reproduction dependencies and run

```shell
python -m papyrus_front.build --native --test
python -m experiments.distance
python -m pytest -q
node tests/gallery.cjs
```

The Rust tests cover block and packed-bit boundaries. The Python suite checks oriented sampling, bounded caching, malformed input, a two-layer cylinder, one- and multi-edge traces, masking, exact anchor preservation, CLI operation and tifxyz round trips. It also checks the checkpoint and recorded protocol, training masks, triangle residuals, cross-section geometry, scan interpolation across eight blocks, gallery dimensions, strict failure threshold and missing-block handling.

The optional Node test exercises the viewer controller with a recording canvas. It checks all seven sites at two widths, switches methods and slices, exercises pan and zoom, and verifies image extents. It does not validate browser font metrics or replace visual inspection.

No network or scroll downloads are needed to run these tests. See the [reproduction notes](../experiments/README.md) for the separate data-dependent evaluation.
