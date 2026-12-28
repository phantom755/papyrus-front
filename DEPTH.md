# Experimental depth fusion for Papyrus Ink 3D

[Release guide](RESEARCH.md) · [Download the studies](Scroll-Studies-2026.zip?raw=true) · [Inspect the line detector](papyrus_lines.py)

Paths below refer to the extracted study folders.

This code-only extension compares two local fusion methods against [Papyrus Ink 3D at d84a604](https://github.com/phantom755/papyrus-ink-3d/tree/d84a604ee971cad4da5df2323e220b5a47653a39). It ships no models, CT data, annotations or cached predictions. Use it in a separate directory with that revision importable as `papyrus_ink`. Follow the original project's setup instructions for its compiled tracing library, Python dependencies, PyTorch and verified weights. The six Python files in this extension use standard Python, NumPy, SciPy and the upstream package.

The original submission is unchanged. Both modes are development experiments. Use an empty destination distinct from any released prediction store. A visible score is a model response, not proof of ink or a transcription.

## Test locally

Use a PowerShell session with the upstream Python environment active. Replace the path with your installed checkout.

```powershell
$env:PYTHONPATH = 'D:\path\to\papyrus-ink-3d'
python -m unittest -v test_depth_fusion test_sparse_fusion test_stream
python infer_depth.py --help
```

The tests use synthetic examples and local Zarr v2 stores. They need no weights or GPU.

## Run on a native scan

Provide a local uint8 ZYX .npy or level-zero Zarr v2 with known isotropic spacing. For example, the following reads the 128³ center of the upstream 384³ example array with its native spacing. The requested coordinates are local to that example, in voxel units.

```powershell
python infer_depth.py raw.npy centered.zarr --voxel-um 9.366 --weights D:\path\to\weights --device cpu --z 128 256 --y 128 256 --x 128 256
python infer_depth.py raw.npy sparse.zarr --sparse --voxel-um 9.366 --weights D:\path\to\weights --device cpu --z 128 256 --y 128 256 --x 128 256
```

Use the actual scan spacing for any other input. Axis intervals include the first index and exclude the last. Omitting the intervals requests the full source. Each 192³ input uses only its own CT data and the upstream weights. The 32-voxel margins keep predictions in a central 128³ core. Only complete, requested regions are meaningful. Output uses the upstream OME-Zarr v2 writer. The default device is CUDA. Choose CPU explicitly if needed. On a new machine, first try one core to assess memory use and runtime.

Use `--resume` only with unchanged inputs, weights, mode, source path, bounds and device. Neither experiment can resume a job from the other or from the original released model. The upstream job fingerprint identifies a source path and settings. It cannot protect against replacing a file in place.

- Centered retains the union of positive reader votes. Both local means and attenuation are computed within a single core.
- Sparse adds weak estimates at previously unsupported locations. New scores are capped at 90 and the centered output is identical at every already occupied voxel. Keep the centered run if an explicit support mask is needed. The additional positions are `(centered == 0) & (sparse > 0)`.

On two labeled scrolls the sparse rule improved mean ranking slightly. On PHerc.1447 the gain was small enough for spatial block resampling to include a loss. At a wider projection it also picked the marked member of fewer opposing winding pairs overall. Treat the outputs as separate hypotheses. No upstream result or prize status is implied.
