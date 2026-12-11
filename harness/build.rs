//! Compiles `../src/cap.rls` (and the stdlib `json_tape` baseline) with the Rul toolchain
//! into C-ABI shared libraries and links them; optionally compiles simdjson (C++).
use std::path::{Path, PathBuf};
use std::process::Command;

fn rul_bin() -> PathBuf {
    if let Some(p) = std::env::var_os("RUL") {
        return PathBuf::from(p);
    }
    if let Some(path) = std::env::var_os("PATH") {
        for dir in std::env::split_paths(&path) {
            let cand = dir.join("rul");
            if cand.is_file() {
                return cand;
            }
        }
    }
    let home = std::env::var_os("HOME").expect("HOME");
    PathBuf::from(home).join(".local/bin/rul")
}

fn run(cmd: &mut Command) {
    let out = cmd.output().unwrap_or_else(|e| panic!("failed to run {cmd:?}: {e} (install Rul: https://rul-lang.org)"));
    if !out.status.success() {
        panic!(
            "{cmd:?} failed:\n{}\n{}",
            String::from_utf8_lossy(&out.stdout),
            String::from_utf8_lossy(&out.stderr)
        );
    }
}

fn build_shared(rul: &Path, out: &Path, name: &str, modules: &[PathBuf]) {
    let rl = out.join(format!("{name}.rl"));
    let so = out.join(format!("lib{name}.so"));
    let hdr = out.join(format!("{name}.h"));
    let mut link = Command::new(rul);
    link.arg("link").arg("--shared");
    for m in modules {
        link.arg(m);
    }
    link.arg("-o").arg(&rl);
    run(&mut link);
    run(Command::new(rul).arg("build").arg("--shared").arg("--header").arg(&hdr).arg("-o").arg(&so).arg(&rl));
}

fn main() {
    let manifest = PathBuf::from(std::env::var("CARGO_MANIFEST_DIR").unwrap());
    let root = manifest.parent().unwrap().to_path_buf();
    let out = PathBuf::from(std::env::var("OUT_DIR").unwrap());
    let rul = rul_bin();

    let json_rls = root.join("src/cap.rls");
    let par_rls = root.join("src/cap_par.rls");
    let tape_rls = root.join("bench/baseline/json_tape.rls");
    let tape_cabi = root.join("bench/baseline/json_tape_cabi.rls");
    for p in [&json_rls, &par_rls, &tape_rls, &tape_cabi] {
        println!("cargo:rerun-if-changed={}", p.display());
    }
    println!("cargo:rerun-if-env-changed=RUL");
    println!("cargo:rerun-if-env-changed=SIMDJSON_DIR");

    build_shared(&rul, &out, "cap", &[json_rls]);
    build_shared(&rul, &out, "cap_par", &[par_rls]);
    build_shared(&rul, &out, "ruljsontape", &[tape_rls, tape_cabi]);

    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-lib=dylib=cap");
    println!("cargo:rustc-link-lib=dylib=cap_par");
    println!("cargo:rustc-link-lib=dylib=ruljsontape");
    println!("cargo:rustc-link-arg=-Wl,-rpath,{}", out.display());

    if std::env::var_os("CARGO_FEATURE_SIMDJSON").is_some() {
        let dir = PathBuf::from(
            std::env::var_os("SIMDJSON_DIR").expect("feature `simdjson` needs SIMDJSON_DIR=<simdjson checkout>"),
        );
        let single = dir.join("singleheader");
        cc::Build::new()
            .cpp(true)
            .std("c++17")
            .opt_level(3)
            .flag("-march=native")
            .include(&single)
            .file(single.join("simdjson.cpp"))
            .file(manifest.join("cpp/simdjson_shim.cpp"))
            .compile("simdjson_shim");
        println!("cargo:rerun-if-changed=cpp/simdjson_shim.cpp");
    }
}
