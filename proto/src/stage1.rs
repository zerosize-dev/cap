//! Stage 1: structural indexing over 64-byte blocks using only byte comparisons and u64 mask arithmetic.
//! Written in the subset that ports directly to Rattle: index loops, explicit wrapping, no iterators.

pub const ODD_BITS: u64 = 0xAAAA_AAAA_AAAA_AAAA;

#[derive(Clone, Copy, Default)]
pub struct State {
    pub next_is_escaped: u64,
    pub prev_in_string: u64,
    pub prev_scalar: u64,
    pub utf8_required: u64,
    pub utf8_special: u64, // bit0 E0, bit1 ED, bit2 F0, bit3 F4 at position 63 of the previous block
    pub escape_carry: u64, // 1 if a string open at the block boundary has seen a backslash
    pub error: u64,
    pub escaped_close: u64, // output of the last block
}

#[cfg(target_feature = "avx512bw")]
#[inline(always)]
fn eq(b: &[u8; 64], c: u8) -> u64 {
    use core::arch::x86_64::*;
    unsafe { _mm512_cmpeq_epi8_mask(_mm512_loadu_si512(b.as_ptr() as *const _), _mm512_set1_epi8(c as i8)) }
}

#[cfg(target_feature = "avx512bw")]
#[inline(always)]
fn ge(b: &[u8; 64], c: u8) -> u64 {
    use core::arch::x86_64::*;
    unsafe { _mm512_cmpge_epu8_mask(_mm512_loadu_si512(b.as_ptr() as *const _), _mm512_set1_epi8(c as i8)) }
}

#[cfg(not(target_feature = "avx512bw"))]
#[inline(always)]
fn eq(b: &[u8; 64], c: u8) -> u64 {
    let mut m = 0u64;
    for i in 0..64 {
        m |= ((b[i] == c) as u64) << i;
    }
    m
}

#[cfg(not(target_feature = "avx512bw"))]
#[inline(always)]
fn ge(b: &[u8; 64], c: u8) -> u64 {
    let mut m = 0u64;
    for i in 0..64 {
        m |= ((b[i] >= c) as u64) << i;
    }
    m
}

#[inline(always)]
pub fn prefix_xor(mut x: u64) -> u64 {
    x ^= x << 1;
    x ^= x << 2;
    x ^= x << 4;
    x ^= x << 8;
    x ^= x << 16;
    x ^= x << 32;
    x
}

/// Positions of characters escaped by a backslash (simdjson's carry trick).
#[inline(always)]
pub fn escaped(backslash: u64, next_is_escaped: &mut u64) -> u64 {
    let potential_escape = backslash & !*next_is_escaped;
    let maybe_escaped = potential_escape << 1;
    let even_series = (maybe_escaped | ODD_BITS).wrapping_sub(potential_escape);
    let escape_and_terminal = even_series ^ ODD_BITS;
    let esc = escape_and_terminal ^ (backslash | *next_is_escaped);
    let escape = escape_and_terminal & backslash;
    *next_is_escaped = escape >> 63;
    esc
}

/// Mask-only UTF-8 validation for one block. Returns error bits (nonzero means invalid).
#[inline(always)]
fn utf8_block(b: &[u8; 64], st: &mut State) -> u64 {
    let ge80 = ge(b, 0x80);
    if ge80 == 0 && st.utf8_required == 0 {
        st.utf8_special = 0;
        return 0;
    }
    let ge90 = ge(b, 0x90);
    let gea0 = ge(b, 0xA0);
    let gec0 = ge(b, 0xC0);
    let gec2 = ge(b, 0xC2);
    let gee0 = ge(b, 0xE0);
    let gef0 = ge(b, 0xF0);
    let gef5 = ge(b, 0xF5);
    let e0 = eq(b, 0xE0);
    let ed = eq(b, 0xED);
    let f0 = eq(b, 0xF0);
    let f4 = eq(b, 0xF4);
    let cont = ge80 & !gec0;
    let l2 = gec2 & !gee0;
    let l3 = gee0 & !gef0;
    let l4 = gef0 & !gef5;
    let bad = (gec0 & !gec2) | gef5;
    let lead = l2 | l3 | l4;
    let l34 = l3 | l4;
    let required = (lead << 1) | (l34 << 2) | (l4 << 3) | st.utf8_required;
    let s = st.utf8_special;
    let e0n = (e0 << 1) | (s & 1);
    let edn = (ed << 1) | ((s >> 1) & 1);
    let f0n = (f0 << 1) | ((s >> 2) & 1);
    let f4n = (f4 << 1) | ((s >> 3) & 1);
    let special = (e0n & !gea0) | (edn & gea0) | (f0n & !ge90) | (f4n & ge90);
    st.utf8_required = (lead >> 63) | (l34 >> 62) | (l4 >> 61);
    st.utf8_special = (e0 >> 63) | ((ed >> 63) << 1) | ((f0 >> 63) << 2) | ((f4 >> 63) << 3);
    (required ^ cont) | bad | special
}

/// Processes one block; returns the structural mask (opening quotes, closing quotes, operators, scalar starts).
#[inline(always)]
pub fn block(b: &[u8; 64], st: &mut State) -> u64 {
    let backslash = eq(b, b'\\');
    let quote_raw = eq(b, b'"');
    let brace = eq(b, b'{') | eq(b, b'}') | eq(b, b'[') | eq(b, b']');
    let op = brace | eq(b, b':') | eq(b, b',');
    let ws = eq(b, b' ') | eq(b, b'\t') | eq(b, b'\n') | eq(b, b'\r');
    let ctrl = !ge(b, 0x20);

    let esc = escaped(backslash, &mut st.next_is_escaped);
    let quotes = quote_raw & !esc;
    let in_string = prefix_xor(quotes) ^ st.prev_in_string;
    st.prev_in_string = ((in_string as i64) >> 63) as u64;

    let scalar = !(op | ws);
    let nonquote_scalar = scalar & !quotes;
    let follows = (nonquote_scalar << 1) | st.prev_scalar;
    st.prev_scalar = nonquote_scalar >> 63;
    let scalar_start = scalar & !follows;
    let string_tail = in_string ^ quotes;
    // Closing quotes of strings with a backslash: the carry of S + M ripples to each run's end.
    let interior = in_string & !quotes;
    let (sum, c1) = interior.overflowing_add(backslash & interior);
    let (sum, c2) = sum.overflowing_add(st.escape_carry);
    st.escape_carry = (c1 | c2) as u64;
    st.escaped_close = sum & quotes & !in_string;
    st.error |= ctrl & in_string;
    st.error |= utf8_block(b, st);
    ((op | scalar_start) & !string_tail) | quotes
}

pub fn n_blocks(n: usize) -> usize {
    (n + 63) / 64
}

/// Writes the set-bit positions of `m` (plus `base`) at idx[count..]: eight at a time, unconditionally,
/// into the slack after the real entries, so the branch depends only on the popcount.
#[inline(always)]
pub fn flatten(idx: &mut [u32], count: usize, base: u32, mut m: u64) -> usize {
    let cnt = m.count_ones() as usize;
    let mut k = 0;
    loop {
        let mut j = 0;
        while j < 8 {
            idx[count + k + j] = base + m.trailing_zeros();
            m &= m.wrapping_sub(1);
            j += 1;
        }
        k += 8;
        if k >= cnt {
            break;
        }
    }
    count + cnt
}

/// Fills `idx` with the structural positions; returns their count, or None on a stage-1 error.
pub fn index(input: &[u8], idx: &mut Vec<u32>, escapes: &mut Vec<u64>) -> Option<usize> {
    escapes.clear();
    escapes.resize(n_blocks(input.len()), 0);
    let n = input.len();
    idx.clear();
    idx.resize(n + 64, 0);
    let mut st = State::default();
    let mut count = 0usize;
    let mut pos = 0usize;
    let mut buf = [0x20u8; 64];
    while pos < n {
        let blk: &[u8; 64] = if pos + 64 <= n {
            input[pos..pos + 64].try_into().unwrap()
        } else {
            buf = [0x20u8; 64];
            buf[..n - pos].copy_from_slice(&input[pos..]);
            &buf
        };
        let m = block(blk, &mut st);
        count = flatten(idx, count, pos as u32, m);
        escapes[pos / 64] = st.escaped_close;
        pos += 64;
    }
    if st.error != 0 || st.prev_in_string != 0 || st.utf8_required != 0 {
        return None;
    }
    Some(count)
}
