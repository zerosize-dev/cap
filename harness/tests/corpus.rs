//! The benchmark corpus (tools/fetch_corpus.sh -> bench/data): every file must parse to the same
//! value as serde_json, at every byte alignment of the input.  Skipped when the corpus is absent.
use cap_harness::{oracle, PaddedInput, Parser};

#[test]
fn corpus_matches_serde() {
    let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../bench/data");
    let Ok(rd) = std::fs::read_dir(&dir) else {
        eprintln!("corpus not found at {}; run tools/fetch_corpus.sh", dir.display());
        return;
    };
    let mut files: Vec<_> = rd.map(|e| e.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "json")).collect();
    files.sort();
    for path in files {
        let bytes = std::fs::read(&path).unwrap();
        let want = oracle(&bytes).unwrap();
        let mut p = Parser::new();
        for shift in [0usize, 1, 3, 7] {
            let shifted = [&b"       "[..shift], &bytes[..]].concat();
            let input = PaddedInput::new(&shifted);
            let v = p.parse(&input).unwrap_or_else(|e| panic!("{}: {e:?}", path.display())).to_value().unwrap();
            assert!(v == want, "{} (shift {shift})", path.display());
        }
    }
}
