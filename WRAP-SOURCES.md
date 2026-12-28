# Papyrus Wrap data, credits and reuse

[Release guide](RESEARCH.md) · [Download Papyrus Wrap 0.1.0](Papyrus-Wrap-0.1.0.zip?raw=true)

We release our original code and documentation under the [MIT license](LICENSE). The four derived figures and scan-derived tables are available under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Keep author credits, a link to the license, the references below and a description of any further changes. The [Vesuvius Challenge data terms and individual asset notices](https://scrollprize.org/data#licenses) apply to the original assets. No scan, model, mesh or upstream license is replaced by the software license.

## Scans

Giorgio Angelotti, Stephen Parsons, Sean Johnson, Elian Rafael Dal Prà, Johannes Rudolph, Paul Tafforeau, Alessandro Mirone, Paul Henderson, Hendrik Schilling, Forrest McDonald, David Josey, Youssef Nader, C. Seth Parker and W. Brent Seales. *Vesuvius Challenge – CT Scans of Herculaneum Papyri*. Vesuvius Challenge.

[Dataset and citation guidance](https://scrollprize.org/data#how-to-cite)

| Papyrus | µm/voxel | Native CT metadata | Surface metadata |
| --- | ---: | --- | --- |
| PHerc.0139 | 9.362 | [20250728140407](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0139/volumes/20250728140407-9.362um-1.2m-113keV-masked.zarr/0/.zarray) | [M7](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0139/representations/predictions/surfaces/20250728140407-surface-20260413222639-surface-m7-L0-th0.2.zarr/0/.zarray) |
| PHerc.1447 | 8.640 | [20250521151220](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1447/volumes/20250521151220-8.640um-1.2m-116keV-masked.zarr/0/.zarray) | [M7](https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1447/representations/predictions/surfaces/20250521151220-surface-20260413222639-surface-m7-L0-th0.2.zarr/0/.zarray) |

## Surfaces and changes

Credit the Vesuvius Challenge tracers, registration team and open-data maintainers for the PHerc. 139 t2 surfaces registered to the July 2025 scan and the contributors of the PHerc. 1447 meshes on the May 2025 scan. The [mesh inventory](wrap-inputs.csv) gives all 52 public file URLs with source identifiers and SHA-256 digests. The comparison traces can contain machine-generated geometry.

The [M7 surface model](https://huggingface.co/scrollprize/surface_m7_nnunet) is credited to the M7 team, Tony Li, OzanM., Yiheng Wang and PaulG. This study sampled the public level-zero surface fields dated 20260413222639, threshold 0.2. We did not train M7 and do not know which regions it saw in training.

We resampled the source surfaces, estimated neighboring layers, intersected the comparison traces and reduced the displacements to coverage and distance statistics. We sampled curved sections through native CT and surface fields, adjusted contrast and overlaid the traces. The [four sections](GALLERY.md) have original input hashes for the sampled blocks. Source URLs are provided in place of bulk downloads.
