# Reusable methods and research snapshots

[Release guide](RESEARCH.md) · [Download the studies](Scroll-Studies-2026.zip?raw=true) · [Inspect the line detector](papyrus_lines.py)

Paths below refer to the extracted study folders.

[Collection inventory](study-files.csv) · [Measurements](RESULTS.md) · [Credits and reuse](SOURCES.md)

This December 2026 archive collects 1,558 files in 32 groups from work by phantom755 with Codex, Claude and Google Antigravity. It includes input conventions, implementation choices and negative results. To use a supported reader or reproduce the primary adjacent-sheet comparison, start with the [release guide](https://github.com/phantom755/papyrus-front/blob/scroll-research-2026/RESEARCH.md).

## How to use the snapshots

Treat each directory as a separate historical workspace. Some modules are libraries, others are research drivers. Read their configuration and imports first. A driver may fetch public data, consume substantial memory, create files or start work when imported. Do not run everything in sequence. Use a fresh working directory for each group and retain the original inputs. The source collection is for inspection and adaptation.

Most geometry code uses Python with NumPy and SciPy. TIFF readers generally need tifffile or OpenCV. Check the relevant requirements files. PyTorch, ONNX Runtime, Rust, Go and machine-specific dependencies apply only to subsets. The original virtual environments, local scheduler, acquisition caches, external repositories, raw scans, reviewer images and trained model files are excluded. Some saved paths were replaced with relative paths under `workspace-data`. Scripts can depend on sibling directories, old cached metadata and pinned upstream versions. Where source hashes were used in the original study, a path change may invalidate a replay guard. The inventory hashes the distributed copies. No new experiments were run for this release.

## Three ways in

**Check a candidate for seam artifacts.** With NumPy and SciPy installed, use `python Lines/papyrus_lines.py maps scores.csv --um 9.362`. Use a new output filename. Provide at least one eligible `*-rect.npy` file containing two depth orders in a 2 × H × W array and zero values off the measured surface. Set the micrometers per map pixel to the true spacing. The implementation erodes the support by 48 pixels, skips cores under 25 mm², measures directional periodicity between 3 and 9 mm and checks the support mask at three related periods. If all inputs are skipped the historic CLI cannot produce a table. A peak can come from sheet structure or assembly. Inspect the opposite order and the mask.

**Compare depth fusion.** [Depth/USE.md](DEPTH.md) describes the separate extension for the original Papyrus Ink 3D commit. It uses the earlier reader and a local ZYX input. Centered fusion keeps the existing support. Sparse fusion allows additional weak responses. The extension has its own historical tests. It was never selected for v2.

**Inspect where a join is possible.** Start with [observations/211-seams.csv](211-seams.csv) and the definitions in [RESULTS.md](RESULTS.md). The `Audits` scripts use oriented maps with a JSON `facts` member, winding arrays and corresponding Sheetwalk X, Y, Z and confidence TIFFs. The local ranking tables and other inputs would have to be rebuilt before replay. For runnable mesh placement, see [Winding Join](https://github.com/phantom755/winding-join).

## Collection map

The C numbers preserve the original study IDs. C05 became Papyrus Wrap and ships separately. C08 contained a short handoff with no source module.

| Group | Main question or implementation |
| --- | --- |
| C01 | Trace the western bend of PHerc. 125 and check the return through CT. |
| C02 | Compare cross-scroll prediction shapes and directional controls. |
| C03 | Compare local depth fusion on small 3D volumes. See Depth for the isolated extension. |
| C04 | Follow the inner geometry of Paris 4 and identify cavities. |
| C06 | Transport fiber directions across sheets with Python and Rust implementations. |
| C07 | Locate phase jumps and evaluate alternative layer continuations. |
| C09 | Count windings and inspect bent regions in Paris 4. |
| C10 | Register two reconstructed views before comparing readers. |
| C11 | Compare competing face assignments using geometry, order and depth. |
| C12 | Fit masked wave patterns and check whether bands continue across crossings. |
| C13 | Locate repeated shapes and compare them on neighboring maps. |
| C14 | Compare edge responses with outside controls and synthetic cases. |
| C15 | Register maps and trace possible joins. This predates Winding Join. |
| C16 | Trace neighboring layers to identify repeated responses. |
| C17 | Compute physical path lengths and inspect metric distortion. |
| C18 | Check how depth shifts affect local contrast. |
| C19 | Compare overlapping windows with the same center. |
| Lines | Rank two-order maps by periodicity and flag responses aligned with the mask. |
| Audits | Inspect cross-layer agreement, columns and seams in earlier PHerc. 211 and 1447 work. |
| Depth | Six source and test files with a usage guide for the original 3D reader. |
| Transfer | PHerc. 211 registration, local repair and across-surface controls. Start with the turn, join and edge modules. |
| Review211 | Inspect multiple depth maps, row positions, gaps and winding order. |
| Paris | Compare Paris 4 chart versions, three-corner support and depth controls. |
| ReviewParis | Separate CT cross-sections, chart alignment and row controls for Paris 4. |
| Methods | Crop-local 3D readers, surface normals, slab scores, resampling and comparison code. |
| Ablations | Local cube comparisons for M7 frame guidance and input perturbations. |
| Windows | Geometric planning for evaluation regions. Does not establish writing. |
| Holdout | Scoring and comparison scripts for a separate 3D test. |
| Arc | Partial control-study sources. The included v2m patch targets the published 5984740 detector. The run was interrupted. |
| Distill | Single-reader training, parameter mixtures and evaluation code. Start with PLAN.md. |
| Student | Native 17-plane ONNX inference and preprocessing. Requires a matching model and adjacent JSON with its digest. |
| Notes | Tile sampling and teacher comparison on labeled areas. |

Historic labels such as “private” in original source comments describe the initial research environment. This package contains selected source and public-safe measurements. It makes no claim of recovered words, a title, or a complete scroll.
