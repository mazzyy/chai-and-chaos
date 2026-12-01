// Render shop signboards (English + Urdu, fictional names) into one texture atlas.
// Apple's text engine shapes Urdu Nastaliq properly (joined letters, right-to-left), which PIL can't here.
//
//   swiftc -O tools/props/signs.swift -o tools/props/signs
//   tools/props/signs tools/props/signs.json assets/game/textures/signs.png
//
// signs.json: [{"en": "Shaheen Tailors", "ur": "شاہین ٹیلرز", "sub": "Tailoring", "bg": [r,g,b], "fg": [r,g,b], "ac": [r,g,b]}]
// Atlas: 4 columns x 16 rows of 512 x 128 px cells (2048 x 2048), sign i at column i % 4, row i / 4 (top row first).
import AppKit
import Foundation

struct Sign: Decodable { let en: String; let ur: String; let sub: String; let bg: [Int]; let fg: [Int]; let ac: [Int] }

let args = CommandLine.arguments
guard args.count == 3, let data = FileManager.default.contents(atPath: args[1]),
      let signs = try? JSONDecoder().decode([Sign].self, from: data) else {
    FileHandle.standardError.write("usage: signs <signs.json> <out.png>\n".data(using: .utf8)!); exit(2)
}
let cols = 4, rows = 16, cw = 512, ch = 128
let W = cols * cw, H = rows * ch
guard let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: W, pixelsHigh: H, bitsPerSample: 8,
                                 samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB,
                                 bytesPerRow: 0, bitsPerPixel: 0) else { exit(1) }
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
func col(_ c: [Int], _ a: CGFloat = 1) -> NSColor {
    NSColor(deviceRed: CGFloat(c[0]) / 255, green: CGFloat(c[1]) / 255, blue: CGFloat(c[2]) / 255, alpha: a)
}
let urFont = NSFont(name: "NotoNastaliqUrdu", size: 54) ?? NSFont(name: "Noto Nastaliq Urdu", size: 54)
    ?? NSFont(name: "DecoTypeNastaleeqUrdu", size: 54) ?? NSFont.systemFont(ofSize: 48)
let enFont = NSFont(name: "Avenir-Heavy", size: 40) ?? NSFont.boldSystemFont(ofSize: 40)
let subFont = NSFont(name: "Avenir-Medium", size: 20) ?? NSFont.systemFont(ofSize: 20)
FileHandle.standardError.write("urdu font: \(urFont.fontName)\n".data(using: .utf8)!)

for (i, s) in signs.prefix(cols * rows).enumerated() {
    let x = CGFloat((i % cols) * cw), y = CGFloat(H - (i / cols + 1) * ch)   // AppKit y is up
    let cell = NSRect(x: x, y: y, width: CGFloat(cw), height: CGFloat(ch))
    // panel with a slightly lighter top, border and accent stripe
    NSGradient(starting: col(s.bg).blended(withFraction: 0.18, of: .white) ?? col(s.bg), ending: col(s.bg))?.draw(in: cell, angle: -90)
    col(s.ac).setFill(); NSRect(x: x, y: y + 6, width: CGFloat(cw), height: s.en.isEmpty ? 3 : 8).fill()
    col(s.ac).setStroke()
    let border = NSBezierPath(rect: cell.insetBy(dx: 4, dy: 4)); border.lineWidth = 5; border.stroke()
    if s.en.isEmpty {
        // Urdu-only board: large centred name, Urdu tagline underneath
        let cp = NSMutableParagraphStyle(); cp.alignment = .center; cp.baseWritingDirection = .rightToLeft
        // Nastaliq lines are very tall: place each line by its measured box (draw(at:) = bottom-left of the line)
        var size: CGFloat = 46
        var attr: [NSAttributedString.Key: Any] = [.font: urFont, .foregroundColor: col(s.fg)]
        let t = s.ur as NSString
        while t.size(withAttributes: attr).width > CGFloat(cw) * 0.88 && size > 22 {
            size -= 2; attr[.font] = NSFont(name: urFont.fontName, size: size)!
        }
        var ts = t.size(withAttributes: attr)
        while ts.height > 92 && size > 22 { size -= 2; attr[.font] = NSFont(name: urFont.fontName, size: size)!; ts = t.size(withAttributes: attr) }
        t.draw(at: NSPoint(x: x + (CGFloat(cw) - ts.width) / 2, y: y + 36 + (92 - ts.height) / 2), withAttributes: attr)
        var ss: CGFloat = 17
        var sa: [NSAttributedString.Key: Any] = [.font: NSFont(name: urFont.fontName, size: ss)!, .foregroundColor: col(s.fg, 0.9)]
        let st = s.sub as NSString
        while st.size(withAttributes: sa).width > CGFloat(cw) * 0.85 && ss > 12 { ss -= 1; sa[.font] = NSFont(name: urFont.fontName, size: ss)! }
        let sz = st.size(withAttributes: sa)
        st.draw(at: NSPoint(x: x + (CGFloat(cw) - sz.width) / 2, y: y + 8 + (34 - sz.height) / 2), withAttributes: sa)
        continue
    }
    // English name (left), category line under it, Urdu name (right)
    let para = NSMutableParagraphStyle(); para.alignment = .left; para.lineBreakMode = .byClipping
    var enSize: CGFloat = 40
    var enAttr: [NSAttributedString.Key: Any] = [.font: enFont, .foregroundColor: col(s.fg), .paragraphStyle: para]
    let enText = s.en.uppercased() as NSString
    while enText.size(withAttributes: enAttr).width > CGFloat(cw) * 0.50 && enSize > 16 {
        enSize -= 2; enAttr[.font] = NSFont(name: enFont.fontName, size: enSize)!
    }
    let es = enText.size(withAttributes: enAttr)
    enText.draw(at: NSPoint(x: x + 18, y: y + 62 - es.height / 2 + 14), withAttributes: enAttr)
    (s.sub as NSString).draw(at: NSPoint(x: x + 20, y: y + 22),
                             withAttributes: [.font: subFont, .foregroundColor: col(s.fg, 0.85)])
    let rp = NSMutableParagraphStyle(); rp.alignment = .right; rp.baseWritingDirection = .rightToLeft
    var urSize: CGFloat = 54
    var urAttr: [NSAttributedString.Key: Any] = [.font: urFont, .foregroundColor: col(s.fg), .paragraphStyle: rp]
    let urText = s.ur as NSString
    while urText.size(withAttributes: urAttr).width > CGFloat(cw) * 0.37 && urSize > 22 {
        urSize -= 2; urAttr[.font] = NSFont(name: urFont.fontName, size: urSize)!
    }
    let us = urText.size(withAttributes: urAttr)
    urText.draw(in: NSRect(x: x + CGFloat(cw) * 0.57, y: y + (CGFloat(ch) - us.height) / 2 + 4,
                           width: CGFloat(cw) * 0.41, height: us.height + 6), withAttributes: urAttr)
}
NSGraphicsContext.restoreGraphicsState()
guard let png = rep.representation(using: .png, properties: [:]) else { exit(1) }
try png.write(to: URL(fileURLWithPath: args[2]))
print("signs: \(min(signs.count, cols * rows)) -> \(args[2])")
