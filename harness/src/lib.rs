//! Safe Rust wrapper around cap (`src/cap.rls`) compiled to a C-ABI shared
//! library by the Rul toolchain, plus a decoder/validator for its 128-bit tape and a wrapper for
//! the stdlib `json_tape` baseline.  Used by the tests and benchmarks in this crate.

use std::ffi::c_void;

pub mod ffi {
    use std::ffi::c_void;

    #[repr(C)]
    pub struct RulSlice {
        pub ptr: *const c_void,
        pub byte_len: usize,
    }

    #[repr(C)]
    pub struct RulSliceMut {
        pub ptr: *mut c_void,
        pub byte_len: usize,
    }

    #[repr(C)]
    #[derive(Clone, Copy, Debug)]
    pub struct RulAbiResult {
        pub status: i32,
        pub reserved: u32,
        pub bits: u64,
    }

    unsafe extern "C" {
        /// cap.rls `cap::parse`: (A0 src, A2 depth stack, A3 tape, len)
        pub fn cap_parse(
            src: *const RulSlice,
            stack: *mut RulSliceMut,
            tape: *mut RulSliceMut,
            len: i64,
        ) -> RulAbiResult;
        /// cap.rls `cap::unescape`: decode KEY/STRING record `rec` into `out`; returns bytes written,
        /// -1 (not a string record) or -2 (`out` shorter than the raw span).
        pub fn cap_unescape(src: *const RulSlice, tape: *const RulSlice, out: *mut RulSliceMut, rec: i64) -> RulAbiResult;
        /// cap.rls `cap::find_key`: value record index of the first member of object record `obj`
        /// whose decoded key equals `key[..klen]`; -1 missing, -2 not an object, -3 bad klen.
        pub fn cap_find_key(
            src: *const RulSlice,
            tape: *const RulSlice,
            key: *const RulSlice,
            obj: i64,
            klen: i64,
        ) -> RulAbiResult;
        /// src/cap_par.rls `cap::parse_par`: multicore parse of one document (cap TASK|DIVERGE|FFI).
        /// Same buffers as `cap_parse`, plus the raw addresses of `src` and `tape` (workers copy
        /// through libc memcpy).  `len_knob = len | forced_chunk_bytes << 32` (0 = default policy).
        /// The tape must hold `2 * len + 1536` words for the parallel path (else it runs
        /// sequentially).  Tapes and results are bit-identical to `cap_parse`.
        pub fn cap_parse_par(
            src: *const RulSlice,
            stack: *mut RulSliceMut,
            tape: *mut RulSliceMut,
            len_knob: i64,
            src_addr: i64,
            tape_addr: i64,
        ) -> RulAbiResult;
        /// Baseline: the Rul v1.2 stdlib `json_tape.rls` (json::parse) behind a thin C export.
        pub fn jt_parse(
            src: *mut RulSliceMut,
            tape: *mut RulSliceMut,
            stack: *mut RulSliceMut,
            len: i64,
        ) -> RulAbiResult;
    }
}

pub const TAG_OBJ_START: u8 = 1;
pub const TAG_OBJ_END: u8 = 2;
pub const TAG_ARR_START: u8 = 3;
pub const TAG_ARR_END: u8 = 4;
pub const TAG_KEY: u8 = 5;
pub const TAG_STRING: u8 = 6;
pub const TAG_NUMBER: u8 = 7;
pub const TAG_BOOL: u8 = 8;
pub const TAG_NULL: u8 = 9;

pub const AUX_I64: u8 = 0;
pub const AUX_U64: u8 = 1;
pub const AUX_F64: u8 = 2;
pub const AUX_INEXACT: u8 = 8;

pub const STACK_WORDS: usize = 2048;
pub const MAX_DEPTH: usize = 1024;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ErrorCode {
    Syntax = 1,
    Utf8 = 2,
    MaxDepth = 3,
    Unclosed = 4,
    Number = 5,
    String = 6,
    Empty = 7,
    Padding = 8,
    Capacity = 9,
}

impl ErrorCode {
    pub fn from_u8(c: u8) -> Option<Self> {
        Some(match c {
            1 => Self::Syntax,
            2 => Self::Utf8,
            3 => Self::MaxDepth,
            4 => Self::Unclosed,
            5 => Self::Number,
            6 => Self::String,
            7 => Self::Empty,
            8 => Self::Padding,
            9 => Self::Capacity,
            _ => return None,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Error {
    /// The parser rejected the input: error code and byte offset.
    Json { code: ErrorCode, pos: usize },
    /// The Rul runtime trapped (fail-closed landing pad): 70..76, or a C-ABI slice error < 0.
    Abi(i32),
    /// Unknown error encoding (would be a bug).
    Bad(i64),
}

/// A padded input buffer in the layout A0 expects: little-endian bytes in u64 words with at
/// least one whole zero word after the data (>= 8 zero bytes).
pub struct PaddedInput {
    words: Vec<u64>,
    len: usize,
}

impl PaddedInput {
    pub fn new(bytes: &[u8]) -> Self {
        let mut words = vec![0u64; (bytes.len() >> 3) + 2];
        // SAFETY: u64 storage is at least bytes.len() bytes long and u8 has no alignment needs.
        let dst = unsafe { std::slice::from_raw_parts_mut(words.as_mut_ptr().cast::<u8>(), words.len() * 8) };
        dst[..bytes.len()].copy_from_slice(bytes);
        Self { words, len: bytes.len() }
    }
    pub fn len(&self) -> usize {
        self.len
    }
    pub fn is_empty(&self) -> bool {
        self.len == 0
    }
    pub fn bytes(&self) -> &[u8] {
        // SAFETY: see `new`.
        unsafe { std::slice::from_raw_parts(self.words.as_ptr().cast::<u8>(), self.len) }
    }
    pub fn words(&self) -> &[u64] {
        &self.words
    }
    fn slice(&self) -> ffi::RulSlice {
        ffi::RulSlice { ptr: self.words.as_ptr().cast::<c_void>(), byte_len: self.words.len() * 8 }
    }
}

/// Reusable parser state: the A2 depth stack and the A3 tape (no allocation per parse once warm).
pub struct Parser {
    stack: Vec<u64>,
    /// (route, reason) of the last `parse_par_padded`: route 0 = sequential, 1 = parallel, 2 = parallel attempt abandoned.
    pub last_route: (u64, i64),
    tape: Vec<u64>,
}

impl Default for Parser {
    fn default() -> Self {
        Self::new()
    }
}

fn decode_err(v: i64) -> Error {
    let e = v.wrapping_neg();
    match ErrorCode::from_u8((e & 0xFF) as u8) {
        Some(code) => Error::Json { code, pos: (e >> 8) as usize },
        None => Error::Bad(v),
    }
}

impl Parser {
    pub fn new() -> Self {
        Self { stack: vec![0; STACK_WORDS], tape: Vec::new(), last_route: (0, 0) }
    }

    /// Make sure the tape can hold the worst case for `len` input bytes (2 words per byte).
    pub fn reserve(&mut self, len: usize) {
        let need = (2 * len).max(2);
        if self.tape.len() < need {
            self.tape.resize(need, 0);
        }
    }

    /// Parse a pre-padded input.  Returns the number of tape words.
    pub fn parse_padded(&mut self, input: &PaddedInput) -> Result<usize, Error> {
        self.reserve(input.len());
        let src = input.slice();
        let mut stack = ffi::RulSliceMut { ptr: self.stack.as_mut_ptr().cast(), byte_len: self.stack.len() * 8 };
        let mut tape = ffi::RulSliceMut { ptr: self.tape.as_mut_ptr().cast(), byte_len: self.tape.len() * 8 };
        // SAFETY: slices describe live, non-overlapping buffers; the Rul prologue re-validates them.
        let r = unsafe { ffi::cap_parse(&src, &mut stack, &mut tape, input.len() as i64) };
        if r.status != 0 {
            return Err(Error::Abi(r.status));
        }
        let v = r.bits as i64;
        if v >= 0 { Ok(v as usize) } else { Err(decode_err(v)) }
    }

    /// Multicore parse (`cap_parse_par`).  `chunk` forces the chunk size in bytes (testing
    /// only; 0 = default size policy).  Returns the tape word count and whether the parallel
    /// path ran (false: sequential by size policy or after a safety fallback).
    pub fn parse_par_padded(&mut self, input: &PaddedInput, chunk: u32) -> Result<(usize, bool), Error> {
        let need = 2 * input.len() + 2 + 4096;
        if self.tape.len() < need {
            self.tape.resize(need, 0);
        }
        let src = input.slice();
        let mut stack = ffi::RulSliceMut { ptr: self.stack.as_mut_ptr().cast(), byte_len: self.stack.len() * 8 };
        let mut tape = ffi::RulSliceMut { ptr: self.tape.as_mut_ptr().cast(), byte_len: self.tape.len() * 8 };
        let knob = input.len() as i64 | (i64::from(chunk) << 32);
        // SAFETY: as in parse_padded; the raw addresses describe the same live buffers.
        let r = unsafe {
            ffi::cap_parse_par(&src, &mut stack, &mut tape, knob, src.ptr as i64, self.tape.as_ptr() as i64)
        };
        if r.status != 0 {
            return Err(Error::Abi(r.status));
        }
        let parallel = self.stack[2040] == 1;
        self.last_route = (self.stack[2040], self.stack[2041] as i64);
        let v = r.bits as i64;
        if v >= 0 { Ok((v as usize, parallel)) } else { Err(decode_err(v)) }
    }

    pub fn parse<'a>(&'a mut self, input: &'a PaddedInput) -> Result<Tape<'a>, Error> {
        let words = self.parse_padded(input)?;
        Ok(Tape { words: &self.tape[..words], src: input })
    }

    pub fn tape_words(&self) -> &[u64] {
        &self.tape
    }
}

/// A parsed document: borrowed tape words + source.
pub struct Tape<'a> {
    pub words: &'a [u64],
    pub src: &'a PaddedInput,
}

#[derive(Debug, Clone, Copy)]
pub struct Record {
    pub tag: u8,
    pub aux: u8,
    pub value: u64,
    pub payload: u64,
}

impl Tape<'_> {
    pub fn len(&self) -> usize {
        self.words.len() / 2
    }
    pub fn is_empty(&self) -> bool {
        self.words.is_empty()
    }
    pub fn record(&self, i: usize) -> Record {
        let h = self.words[2 * i];
        Record { tag: (h >> 56) as u8, aux: (h >> 48) as u8, value: h & 0xFFFF_FFFF_FFFF, payload: self.words[2 * i + 1] }
    }

    fn tape_slice(&self) -> ffi::RulSlice {
        ffi::RulSlice { ptr: self.words.as_ptr().cast(), byte_len: self.words.len() * 8 }
    }

    /// Raw result of `cap_unescape` for record `rec` with an output buffer of `out.len()` bytes.
    pub fn unescape_raw(&self, rec: usize, out: &mut [u8]) -> i64 {
        let src = self.src.slice();
        let tape = self.tape_slice();
        let mut o = ffi::RulSliceMut { ptr: out.as_mut_ptr().cast(), byte_len: out.len() };
        // SAFETY: all three slices describe live buffers of the stated length.
        let r = unsafe { ffi::cap_unescape(&src, &tape, &mut o, rec as i64) };
        assert_eq!(r.status, 0, "cap_unescape ABI status");
        r.bits as i64
    }

    /// Decoded bytes of KEY/STRING record `rec` (lazy unescape in Rul), or None if `rec` is not
    /// a string record.  The output buffer is sized to the raw span (decoded is never longer).
    pub fn unescape(&self, rec: usize) -> Option<Vec<u8>> {
        let r = self.record(rec);
        if r.tag != TAG_KEY && r.tag != TAG_STRING {
            return None;
        }
        let mut out = vec![0u8; r.payload as usize];
        let n = self.unescape_raw(rec, &mut out);
        assert!(n >= 0, "cap_unescape({rec}) = {n}");
        out.truncate(n as usize);
        Some(out)
    }

    /// Raw result of `cap_find_key(obj, key)`.
    pub fn find_key_raw(&self, obj: i64, key: &[u8], klen: i64) -> i64 {
        let src = self.src.slice();
        let tape = self.tape_slice();
        let k = ffi::RulSlice { ptr: key.as_ptr().cast(), byte_len: key.len() };
        // SAFETY: all three slices describe live buffers of the stated length.
        let r = unsafe { ffi::cap_find_key(&src, &tape, &k, obj, klen) };
        assert_eq!(r.status, 0, "cap_find_key ABI status");
        r.bits as i64
    }

    /// Record index of the value of the first member of object `obj` named `key` (decoded).
    pub fn find_key(&self, obj: usize, key: &[u8]) -> Option<usize> {
        let v = self.find_key_raw(obj as i64, key, key.len() as i64);
        assert!(v >= -1, "cap_find_key({obj}, {:?}) = {v}", String::from_utf8_lossy(key));
        (v >= 0).then_some(v as usize)
    }

    /// Raw bytes of a KEY/STRING record (between the quotes, escapes not decoded).
    pub fn raw_str(&self, i: usize) -> &[u8] {
        let r = self.record(i);
        &self.src.bytes()[r.value as usize..(r.value + r.payload) as usize]
    }

    /// Number record as text (for exact cross-checks against Rust's parsers).
    pub fn number_text(&self, i: usize) -> &str {
        let start = self.record(i).value as usize;
        let b = self.src.bytes();
        let mut end = start;
        while end < b.len() && matches!(b[end], b'0'..=b'9' | b'-' | b'+' | b'.' | b'e' | b'E') {
            end += 1;
        }
        std::str::from_utf8(&b[start..end]).unwrap()
    }

    /// Check every structural invariant of the tape and convert it to a serde_json::Value.
    /// Strings are decoded with serde_json from their raw slice (an independent unescaper).
    pub fn to_value(&self) -> Result<serde_json::Value, String> {
        let mut i = 0;
        let v = self.value_at(&mut i)?;
        if i != self.len() {
            return Err(format!("trailing records: consumed {i} of {}", self.len()));
        }
        Ok(v)
    }

    fn string_at(&self, i: usize) -> Result<String, String> {
        let r = self.record(i);
        let raw = self.raw_str(i);
        let escaped = raw.contains(&b'\\');
        if (r.aux & 1 == 1) != escaped {
            return Err(format!("record {i}: escape flag {} but raw={:?}", r.aux, String::from_utf8_lossy(raw)));
        }
        let b = self.src.bytes();
        let start = r.value as usize;
        if start == 0 || b[start - 1] != b'"' || b[start + r.payload as usize] != b'"' {
            return Err(format!("record {i}: string span not delimited by quotes"));
        }
        let quoted = &b[start - 1..start + r.payload as usize + 1];
        serde_json::from_slice::<String>(quoted).map_err(|e| format!("record {i}: {e}"))
    }

    fn number_at(&self, i: usize) -> Result<serde_json::Value, String> {
        let r = self.record(i);
        let text = self.number_text(i);
        match r.aux {
            AUX_I64 => {
                let want: i64 = text.parse().map_err(|e| format!("record {i}: i64 {text}: {e}"))?;
                if want != r.payload as i64 {
                    return Err(format!("record {i}: {text} -> {} (want {want})", r.payload as i64));
                }
                Ok(want.into())
            }
            AUX_U64 => {
                let want: u64 = text.parse().map_err(|e| format!("record {i}: u64 {text}: {e}"))?;
                if want != r.payload || want <= i64::MAX as u64 {
                    return Err(format!("record {i}: {text} -> u64 {} (want {want})", r.payload));
                }
                Ok(want.into())
            }
            a if a & 7 == AUX_F64 => {
                let want: f64 = text.parse().map_err(|e| format!("record {i}: f64 {text}: {e}"))?;
                let got = f64::from_bits(r.payload);
                let ok = if a & AUX_INEXACT != 0 {
                    (got.to_bits() as i64 - want.to_bits() as i64).abs() <= 1
                } else {
                    got.to_bits() == want.to_bits()
                };
                if !ok {
                    return Err(format!("record {i}: {text} -> {got:e} bits {:#x} (want {want:e} {:#x})", got.to_bits(), want.to_bits()));
                }
                // serde_json maps integers that do not fit 64 bits to f64 as well.
                Ok(serde_json::Number::from_f64(got).map(Into::into).unwrap_or(serde_json::Value::Null))
            }
            a => Err(format!("record {i}: bad number aux {a}")),
        }
    }

    fn value_at(&self, i: &mut usize) -> Result<serde_json::Value, String> {
        use serde_json::Value;
        if *i >= self.len() {
            return Err("tape ended early".into());
        }
        let r = self.record(*i);
        let me = *i;
        *i += 1;
        Ok(match r.tag {
            TAG_STRING => Value::String(self.string_at(me)?),
            TAG_NUMBER => self.number_at(me)?,
            TAG_BOOL if r.payload == 0 && r.value <= 1 && r.aux == 0 => Value::Bool(r.value == 1),
            TAG_NULL if r.payload == 0 && r.value == 0 && r.aux == 0 => Value::Null,
            TAG_ARR_START | TAG_OBJ_START => {
                let is_obj = r.tag == TAG_OBJ_START;
                let end = r.value as usize;
                let mut n = 0u64;
                let mut arr = Vec::new();
                let mut map = serde_json::Map::new();
                while *i < end {
                    if is_obj {
                        let k = self.record(*i);
                        if k.tag != TAG_KEY {
                            return Err(format!("record {}: expected KEY, got tag {}", *i, k.tag));
                        }
                        let key = self.string_at(*i)?;
                        *i += 1;
                        let v = self.value_at(i)?;
                        map.insert(key, v);
                    } else {
                        arr.push(self.value_at(i)?);
                    }
                    n += 1;
                }
                if *i != end {
                    return Err(format!("record {me}: children overran end index {end}"));
                }
                let e = self.record(end);
                let want_end = if is_obj { TAG_OBJ_END } else { TAG_ARR_END };
                if e.tag != want_end || e.value as usize != me || e.payload != 0 || e.aux != 0 {
                    return Err(format!("record {end}: bad end record {e:?} for start {me}"));
                }
                if r.payload != n || r.aux != 0 {
                    return Err(format!("record {me}: count {} but {n} children", r.payload));
                }
                *i = end + 1;
                if is_obj { Value::Object(map) } else { Value::Array(arr) }
            }
            t => return Err(format!("record {me}: unexpected tag {t} ({r:?})")),
        })
    }
}

/// Wrapper for the stdlib `json_tape.rls` baseline (zero-copy: caller buffers bound as regions).
pub struct JsonTape {
    src: Vec<u8>,
    tape: Vec<u64>,
    stack: Vec<u64>,
}

pub const JSON_TAPE_MAX_SRC: usize = 524_288;

impl JsonTape {
    pub fn new(input: &[u8]) -> Self {
        Self { src: input.to_vec(), tape: vec![0; 4_194_304], stack: vec![0; 256] }
    }
    /// Returns json_tape's node count (> 0) or its negative error.
    pub fn parse(&mut self) -> i64 {
        let mut s = ffi::RulSliceMut { ptr: self.src.as_mut_ptr().cast(), byte_len: self.src.len() };
        let mut t = ffi::RulSliceMut { ptr: self.tape.as_mut_ptr().cast(), byte_len: self.tape.len() * 8 };
        let mut k = ffi::RulSliceMut { ptr: self.stack.as_mut_ptr().cast(), byte_len: self.stack.len() * 8 };
        // SAFETY: three distinct live buffers.
        let r = unsafe { ffi::jt_parse(&mut s, &mut t, &mut k, self.src.len() as i64) };
        assert_eq!(r.status, 0, "json_tape trapped");
        r.bits as i64
    }
}

/// serde_json oracle with the recursion limit disabled (deep inputs run on a growing stack).
pub fn oracle(bytes: &[u8]) -> Result<serde_json::Value, String> {
    use serde::Deserialize;
    let mut de = serde_json::Deserializer::from_slice(bytes);
    de.disable_recursion_limit();
    let v = {
        let st = serde_stacker::Deserializer::new(&mut de);
        serde_json::Value::deserialize(st).map_err(|e| e.to_string())?
    };
    de.end().map_err(|e| e.to_string())?;
    Ok(v)
}
