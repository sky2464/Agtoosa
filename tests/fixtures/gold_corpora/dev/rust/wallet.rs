// fn commented_out() {}
pub struct Wallet { pub cents: u64 }
pub struct Purse { pub cents: u64 }

impl Wallet {
    pub fn amount(&self) -> u64 { self.cents }
}

impl Purse {
    pub fn amount(&self) -> u64 { self.cents }
}

pub fn spend() -> u64 {
    let s = "fn fake_in_string() {}";
    s.len() as u64
}
