import Combine

protocol Saving {
    func save()
}

enum Ledger {
    static func total() -> Int {
        Ledger.sum()
    }
    static func sum() -> Int { 0 }
}

actor Vault: Saving {
    func save() {
        self.flush()
    }
    func flush() {}
}

func audit(vault: Vault) {
    vault.flush()
    _ = Ledger.total()
}
