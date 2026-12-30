import Foundation

/// Read the two marker tiles and the RGB bits in the status tile, at any UI scale.
func markerState(bytes: UnsafePointer<UInt8>, width: Int, height: Int, stride: Int) -> Int? {
    func color(_ row: UnsafePointer<UInt8>, _ x: Int) -> Int {
        let pixel = row + x * 4
        let r = pixel[2], g = pixel[1], b = pixel[0]
        if (75...155).contains(r) || (75...155).contains(g) || (75...155).contains(b) { return -1 }
        return (r > 155 ? 1 : 0) | (g > 155 ? 2 : 0) | (b > 155 ? 4 : 0)
    }
    for y in Swift.stride(from: 0, to: height, by: 3) {
        let row = bytes + y * stride
        var x = 0
        while x < width - 6 {
            guard color(row, x) == 5 else { x += 1; continue }
            let start = x
            while x < width && color(row, x) == 5 { x += 1 }
            let size = x - start
            guard size >= 3, x + size * 2 < width,
                  color(row, x + size / 2) == 6 else { continue }
            let value = color(row, x + size + size / 2)
            if (1...7).contains(value) { return value }
        }
    }
    return nil
}
