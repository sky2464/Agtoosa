// Held-out fixture: not used for tuning parsers.
namespace shop {

struct Bin {
    int count() const { return 1; }
};

class Rack {
public:
    Rack();
    int slots();
};

Rack::Rack() {}

int Rack::slots() { return 2; }

int tally(Bin b) { return b.count(); }

}
// int commented_out() { return 0; }
