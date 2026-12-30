require "json"

# class GhostInComment; end
class Invoice
  include Comparable

  def total
    "def ghost_in_string; end"
  end
end

class Receipt
  def total
    0
  end
end

def format_total(value)
  value.to_s
end
