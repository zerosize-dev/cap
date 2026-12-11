//! Throughput benchmark: cap (src/cap.rls) vs the Rul stdlib json_tape, simdjson (C++),
//! simd-json and sonic-rs (Rust), and serde_json.  Prints a GB/s table (median of batches).
//!
//!   SIMDJSON_DIR=<simdjson checkout> cargo bench --features simdjson -- [corpus_dir] [secs]
use cap_harness::{JsonTape, PaddedInput, Parser, JSON_TAPE_MAX_SRC};
use std::hint::black_box;
use std::time::{Duration, Instant};

#[cfg(feature = "simdjson")]
mod sj {
    unsafe extern "C" {
        pub fn sj_new(cap: usize) -> *mut std::ffi::c_void;
        pub fn sj_parse(p: *mut std::ffi::c_void, buf: *const u8, len: usize) -> i32;
        pub fn sj_impl() -> *const std::ffi::c_char;
    }
}

const FILES: &[&str] = &[
    "twitter.json", "citm_catalog.json", "canada.json", "github_events.json", "apache_builds.json",
    "instruments.json", "numbers.json", "random.json", "mesh.json", "mesh.pretty.json",
    "update-center.json", "twitterescaped.json", "gsoc-2018.json", "marine_ik.json",
    "tree-pretty.json",
];

/// Median GB/s over batches of `f` calls, running for ~`budget`.
fn measure(bytes: usize, budget: Duration, mut f: impl FnMut() -> bool) -> Option<f64> {
    if !f() {
        return None; // parser rejected / cannot handle the input
    }
    let t = Instant::now();
    let mut iters = 0u64;
    while t.elapsed() < budget / 10 {
        f();
        iters += 1;
    }
    let per_batch = (iters / 4).max(1);
    let mut rates = Vec::new();
    let t0 = Instant::now();
    while t0.elapsed() < budget || rates.len() < 5 {
        let s = Instant::now();
        for _ in 0..per_batch {
            black_box(f());
        }
        let dt = s.elapsed().as_secs_f64();
        rates.push(bytes as f64 * per_batch as f64 / dt / 1e9);
    }
    rates.sort_by(|a, b| a.partial_cmp(b).unwrap());
    Some(rates[rates.len() / 2])
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).filter(|a| !a.starts_with("--")).collect();
    let dir = args.first().cloned().unwrap_or_else(|| "../bench/data".into());
    let secs: f64 = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(1.0);
    let budget = Duration::from_secs_f64(secs);

    #[cfg(feature = "simdjson")]
    let sjp = unsafe { sj::sj_new(64 << 20) };
    #[cfg(feature = "simdjson")]
    let sj_name = unsafe { std::ffi::CStr::from_ptr(sj::sj_impl()) }.to_string_lossy().into_owned();
    #[cfg(not(feature = "simdjson"))]
    let sj_name = "n/a".to_string();

    println!("corpus: {dir}  (median GB/s, {secs}s per cell; simdjson kernel: {sj_name})\n");
    println!("| file | size | cap | cap_par (multicore) | json_tape (Rul stdlib) | simdjson (C++) | simd-json (Rust) | sonic-rs (Rust) | serde_json | cap / json_tape | cap / simdjson | cap_par / simdjson |");
    println!("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|");
    let fmt = |x: Option<f64>| x.map_or("—".to_string(), |v| format!("{v:.3}"));
    for name in FILES {
        let path = format!("{dir}/{name}");
        let Ok(data) = std::fs::read(&path) else { continue };
        let n = data.len();

        // cap: input pre-padded once (like simdjson's padded_string); tape/stack reused.
        let padded = PaddedInput::new(&data);
        let mut parser = Parser::new();
        parser.reserve(n);
        // untimed correctness gate: the tape must decode to exactly serde_json's value
        let check = match parser.parse(&padded) {
            Ok(tape) => match (tape.to_value(), cap_harness::oracle(&data)) {
                (Ok(a), Ok(b)) if a == b => "✓",
                (Err(e), _) => { eprintln!("{name}: tape invalid: {e}"); "✗" }
                _ => { eprintln!("{name}: value mismatch vs serde_json"); "✗" }
            },
            Err(e) => { eprintln!("{name}: cap rejected: {e:?}"); "✗" }
        };
        let cap = measure(n, budget, || parser.parse_padded(&padded).is_ok());
        // cap_par: multicore export; default chunk policy (falls back to sequential on small docs).
        let mut pp = Parser::new();
        let par = measure(n, budget, || pp.parse_par_padded(&padded, 0).is_ok());

        let jt = if n <= JSON_TAPE_MAX_SRC {
            let mut jt = JsonTape::new(&data);
            measure(n, budget, || jt.parse() > 0)
        } else {
            None
        };

        #[cfg(feature = "simdjson")]
        let sjr = {
            let mut buf = data.clone();
            buf.resize(n + 64, 0);
            measure(n, budget, || unsafe { sj::sj_parse(sjp, buf.as_ptr(), n) } == 0)
        };
        #[cfg(not(feature = "simdjson"))]
        let sjr: Option<f64> = None;

        // simd-json parses in place: the per-iteration input copy is included (as its own benches do).
        let mut buffers = simd_json::Buffers::new(n);
        let mut scratch = data.clone();
        let simd = measure(n, budget, || {
            scratch.copy_from_slice(&data);
            simd_json::Deserializer::from_slice_with_buffers(&mut scratch, &mut buffers).is_ok()
        });
        let sonic = measure(n, budget, || sonic_rs::from_slice::<sonic_rs::Value>(&data).is_ok());
        let serde = measure(n, budget, || serde_json::from_slice::<serde_json::Value>(&data).is_ok());

        let ratio = |a: Option<f64>, b: Option<f64>| match (a, b) {
            (Some(a), Some(b)) => format!("{:.2}×", a / b),
            _ => "—".into(),
        };
        println!(
            "| {name} | {:.0} KB | {} {check} | {} | {} | {} | {} | {} | {} | {} | {} | {} |",
            n as f64 / 1024.0, fmt(cap), fmt(par), fmt(jt), fmt(sjr), fmt(simd), fmt(sonic), fmt(serde),
            ratio(cap, jt), ratio(cap, sjr), ratio(par, sjr)
        );
    }
}
