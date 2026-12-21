# Surface extension and repair measurements

**Where it helps.** On the two reserved PHerc.0139 windings, the learned depth update increased the mean score by 4.06 points over the same geometric forecast. The full solver scored 1.66 points above the best published method on this split. It improved the mean on four of six sites. It still failed on long extensions and on several masks around the same bend. Agreement with meshes on other scrolls was mixed.

[All 80 cases](cases.csv) · [Groups](groups.csv) · [Site sensitivity](sensitivity.csv) · [Other scrolls](transfer.csv) · [Movement and bias](displacement.csv) · [Checkpoint choice](validation.csv) · [Figures](../gallery/README.md)

## How the comparison works

We used the public [80-case subset](https://github.com/nestorvfx/RectoLocalScrollSolvers/blob/54435f432b755469c4214105037507f667dd18f9/docs/results/subset80.txt) from nestorvfx's RectoLocalScrollSolvers. We regenerated the masked inputs from the registered windings and used its [surface scorer](https://github.com/nestorvfx/RectoLocalScrollSolvers/blob/54435f432b755469c4214105037507f667dd18f9/surfnet/eval/score_gpu.py) and [credit function](https://github.com/nestorvfx/RectoLocalScrollSolvers/blob/54435f432b755469c4214105037507f667dd18f9/surfnet/eval/score.py). We took the nine baseline results from the pinned [ways.json](https://github.com/nestorvfx/RectoLocalScrollSolvers/blob/54435f432b755469c4214105037507f667dd18f9/docs/results/ways.json). The CPU run here evaluated the two Front stages. This is a community comparison. The prize organizers have not independently verified this result.

For each hidden reference point, the scorer finds a nearby triangle on the predicted mesh and resolves the closest offset into normal and tangential components. A tangential miss over three voxels is uncovered. A covered point earns full credit through two voxels of absolute normal error. Credit then falls linearly to zero at half the local winding spacing. Uncovered points earn zero. The score is mean credit times 100. The “wrong” fraction counts uncovered points and errors at or beyond that half-spacing threshold. It can count missing coverage as well as jumps to another layer.

Every case gets one vote in a group mean. Each failure has **more than** 10% wrong. The severe count uses more than 20%. Values use the same rounded per-case precision as the upstream comparison. Median error below is the median of the per-case median absolute normal errors on covered points only.

| Set | Windings | Tasks or patches | Role |
| --- | --- | ---: | --- |
| Training | 14 earlier windings from 23 through 50 | 168 | Fit the correction model |
| Validation | 51, 52 | 12 | Select checkpoint |
| Development | 56, 57 | 33 | Design and compare variants |
| Reserved | 58, 59 | 47 | Score the frozen solver |

These are all from PHerc.0139. The public meshes, baseline results and problem definitions were available beforehand. The reserved split means we withheld these cases from our solver experiments through selection. We cannot rule out overlap in training of the upstream M7 field. See [the local protocol record](../experiments/lock.json) and [audit details](../experiments/README.md#audit-record).

## PHerc.0139 results

The reserved tasks contain 1,271,000 hidden cells counted across masks. The development tasks contain 881,700. Masks at the same location overlap, sometimes heavily.

| Set | Method | Score ↑ | Wrong ↓ | Coverage ↑ | Median error (vox) ↓ | Failures | Severe |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Reserved | GF4CmedK | 86.33 | 6.18% | 97.52% | 1.149 | 7 | 3 |
| Reserved | GF4Cmedx1TK | 85.99 | 6.17% | 97.27% | 1.308 | 9 | 2 |
| Reserved | Front geometry | 83.94 | 8.12% | 97.88% | 1.145 | 11 | 6 |
| Reserved | **Front corrected** | **87.99** | **4.90%** | **98.67%** | **1.041** | **6** | 3 |
| Development | GF4CmedK | 89.09 | 3.95% | 99.24% | 1.113 | 2 | 0 |
| Development | GF4Cmedx1TK | 89.58 | 3.98% | 99.03% | 1.042 | 4 | 0 |
| Development | Front geometry | 88.25 | 5.34% | 99.03% | 0.986 | 7 | 0 |
| Development | Front corrected | 91.42 | 2.82% | 99.62% | 0.859 | 0 | 0 |

The strongest published average on the reserved split belongs to GF4CmedK. Against that method the corrected solver won 28 and lost 19. It won 42 and lost five against its own geometric stage. Pooling all 80 cases, including development, gives 89.41 for Front, 87.47 for GF4Cmedx1TK and 87.47 for GF4CmedK. The pooled numbers describe the full subset and include tuned cases.

| Reserved tasks | Count | Geometry | Corrected | GF4CmedK |
| --- | ---: | ---: | ---: | ---: |
| Winding 58 | 27 | 86.88 | 89.32 | 84.73 |
| Winding 59 | 20 | 79.96 | 86.20 | 88.48 |
| Extensions | 16 | 77.67 | 83.59 | 81.40 |
| One-sided context | 9 | 85.90 | 89.47 | 86.99 |
| Opposed edges or patches | 4 | 85.71 | 91.09 | 82.56 |
| Small holes | 7 | 87.61 | 90.13 | 94.68 |
| Large holes | 11 | 88.45 | 90.70 | 89.01 |

Each of the two groupings above covers the same 47 cases. Giving each physical site equal weight gives 87.29 for Front and 86.00 for GF4CmedK. Weighting by target cell count gives 87.10 and 83.80. Omitting any one site and averaging the remaining cases gives gains from 0.52 to 3.28 points. The estimated advantage reverses if winding 58 is removed. Six locations on one roll cannot establish a population effect.

### All six failures

| Winding / site | Mask | Front wrong | GF4CmedK wrong |
| --- | --- | ---: | ---: |
| 58 / L0 | [320-step extension](../gallery/w058-L0-comparison.jpg) | 10.75% | 14.30% |
| 58 / L1 | [320-step extension](../gallery/w058-L1-comparison.jpg) | 14.18% | 31.63% |
| 59 / L2 | 40-cell hole | 16.19% | 8.13% |
| 59 / L2 | 80-step extension, 64 known | 25.47% | 20.72% |
| 59 / L2 | 160-step extension, 64 known | 30.46% | 12.60% |
| 59 / L2 | [160-step extension, 40 known](../gallery/w059-L2-comparison.jpg) | 30.22% | 12.27% |

![Winding 59, L2. Corrected and reference traces separate at the bend.](../gallery/w059-L2-comparison.jpg)

This example was chosen after scoring to illustrate a failure. The upstream reference is shown in gold. The corrected solver scored 58.90, versus 75.04 for GF4CmedK. The four columns of the image are the reference, a thin plate, Front geometry and Front corrected. We do not have the GF4CmedK output mesh. The published table supplies its numerical results.

## Three other public segments

We took one dense region per segment, selected by distance to the validity boundary. Forward and backward tasks each retained 40 columns at one end. The hole retained a 24-cell frame. The three masks at one site share tissue. These reference meshes can contain automated tracing or registration errors. No one checked the true sheet at every point in the scan. Interpret this as mesh agreement.

We used strict absolute normal-error limits of two and six native voxels, with uncovered points included as misses. These percentages measure a different quantity from the 100-point score. There are 651,520 target cells across the nine tasks counting overlaps. Each cell fraction below is averaged over cases, with three cases per row.

| Segment | Thin plate <2 | Geometry <2 | Corrected <2 | Thin plate <6 | Geometry <6 | Corrected <6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [PHerc.0211](../gallery/0211-comparison.jpg) | 11.14% | 60.11% | 40.37% | 22.75% | 86.11% | 79.45% |
| [PHerc.0841](../gallery/0841-comparison.jpg) | 8.44% | 33.67% | 31.76% | 16.17% | 59.39% | 64.93% |
| [PHerc.1447](../gallery/1447-comparison.jpg) | 8.91% | 56.05% | 57.36% | 19.66% | 86.59% | 90.63% |
| All nine | 9.50% | **49.94%** | 43.17% | 19.52% | 77.36% | **78.34%** |

Both stages exceeded the thin plate on both limits in all nine cases. Correction improved the two-voxel fraction in three cases and the six-voxel fraction in seven. Overall coverage rose from 93.37% to 95.86%. The simplest baseline does poorly on extrapolation and these tests do not compare against the other eight published methods.

**A failure to watch for.** In the PHerc.0211 hole, the two-voxel fraction fell from 62.86% to 21.87% after correction. The median signed error changed from −0.06 to −4.43 voxels. The median update length was 4.07 voxels. For comparison, the forward task at the same site had a median update of 0.31 voxels and gained 1.29 percentage points. This is a reason to inspect large, coherent shifts. We did not fit a rejection threshold or choose the better method per case.

On a new scroll, first trace with `--geometry-only`. Save a second run with the model under another name. Compare both with the original scan in several sections, especially where the surfaces part. The [offline gallery](../gallery/README.md) illustrates this comparison.

![PHerc.1447. The same piece of tissue in the reference and three surface forecasts.](../gallery/1447-comparison.jpg)

## Training and replay

The [validation curve](validation.csv) uses all 12 full masked patches, without overhang, at a fixed 12.5-voxel spacing. We selected step 5,400 from 20 checkpoints using the four-view expected shift. Validation scores rose from 71.43 to 78.28. Wrong fractions fell from 19.36% to 11.72%. These are selection figures, calculated separately from the main benchmark.

During a local replay we regenerated the inputs and references for all 89 cases and all 180 training and validation examples. The 18 retrained checkpoints through the selected step matched the original checkpoint hashes. An initialization change to two scratch arrays after the protocol record left all stored forecast arrays unchanged on replay. The [reproduction guide](../experiments/README.md) documents the environment and source hashes. Different machines can produce numerical differences.

## Timing and limitations

On the shared Ryzen 9 5900XT PC, the corrected solver averaged 4.49 seconds on the 47 reserved tasks. The median was 2.75 seconds and the range was 0.16 to 20.25 seconds. The geometric stage accounted for 3.65 seconds on average. Block loading accounted for 1.60 seconds within the full call. Four PyTorch threads and a three-reader pool ran on CPU. The existing cache included previously fetched blocks and the field was reused at each location. There were concurrent workloads on the PC. Times exclude startup, model loading, case preparation, scoring and visualization. Published comparison times were measured in a different environment. We infer no speed ratio from them.

- [cases.csv](cases.csv) has one row per PHerc.0139 task. Scores and wrong fractions use 0–100 units. Coverage and `within` fractions use 0–1. Error percentiles and spacing are in voxels. A blank time denotes an unavailable value. [groups.csv](groups.csv) includes comparisons against all nine methods. Win and loss columns count corrected Front results relative to the named method.
- [sensitivity.csv](sensitivity.csv) removes one location at a time. [transfer.csv](transfer.csv) lists every mask and method from the three other scrolls. [displacement.csv](displacement.csv) is an exploratory diagnostic added after scoring. Movement is vertex displacement on requested cells valid in both forecasts, excluding overhang. Signed error is measured separately on each method's covered reference points. Its sign depends on reference orientation.
- Extra deformation diagnostics use the interior of the whole forecast, including the seed. `small_area_pct` counts local Jacobian areas below 10 square voxels. `reversed_pct` counts local normals opposing their smoothed neighborhood. `step_error_p95` is the 95th percentile of the sum of absolute row and column pitch deviations from 5.07 voxels. They can flag local damage and cannot certify a surface free of intersections.
- The benchmark scores the distance from reference points to the predicted surface. A low error need not imply low flattening distortion, good ink contrast or fidelity beyond the target. A single section can also miss a jump elsewhere. [Read the method](../METHOD.md) and [source credits](../DATA.md) for scope and reuse.
