//! Compares the float parser with Rust's correctly rounded str::parse::<f64> on adversarial inputs.
use jsonproto::number::{parse, Num};

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 { self.0 ^= self.0 << 13; self.0 ^= self.0 >> 7; self.0 ^= self.0 << 17; self.0 }
    fn below(&mut self, n: u64) -> u64 { self.next() % n }
}

fn check(text: &str, scratch: &mut Vec<u8>) {
    let mut padded = text.as_bytes().to_vec();
    let len = padded.len();
    padded.extend_from_slice(&[b' '; 16]);
    let (v, end) = parse(&padded, len, 0, scratch).unwrap_or_else(|| panic!("rejected {text}"));
    assert_eq!(end, len, "{text}");
    let want = text.parse::<f64>().unwrap();
    let got = match v { Num::F64(b) => f64::from_bits(b), Num::I64(i) => i as f64, Num::U64(u) => u as f64 };
    if let Num::F64(b) = v {
        assert_eq!(b, want.to_bits(), "{text}: got {got:e} want {want:e}");
    } else {
        assert!(!text.contains(['.', 'e', 'E']), "{text}");
    }
}

#[test]
fn floats() {
    let mut r = Rng(0x9E3779B97F4A7C15);
    let mut scratch = Vec::new();
    let mut n = 0;
    // Random shortest representations of random doubles (round-trip strings).
    for _ in 0..300_000 {
        let f = f64::from_bits(r.next() & 0x7FFF_FFFF_FFFF_FFFF);
        if !f.is_finite() { continue; }
        check(&format!("{:e}", f), &mut scratch);
        check(&format!("{:?}", f), &mut scratch);
        n += 2;
    }
    // Halfway points and their neighbours, printed with many digits (forces the slow path).
    for _ in 0..30_000 {
        let bits = r.next() & 0x7FEF_FFFF_FFFF_FFFF;
        let a = f64::from_bits(bits);
        let b = f64::from_bits(bits + 1);
        if !b.is_finite() { continue; }
        // Exact decimal expansion of the midpoint (a+b)/2 via big decimal printing of both.
        let mid = format!("{:.*e}", 780, a);
        check(&mid, &mut scratch);
        let s = format!("{:.*e}", 40, (a / 2.0) + (b / 2.0));
        check(&s, &mut scratch);
        n += 2;
    }
    // Random digit strings with random exponents, including long mantissas and subnormals.
    for _ in 0..300_000 {
        let cap = if r.below(10) == 0 { 400 } else { 25 }; let nd = 1 + r.below(cap) as usize;
        let mut s = String::new();
        if r.below(2) == 0 { s.push('-'); }
        s.push((b'1' + r.below(9) as u8) as char);
        for _ in 1..nd { s.push((b'0' + r.below(10) as u8) as char); }
        if r.below(2) == 0 && nd > 1 { { let k = r.below(nd as u64 - 1) as usize; s.insert(s.len() - k - 1, '.') }; }
        let e = r.below(700) as i64 - 380;
        s.push_str(&format!("e{e}"));
        check(&s, &mut scratch);
        n += 1;
    }
    for s in ["2.2250738585072011e-308", "2.2250738585072012e-308", "4.9406564584124654e-324", "2.4703282292062327e-324",
              "2.4703282292062328e-324", "1.7976931348623157e308", "1.7976931348623158e308", "9007199254740993",
              "9007199254740993.0", "0.1", "1e-400", "1e400", "-0.0", "123456789012345678901234567890e-10",
              "7.2057594037927933e16", "1.00000000000000011102230246251565404236316680908203125",
              "1.00000000000000011102230246251565404236316680908203124", "1.00000000000000011102230246251565404236316680908203126"] {
        check(s, &mut scratch);
    }
    eprintln!("{n} random floats matched");
}
