import Foundation

// func ghostInComment() {}
let banner = "func ghostInString() {}"

struct Canvas {
    struct Cursor {}
    func draw() {
        prepare()
        Canvas.reset()
        unknown.draw()
    }
    static func reset() {}
}

extension Canvas {
    func prepare() {}
}

class Renderer {
    func draw() {}
}
