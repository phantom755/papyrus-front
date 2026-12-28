# Scroll research collection

**[Start with the release guide](RESEARCH.md)** · [Papyrus Wrap](WRAP.md) · [CT gallery](GALLERY.md) · [Measurements](BENCHMARK.md) · [Research archive](STUDIES.md)

This branch adds a CPU tool for proposing a neighboring papyrus layer, its comparisons on PHerc. 139 and 1447, and a collection of research scripts. Download [Papyrus Wrap](Papyrus-Wrap-0.1.0.zip?raw=true) or the [studies](Scroll-Studies-2026.zip?raw=true) separately. Installation commands below this line apply to the earlier Papyrus Front project.

---

# Papyrus Front

Extend a traced papyrus edge or fill a rectangular gap in a `tifxyz` surface. Start with a trusted mesh and a binary M7 surface prediction. Papyrus Front advances a connected strip of vertices, then uses a small neural network to correct its depth. Both steps run on a CPU. Known vertices stay fixed.

[Try it](#try-it) · [Read the method](METHOD.md) · [Inspect seven comparisons](gallery/README.md) · [See all results](results/README.md) · [Reproduce the experiments](experiments/README.md)

![PHerc.0139 on winding 58. The four columns compare papyrus texture and the same axial slice across the reference and three predictions.](gallery/w058-L1-comparison.jpg)

*PHerc.0139, winding 58, site 1.* A smooth thin plate cuts across neighboring sheets. The strip solver follows the curve more closely here. This long extension still misses the benchmark tolerance on more than 10% of the target. [See where correction goes wrong on winding 59](gallery/w059-L2-comparison.jpg).

## How well does it follow a layer?

On 47 reserved tasks on PHerc.0139, the depth correction improved the geometric solver on **42 of 47**. The corrected method beat the highest-scoring published comparison on **28 of 47**. The gain came from winding 58. On winding 59 the comparison method did better.

| Method | Mean score ↑ | Mean wrong or missed ↓ | Cases over 10% wrong ↓ |
| --- | ---: | ---: | ---: |
| Published GF4CmedK | 86.33 | 6.18% | 7 |
| Front, geometry alone | 83.94 | 8.12% | 11 |
| **Front, corrected** | **87.99** | **4.90%** | **6** |

These are scores out of 100 on the community [RectoLocalScrollSolvers benchmark](https://github.com/nestorvfx/RectoLocalScrollSolvers/blob/54435f432b755469c4214105037507f667dd18f9/README.md) by nestorvfx. Its [published measurements](https://github.com/nestorvfx/RectoLocalScrollSolvers/blob/54435f432b755469c4214105037507f667dd18f9/docs/results/ways.json) supply nine comparisons. The 47 tasks share only six locations on two windings. The other 33 tasks informed development. The [full report](results/README.md) separates them, includes failures and tests nine more masks on three other scrolls. The split applies to this solver and its training, with no guarantee about upstream M7 training.

**On unfamiliar scrolls, start with `--geometry-only`.** Across nine masks on PHerc.0211, 0841 and 1447, geometry alone put 49.94% of reference points within two voxels. Correction reduced this to 43.17%. At six voxels the share rose from 77.36% to 78.34%. [Inspect the transfer results](results/README.md#three-other-public-segments) before using the model on new data.

## Try it

Use a writable Python environment and a stable 64-bit Rust compiler with a working linker. We tested Python 3.12 on Windows x64 with the MSVC toolchain. The native sampler compiles locally with `rustc` and uses only the standard library.

```shell
git clone https://github.com/phantom755/papyrus-front.git
cd papyrus-front
python -m pip install -e ".[model]"
python -m papyrus_front.build --native --test
python example.py runs/demo
```

The offline example follows one of two concentric cylinders. Look in `runs/demo/phantom` for the seed, the grown mesh, review masks and measured radial error. Expect 420 original and 840 new vertices. To run without PyTorch, install with `python -m pip install -e .` and add `--geometry-only` to the example or CLI.

### Try a real fragment of PHerc.0211

Review the [data terms](DATA.md) first. The example downloads about 8 MB from public Vesuvius Challenge storage, selects a small seed before interpolation and caches the surface blocks. The second command repeats that extension from the saved seed offline.

```shell
python example.py runs/demo --public
python -m papyrus_front runs/demo/real/seed.tifxyz runs/new.tifxyz --public 0211 --cache runs/demo/cache --offline --grow 88 --tight --diagnostics runs/review.npz
```

The two runs should each keep 4,773 seed vertices and add 11,352. Each `.tifxyz` directory contains `x.tif`, `y.tif`, `z.tif` and `meta.json`. Use a fresh destination. The `.npz` files contain diagnostic arrays for review. [Inspect a larger extension from the same scroll](gallery/0211-comparison.jpg).

### Use your own data

```shell
python -m papyrus_front seed.tifxyz extended.tifxyz --m7 surface.zarr/0 --grow 80 --side right
python -m papyrus_front partial.tifxyz repaired.tifxyz --m7 surface.zarr/0 --fill 24 24 104 104
```

The Zarr array must use the seed's native coordinates. The first command expects a dense seed near five voxels per grid interval. For coarser seeds see [subdivision and cropping](papyrus_front/README.md). The second expects an entirely missing rectangle from row 24 through 103 and column 24 through 103. See `python -m papyrus_front --help` for the other directions, cache limits and diagnostics.

**Inspect the proposed surface in the original scan before using it as a new seed.** A smooth, well-supported trace can follow the wrong sheet. Compare several XY sections, especially the far edge. The solver does not establish global consistency, choose the written face or detect ink.

## Inspect and reproduce

- Download or clone this repository. Open [gallery/index.html](gallery/index.html) locally to compare the same CT slices and surface projections at linked zoom levels on four scrolls. [Static sheets](gallery/README.md) work on GitHub.
- [Method](METHOD.md) describes the strip solve, multi-edge reconciliation and 327,225-parameter correction network. [Python examples](papyrus_front/README.md) cover local arrays and integration.
- [Reproduction guide](experiments/README.md) gives the fixed inputs, case construction, prediction, scoring, training, checkpoint selection and figure generation. The [weights](papyrus_front/front.safetensors) are included. [Tests](tests/README.md) run offline after installation.
- [Data and credit](DATA.md) identifies the scan and mesh contributors, the M7 team and the benchmark. [MIT](LICENSE) covers our original code. Scan-derived content carries separate noncommercial terms.

Developed by Alec Fisher Bonner with OpenAI Codex.
