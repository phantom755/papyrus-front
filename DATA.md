# Data, credit and reuse

## What is included

The [MIT license](LICENSE) covers our original source, tests and software documentation. We also grant MIT terms for our contribution to the correction model and its training code, subject to any rights in the underlying data. No license here expands the rights granted by a data provider.

The images, slice traces and gallery measurements derived from the scans are distributed under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Keep credit, the license link, the source references below and a description of changes. Follow the [Vesuvius Challenge data terms and asset-specific notices](https://scrollprize.org/data#licenses). The challenge lists CC BY-NC 4.0 as the default. Use the scan-derived material, including the model insofar as it incorporates that material, for noncommercial work consistent with those terms. The downloadable meshes, volumes and M7 fields retain their own licenses.

We include the small safetensors correction checkpoint. Public input meshes, upstream software, raw CT chunks, M7 blocks and generated training arrays are obtained or regenerated separately. The [input inventory](experiments/inputs.json) names the files, exact URLs, byte counts and SHA-256 digests for all 92 mesh files and 14 benchmark files. The block adapters address the dated Zarr arrays below.

## Scans and predictions

Credit the [Vesuvius Challenge scan dataset](https://scrollprize.org/data#how-to-cite). These are newer scans released directly by Vesuvius Challenge.

Giorgio Angelotti, Stephen Parsons, Sean Johnson, Elian Rafael Dal Prà, Johannes Rudolph, Paul Tafforeau, Alessandro Mirone, Paul Henderson, Hendrik Schilling, Forrest McDonald, David Josey, Youssef Nader, C. Seth Parker and W. Brent Seales. *Vesuvius Challenge – CT Scans of Herculaneum Papyri*. Vesuvius Challenge.

| Papyrus | µm/voxel | Native CT metadata | Surface metadata |
| --- | ---: | --- | --- |
| PHerc.0139 | 9.362 | [20250728140407](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0139/volumes/20250728140407-9.362um-1.2m-113keV-masked.zarr/0/.zarray) | [M7](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0139/representations/predictions/surfaces/20250728140407-surface-20260413222639-surface-m7-L0-th0.2.zarr/0/.zarray) |
| PHerc.0211 | 9.362 | [20250821151803](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0211/volumes/20250821151803-9.362um-1.2m-113keV-masked.zarr/0/.zarray) | [M7](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0211/representations/predictions/surfaces/20250821151803-surface-20260413222639-surface-m7-L0-th0.2.zarr/0/.zarray) |
| PHerc.0841 | 9.366 | [20250821151531](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0841/volumes/20250821151531-9.366um-1.2m-113keV-masked.zarr/0/.zarray) | [M7](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0841/representations/predictions/surfaces/20250821151531-surface-20260413222639-surface-m7-L0-th0.2.zarr/0/.zarray) |
| PHerc.1447 | 8.640 | [20250521151220](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1447/volumes/20250521151220-8.640um-1.2m-116keV-masked.zarr/0/.zarray) | [M7](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1447/representations/predictions/surfaces/20250521151220-surface-20260413222639-surface-m7-L0-th0.2.zarr/0/.zarray) |

The [public M7 model](https://huggingface.co/scrollprize/surface_m7_nnunet) is credited to the M7 team, Tony Li, OzanM., Yiheng Wang and PaulG. Papyrus Front reads the public level-zero surface predictions from the 20260413222639 release, threshold 0.2. We do not distribute or fine-tune the M7 network. The split in the report refers to the new solver and its correction network. We cannot establish a disjoint upstream M7 training set from the published block metadata.

For illustrations we intersected the four meshes with axial planes and projected native CT intensities onto each surface, averaging three fixed offsets. We resampled, contrast-adjusted, cropped and annotated those projections. The linked scan arrays remain the primary sources. The images represent surface texture. No character recognition or transcription is inferred.

## Mesh sources

The PHerc.0139 windings use t2 registrations onto the 20250728140407 scan. Credit the Vesuvius Challenge tracers, registration team and open-data maintainers. The correction training set uses windings 23, 25, 27, 29, 31, 33, 35, 37, 39, 40, 47, 48, 49 and 50. Validation uses 51 and 52. Development uses 56 and 57. The reserved cases use 58 and 59. Site selection and masking follow the pinned benchmark for the last four windings.

Additional reference segments come from the open-data contributors to the following entries. Each link identifies the mesh and its original identifier. The center is the first maximum of the chessboard distance to the validity boundary, in zero-based source rows and columns. N is the side length after resampling to the experimental grid.

| Papyrus | Published segment | Center | N |
| --- | --- | ---: | ---: |
| PHerc.0211 | [20261028201525-crop1711-lines123-v9](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0211/segments/20261028201525-crop1711-lines123-v9/mesh/20261028201525-on-20250821151803-9.362um.tifxyz/meta.json) | 44, 126 | 224 |
| PHerc.0841 | [20260220213127-w00](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0841/segments/20260220213127-w00/mesh/20260220213127-on-20250821151531-9.366um.tifxyz/meta.json) | 93, 133 | 304 |
| PHerc.1447 | [20260928183145-w062](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1447/segments/20260928183145-w062/mesh/20260928183145-on-20250521151220-8.64um.tifxyz/meta.json) | 128, 176 | 352 |

These three transfer references may include machine-generated geometry. We report agreement with them separately from the PHerc.0139 benchmark. None enters the correction training set.

## Benchmark

We thank [nestorvfx for RectoLocalScrollSolvers](https://github.com/nestorvfx/RectoLocalScrollSolvers/tree/54435f432b755469c4214105037507f667dd18f9). We use its placement routines, bicubic resampling, normals, thin-plate solver, scorer, [80-case selection](https://github.com/nestorvfx/RectoLocalScrollSolvers/blob/54435f432b755469c4214105037507f667dd18f9/docs/results/subset80.txt) and [published comparison results](https://github.com/nestorvfx/RectoLocalScrollSolvers/blob/54435f432b755469c4214105037507f667dd18f9/docs/results/ways.json). We adapted the case-generation workflow. The table values for the nine comparison methods are the upstream authors’ measurements. Our local CPU times and new measurements are identified separately. The upstream license follows.

```text
MIT License

Copyright (c) 2026 nestorvfx

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
