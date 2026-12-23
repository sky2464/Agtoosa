package main

/* func blockGhost() {} */

type Truck struct {
    Plate string
}

type Van struct {
    Plate string
}

func (t *Truck) Load() int {
    return 5
}

func (v *Van) Load() int {
    return 3
}

func Dispatch() int {
    return 1
}
