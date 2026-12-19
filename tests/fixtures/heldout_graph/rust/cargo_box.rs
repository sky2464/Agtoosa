// Held-out fixture: not used for tuning parsers.
pub trait Priced {
    fn price(&self) -> u32;
}

pub struct Crate {
    n: u32,
}

impl Crate {
    pub fn new(n: u32) -> Crate {
        Crate { n }
    }
    pub fn weigh(&self) -> u32 {
        self.n
    }
}

impl Priced for Crate {
    fn price(&self) -> u32 {
        1
    }
}

fn ship(c: &Crate) -> u32 {
    let _note = "fn fake_in_string() {}";
    c.price()
}
// fn commented_out() {}
