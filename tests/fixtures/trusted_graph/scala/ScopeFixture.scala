import scala.collection.mutable

// class GhostInComment
class Invoice {
  def total(): Int = 1
  val text = "def ghostInString() = 1"
}

object Receipt {
  def total(): Int = 0
}

trait Payable {
  def pay(): Unit = ()
}
