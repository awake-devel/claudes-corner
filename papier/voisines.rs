// Boards for "Deux voisines": every square touches exactly two squares of its own colour. No clues: the outline decides.
// ./voisines WIDTH HEIGHT SECONDS THREADS -> one board a line: suppositions, empties, holes, rings, rows of . a b
use std::collections::HashSet;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};
struct Rng(u64);
impl Rng { fn next(&mut self) -> u64 { self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15); let mut z = self.0; z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9); z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB); z ^ (z >> 31) } fn f(&mut self) -> f64 { (self.next() >> 11) as f64 / (1u64 << 53) as f64 } }
const NO: u8 = 9; // not decided yet
#[derive(Clone)]
struct Net { nb: Vec<Vec<usize>> }
fn net(w: usize, h: usize, on: &[bool]) -> Net {
    let mut nb = vec![vec![]; w * h];
    for y in 0..h { for x in 0..w { let i = y * w + x; if !on[i] { continue; }
        for (a, b) in [(x.wrapping_sub(1), y), (x + 1, y), (x, y.wrapping_sub(1)), (x, y + 1)] { if a < w && b < h && on[b * w + a] { nb[i].push(b * w + a); } } } }
    Net { nb }
}
/// Everything that follows from the rule looking at one square and its neighbours. false: impossible.
fn follow(n: &Net, c: &mut [u8], mut todo: Vec<usize>) -> bool {
    while let Some(i) = todo.pop() {
        for k in 0..=n.nb[i].len() {
            let j = if k == n.nb[i].len() { i } else { n.nb[i][k] };
            let cnt = |col: u8, c: &[u8]| { let s = n.nb[j].iter().filter(|&&v| c[v] == col).count(); let u = n.nb[j].iter().filter(|&&v| c[v] == NO).count(); (s, u) };
            if c[j] == NO {
                let can = |col: u8, c: &[u8]| { let (s, u) = cnt(col, c); s <= 2 && s + u >= 2 };
                match (can(0, c), can(1, c)) { (false, false) => return false, (true, false) => { c[j] = 0; todo.push(j); } (false, true) => { c[j] = 1; todo.push(j); } _ => {} }
            }
            if c[j] != NO {
                let (s, u) = cnt(c[j], c);
                if s > 2 || s + u < 2 { return false; }
                if u > 0 && (s == 2 || s + u == 2) { let col = if s == 2 { 1 - c[j] } else { c[j] }; for v in n.nb[j].clone() { if c[v] == NO { c[v] = col; todo.push(v); } } }
            }
        }
    }
    true
}
fn count(n: &Net, c: &mut Vec<u8>, cells: &[usize], max: usize) -> usize {
    let Some(&i) = cells.iter().find(|&&i| c[i] == NO) else { return 1 };
    let mut t = 0;
    for v in 0..2 { let mut d = c.clone(); d[i] = v; if follow(n, &mut d, vec![i]) { t += count(n, &mut d, cells, max - t); if t >= max { break; } } }
    t
}
/// How many times a person has to try a colour and see it fail, starting from the kindest square. None: that is not enough.
fn effort(n: &Net, cells: &[usize]) -> Option<usize> {
    let mut best: Option<usize> = None;
    for &s in cells {
        let mut c = vec![NO; n.nb.len()]; c[s] = 0; follow(n, &mut c, vec![s]);
        let mut tries = 0;
        'outer: while cells.iter().any(|&i| c[i] == NO) {
            for &i in cells { if c[i] != NO { continue; } for v in 0..2 { let mut d = c.clone(); d[i] = v; if !follow(n, &mut d, vec![i]) { c[i] = 1 - v; follow(n, &mut c, vec![i]); tries += 1; continue 'outer; } } }
            tries = 999; break;
        }
        if tries < 999 { best = Some(best.map_or(tries, |b| b.min(tries))); }
    }
    best
}
fn flood(w: usize, h: usize, start: usize, same: impl Fn(usize) -> bool) -> Vec<usize> {
    let (mut seen, mut q) = (vec![false; w * h], vec![start]); seen[start] = true; let mut k = 0;
    while k < q.len() { let i = q[k]; k += 1; let (x, y) = (i % w, i / w);
        for (a, b) in [(x.wrapping_sub(1), y), (x + 1, y), (x, y.wrapping_sub(1)), (x, y + 1)] { if a < w && b < h { let j = b * w + a; if !seen[j] && same(j) { seen[j] = true; q.push(j); } } } }
    q
}
/// Draws outline and colours together, left and right alike (or opposite), so there is always at least one solution.
fn draw(r: &mut Rng, w: usize, h: usize, swap: bool, hole: f64, c: &mut Vec<u8>, at: usize, left: &mut u32) -> bool {
    let half = (w + 1) / 2;
    if at == half * h { return true; }
    if *left == 0 { return false; } *left -= 1;
    let (x, y) = (at % half, at / half);
    let first = (r.next() & 1) as u8;
    let edge = (x == 0 || y == 0 || y == h - 1) as u8 as f64 * 0.25;
    let order = if r.f() < hole + edge { [2, first, 1 - first] } else { [first, 1 - first, 2] };
    let ok = |c: &[u8], i: usize| -> bool { if c[i] == NO || c[i] == 2 { return true; } let (a, b) = (i % w, i / w); let (mut s, mut u) = (0, 0);
        for (p, q) in [(a.wrapping_sub(1), b), (a + 1, b), (a, b.wrapping_sub(1)), (a, b + 1)] { if p < w && q < h { let v = c[q * w + p]; if v == c[i] { s += 1 } else if v == NO { u += 1 } } } s <= 2 && s + u >= 2 };
    for v in order {
        let (i, m) = (y * w + x, y * w + w - 1 - x);
        if i == m && swap && v != 2 { continue; }
        c[i] = v; c[m] = if v == 2 { 2 } else if swap { 1 - v } else { v };
        let mut good = true;
        for i in [i, m] { let (a, b) = (i % w, i / w); good &= ok(c, i); if a > 0 { good &= ok(c, i - 1) } if a + 1 < w { good &= ok(c, i + 1) } if b > 0 { good &= ok(c, i - w) } if b + 1 < h { good &= ok(c, i + w) } }
        if good && draw(r, w, h, swap, hole, c, at + 1, left) { return true; }
        c[i] = NO; c[m] = NO;
    }
    false
}
fn main() {
    let a: Vec<u64> = std::env::args().skip(1).map(|v| v.parse().unwrap()).collect();
    let (w, h) = (a[0] as usize, a[1] as usize);
    let seen = Arc::new(Mutex::new((HashSet::<Vec<bool>>::new(), 0u64, 0u64)));
    let end = Instant::now() + Duration::from_secs(a[2]);
    let hs: Vec<_> = (0..a[3]).map(|t| { let seen = seen.clone(); std::thread::spawn(move || {
        let mut r = Rng(1000 * (w as u64) + 77 * h as u64 + t * 991);
        let (mut drawn, mut solo) = (0, 0);
        while Instant::now() < end {
            let mut c = vec![NO; w * h];
            let (swap, hole) = (w % 2 == 0 && r.f() < 0.5, r.f() * 0.25);
            if !draw(&mut r, w, h, swap, hole, &mut c, 0, &mut 20000) { continue; }
            drawn += 1;
            let on: Vec<bool> = c.iter().map(|&v| v != 2).collect();
            let cells: Vec<usize> = (0..w * h).filter(|&i| on[i]).collect();
            if cells.len() < w * h * 6 / 10 || !(0..h).any(|y| on[y * w]) || !on[..w].iter().any(|&v| v) || !on[w * (h - 1)..].iter().any(|&v| v) { continue; }
            if !(cells.iter().any(|&i| c[i] == 0) && cells.iter().any(|&i| c[i] == 1)) || flood(w, h, cells[0], |j| on[j]).len() != cells.len() { continue; }
            let n = net(w, h, &on);
            let mut d = vec![NO; w * h]; d[cells[0]] = 0;
            if !follow(&n, &mut d, vec![cells[0]]) || count(&n, &mut d, &cells, 2) != 1 { continue; }
            solo += 1;
            let Some(e) = effort(&n, &cells) else { continue };
            let mut done = vec![false; w * h]; let mut rings = 0;
            for &i in &cells { if !done[i] { rings += 1; for j in flood(w, h, i, |j| c[j] == c[i]) { done[j] = true; } } }
            let mut holes = 0; let mut out = vec![false; w * h];
            for i in 0..w * h { let (x, y) = (i % w, i / w); if !on[i] && (x == 0 || y == 0 || x == w - 1 || y == h - 1) && !out[i] { for j in flood(w, h, i, |j| !on[j]) { out[j] = true; } } }
            for i in 0..w * h { if !on[i] && !out[i] { holes += 1; } }
            let mut g = seen.lock().unwrap();
            if g.0.insert(on.clone()) { let rows: Vec<String> = (0..h).map(|y| (0..w).map(|x| [b'a', b'b', b'.'][c[y * w + x] as usize] as char).collect()).collect(); println!("{} {} {} {} {}", e, w * h - cells.len(), holes, rings, rows.join("/")); }
        }
        let mut g = seen.lock().unwrap(); g.1 += drawn; g.2 += solo;
    }) }).collect();
    for h in hs { h.join().unwrap(); }
    let g = seen.lock().unwrap(); eprintln!("{w}x{h}: {} drawn, {} with one solution, {} different boards", g.1, g.2, g.0.len());
}
