# Other findings from the source collection

[Release guide](RESEARCH.md) · [Download the studies](Scroll-Studies-2026.zip?raw=true) · [Inspect the line detector](papyrus_lines.py)

Paths below refer to the extracted study folders.

These results come from saved runs. They address different questions and use different input volumes, splits and metrics. See [sources and limitations](SOURCES.md).

## PHerc. 211

The [94-winding table](211-seams.csv) records geometric coverage and the outcome of sampled exports. Each row describes one source map and its join toward the next map. Grid coverage is measured in the map frame. Warping, torn edges and repeated tissue affect area estimates. All manuscript coverage figures here concern maps, without any assumption of legibility.

| Status | Count | Interpretation |
| --- | ---: | --- |
| OK | 47 | At least one sampled export succeeded and none was declined. |
| PARTIAL | 25 | Some exports succeeded and some were declined. |
| BROKEN_OR_DECLINED | 3 | Recorded attempts were all declined. |
| UNJOINED | 18 | No accepted export and no eligible join in this inventory. |
| END | 1 | The sequence ends here. |

A separate navigation study traced a 5.08 m route from w020 through w076 with 56 measured crossings. This demonstrates a way to traverse mapped surfaces. Reaching a new map does not prove the writing continues there.

A gap experiment withheld two artificial holes per trace on 101 eligible ATLAS traces. Mask shape followed the approach in [Turnstitch](https://github.com/HyunsikParker/turnstitch/tree/e523015fa5c67459e3eedc9da68ce9e70a71b02e). A parameter search used 33 traces. The comparison below averages two scores per trace, then averages the 68 held-back traces. Declined repairs count as misses.

| Method | Within 3 voxels | Within 6 voxels | Declined patches |
| --- | ---: | ---: | ---: |
| Smooth plate | 68.51% | 88.10% | 0 |
| Turnstitch | 82.99% | 92.22% | 6 |
| Combined repair | 83.26% | 92.54% | 6 |

At three voxels, 35 traces improved, 31 regressed and two tied against Turnstitch. The gain of 0.27 percentage points lies inside a broad resampling interval from −0.22 to +0.81. Spatial overlap adds uncertainty. Keep observed grid points intact. These results do not justify replacing every gap with a prediction.

## PHerc. Paris 4

The edge investigation used only locations supported by measured triangle corners. Of 44 upper and 44 lower sites, 39 upper and 44 lower were evaluable. Eight upper and four lower sites had a response in both scans. Four upper sites and zero lower sites survived the reader, order and depth checks. Those four connected to already represented strokes. Each additional supported region spanned at most 0.156 mm diagonally. No new readable character or reproducible title was established. This was a partial search.

The [previously reported alignment issue](https://github.com/ScrollPrize/villa/issues/2442) is credited to the original report. Controls involving readers trained on the target scroll are useful for navigation but cannot alone establish eligibility for a title claim.

## Surface ink readers

The [comparison table](reader-comparison.csv) shows selected parameter changes and combinations. Each manuscript's eligible sites are pooled for average precision, then the manuscript scores receive equal weights. The primary orientation was selected using CT. Reference types are shown separately because the conclusions can change with the choice of reference.

| Configuration | Human traces, 3 manuscripts | Infrared, 3 manuscripts | All 6 |
| --- | ---: | ---: | ---: |
| M6 | 74.05% | 57.60% | 65.83% |
| f-concord | 74.38% | 61.05% | 67.71% |
| f-r200-12 | 73.51% | 63.62% | 68.57% |
| fit-direct-240 | 73.23% | 60.35% | 66.79% |
| fit-ordinary-240 | 73.45% | 61.20% | 67.33% |
| Three-reader combination | 77.90% | 76.70% | 77.30% |
| Full combination | 77.30% | 77.66% | 77.48% |

The selected fixed change was f-concord. The larger pooled number for f-r200-12 hides a loss on human traces. Model selection, shared tissue and differences in upstream training exposure limit generalization. The scores describe ink ranking on these samples. Competition judging and character recognition require separate evidence. Both combinations still require several readers at inference.

## Crop-local 3D ink

Two pages of PHerc. 358 were reserved for the frozen comparison. Equal page weights gave the following scores. AP means average precision. Smaller values in the last column are preferable.

| Method | Thin-slab AP | Joint AP | False marks at 80% recall |
| --- | ---: | ---: | ---: |
| Published v2 | 92.34% | 67.23% | 13.34% |
| Combined 13-plane reader, M7 charts and agreement | 91.10% | 65.28% | 22.58% |

The candidate marked more blank papyrus. Since three changes were combined, this comparison cannot identify a cause. [Published v2](https://github.com/phantom755/papyrus-ink-3d/tree/d45a0d9b400d3e55152e03360752fd22d1401fd4/recto) remains the recommended detector. The separate Arc study of the chart change stopped partway through. No complete comparison is available from that run.

These studies do not establish a new reading. The archived alternative detectors are separate research material and do not replace the 3D prize entry.
