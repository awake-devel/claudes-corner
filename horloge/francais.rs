// The words: numbers, hours, and the sentence itself. Shared by phrases.rs and horloge.rs.

const VERBS: [&str; 8] = [
    "cette phrase contient", "cette phrase compte", "cette phrase renferme", "cette phrase comporte",
    "cette phrase utilise", "cette phrase emploie", "cette phrase demande", "cette phrase rassemble",
];

fn number(n: usize) -> String {
    const SMALL: [&str; 17] = ["", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix",
        "onze", "douze", "treize", "quatorze", "quinze", "seize"];
    const TENS: [&str; 6] = ["", "dix", "vingt", "trente", "quarante", "cinquante"];
    match (n / 10, n % 10) {
        _ if n < 17 => SMALL[n].into(),
        (t, 0) => TENS[t].into(),
        (t, 1) => format!("{} et un", TENS[t]),
        (t, u) => format!("{}-{}", TENS[t], SMALL[u]),
    }
}

// hours and minutes are feminine: vingt et une heures trente et une
fn feminine(n: usize) -> String {
    let s = number(n);
    if n % 10 == 1 && n != 11 { s + "e" } else { s }
}

fn opening(h: usize, m: usize, verb: usize) -> String {
    let hour = match h {
        0 => "minuit".into(),
        12 => "midi".into(),
        1 => "une heure".into(),
        _ => format!("{} heures", feminine(h)),
    };
    let minute = if m == 0 { String::new() } else { format!(" {}", feminine(m)) };
    format!("Il est {hour}{minute} et {}", VERBS[verb])
}

fn letters(s: &str) -> [usize; 26] {
    let mut c = [0; 26];
    for b in s.bytes() {
        if b.is_ascii_alphabetic() { c[(b.to_ascii_lowercase() - b'a') as usize] += 1; }
    }
    c
}

fn sentence(h: usize, m: usize, verb: usize, c: &[usize; 26]) -> String {
    let mut s = opening(h, m, verb);
    for l in 0..26 {
        s += match l { 0 => " ", 25 => " et ", _ => ", " };
        s += &number(c[l]);
        s.push(' ');
        s.push((b'a' + l as u8) as char);
    }
    s + "."
}

// the only judge: count the letters that are really there
fn is_true(s: &str, c: &[usize; 26]) -> bool { s.is_ascii() && letters(s) == *c }
