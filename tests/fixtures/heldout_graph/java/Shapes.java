// Held-out fixture: not used for tuning parsers.
public interface Shape {
    double area();
}

class Circle implements Shape {
    private final double r;

    public Circle(double r) {
        this.r = r;
    }

    public double area() {
        return 3.14 * r * r;
    }

    static class Helper {
        void assist() {}
    }
}
// void commentedOut() {}
