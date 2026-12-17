// void commented_out() {}
class Widget {
public:
    int size() { return 1; }
};

int compute(int x) {
    const char* s = "int fake_in_string() {}";
    return x + 1;
}
