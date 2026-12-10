//! Differential tests against serde_json: random documents (generated as text, so whitespace,
//! escapes, raw UTF-8 and every number shape appear) and byte-level mutations of them.
//! Iterations scale with CAP_FUZZ_ITERS (default 20_000 per test).
use cap_harness::{oracle, Error, ErrorCode, PaddedInput, Parser};

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    fn below(&mut self, n: usize) -> usize {
        (self.next() % n as u64) as usize
    }
    fn chance(&mut self, p: f64) -> bool {
        (self.next() >> 11) as f64 / (1u64 << 53) as f64 <= p
    }
    fn pick<'a, T>(&mut self, xs: &'a [T]) -> &'a T {
        &xs[self.below(xs.len())]
    }
}

fn iters() -> usize {
    std::env::var("CAP_FUZZ_ITERS").ok().and_then(|v| v.parse().ok()).unwrap_or(20_000)
}

fn ws(r: &mut Rng, out: &mut String) {
    if r.chance(0.6) {
        return;
    }
    for _ in 0..r.below(6) {
        out.push(*r.pick(&[' ', ' ', ' ', '\n', '\t', '\r']));
    }
}

fn digits(r: &mut Rng, n: usize, out: &mut String) {
    for _ in 0..n {
        out.push((b'0' + r.below(10) as u8) as char);
    }
}

fn number(r: &mut Rng, out: &mut String) {
    if r.chance(0.3) {
        out.push('-');
    }
    let n = *r.pick(&[1, 1, 2, 3, 5, 8, 9, 12, 15, 16, 17, 18, 19, 20, 21, 25, 40]);
    if r.chance(0.2) || n == 1 && r.chance(0.3) {
        out.push('0');
    } else {
        out.push((b'1' + r.below(9) as u8) as char);
        digits(r, n - 1, out);
    }
    if r.chance(0.5) {
        out.push('.');
        if r.chance(0.2) {
            for _ in 0..r.below(25) {
                out.push('0');
            }
        }
        let k = *r.pick(&[1, 2, 3, 6, 8, 9, 12, 15, 16, 17, 18, 19, 20, 30]);
        digits(r, k, out);
    }
    if r.chance(0.25) {
        out.push(*r.pick(&['e', 'E']));
        out.push_str(r.pick(&["", "+", "-"]));
        let e = *r.pick(&[0, 1, 2, 5, 10, 20, 22, 23, 100, 290, 300, 307, 308, 309, 320, 323, 324, 330, 400]);
        out.push_str(&e.to_string());
    }
}

fn string(r: &mut Rng, out: &mut String) {
    out.push('"');
    let n = *r.pick(&[0, 1, 3, 7, 8, 9, 15, 16, 17, 40, 100]);
    for _ in 0..n {
        match r.below(14) {
            0 => out.push_str(r.pick(&["\\\"", "\\\\", "\\/", "\\b", "\\f", "\\n", "\\r", "\\t"])),
            1 => out.push_str(&format!("\\u{:04x}", r.pick(&[0x0u32, 0x1f, 0x41, 0xe9, 0x7ff, 0x800, 0xfffd, 0xffff]))),
            2 => out.push_str("\\ud83d\\ude00"),
            3 => out.push(*r.pick(&['é', 'Л', 'д', 'ß', 'Ω'])),
            4 => out.push(*r.pick(&['日', '本', '€', '\u{fffd}', '\u{feff}'])),
            5 => out.push(*r.pick(&['😀', '\u{10ffff}', '𝄞'])),
            6 => out.push_str("ЛеонардНикитин"),
            _ => out.push((b' ' + r.below(95) as u8) as char).to_owned(),
        }
        if out.ends_with('"') && !out.ends_with("\\\"") || out.ends_with('\\') && !out.ends_with("\\\\") {
            out.pop();
            out.push('x');
        }
    }
    out.push('"');
}

fn value(r: &mut Rng, depth: usize, out: &mut String) {
    let leaf = depth > 6 || r.chance(0.35);
    match if leaf { 2 + r.below(5) } else { r.below(2) } {
        0 => {
            out.push('[');
            ws(r, out);
            let n = r.below(6);
            for i in 0..n {
                if i > 0 {
                    out.push(',');
                    ws(r, out);
                }
                value(r, depth + 1, out);
                ws(r, out);
            }
            out.push(']');
        }
        1 => {
            out.push('{');
            ws(r, out);
            let n = r.below(6);
            for i in 0..n {
                if i > 0 {
                    out.push(',');
                    ws(r, out);
                }
                string(r, out);
                ws(r, out);
                out.push(':');
                ws(r, out);
                value(r, depth + 1, out);
                ws(r, out);
            }
            out.push('}');
        }
        2 | 3 => number(r, out),
        4 => string(r, out),
        _ => out.push_str(r.pick(&["true", "false", "null"])),
    }
}

fn document(r: &mut Rng) -> String {
    let mut s = String::new();
    ws(r, &mut s);
    value(r, 0, &mut s);
    ws(r, &mut s);
    s
}

fn first_diff(a: &serde_json::Value, b: &serde_json::Value, path: String) -> String {
    use serde_json::Value::*;
    match (a, b) {
        (Array(x), Array(y)) if x.len() == y.len() => {
            x.iter().zip(y).enumerate().find(|(_, (p, q))| p != q).map(|(i, (p, q))| first_diff(p, q, format!("{path}[{i}]"))).unwrap_or(path)
        }
        (Object(x), Object(y)) if x.len() == y.len() && x.keys().eq(y.keys()) => {
            x.iter().find(|(k, v)| y[*k] != **v).map(|(k, v)| first_diff(v, &y[k], format!("{path}.{k:?}"))).unwrap_or(path)
        }
        _ => format!("{path}: cap {a} vs serde {b}"),
    }
}

/// \uD800-\uDBFF not followed by \uDC00-\uDFFF, or \uDC00-\uDFFF not preceded by a high one.
fn has_lone_surrogate(b: &[u8]) -> bool {
    let hex = |i: usize| b.get(i..i + 4).and_then(|h| u16::from_str_radix(std::str::from_utf8(h).ok()?, 16).ok());
    let mut i = 0;
    while i + 1 < b.len() {
        if b[i] == b'\\' {
            if b[i + 1] == b'u' {
                if let Some(c) = hex(i + 2) {
                    if (0xD800..0xDC00).contains(&c) {
                        let lo = (b.get(i + 6) == Some(&b'\\') && b.get(i + 7) == Some(&b'u')).then(|| hex(i + 8)).flatten();
                        if !lo.is_some_and(|l| (0xDC00..0xE000).contains(&l)) {
                            return true;
                        }
                        i += 12;
                        continue;
                    }
                    if (0xDC00..0xE000).contains(&c) {
                        return true;
                    }
                }
            }
            i += 2;
        } else {
            i += 1;
        }
    }
    false
}

/// Value equality where f64s may differ by 1 ULP.  Tape::to_value() has already checked that
/// every f64 is exact unless its record carries AUX_INEXACT (> 19 significant digits with an
/// ambiguous truncation), so this only admits those documented cases.
fn eq_ulp(a: &serde_json::Value, b: &serde_json::Value) -> bool {
    use serde_json::Value::*;
    match (a, b) {
        (Array(x), Array(y)) => x.len() == y.len() && x.iter().zip(y).all(|(p, q)| eq_ulp(p, q)),
        (Object(x), Object(y)) => x.len() == y.len() && x.iter().zip(y).all(|((k, p), (l, q))| k == l && eq_ulp(p, q)),
        (Number(x), Number(y)) if x.is_f64() && y.is_f64() => {
            let (p, q) = (x.as_f64().unwrap().to_bits() as i64, y.as_f64().unwrap().to_bits() as i64);
            (p - q).abs() <= 1
        }
        _ => a == b,
    }
}

/// Compare cap with serde_json on one input; returns whether cap accepted it.
fn check(bytes: &[u8]) -> bool {
    let input = PaddedInput::new(bytes);
    let mut p = Parser::new();
    let ours = p.parse(&input);
    let want = oracle(bytes);
    let show = || {
        if let Ok(dir) = std::env::var("CAP_FUZZ_DUMP") {
            let _ = std::fs::write(format!("{dir}/fail-{:016x}.json", bytes.iter().fold(0xcbf29ce484222325u64, |h, &b| (h ^ b as u64).wrapping_mul(0x100000001b3))), bytes);
        }
        String::from_utf8_lossy(&bytes[..bytes.len().min(400)]).into_owned()
    };
    match (ours, want) {
        (Ok(t), Ok(w)) => {
            let v = t.to_value().unwrap_or_else(|e| panic!("tape invariant {e}\n{}", show()));
            if !eq_ulp(&v, &w) {
                show();
                panic!("value mismatch at {}", first_diff(&v, &w, String::from("$")));
            }
            true
        }
        (Err(Error::Json { code, pos }), Err(_)) => {
            assert!(pos <= bytes.len(), "error position {pos} past end");
            let _ = code;
            false
        }
        (Err(Error::Json { code: ErrorCode::MaxDepth, .. }), Ok(_)) => false,
        (Ok(_), Err(e)) if (e.contains("surrogate") || e.contains("unicode code point") || e.contains("hex escape")) && has_lone_surrogate(bytes) => true,
        (ours, want) => panic!("disagreement: cap {:?} vs serde {:?}\n{}", ours.map(|_| ()), want.map(|_| ()), show()),
    }
}

#[test]
fn random_documents() {
    let mut r = Rng(0xC0FFEE);
    let mut accepted = 0;
    for _ in 0..iters() {
        let doc = document(&mut r);
        accepted += check(doc.as_bytes()) as usize;
    }
    // overflowing exponents (e309+ etc.) make about a third of the documents invalid
    assert!(accepted * 2 > iters(), "accepted {accepted}");
}

#[test]
fn mutated_documents() {
    let mut r = Rng(0xBADC0DE);
    let interesting: &[u8] = b"{}[]:,\"\\ \n\t0123456789-+.eEtrufalsn\x00\x01\x1f\x7f\x80\xbf\xc0\xc2\xdf\xe0\xed\xf0\xf4\xf5\xff";
    let (mut acc, mut rej) = (0, 0);
    for _ in 0..iters() {
        let mut doc = document(&mut r).into_bytes();
        for _ in 0..1 + r.below(3) {
            if doc.is_empty() {
                break;
            }
            let i = r.below(doc.len());
            match r.below(6) {
                0 => doc[i] = *r.pick(interesting),
                1 => doc.insert(i, *r.pick(interesting)),
                2 => {
                    doc.remove(i);
                }
                3 => doc.truncate(i),
                4 => {
                    let j = (i + 1 + r.below(16)).min(doc.len());
                    let span = doc[i..j].to_vec();
                    doc.splice(i..i, span);
                }
                _ => doc[i] ^= 1 << r.below(8),
            }
        }
        if check(&doc) { acc += 1 } else { rej += 1 }
    }
    assert!(acc > 0 && rej > 0, "acc {acc} rej {rej}");
}

/// Number text in isolation: every shape against Rust's own parser via the tape check.
#[test]
fn random_numbers() {
    let mut r = Rng(42);
    for _ in 0..iters() * 5 {
        let mut s = String::new();
        number(&mut r, &mut s);
        check(s.as_bytes());
        let arr = format!("[{s},{s}]");
        check(arr.as_bytes());
    }
}

/// Real-world-shaped documents from serde_json's serializer (compact and pretty).
#[test]
fn serde_roundtrip_documents() {
    let mut r = Rng(7);
    for i in 0..iters() / 4 {
        let doc = document(&mut r);
        let Ok(v) = oracle(doc.as_bytes()) else { continue };
        let text = if i % 2 == 0 { serde_json::to_string(&v) } else { serde_json::to_string_pretty(&v) }.unwrap();
        assert!(check(text.as_bytes()));
    }
}
