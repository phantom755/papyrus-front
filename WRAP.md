# Papyrus Wrap

[Release guide](RESEARCH.md) · [Download Papyrus Wrap 0.1.0](Papyrus-Wrap-0.1.0.zip?raw=true)

Extract the ZIP first. Paths in the commands refer to the extracted package. Individual source files on this page are for inspection.

**Propose a patch on the next winding of a Herculaneum scroll.** Starting from a traced surface and a 3D M7 surface field, this CPU tool searches across the layers for the next or second-next sheet. It writes a TIFXYZ patch and a record of the points it dropped. The operator chooses the direction, checks the cross-section and decides whether to trace further.

[Install and try](#try-a-simulated-scroll) · [Four CT comparisons](GALLERY.md) · [144-patch benchmark](BENCHMARK.md) · [Reproduce the work](REPLAY.md) · [Data and credits](WRAP-SOURCES.md)

![PHerc. 139, winding 58 to 59. A curved CT section and surface field show where three estimates agree and separate.](0139_w058_s32_00_to059.png)

On this patch the first peak is slightly closer to the comparison trace. [See a difficult example on PHerc. 1447](GALLERY.md#pherc-1447-from-60-to-58) where both methods have frequent large disagreements.

## Try a simulated scroll

Use Python 3.10 or later in a fresh environment. Run these commands **inside `papyrus-wrap`**. The example creates a field with a gap, writes two candidate surfaces, then reports how many points it kept and their distances to the known synthetic sheets. It requires no external scan or GPU.

```sh
python -m pip install ".[research]"
python examples/synthetic.py --output demo
python -m papyrus_wrap --help
```

The original example kept 1,065 of 1,089 points at one step and 1,080 at two. [Archived run](wrap-software.json). Real surfaces are much harder.

## Use a local surface

```sh
python -m papyrus_wrap segment.tifxyz m7.zarr/0 proposal-1 --sign 1 --steps 1 --side 32 --factor 4 --center 132 186
```

1. Supply `x.tif`, `y.tif`, `z.tif` and `meta.json` in one TIFXYZ directory. The three images must have matching shapes and store native voxel coordinates. The two positive scale values give the grid steps per voxel. Missing points use negative coordinates.
2. Supply a local Zarr v2 level with unsigned eight-bit surface scores in Z, Y, X order, registered to exactly the same scan. Use a complete region. Absent chunks may silently read as zeros. Raw CT and ink predictions have a different meaning.
3. Check normal orientation. Positive follows the column tangent crossed with the row tangent. Reversing the chart flips the sign. The normal alone cannot say which way leads inward. Begin with one step. The search reaches only 64 native voxels in either direction.
4. Choose a zero-based row and column or omit the center for automatic selection. Use four spare nodes around the patch for interpolation. A side of 32 intervals with factor 4 gives a 129 × 129 grid.
5. Check the result against transverse CT sections and neighboring traces before using it. Where the M7 field follows the wrong layer, a smooth proposal can still be wrong.

The default `--method stable` uses an acceptance cutoff of 0.50. Use `--method initial` for the primary unscreened estimator in the comparison. Both command-line paths screen the exported mesh. The review array retains the underlying displacements. Confidence is a ranking score, with no probability interpretation.

## Read the output

| File | Use |
| --- | --- |
| `neighbor-positive-1.tifxyz` or equivalent | Candidate geometry. A coordinate of −1 marks a rejected point. |
| `review.npz` | Normal, source, signed displacement, support, confidence, geometric rejections and final mask. Recover the dense estimate with `source + displacement[..., None] * normal`. |
| `proposal.json` | Grid scale, method, orientation, coverage and input paths. Review paths before sharing. |

The output folder must be new. If nothing survives, the command writes diagnostics without a mesh and returns exit status 2. Check stderr for input errors too.

## What the numbers support

On 48 one-step patches of PHerc. 139, large disagreements with the comparison trace fell from 25.98% with first-peak selection to 23.37% with the initial method. A smoothed control achieved 23.91%. At two steps on 32 PHerc. 1447 patches, the corresponding figures were 39.38%, 36.17% and 37.06%. These are pooled comparisons before screening. After screening, smoothing narrowly wins on PHerc. 139. [Coverage, failures and the exact denominators](BENCHMARK.md) are important for interpreting the result.

This tool proposes geometry. It does not identify ink, establish continuity around an entire scroll or read letters. For different tasks see [Front](https://github.com/phantom755/papyrus-front/tree/0609292ff432bf2e130bc7c03c22151d9f0fcca1) for extending an edge, [Pins](https://github.com/phantom755/papyrus-front/tree/0609292ff432bf2e130bc7c03c22151d9f0fcca1/papyrus-pins) for local corrections and [Winding Join](https://github.com/phantom755/winding-join) for aligning existing charts.

Original software and documentation use the [MIT license](LICENSE). The derived examples and measurements use [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) with the [scan and mesh credits](WRAP-SOURCES.md). The images retain the wording of the original diagnostics and have been cleared for this release.
