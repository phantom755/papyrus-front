# Papyrus Pins 0.2.0

[Download the complete source ZIP](./Papyrus-Pins-v0.2.0.zip?raw=true) · CPU only · MIT license for the code and synthetic tutorial

Papyrus Pins helps reviewers correct an existing papyrus surface without retracing it. Papyrus Front extends a surface at its edge. Pins works inside the surface, where a small depth error can put a patch on the wrong layer.

The offline editor suggests places to inspect. It shows two curved CT sections and a section connecting a proposed correction to a trusted point. Reviewers can move the surface along its normal or skip a location. The solver spreads corrections while keeping trusted vertices fixed. It accepts tifxyz surfaces and local Zarr or NumPy volumes.

## Try it with synthetic data

Extract the ZIP, open a terminal in the extraction directory and run the following in a fresh Python environment.

```sh
cd papyrus-pins
python -m pip install .
python -m papyrus_pins demo work/demo
```

Open `work/demo/requests/review.html` in a browser. The archive includes the full documentation, command line tools, editor, tests, comparison code and results.

## What the tests show

We measured the share of the surface within two voxels of a reference. The benchmark simulated reviewer corrections from reference surfaces with 0.75 voxels of noise.

| Cases | Before | After |
| --- | ---: | ---: |
| PHerc.0139 development (33) | 78.22% | 81.17% |
| PHerc.0139 retrospective (47) | 71.09% | 72.40% |
| Transfer to PHerc.0211, 0841 and 1447 (9) | 43.17% | 51.04% |

All nine transfer cases improved. A simpler spatial estimator reached 50.59%, so the difference between estimators was small. Two small AI reviews of real CT sections produced mixed results. Human review accuracy remains unmeasured. These tests address surface geometry and make no claim about newly read text.

## Data and verification

The archive contains no raw scans. The [Vesuvius Challenge data terms](https://dl.ash2txt.org/LICENSE.txt) apply to scan-derived measurements. See `NOTICE.md` in the archive for credits.

SHA-256 of the source ZIP

`2d943a53b27f26c7c95338039d053a4fd44a1672eae72e09838a586c8ad82316`
