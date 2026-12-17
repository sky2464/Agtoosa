// void commentedOut() {}
public class OrderService {
    public boolean validate(String id) { return !id.isEmpty(); }
}

class PaymentService {
    public boolean validate(String token) { return token != null; }
}
