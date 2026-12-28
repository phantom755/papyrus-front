# Working across papyrus layers

**A December 2026 collection of Vesuvius Challenge tools and measurements from phantom755.**

[Papyrus Wrap source and examples](Papyrus-Wrap-0.1.0.zip?raw=true) · [Four CT sections](GALLERY.md) · [Benchmark](BENCHMARK.md) · [Other studies](STUDIES.md) · [SHA-256 checksums](SHA256SUMS.txt)

## Start with a single traced patch

If you have traced one layer of a rolled scroll, where should you start tracing the next one? [Papyrus Wrap](WRAP.md) follows the normal to the source surface, orders peaks in the public M7 prediction field and compares their displacements across the patch. It proposes a neighboring surface and marks uncertain points for review. You supply the direction and the number of layers to cross. The destination trace is needed only to evaluate a proposal.

Download and unzip [Papyrus Wrap 0.1.0](Papyrus-Wrap-0.1.0.zip?raw=true). From the extracted `papyrus-wrap` folder in a clean Python 3.10+ environment, try a simulated pair of neighbors without downloading a scroll.

```sh
python -m pip install ".[research]"
python examples/synthetic.py --output demo
```

[Use your own surface](WRAP.md#use-a-local-surface) · [Check the mesh sources](wrap-inputs.csv) · [Reproduce the experiments](REPLAY.md) · [Read the estimator](wrap-solver.py)

## How often does the proposed surface miss the comparison trace?

A large disagreement is a difference of **at least seven native voxels** from a single intersection with another public trace. The table covers all comparable positions before screening. Lower is better.

| Source and distance | Directed patches | Comparable positions | First strong peak | Smoothed control | Initial estimate | Stable estimate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PHerc. 139, one layer | 48 | 681,742 | 25.98% | 23.91% | **23.37%** | 23.71% |
| PHerc. 1447, two layers | 32 | 530,752 | 39.38% | 37.06% | **36.17%** | 36.52% |

The [full comparison](BENCHMARK.md) adds 48 development and 16 validation patches, together with coverage and matched screening. Smoothing narrowly wins after applying the same screen on PHerc. 139. Surface errors cluster, the traces are imperfect and neighboring positions share information. These rates describe the measured geometry. They cannot establish the probability of reading a word.

![PHerc. 1447 from winding 58 to 60. Cross-sections show the scan above and the surface prediction below.](1447_w058_s32_00_to060.png)

**PHerc. 1447, winding 58 toward 60.** Gold follows the reference, pink the first peak and cyan the initial estimate. On this patch the large-disagreement rate falls from 11.57% to 7.84%. [Going the other way](GALLERY.md#pherc-1447-from-60-to-58), the initial estimate still misses by seven or more voxels over 55% of the time. Inspect the CT before extending any candidate.

## Other studies and earlier tools

The [research archive](Scroll-Studies-2026.zip?raw=true) indexes 1,558 source and support files in 32 groups. The [group guide](STUDIES.md) identifies working examples and historical drivers that need their original caches, environments or path changes. The [results](RESULTS.md) include a 94-winding seam audit, reader comparisons and unsuccessful experiments. The archive preserves the evidence behind those decisions. It does not supersede the released readers.

| When you need to… | Start here |
| --- | --- |
| Fill a hole in an existing surface | [Papyrus Gap Repair](https://github.com/phantom755/papyrus-gap-repair/tree/cb8a6f29eef74330b3d6db1bdce94914f0ab1da4) |
| Examine overlapping charts | [Papyrus Overlap](https://github.com/phantom755/papyrus-overlap/tree/07442ef3839e6e155873051801243ae1d2b73574) |
| Lay a surface out in the plane | [Papyrus Flatten](https://github.com/phantom755/papyrus-flatten/tree/07bb56ad0e172c44a0d1d025ebad8ac0d4dd4dc1) |
| Extend an edge along the same layer | [Papyrus Front](https://github.com/phantom755/papyrus-front/tree/f726091decaf2c4d399ce1e45798fc1288355a28) |
| Apply local surface constraints | [Papyrus Pins](https://github.com/phantom755/papyrus-front/tree/0609292ff432bf2e130bc7c03c22151d9f0fcca1/papyrus-pins) |
| Propose a patch on a neighboring layer | [Papyrus Wrap 0.1.0](WRAP.md) |
| Join existing maps | [Winding Join 0.2.0](https://github.com/phantom755/winding-join/tree/d208c7cd668093dc4c8eb13bebce879b6faca512) |
| Generate surface ink predictions | [ScrollRead 0.1.1](https://github.com/phantom755/scrollread/tree/93e7a1b42e6f2c1d432358c8d80f531eb6792bc3) |
| Evaluate ink in a 3D volume | [Papyrus Ink 3D v2](https://github.com/phantom755/papyrus-ink-3d/tree/d45a0d9b400d3e55152e03360752fd22d1401fd4/recto) |

These links identify released versions. The additional contribution here is Papyrus Wrap and its supporting evidence. The other projects are provided for context and reuse.

## Credit and permitted use

Original software and documentation are available under the [MIT license](LICENSE). The four cross-sections and scan-derived measurements use [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Credit the Vesuvius Challenge scan contributors, registration and tracing teams and M7 authors. See [Papyrus Wrap sources](WRAP-SOURCES.md), [study credits](SOURCES.md) and the included third-party notices. Upstream assets retain their own terms. Both downloads are source archives and contain no model weights or bulk CT volumes. The branch also retains the original [Papyrus Front materials](README.md#papyrus-front) and their [separate data notices](DATA.md).
