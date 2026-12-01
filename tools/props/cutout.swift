// Background removal with Apple's on-device Vision subject lifting (macOS 14+).
// Free and local, so cut-outs avoid TRELLIS's bundled RMBG-2.0 (non-commercial licence).
//
//   swiftc -O tools/props/cutout.swift -o tools/props/cutout
//   tools/props/cutout in.png out.png
import AppKit
import CoreImage
import Foundation
import UniformTypeIdentifiers
import Vision

let args = CommandLine.arguments
guard args.count == 3 else {
    FileHandle.standardError.write("usage: cutout <in> <out.png>\n".data(using: .utf8)!)
    exit(2)
}
let inURL = URL(fileURLWithPath: args[1]), outURL = URL(fileURLWithPath: args[2])
guard let src = CGImageSourceCreateWithURL(inURL as CFURL, nil),
      let cg = CGImageSourceCreateImageAtIndex(src, 0, nil) else {
    FileHandle.standardError.write("cannot read \(args[1])\n".data(using: .utf8)!)
    exit(1)
}
let handler = VNImageRequestHandler(cgImage: cg, options: [:])
let request = VNGenerateForegroundInstanceMaskRequest()
do {
    try handler.perform([request])
    guard let obs = request.results?.first else {
        FileHandle.standardError.write("no subject found in \(args[1])\n".data(using: .utf8)!)
        exit(1)
    }
    let buf = try obs.generateMaskedImage(ofInstances: obs.allInstances, from: handler, croppedToInstancesExtent: false)
    let ci = CIImage(cvPixelBuffer: buf)
    let ctx = CIContext()
    guard let outCG = ctx.createCGImage(ci, from: ci.extent),
          let dest = CGImageDestinationCreateWithURL(outURL as CFURL, UTType.png.identifier as CFString, 1, nil) else { exit(1) }
    CGImageDestinationAddImage(dest, outCG, nil)
    CGImageDestinationFinalize(dest)
    print("cutout \(args[1]) -> \(args[2]) (\(obs.allInstances.count) subject(s))")
} catch {
    FileHandle.standardError.write("vision failed: \(error)\n".data(using: .utf8)!)
    exit(1)
}
