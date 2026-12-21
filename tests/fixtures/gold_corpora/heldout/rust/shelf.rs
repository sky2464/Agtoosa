/* fn block_ghost() {} */
pub struct Shelf { pub slots: u32 }
pub struct Rack { pub slots: u32 }

impl Shelf {
    pub fn capacity(&self) -> u32 { self.slots }
}

impl Rack {
    pub fn capacity(&self) -> u32 { self.slots }
}

pub fn restock() -> u32 {
    let s = "fn quoted_ghost() {}";
    s.len() as u32
}
