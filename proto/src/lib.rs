//! Prototype of the Rattle JSON parser: the same algorithms, in plain Rust, used as an oracle.
pub mod number;
pub mod pow5;
pub mod schema;
pub mod stage1;

use number::Num;

// Tape: one u64 per entry, tag in the top byte, payload in the low 56 bits.
pub const T_OBJ: u64 = b'{' as u64;
pub const T_OBJ_END: u64 = b'}' as u64;
pub const T_ARR: u64 = b'[' as u64;
pub const T_ARR_END: u64 = b']' as u64;
pub const T_STR: u64 = b'"' as u64; // payload: input offset; next word: length
pub const T_ESC: u64 = b's' as u64; // payload: string-buffer offset; next word: length
pub const T_I64: u64 = b'l' as u64; // next word: value
pub const T_U64: u64 = b'u' as u64;
pub const T_F64: u64 = b'd' as u64; // next word: bits
pub const T_TRUE: u64 = b't' as u64;
pub const T_FALSE: u64 = b'f' as u64;
pub const T_NULL: u64 = b'n' as u64;
pub const PAYLOAD: u64 = (1 << 56) - 1;
pub const MAX_DEPTH: usize = 1024;

#[derive(Default)]
pub struct Parser {
    pub idx: Vec<u32>,
    pub escapes: Vec<u64>,
    pub tape: Vec<u64>,
    pub strings: Vec<u8>,
    stack: Vec<u32>,
    scratch: Vec<u8>,
}

#[inline(always)]
fn ends_atom(c: u8) -> bool {
    matches!(c, b' ' | b'\t' | b'\n' | b'\r' | b',' | b':' | b'[' | b']' | b'{' | b'}')
}

#[inline(always)]
fn hex(c: u8) -> Option<u32> {
    match c {
        b'0'..=b'9' => Some((c - b'0') as u32),
        b'a'..=b'f' => Some((c - b'a' + 10) as u32),
        b'A'..=b'F' => Some((c - b'A' + 10) as u32),
        _ => None,
    }
}

fn hex4(s: &[u8], p: usize, end: usize) -> Option<u32> {
    if p + 4 > end {
        return None;
    }
    Some((hex(s[p])? << 12) | (hex(s[p + 1])? << 8) | (hex(s[p + 2])? << 4) | hex(s[p + 3])?)
}

fn push_utf8(out: &mut Vec<u8>, cp: u32) {
    if cp < 0x80 {
        out.push(cp as u8);
    } else if cp < 0x800 {
        out.push(0xC0 | (cp >> 6) as u8);
        out.push(0x80 | (cp & 0x3F) as u8);
    } else if cp < 0x10000 {
        out.push(0xE0 | (cp >> 12) as u8);
        out.push(0x80 | ((cp >> 6) & 0x3F) as u8);
        out.push(0x80 | (cp & 0x3F) as u8);
    } else {
        out.push(0xF0 | (cp >> 18) as u8);
        out.push(0x80 | ((cp >> 12) & 0x3F) as u8);
        out.push(0x80 | ((cp >> 6) & 0x3F) as u8);
        out.push(0x80 | (cp & 0x3F) as u8);
    }
}

/// Unescapes s[from..to] (which contains a backslash) onto `out`.
pub fn unescape_into(s: &[u8], from: usize, to: usize, out: &mut Vec<u8>) -> Option<()> {
    let mut i = from;
    while i < to {
        let c = s[i];
        if c != b'\\' {
            out.push(c);
            i += 1;
            continue;
        }
        if i + 1 >= to {
            return None;
        }
        let e = s[i + 1];
        i += 2;
        let r = match e {
            b'"' => b'"',
            b'\\' => b'\\',
            b'/' => b'/',
            b'b' => 8,
            b'f' => 12,
            b'n' => b'\n',
            b'r' => b'\r',
            b't' => b'\t',
            b'u' => {
                let mut cp = hex4(s, i, to)?;
                i += 4;
                if (0xD800..0xDC00).contains(&cp) {
                    if i + 6 > to || s[i] != b'\\' || s[i + 1] != b'u' {
                        return None;
                    }
                    let lo = hex4(s, i + 2, to)?;
                    if !(0xDC00..0xE000).contains(&lo) {
                        return None;
                    }
                    i += 6;
                    cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                } else if (0xDC00..0xE000).contains(&cp) {
                    return None;
                }
                push_utf8(out, cp);
                continue;
            }
            _ => return None,
        };
        out.push(r);
    }
    Some(())
}

const VALUE: u8 = 0;
const KEY: u8 = 1;
const AFTER: u8 = 2;

impl Parser {
    pub fn parse(&mut self, s: &[u8]) -> Option<()> {
        let len = s.len();
        let n = stage1::index(s, &mut self.idx, &mut self.escapes)?;
        self.tape.clear();
        self.strings.clear();
        self.stack.clear();
        let idx = &self.idx;
        let escapes = &self.escapes;
        let tape = &mut self.tape;
        let stack = &mut self.stack;
        let mut i = 0usize;
        let mut state = VALUE;
        loop {
            if state == AFTER {
                if stack.is_empty() {
                    return if i == n { Some(()) } else { None };
                }
                if i >= n {
                    return None;
                }
                let top = *stack.last().unwrap() as usize;
                let is_obj = (tape[top] >> 56) == T_OBJ;
                let c = s[idx[i] as usize];
                i += 1;
                if c == b',' {
                    state = if is_obj { KEY } else { VALUE };
                } else if (is_obj && c == b'}') || (!is_obj && c == b']') {
                    stack.pop();
                    let here = tape.len() as u64;
                    tape.push(((c as u64) << 56) | top as u64);
                    tape[top] |= here + 1;
                } else {
                    return None;
                }
                continue;
            }
            if i >= n {
                return None;
            }
            let p = idx[i] as usize;
            let c = s[p];
            if state == KEY && c != b'"' {
                return None;
            }
            match c {
                b'"' => {
                    if i + 1 >= n {
                        return None;
                    }
                    let q = idx[i + 1] as usize;
                    i += 2;
                    if (escapes[q >> 6] >> (q & 63)) & 1 == 0 {
                        tape.push((T_STR << 56) | (p as u64 + 1));
                        tape.push((q - p - 1) as u64);
                    } else {
                        let off = self.strings.len();
                        unescape_into(s, p + 1, q, &mut self.strings)?;
                        tape.push((T_ESC << 56) | off as u64);
                        tape.push((self.strings.len() - off) as u64);
                    }
                    if state == KEY {
                        if i >= n || s[idx[i] as usize] != b':' {
                            return None;
                        }
                        i += 1;
                        state = VALUE;
                        continue;
                    }
                }
                b'{' | b'[' => {
                    if stack.len() >= MAX_DEPTH {
                        return None;
                    }
                    i += 1;
                    let here = tape.len();
                    tape.push((c as u64) << 56);
                    stack.push(here as u32);
                    if i < n && s[idx[i] as usize] == c + 2 {
                        // empty container: '{' + 2 == '}', '[' + 2 == ']'
                        stack.pop();
                        i += 1;
                        let end = tape.len() as u64;
                        tape.push((((c + 2) as u64) << 56) | here as u64);
                        tape[here] |= end + 1;
                    } else {
                        state = if c == b'{' { KEY } else { VALUE };
                        continue;
                    }
                }
                b't' | b'f' | b'n' => {
                    let (word, tag): (&[u8], u64) = match c {
                        b't' => (b"true", T_TRUE),
                        b'f' => (b"false", T_FALSE),
                        _ => (b"null", T_NULL),
                    };
                    let e = p + word.len();
                    if e > len || &s[p..e] != word || (e < len && !ends_atom(s[e])) {
                        return None;
                    }
                    tape.push(tag << 56);
                    i += 1;
                }
                b'-' | b'0'..=b'9' => {
                    let (v, e) = number::parse(s, len, p, &mut self.scratch)?;
                    if e < len && !ends_atom(s[e]) {
                        return None;
                    }
                    match v {
                        Num::I64(x) => {
                            tape.push(T_I64 << 56);
                            tape.push(x as u64);
                        }
                        Num::U64(x) => {
                            tape.push(T_U64 << 56);
                            tape.push(x);
                        }
                        Num::F64(b) => {
                            tape.push(T_F64 << 56);
                            tape.push(b);
                        }
                    }
                    i += 1;
                }
                _ => return None,
            }
            state = AFTER;
        }
    }

    /// Canonical dump (see tests/canonical.py): strings as hex of their UTF-8 bytes, floats as bits.
    pub fn dump(&self, s: &[u8], out: &mut Vec<u8>) {
        let t = &self.tape;
        let mut i = 0;
        let mut first = true;
        let mut ctx: Vec<(bool, usize)> = Vec::new(); // (is_obj, element count)
        while i < t.len() {
            let tag = t[i] >> 56;
            let closing = tag == T_OBJ_END || tag == T_ARR_END;
            if !closing {
                if let Some(top) = ctx.last_mut() {
                    if top.1 > 0 {
                        out.push(if top.0 && top.1 % 2 == 1 { b':' } else { b',' });
                    }
                    top.1 += 1;
                }
            }
            let _ = first;
            first = false;
            match tag {
                T_OBJ | T_ARR => {
                    out.push(tag as u8);
                    ctx.push((tag == T_OBJ, 0));
                    i += 1;
                }
                T_OBJ_END | T_ARR_END => {
                    out.push(tag as u8);
                    ctx.pop();
                    i += 1;
                }
                T_STR | T_ESC => {
                    let off = (t[i] & PAYLOAD) as usize;
                    let l = t[i + 1] as usize;
                    let bytes = if tag == T_STR { &s[off..off + l] } else { &self.strings[off..off + l] };
                    out.push(b'"');
                    for b in bytes {
                        out.extend_from_slice(format!("{:02x}", b).as_bytes());
                    }
                    out.push(b'"');
                    i += 2;
                }
                T_I64 => {
                    out.extend_from_slice(format!("i{}", t[i + 1] as i64).as_bytes());
                    i += 2;
                }
                T_U64 => {
                    out.extend_from_slice(format!("i{}", t[i + 1]).as_bytes());
                    i += 2;
                }
                T_F64 => {
                    out.extend_from_slice(format!("d{:016x}", t[i + 1]).as_bytes());
                    i += 2;
                }
                _ => {
                    out.push(tag as u8);
                    i += 1;
                }
            }
        }
        out.push(b'\n');
    }
}
