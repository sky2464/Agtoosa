<?php
use App\Money;

// function ghostInComment() {}
class Invoice {
    public function total() { return 'function ghostInString() {}'; }
}

interface Payable {
    public function total();
}

function format_total($value) { return (string) $value; }
