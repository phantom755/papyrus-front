# Reproduce the measurements

Run from the repository root after [installation](../README.md). These experiments require the `reproduce` extra and a trusted copy of [RectoLocalScrollSolvers](https://github.com/nestorvfx/RectoLocalScrollSolvers/tree/54435f432b755469c4214105037507f667dd18f9). The normal solver and its CLI are independent of that repository. The [input list](inputs.json) specifies the 14 upstream files used, the public mesh URLs, lengths and SHA-256 hashes. Review [data terms and credit](../DATA.md) before downloading.

The short path is [example.py](../example.py). The full suite deliberately separates input construction, prediction, evaluation and visualization. Use an empty working directory such as `runs` for a new experiment. Avoid mixing previous predictions, timings or cache entries from a different dataset release into a run.

## Build the helpers

```shell
python -m pip install -e ".[reproduce]"
python -m papyrus_front.build --native --test
python -m experiments.distance
python -m pytest -q
node tests/gallery.cjs
```

The second Rust library is a local point-to-triangle routine for training and validation. Main benchmark scores use the upstream Python and PyTorch routines. The last line runs an optional offline JavaScript controller test with Node. It does not launch a browser.

## Obtain the small files

```shell
python -m experiments.fetch runs/upstream code --download
python -m experiments.fetch runs benchmark --download
python -m experiments.fetch runs transfer --download
```

Without `--download` the commands verify local files only. The first command obtains the pinned benchmark subset, including its license. You can instead check out the pinned revision there, inspect it and run the verification command. Later steps import its Python modules. Downloading inputs does not execute the upstream code.

These three groups occupy approximately 11 MB. The larger data are fetched lazily. The fixed training meshes add about 23 MB. M7 blocks are 192³ uint8 prior to compression. A local working cache spanning training and evaluation can reach several GB. Native CT is needed only for the figures, in separate 2 MiB blocks. Plan for several additional GB if generating all seven figures. All of the public data adapters support an offline replay after caching.

## Reconstruct and run the 80 PHerc.0139 cases

```shell
python -m experiments.prepare runs --benchmark runs/upstream
python -m experiments.predict runs held
python -m experiments.score runs held runs/upstream
python -m experiments.predict runs development
python -m experiments.score runs development runs/upstream
```

Preparation uses the pinned layout functions in their original random-number order. Bicubic sampling of the source chart is done in strips with an 11-row halo. Each case is checked against the published origin, extent, parameters and counts of known and hidden cells. `input.npz` contains only `xyz`, `known` and `region`. Every unknown coordinate is −1. `reference.npz` contains the complete patch, normals, masks and per-case spacing for the scorer.

The predictor reads only `input.npz`, M7 blocks and the model. It saves the geometric stage, corrected stage, validity masks, seed and target masks, origin and diagnostic support in `forecast.npz`. Timing includes the solver call with live cache misses. We reuse a packed field within a location. Add `--offline` to the prediction commands to refuse network requests. Resuming skips saved predictions, which can change subsequent cache timings. For comparable timings start from clean case directories and document cache state.

The scorer runs on the CPU with four PyTorch threads. It uses the upstream `score_surface` and `summary` with `chunk=320` and `max_points=160`. Chunk size controls peak memory. The second parameter limits the unused reverse-direction diagnostic only. All hidden points enter the reported forward score. Scoring large cases can take much longer than solving them. Raw per-case error and coverage maps are saved as `errors.npz`.

## Test transfer to the three other meshes

```shell
python -m experiments.prepare runs --transfer
python -m experiments.predict runs transfer
python -m experiments.score runs transfer runs/upstream
python -m experiments.tables runs runs/upstream runs/tables
```

The location is the first maximum of the distance to a blank or the boundary. We use a fixed 5.07-voxel grid and sizes 224, 304 and 352 for PHerc.0211, PHerc.0841 and PHerc.1447 respectively. Two tasks keep 40 columns, once from each direction. The third retains a 24-cell border. The three masks share a location. For each, the script also solves the pinned thin-plate baseline. The transfer metrics include all requested points in the denominator, including misses. They do not assume a winding spacing.

The output tables compare the two new stages against all nine published PHerc.0139 baselines. Read [the report](../results/README.md) for units and interpretation. Runtime values and intermediate caches vary by machine.

## Recreate the correction weights

```shell
python -m experiments.fetch runs training --download
python -m experiments.examples runs --limit 1
python -m experiments.examples runs
python -m experiments.train runs runs/training
python -m experiments.select_model runs runs/training
```

Only the first data group in this section and the M7 field are needed for retraining. The example generator reads the seeded position list from the respective windings, constructs a partial input, traces without the network or overhang, then measures normal residuals against the larger reference. The recipes deterministically construct 168 training and 12 validation files, about 637 MB. Resume generation by rerunning the command. `--limit` caps the number of new records.

Training writes a new directory. It uses five CPU threads and 6,000 optimizer steps. `--through 300` provides a short execution check while preserving the schedule. The selection command requires the full 20-checkpoint run. It evaluates the complete hidden regions at 300-step intervals, with four-view inference. The training curve printed during optimization instead uses a single view on supervised points only. The [validation table](../results/validation.csv) reports the full-region criterion.

The selected checkpoint is `iter-5400.safetensors`. Its SHA-256 is `e68c4c444a2dfbfaeb67045b023dd8ed13353e2ec292bd6791adb52672d48a63`. Initialization, optimization and example generation are seeded. Different numerical libraries, processor targets and convolution implementations can still affect bitwise results. `Corrector(weights=...)` accepts alternative checkpoints. To preserve comparability the reproduction predictor requires the released weights.

## Recreate the gallery

Run the first two commands for a single study after forecasting. Change the last argument to each desired ID.

```shell
python -m experiments.surfaces runs runs/upstream w058-L1
python -m experiments.sections runs w058-L1
```

The seven IDs are `w058-L1`, `w058-L0`, `w059-L0`, `w059-L2`, `0211`, `0841` and `1447`. After generating all seven, run

```shell
python -m experiments.gallery runs/views runs/gallery
```

Copy the supplied `gallery/index.html` and `gallery/viewer.js` next to the regenerated catalog and images. Open the HTML locally. The figure generator prefers Segoe UI, then DejaVu or Arial, with a Pillow fallback. Fonts affect the panels, not the measurements. [Display details](../gallery/README.md) include the two section positions and the treatment of blank scan regions.

## Audit record

[lock.json](lock.json) was recorded locally before the first reserved predictions. It is a local record without independent timestamping. The report identifies which cases were used during development. The one change to a locked source afterward replaced two empty native buffer allocations with zero-initialized arrays in `field.py`. The [source test](../tests/test_experiments.py) checks the released hash and reconstructs the recorded hash by reversing only those two substitutions. We compared every forecast array from all 89 cases before and after the change.

The local run used Windows x64, Python 3.12.10, Rust 1.98.1, an AMD Ryzen 9 5900XT and PyTorch 2.9.1 (ROCm 7.2.1 build on CPU). NumPy 2.3.5, SciPy 1.18.1, zarr 2.18.7, numcodecs 0.15.2, tifffile 2026.12.12, safetensors 0.8.0 and PyYAML 6.0.3 were in the model environment. The separate CPU data environment used NumPy 2.5.5. The measured run used an existing compressed-block cache with the same level-zero public M7 arrays, a three-reader pool and 1,200 packed slots per location. No remote volume access is necessary for testing the source code.
