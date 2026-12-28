# Sources and reuse

[Release guide](RESEARCH.md) · [Download the studies](Scroll-Studies-2026.zip?raw=true) · [Inspect the line detector](papyrus_lines.py)

Paths below refer to the extracted study folders.

Original software in this archive is available under the [MIT license](LICENSE). Keep existing copyright notices, including the notices within individual files. The [license copies](Scroll-Studies-2026.zip?raw=true) accompany the source. The permission for original code does not extend to all inputs. No reader weights, working scan volumes or raw labels are included. Check each provider's terms when obtaining materials separately.

The results and derived tables are available for noncommercial use under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Credit the source data, contributors and modifications. Modifications include resampling CT data on surface grids, constructing masked geometry comparisons, reducing predictions to metrics and summarizing join records. The seam inventory omits candidate positions and ink ranking. Reader comparisons here aggregate across manuscripts.

## Scan data

* [Vesuvius Challenge open data](https://scrollprize.org/data#how-to-cite). Giorgio Angelotti, Stephen Parsons, Sean Johnson, Elian Rafael Dal Prà, Johannes Rudolph, Paul Tafforeau, Alessandro Mirone, Paul Henderson, Hendrik Schilling, Forrest McDonald, David Josey, Youssef Nader, C. Seth Parker and W. Brent Seales. *Vesuvius Challenge – CT Scans of Herculaneum Papyri*. Vesuvius Challenge. Credit also the segmentation, registration and annotation contributors.
* Legacy data in relevant control experiments came from EduceLab-Scrolls, EduceLab / University of Kentucky. Parsons, Parker, Chapman, Hayashida and Seales (2023), [EduceLab-Scrolls](https://doi.org/10.48550/arXiv.2304.02084). The [dataset notices](https://scrollprize.org/data#licenses) and any terms on individual assets apply.

## Methods and reference implementations

* [Sheetwalk surfaces](https://github.com/musicowololo-source/sheetwalk/releases/tag/scrolls-1.1.0), the [ATLAS-15k dataset](https://huggingface.co/datasets/Qualzz20/ATLAS-15k), the Vesuvius Challenge M7 fields and community TIFXYZ surfaces support the geometry comparisons.
* [Turnstitch](https://github.com/HyunsikParker/turnstitch/tree/e523015fa5c67459e3eedc9da68ce9e70a71b02e) by HyunsikParker supplies a baseline and the mask construction in Transfer/turn_inputs.py, which includes its MIT notice. See also [RectoLocalScrollSolvers](https://github.com/nestorvfx/RectoLocalScrollSolvers) and [Papyrus Front data credits](https://github.com/phantom755/papyrus-front/blob/0609292ff432bf2e130bc7c03c22151d9f0fcca1/DATA.md).
* The local 3D methods use geometry from Yupeng Tang's work and reader components credited to Domenico Russo. See the [v2 provenance](https://github.com/phantom755/papyrus-ink-3d/blob/d45a0d9b400d3e55152e03360752fd22d1401fd4/recto/PROVENANCE.md), the [original 3D release](https://github.com/phantom755/papyrus-ink-3d/tree/d84a604ee971cad4da5df2323e220b5a47653a39) and the bundled licenses. v2m is an experimental change against [the December 26 detector](https://github.com/phantom755/papyrus-ink-3d/tree/59847403524a220df7079a11518930ece6f8088b/recto).
* [ScrollRead](https://github.com/phantom755/scrollread/tree/93e7a1b42e6f2c1d432358c8d80f531eb6792bc3) documents the surface-reader pipeline. [Rectina M6](https://huggingface.co/evilaliv3/rectina/blob/237afe255f8bc31ba10c8e8b2f751cba47ba4b70/m6/README.md) and other upstream readers have their own training exposure. The parameter and student snapshots do not confer rights to redistribute their weights.
* For Paris 4 the chart-alignment observation was already [reported in the public issue tracker](https://github.com/ScrollPrize/villa/issues/2442). Some exploratory readers may have seen parts of the scroll during training. No eligibility claim relies on those results.

A tool's presence in the archive does not imply endorsement by a dataset provider or organizer. Use the linked projects for maintained versions and current licensing.
