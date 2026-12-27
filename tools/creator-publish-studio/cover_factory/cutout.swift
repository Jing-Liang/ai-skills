import Foundation
import Vision
import CoreImage
import AppKit

// Native Apple Silicon Portrait / Foreground Cutout CLI
// Uses Apple's Neural Engine VNGenerateForegroundInstanceMaskRequest (macOS 14+)
// Usage: cutout <input_image> <output_png> [--crop]

let args = CommandLine.arguments
guard args.count >= 3 else {
    fputs("Usage: cutout <input_image> <output_png> [--crop]\n", stderr)
    exit(1)
}

let inURL = URL(fileURLWithPath: args[1])
let outURL = URL(fileURLWithPath: args[2])
let shouldCrop = args.contains("--crop")

guard let inputCI = CIImage(contentsOf: inURL) else {
    fputs("Error: could not read image \(inURL.path)\n", stderr)
    exit(1)
}

let request = VNGenerateForegroundInstanceMaskRequest()
let handler = VNImageRequestHandler(ciImage: inputCI, options: [:])

do {
    try handler.perform([request])
    guard let result = request.results?.first else {
        fputs("Error: no foreground subject detected in \(inURL.path)\n", stderr)
        exit(2)
    }

    let pixelBuffer = try result.generateMaskedImage(
        ofInstances: result.allInstances,
        from: handler,
        croppedToInstancesExtent: shouldCrop
    )

    let maskedCI = CIImage(cvPixelBuffer: pixelBuffer)
    let context = CIContext(options: [.useSoftwareRenderer: false])
    guard let cgImage = context.createCGImage(maskedCI, from: maskedCI.extent) else {
        fputs("Error: failed to create CGImage\n", stderr)
        exit(3)
    }

    let rep = NSBitmapImageRep(cgImage: cgImage)
    guard let pngData = rep.representation(using: .png, properties: [:]) else {
        fputs("Error: failed to encode PNG\n", stderr)
        exit(4)
    }
    try pngData.write(to: outURL)
    print("OK \(outURL.path) (\(cgImage.width)x\(cgImage.height))")
} catch {
    fputs("Error: \(error.localizedDescription)\n", stderr)
    exit(5)
}
