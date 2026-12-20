use jsonproto::Parser;
use std::io::Write;
use std::time::Instant;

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
            let mut best = f64::MAX;
            for _ in 0..iters {
                let t = Instant::now();
                for &(a, b) in &lines { p.parse(&input[a..b]).expect("parse"); }
                best = best.min(t.elapsed().as_secs_f64());
            }
            println!("{} {:.3} GB/s", args[2], input.len() as f64 / best / 1e9);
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
