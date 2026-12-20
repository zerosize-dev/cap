//! Baseline: simd-json DOM (borrowed Value) and Tape throughput.
//! Usage: simdjson-baseline <dom|tape> <file> [--ndjson] [--iters N]
//! Input is copied into a padded buffer before each timed parse (simd-json parses in place);
//! the copy is outside the timed region. Prints median GB/s and TSC cycles per byte.
use simd_json::{Buffers, INPUT_PADDING, Tape, fill_tape_padded};
use std::time::Instant;

fn rdtsc() -> u64 { unsafe { core::arch::x86_64::_rdtsc() } }

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mode = args[1].clone();
    let path = &args[2];
    let ndjson = args.iter().any(|a| a == "--ndjson");
    let iters: usize = args.iter().position(|a| a == "--iters").map(|i| args[i + 1].parse().unwrap()).unwrap_or(0);
    let input = std::fs::read(path).unwrap();
    let len = input.len();
    let iters = if iters > 0 { iters } else { (2_000_000_000 / len).clamp(5, 2000) };
    // Line spans for NDJSON.
    let mut lines = Vec::new();
    if ndjson {
        let mut s = 0;
        for (i, &b) in input.iter().enumerate() { if b == b'\n' { if i > s { lines.push((s, i)); } s = i + 1; } }
        if s < len { lines.push((s, len)); }
    } else { lines.push((0, len)); }
    let maxline = lines.iter().map(|(a, b)| b - a).max().unwrap();
    let mut work = vec![0u8; len + INPUT_PADDING];
    let mut buffers = Buffers::new(maxline);
    let mut spare: Tape<'static> = Tape::null();
    let mut times = Vec::with_capacity(iters);
    let mut tscs = Vec::with_capacity(iters);
    let mut checksum = 0usize;
    for _ in 0..iters + 2 {
        work[..len].copy_from_slice(&input);
        let t0 = Instant::now(); let c0 = rdtsc();
        for &(a, b) in &lines {
            let n = b - a;
            // In NDJSON mode each line is parsed from its own padded buffer, as an NDJSON reader would.
            // NDJSON lines are parsed in place: per fill_tape_padded's contract the bytes after a document
            // (the following lines, then the final padding) may serve as its padding, and stay unchanged.
            let buf: &mut [u8] = &mut work[a..];
            match mode.as_str() {
                "tape" => {
                    let mut t = spare.reset();
                    fill_tape_padded(buf, n, &mut buffers, &mut t).expect("parse");
                    checksum += t.0.len();
                    spare = t.reset();
                }
                "dom" => {
                    let v = simd_json::to_borrowed_value_with_buffers(&mut buf[..n], &mut buffers).expect("parse");
                    checksum += std::hint::black_box(&v) as *const _ as usize & 1;
                }
                _ => panic!("mode"),
            }
        }
        let c1 = rdtsc(); let dt = t0.elapsed();
        times.push(dt.as_secs_f64()); tscs.push(c1 - c0);
    }
    times.drain(..2); tscs.drain(..2);
    times.sort_by(|a, b| a.partial_cmp(b).unwrap()); tscs.sort();
    let med = times[times.len() / 2];
    println!("{{\"parser\":\"simd-json-{mode}\",\"file\":\"{path}\",\"bytes\":{len},\"iters\":{iters},\"median_s\":{med:.6},\"gbps\":{:.3},\"tsc_cycles_per_byte\":{:.3},\"checksum\":{checksum}}}",
        len as f64 / med / 1e9, tscs[tscs.len() / 2] as f64 / len as f64);
}
