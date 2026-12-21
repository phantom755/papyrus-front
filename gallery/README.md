# Comparing the same papyrus surface

Download the repository, extract it and open [index.html](index.html) locally. The viewer works offline. Choose two methods, select the center or outer section, and zoom or drag to inspect both panels together. Toggle the colored traces to see the scan underneath. Keyboard users can focus a panel and use the arrow keys.

GitHub displays the static sheets below directly. The top row shows the full requested region on each mesh. The middle row enlarges the central crop. In the bottom row all four panels show exactly the same XY scan window. Gold is the reference path. The colored path covers gold wherever the two coincide.

| Study | What to inspect |
| --- | --- |
| [PHerc.0139 w058, L1](w058-L1-comparison.jpg) | Long extension with visible fibers and tears. The thin plate cuts through several neighboring layers. The two front methods remain closer at the central section, but the overall case still exceeds 10% wrong. |
| [PHerc.0139 w058, L0](w058-L0-comparison.jpg) | Second long extension, partly masked in the native scan. A blank projection alone cannot establish the cause of the gap. |
| [PHerc.0139 w059, L0](w059-L0-comparison.jpg) | Large enclosed hole with input available on four edges. |
| [PHerc.0139 w059, L2](w059-L2-comparison.jpg) | Failure chosen after scoring. The corrected forecast diverges from the reference at the bend. |
| [PHerc.0211](0211-comparison.jpg) | Forward growth from 40 columns of the public segment. |
| [PHerc.0841](0841-comparison.jpg) | Longer forward growth on a different public segment. |
| [PHerc.1447](1447-comparison.jpg) | Forward growth at 8.640 µm per voxel. |

## Coordinates and display

Each surface projection uses only the requested cells. We sample cubic interpolants of the mesh five times per interval. Normals come from interpolated chart derivatives. The CT samples are trilinear, at offsets −2, 0 and +2 native voxels. We average those three intensities and apply the same linear tone curve and high-pass filter to each image. The surface scale bar assumes 5.07 voxels per interval. A surface can deform relative to the reference, so equal chart positions need not correspond to the same 3D point.

The XY panels use integer z slices of the native scan. We choose z by rounding the height of the reference vertex at the center or at 80% of the width and 75% of the height. We center a 640 by 400 pixel crop on that vertex. All four meshes are triangulated along the same diagonal and intersected with the same plane. A colored segment on the surface shows the part of that cut within the XY crop. If the forecast passes outside the crop, the corresponding line can disappear. Only two sections per site are shown. Consult the [measurements over the full target](../results/README.md).

A missing scan block is displayed as zero only for a missing key in an array with a declared zero fill value. Other download errors abort rendering. The surface images use compressed grayscale JPEG atlases. The XY images use PNG. [Source data, attribution and licensing](../DATA.md) · [Reproduction](../experiments/README.md)
