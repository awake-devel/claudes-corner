// veillée: a small village in your terminal, under the snow in winter and in the rain on some other days.
// It follows the real clock and the real date: sky, sunrise, moon phase, and who is still awake.
// Build: ./build.sh     Run: ./veillee     Quit: q or Ctrl-C
use std::io::{Read, Write};
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

type C = [f32; 3];

// ---------- libc, by hand ----------
#[repr(C)]
struct Tm { sec: i32, min: i32, hour: i32, mday: i32, mon: i32, year: i32, wday: i32, yday: i32, isdst: i32, gmtoff: i64, zone: *const u8 }
#[repr(C)]
struct Winsize { row: u16, col: u16, x: u16, y: u16 }
extern "C" {
    fn localtime_r(t: *const i64, out: *mut Tm) -> *mut Tm;
    fn ioctl(fd: i32, req: u64, ...) -> i32;
    fn signal(sig: i32, handler: extern "C" fn(i32)) -> usize;
}
static STOP: AtomicBool = AtomicBool::new(false);
extern "C" fn on_signal(_: i32) { STOP.store(true, Ordering::Relaxed); }

fn term_size() -> (usize, usize) {
    let mut w = Winsize { row: 0, col: 0, x: 0, y: 0 };
    let ok = unsafe { ioctl(1, 0x5413, &mut w as *mut Winsize) } == 0; // TIOCGWINSZ
    if ok && w.col > 0 && w.row > 0 { (w.col as usize, w.row as usize) } else { (80, 24) }
}

fn on_battery() -> bool {
    std::fs::read_to_string(std::env::var("VEILLEE_AC").unwrap_or("/sys/class/power_supply/AC/online".into())).map_or(false, |s| s.trim() == "0")
}

// ---------- small helpers ----------
struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        z ^ (z >> 31)
    }
    fn f(&mut self) -> f32 { (self.next() >> 40) as f32 / (1u64 << 24) as f32 }
    fn range(&mut self, a: f32, b: f32) -> f32 { a + (b - a) * self.f() }
    fn int(&mut self, a: i32, b: i32) -> i32 { a + (self.next() % (b - a + 1) as u64) as i32 }
}
fn mix(a: C, b: C, t: f32) -> C { let t = t.clamp(0.0, 1.0); [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t] }
fn mul(a: C, b: C) -> C { [a[0] * b[0], a[1] * b[1], a[2] * b[2]] }
fn add(a: C, b: C, k: f32) -> C { [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k] }

/// A rolling line made of a few sine waves.
struct Hills(Vec<(f32, f32, f32)>);
impl Hills {
    fn new(r: &mut Rng, amp: f32, freq: f32) -> Self {
        Hills((0..4).map(|i| { let k = 1.9f32.powi(i); (amp / k, freq * k * r.range(0.8, 1.2), r.range(0.0, 6.28)) }).collect())
    }
    fn at(&self, x: f32) -> f32 { self.0.iter().map(|(a, f, p)| a * (x * f + p).sin()).sum() }
}

// ---------- time of day ----------
#[derive(Clone, Copy)]
struct Sky { top: C, low: C, amb: C, stars: f32 }
fn sky_at(c: &Clock) -> Sky {
    let night = Sky { top: [0.020, 0.030, 0.085], low: [0.085, 0.105, 0.21], amb: [0.29, 0.35, 0.56], stars: 1.0 };
    let dawn = Sky { top: [0.20, 0.26, 0.46], low: [0.93, 0.62, 0.52], amb: [0.68, 0.63, 0.72], stars: 0.15 };
    let day = Sky { top: [0.56, 0.66, 0.78], low: [0.82, 0.87, 0.91], amb: [0.93, 0.95, 1.0], stars: 0.0 };
    let dusk = Sky { top: [0.17, 0.15, 0.36], low: [0.95, 0.50, 0.33], amb: [0.63, 0.53, 0.66], stars: 0.2 };
    let late = Sky { top: [0.045, 0.055, 0.15], low: [0.27, 0.19, 0.33], amb: [0.36, 0.38, 0.58], stars: 0.7 };
    let (k, up, down) = (c.dusk, c.rise, c.set);
    let keys = [(down - 24.0, dusk), (down - 24.0 + k, late), (down - 24.0 + 2.3 * k, night), (up - 1.2 * k, night), (up, dawn), (up + 1.2, day),
        (down - 1.3, day), (down, dusk), (down + k, late), (down + 2.3 * k, night), (up + 24.0 - 1.2 * k, night)];
    for p in keys.windows(2) {
        let ((a, s), (b, t)) = (p[0], p[1]);
        if c.hour >= a && c.hour < b {
            let k = (c.hour - a) / (b - a);
            return Sky { top: mix(s.top, t.top, k), low: mix(s.low, t.low, k), amb: mix(s.amb, t.amb, k), stars: s.stars + (t.stars - s.stars) * k };
        }
    }
    night
}
/// The same hour under a lid of cloud: greyer, darker, no stars.
fn overcast(s: Sky) -> Sky {
    let grey = |c: C, k: f32, by: C| { let v = (c[0] + c[1] + c[2]) / 3.0; mul(mix(c, [v; 3], k), by) };
    Sky { top: grey(s.top, 0.75, [0.76, 0.80, 0.86]), low: grey(s.low, 0.80, [0.70 + 0.30 * s.stars, 0.74 + 0.30 * s.stars, 0.78 + 0.35 * s.stars]), amb: grey(s.amb, 0.45, [0.72 + 0.20 * s.stars, 0.77 + 0.20 * s.stars, 0.82 + 0.20 * s.stars]), stars: 0.0 }
}
/// Sunrise, sunset and how slowly it gets dark (1 = as in December), somewhere around the 48th parallel.
fn sun(yday: i32, summer_time: bool) -> (f32, f32, f32) {
    let year = |d: f32| d * std::f32::consts::TAU / 365.0;
    let half = |d: f32, alt: f32| {
        let (decl, lat) = ((-23.44f32).to_radians() * year(d + 10.0).cos(), 48f32.to_radians());
        ((alt.to_radians().sin() - lat.sin() * decl.sin()) / (lat.cos() * decl.cos())).clamp(-1.0, 1.0).acos() * 24.0 / std::f32::consts::TAU
    };
    let (d, b) = (yday as f32, year(yday as f32 - 80.0));
    let noon = 12.75 + if summer_time { 1.0 } else { 0.0 } - (9.87 * (2.0 * b).sin() - 7.53 * b.cos() - 1.5 * b.sin()) / 60.0;
    let dusk = |d: f32| half(d, -12.0) - half(d, -0.83);
    (noon - half(d, -0.83), noon + half(d, -0.83), dusk(d) / dusk(355.0))
}
#[derive(Clone, Copy, PartialEq)]
enum Weather { Snow, Rain, Clear }
/// What the day is like. The village keeps the same day until four in the morning.
#[derive(Clone, Copy)]
struct Day { year: i32, month: i32, mday: i32, yday: i32, weather: Weather }
fn day_of(c: &Clock, asked: Option<Weather>) -> Day {
    // Chances of snow, then of rain, month by month. Christmas and New Year are always white.
    let odds = [(0.82, 0.18), (0.65, 0.25), (0.15, 0.35), (0.0, 0.40), (0.0, 0.35), (0.0, 0.25), (0.0, 0.20), (0.0, 0.20), (0.0, 0.30), (0.0, 0.45), (0.05, 0.55), (0.75, 0.25)];
    let (snow, rain) = odds[(c.month - 1) as usize];
    let dice = Rng((c.year * 1000 + c.yday) as u64 ^ 0x9A1E).f();
    let feast = c.month == 12 && c.day >= 20 || c.month == 1 && c.day <= 6;
    let weather = if feast || dice < snow { Weather::Snow } else if dice < snow + rain { Weather::Rain } else { Weather::Clear };
    Day { year: c.year, month: c.month, mday: c.day, yday: c.yday, weather: asked.unwrap_or(weather) }
}
/// The snowman is the one thing that stays when the village changes. He is built on Christmas afternoon and the thaw
/// starts after Epiphany: 1 is whole, 0 is a hat on the grass, None is before him or after somebody has come for the hat.
fn snowman(day: &Day, c: &Clock) -> Option<f32> {
    let loss = |w: Weather| match w { Weather::Snow => 0.0, Weather::Clear => 0.10, Weather::Rain => 0.45 };
    if day.month == 12 { return if day.mday >= 25 { Some(1.0) } else { None }; }
    if day.month > 3 { return None; }
    let mut left = 1.0 - if day.mday > 6 || day.month > 1 { loss(day.weather) * (c.hour - 4.0).rem_euclid(24.0) / 24.0 } else { 0.0 };
    for yday in 6..day.yday {
        let (month, mday) = if yday < 31 { (1, yday + 1) } else { (2, yday - 30) }; // from March on it never snows enough to matter
        left -= loss(day_of(&Clock { month, day: mday, yday, year: day.year, ..*c }, None).weather);
    }
    if left > -0.25 { Some(left) } else { None }
}
const HAT: C = [0.17, 0.15, 0.20];
const SCARF: C = [0.78, 0.17, 0.16];
/// h hat, d coal, c carrot, s scarf, w snow, x snow in the shade. From whole to nothing.
const SNOWMAN: [(f32, &[&str]); 6] = [
    (0.85, &["..hhh..", ".hhhhh.", "..dwd..", "..wwcc.", "..ssss.", ".wwwws.", ".wwwww.", "wwwwwww", "wwwwwww"]),
    (0.65, &["..hhh..", ".hhhhh.", "..dwd..", "..wwcc.", ".sssss.", ".wwwws.", "wwwwwww"]),
    (0.42, &[".hhh...", "hhhhh..", "..wcc..", ".sssss.", ".wwwws.", "wwwwwww"]),
    (0.20, &[".hhh...", "hhhhhc.", ".sssss.", "wwwwwww"]),
    (0.00, &[".hhh...", "hhhhhc.", "wwwssss"]),
    (-9.0, &[".hhh...", "hhhhhc.", "..sssss"]),
];
/// The colour of the fields when there is no snow on them.
fn grass(yday: i32) -> C {
    let keys = [[0.40, 0.42, 0.29], [0.36, 0.50, 0.25], [0.50, 0.55, 0.28], [0.47, 0.42, 0.25]]; // January, April, July, October
    let at = (yday as f32 - 15.0).rem_euclid(365.0) / 91.25;
    mix(keys[at as usize % 4], keys[(at as usize + 1) % 4], at.fract())
}
#[derive(Clone, Copy)]
struct Clock { hour: f32, month: i32, day: i32, yday: i32, year: i32, unix: i64, rise: f32, set: f32, dusk: f32, summer: bool }
fn clock(offset: i64) -> Clock {
    let unix = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs() as i64 + offset;
    let mut t: Tm = unsafe { std::mem::zeroed() };
    unsafe { localtime_r(&unix, &mut t) };
    let (rise, set, dusk) = sun(t.yday, t.isdst > 0);
    Clock { rise, set, dusk, summer: t.isdst > 0, hour: t.hour as f32 + t.min as f32 / 60.0 + t.sec as f32 / 3600.0, month: t.mon + 1, day: t.mday, yday: t.yday, year: t.year + 1900, unix }
}
/// 0 = new, 0.5 = full.
fn moon_phase(unix: i64) -> f32 { (((unix - 947_182_440) as f64 / 86400.0 / 29.530588853).rem_euclid(1.0)) as f32 }

// ---------- the village ----------
struct Window { x: i32, y: i32, w: i32, h: i32, on: f32, bed: f32, wake: f32, always: bool, nave: bool, hue: C }
impl Window {
    fn lit(&self, c: &Clock) -> bool {
        if self.always { return !(c.rise + 0.9..c.set - 0.9).contains(&c.hour); }
        let new_year = c.month == 1 && c.day == 1;
        let eve = c.month == 12 && (c.day == 24 || c.day == 31);
        let night_of_eve = c.month == 12 && c.day == 25 || new_year;
        if new_year && self.nave { return false; } // no mass that night, only the clock
        if night_of_eve && c.hour < 1.1 { return true; } // midnight: everyone is up, and the lamp waits for those who went out
        let bed = self.bed + if eve { 2.0 } else { 0.0 };
        let past_midnight = if night_of_eve { self.bed + 2.0 - 24.0 } else { self.bed - 24.0 };
        (c.hour >= self.on + c.set - 16.9 && c.hour < bed) || c.hour < past_midnight || (c.hour >= self.wake && c.hour < c.rise + 0.3)
    }
}
struct Flake { x: f32, y: f32, v: f32, sway: f32, near: bool }
struct Puff { x: f32, y: f32, age: f32 }
struct Fox { x: f32, dir: f32, pause: f32 }
/// Someone going to midnight mass. Times are in seconds from midnight, so the walk depends only on the clock.
struct Walker { home: f32, there: f32, back: f32, child: bool, lantern: bool, coat: C }
const COATS: [C; 6] = [[0.50, 0.16, 0.15], [0.20, 0.30, 0.24], [0.42, 0.30, 0.18], [0.30, 0.22, 0.34], [0.55, 0.45, 0.32], [0.16, 0.18, 0.26]];
const PACE: f32 = 0.42; // pixels a second: they are in no hurry
/// Seconds before (-) or after midnight on Christmas Eve, if it is that night.
fn eve(c: &Clock) -> Option<f32> {
    match (c.month, c.day) { (12, 24) if c.hour > 22.0 => Some((c.hour - 24.0) * 3600.0), (12, 25) if c.hour < 2.0 => Some(c.hour * 3600.0), _ => None }
}
/// New Year's night: a lantern goes from door to door. Each house carries it to the next one, then walks home.
struct Visit { from: usize, to: usize, leave: f32, there: f32, back: f32, child: bool, coats: [C; 2] }
const HELLO: f32 = 25.0; // seconds on the doorstep
/// Seconds after midnight on the first of January, until the street lamps go out.
fn new_year(c: &Clock) -> Option<f32> { if c.month == 1 && c.day == 1 && c.hour < 8.4 { Some(c.hour * 3600.0) } else { None } }

const SOLID: u8 = 1;
const SNOW: u8 = 2;

struct World {
    w: i32, h: i32, r: Rng, day: Day,
    mat: Vec<u8>, base: Vec<C>,
    far: Vec<i32>, mid: Vec<i32>, ground: Vec<i32>, path: Vec<i32>,
    stars: Vec<(i32, i32, f32, f32)>,
    windows: Vec<Window>, lamps: Vec<(i32, i32)>, chimneys: Vec<(i32, i32)>, tree_lights: Vec<(i32, i32, C, f32)>,
    lit: Vec<bool>, light: Vec<C>,
    doors: Vec<(i32, i32)>, church: Option<(i32, i32)>, walkers: Vec<Walker>, relay: Vec<Visit>,
    flakes: Vec<Flake>, puffs: Vec<Puff>, prints: Vec<(i32, i32, f32)>, rings: Vec<(i32, i32, f32)>, wet: Vec<f32>, fox: Option<Fox>, fox_wait: f32, t: f32, man: (i32, i32),
}

impl World {
    fn new(w: usize, h: usize, seed: u64, day: Day) -> World {
        let (w, h) = (w as i32, h as i32);
        let mut r = Rng(seed);
        let n = (w * h) as usize;
        let hf = h as f32;
        let (h1, h2, h3, h4) = (Hills::new(&mut r, hf * 0.10, 0.045), Hills::new(&mut r, hf * 0.045, 0.05), Hills::new(&mut r, 1.4, 0.04), Hills::new(&mut r, 1.0, 0.06));
        let line = |hl: &Hills, at: f32| (0..w).map(|x| (hf * at + hl.at(x as f32)) as i32).collect::<Vec<_>>();
        let mut s = World {
            w, h, day, mat: vec![0; n], base: vec![[0.0; 3]; n],
            far: line(&h1, 0.50), mid: line(&h2, 0.64), ground: line(&h3, 0.80), path: line(&h4, 0.92),
            stars: vec![], windows: vec![], lamps: vec![], chimneys: vec![], tree_lights: vec![], lit: vec![], light: vec![[0.0; 3]; n],
            doors: vec![], church: None, walkers: vec![], relay: vec![],
            flakes: vec![], puffs: vec![], prints: vec![], rings: vec![], wet: vec![], fox: None, fox_wait: 25.0, t: 0.0, man: (0, 0), r,
        };
        for _ in 0..(w * h / 90) { let st = (s.r.int(0, w - 1), s.r.int(0, h / 2), s.r.range(0.2, 1.0), s.r.range(0.0, 6.28)); s.stars.push(st); }
        for x in 0..w { for y in s.ground[x as usize]..h {
            // Without snow, grass: a little uneven, in tufts.
            let tuft = 1.0 + 0.07 * (((x * 7 + y * 31) ^ (x / 3 * 13 + y * 5)) % 5 - 2) as f32 / 2.0;
            s.put(x, y, if day.weather == Weather::Snow { [0.80, 0.85, 0.94] } else { mul(grass(day.yday), [tuft; 3]) });
        } }

        // Lay the village out from left to right; the church goes somewhere near the middle.
        let church_at = w as f32 * s.r.range(0.36, 0.60);
        let (mut x, mut church) = (s.r.int(1, 4), h < 36);
        while x < w - 6 {
            if !church && x as f32 >= church_at { x += s.church(x) + s.r.int(2, 4); church = true; continue; }
            let roll = s.r.f();
            if roll < 0.52 && x + 17 < w { x += s.house(x) + s.r.int(1, 4); }
            else if roll < 0.90 { x += s.pine(x) + s.r.int(0, 2); }
            else { s.lamp(x + 1); x += 4; }
        }
        if s.lamps.is_empty() { let lx = w / 3; s.lamp(lx); }
        if !s.windows.is_empty() { let k = s.r.int(0, s.windows.len() as i32 - 1) as usize; s.windows[k].always = true; }
        match day.weather {
            Weather::Snow => for _ in 0..(w * h / 38) { let f = s.flake(true); s.flakes.push(f); },
            Weather::Rain => { for _ in 0..(w * h / 70) { let f = s.flake(true); s.flakes.push(f); } s.puddles(seed); }
            Weather::Clear => {}
        }
        s.households(seed);
        s.neighbours(seed);
        s.man = s.clearing();
        s
    }
    /// Where the snowman stands: the same side every year, but not in front of a door or a lamp.
    fn clearing(&self) -> (i32, i32) {
        let cost = |x: i32| {
            let near = self.doors.iter().filter(|d| (d.0 + 1 - x).abs() < 7).count() + self.lamps.iter().filter(|l| (l.0 - x).abs() < 6).count();
            (x - self.w * 5 / 8).abs() + 60 * near as i32
        };
        let x = (self.w / 4..=self.w * 4 / 5).min_by_key(|x| cost(*x)).unwrap_or(self.w / 2);
        let (g, p) = (self.ground[x as usize], self.path[x as usize]);
        (x, g + ((p - g) * 5 / 9).max(3))
    }
    /// How wet the ground is, from 0.2 (damp grass) to 1 (a puddle). Water lies flat, so the shapes are long.
    fn puddles(&mut self, seed: u64) {
        let mut r = Rng(seed ^ 0x9A1E);
        let (a, b) = (Hills::new(&mut r, 1.0, 0.055), Hills::new(&mut r, 1.0, 0.30));
        self.wet = vec![0.0; (self.w * self.h) as usize];
        for x in 0..self.w { for y in self.ground[x as usize].max(0)..self.h {
            let v = a.at(x as f32 + y as f32 * 3.1) + 0.9 * b.at(y as f32 + 60.0) + 0.02 * (y - self.ground[x as usize]) as f32;
            self.wet[(y * self.w + x) as usize] = 0.2 + 0.8 * ((v - 0.15) * 4.0).clamp(0.0, 1.0);
        } }
    }
    /// Who goes out on Christmas Eve. It has its own dice, so the village itself stays as it was.
    fn households(&mut self, seed: u64) {
        if self.church.is_none() { return; }
        let mut r = Rng(seed ^ 0x1224);
        for k in 0..self.doors.len() {
            if r.f() < 0.15 { continue; } // somebody has to watch the fire
            let home = self.doors[k].0 as f32 + 0.5;
            let (n, there, back) = (r.int(1, 4), r.range(-1500.0, -330.0), 2700.0 + r.range(0.0, 260.0));
            for i in 0..n {
                let lag = i as f32 * r.range(9.0, 13.0);
                self.walkers.push(Walker { home, there: there + lag, back: back + lag, child: i > 0 && r.f() < 0.5, lantern: i == 0, coat: COATS[r.int(0, 5) as usize] });
            }
        }
    }
    /// Who carries the new year to whom. It starts at one end of the village and stops at the other.
    fn neighbours(&mut self, seed: u64) {
        let mut r = Rng(seed ^ 0x0101);
        let mut order: Vec<usize> = (0..self.doors.len()).collect();
        if r.f() < 0.5 { order.reverse(); }
        let mut leave = HELLO;
        for p in order.windows(2) {
            let there = leave + (self.doors[p[1]].0 - self.doors[p[0]].0).abs() as f32 / PACE;
            let coats = [COATS[r.int(0, 5) as usize], COATS[r.int(0, 5) as usize]];
            self.relay.push(Visit { from: p[0], to: p[1], leave, there, back: there + HELLO + 9.0, child: r.f() < 0.4, coats });
            leave = there + HELLO;
        }
    }
    /// When each door gets its light, in seconds after midnight.
    fn doorsteps(&self) -> Vec<f32> {
        let mut at = vec![0.0; self.doors.len()];
        for v in &self.relay { at[v.to] = v.there; }
        at
    }
    fn i(&self, x: i32, y: i32) -> Option<usize> { if x >= 0 && y >= 0 && x < self.w && y < self.h { Some((y * self.w + x) as usize) } else { None } }
    fn put(&mut self, x: i32, y: i32, c: C) { if let Some(i) = self.i(x, y) { self.mat[i] = SOLID; self.base[i] = c; } }
    fn rect(&mut self, x: i32, y: i32, w: i32, h: i32, c: C) {
        for yy in y..y + h { for xx in x..x + w { let k = 1.0 + 0.05 * ((xx * 7 + yy * 13) % 5 - 2) as f32 / 2.0; self.put(xx, yy, [c[0] * k, c[1] * k, c[2] * k]); } }
    }
    fn floor(&self, x: i32, w: i32) -> i32 { (x..x + w).filter(|v| *v >= 0 && *v < self.w).map(|v| self.ground[v as usize]).max().unwrap_or(self.h) }
    fn window(&mut self, x: i32, y: i32, w: i32, h: i32) {
        let hues = [[1.0, 0.74, 0.36], [1.0, 0.66, 0.28], [1.0, 0.82, 0.52]];
        let win = Window { x, y, w, h, on: self.r.range(16.2, 18.2), bed: self.r.range(21.2, 24.8), wake: self.r.range(6.2, 8.4), always: false, nave: false, hue: hues[self.r.int(0, 2) as usize] };
        self.windows.push(win);
    }
    fn house(&mut self, x: i32) -> i32 {
        let walls = [[0.62, 0.42, 0.33], [0.70, 0.62, 0.52], [0.50, 0.36, 0.30], [0.58, 0.55, 0.56], [0.66, 0.50, 0.38]];
        let roofs = [[0.36, 0.20, 0.19], [0.27, 0.26, 0.33], [0.40, 0.25, 0.18]];
        let (wall, roof) = (walls[self.r.int(0, 4) as usize], roofs[self.r.int(0, 2) as usize]);
        let (w, floors) = (self.r.int(5, 7) * 2 + 1, if self.h > 56 { self.r.int(1, 2) } else { 1 });
        let (wh, gy) = (floors * 5 + 1, self.floor(x, w));
        let (top, cx) = (gy - wh, x + w / 2);
        self.rect(x + 1, top, w - 2, wh, wall);
        let rh = w / 2 * 3 / 4 + 1;
        let ch = if self.r.f() < 0.5 { cx - w / 4 } else { cx + w / 4 };
        self.rect(ch, top - rh + 1, 2, rh, [0.42, 0.28, 0.25]);
        self.chimneys.push((ch, top - rh));
        for k in 0..rh { let half = ((k + 1) * (w / 2 + 1) / rh).min(w / 2); self.rect(cx - half, top - rh + k, half * 2 + 1, 1, roof); }
        let door = self.r.int(0, 1) == 0;
        for f in 0..floors {
            let y = top + 1 + f * 5;
            let mut wx = x + 3;
            while wx + 2 <= x + w - 3 {
                let is_door = f == floors - 1 && ((door && wx == x + 3) || (!door && wx + 4 + 2 > x + w - 3));
                if is_door { self.rect(wx, y + 1, 2, 4, [0.30, 0.17, 0.13]); self.doors.push((wx, y + 1)); } else { self.window(wx, y + 1, 2, 2); }
                wx += 4;
            }
        }
        w
    }
    fn church(&mut self, x: i32) -> i32 {
        let stone = [0.60, 0.58, 0.60];
        let (tw, nave) = (7, 15);
        let gy = self.floor(x, tw + nave);
        let th = (self.h as f32 * 0.24) as i32;
        self.rect(x + tw, gy - 8, nave, 8, stone);
        for k in 0..6 { self.rect(x + tw, gy - 14 + k, nave - 5 + k, 1, [0.27, 0.27, 0.35]); }
        self.rect(x, gy - th, tw, th, [0.66, 0.64, 0.65]);
        let sh = th * 2 / 3;
        for k in 0..sh { let half = k * (tw / 2 + 1) / sh; self.rect(x + tw / 2 - half, gy - th - sh + k, half * 2 + 1, 1, [0.25, 0.27, 0.36]); }
        let tip = gy - th - sh;
        for k in 1..4 { self.put(x + tw / 2, tip - k, [0.75, 0.62, 0.30]); }
        self.put(x + tw / 2 - 1, tip - 2, [0.75, 0.62, 0.30]); self.put(x + tw / 2 + 1, tip - 2, [0.75, 0.62, 0.30]);
        self.window(x + 2, gy - th + 2, 3, 3); // the clock face
        for k in 0..3 { self.window(x + tw + 2 + k * 4, gy - 6, 2, 4); }
        self.rect(x + 2, gy - 4, 3, 4, [0.30, 0.18, 0.14]);
        self.church = Some((x + 2, gy - 4));
        let stained = [[1.0, 0.45, 0.35], [0.55, 0.70, 1.0], [1.0, 0.75, 0.35]];
        let n = self.windows.len();
        for k in 0..4 { let w = &mut self.windows[n - 4 + k]; w.bed = 23.9; w.nave = k > 0; w.hue = if k == 0 { [1.0, 0.86, 0.60] } else { stained[k - 1] }; }
        tw + nave
    }
    fn pine(&mut self, x: i32) -> i32 {
        let h = self.r.int(9, (self.h / 5).max(11));
        let half = h * 2 / 5;
        let (cx, gy) = (x + half, self.floor(x, half * 2 + 1));
        let green = [self.r.range(0.10, 0.17), self.r.range(0.27, 0.36), self.r.range(0.20, 0.27)];
        self.rect(cx, gy - 2, 1, 2, [0.28, 0.18, 0.13]);
        let festive = self.r.f() < 0.22;
        for k in 0..h - 1 {
            let tier = k % 4; // each tier flares, then steps back in
            let hw = (k * half / h + if tier == 3 { 1 } else { 0 }).min(half);
            self.rect(cx - hw, gy - 1 - h + k, hw * 2 + 1, 1, if tier == 0 { mul(green, [0.75; 3]) } else { green });
            if festive && k > 1 && k % 2 == 0 {
                let cs = [[1.0, 0.25, 0.2], [1.0, 0.8, 0.3], [0.35, 0.6, 1.0], [0.4, 1.0, 0.45]];
                let l = (cx + self.r.int(-hw, hw), gy - 1 - h + k, cs[self.r.int(0, 3) as usize], self.r.range(0.0, 6.28)); self.tree_lights.push(l);
            }
        }
        if festive { self.tree_lights.push((cx, gy - 2 - h, [1.0, 0.9, 0.5], 0.0)); }
        half * 2 + 1
    }
    fn lamp(&mut self, x: i32) {
        let gy = self.floor(x, 1);
        for y in gy - 8..gy { self.put(x, y, [0.20, 0.20, 0.24]); }
        self.put(x - 1, gy - 9, [0.20, 0.20, 0.24]); self.put(x, gy - 9, [0.20, 0.20, 0.24]); self.put(x + 1, gy - 9, [0.20, 0.20, 0.24]);
        self.lamps.push((x, gy - 8));
    }
    fn flake(&mut self, anywhere: bool) -> Flake {
        let near = self.r.f() < 0.25;
        if self.day.weather == Weather::Rain { // `sway` is how far down the ground it lands
            let v = if near { self.r.range(2.3, 2.9) } else { self.r.range(1.5, 2.1) };
            return Flake { x: self.r.range(-10.0, self.w as f32 + 10.0), y: if anywhere { self.r.range(-2.0, self.h as f32) } else { self.r.range(-8.0, -1.0) }, v, sway: if near { self.r.range(0.4, 1.0) } else { self.r.range(0.0, 0.7) }, near };
        }
        Flake { x: self.r.range(-10.0, self.w as f32 + 10.0), y: if anywhere { self.r.range(-2.0, self.h as f32) } else { -1.0 }, v: if near { self.r.range(0.42, 0.62) } else { self.r.range(0.18, 0.36) }, sway: self.r.range(0.0, 6.28), near }
    }

    // Light only changes when somebody flips a switch, so it is baked and reused.
    fn relight(&mut self, c: &Clock) {
        let mut now: Vec<bool> = self.windows.iter().map(|w| w.lit(c)).collect();
        let steps = self.doorsteps();
        for at in &steps { now.push(new_year(c).map_or(false, |s| s >= *at)); }
        now.push(!(c.rise - 0.2..c.set - 0.3).contains(&c.hour));
        if now == self.lit { return; }
        let mut src: Vec<(f32, f32, C, f32, f32)> = vec![];
        for (w, on) in self.windows.iter().zip(&now) { if *on { src.push((w.x as f32 + w.w as f32 / 2.0 - 0.5, w.y as f32 + w.h as f32 / 2.0, w.hue, 0.20, 9.0)); } }
        if now[now.len() - 1] { for l in &self.lamps { src.push((l.0 as f32, l.1 as f32, [1.0, 0.72, 0.36], 0.42, 18.0)); } }
        self.light.iter_mut().for_each(|v| *v = [0.0; 3]);
        for (sx, sy, hue, power, reach) in src {
            for y in (sy - reach) as i32..=(sy + reach) as i32 { for x in (sx - reach) as i32..=(sx + reach) as i32 {
                let d = ((x as f32 - sx).powi(2) + (y as f32 - sy).powi(2)).sqrt() / reach;
                if d < 1.0 { if let Some(i) = self.i(x, y) { self.light[i] = add(self.light[i], hue, power * (1.0 - d).powi(2)); } }
            } }
        }
        self.lit = now;
    }

    fn settle(&mut self, mut x: i32, mut y: i32) {
        // Slide while a neighbour is clearly lower, then stay if the pile is not too deep.
        for _ in 0..self.h {
            let free = |s: &World, a: i32, b: i32| s.i(a, b).map_or(false, |i| s.mat[i] == 0);
            let d = if self.r.f() < 0.5 { 1 } else { -1 };
            if free(self, x, y + 1) { y += 1; continue; }
            let slope = |s: &World, d: i32| free(s, x + d, y) && free(s, x + d, y + 1) && free(s, x + d, y + 2);
            if slope(self, d) { x += d; y += 1; } else if slope(self, -d) { x -= d; y += 1; } else { break; }
        }
        let Some(i) = self.i(x, y) else { return };
        if self.mat[i] != 0 { return; }
        let mut depth = 0;
        while self.i(x, y + 1 + depth).map_or(false, |j| self.mat[j] == SNOW) { depth += 1; }
        let on_ground = self.i(x, y + 1 + depth).is_some() && y + 1 + depth >= self.ground[x as usize];
        if depth < if on_ground { 4 } else { 2 } { self.mat[i] = SNOW; }
    }

    fn step(&mut self) {
        self.t += 0.05;
        let wind = 0.10 * (self.t * 0.11).sin() + 0.07 * (self.t * 0.043 + 1.0).sin();
        if self.day.weather == Weather::Rain { self.pour(wind); }
        for k in 0..if self.day.weather == Weather::Snow { self.flakes.len() } else { 0 } {
            let f = &mut self.flakes[k];
            f.y += f.v;
            f.x += wind * if f.near { 1.7 } else { 1.0 } + 0.09 * (self.t * 1.3 + f.sway).sin();
            let (x, y, near, fx) = (f.x.round() as i32, f.y.round() as i32, f.near, f.x);
            let hit = !near && self.i(x, y).map_or(false, |i| self.mat[i] != 0);
            if hit && y > 0 { self.settle(x, y - 1); }
            if hit || y >= self.h || fx < -12.0 || fx > self.w as f32 + 12.0 { self.flakes[k] = self.flake(false); }
        }
        // A little of it blows away again, so the drifts never quite sit still.
        for _ in 0..(self.w * self.h / 2500 + 1) {
            let (x, y) = (self.r.int(0, self.w - 1), self.r.int(1, self.h - 1));
            let (i, up) = ((y * self.w + x) as usize, ((y - 1) * self.w + x) as usize);
            if self.mat[i] == SNOW && self.mat[up] == 0 && self.r.f() < 0.25 { self.mat[i] = 0; }
        }
        let fires = !(5..=9).contains(&self.day.month);
        for k in 0..self.chimneys.len() {
            if self.r.f() < 0.10 && fires { let c = self.chimneys[k]; let p = Puff { x: c.0 as f32 + self.r.range(0.0, 1.0), y: c.1 as f32, age: 0.0 }; self.puffs.push(p); }
        }
        for p in &mut self.puffs { p.age += 0.011; p.y -= 0.13; p.x += wind * 1.2 + 0.05 * (p.y * 0.5 + self.t).sin(); }
        self.puffs.retain(|p| p.age < 1.0);
        for p in &mut self.prints { p.2 -= 0.0012; }
        self.prints.retain(|p| p.2 > 0.0);
        self.walk_fox();
    }
    fn pour(&mut self, wind: f32) {
        for k in 0..self.flakes.len() {
            let f = &mut self.flakes[k];
            f.y += f.v;
            f.x += (wind * 1.2 + 0.12) * f.v;
            let (x, y, near, deep) = (f.x.round() as i32, f.y.round() as i32, f.near, f.sway);
            let g = if x >= 0 && x < self.w { self.ground[x as usize] } else { self.h };
            let floor = g + ((self.h - g) as f32 * deep) as i32;
            let roof = !near && y < g && self.i(x, y).map_or(false, |i| self.mat[i] != 0);
            if !roof && y < floor { continue; }
            if x >= 0 && x < self.w && self.r.f() < 0.5 { let at = if roof { y - 1 } else { floor.min(self.h - 1) }; self.rings.push((x, at, if roof { 0.35 } else { 1.0 })); }
            self.flakes[k] = self.flake(false);
        }
        for p in &mut self.rings { p.2 -= 0.14; }
        self.rings.retain(|p| p.2 > 0.0);
    }
    fn walk_fox(&mut self) {
        let Some(mut f) = self.fox.take() else {
            self.fox_wait -= 0.05;
            if self.fox_wait < 0.0 {
                let right = self.r.f() < 0.5;
                self.fox = Some(Fox { x: if right { -8.0 } else { self.w as f32 + 8.0 }, dir: if right { 1.0 } else { -1.0 }, pause: 0.0 });
            }
            return;
        };
        if f.pause > 0.0 { f.pause -= 0.05; }
        else {
            let before = f.x as i32;
            f.x += f.dir * 0.27;
            let x = f.x as i32;
            if x != before && x % 3 == 0 && x >= 0 && x < self.w && self.day.weather == Weather::Snow { let y = self.path[x as usize] + (x / 3) % 2; self.prints.push((x, y, 1.0)); }
            if self.r.f() < 0.004 { f.pause = self.r.range(1.5, 4.0); } // stops, listens
        }
        if f.x < -9.0 || f.x > self.w as f32 + 9.0 { self.fox_wait = self.r.range(60.0, 180.0); } else { self.fox = Some(f); }
    }

    fn render(&mut self, c: &Clock) -> Vec<C> {
        self.relight(c);
        let (w, h, sky) = (self.w, self.h, if self.day.weather == Weather::Rain { overcast(sky_at(c)) } else { sky_at(c) });
        let (white, field) = (self.day.weather == Weather::Snow, grass(self.day.yday));
        let mut px = vec![[0.0; 3]; (w * h) as usize];
        let horizon = h as f32 * 0.66;
        for y in 0..h { let col = mix(sky.top, sky.low, (y as f32 / horizon).powf(1.5)); for x in 0..w { px[(y * w + x) as usize] = col; } }
        for &(x, y, b, p) in &self.stars { let i = (y * w + x) as usize; px[i] = add(px[i], [0.8, 0.85, 1.0], sky.stars * b * (0.55 + 0.35 * (self.t * 0.9 + p).sin())); }
        if self.day.weather != Weather::Rain { self.moon(c, &sky, &mut px); }
        for x in 0..w {
            let xi = x as usize;
            for y in self.far[xi].max(0)..h {
                let d = y - self.far[xi];
                let cap = d < 3 + (x * 5 % 4) && self.far[xi] < h / 2 + 2;
                let c0 = if !white { mix(field, [0.36, 0.44, 0.54], 0.55) } else if cap { [0.72, 0.78, 0.90] } else { [0.38, 0.44, 0.58] };
                px[(y * w + x) as usize] = mix(mul(c0, sky.amb), sky.low, 0.42);
            }
            for y in (self.mid[xi] - [0, 2, 1, 3, 0, 1][xi % 6]).max(0)..h { px[(y * w + x) as usize] = mix(mul(if white { [0.24, 0.33, 0.38] } else { mix(field, [0.16, 0.30, 0.26], 0.65) }, sky.amb), sky.low, 0.20); }
        }
        for i in 0..px.len() {
            if self.mat[i] == 0 { px[i] = add(px[i], self.light[i], 0.30); continue; }
            let base = if self.mat[i] == SNOW { [0.95, 0.97, 1.0] } else { self.base[i] };
            px[i] = mul(base, add(sky.amb, self.light[i], 1.5));
        }
        // The near field gets a slow gradient so it reads as ground, not as a wall.
        for x in 0..w { let g = self.ground[x as usize]; for y in g.max(0)..h { let i = (y * w + x) as usize; if self.mat[i] == SOLID { let k = 1.0 - 0.20 * (y - g) as f32 / (h - g).max(1) as f32; px[i] = mul(px[i], [k * 0.97, k * 0.98, k]); } } }
        for (k, win) in self.windows.iter().enumerate() {
            let flick = 0.95 + 0.05 * (self.t * 2.1 + k as f32 * 1.7).sin();
            for y in win.y..win.y + win.h { for x in win.x..win.x + win.w { if let Some(i) = self.i(x, y) { px[i] = if self.lit[k] { mul(win.hue, [flick; 3]) } else { mul([0.20, 0.24, 0.32], sky.amb) }; } } }
        }
        let lamps_on = self.lit[self.lit.len() - 1];
        for &(x, y) in &self.lamps { if let Some(i) = self.i(x, y) { px[i] = if lamps_on { [1.0, 0.90, 0.62] } else { [0.5, 0.5, 0.5] }; } }
        let trimmed = self.day.month == 12 || self.day.month == 1 && self.day.mday <= 10;
        if lamps_on && trimmed { for &(x, y, col, p) in &self.tree_lights { if let Some(i) = self.i(x, y) { if self.mat[i] != SNOW { px[i] = mix(px[i], col, 0.55 + 0.45 * (self.t * 1.6 + p).sin()); } } } }
        for p in &self.puffs {
            let (rad, a) = (0.6 + p.age * 1.9, 0.30 * (1.0 - p.age));
            for y in (p.y - rad) as i32..=(p.y + rad) as i32 { for x in (p.x - rad) as i32..=(p.x + rad) as i32 { if let Some(i) = self.i(x, y) { px[i] = mix(px[i], mul([0.80, 0.80, 0.86], add(sky.amb, [0.1; 3], 1.0)), a); } } }
        }
        for &(x, y, a) in &self.prints { if let Some(i) = self.i(x, y) { px[i] = mul(px[i], [1.0 - 0.38 * a, 1.0 - 0.34 * a, 1.0 - 0.24 * a]); } }
        for (k, d) in self.doors.iter().enumerate() { if self.lit[self.windows.len() + k] {
            let (x, y) = (d.0 + 2, self.ground[(d.0 + 2).min(self.w - 1) as usize]);
            self.glow(&mut px, x, y, 8, 0.70 + 0.05 * (self.t * 1.7 + x as f32).sin());
            if let Some(i) = self.i(x, y) { px[i] = [1.0, 0.88, 0.55]; }
        } }
        if let Some(s) = eve(c) { self.draw_mass(s, &sky, &mut px); }
        if let Some(s) = new_year(c) { self.draw_relay(s, &sky, &mut px); }
        if !self.wet.is_empty() { self.mirror(&sky, &mut px); }
        if let Some(left) = snowman(&self.day, c) {
            let minutes = (c.hour - 15.0 + if c.hour < 4.0 { 24.0 } else { 0.0 }) * 60.0;
            if (self.day.month, self.day.mday) == (12, 25) { self.draw_building(minutes, &sky, &mut px); }
            else { self.draw_snowman(SNOWMAN.iter().find(|s| left > s.0).map_or(&[], |s| s.1), &sky, &mut px); }
        }
        if let Some(f) = &self.fox { self.draw_fox(f, &sky, &mut px); }
        if self.day.weather == Weather::Rain { self.draw_rain(&sky, &mut px); return px; }
        for f in &self.flakes { if let Some(i) = self.i(f.x.round() as i32, f.y.round() as i32) {
            let glow = add(add(sky.amb, [0.12; 3], 1.0), self.light[i], 1.2);
            px[i] = mix(px[i], glow, if f.near { 0.92 } else { 0.55 });
        } }
        px
    }
    /// Wet ground shows what stands on it a second time, upside down, longer and less sure of itself.
    fn mirror(&self, sky: &Sky, px: &mut [C]) {
        let up = px.to_vec();
        for x in 0..self.w {
            let g = self.ground[x as usize];
            for y in g.max(0)..self.h {
                let (i, d) = ((y * self.w + x) as usize, y - g);
                let sway = (0.05 * d as f32 + 0.4) * (y as f32 * 1.9 + self.t * 1.6 + (x as f32 * 0.13).sin()).sin();
                let sx = (x as f32 + sway).round().clamp(0.0, (self.w - 1) as f32) as i32;
                let look = |d: i32| self.i(sx, g - 1 - d).map_or(sky.top, |j| up[j]);
                let seen = look(d * 4 / 5);
                // A light runs down towards whoever is looking: keep the brightest thing just below it.
                let (mut lamp, mut best) = (seen, 0.0);
                for k in 0..=d / 2 { let c = look(d * 4 / 5 - k); let v = (c[0] - 0.55).max(c[2] - c[0] - 0.2).max(0.0) * (1.0 - k as f32 / (d / 2 + 1) as f32); if v > best { best = v; lamp = c; } }
                let wet = self.wet[i];
                px[i] = mix(mul(px[i], [0.80, 0.82, 0.86]), mul(seen, [0.86, 0.88, 0.92]), wet * 0.72);
                px[i] = mix(px[i], lamp, best * (1.0 - sky.amb[0]) * (0.9 + 1.1 * wet));
            }
        }
    }
    fn draw_rain(&self, sky: &Sky, px: &mut [C]) {
        let wind = 0.10 * (self.t * 0.11).sin() + 0.07 * (self.t * 0.043 + 1.0).sin();
        for &(x, y, a) in &self.rings { for (dx, k) in [(-1, 0.6), (0, 0.25), (1, 0.6)] { if let Some(i) = self.i(x + dx, y) { px[i] = add(px[i], add(sky.amb, self.light[i], 1.2), 0.28 * a * k); } } }
        for f in &self.flakes {
            let (long, a) = if f.near { (5, 0.30) } else { (3, 0.17) };
            for k in 0..long { if let Some(i) = self.i((f.x - k as f32 * (wind * 1.2 + 0.12)).round() as i32, f.y.round() as i32 - k) {
                let glow = add(add(mul(sky.amb, [0.95, 1.0, 1.08]), [0.06; 3], 1.0), self.light[i], 2.2);
                px[i] = mix(px[i], glow, a * (1.0 - k as f32 / (long + 1) as f32) + 0.5 * self.light[i][0].min(0.5));
            } }
        }
    }
    fn moon(&self, c: &Clock, sky: &Sky, px: &mut [C]) {
        let ph = moon_phase(c.unix);
        let mut d = c.hour - if c.summer { 1.0 } else { 0.0 } - (12.0 + ph * 24.0); // a full moon is highest at midnight
        d = (d + 36.0).rem_euclid(24.0) - 12.0;
        if d.abs() > 7.5 { return; }
        let (mx, my) = (self.w as f32 * (0.5 + d / 17.0), self.h as f32 * (0.13 + 0.30 * (d / 7.5).powi(2)));
        let rad = (self.h as f32 / 17.0).clamp(2.5, 6.0);
        let lum = 0.25 + 0.75 * sky.stars;
        let full = (1.0 - (ph * std::f32::consts::TAU).cos()) / 2.0;
        for y in 0..self.h { for x in 0..self.w {
            let (dx, dy) = ((x as f32 - mx) / rad, (y as f32 - my) / rad);
            let r2 = dx * dx + dy * dy;
            if r2 > 40.0 { continue; }
            let i = (y * self.w + x) as usize;
            px[i] = add(px[i], [0.55, 0.62, 0.80], 0.16 * full * lum * (1.0 - r2 / 40.0).powi(3));
            if r2 <= 1.0 {
                let z = (1.0 - r2).sqrt();
                let a = ph * std::f32::consts::TAU;
                let sun = dx * a.sin() - z * a.cos(); // which side of the ball is lit
                let sea = |a: f32, b: f32, r: f32| (dx - a).powi(2) + (dy - b).powi(2) < r * r;
                let mare = if sea(-0.35, -0.30, 0.34) || sea(0.25, -0.38, 0.22) || sea(0.42, 0.05, 0.24) || sea(-0.45, 0.25, 0.20) { 0.86 } else { 1.0 };
                px[i] = mix(px[i], [0.98 * mare, 0.96 * mare, 0.88 * mare], (sun * 5.0 + 0.5).clamp(0.04, 1.0) * lum);
            }
        } }
    }
    fn feet(&self, x: f32) -> i32 { self.ground[(x as i32).clamp(0, self.w - 1) as usize] + 2 }
    fn glow(&self, px: &mut [C], gx: i32, gy: i32, reach: i32, power: f32) {
        for y in gy - reach..=gy + reach { for x in gx - reach..=gx + reach { if let Some(i) = self.i(x, y) {
            let d = (((x - gx).pow(2) + (y - gy).pow(2)) as f32).sqrt() / reach as f32;
            if d < 1.0 { let v = 0.25 + 1.1 * (px[i][0] + px[i][1] + px[i][2]) / 3.0; px[i] = mix(px[i], [v, v * 0.66, v * 0.34], (power * (1.0 - d).powf(1.6)).min(0.85)); }
        } } }
    }
    /// The steps of one walk of `far` pixels begun at `start`; they fill in again after `life` seconds.
    fn steps(&self, worn: &mut [f32], from: f32, dir: f32, far: f32, start: f32, s: f32, life: f32) {
        let mut d = 0.0;
        while d < far.min((s - start) * PACE) {
            let a = 1.0 - (s - start - d / PACE) / life;
            let x = from + dir * d;
            if a > 0.0 { if let Some(i) = self.i(x as i32, self.feet(x) + 1 + (d as i32 / 3) % 2) { worn[i] = worn[i].max(a); } }
            d += 3.0;
        }
    }
    fn tread(px: &mut [C], worn: &[f32]) { for (v, a) in px.iter_mut().zip(worn) { if *a > 0.0 { *v = mul(*v, [1.0 - 0.34 * a, 1.0 - 0.30 * a, 1.0 - 0.20 * a]); } } }
    /// `gone` is how far they have walked, for the legs; `flicker` is there if they hold the lantern.
    fn person(&self, px: &mut [C], sky: &Sky, x: f32, dir: f32, gone: f32, child: bool, coat: C, flicker: Option<f32>) { self.person_at(px, sky, x, self.feet(x), dir, gone, child, coat, flicker) }
    fn person_at(&self, px: &mut [C], sky: &Sky, x: f32, y: i32, dir: f32, gone: f32, child: bool, coat: C, flicker: Option<f32>) {
        let (xi, step) = (x as i32, (gone / 1.5) as i32 % 2);
        let up = if child { 1 } else { 2 };
        let shade = add(add(sky.amb, [0.30, 0.22, 0.12], 1.0), self.i(xi, y).map_or([0.0; 3], |i| self.light[i]), 1.2);
        let mut dot = |x: i32, y: i32, col: C| if let Some(i) = self.i(x, y) { px[i] = mul(col, shade); };
        for k in 1..=up { dot(xi, y - k, coat); dot(xi + 1, y - k, coat); }
        dot(xi + if dir > 0.0 { 1 } else { 0 }, y - up - 1, [0.88, 0.66, 0.52]);
        dot(xi + if dir > 0.0 { 0 } else { 1 }, y - up - 1, mul(coat, [0.7; 3]));
        dot(xi + step, y, [0.16, 0.13, 0.15]);
        if let Some(p) = flicker {
            let lx = if dir > 0.0 { xi + 3 } else { xi - 2 };
            self.glow(px, lx, y - 1, 11, 0.85 + 0.08 * (self.t * 2.3 + p).sin());
            if let Some(i) = self.i(lx, y - 1) { px[i] = [1.0, 0.88, 0.55]; }
        }
    }
    fn draw_relay(&self, s: f32, sky: &Sky, px: &mut [C]) {
        let mut worn = vec![0.0f32; px.len()];
        let at = |k: usize| self.doors[k].0 as f32 + 0.5;
        for v in &self.relay {
            let (a, b) = (at(v.from), at(v.to));
            let (dir, far) = ((b - a).signum(), (b - a).abs());
            self.steps(&mut worn, a, dir, far, v.leave, s, 14400.0);
            self.steps(&mut worn, b, -dir, far, v.back, s, 14400.0);
        }
        Self::tread(px, &worn);
        // A door is open from the moment the light comes until it has gone on.
        for (k, t) in self.doorsteps().iter().enumerate() {
            if s < t - 4.0 || s > t + HELLO + 12.0 { continue; }
            let (x, y) = self.doors[k];
            for b in y..y + 4 { for a in x..x + 2 { if let Some(i) = self.i(a, b) { px[i] = [1.0, 0.78, 0.44]; } } }
            self.glow(px, x + 1, y + 4, 10, 0.6);
        }
        for v in &self.relay {
            let (a, b) = (at(v.from), at(v.to));
            let (dir, far) = ((b - a).signum(), (b - a).abs());
            let going = s < v.back;
            let gone = if going { ((s - v.leave) * PACE).min(far) } else { far - (s - v.back) * PACE };
            if gone <= 0.0 { continue; } // at home
            let (x, way) = (a + dir * gone, if going { dir } else { -dir });
            let lantern = s < v.there + HELLO; // then the neighbour takes it
            if v.child && gone > 6.0 { self.person(px, sky, x - dir * 5.0, way, gone + 1.0, true, v.coats[1], None); } // behind on the way there, ahead on the way home
            self.person(px, sky, x, way, gone, false, v.coats[0], if lantern { Some(a) } else { None });
        }
    }
    fn draw_mass(&self, s: f32, sky: &Sky, px: &mut [C]) {
        let Some((door, top)) = self.church else { return };
        let goal = door as f32 + 1.0;
        // Their steps stay in the snow for a while. Walking in someone's steps makes them no deeper.
        let mut worn = vec![0.0f32; px.len()];
        for w in &self.walkers {
            let (dir, far) = ((goal - w.home).signum(), (goal - w.home).abs());
            for (from, start, dir) in [(w.home, w.there - far / PACE, dir), (goal, w.back, -dir)] {
                self.steps(&mut worn, from, dir, far, start, s, 1500.0);
            }
        }
        Self::tread(px, &worn);
        if (-1700.0..-200.0).contains(&s) || (2640.0..3060.0).contains(&s) {
            for y in top..top + 4 { for x in door..door + 3 { if let Some(i) = self.i(x, y) { px[i] = [1.0, 0.78, 0.44]; } } }
            self.glow(px, door + 1, top + 4, 12, 0.8);
        }
        for w in &self.walkers {
            let (dir, far) = ((goal - w.home).signum(), (goal - w.home).abs());
            let (x, dir) = if s <= w.there { (goal - dir * (w.there - s) * PACE, dir) } else { (goal - dir * (s - w.back).max(0.0) * PACE, -dir) };
            let gone = (goal - x).abs();
            if gone > far || gone < 0.5 { continue; } // at home, or inside
            self.person(px, sky, x, dir, gone, w.child, w.coat, if w.lantern { Some(w.home) } else { None });
        }
    }
    fn draw_snowman(&self, art: &[&str], sky: &Sky, px: &mut [C]) {
        let (x0, y0) = self.man;
        for k in -3..=4 { if let Some(i) = self.i(x0 + k, y0 + 1) { px[i] = mul(px[i], [0.84, 0.87, 0.93]); } } // his shadow
        for (r, row) in art.iter().enumerate() { for (k, ch) in row.bytes().enumerate() {
            let col = match ch { b'w' => mix([1.0; 3], [0.70, 0.77, 0.92], (k as f32 - 2.0) / 4.0), b'x' => [0.66, 0.73, 0.90], b'h' => HAT, b'd' => [0.12, 0.11, 0.14], b'c' => [0.98, 0.50, 0.12], b's' => SCARF, _ => continue };
            if let Some(i) = self.i(x0 + k as i32 - 3, y0 + 1 - art.len() as i32 + r as i32) { px[i] = mul(col, add(add(sky.amb, [0.10; 3], 1.0), self.light[i], 1.2)); }
        } }
    }
    /// Christmas afternoon, `m` minutes after three: three children, three snowballs. The smallest goes home for the hat.
    fn draw_building(&self, m: f32, sky: &Sky, px: &mut [C]) {
        if m < 0.0 { return; }
        let (cx, cy) = self.man;
        let mx = cx as f32;
        // Where something is on its way through (minute, place) pairs, and which way it is going.
        let along = |keys: &[(f32, f32)]| -> (f32, f32) {
            for p in keys.windows(2) { if m < p[1].0 { let k = ((m - p[0].0) / (p[1].0 - p[0].0)).clamp(0.0, 1.0); return (p[0].1 + (p[1].1 - p[0].1) * k, p[1].1 - p[0].1); } }
            (keys[keys.len() - 1].1, 0.0)
        };
        let mut homes: Vec<f32> = self.doors.iter().map(|d| d.0 as f32 + 0.5).collect();
        homes.sort_by(|a, b| (a - mx).abs().total_cmp(&(b - mx).abs()));
        let home = |k: usize| homes.get(k).or(homes.last()).copied().unwrap_or(-9.0);
        let trip = |k: usize| (home(k) - mx).abs() / PACE / 60.0; // minutes
        let hat = 50.0 + 2.0 * trip(0); // when the smallest is back with it
        let end = (hat + 14.0).max(78.0);
        // What has been rolled up leaves a bare lane, until it has snowed on it for a few hours.
        let bare = (1.0 - (m - 45.0).max(0.0) / 240.0).max(0.0);
        let first = [(4.0, mx - 30.0), (11.0, mx + 24.0), (11.5, mx + 24.0), (18.0, mx)];
        let second = [(19.0, mx + 34.0), (25.0, mx + 12.0), (25.5, mx + 12.0), (31.0, mx + 30.0), (31.5, mx + 30.0), (38.0, mx + 5.0)];
        let third = [(40.0, mx - 20.0), (46.0, mx - 5.0)];
        for (keys, lane) in [(&first[..], 0), (&second[..], -1), (&third[..], 0)] {
            if m < keys[0].0 { continue; }
            let (mut a, mut b) = (along(keys).0, along(keys).0);
            for k in keys { if k.0 <= m { a = a.min(k.1); b = b.max(k.1); } }
            for x in a as i32..=b as i32 { if let Some(i) = self.i(x, cy + lane) { px[i] = mul(px[i], mix([1.0; 3], [0.80, 0.84, 0.90], bare)); } }
        }
        let full = SNOWMAN[0].1;
        let plain: [&str; 7] = ["..www..", "..www..", "..xxx..", ".wwwww.", ".xxxxx.", "wwwwwww", "wwwwwww"];
        if m >= hat { self.draw_snowman(full, sky, px); } else if m >= 47.0 { self.draw_snowman(&plain, sky, px); } else if m >= 39.0 { self.draw_snowman(&plain[3..], sky, px); } else if m >= 18.0 { self.draw_snowman(&[".wwwww.", "wwwwwww", "wwwwwww"], sky, px); }
        // A ball `n` pixels wide, with its corners off once it is big enough to be round.
        let ball = |px: &mut [C], x: f32, y: i32, n: i32| for b in 0..n { for a in 0..n {
            if n > 3 && (a == 0 || a == n - 1) && (b == 0 || b == n - 1) { continue; }
            if let Some(i) = self.i(x as i32 + a - n / 2, y - b) { px[i] = mul(mix([1.0; 3], [0.70, 0.77, 0.92], a as f32 / n as f32), add(add(sky.amb, [0.10; 3], 1.0), self.light[i], 1.2)); }
        } };
        for (keys, from, to, lane) in [(&first[..], 2.0, 5.9, 0), (&second[..], 2.0, 4.9, -1), (&third[..], 2.0, 3.9, 0)] {
            let (start, stop) = (keys[0].0, keys[keys.len() - 1].0);
            if m >= start && m < stop + if stop == 18.0 { 0.0 } else { 1.0 } { ball(px, along(keys).0, cy + lane, (from + (to - from) * ((m - start) / (stop - start)).min(1.0)) as i32); }
        }
        if homes.is_empty() { return; }
        let day = |k: usize, mid: &[(f32, f32)]| {
            let mut v = vec![(0.3 * k as f32, home(k)), (0.3 * k as f32 + trip(k), mid[0].1)];
            v.extend(mid.iter().filter(|p| p.0 > v[1].0 + 0.1).copied().collect::<Vec<_>>());
            let last = v[v.len() - 1].1;
            v.extend([(end + 0.4 * k as f32, last), (end + 0.4 * k as f32 + (home(k) - last).abs() / PACE / 60.0, home(k))]);
            v
        };
        let small = day(0, &[(3.9, mx - 9.0), (38.8, mx - 9.0), (39.8, mx - 23.0), (46.0, mx - 8.0), (47.0, mx - 5.0), (48.0, mx - 5.0), (48.0 + trip(0), home(0)), (49.0 + trip(0), home(0)), (hat - 0.6, mx - 5.0), (hat + 6.0, mx - 5.0), (hat + 6.5, mx - 9.0)]);
        let pusher = day(1, &[(4.0, mx - 34.0), (11.0, mx + 20.0), (11.5, mx + 28.0), (18.0, mx + 4.0), (18.6, mx + 13.0), (hat + 1.0, mx + 13.0), (hat + 1.6, mx + 5.0)]);
        let other = day(2, &[(4.0, mx + 9.0), (17.0, mx + 9.0), (19.0, mx + 37.0), (25.0, mx + 15.0), (25.5, mx + 8.0), (31.0, mx + 26.0), (31.5, mx + 33.0), (38.0, mx + 8.0), (hat + 3.0, mx + 8.0), (hat + 5.0, mx + 22.0), (hat + 8.0, mx + 9.0)]);
        for (k, keys, coat, lane) in [(2, &other, COATS[4], -1), (1, &pusher, COATS[1], 0), (0, &small, COATS[0], 1)] {
            if m < keys[0].0 || m >= keys[keys.len() - 1].0 { continue; }
            let (x, going) = along(keys);
            let out = ((x - home(k)).abs() / 8.0).min(1.0); // from the doorstep down to the field
            let y = self.feet(x) + ((cy + lane - self.feet(x)) as f32 * out) as i32;
            self.person_at(px, sky, x, y, if going != 0.0 { going.signum() } else { (mx - x).signum() }, if going != 0.0 { x.abs() } else { 0.0 }, true, coat, None);
        }
    }
    fn draw_fox(&self, f: &Fox, sky: &Sky, px: &mut [C]) {
        // Facing right: o orange, w white, d dark. Listening: the head comes up.
        let walk = [
            ["..........o.o.", "..........oooo", "oo..oooooooowd", "wooooooooooww.", ".ww.ooooooow..", "....o.o..o.o..", "....d.d..d.d.."],
            ["..........o.o.", "o.........oooo", "wo..oooooooowd", ".oooooooooowww", "..w.ooooooow..", "...o..o..o..o.", "...d...dd...d."],
        ];
        let idle = ["..........o.o.", "..........oooo", "..........oowd", "....oooooooww.", "oooooooooooow.", "wwo.o.o..o.o..", "....d.d..d.d.."];
        let art = if f.pause > 0.0 { &idle } else { &walk[(f.x.abs() * 0.4) as usize % 2] };
        let gy = self.path[(f.x as i32).clamp(0, self.w - 1) as usize];
        for (r, row) in art.iter().enumerate() { for (k, ch) in row.bytes().enumerate() {
            let col = match ch { b'o' => [0.92, 0.45, 0.16], b'w' => [0.95, 0.92, 0.88], b'd' => [0.22, 0.13, 0.12], _ => continue };
            let x = f.x as i32 + if f.dir > 0.0 { k as i32 - 7 } else { 7 - k as i32 };
            if let Some(i) = self.i(x, gy - 6 + r as i32) { px[i] = mul(col, add(add(sky.amb, [0.26, 0.20, 0.10], 1.0), self.light[i], 1.2)); }
        } }
    }
}

// ---------- output ----------
fn rgb(c: C) -> [u8; 3] { c.map(|v| (v.clamp(0.0, 1.0) * 255.0) as u8) }

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let get = |k: &str| args.iter().position(|a| a == k).and_then(|i| args.get(i + 1)).cloned();
    if args.iter().any(|a| a == "-h" || a == "--help") {
        println!("veillee [--seed N] [--at HH:MM] [--date YYYY-MM-DD] [--weather snow|rain|clear] [--fps N] [--wallpaper] [--shot FILE.ppm [--size COLSxROWS] [--steps N]]\n\nA new village every day. q quits.");
        return;
    }
    let now = clock(0);
    let mut offset = 0i64;
    if let Some(at) = get("--at") {
        let mut p = at.split(':').map(|v| v.parse::<f32>().unwrap_or(0.0));
        let want = p.next().unwrap_or(0.0) + p.next().unwrap_or(0.0) / 60.0;
        offset = ((want - now.hour) * 3600.0) as i64;
        if want < 6.0 && now.hour > 12.0 { offset += 86400; } // "00:10" said in the evening means tonight
    }
    if let Some(d) = get("--date") { // YYYY-MM-DD
        let days = |y: i64, m: i64, d: i64| { let (y, m) = if m < 3 { (y - 1, m + 9) } else { (y, m - 3) }; 365 * y + y.div_euclid(4) - y.div_euclid(100) + y.div_euclid(400) + (153 * m + 2) / 5 + d };
        let p: Vec<i64> = d.split('-').filter_map(|v| v.parse().ok()).collect();
        let from = clock(offset);
        if p.len() == 3 { offset += 86400 * (days(p[0], p[1], p[2]) - days(from.year as i64, from.month as i64, from.day as i64)); }
    }
    // The village changes at four in the morning, when nobody is looking.
    let pinned: Option<u64> = get("--seed").and_then(|s| s.parse().ok());
    let seed_of_day = |o: i64| pinned.unwrap_or_else(|| { let c = clock(o - 4 * 3600); (c.year * 1000 + c.yday) as u64 });
    let mut seed = seed_of_day(offset);
    let asked = get("--weather").and_then(|v| match v.as_str() { "snow" => Some(Weather::Snow), "rain" => Some(Weather::Rain), "clear" => Some(Weather::Clear), _ => None });
    let day = |o: i64| day_of(&clock(o - 4 * 3600), asked);
    let wallpaper = args.iter().any(|a| a == "--wallpaper");
    let fps = get("--fps").and_then(|s| s.parse::<u64>().ok()).unwrap_or(20).clamp(1, 20);

    if let Some(path) = get("--shot") {
        let size = get("--size").unwrap_or("180x50".into());
        let (cw, ch) = size.split_once('x').map(|(a, b)| (a.parse().unwrap_or(180), b.parse().unwrap_or(50))).unwrap_or((180, 50));
        let mut world = World::new(cw, ch * 2, seed, day(offset));
        for _ in 0..get("--steps").and_then(|s| s.parse().ok()).unwrap_or(1500) { world.step(); }
        let px = world.render(&clock(offset));
        let mut out = format!("P6\n{} {}\n255\n", cw, ch * 2).into_bytes();
        for p in px { out.extend(rgb(p)); }
        std::fs::write(&path, out).expect("could not write the picture");
        return;
    }

    let stty = |a: &[&str]| { let _ = std::process::Command::new("stty").args(a).status(); };
    unsafe { signal(2, on_signal); signal(15, on_signal); signal(1, on_signal); }
    stty(&["-icanon", "-echo"]);
    if !wallpaper { std::thread::spawn(|| { for b in std::io::stdin().bytes() { match b { Ok(b'q') | Ok(27) | Err(_) => { STOP.store(true, Ordering::Relaxed); break; } _ => {} } } }); }
    let mut out = std::io::stdout();
    let _ = out.write_all(b"\x1b[?1049h\x1b[?25l\x1b[2J");
    let mut size = term_size();
    let fresh = |s: (usize, usize), seed: u64| { let mut w = World::new(s.0, s.1 * 2, seed, day(offset)); for _ in 0..500 { w.step(); } w };
    let mut world = fresh(size, seed);
    let mut frame = 0u64;
    let mut last: Vec<([u8; 3], [u8; 3])> = vec![];
    while !STOP.load(Ordering::Relaxed) {
        let start = Instant::now();
        if term_size() != size { size = term_size(); world = fresh(size, seed); last.clear(); }
        if frame % 200 == 0 && seed_of_day(offset) != seed { seed = seed_of_day(offset); world = fresh(size, seed); }
        frame += 1;
        // On battery the wallpaper holds its breath: one still picture every 30 s, without falling snow or rain.
        let still = wallpaper && on_battery();
        for _ in 0..if still { 600 } else { (20 / fps).max(1) } { world.step(); }
        let flakes = if still { world.rings.clear(); std::mem::take(&mut world.flakes) } else { vec![] };
        let px = world.render(&clock(offset));
        if still { world.flakes = flakes; }
        let (cols, rows) = size;
        let full = last.len() != cols * rows;
        if full { last = vec![([0; 3], [0; 3]); cols * rows]; }
        let mut buf = String::from("\x1b[?2026h");
        let mut pen: Option<([u8; 3], [u8; 3])> = None;
        for r in 0..rows {
            let mut at = false; // is the cursor already here?
            for c in 0..cols {
                let cell = (rgb(px[r * 2 * cols + c]), rgb(px[(r * 2 + 1) * cols + c]));
                if !full && last[r * cols + c] == cell { at = false; continue; }
                last[r * cols + c] = cell;
                if !at { buf += &format!("\x1b[{};{}H", r + 1, c + 1); at = true; }
                if pen != Some(cell) { let (a, b) = cell; buf += &format!("\x1b[38;2;{};{};{};48;2;{};{};{}m", a[0], a[1], a[2], b[0], b[1], b[2]); pen = Some(cell); }
                buf.push('▀');
            }
        }
        buf += "\x1b[?2026l";
        if out.write_all(buf.as_bytes()).and_then(|_| out.flush()).is_err() { break; }
        std::thread::sleep(Duration::from_millis(1000 / fps).saturating_sub(start.elapsed()));
        if still { for _ in 0..60 { if STOP.load(Ordering::Relaxed) || !on_battery() || term_size() != size { break; } std::thread::sleep(Duration::from_millis(500)); } }
    }
    let _ = out.write_all(b"\x1b[0m\x1b[?25h\x1b[?1049l");
    let _ = out.flush();
    stty(&["icanon", "echo"]);
}
