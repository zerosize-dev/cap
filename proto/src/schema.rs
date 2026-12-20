//! Speculative fast path for lines that are flat objects with known keys in a known order, written
//! compactly. It produces exactly the tape of the general parser, or gives up (None) at the first
//! surprise, after which the caller runs the general parser. It never accepts invalid JSON:
//! every piece it accepts is checked against the grammar.

use crate::number::{self, Num};
use crate::*;

/// One expected separator plus key, such as `,"level":`, as two masked little-endian words.
pub struct Field {
    lo: u64,
    hi: u64,
    lo_mask: u64,
    hi_mask: u64,
    len: usize,
    key_off: usize, // offset of the key's first byte within the pattern
    key_len: usize,
}

pub struct Schema {
    pub fields: Vec<Field>,
}

impl Schema {
    /// `keys` must be plain ASCII without quotes, backslashes or control characters, each pattern ≤ 16 bytes.
    pub fn new(keys: &[&str]) -> Schema {
        let mut fields = Vec::new();
        for (i, k) in keys.iter().enumerate() {
            let pat = format!("{}\"{}\":", if i == 0 { "{" } else { "," }, k).into_bytes();
            assert!(pat.len() <= 16);
            let mut b = [0u8; 16];
            b[..pat.len()].copy_from_slice(&pat);
            let mask = |n: usize| if n >= 8 { u64::MAX } else { (1u64 << (8 * n)) - 1 };
            fields.push(Field {
                lo: u64::from_le_bytes(b[..8].try_into().unwrap()),
                hi: u64::from_le_bytes(b[8..].try_into().unwrap()),
                lo_mask: mask(pat.len().min(8)),
                hi_mask: mask(pat.len().saturating_sub(8)),
                len: pat.len(),
                key_off: 2,
                key_len: k.len(),
            });
        }
        Schema { fields }
    }
}

#[inline(always)]
fn load8(s: &[u8], p: usize) -> u64 {
    u64::from_le_bytes(s[p..p + 8].try_into().unwrap())
}

const ONES: u64 = 0x0101_0101_0101_0101;
const HIGHS: u64 = 0x8080_8080_8080_8080;

/// Bytes of v that are a quote, a backslash, below 0x20 or at least 0x80: the lowest flagged byte is exact.
#[inline(always)]
fn specials(v: u64) -> u64 {
    let q = v ^ (ONES * b'"' as u64);
    let b = v ^ (ONES * b'\\' as u64);
    let zq = q.wrapping_sub(ONES) & !q;
    let zb = b.wrapping_sub(ONES) & !b;
    let ctrl = v.wrapping_sub(ONES * 0x20) & !v;
    (zq | zb | ctrl | v) & HIGHS
}

/// Scans a string body starting at p (just past the opening quote) in s[..len]; `s` has 8 bytes of padding.
/// Returns (end quote position, has_backslash) for ASCII strings without control characters.
#[inline(always)]
fn scan_string(s: &[u8], len: usize, mut p: usize) -> Option<(usize, bool)> {
    let mut escaped = false;
    loop {
        if p + 8 > len + 8 {
            return None;
        }
        let m = specials(load8(s, p));
        if m == 0 {
            p += 8;
            continue;
        }
        let at = p + (m.trailing_zeros() / 8) as usize;
        if at >= len {
            return None;
        }
        match s[at] {
            b'"' => return Some((at, escaped)),
            b'\\' => {
                // Skip the escaped byte; unescape() validates the escape later.
                if at + 1 >= len || s[at + 1] < 0x20 || s[at + 1] >= 0x80 {
                    return None;
                }
                escaped = true;
                p = at + 2;
            }
            _ => return None, // control character or non-ASCII: let the general parser decide
        }
    }
}

impl Parser {
    /// Tries the schema's fast path on s[..len] (with 16 readable bytes past len).
    pub fn parse_schema(&mut self, sch: &Schema, s: &[u8], len: usize) -> Option<()> {
        self.tape.clear();
        self.strings.clear();
        let tape = &mut self.tape;
        tape.push(T_OBJ << 56);
        let mut p = 0;
        for f in &sch.fields {
            if p + f.len > len
                || (load8(s, p) & f.lo_mask) != f.lo
                || (load8(s, p + 8) & f.hi_mask) != f.hi
            {
                return None;
            }
            tape.push((T_STR << 56) | (p + f.key_off) as u64);
            tape.push(f.key_len as u64);
            p += f.len;
            if p >= len {
                return None;
            }
            let c = s[p];
            if c == b'"' {
                let (q, esc) = scan_string(s, len, p + 1)?;
                if !esc {
                    tape.push((T_STR << 56) | (p + 1) as u64);
                    tape.push((q - p - 1) as u64);
                } else {
                    let off = self.strings.len();
                    unescape_into(s, p + 1, q, &mut self.strings)?;
                    tape.push((T_ESC << 56) | off as u64);
                    tape.push((self.strings.len() - off) as u64);
                }
                p = q + 1;
            } else if c == b'-' || c.wrapping_sub(b'0') < 10 {
                let (v, e) = number::parse(s, len, p, &mut self.scratch)?;
                match v {
                    Num::I64(x) => { tape.push(T_I64 << 56); tape.push(x as u64); }
                    Num::U64(x) => { tape.push(T_U64 << 56); tape.push(x); }
                    Num::F64(b) => { tape.push(T_F64 << 56); tape.push(b); }
                }
                p = e;
            } else if c == b't' && p + 4 <= len && &s[p..p + 4] == b"true" {
                tape.push(T_TRUE << 56);
                p += 4;
            } else if c == b'f' && p + 5 <= len && &s[p..p + 5] == b"false" {
                tape.push(T_FALSE << 56);
                p += 5;
            } else if c == b'n' && p + 4 <= len && &s[p..p + 4] == b"null" {
                tape.push(T_NULL << 56);
                p += 4;
            } else {
                return None;
            }
        }
        // The next byte must close the object, and end the text.
        if p + 1 != len || s[p] != b'}' {
            return None;
        }
        let end = tape.len() as u64;
        tape.push((T_OBJ_END << 56) | 0);
        tape[0] |= end + 1;
        Some(())
    }
}
