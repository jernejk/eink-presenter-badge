import AppKit
import CoreImage
import Vision

struct Frame: Decodable {
    let file: String
    let url: String?
}

struct RenderRequest: Decodable {
    let width: Int
    let height: Int
    let frames: [Frame]
}

func qrMatrices(_ urls: [String]) throws {
    let context = CIContext()
    let filter = CIFilter(name: "CIQRCodeGenerator")!
    filter.setValue("M", forKey: "inputCorrectionLevel")
    var matrices: [[String]] = []
    for url in urls {
        filter.setValue(Data(url.utf8), forKey: "inputMessage")
        let symbol = filter.outputImage!
        let size = Int(symbol.extent.width)
        var pixels = [UInt8](repeating: 0, count: size * size)
        pixels.withUnsafeMutableBytes { buffer in
            context.render(symbol, toBitmap: buffer.baseAddress!, rowBytes: size, bounds: symbol.extent,
                           format: .L8, colorSpace: CGColorSpaceCreateDeviceGray())
        }
        matrices.append((0..<size).reversed().map { row in
            (0..<size).map { pixels[row * size + $0] < 128 ? "1" : "0" }.joined()
        })
    }
    FileHandle.standardOutput.write(try JSONEncoder().encode(matrices))
}

func render(_ directory: URL) throws {
    let manifest = try Data(contentsOf: directory.appendingPathComponent("request.json"))
    let request = try JSONDecoder().decode(RenderRequest.self, from: manifest)
    let w = request.width, h = request.height
    for frame in request.frames {
        let source = directory.appendingPathComponent(frame.file + ".svg")
        guard let design = NSImage(contentsOf: source) else { fatalError("Invalid SVG: \(source.path)") }
        let color = NSBitmapImageRep(
            bitmapDataPlanes: nil, pixelsWide: w, pixelsHigh: h, bitsPerSample: 8,
            samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
            colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0
        )!
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: color)
        let bounds = NSRect(x: 0, y: 0, width: w, height: h)
        NSColor.white.setFill()
        bounds.fill()
        design.draw(in: bounds)
        NSGraphicsContext.restoreGraphicsState()

        let mono = NSBitmapImageRep(
            bitmapDataPlanes: nil, pixelsWide: w, pixelsHigh: h, bitsPerSample: 1,
            samplesPerPixel: 1, hasAlpha: false, isPlanar: false,
            colorSpaceName: .deviceWhite, bytesPerRow: 0, bitsPerPixel: 0
        )!
        let colorData = color.bitmapData!, monoData = mono.bitmapData!
        let rowBytes = (w + 7) / 8
        var portrait = Data()
        for y in 0..<h {
            for byte in 0..<rowBytes {
                var packed: UInt8 = 0
                for bit in 0..<8 {
                    let x = byte * 8 + bit
                    if x >= w {
                        packed |= 128 >> bit
                        continue
                    }
                    let offset = y * color.bytesPerRow + x * 4
                    let light = Int(colorData[offset]) + Int(colorData[offset + 1]) + Int(colorData[offset + 2])
                    if light >= 384 { packed |= 128 >> bit }
                }
                monoData[y * mono.bytesPerRow + byte] = packed
                portrait.append(packed)
            }
        }
        if let url = frame.url {
            let detector = VNDetectBarcodesRequest()
            detector.symbologies = [.qr]
            try VNImageRequestHandler(cgImage: mono.cgImage!).perform([detector])
            guard detector.results?.compactMap(\.payloadStringValue) == [url] else {
                throw NSError(domain: "BadgeQR", code: 1, userInfo: [
                    NSLocalizedDescriptionKey: "Expected exactly one QR for \(url) in \(frame.file)"
                ])
            }
            print("PASS \(frame.file) QR decoded to \(url)")
        }
        try mono.representation(using: .png, properties: [:])!.write(to: directory.appendingPathComponent(frame.file + ".png"))
        try portrait.write(to: directory.appendingPathComponent(frame.file + ".mono"))
    }
}

do {
    let args = Array(CommandLine.arguments.dropFirst())
    if args.first == "qr" {
        try qrMatrices(Array(args.dropFirst()))
    } else if args.first == "render" && args.count == 2 {
        try render(URL(fileURLWithPath: args[1], isDirectory: true))
    } else {
        throw NSError(domain: "BadgeUsage", code: 1, userInfo: [NSLocalizedDescriptionKey: "Usage: ink.swift qr URL… | render DIRECTORY"])
    }
} catch {
    fputs("\(error.localizedDescription)\n", stderr)
    exit(1)
}
