//! `cap_parse_par` (src/cap_par.rls, multicore) must be indistinguishable from `cap_parse`:
//! same result code and the same tape words for every input, whether the parallel path runs or
//! the safety fallback takes over.  Forced chunk sizes put chunk boundaries inside strings,
//! escapes, numbers, literals and UTF-8 sequences.
use cap_harness::{Error, PaddedInput, Parser};

fn seq(p: &mut Parser, input: &PaddedInput) -> Result<Vec<u64>, Error> {
    p.parse_padded(input).map(|n| p.tape_words()[..n].to_vec())
}

/// Compare one input under one chunk policy; returns whether the parallel path ran.
fn check(s: &mut Parser, p: &mut Parser, bytes: &[u8], chunk: u32, what: &str) -> bool {
    let input = PaddedInput::new(bytes);
    let want = seq(s, &input);
    match (p.parse_par_padded(&input, chunk), want) {
        (Ok((n, par)), Ok(w)) => {
            assert!(p.tape_words()[..n] == w[..], "{what} chunk={chunk}: tape differs (parallel={par})");
            par
        }
        (Err(a), Err(b)) => {
            assert_eq!(format!("{a:?}"), format!("{b:?}"), "{what} chunk={chunk}: error differs");
            false
        }
        (a, b) => panic!("{what} chunk={chunk}: par {a:?} vs seq {:?}", b.map(|w| w.len())),
    }
}

fn json_files(dir: &std::path::Path) -> Vec<std::path::PathBuf> {
    let Ok(rd) = std::fs::read_dir(dir) else { return Vec::new() };
    let mut v: Vec<_> = rd.map(|e| e.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "json")).collect();
    v.sort();
    v
}

#[test]
fn corpus_default_policy() {
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR"));
    let (mut s, mut p) = (Parser::new(), Parser::new());
    let mut parallel = 0;
    for path in json_files(&root.join("../bench/data")) {
        let bytes = std::fs::read(&path).unwrap();
        for _ in 0..3 {
            parallel += check(&mut s, &mut p, &bytes, 0, &path.display().to_string()) as usize;
        }
    }
    let canada = root.join("../bench/data/canada.json");
    if canada.exists() {
        assert!(parallel > 0, "the parallel path never ran on the corpus");
        let input = PaddedInput::new(&std::fs::read(canada).unwrap());
        assert!(p.parse_par_padded(&input, 0).unwrap().1, "canada.json should take the parallel path");
    }
}

#[test]
fn forced_chunks_everywhere() {
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR"));
    let (mut s, mut p) = (Parser::new(), Parser::new());
    let mut runs = 0;
    let mut parallel = 0;
    for path in json_files(&root.join("testdata/jsontestsuite")) {
        let bytes = std::fs::read(&path).unwrap();
        let name = path.display().to_string();
        let top = (bytes.len() as u32).min(64);
        for chunk in 1..=top {
            parallel += check(&mut s, &mut p, &bytes, chunk, &name) as usize;
            runs += 1;
        }
    }
    // medium documents mixing every token kind, chunked at many sizes
    let mut doc = String::from("[");
    for i in 0..400 {
        doc.push_str(&format!(
            r#"{{"id":{i},"x":-{i}.{i:07}e-3,"s":"a\"b\\cé😀 {i}","t":[true,false,null,{{}},[]],"k":"日本語"}},"#
        ));
    }
    doc.push_str("1.5]");
    for chunk in (7..4000).step_by(37) {
        parallel += check(&mut s, &mut p, doc.as_bytes(), chunk, "mixed") as usize;
        runs += 1;
    }
    eprintln!("{runs} forced-chunk runs, {parallel} took the parallel path");
    assert!(parallel > 0, "forced chunks never exercised the parallel path");
}

#[test]
fn repeated_runs_are_stable() {
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR"));
    let (mut s, mut p) = (Parser::new(), Parser::new());
    for name in ["canada.json", "marine_ik.json", "mesh.json", "citm_catalog.json"] {
        let path = root.join("../bench/data").join(name);
        let Ok(bytes) = std::fs::read(&path) else { continue };
        for _ in 0..50 {
            check(&mut s, &mut p, &bytes, 0, name);
        }
    }
}
