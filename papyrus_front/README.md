# Surface tracing API

The public entry points are [Field](field.py), [solve and extend](trace.py), [Corrector](correction.py) and the [tifxyz adapter](tifxyz.py). See the [installation and examples](../README.md) first. The regular CPU solver needs a binary surface prediction in the same voxel coordinates as the seed.

## Extend an edge in Python

```python
from pathlib import Path
import torch
from papyrus_front import tifxyz
from papyrus_front.correction import Corrector
from papyrus_front.field import Field
from papyrus_front.trace import extend

torch.set_num_threads(4)
model = Corrector()
chart = tifxyz.read(Path("input.tifxyz"))
# These indices and the factor are for a dense, 20-voxel input.
seed, pitch = tifxyz.seed_from_chart(chart, box=(28, 109, 61, 119), factor=4)
with Field.from_zarr("surface.zarr/0", workers=3, max_tiles=768) as volume:
    out = extend(
        volume, seed, 88, side="right", pitch=pitch, overhang=False, corrector=model
    )
tifxyz.write("grown.tifxyz", out)
```

The box uses row start, column start, row stop and column stop. Stops are exclusive. Subdivision interpolates only the selected seed and restores every original sample at its corresponding grid location. With a factor of four it inserts three samples between adjacent points. The CLI also accepts an explicit input pitch if the metadata are missing or incorrect. Remesh an anisotropic grid separately.

## Fill a missing rectangle

```python
import numpy as np
from papyrus_front import tifxyz
from papyrus_front.field import Field
from papyrus_front.trace import solve

chart = tifxyz.read("with-hole.tifxyz")
s = np.zeros_like(chart.valid)
s[24:104, 24:104] = True
with Field.from_zarr("surface.zarr/0") as volume:
    out = solve(volume, chart.xyz, chart.valid, s, pitch=chart.pitch)
tifxyz.write("filled.tifxyz", out)
```

This example runs the geometric stage alone. To add the learned correction pass, supply `corrector=model`. Call `solve` on a grid already near five voxels per cell. Select one filled rectangular mask of missing vertices per call. Unknown cells outside the target are permitted. Do not ask it to overwrite an observed vertex. For deliberate withholding tests remove the region from the known mask. The library scrubs all unknown coordinates to −1 before calibration, even if the array still contains the original values.

## Data contract

| Field | Meaning |
| --- | --- |
| Volume | Three-dimensional level-zero binary array in z, y, x order. Boolean or unsigned samples encoded as 0/1 or 0/255 |
| Coordinates | Floating array with shape (rows, columns, 3). Each point stores x, y, z in native voxel units |
| Known and target | Disjoint Boolean arrays of chart shape. Use a dense strip, a frame, opposing sides or supported patches |
| Output | Float32 chart with the invalid triple (−1, −1, −1). Validity, preserved anchors and the requested area are separate masks |
| Diagnostic | `support` is the network mass within two depth bins of its expected shift. Elsewhere it is NaN. High values can occur on the wrong layer |

A seed or target needs at least four rows and four columns. `solve` checks that the typical spacing and area are plausible for the requested pitch. Values outside 3.5–6.5 voxels per cell are rejected. Float32 anchors are preserved exactly. Higher-precision inputs are converted once to float32.

With a single complete seed edge, the default trace continues 6% beyond the requested width and widens by about 7.5% at each end. This can cover a target even when the new coordinates slide along the sheet. `out.requested` excludes that extra area. `out.added` includes every valid prediction. An unsupported part of the original canvas may be cropped. `out.source_origin` gives the offset of the input canvas in output rows and columns. For `extend`, the canvas already includes the requested blank rows or columns. To locate the seed itself use the bounds of `out.known`. Disable overhang for a fixed-size extension.

`Field(array)` accepts NumPy arrays, memory maps and array-like objects with slices. `Field.from_tiles(shape, fetch)` calls `fetch((iz,iy,ix), (nz,ny,nx))` for aligned 192³ tiles. Return the actual unpadded z, y, x extent. Each cached block occupies 884,736 bytes after packing. A cache of 768 blocks reserves 648 MiB plus the map and transient buffers. Exhaustion raises an exception. Reuse one field for adjacent traces and close it before changing areas. Independent concurrent solves require separate instances.

## Review

Inspect the original CT in orthogonal sections, including the far edge, before growing again. A dense valid mask only certifies that vertices are within the volume. Smoothing can contract unsupported outer rows in the tangent plane. In a flat synthetic two-sided repair the ends moved inward about 2.1 voxels at a five-voxel pitch, while the normal error stayed below 0.001 voxel. Sharp folds can produce wrong-layer runs and blank regions can give the geometry too little evidence.

See [the algorithm](../METHOD.md), [the benchmark](../results/README.md) and [the difficult example](../gallery/w059-L2-comparison.jpg).
