use cap_harness::{PaddedInput, Parser};
fn main() {
    for path in std::env::args().skip(1) {
        let data = std::fs::read(&path).unwrap();
        let p = PaddedInput::new(&data);
        let mut ps = Parser::new();
        let r = ps.parse_par_padded(&p, 0);
        println!("{path}: ok={} route={:?}", r.is_ok(), ps.last_route);
    }
}
