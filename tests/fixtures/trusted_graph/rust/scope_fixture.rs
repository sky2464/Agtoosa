// fn commented_out() {}
pub struct Account { id: u32 }

impl Account {
    pub fn balance(&self) -> u32 { self.id }
}

pub fn open_account(id: u32) -> Account {
    let _s = "fn fake_in_string() {}";
    Account { id }
}
