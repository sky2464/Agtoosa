package main

// func commentedOut() {}

type Saver struct {
    ID string
}

type Spender struct {
    ID string
}

func (s *Saver) Limit() int {
    return 1
}

func (s *Spender) Limit() int {
    return 2
}

func Reset() int {
    return 0
}
