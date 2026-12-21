//! Papyrus Front. Local moments and dense normal profiles in packed 192³ tiles.
//! The Python adapter validates shapes and holds all array references during these calls.
// Local, chart-independent ray walking on a sparse, bit-packed surface field.
use std::ops::{Add, Mul, Sub};
use std::slice::{from_raw_parts, from_raw_parts_mut};
#[repr(C)]
#[derive(Copy, Clone, Debug, Default)]
pub struct V(f32, f32, f32);
impl Add for V {
    type Output = Self;
    #[inline(always)]
    fn add(self, b: V) -> V {
        V(self.0 + b.0, self.1 + b.1, self.2 + b.2)
    }
}
impl Sub for V {
    type Output = Self;
    #[inline(always)]
    fn sub(self, b: V) -> V {
        V(self.0 - b.0, self.1 - b.1, self.2 - b.2)
    }
}
impl Mul<f32> for V {
    type Output = Self;
    #[inline(always)]
    fn mul(self, b: f32) -> V {
        V(self.0 * b, self.1 * b, self.2 * b)
    }
}
impl V {
    #[inline(always)]
    fn dot(self, b: V) -> f32 {
        self.0 * b.0 + self.1 * b.1 + self.2 * b.2
    }
    #[inline(always)]
    fn norm(self) -> f32 {
        self.dot(self).sqrt()
    }
    #[inline(always)]
    fn unit(self) -> V {
        self * (1. / self.norm().max(0.000001))
    }
    #[inline(always)]
    fn cross(self, b: V) -> V {
        V(
            self.1 * b.2 - self.2 * b.1,
            self.2 * b.0 - self.0 * b.2,
            self.0 * b.1 - self.1 * b.0,
        )
    }
}
// Only x is bit-packed. Map indices are xyz. Tile storage is z, y, x / 8.
struct Mask<'a> {
    shape: [usize; 3],
    map: &'a [i32],
    bytes: &'a [u8],
    origin: V,
}
impl<'a> Mask<'a> {
    const BLOCK: usize = 192 * 192 * 24;
    // Aligned bit fields at most 32 voxels wide. Missing tiles are empty.
    #[inline(always)]
    fn line(&self, x: i32, y: i32, z: i32) -> u32 {
        if x < 0 || y < 0 || z < 0 {
            return 0;
        }
        let rx = (x / 192) as usize;
        let ry = (y / 192) as usize;
        let rz = (z / 192) as usize;
        if rx >= self.shape[0] || ry >= self.shape[1] || rz >= self.shape[2] {
            return 0;
        }
        let t = self.map[(rx * self.shape[1] + ry) * self.shape[2] + rz];
        if t < 0 {
            return 0;
        }
        let d = t as usize * Self::BLOCK
            + ((z % 192) * 192 + y % 192) as usize * 24
            + ((x % 192) as usize / 8);
        u32::from_le_bytes(self.bytes[d..d + 4].try_into().unwrap())
    }
    #[inline(always)]
    fn row(&self, x: i32, y: i32, z: i32) -> u32 {
        // Callers need at most 25 low bits (radius <= 12). A shift of
        // seven or fewer bits therefore still leaves the full window.
        let start = x & !31;
        let s = (x & 31) as u32;
        let a = self.line(start, y, z) >> s;
        if s < 8 {
            a
        } else {
            a | (self.line(start + 32, y, z) << (32 - s))
        }
    }
}
#[derive(Copy, Clone)]
struct Estimate {
    n: V,
    shift: f32,
    trust: f32,
}
fn observe(data: &Mask, p: V, n: V, r: f32, d: f32) -> Estimate {
    let a = p - data.origin;
    let m = r.ceil() as i32;
    let reach = 1. / (r * r);
    let sharp = 1. / (d * d) - reach;
    let x = a.0.round() as i32 - m;
    let y = a.1.round() as i32;
    let z = a.2.round() as i32;
    let mut mass = 0.;
    let mut center = V::default();
    let mut diag = V::default();
    let mut sym = V::default();
    let mask = (1u32 << (2 * m + 1)) - 1;
    for iz in z - m..=z + m {
        let w = iz as f32 - a.2;
        for iy in y - m..=y + m {
            let v = iy as f32 - a.1;
            let rad = 1. - (w * w + v * v) * reach;
            if rad <= 0. {
                continue;
            }
            let mut bits = data.row(x, iy, iz) & mask;
            let off = n.1 * v + n.2 * w;
            while bits != 0 {
                let i = bits.trailing_zeros() as i32;
                bits &= bits - 1;
                let u = (i + x) as f32 - a.0;
                let q = n.0 * u + off;
                let val = rad - u * u * reach - sharp * q * q;
                if val <= 0. {
                    continue;
                }
                let gain = val * val;
                let b = V(u, v, w);
                mass += gain;
                center = center + b * gain;
                diag = diag + V(u * u, v * v, w * w) * gain;
                sym = sym + V(v * w, w * u, u * v) * gain;
            }
        }
    }
    if mass < 3. {
        return Estimate {
            n,
            shift: 0.,
            trust: 0.,
        };
    }
    let V(x, y, z) = center * (1. / mass);
    let V(xx, yy, zz) = diag * (1. / mass) - V(x * x, y * y, z * z);
    let V(yz, zx, xy) = sym * (1. / mass) - V(y * z, z * x, x * y);
    // One iteration of inverse covariance applied to the prior normal.
    let h = 0.12;
    let ab = V(xx + h, xy, zx);
    let bc = V(xy, yy + h, yz);
    let ca = V(zx, yz, zz + h);
    let dir = (bc.cross(ca) * n.0 + ca.cross(ab) * n.1 + ab.cross(bc) * n.2).unit();
    let small = dir.0 * ab.dot(dir) + dir.1 * bc.dot(dir) + dir.2 * ca.dot(dir) - h;
    let ratio = (1. - small * 5. / (xx + yy + zz).max(0.001)).clamp(0., 1.);
    let trust = (mass / (r * r * 1.2)).clamp(0., 1.) * ratio;
    let shift = V(x, y, z).dot(dir);
    Estimate {
        n: dir,
        shift,
        trust,
    }
}
/// # Safety
/// Caller provides contiguous typed buffers of the sizes in `info` and `n`.
/// Each point has a normal, a five-float output and a radius at most 12.
/// Tile indices must be valid or negative. Input and output must not alias.
#[no_mangle]
pub unsafe extern "C" fn field(
    info: *const i32,
    tiles: *const u8,
    grid: *const i32,
    points: *const V,
    normals: *const V,
    n: usize,
    out: *mut f32,
    r: f32,
    d: f32,
) {
    let m = from_raw_parts(info, 7);
    let shape = [m[0] as usize, m[1] as usize, m[2] as usize];
    let x = Mask {
        shape,
        map: from_raw_parts(grid, shape.iter().product()),
        bytes: from_raw_parts(tiles, (m[3] as usize) * Mask::BLOCK),
        origin: V(m[4] as f32, m[5] as f32, m[6] as f32),
    };
    let pts = from_raw_parts(points, n);
    let ns = from_raw_parts(normals, n);
    let ans = from_raw_parts_mut(out, 5 * n);
    for i in 0..n {
        let v = observe(&x, pts[i], ns[i], r, d);
        ans[5 * i..5 * i + 5].copy_from_slice(&[v.n.0, v.n.1, v.n.2, v.shift, v.trust])
    }
}

impl<'a> Mask<'a> {
    #[inline(always)]
    fn probe(&self, a: V) -> f32 {
        if a.0 < -0.5 || a.1 < -0.5 || a.2 < -0.5 {
            return 0.;
        }
        let i = (a.0 + 0.5) as i32;
        let j = (a.1 + 0.5) as i32;
        let k = (a.2 + 0.5) as i32;
        let block = [(i / 192) as usize, (j / 192) as usize, (k / 192) as usize];
        if block[0] >= self.shape[0] || block[1] >= self.shape[1] || block[2] >= self.shape[2] {
            return 0.;
        }
        let tile = self.map[(block[0] * self.shape[1] + block[1]) * self.shape[2] + block[2]];
        if tile < 0 {
            return 0.;
        }
        let start = tile as usize * Self::BLOCK;
        let f = start + (((k % 192) * 192 + (j % 192)) * 24 + i % 192 / 8) as usize;
        let bit = 1u8 << (i & 7);
        if self.bytes[f] & bit == 0 {
            0.
        } else {
            1.
        }
    }
}
const WIDTH: usize = 65;
const RAD: i32 = 32;

/// # Safety
/// Same array contract as `field`, with 65 float output samples per point.
/// The radius is constant and all axes of the normals have magnitude <= 1.
#[no_mangle]
pub unsafe extern "C" fn profile(
    info: *const i32,
    tiles: *const u8,
    grid: *const i32,
    points: *const V,
    normals: *const V,
    n: usize,
    out: *mut f32,
    scale: f32,
) {
    let m = from_raw_parts(info, 7);
    let shape = [m[0] as usize, m[1] as usize, m[2] as usize];
    let data = Mask {
        shape,
        map: from_raw_parts(grid, shape.iter().product()),
        bytes: from_raw_parts(tiles, (m[3] as usize) * Mask::BLOCK),
        origin: V(m[4] as f32, m[5] as f32, m[6] as f32),
    };
    let pts = from_raw_parts(points, n);
    let ns = from_raw_parts(normals, n);
    let ans = from_raw_parts_mut(out, WIDTH * n);
    for i in 0..n {
        let normal = ns[i];
        let u = if normal.2.abs() < 0.74 {
            V(0., 0., 1.)
        } else {
            V(0., 1., 0.)
        };
        let a = normal.cross(u).unit() * scale;
        let b = normal.cross(a);
        let p = pts[i] - data.origin;
        for j in 0..WIDTH {
            let x = p + normal * ((j as i32 - RAD) as f32);
            let mut z = data.probe(x) * 2.;
            for q in [a, b, a + b, a - b] {
                z += data.probe(x + q) + data.probe(x - q);
            }
            ans[WIDTH * i + j] = z * 0.1;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn unaligned_bit_range_crosses_a_block_edge() {
        let mut bytes = vec![0u8; Mask::BLOCK * 2];
        bytes[23] = 128;
        bytes[Mask::BLOCK] = 3;
        let map = [0, 1];
        let mask = Mask {
            shape: [2, 1, 1],
            map: &map,
            bytes: &bytes,
            origin: V::default(),
        };
        assert_eq!(mask.row(188, 0, 0) & 0xff, 0b00111000);
        for i in 168..=195 {
            let expected = (0..25)
                .map(|b| {
                    if (191..=193).contains(&(i + b)) {
                        1u32 << b
                    } else {
                        0
                    }
                })
                .sum::<u32>();
            assert_eq!(mask.row(i, 0, 0) & 0x1ffffff, expected);
        }
        assert_eq!(mask.probe(V(191., 0., 0.)), 1.);
        assert_eq!(mask.probe(V(192., 0., 0.)), 1.);
        assert_eq!(mask.probe(V(193.51, 0., 0.)), 0.);
        assert_eq!(mask.probe(V(-1., 0., 0.)), 0.);
        assert_eq!(mask.probe(V(1., -2., 0.)), 0.);
    }

    #[test]
    fn empty_field_cannot_pull_a_front() {
        let map = [-1];
        let mask = Mask {
            shape: [1, 1, 1],
            map: &map,
            bytes: &[],
            origin: V::default(),
        };
        let got = observe(&mask, V(10., 11., 12.), V(0., 0., 1.), 8.5, 5.1);
        assert_eq!(got.shift, 0.);
        assert_eq!(got.trust, 0.);
        assert_eq!(got.n.2, 1.);
    }

    #[test]
    fn row_reads_across_a_negative_origin() {
        let mut bytes = vec![0u8; Mask::BLOCK];
        bytes[0] = 1;
        let mask = Mask {
            shape: [1, 1, 1],
            map: &[0],
            bytes: &bytes,
            origin: V::default(),
        };
        for i in -24..=0 {
            assert_eq!(mask.row(i, 0, 0) & 0x1ffffff, 1u32 << (-i));
        }
    }
}
