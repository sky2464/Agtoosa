// Held-out fixture: not used for tuning parsers.
namespace Shop
{
    public interface IPriced
    {
        int Price();
    }

    public class Cart : IPriced
    {
        public Cart() { }
        public int Price() { return 1; }
    }

    public struct Point
    {
        public int X;
        public int Move() { return X; }
    }
}
// void CommentedOut() {}
