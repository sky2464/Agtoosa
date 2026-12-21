// void commented_out() {}
class Circle {
public:
    int area() { return 3; }
};

class Square {
public:
    int area() { return 4; }
};

int measure(int x) {
    const char* s = "int fake_in_string() {}";
    return x * 2;
}
