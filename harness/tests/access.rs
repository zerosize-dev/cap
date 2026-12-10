//! Tape access API: lazy unescape (`cap_unescape`) and key lookup (`cap_find_key`).
//!
//! Every string/key record of every document is decoded by cap and compared with an
//! independent reference decoder (and with serde_json whenever the string has no unpaired
//! surrogate escape, which serde rejects but cap decodes to U+FFFD).  Every key of every object
//! is looked up and must resolve to the value of its *first* occurrence; absent keys, near-miss
//! keys and invalid arguments get the documented negative codes.
use cap_harness::{PaddedInput, Parser, Tape, TAG_ARR_START, TAG_KEY, TAG_OBJ_START, TAG_STRING};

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
    fn pick<'a, T>(&mut self, xs: &'a [T]) -> &'a T {
        &xs[self.below(xs.len())]
    }
}

fn iters() -> usize {
    std::env::var("CAP_FUZZ_ITERS").ok().and_then(|v| v.parse().ok()).unwrap_or(20_000)
}

/// Reference JSON string-body decoder (input already validated by the parser).
fn reference_unescape(raw: &[u8]) -> Vec<u8> {
    fn hex4(b: &[u8]) -> u32 {
        u32::from_str_radix(std::str::from_utf8(&b[..4]).unwrap(), 16).unwrap()
    }
    let mut out = Vec::new();
    let mut i = 0;
    while i < raw.len() {
        if raw[i] != b'\\' {
            out.push(raw[i]);
            i += 1;
            continue;
        }
        let e = raw[i + 1];
        i += 2;
        let c = match e {
            b'"' => '"',
            b'\\' => '\\',
            b'/' => '/',
            b'b' => '\u{8}',
            b'f' => '\u{c}',
            b'n' => '\n',
            b'r' => '\r',
            b't' => '\t',
            b'u' => {
                let hi = hex4(&raw[i..]);
                i += 4;
                if (0xD800..0xDC00).contains(&hi)
                    && raw.len() >= i + 6
                    && raw[i] == b'\\'
                    && raw[i + 1] == b'u'
                    && (0xDC00..0xE000).contains(&hex4(&raw[i + 2..]))
                {
                    let lo = hex4(&raw[i + 2..]);
                    i += 6;
                    char::from_u32(0x10000 + ((hi - 0xD800) << 10) + (lo - 0xDC00)).unwrap()
                } else {
                    char::from_u32(hi).unwrap_or('\u{FFFD}')
                }
            }
            _ => unreachable!("invalid escape survived the parser"),
        };
        let mut buf = [0u8; 4];
        out.extend_from_slice(c.encode_utf8(&mut buf).as_bytes());
    }
    out
}

/// Decoded key/value pairs of object record `obj` in member order, as (key, value index).
fn members(t: &Tape, obj: usize) -> Vec<(Vec<u8>, usize)> {
    let mut out = Vec::new();
    let mut i = obj + 1;
    while t.record(i).tag == TAG_KEY {
        let v = i + 1;
        out.push((reference_unescape(t.raw_str(i)), v));
        let r = t.record(v);
        i = if r.tag == TAG_OBJ_START || r.tag == TAG_ARR_START { r.value as usize + 1 } else { v + 1 };
    }
    out
}

/// Check unescape on every string record and find_key on every object of `doc`.
fn check_doc(p: &mut Parser, doc: &[u8]) {
    let input = PaddedInput::new(doc);
    let Ok(t) = p.parse(&input) else { return };
    let ctx = || String::from_utf8_lossy(doc).into_owned();
    for i in 0..t.len() {
        let r = t.record(i);
        if r.tag == TAG_KEY || r.tag == TAG_STRING {
            let raw = t.raw_str(i);
            let got = t.unescape(i).unwrap();
            let want = reference_unescape(raw);
            assert!(got == want, "record {i} of {}: got {:?} want {:?}", ctx(), String::from_utf8_lossy(&got), String::from_utf8_lossy(&want));
            let quoted = [&b"\""[..], raw, b"\""].concat();
            if let Ok(s) = serde_json::from_slice::<String>(&quoted) {
                assert_eq!(got, s.as_bytes(), "serde disagrees on record {i} of {}", ctx());
            }
            // a buffer one byte shorter than the raw span is always refused
            if !raw.is_empty() {
                let mut small = vec![0u8; raw.len() - 1];
                assert_eq!(t.unescape_raw(i, &mut small), -2, "short out buffer, record {i} of {}", ctx());
            }
        } else {
            let mut out = vec![0u8; 16];
            assert_eq!(t.unescape_raw(i, &mut out), -1, "non-string record {i} of {}", ctx());
        }
        if r.tag == TAG_OBJ_START {
            let ms = members(&t, i);
            for (k, _) in &ms {
                let first = ms.iter().find(|(k2, _)| k2 == k).unwrap().1;
                assert_eq!(t.find_key(i, k), Some(first), "key {:?} of object {i} in {}", String::from_utf8_lossy(k), ctx());
                // near misses: a prefix and an extension must not match unless they are keys too
                for probe in [&k[..k.len().saturating_sub(1)], &[&k[..], b"\x01"].concat()[..]] {
                    let want = ms.iter().find(|(k2, _)| k2 == probe).map(|m| m.1);
                    assert_eq!(t.find_key(i, probe), want, "probe {:?} of object {i} in {}", String::from_utf8_lossy(probe), ctx());
                }
            }
            assert_eq!(t.find_key(i, b"\x00no such key\x00"), None);
        } else {
            assert_eq!(t.find_key_raw(i as i64, b"a", 1), -2, "non-object record {i} of {}", ctx());
        }
    }
}

#[test]
fn unescape_examples() {
    let mut p = Parser::new();
    let cases: &[(&str, &str)] = &[
        (r#""""#, ""),
        (r#""plain ascii text, longer than eight bytes""#, "plain ascii text, longer than eight bytes"),
        (r#""\"\\\/\b\f\n\r\t""#, "\"\\/\u{8}\u{c}\n\r\t"),
        (r#""\u0000\u001f\u0041\u00e9\u07ff\u0800\uffff""#, "\u{0}\u{1f}A\u{e9}\u{7ff}\u{800}\u{ffff}"),
        (r#""\uD83D\uDE00 \ud834\udd1e""#, "😀 𝄞"),
        (r#""\ud800""#, "\u{fffd}"),
        (r#""\udc00x""#, "\u{fffd}x"),
        (r#""\ud800\ud800\udc00""#, "\u{fffd}\u{10000}"),
        (r#""\ud800\n""#, "\u{fffd}\n"),
        (r#""\ud800\u0041""#, "\u{fffd}A"),
        (r#""héllo wörld €😀""#, "héllo wörld €😀"),
        (r#""01234567\n01234567\\""#, "01234567\n01234567\\"),
    ];
    for (doc, want) in cases {
        let input = PaddedInput::new(doc.as_bytes());
        let t = p.parse(&input).unwrap();
        assert_eq!(t.unescape(0).unwrap(), want.as_bytes(), "{doc}");
    }
}

#[test]
fn unescape_every_alignment_and_length() {
    let mut p = Parser::new();
    for n in 0..40 {
        for shift in 0..8 {
            for esc in ["", "\\n", "\\u00e9", "\\ud83d\\ude00"] {
                let body: String = (0..n).map(|i| (b'a' + (i % 26) as u8) as char).collect();
                let (l, r) = body.split_at(n / 2);
                let doc = format!("{}\"{l}{esc}{r}\"", " ".repeat(shift));
                let input = PaddedInput::new(doc.as_bytes());
                let t = p.parse(&input).unwrap();
                let want = reference_unescape(t.raw_str(0));
                assert_eq!(t.unescape(0).unwrap(), want, "{doc}");
            }
        }
    }
}

#[test]
fn unescape_long_strings_cross_step_budgets() {
    let mut p = Parser::new();
    // 3 MB plain (8-byte copy path) and 2.4 MB of escapes (per-escape path), > 1M steps each
    let plain = format!("\"{}\"", "abcdefgh".repeat(375_000));
    let escaped = format!("\"{}\"", "\\n\\u00e9x".repeat(200_000));
    for doc in [plain, escaped] {
        let input = PaddedInput::new(doc.as_bytes());
        let t = p.parse(&input).unwrap();
        assert_eq!(t.unescape(0).unwrap(), reference_unescape(t.raw_str(0)));
    }
}

#[test]
fn find_key_examples() {
    let mut p = Parser::new();
    let doc = br#"{"a":1,"b":{"a":2,"c":[{"a":3}]},"ab":4,"":5,"a\u0062c":6,"\u00e9":7,"a":8,"z\n":[1,[2]],"last":null}"#;
    let input = PaddedInput::new(doc);
    let t = p.parse(&input).unwrap();
    let num = |i: usize| t.number_text(i).to_owned();
    let get = |k: &[u8]| t.find_key(0, k);
    assert_eq!(num(get(b"a").unwrap()), "1"); // first of the duplicate keys
    assert_eq!(num(get(b"ab").unwrap()), "4");
    assert_eq!(num(get(b"").unwrap()), "5");
    assert_eq!(num(get(b"abc").unwrap()), "6"); // escaped key matched by its decoded form
    assert_eq!(num(get("é".as_bytes()).unwrap()), "7");
    assert_eq!(t.record(get(b"last").unwrap()).tag, cap_harness::TAG_NULL);
    assert!(get(b"z\n").is_some()); // skipped the nested arrays correctly
    assert_eq!(get(b"c"), None); // keys of nested objects are not members
    assert_eq!(get(b"a\\u0062c"), None); // the raw escaped spelling is not the key
    assert_eq!(get(b"abcd"), None);
    let inner = get(b"b").unwrap();
    assert_eq!(num(t.find_key(inner, b"a").unwrap()), "2");
    // invalid arguments
    assert_eq!(t.find_key_raw(1, b"a", 1), -2); // a key record, not an object
    assert_eq!(t.find_key_raw(-1, b"a", 1), -2);
    assert_eq!(t.find_key_raw(t.len() as i64, b"a", 1), -2);
    assert_eq!(t.find_key_raw(1 << 40, b"a", 1), -2);
    assert_eq!(t.find_key_raw(0, b"a", -1), -3);
    assert_eq!(t.find_key_raw(0, b"a", 2), -3); // longer than the key buffer
    assert_eq!(t.find_key_raw(0, &vec![b'a'; 1_000_000], 999_999), -3);
    // empty object
    let input = PaddedInput::new(b"{}");
    let t = p.parse(&input).unwrap();
    assert_eq!(t.find_key(0, b""), None);
}

#[test]
fn find_key_many_members() {
    // 300k members: the member walk crosses the 1M-step loop budget
    let mut p = Parser::new();
    let mut doc = String::from("{");
    for i in 0..300_000 {
        doc.push_str(&format!("\"k{i}\":[{i}],"));
    }
    doc.push_str("\"end\":true}");
    let input = PaddedInput::new(doc.as_bytes());
    let t = p.parse(&input).unwrap();
    assert_eq!(t.number_text(t.find_key(0, b"k299999").unwrap() + 1), "299999");
    assert!(t.find_key(0, b"end").is_some());
    assert_eq!(t.find_key(0, b"k300000"), None);
}

fn key_text(r: &mut Rng, out: &mut String) {
    // a small alphabet so that duplicates, prefixes and escaped spellings collide often
    out.push('"');
    for _ in 0..r.below(6) {
        match r.below(8) {
            0 => out.push_str("\\u0061"),
            1 => out.push_str(r.pick(&["\\n", "\\\"", "\\\\", "\\/"])),
            2 => out.push_str(r.pick(&["\\ud83d\\ude00", "😀", "\\ud800", "é", "\\u00e9"])),
            _ => out.push(*r.pick(&['a', 'b', 'a', 'c'])),
        }
    }
    out.push('"');
}

fn string_text(r: &mut Rng, out: &mut String) {
    out.push('"');
    for _ in 0..*r.pick(&[0usize, 1, 3, 7, 8, 9, 15, 16, 17, 40, 100]) {
        match r.below(12) {
            0 => out.push_str(r.pick(&["\\\"", "\\\\", "\\/", "\\b", "\\f", "\\n", "\\r", "\\t"])),
            1 => out.push_str(&format!("\\u{:04x}", r.pick(&[0x0u32, 0x1f, 0x41, 0x7f, 0x80, 0x7ff, 0x800, 0xfffd, 0xffff]))),
            2 => out.push_str(r.pick(&["\\ud83d\\ude00", "\\uDBFF\\uDFFF", "\\ud800", "\\udfff", "\\ud800\\ud800"])),
            3 => out.push(*r.pick(&['é', 'Л', '日', '€', '😀', '\u{10ffff}'])),
            _ => {
                let c = (b'0' + r.below(70) as u8) as char;
                out.push(if c == '\\' { 'x' } else { c });
            }
        }
    }
    out.push('"');
}

fn value(r: &mut Rng, depth: usize, out: &mut String) {
    match if depth > 4 { 2 + r.below(2) } else { r.below(4) } {
        0 => {
            out.push('{');
            for i in 0..r.below(7) {
                if i > 0 {
                    out.push(',');
                }
                key_text(r, out);
                out.push(':');
                value(r, depth + 1, out);
            }
            out.push('}');
        }
        1 => {
            out.push('[');
            for i in 0..r.below(5) {
                if i > 0 {
                    out.push(',');
                }
                value(r, depth + 1, out);
            }
            out.push(']');
        }
        2 => string_text(r, out),
        _ => out.push_str(r.pick(&["0", "-1.5e3", "true", "null", "123456789"])),
    }
}

#[test]
fn random_documents() {
    let mut r = Rng(0xACCE55);
    let mut p = Parser::new();
    for _ in 0..iters() {
        let mut doc = String::new();
        value(&mut r, 0, &mut doc);
        let input = PaddedInput::new(doc.as_bytes());
        p.parse(&input).unwrap_or_else(|e| panic!("{e:?}: {doc}"));
        check_doc(&mut p, doc.as_bytes());
    }
}

#[test]
fn jsontestsuite_and_corpus() {
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR"));
    let mut p = Parser::new();
    for dir in [root.join("testdata/jsontestsuite"), root.join("../bench/data")] {
        let Ok(rd) = std::fs::read_dir(&dir) else { continue };
        for e in rd {
            let path = e.unwrap().path();
            let name = path.file_name().unwrap().to_string_lossy().into_owned();
            if path.extension().is_some_and(|x| x == "json") && !name.starts_with("n_") {
                check_doc(&mut p, &std::fs::read(&path).unwrap());
            }
        }
    }
}

