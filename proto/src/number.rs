//! Number parsing: SWAR integer digits, Eisel-Lemire for floats, and an exact big-integer fallback.
//! Integer-only arithmetic throughout, so the result is the correctly rounded IEEE-754 double.

use crate::pow5::POW5;

pub const INF_BITS: u64 = 0x7FF0_0000_0000_0000;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Num {
    I64(i64),
    U64(u64),
    F64(u64), // bits
}

#[inline(always)]
fn is_digit(c: u8) -> bool {
    c.wrapping_sub(b'0') < 10
}

#[inline(always)]
fn load8(s: &[u8], p: usize) -> u64 {
    u64::from_le_bytes(s[p..p + 8].try_into().unwrap())
}

/// True when all eight bytes are ASCII digits.
#[inline(always)]
pub fn all_digits8(v: u64) -> bool {
    ((v & 0xF0F0_F0F0_F0F0_F0F0) | (((v.wrapping_add(0x0606_0606_0606_0606)) & 0xF0F0_F0F0_F0F0_F0F0) >> 4))
        == 0x3333_3333_3333_3333
}

/// Value of eight ASCII digits, the first in the lowest byte.
#[inline(always)]
pub fn digits8(v: u64) -> u64 {
    let v = (v & 0x0F0F_0F0F_0F0F_0F0F).wrapping_mul(2561) >> 8;
    let v = (v & 0x00FF_00FF_00FF_00FF).wrapping_mul(6553601) >> 16;
    (v & 0x0000_FFFF_0000_FFFF).wrapping_mul(42949672960001) >> 32
}

#[inline(always)]
fn mul128(a: u64, b: u64) -> (u64, u64) {
    let r = (a as u128) * (b as u128);
    (r as u64, (r >> 64) as u64)
}

/// Eisel-Lemire. Returns (bits, exact) for w * 10^q; exact is false when the fast product could not decide.
pub fn eisel_lemire(q: i64, w: u64) -> (u64, bool) {
    if w == 0 || q < -342 {
        return (0, true);
    }
    if q > 308 {
        return (INF_BITS, true);
    }
    let lz = w.leading_zeros();
    let w = w << lz;
    let index = (q + 342) as usize;
    let hi5 = POW5[2 * index];
    let lo5 = POW5[2 * index + 1];
    let (mut lo, mut hi) = mul128(w, hi5);
    let mask = 0xFFFF_FFFF_FFFF_FFFFu64 >> 55;
    if hi & mask == mask {
        let (_, second_hi) = mul128(w, lo5);
        lo = lo.wrapping_add(second_hi);
        if second_hi > lo {
            hi = hi.wrapping_add(1);
        }
    }
    let mut exact = true;
    if lo == 0xFFFF_FFFF_FFFF_FFFF && !(q >= -27 && q <= 55) {
        exact = false;
    }
    let upperbit = (hi >> 63) as i64;
    let mut mantissa = hi >> (upperbit + 64 - 52 - 3);
    let power = ((q * (152_170 + 65536)) >> 16) + 63;
    let mut power2 = power + upperbit - lz as i64 + 1023;
    if power2 <= 0 {
        if -power2 + 1 >= 64 {
            return (0, exact);
        }
        mantissa >>= -power2 + 1;
        mantissa += mantissa & 1;
        mantissa >>= 1;
        power2 = (mantissa >= (1u64 << 52)) as i64;
        return (mantissa | ((power2 as u64) << 52), exact);
    }
    if lo <= 1 && q >= -4 && q <= 23 && mantissa & 3 == 1 {
        if (mantissa << (upperbit + 64 - 52 - 3)) == hi {
            mantissa &= !1;
        }
    }
    mantissa += mantissa & 1;
    mantissa >>= 1;
    if mantissa >= (2u64 << 52) {
        mantissa = 1u64 << 52;
        power2 += 1;
    }
    mantissa &= !(1u64 << 52);
    if power2 >= 0x7FF {
        return (INF_BITS, exact);
    }
    (mantissa | ((power2 as u64) << 52), exact)
}

// ---------- exact fallback ----------

pub const LIMBS: usize = 320;

struct Big {
    d: [u32; LIMBS],
    n: usize,
}

impl Big {
    fn small(v: u64) -> Big {
        let mut b = Big { d: [0; LIMBS], n: 0 };
        b.d[0] = v as u32;
        b.d[1] = (v >> 32) as u32;
        b.n = 2;
        b.trim();
        b
    }
    fn trim(&mut self) {
        while self.n > 0 && self.d[self.n - 1] == 0 {
            self.n -= 1;
        }
    }
    fn mul_add(&mut self, m: u32, a: u32) {
        let mut carry = a as u64;
        let mut i = 0;
        while i < self.n {
            let t = (self.d[i] as u64) * (m as u64) + carry;
            self.d[i] = t as u32;
            carry = t >> 32;
            i += 1;
        }
        if carry != 0 && self.n < LIMBS {
            self.d[self.n] = carry as u32;
            self.n += 1;
        }
    }
    fn mul_pow5(&mut self, mut e: u64) {
        while e >= 13 {
            self.mul_add(1220703125, 0);
            e -= 13;
        }
        let mut p = 1u32;
        while e > 0 {
            p *= 5;
            e -= 1;
        }
        self.mul_add(p, 0);
    }
    fn shl(&mut self, s: u64) {
        let words = (s / 32) as usize;
        let bits = (s % 32) as u32;
        if self.n == 0 || words + self.n + 1 > LIMBS {
            return;
        }
        let mut i = self.n + words + 1;
        while i > 0 {
            i -= 1;
            let src = i as isize - words as isize;
            let hi = if src >= 0 && (src as usize) < self.n { self.d[src as usize] } else { 0 };
            let lo = if src >= 1 && ((src - 1) as usize) < self.n { self.d[(src - 1) as usize] } else { 0 };
            self.d[i] = if bits == 0 { hi } else { (hi << bits) | (lo >> (32 - bits)) };
        }
        self.n = self.n + words + 1;
        self.trim();
    }
    fn cmp(&self, o: &Big) -> i32 {
        if self.n != o.n {
            return if self.n > o.n { 1 } else { -1 };
        }
        let mut i = self.n;
        while i > 0 {
            i -= 1;
            if self.d[i] != o.d[i] {
                return if self.d[i] > o.d[i] { 1 } else { -1 };
            }
        }
        0
    }
}

/// Compares D * 10^e10 with the halfway point between floats `k` and `k + 1`.
fn cmp_halfway(digits: &[u8], sticky: bool, e10: i64, k: u64) -> i32 {
    let frac = k & ((1u64 << 52) - 1);
    let ef = (k >> 52) as i64;
    let (m, e2) = if ef == 0 { (frac, -1074i64) } else { (frac | (1u64 << 52), ef - 1075) };
    let mut v = Big::small(0);
    let mut i = 0;
    while i < digits.len() {
        v.mul_add(10, (digits[i] - b'0') as u32);
        i += 1;
    }
    if sticky {
        v.mul_add(10, 1);
    }
    let e10 = if sticky { e10 - 1 } else { e10 };
    let mut h = Big::small(2 * m + 1);
    let d = e2 - 1;
    if e10 >= 0 {
        v.mul_pow5(e10 as u64);
    } else {
        h.mul_pow5((-e10) as u64);
    }
    if e10 >= d {
        v.shl((e10 - d) as u64);
    } else {
        h.shl((d - e10) as u64);
    }
    v.cmp(&h)
}

/// Correctly rounded bits of the decimal with significant `digits` (no leading zeros) times 10^e10,
/// starting from a candidate within a few units in the last place.
pub fn slow_path(digits: &[u8], sticky: bool, e10: i64, mut k: u64) -> u64 {
    let mut rounds = 0;
    while rounds < 8 {
        rounds += 1;
        if k < INF_BITS {
            let up = cmp_halfway(digits, sticky, e10, k);
            if up > 0 || (up == 0 && k & 1 == 1) {
                k += 1;
                continue;
            }
        }
        if k > 0 {
            let down = cmp_halfway(digits, sticky, e10, k - 1);
            if down < 0 || (down == 0 && (k - 1) & 1 == 0) {
                k -= 1;
                continue;
            }
        }
        break;
    }
    k
}

pub const MAX_DIGITS: usize = 800;

/// Parses the number starting at `p` (a '-' or digit). Returns the value and the end position,
/// or None if the grammar is not matched. `s` must have 8 readable bytes past every position (padding).
pub fn parse(s: &[u8], len: usize, p: usize, scratch: &mut Vec<u8>) -> Option<(Num, usize)> {
    let neg = s[p] == b'-';
    let mut j = p + neg as usize;
    if j >= len {
        return None;
    }
    let int_start = j;
    let mut w: u64 = 0;
    if s[j] == b'0' {
        j += 1;
    } else if is_digit(s[j]) {
        while j + 8 <= len && all_digits8(load8(s, j)) && j - int_start + 8 <= 19 {
            w = w.wrapping_mul(100_000_000).wrapping_add(digits8(load8(s, j)));
            j += 8;
        }
        while j < len && is_digit(s[j]) {
            w = w.wrapping_mul(10).wrapping_add((s[j] - b'0') as u64);
            j += 1;
        }
    } else {
        return None;
    }
    let int_end = j;
    let mut is_float = false;
    let mut frac_start = j;
    let mut frac_end = j;
    if j < len && s[j] == b'.' {
        is_float = true;
        j += 1;
        frac_start = j;
        while j + 8 <= len && all_digits8(load8(s, j)) {
            j += 8;
        }
        while j < len && is_digit(s[j]) {
            j += 1;
        }
        frac_end = j;
        if frac_end == frac_start {
            return None;
        }
    }
    let mut exp: i64 = 0;
    if j < len && (s[j] | 0x20) == b'e' {
        is_float = true;
        j += 1;
        let mut eneg = false;
        if j < len && (s[j] == b'+' || s[j] == b'-') {
            eneg = s[j] == b'-';
            j += 1;
        }
        let es = j;
        while j < len && is_digit(s[j]) {
            if exp < 0x1000_0000 {
                exp = exp * 10 + (s[j] - b'0') as i64;
            }
            j += 1;
        }
        if j == es {
            return None;
        }
        if eneg {
            exp = -exp;
        }
    }
    let int_digits = int_end - int_start;
    if !is_float && int_digits <= 20 {
        // Up to 19 digits cannot overflow; a 20th digit is checked.
        let mut fits = true;
        if int_digits == 20 {
            let mut v: u64 = 0;
            let mut i = int_start;
            while i < int_end {
                let d = (s[i] - b'0') as u64;
                if v > (u64::MAX - d) / 10 {
                    fits = false;
                }
                v = v.wrapping_mul(10).wrapping_add(d);
                i += 1;
            }
            w = v;
        }
        if fits {
            if neg {
                if w <= 1u64 << 63 {
                    return Some((Num::I64((w as i64).wrapping_neg()), j));
                }
            } else if w <= i64::MAX as u64 {
                return Some((Num::I64(w as i64), j));
            } else {
                return Some((Num::U64(w), j));
            }
        }
    }
    // Float with at most 19 digits in all: the significand is exact in a u64 (leading zeros included).
    let int_digits = int_end - int_start;
    let frac_digits = frac_end - frac_start;
    if int_digits + frac_digits <= 19 {
        let mut i = frac_start;
        while i + 8 <= frac_end {
            w = w * 100_000_000 + digits8(load8(s, i));
            i += 8;
        }
        while i < frac_end {
            w = w * 10 + (s[i] - b'0') as u64;
            i += 1;
        }
        let q = exp - frac_digits as i64;
        let sign = (neg as u64) << 63;
        let (b, exact) = eisel_lemire(q, w);
        if exact {
            return Some((Num::F64(b | sign), j));
        }
    }
    // Long or undecided: gather the significant digits.
    scratch.clear();
    let mut i = int_start;
    let mut e10 = exp;
    let mut sticky = false;
    while i < int_end {
        let c = s[i];
        if !(scratch.is_empty() && c == b'0') {
            if scratch.len() < MAX_DIGITS {
                scratch.push(c);
            } else {
                e10 += 1;
                sticky |= c != b'0';
            }
        }
        i += 1;
    }
    i = frac_start;
    while i < frac_end {
        let c = s[i];
        if scratch.is_empty() && c == b'0' {
            e10 -= 1;
        } else if scratch.len() < MAX_DIGITS {
            scratch.push(c);
            e10 -= 1;
        } else {
            sticky |= c != b'0';
        }
        i += 1;
    }
    let sign = (neg as u64) << 63;
    let nd = scratch.len();
    if nd == 0 {
        return Some((Num::F64(sign), j));
    }
    let take = if nd < 19 { nd } else { 19 };
    let mut w: u64 = 0;
    i = 0;
    while i < take {
        w = w * 10 + (scratch[i] - b'0') as u64;
        i += 1;
    }
    let q = e10 + (nd - take) as i64;
    let truncated = sticky || {
        let mut t = false;
        let mut r = take;
        while r < nd {
            t |= scratch[r] != b'0';
            r += 1;
        }
        t
    };
    let (b0, x0) = eisel_lemire(q, w);
    let bits = if !truncated {
        if x0 { b0 } else { slow_path(scratch, sticky, e10, b0) }
    } else {
        let (b1, x1) = eisel_lemire(q, w + 1);
        if x0 && x1 && b0 == b1 { b0 } else { slow_path(scratch, sticky, e10, b0) }
    };
    Some((Num::F64(bits | sign), j))
}
