/* void block_ghost() {} */
class Buffer {
public:
    int depth() { return 1; }
};

class Channel {
public:
    int depth() { return 2; }
};

int drain(int x) {
    const char* s = "int quoted_ghost() {}";
    return x - 1;
}
