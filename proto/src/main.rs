use jsonproto::Parser;
use std::io::Write;
use std::time::Instant;

const LOG_KEYS: [&str; 10] = ["id", "ts", "level", "service", "host", "latency_ms", "status", "user", "path", "msg"];

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let input = std::fs::read(&args[2]).unwrap();
    let mut p = Parser::default();
    match args[1].as_str() {
        "check" => {
            let ok = p.parse(&input).is_some();
            if ok && args.iter().any(|a| a == "--dump") {
                let mut out = Vec::new();
                p.dump(&input, &mut out);
                std::io::stdout().write_all(&out).unwrap();
            }
            std::process::exit(if ok { 0 } else { 1 });
        }
        "bench" => {
            let ndjson = args.iter().any(|a| a == "--ndjson");
            let iters: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(20);
            let mut lines = vec![];
            if ndjson {
                let mut s = 0;
                for i in 0..input.len() { if input[i] == b'\n' { lines.push((s, i)); s = i + 1; } }
            } else { lines.push((0, input.len())); }
            let use_schema = args.iter().any(|a| a == "--schema");
            let sch = jsonproto::schema::Schema::new(&LOG_KEYS);
            let mut padded = input.clone();
            padded.extend_from_slice(&[b' '; 64]);
            let mut fast = 0usize;
            let mut times = Vec::new();
            for _ in 0..iters + 2 {
                let t = Instant::now();
                for &(a, b) in &lines {
                    if use_schema && p.parse_schema(&sch, &padded[a..], b - a).is_some() {
                        fast += 1;
                        continue;
                    }
                    p.parse(&input[a..b]).expect("parse");
                }
                times.push(t.elapsed().as_secs_f64());
            }
            times.drain(..2);
            times.sort_by(|a, b| a.partial_cmp(b).unwrap());
            let med = times[times.len() / 2];
            println!("{{\"parser\":\"rust-prototype\",\"file\":\"{}\",\"bytes\":{},\"iters\":{},\"median_s\":{:.6},\"gbps\":{:.3}}}",
                args[2], input.len(), iters, med, input.len() as f64 / med / 1e9);
        }
        "schema-check" => {
            // Every line: if the fast path accepts, its tape must equal the general parser's.
            let sch = jsonproto::schema::Schema::new(&LOG_KEYS);
            let mut padded = input.clone();
            padded.extend_from_slice(&[b' '; 64]);
            let mut q = Parser::default();
            let (mut fast, mut total, mut s) = (0, 0, 0);
            for i in 0..=input.len() {
                if i == input.len() || input[i] == b'\n' {
                    if i > s {
                        total += 1;
                        let general = q.parse(&input[s..i]).is_some();
                        if p.parse_schema(&sch, &padded[s..], i - s).is_some() {
                            fast += 1;
                            assert!(general, "fast path accepted invalid line {}", total);
                            assert!(p.tape == q.tape && p.strings == q.strings, "tape differs on line {}", total);
                        }
                    }
                    s = i + 1;
                }
            }
            println!("{} lines, {} by the fast path, all identical to the general parser", total, fast);
        }
        "stage1" => {
            let mut idx = Vec::new(); let mut esc = Vec::new();
            let mut best = f64::MAX;
            let mut n = 0;
            for _ in 0..200 {
                let t = Instant::now();
                n = jsonproto::stage1::index(&input, &mut idx, &mut esc).expect("stage1");
                best = best.min(t.elapsed().as_secs_f64());
            }
            println!("{} stage1 {:.3} GB/s ({} structurals)", args[2], input.len() as f64 / best / 1e9, n);
        }
        _ => panic!(),
    }
}
