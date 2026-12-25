// L'heure exacte: a clock whose every minute is a sentence that counts its own letters, and is right.
//   ./horloge                      the clock (q or Ctrl-C to leave)
//   ./horloge --at 21:45:30        start from another moment
//   ./horloge --dire [HH:MM]       print the sentence and stop
//   ./horloge --verifie            count the letters of all 1440 sentences again
//   --taille N                     letter size (kitty only; by default the largest that fits)
use std::io::{Read, Write};
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

include!("francais.rs");
const PHRASES: &str = include_str!("phrases.txt");

const PAPER: &str = "48;2;241;244;247";
const YELLOW: &str = "48;2;255;230;64";
const PENCIL: &str = "38;2;128;136;150";
const INK: &str = "38;2;70;32;140";
const RED: &str = "38;2;208;32;44";

#[repr(C)]
struct Winsize { row: u16, col: u16, x: u16, y: u16 }
#[repr(C)]
struct Tm { sec: i32, min: i32, hour: i32, rest: [i32; 6], gmtoff: i64, zone: *const u8 }
extern "C" {
    fn localtime_r(t: *const i64, out: *mut Tm) -> *mut Tm;
    fn ioctl(fd: i32, req: u64, ...) -> i32;
    fn signal(sig: i32, handler: extern "C" fn(i32)) -> usize;
}
static STOP: AtomicBool = AtomicBool::new(false);
extern "C" fn on_signal(_: i32) { STOP.store(true, Ordering::Relaxed); }

type Minute = (usize, [usize; 26]);

fn load() -> Vec<Minute> {
    PHRASES.lines().map(|l| {
        let mut p = l.split(' ').skip(1).map(|x| x.parse::<usize>().unwrap());
        let verb = p.next().unwrap();
        (verb, std::array::from_fn(|_| p.next().unwrap()))
    }).collect()
}

/// Seconds since midnight, local time.
fn now() -> f64 {
    let d = SystemTime::now().duration_since(UNIX_EPOCH).unwrap();
    let mut t = Tm { sec: 0, min: 0, hour: 0, rest: [0; 6], gmtoff: 0, zone: std::ptr::null() };
    let unix = d.as_secs() as i64;
    unsafe { localtime_r(&unix, &mut t) };
    (t.hour * 3600 + t.min * 60 + t.sec) as f64 + d.subsec_millis() as f64 / 1000.0
}

fn parse_time(s: &str) -> Option<f64> {
    let p: Vec<f64> = s.split(':').map(|x| x.parse().ok()).collect::<Option<_>>()?;
    let (h, m, s) = (*p.first()?, *p.get(1)?, p.get(2).copied().unwrap_or(0.0));
    (h < 24.0 && m < 60.0 && s < 60.0).then_some(h * 3600.0 + m * 60.0 + s)
}

/// A piece of the sentence that is never cut at the end of a line.
struct Piece { text: String, clause: Option<usize> }
#[derive(Clone, Copy, PartialEq)]
enum Look { Pencil, Ink, Red, Lit }

fn pieces(h: usize, m: usize, verb: usize, c: &[usize; 26]) -> Vec<Piece> {
    let mut v: Vec<Piece> = opening(h, m, verb).split(' ').map(|w| Piece { text: w.into(), clause: None }).collect();
    for l in 0..26 {
        let end = match l { 24 => "", 25 => ".", _ => "," };
        let et = if l == 25 { "et " } else { "" };
        v.push(Piece { text: format!("{et}{} {}{end}", number(c[l]), (b'a' + l as u8) as char), clause: Some(l) });
    }
    v
}

// The minute: the counts are wrong and get corrected, then one letter after the other is counted.
const WRONG: f64 = 2.2;
const CORRECTED: f64 = 4.6;
const COUNTED: f64 = 58.4;

fn styled(all: &[Minute], t: f64) -> Vec<(Piece, Vec<Look>)> {
    let i = (t / 60.0) as usize % 1440;
    let s = t % 60.0;
    let (verb, new) = all[i];
    let old = all[(i + 1439) % 1440].1;
    let done = (((s - WRONG) / (CORRECTED - WRONG)).clamp(0.0, 1.0) * 26.0) as usize;
    let shown: [usize; 26] = std::array::from_fn(|l| if l < done { new[l] } else { old[l] });
    let ps = pieces(i / 60, i % 60, verb, &shown);
    let real = ps.iter().fold([0; 26], |mut a, p| { for (l, n) in letters(&p.text).iter().enumerate() { a[l] += n; } a });

    let slot = (COUNTED - CORRECTED) / 26.0;
    let at = (s - CORRECTED) / slot;
    let current = if s >= CORRECTED && s < COUNTED { Some((at as usize).min(25)) } else { None };
    let inked = if s < CORRECTED { 0 } else { (at as usize).min(26) };
    // count over the first two thirds of the slot, then leave it a moment to be read
    let lit = current.map_or(0, |l| ((at.fract() / 0.66 * real[l] as f64).ceil() as usize).min(real[l]));
    let mut seen = 0;
    ps.into_iter().map(|p| {
        let look = match p.clause {
            None => Look::Ink,
            Some(l) if s < CORRECTED && shown[l] != real[l] => Look::Red,
            Some(l) if l < inked || (current == Some(l) && lit == real[l]) => Look::Ink,
            _ => Look::Pencil,
        };
        let looks = p.text.bytes().map(|b| {
            if current.is_some_and(|l| b.to_ascii_lowercase() == b'a' + l as u8) {
                seen += 1;
                if seen <= lit { return Look::Lit; }
            }
            look
        }).collect();
        (p, looks)
    }).collect()
}

/// Greedy lines of at most `w` characters: which piece starts each line.
fn wrap(ps: &[(Piece, Vec<Look>)], w: usize) -> Option<Vec<usize>> {
    let (mut starts, mut len) = (vec![0], 0);
    for (i, (p, _)) in ps.iter().enumerate() {
        let n = p.text.len();
        if n > w { return None; }
        if len > 0 && len + 1 + n > w { starts.push(i); len = n; } else { len += n + (len > 0) as usize; }
    }
    Some(starts)
}

fn frame(ps: &[(Piece, Vec<Look>)], cols: usize, rows: usize, sizes: std::ops::RangeInclusive<usize>) -> String {
    let mut out = format!("\x1b[?2026h\x1b[0;{PAPER}m\x1b[2J");
    let fit = sizes.rev().find_map(|s| [(s + 1) / 2, 0].into_iter().find_map(|gap| {
        let wmax = (cols / s).saturating_sub(4).min(56); // two letters of margin on each side
        let n = wrap(ps, wmax)?.len();
        (n * s + (n - 1) * gap + s + 1 <= rows).then(|| {
            // as narrow as possible without one more line, so that the right edge is even
            let w = (1..=wmax).find(|&w| wrap(ps, w).is_some_and(|l| l.len() == n)).unwrap();
            (s, gap, w)
        })
    }));
    let Some((s, gap, w)) = fit else { return out + "\x1b[?2026l"; };
    let starts = wrap(ps, w).unwrap();
    let top = (rows - (starts.len() * s + (starts.len() - 1) * gap)) / 2;
    let left = (cols - w * s) / 2;
    for (k, &a) in starts.iter().enumerate() {
        let b = starts.get(k + 1).copied().unwrap_or(ps.len());
        let mut line: Vec<(char, Look)> = vec![];
        for (p, looks) in &ps[a..b] {
            if !line.is_empty() { line.push((' ', Look::Pencil)); }
            line.extend(p.text.chars().zip(looks.iter().copied()));
        }
        out += &format!("\x1b[{};{}H", top + k * (s + gap) + 1, left + 1);
        for run in line.chunk_by(|x, y| x.1 == y.1) {
            let text: String = run.iter().map(|x| x.0).collect();
            out += "\x1b[";
            out += &match run[0].1 {
                Look::Pencil => format!("{PAPER};{PENCIL}m"),
                Look::Ink => format!("{PAPER};{INK}m"),
                Look::Red => format!("{PAPER};{RED}m"),
                Look::Lit => format!("{YELLOW};{INK}m"),
            };
            if s == 1 { out += &text; } else { out += &format!("\x1b]66;s={s};{text}\x1b\\"); }
        }
    }
    out + "\x1b[?2026l"
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let after = |name: &str| args.iter().position(|a| a == name).map(|i| args.get(i + 1).cloned().unwrap_or_default());
    let all = load();

    if args.iter().any(|a| a == "--verifie") {
        let wrong = all.iter().enumerate().filter(|(i, (v, c))| !is_true(&sentence(i / 60, i % 60, *v, c), c)).count();
        println!("{} phrases, {} fausses", all.len(), wrong);
        std::process::exit((all.len() != 1440 || wrong > 0) as i32);
    }
    if let Some(at) = after("--dire") {
        let i = (parse_time(&at).unwrap_or_else(now) / 60.0) as usize;
        println!("{}", sentence(i / 60, i % 60, all[i].0, &all[i].1));
        return;
    }

    let shift = after("--at").map(|a| match parse_time(&a) {
        Some(t) => t - now(),
        None => { eprintln!("--at HH:MM[:SS]"); std::process::exit(2) }
    }).unwrap_or(0.0);
    let kitty = std::env::var("TERM").is_ok_and(|t| t == "xterm-kitty");
    let sizes = match after("--taille").and_then(|n| n.parse::<usize>().ok()) {
        Some(n) => 1..=n.clamp(1, 7),
        None => 1..=if kitty { 7 } else { 1 },
    };

    unsafe { signal(2, on_signal); signal(15, on_signal); signal(1, on_signal); }
    let stty = |a: &[&str]| std::process::Command::new("stty").args(a).stdin(std::process::Stdio::inherit()).output()
        .map(|o| String::from_utf8_lossy(&o.stdout).trim().to_string()).unwrap_or_default();
    let before = stty(&["-g"]);
    stty(&["-icanon", "-echo", "min", "0", "time", "0"]);
    let mut out = std::io::stdout();
    let _ = out.write_all(b"\x1b[?1049h\x1b[?25l");
    let mut last = String::new();
    while !STOP.load(Ordering::Relaxed) {
        let t0 = Instant::now();
        let mut key = [0u8; 16];
        let n = std::io::stdin().read(&mut key).unwrap_or(0);
        if key[..n].contains(&b'q') { break; }
        let mut w = Winsize { row: 0, col: 0, x: 0, y: 0 };
        let ok = unsafe { ioctl(1, 0x5413, &mut w as *mut Winsize) } == 0 && w.col > 0;
        let (cols, rows) = if ok { (w.col as usize, w.row as usize) } else { (80, 24) };
        let f = frame(&styled(&all, (now() + shift).rem_euclid(86400.0)), cols, rows, sizes.clone());
        if f != last {
            if out.write_all(f.as_bytes()).and_then(|_| out.flush()).is_err() { break; }
            last = f;
        }
        std::thread::sleep(Duration::from_millis(40).saturating_sub(t0.elapsed()));
    }
    let _ = out.write_all(b"\x1b[0m\x1b[?25h\x1b[?1049l");
    let _ = out.flush();
    if !before.is_empty() { stty(&[&before]); }
}
