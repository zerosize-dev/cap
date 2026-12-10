//! Unit tests: exact tape layout, number conversion, error codes/positions, buffer contracts.
use cap_harness::*;
use ErrorCode::{Capacity, Empty, MaxDepth, Number, Padding, Syntax, Unclosed, Utf8};
const STR: ErrorCode = ErrorCode::String;

type Rec = (u8, u8, u64, u64);

/// Tape records without the to_value() cross-check (whose f64 oracle is Rust's own parser).
fn raw_tape_of(s: &[u8]) -> Vec<Rec> {
    let input = PaddedInput::new(s);
    let mut p = Parser::new();
    let t = p.parse(&input).unwrap();
    (0..t.len()).map(|i| { let r = t.record(i); (r.tag, r.aux, r.value, r.payload) }).collect()
}

fn tape_of(s: &[u8]) -> Vec<Rec> {
    let input = PaddedInput::new(s);
    let mut p = Parser::new();
    let t = p.parse(&input).unwrap_or_else(|e| panic!("{:?}: {e:?}", String::from_utf8_lossy(&s[..s.len().min(80)])));
    t.to_value().unwrap();
    (0..t.len()).map(|i| { let r = t.record(i); (r.tag, r.aux, r.value, r.payload) }).collect()
}

fn err(s: &[u8]) -> (ErrorCode, usize) {
    let input = PaddedInput::new(s);
    let mut p = Parser::new();
    match p.parse(&input) {
        Err(Error::Json { code, pos }) => (code, pos),
        Ok(_) => panic!("{:?} accepted", String::from_utf8_lossy(&s[..s.len().min(80)])),
        Err(e) => panic!("{:?}: {e:?}", String::from_utf8_lossy(&s[..s.len().min(80)])),
    }
}

fn num(s: &str) -> (u8, u64) {
    let t = tape_of(s.as_bytes());
    assert_eq!(t.len(), 1);
    assert_eq!(t[0].0, TAG_NUMBER);
    assert_eq!(t[0].2, 0, "number record value = source offset");
    (t[0].1, t[0].3)
}

fn f64_bits(s: &str) -> u64 {
    let (aux, bits) = num(s);
    assert_eq!(aux, AUX_F64, "{s}");
    bits
}

#[test]
fn tape_layout_nested() {
    // offsets: [0 {1 "a"2-4 :5 1@6 ,7 "b"8-10 :11 [12 ]13 }14 ,15 "x"16-18 ,19 true@20 ,24 null@25 ]29
    let t = tape_of(br#"[{"a":1,"b":[]},"x",true,null]"#);
    let want: Vec<Rec> = vec![
        (TAG_ARR_START, 0, 11, 4), // value: index of the matching end record, payload: element count
        (TAG_OBJ_START, 0, 7, 2),  // payload: member count
        (TAG_KEY, 0, 3, 1),        // value: offset of the first content byte, payload: byte length
        (TAG_NUMBER, AUX_I64, 6, 1),
        (TAG_KEY, 0, 9, 1),
        (TAG_ARR_START, 0, 6, 0),
        (TAG_ARR_END, 0, 5, 0), // value: index of the matching start record
        (TAG_OBJ_END, 0, 1, 0),
        (TAG_STRING, 0, 17, 1),
        (TAG_BOOL, 0, 1, 0),
        (TAG_NULL, 0, 0, 0),
        (TAG_ARR_END, 0, 0, 0),
    ];
    assert_eq!(t, want);
}

#[test]
fn scalars_at_root_and_whitespace() {
    assert_eq!(tape_of(b"true"), vec![(TAG_BOOL, 0, 1, 0)]);
    assert_eq!(tape_of(b"false"), vec![(TAG_BOOL, 0, 0, 0)]);
    assert_eq!(tape_of(b" \t\r\n null \n"), vec![(TAG_NULL, 0, 0, 0)]);
    assert_eq!(tape_of(b"\"\""), vec![(TAG_STRING, 0, 1, 0)]);
    assert_eq!(tape_of(b"[ ]"), vec![(TAG_ARR_START, 0, 1, 0), (TAG_ARR_END, 0, 0, 0)]);
    assert_eq!(tape_of(b"{\n}"), vec![(TAG_OBJ_START, 0, 1, 0), (TAG_OBJ_END, 0, 0, 0)]);
    let ws = b" \t\n\r";
    for n in 0..40 {
        let pad: Vec<u8> = (0..n).map(|i| ws[i % 4]).collect();
        let doc = [&pad[..], b"[", &pad, b"1", &pad, b",", &pad, b"{", &pad, b"\"k\"", &pad, b":", &pad, b"2", &pad, b"}", &pad, b"]", &pad].concat();
        assert_eq!(tape_of(&doc).len(), 7, "ws run {n}");
    }
}

#[test]
fn string_escape_flag_and_raw_span() {
    let t = tape_of(br#"["plain","a\"b","\\","\u00e9\n","\ud83d\ude00"]"#);
    let strs: Vec<(u8, u64)> = t[1..6].iter().map(|r| (r.1, r.3)).collect();
    assert_eq!(strs, vec![(0, 5), (1, 4), (1, 2), (1, 8), (1, 12)]);
    // UTF-8 passes through raw.
    let t = tape_of("\"Леонард 日本 😀\"".as_bytes());
    assert_eq!(t, vec![(TAG_STRING, 0, 1, "Леонард 日本 😀".len() as u64)]);
}

#[test]
fn integers() {
    assert_eq!(num("0"), (AUX_I64, 0));
    assert_eq!(num("-1"), (AUX_I64, u64::MAX));
    assert_eq!(num("9223372036854775807"), (AUX_I64, i64::MAX as u64));
    assert_eq!(num("-9223372036854775808"), (AUX_I64, i64::MIN as u64));
    assert_eq!(num("9223372036854775808"), (AUX_U64, 1 << 63));
    assert_eq!(num("18446744073709551615"), (AUX_U64, u64::MAX));
    // Beyond u64 / below i64::MIN: f64, like serde_json.
    assert_eq!(f64_bits("18446744073709551616"), 18446744073709551616f64.to_bits());
    assert_eq!(f64_bits("-9223372036854775809"), (-9223372036854775809f64).to_bits());
    for k in 1..=20 {
        let s = "9".repeat(k);
        let t = tape_of(s.as_bytes());
        t.iter().for_each(|_| ());
    }
}

#[test]
fn floats_exact() {
    let cases = [
        "-0", "-0.0", "0.0", "0e0", "0.1", "0.2", "0.3", "1.5", "-2.5e-3", "1E10", "1e+10", "1e-10",
        "123456.789e3", "0.30000000000000004", "2.2250738585072014e-308", "2.2250738585072011e-308",
        "4.9406564584124654e-324", "1.7976931348623157e308", "5e-324", "1e-400", "-1e-400",
        "9007199254740993.0", "0.000000000000000000000000000000001234",
        "1.00000000000000011102230246251565404236316680908203125",
        "7.2057594037927933e16", "3.141592653589793238462643383279", "1e22", "1e23", "8.98846567431158e307",
    ];
    for s in cases {
        let (aux, bits) = num(s);
        let want = s.parse::<f64>().unwrap().to_bits();
        if s == "-0" {
            assert_eq!((aux, bits), (AUX_F64, (-0.0f64).to_bits()));
            continue;
        }
        assert_eq!(aux & 7, AUX_F64, "{s}");
        if aux & AUX_INEXACT == 0 {
            assert_eq!(bits, want, "{s}");
        } else {
            assert!((bits as i64 - want as i64).abs() <= 1, "{s}");
        }
    }
}

#[test]
fn number_errors() {
    for (s, pos) in [("01", 0), ("-", 0), ("-a", 0), ("1.", 0), ("1.e5", 0), ("1e", 0), ("1e+", 0), ("00", 0),
                     ("[1, -01]", 4), ("[.5]", 1), ("1e400", 0), ("-1e309", 0), ("[2,1e99999]", 3)] {
        let e = err(s.as_bytes());
        if s == "[.5]" {
            assert_eq!(e, (Syntax, pos), "{s}");
        } else {
            assert_eq!(e, (Number, pos), "{s}");
        }
    }
    // a number must be followed by a delimiter
    assert_eq!(err(b"1x"), (Syntax, 1));
    assert_eq!(err(b"[1.5true]"), (Syntax, 4));
    assert_eq!(err(b"-0.0.1"), (Syntax, 4));
}

#[test]
fn structural_errors() {
    assert_eq!(err(b""), (Empty, 0));
    assert_eq!(err(b"   "), (Empty, 3));
    assert_eq!(err(b"[1,"), (Unclosed, 3));
    assert_eq!(err(b"{\"a\":"), (Unclosed, 5));
    assert_eq!(err(b"[1,]"), (Syntax, 3));
    assert_eq!(err(b"[,1]"), (Syntax, 1));
    assert_eq!(err(b"{\"a\" 1}"), (Syntax, 5));
    assert_eq!(err(b"{\"a\":1,}"), (Syntax, 7));
    assert_eq!(err(b"{1:2}"), (Syntax, 1));
    assert_eq!(err(b"[1 2]"), (Syntax, 3));
    assert_eq!(err(b"[}"), (Syntax, 1));
    assert_eq!(err(b"{]"), (Syntax, 1));
    assert_eq!(err(b"1 2"), (Syntax, 2));
    assert_eq!(err(b"[[[]]"), (Unclosed, 5));
    assert_eq!(err(b"{\"a\":["), (Unclosed, 6));
    assert_eq!(err(b"tru"), (Syntax, 0));
    assert_eq!(err(b"truex"), (Syntax, 4));
    assert_eq!(err(b"nul"), (Syntax, 0));
    assert_eq!(err(b"[1]\0"), (Syntax, 3));
    assert_eq!(err(b"\x01"), (Syntax, 0));
}

#[test]
fn string_errors() {
    assert_eq!(err(b"\"abc"), (STR, 0));
    assert_eq!(err(b"[\"a\x01b\"]"), (STR, 1));
    assert_eq!(err(b"\"\\x\""), (STR, 0));
    assert_eq!(err(b"\"\\u12g4\""), (STR, 0));
    assert_eq!(err(b"[0,\"\xff\"]"), (Utf8, 3));
    assert_eq!(err(b"\"\xc0\x80\""), (Utf8, 0)); // overlong
    assert_eq!(err(b"\"\xed\xa0\x80\""), (Utf8, 0)); // surrogate
    assert_eq!(err(b"\"\xf4\x90\x80\x80\""), (Utf8, 0)); // > U+10FFFF
    assert_eq!(err(b"{\"\xe2\x82\":1}"), (Utf8, 1)); // truncated, in a key
    assert_eq!(err(b"\xef\xbb\xbf{}"), (Syntax, 0)); // BOM
}

#[test]
fn depth_limit() {
    let ok = format!("{}{}", "[".repeat(MAX_DEPTH), "]".repeat(MAX_DEPTH));
    assert_eq!(tape_of(ok.as_bytes()).len(), 2 * MAX_DEPTH);
    let deep = format!("{}{}", "[".repeat(MAX_DEPTH + 1), "]".repeat(MAX_DEPTH + 1));
    assert_eq!(err(deep.as_bytes()), (MaxDepth, MAX_DEPTH));
    let objs = format!("{}1{}", "{\"k\":".repeat(MAX_DEPTH), "}".repeat(MAX_DEPTH));
    assert_eq!(tape_of(objs.as_bytes()).len(), 3 * MAX_DEPTH + 1);
}

/// Inputs that need more than one inner LoopBound budget (999_999 steps) in each loop.
#[test]
fn long_inputs_cross_step_budgets() {
    let n = 1_500_000;
    let arr = format!("[{}0]", "0,".repeat(n));
    let t = tape_of(arr.as_bytes());
    assert_eq!(t[0], (TAG_ARR_START, 0, n as u64 + 2, n as u64 + 1));

    let s = format!("\"{}\"", "a".repeat(9_000_000));
    assert_eq!(tape_of(s.as_bytes()), vec![(TAG_STRING, 0, 1, 9_000_000)]);

    let s = format!("\"{}\"", "Л".repeat(4_500_000));
    assert_eq!(tape_of(s.as_bytes()), vec![(TAG_STRING, 0, 1, 9_000_000)]);

    let s = format!("{}1{}", " ".repeat(8_500_000), "\n".repeat(7_000_000));
    assert_eq!(tape_of(s.as_bytes()), vec![(TAG_NUMBER, AUX_I64, 8_500_000, 1)]);

    // 9M-digit mantissas through the slow number path.  (Rust's str::parse::<f64> returns inf
    // for the last one, so these are checked against the known value directly.)
    let one = (TAG_NUMBER, AUX_F64, 0, 1f64.to_bits());
    assert_eq!(raw_tape_of(format!("0.{}1", "0".repeat(9_000_000)).as_bytes()), vec![(TAG_NUMBER, AUX_F64, 0, 0)]);
    assert_eq!(raw_tape_of(format!("1.{}", "0".repeat(9_000_000)).as_bytes()), vec![one]);
    assert_eq!(raw_tape_of(format!("1{}e-9000000", "0".repeat(9_000_000)).as_bytes()), vec![one]);
    assert_eq!(raw_tape_of(format!("0.{}1e9000001", "0".repeat(9_000_000)).as_bytes()), vec![one]);
    assert_eq!(raw_tape_of(format!("1e-{}1", "0".repeat(9_000_000)).as_bytes()), vec![(TAG_NUMBER, AUX_F64, 0, 0.1f64.to_bits())]);
    assert_eq!(raw_tape_of(format!("1e-1{}", "0".repeat(9_000_000)).as_bytes()), vec![(TAG_NUMBER, AUX_F64, 0, 0)]);
    assert_eq!(err(format!("1e1{}", "0".repeat(9_000_000)).as_bytes()), (Number, 0));

    // the C ABI region bound rejects inputs beyond the declared maximum before parse runs
    let huge = vec![b' '; 17_000_000];
    let input = PaddedInput::new(&huge);
    assert!(matches!(Parser::new().parse(&input), Err(Error::Abi(_)) | Err(Error::Json { code: Capacity, .. })));
}

#[test]
fn every_alignment() {
    // Shift a document across all 8 word alignments (and both sides of word boundaries).
    let doc = r#"{"key":"vаlue\n","n":[-12.5e1,0.696468466152,18446744073709551615,true,null],"Л":{}}"#;
    let want = oracle(doc.as_bytes()).unwrap();
    for pad in 0..24 {
        let s = format!("{}{doc}", " ".repeat(pad));
        let input = PaddedInput::new(s.as_bytes());
        let mut p = Parser::new();
        assert_eq!(p.parse(&input).unwrap().to_value().unwrap(), want, "pad {pad}");
    }
}

/// The C ABI contract: input padding, tape capacity, stack size.
#[test]
fn buffer_contract() {
    use cap_harness::ffi::*;
    let bytes = b"[1,2,3]";
    let mut src = vec![0u64; (bytes.len() >> 3) + 2];
    unsafe { std::ptr::copy_nonoverlapping(bytes.as_ptr(), src.as_mut_ptr().cast(), bytes.len()) };
    let mut stack = vec![0u64; STACK_WORDS];
    let mut tape = vec![0u64; 2 * bytes.len()];
    let call = |src: &[u64], stack: &mut [u64], tape: &mut [u64], len: i64| unsafe {
        let s = RulSlice { ptr: src.as_ptr().cast(), byte_len: src.len() * 8 };
        let mut k = RulSliceMut { ptr: stack.as_mut_ptr().cast(), byte_len: stack.len() * 8 };
        let mut t = RulSliceMut { ptr: tape.as_mut_ptr().cast(), byte_len: tape.len() * 8 };
        let r = cap_parse(&s, &mut k, &mut t, len);
        (r.status, r.bits as i64)
    };
    let code = |v: i64| ((-v) & 255, (-v) >> 8);
    assert_eq!(call(&src, &mut stack, &mut tape, 7), (0, 10));
    // too few source words for the length
    assert_eq!(code(call(&src[..1], &mut stack, &mut tape, 7).1), (Padding as i64, 0));
    // non-zero byte after the end of the input
    assert_eq!(code(call(&src, &mut stack, &mut tape, 6).1), (Padding as i64, 0));
    // tape smaller than 2 words per byte, stack smaller than STACK_WORDS
    assert_eq!(code(call(&src, &mut stack, &mut tape[..13], 7).1), (Capacity as i64, 0));
    assert_eq!(code(call(&src, &mut stack[..100], &mut tape, 7).1), (Capacity as i64, 0));
    assert_eq!(code(call(&src, &mut stack, &mut tape, 0).1), (Empty as i64, 0));
    assert_eq!(code(call(&src, &mut stack, &mut tape, -5).1), (Empty as i64, 0));
}
