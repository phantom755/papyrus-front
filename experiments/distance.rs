//! Signed training labels on a masked quadmesh. Benchmark results use the upstream scorer.
use std::ops::{Add, Mul, Sub};
use std::slice::{from_raw_parts, from_raw_parts_mut};
#[repr(C)]
#[derive(Clone, Copy)]
pub struct V(f64, f64, f64);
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
impl Mul<f64> for V {
    type Output = Self;
    #[inline(always)]
    fn mul(self, b: f64) -> V {
        V(self.0 * b, self.1 * b, self.2 * b)
    }
}
impl V {
    #[inline(always)]
    fn dot(self, b: V) -> f64 {
        self.0 * b.0 + self.1 * b.1 + self.2 * b.2
    }
    #[inline(always)]
    fn sq(self) -> f64 {
        self.dot(self)
    }
}
#[inline(always)]
fn contact(p: V, a: V, b: V, c: V, best: &mut f64, q: &mut V) {
    let u = b - a;
    let v = c - a;
    let t = p - a;
    let uu = u.sq();
    let vv = v.sq();
    let uv = u.dot(v);
    let ut = t.dot(u);
    let vt = t.dot(v);
    let det = uu * vv - uv * uv;
    let x = ut * vv - vt * uv;
    let y = vt * uu - ut * uv;
    let mut check = |r: V| {
        let d = r.sq();
        if d < *best {
            *best = d;
            *q = r;
        }
    };
    if det > 1e-18 && x >= 0. && y >= 0. && x + y <= det {
        check(u * (x / det) + v * (y / det) - t);
    } else {
        check(u * ((ut / uu.max(1e-16)).clamp(0., 1.)) - t);
        let w = c - b;
        check(w * (((t - u).dot(w) / w.sq().max(1e-16)).clamp(0., 1.)) + u - t);
        check(v * ((vt / vv.max(1e-16)).clamp(0., 1.)) - t)
    }
}
/// # Safety
/// Pass aligned contiguous arrays, with number valid triples for the two point
/// inputs, h*w triples and bytes for the surface and mask, number flat indices,
/// and 2*number writable doubles. Dimensions must be positive. The binary mask
/// contains only zeros and ones. The output must not overlap any inputs.
#[no_mangle]
pub unsafe extern "C" fn distance(
    points: *const V,
    normal: *const V,
    number: usize,
    surface: *const V,
    valid: *const u8,
    h: usize,
    w: usize,
    nodes: *const i32,
    output: *mut f64,
) {
    let p = from_raw_parts(points, number);
    let norm = from_raw_parts(normal, number);
    let m = from_raw_parts(surface, h * w);
    let keep = from_raw_parts(valid, h * w);
    let ids = from_raw_parts(nodes, number);
    let out = from_raw_parts_mut(output, number * 2);
    for i in 0..number {
        let j = ids[i] as usize;
        let mut best = f64::INFINITY;
        let mut q = V(0., 0., 0.);
        let r = j / w;
        let c = j % w;
        for dr in r.saturating_sub(2)..(r + 2).min(h - 1) {
            for dc in c.saturating_sub(2)..(c + 2).min(w - 1) {
                let k = dr * w + dc;
                if keep[k] * keep[k + 1] * keep[k + w] * keep[k + w + 1] == 0 {
                    continue;
                }
                contact(p[i], m[k], m[k + w], m[k + w + 1], &mut best, &mut q);
                contact(p[i], m[k], m[k + w + 1], m[k + 1], &mut best, &mut q);
            }
        }
        let e = q.dot(norm[i]);
        out[2 * i] = e;
        out[2 * i + 1] = (best - e * e).max(0.).sqrt();
    }
}
