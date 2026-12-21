# How Papyrus Front follows a sheet

A papyrus roll contains closely spaced layers. A mesh can look smooth and still cross from one layer to the next. This method predicts a strip of 3D points from a trusted edge, keeps the strip coherent as it moves, then estimates how far each new point should move in the local normal direction.

The input field is a binary M7 surface prediction aligned with the seed. No raw CT, reference normals, reference coordinates inside the target, winding-spacing metadata or ink predictions enter inference. Native CT is used separately for the figures.

## 1. Recover a local frame

[The sampler](papyrus_front/native.rs) reads packed bits along x from lazily loaded 192³ blocks. It accumulates local position moments in a flattened ellipsoid oriented by the incoming normal. The estimator favors the direction of small variance, with a diagonal regularizer and orientation inherited from the incoming frame. Its other outputs are a signed displacement toward the local center and a support weight combining mass and planarity.

[Calibration](papyrus_front/_geometry.py) samples eroded seed points. On positions with support above 0.37 and absolute displacement below 2.45 voxels it takes a median signed offset. Fewer than 80 accepted samples leaves the offset at zero. This allows a locally consistent difference between a traced mesh and the middle of a thick predicted band.

## 2. Advance a connected strip

We rotate chart indices so the active edge points right. A smoothed difference of the last four known columns initializes the growth direction. At each step we propose a forward move of one grid interval in the tangent plane. A central sample supplies a signed correction. Two auxiliary samples at ±12 voxels along the normal help estimate orientation when central support is weak. Only the central sample supplies the displacement.

Independent point updates tend to stretch and bunch a strip, especially near a bend. We estimate a target edge vector between every adjacent pair by transporting the old edge into the current tangent plane and blending toward an orthogonal frame. The new edge minimizes

$$
\sum_i \lVert h_i-g_i\rVert^2
+14\sum_i \lVert (h_{i+1}-h_i)-e_i\rVert^2.
$$

Here `g` is the smoothed proposal, `e` the desired difference between neighbors and `h` the new 3D edge. This quadratic step is three tridiagonal solves. A bounded partial normal update restores local support. We project the direction into the updated tangent plane for the next step. The algorithm never assumes a global scroll center or a fixed spiral.

## 3. Reconcile several directions

For an enclosed hole or a partially observed frame, each usable side proposes a complete forecast. A weighted local plane supplies short gaps in an otherwise usable seed. Weights favor proximity to the source edge and smoothed surface support. Three reweighting passes reduce the influence of outlying forecasts, using a 16-voxel residual scale. Four bounded local updates combine mask support with a four-neighbor Laplacian. Unrequested blanks stay blank. No interpolation or relaxation step moves a known vertex.

An isolated complete side uses a separate growth path with optional overhang. The benchmark uses overhang to allow lateral drift and scores against the resulting mesh in 3D. Extra vertices are included in the returned mesh. They are excluded from the nominal target displayed in the gallery.

## 4. Learn the signed depth residual

A geometric prediction can sit between two peaks of M7 evidence. A local winner-takes-all rule can pull neighboring points toward different sheets. [The network](papyrus_front/model.py) estimates a distribution over integer signed shifts from −16 to +16 voxels using geometry and a short volume profile.

| Channels | Input |
| ---: | --- |
| 25 | Samples from −24 through +24 every two voxels. Each uses three depth taps from a 65-position profile. A profile averages nine parallel rays, weighting the center twice |
| 9 | Central values of the average profile on nearby anchor points |
| 1 | Known-cell indicator |
| 1 | Distance from the nearest known point, saturated at 64 cells |
| 1 | Clipped local signed calibration |
| 3 | Signed departures from local masked Gaussian fits at scales 1.65, 4 and 9 cells |

The three-resolution residual encoder and decoder has 327,225 trainable parameters. Its deepest block includes a dilated convolution. We average four probability maps after undoing normal reversal and 180-degree rotation. Reversing the normal also reverses the depth bins. The signed expectation moves new points along the normal of the geometric forecast. The default four-view setting was used for both validation and benchmark inference.

The model receives the new region plus up to 14 rows of anchor context under binary dilation. For large charts, the [correction pass](papyrus_front/correction.py) splits the convolutional work into 384-cell interiors with 64 context cells on internal sides. The initial ray and feature arrays are still materialized for the chart. Very large meshes should be processed as local charts.

## Training and selection

We generated twelve sites on each of 14 training windings and six on each of two validation windings. Each 256×256 resampled reference contributes a 192×192 interior. The extra border supports the label calculation. Masks include one-sided growth, full frames and two-sided layouts. Training forecasts stop at the requested boundary. Inference on the benchmark uses the overhang described above.

For each forecast point we find the nearest valid reference vertex and inspect nearby triangles. The label is the signed projection of the offset to the closest local triangle. Training excludes forecast labels whose tangent discrepancy reaches 3 voxels or whose absolute signed displacement reaches 22. We do not remove such points from validation case scoring. Known positions also enter training at 0.3 weight. At inference known positions bypass the update entirely.

The objective combines a softened discrete depth target, a smooth L1 penalty, a robust log penalty and residual differences at two and eight grid steps. Augmentation includes quarter turns, flips, normal reversal and a smooth height perturbation on 32% of sampled crops. AdamW follows a one-cycle schedule over 6,000 steps. An exponential moving average of parameters and batch-normalization state supplies checkpoints every 300 steps. The run uses a batch of six 80×80 crops and seed 482995.

We chose the highest mean full-region validation score for the four-view expectation. The selection metric uses a fixed 12.5-voxel spacing across the 12 validation patches. The benchmark uses its own scorer and per-case spacing. Configuration and postprocessing experiments on development and validation informed this method. [Reproduction steps](experiments/README.md) describe the split and verification.

## Limits

- A confident texture response is possible on a neighboring layer. The [failure on winding 59](gallery/w059-L2-comparison.jpg) follows a different path around a sharp bend.
- The output is a local surface hypothesis. The solver does not ensure global injectivity, stitch a whole winding, choose recto versus verso or infer letters.
- Unconstrained borders can shrink under smoothing. Check missing coverage and collapsed or folded cells in addition to normal error.
- Training, validation and the main benchmark use different windings of one scroll. Results on the other three public meshes describe agreement with those particular meshes. The small number of physical sites limits extrapolation to new scrolls.
- A confidence diagnostic based on local probability mass cannot certify that the correct layer was followed. Review on the scan before treating predictions as anchors.
