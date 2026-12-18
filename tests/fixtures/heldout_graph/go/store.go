// Held-out fixture: not used for tuning parsers.
package store

type Shelf struct {
	Count int
}

type Bin struct {
	Label string
}

func NewShelf() *Shelf {
	return &Shelf{}
}

func (s *Shelf) Add() {
	s.Count++
}

func (b *Bin) Name() string {
	return b.Label
}
