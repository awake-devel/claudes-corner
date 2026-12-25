// Finds, for every minute of the day, a French sentence that gives the time and counts its own letters.
//
// A sentence starts with wrong counts. It reads itself, and corrects each wrong count with one chance in two
// (correcting all of them at once goes round in circles). When there is nothing left to correct, it is true.
// Writes one line per minute: HH:MM, which verb, 26 counts.
// If no verb gives a true sentence, it goes round the verbs again from other wrong counts, eight times at most.
//   rustc -O -C target-cpu=native phrases.rs && ./phrases > phrases.txt     most of an hour on 8 threads
//   ./phrases 02:22 10:25                                                   only these minutes
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
use std::sync::Mutex;

include!("francais.rs");

const MAX: usize = 64;
type V = [u8; 32];

fn words() -> [V; MAX] {
    let mut w = [[0u8; 32]; MAX];
    for n in 1..60 { for (l, c) in letters(&number(n)).iter().enumerate() { w[n][l] = *c as u8; } }
    w
}

// letters no number word uses: their count depends on the opening alone
const FIXED: [usize; 7] = [1, 9, 10, 11, 12, 22, 24]; // b j k l m w y

fn solve(w: &[V; MAX], h: usize, m: usize, verb: usize, budget: u64, rng: &mut u64) -> Option<([usize; 26], u64)> {
    let mut c = letters(&opening(h, m, verb));
    for l in 0..26 { c[l] += 1; }
    for (l, n) in letters("et").iter().enumerate() { c[l] += n; }
    let mut base = [0u8; 32];
    for l in 0..26 { base[l] = c[l] as u8; }
    for l in FIXED { let n = base[l] as usize; for k in 0..32 { base[k] += w[n][k]; } }
    let mut vary = [0usize; 19];
    for (i, l) in (0..26).filter(|l| !FIXED.contains(l)).enumerate() { vary[i] = l; }
    let mut s = base;
    for &l in &vary { s[l] = 1 + s[l] % 30; }
    for step in 0..budget {
        let mut r = base;
        for &l in &vary { let x = &w[(s[l] & 63) as usize]; for k in 0..32 { r[k] += x[k]; } }
        if r == s { return Some((std::array::from_fn(|l| s[l] as usize), step)); }
        *rng ^= *rng << 13; *rng ^= *rng >> 7; *rng ^= *rng << 17;
        // one coin per letter, spread to a byte each so that there is nothing to branch on
        for k in 0..32 {
            let coin = (((*rng >> (k + 16)) & 1) as u8).wrapping_neg();
            s[k] = (r[k].min(59) & coin) | (s[k] & !coin);
        }
    }
    None
}

fn main() {
    let w = words();
    const BUDGET: u64 = 300_000_000;
    let asked: Vec<usize> = std::env::args().skip(1).map(|a| {
        let (h, m) = a.split_once(':').expect("HH:MM");
        h.parse::<usize>().unwrap() * 60 + m.parse::<usize>().unwrap()
    }).collect();
    let todo: Vec<usize> = if asked.is_empty() { (0..1440).collect() } else { asked };
    let next = AtomicUsize::new(0);
    let out = Mutex::new(vec![None; 1440]);
    let start = std::time::Instant::now();
    std::thread::scope(|sc| for _ in 0..8 { sc.spawn(|| loop {
        let Some(&i) = todo.get(next.fetch_add(1, Relaxed)) else { break };
        let mut rng = 0x9E3779B97F4A7C15u64 ^ (i as u64 + 1) * 0x2545F491;
        let t0 = std::time::Instant::now();
        for v in (0..VERBS.len() * 8).map(|k| k % VERBS.len()) {
            if let Some((c, n)) = solve(&w, i / 60, i % 60, v, BUDGET, &mut rng) {
                eprintln!("{:02}:{:02} verb {} after {:.1} M corrections, {:.0} s", i / 60, i % 60, v, n as f64 / 1e6, t0.elapsed().as_secs_f32());
                out.lock().unwrap()[i] = Some((v, c));
                break;
            }
        }
        if out.lock().unwrap()[i].is_none() { eprintln!("{:02}:{:02} nothing", i / 60, i % 60); }
    }); });
    eprintln!("{:.0} s", start.elapsed().as_secs_f32());
    for (i, r) in out.into_inner().unwrap().iter().enumerate() {
        if let Some((v, c)) = r {
            assert!(is_true(&sentence(i / 60, i % 60, *v, c), c));
            println!("{:02}:{:02} {} {}", i / 60, i % 60, v, c.map(|n| n.to_string()).join(" "));
        }
    }
}
