# When does a proposed winding agree with another trace?

[Release guide](RESEARCH.md) · [Download Papyrus Wrap 0.1.0](Papyrus-Wrap-0.1.0.zip?raw=true)

[All per-site scores](wrap-scores.csv) · [Coverage](wrap-coverage.csv) · [Summary by split](wrap-summary.csv). The ZIP preserves the individual tables and settings for each split.

[Use the tool](WRAP.md) · [Sections through the CT](GALLERY.md) · [Replay instructions](REPLAY.md) · [Directional measurements](wrap-directions.csv)

The source chart determines the sample locations. For each source point, the estimator looks for a sheet along its normal using only the M7 field. The directed order of the winding numbers specifies which way to look and how many layers to cross. Only after prediction does the scoring code intersect that line with the triangles of the comparison mesh.

The primary question is how often the initial estimate misses the comparison by **at least seven native voxels**. This is about 66 µm on PHerc. 139 and 60 µm on PHerc. 1447. It measures geometric disagreement. Neither the public reference trace nor the M7 ridge is guaranteed to follow the physical sheet.

## Which positions can be scored?

Each source patch has 129 × 129 points. We include a ray in the comparison when it meets the target trace exactly once within ±96 voxels. A reversed hit counts even if it is on the unexpected side. No-hit and multi-hit cases stay in the coverage table. The estimator itself sees only ±64 voxels.

| Study | Patches | Rays | One hit | No hit | Multiple | Reversed among one hit |
|---|---:|---:|---:|---:|---:|---:|
| [0139 · one step](wrap-coverage.csv) | 48 | 798,768 | 681,742 | 25,928 | 91,098 | 11,003 |
| [1447 · two steps](wrap-coverage.csv) | 32 | 532,512 | 530,752 | 1,314 | 446 | 0 |
| [0139 · development](wrap-coverage.csv) | 48 | 798,768 | 685,097 | 68,202 | 45,469 | 32,908 |
| [0139 · validation](wrap-coverage.csv) | 16 | 266,256 | 145,972 | 1,277 | 119,007 | 936 |

The December 21 comparison used 48 development and 16 validation patches on PHerc. 139 before looking at later-winding scores. Some later surfaces were already known from other tasks or field coverage checks. The one-step series on windings 56–59 and the two-step transfer on PHerc. 1447 windings 58, 60 and 62 were set aside for this question. Changing the scroll and step count together means we cannot isolate the cost of an extra step. Adjacent rays, overlapping sites and opposite directions share information. These positions cannot be treated as independent trials.

## How often is the disagreement large?

* **First** selects a strong peak in the requested order, with a fallback.
* **Smooth** applies a median filter, Gaussian smoothing and the same directional offset as the initial estimate.
* **Ordered** uses the initial estimator with four-direction aggregation and a 0.48-voxel correction. Use the `wrap` column or method ID in the CSV files. The intermediate value called `ordered` in code is a different stage.
* **Stable** blends local estimates using their dispersion and reliability. It uses a 0.16-voxel correction and accounts for field support at the source. This is the command-line default.

Full comparisons score every single hit, before export screening. Center rows restrict the source chart to the middle 60% of its columns. In matched screen rows, **every estimator gets the same mask** from the stable estimate. Use the denominators to see how much coverage that costs.

| Study | Subset | Points | First | Smooth | Ordered | Stable |
|---|---|---:|---:|---:|---:|---:|
| [0139 · one step](wrap-summary.csv) | Full comparison | 681,742 | 25.98% | 23.91% | 23.37% | 23.71% |
| [0139 · one step](wrap-summary.csv) | Central columns | 321,458 | 19.18% | 17.66% | 17.29% | 17.56% |
| [0139 · one step](wrap-summary.csv) | Matched screen | 444,306 | 15.78% | 15.06% | 15.10% | 15.34% |
| [0139 · one step](wrap-summary.csv) | Screened center | 236,068 | 10.79% | 10.36% | 10.33% | 10.46% |
| [1447 · two steps](wrap-summary.csv) | Full comparison | 530,752 | 39.38% | 37.06% | 36.17% | 36.52% |
| [1447 · two steps](wrap-summary.csv) | Central columns | 311,899 | 32.46% | 29.86% | 29.80% | 30.20% |
| [1447 · two steps](wrap-summary.csv) | Matched screen | 262,948 | 31.88% | 30.66% | 30.20% | 30.79% |
| [1447 · two steps](wrap-summary.csv) | Screened center | 171,991 | 23.91% | 22.57% | 22.27% | 22.88% |
| [0139 · development](wrap-summary.csv) | Full comparison | 685,097 | 26.87% | 25.69% | 25.70% | 26.06% |
| [0139 · development](wrap-summary.csv) | Central columns | 345,851 | 17.46% | 15.76% | 15.69% | 16.20% |
| [0139 · development](wrap-summary.csv) | Matched screen | 518,606 | 21.14% | 20.44% | 20.48% | 20.78% |
| [0139 · development](wrap-summary.csv) | Screened center | 270,154 | 12.09% | 11.29% | 11.24% | 11.60% |
| [0139 · validation](wrap-summary.csv) | Full comparison | 145,972 | 18.14% | 16.60% | 16.63% | 16.82% |
| [0139 · validation](wrap-summary.csv) | Central columns | 99,801 | 5.90% | 5.02% | 4.90% | 5.00% |
| [0139 · validation](wrap-summary.csv) | Matched screen | 112,887 | 10.26% | 9.92% | 10.03% | 10.12% |
| [0139 · validation](wrap-summary.csv) | Screened center | 87,333 | 2.11% | 1.85% | 1.89% | 1.92% |

The initial estimator reduced the full-comparison rate by 2.61 percentage points for one step and 3.21 points for two steps versus First. The margins over Smooth were just 0.54 and 0.89 points. On the matched one-step screen Smooth came out ahead by 0.04 points. The default export aims to omit weak geometry. Its retained points still include large discrepancies.

## Where does it fail?

The sampled direction from winding 60 to 62 on PHerc. 1447 has a 48.63% large-disagreement rate even for the initial estimate. Check the local CT before attaching a patch. Never infer a complete winding from the pooled score. Each direction has eight source sites. The last column counts sites with fewer, tied or more large disagreements for the initial estimator compared with smoothing.

| Study | Winding | Points | First ≥7 | Smooth ≥7 | Ordered ≥7 | Ordered ≤2 | Fewer / tied / more |
|---|---|---:|---:|---:|---:|---:|---:|
| 0139 · one step | 56 → 57 | 111,447 | 21.69% | 19.06% | 19.35% | 42.07% | 3 / 0 / 5 |
| 0139 · one step | 57 → 56 | 111,237 | 26.51% | 24.42% | 24.07% | 42.89% | 4 / 0 / 4 |
| 0139 · one step | 57 → 58 | 124,729 | 14.10% | 11.51% | 11.42% | 46.32% | 4 / 1 / 3 |
| 0139 · one step | 58 → 57 | 114,361 | 29.13% | 25.67% | 24.09% | 43.48% | 7 / 0 / 1 |
| 0139 · one step | 58 → 59 | 102,333 | 34.75% | 34.01% | 33.54% | 43.93% | 5 / 0 / 3 |
| 0139 · one step | 59 → 58 | 117,635 | 31.44% | 30.68% | 29.64% | 38.44% | 5 / 0 / 3 |
| 1447 · two steps | 58 → 60 | 133,105 | 25.36% | 23.29% | 22.63% | 34.36% | 6 / 0 / 2 |
| 1447 · two steps | 60 → 58 | 131,591 | 41.09% | 37.96% | 37.57% | 28.38% | 4 / 0 / 4 |
| 1447 · two steps | 60 → 62 | 132,968 | 53.78% | 50.62% | 48.63% | 18.28% | 6 / 0 / 2 |
| 1447 · two steps | 62 → 60 | 133,088 | 37.30% | 36.38% | 35.89% | 27.92% | 5 / 0 / 3 |
| 0139 · development | 47 → 48 | 133,124 | 26.56% | 25.79% | 25.42% | 47.81% | 6 / 0 / 2 |
| 0139 · development | 48 → 47 | 133,086 | 22.80% | 21.77% | 22.00% | 50.98% | 4 / 0 / 4 |
| 0139 · development | 48 → 49 | 111,636 | 27.15% | 25.29% | 24.99% | 42.74% | 6 / 0 / 2 |
| 0139 · development | 49 → 48 | 131,397 | 28.51% | 26.77% | 27.35% | 48.63% | 2 / 0 / 6 |
| 0139 · development | 49 → 50 | 66,064 | 38.67% | 38.13% | 38.71% | 39.34% | 2 / 0 / 3 |
| 0139 · development | 50 → 49 | 109,790 | 22.84% | 21.93% | 21.47% | 49.59% | 5 / 0 / 3 |
| 0139 · validation | 51 → 52 | 69,632 | 19.45% | 18.10% | 18.49% | 62.98% | 1 / 3 / 2 |
| 0139 · validation | 52 → 51 | 76,340 | 16.95% | 15.23% | 14.93% | 65.06% | 4 / 2 / 2 |

## Source tables

Each split includes per-site coverage, the distance counts for every method and mask, the original settings with source hashes and a pooled summary. Inspect [development](wrap-scores.csv), [validation](wrap-scores.csv), [one step](wrap-scores.csv) and [two steps](wrap-scores.csv). Reported percentages weight every comparable position equally. In `scores.csv` divide the sum of `bad7` by the sum of `n` for a given zone and method. Averaging site percentages instead gives a different quantity.

[Scan credits and terms](WRAP-SOURCES.md) · [Derived data license](https://creativecommons.org/licenses/by-nc/4.0/)
