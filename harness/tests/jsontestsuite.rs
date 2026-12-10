//! nst/JSONTestSuite (test_parsing): every y_ file must be accepted with a tape equal to
//! serde_json's value, every n_ file rejected.  i_ files are implementation-defined; cap's
//! choices are pinned so a change in behaviour is noticed.
use cap_harness::{oracle, Error, PaddedInput, Parser};
use std::path::Path;

fn cases(prefix: &str) -> Vec<(String, Vec<u8>)> {
    let dir = Path::new(env!("CARGO_MANIFEST_DIR")).join("testdata/jsontestsuite");
    let mut v: Vec<_> = std::fs::read_dir(&dir)
        .unwrap()
        .filter_map(|e| {
            let name = e.unwrap().file_name().into_string().unwrap();
            name.starts_with(prefix).then(|| {
                let bytes = std::fs::read(dir.join(&name)).unwrap();
                (name, bytes)
            })
        })
        .collect();
    v.sort();
    v
}

fn parse(bytes: &[u8]) -> Result<serde_json::Value, Error> {
    let input = PaddedInput::new(bytes);
    let mut p = Parser::new();
    let tape = p.parse(&input)?;
    Ok(tape.to_value().unwrap_or_else(|e| panic!("tape invariant: {e}")))
}

#[test]
fn y_accepted_and_equal_to_serde() {
    let cases = cases("y_");
    assert_eq!(cases.len(), 95);
    let mut fails = vec![];
    for (name, bytes) in &cases {
        match parse(bytes) {
            Ok(v) => {
                let want = oracle(bytes).unwrap_or_else(|e| panic!("{name}: oracle rejects: {e}"));
                if v != want {
                    fails.push(format!("{name}: {v} != {want}"));
                }
            }
            Err(e) => fails.push(format!("{name}: rejected {e:?}")),
        }
    }
    assert!(fails.is_empty(), "{fails:#?}");
}

#[test]
fn n_rejected() {
    let cases = cases("n_");
    assert_eq!(cases.len(), 188);
    let mut fails = vec![];
    for (name, bytes) in &cases {
        match parse(bytes) {
            Err(Error::Json { .. }) => {}
            other => fails.push(format!("{name}: {other:?}")),
        }
    }
    assert!(fails.is_empty(), "{fails:#?}");
}

/// Implementation-defined inputs.  cap: numbers whose magnitude overflows f64 are rejected
/// (ERR_NUMBER), underflow rounds to 0, integers beyond u64 become f64; \u escapes are
/// checked for 4 hex digits only (lone surrogates are accepted, as RFC 8259's grammar allows);
/// the input must be UTF-8 (no BOM, no UTF-16); nesting is limited to 1024.
#[test]
fn i_pinned() {
    let accept = [
        "i_number_double_huge_neg_exp.json",
        "i_number_real_underflow.json",
        "i_number_too_big_neg_int.json",
        "i_number_too_big_pos_int.json",
        "i_number_very_big_negative_int.json",
        "i_object_key_lone_2nd_surrogate.json",
        "i_string_1st_surrogate_but_2nd_missing.json",
        "i_string_1st_valid_surrogate_2nd_invalid.json",
        "i_string_incomplete_surrogate_and_escape_valid.json",
        "i_string_incomplete_surrogate_pair.json",
        "i_string_incomplete_surrogates_escape_valid.json",
        "i_string_invalid_lonely_surrogate.json",
        "i_string_invalid_surrogate.json",
        "i_string_inverted_surrogates_U+1D11E.json",
        "i_string_lone_second_surrogate.json",
        "i_structure_500_nested_arrays.json",
    ];
    let mut got_accept = vec![];
    for (name, bytes) in cases("i_") {
        let input = PaddedInput::new(&bytes);
        let mut p = Parser::new();
        match p.parse(&input) {
            Ok(_) => got_accept.push(name),
            Err(Error::Json { .. }) => {}
            Err(e) => panic!("{name}: {e:?}"),
        }
    }
    assert_eq!(got_accept, accept);
}
