// Decode a short silent shot and obtain image-only masks, without using the guide.
import Vision
import AVFoundation
import Foundation

enum Issue: Error { case invalid, badFormat, missing, decode }
@main struct Instances {
 static func main() async throws {
    guard CommandLine.arguments.count == 3 else { throw Issue.invalid }
    let asset = AVURLAsset(url: URL(fileURLWithPath:CommandLine.arguments[1]))
    guard let track = try await asset.loadTracks(withMediaType: .video).first else {throw Issue.missing}
    let reader = try AVAssetReader(asset:asset)
    let output = AVAssetReaderTrackOutput(track:track,outputSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
    reader.add(output)
    guard reader.startReading() else { throw Issue.decode }
    var n = 0
    let dir = URL(fileURLWithPath:CommandLine.arguments[2])
    try FileManager.default.createDirectory(at:dir,withIntermediateDirectories:true)
    while let sample=output.copyNextSampleBuffer() {
      try autoreleasepool {
        guard let image=CMSampleBufferGetImageBuffer(sample),CVPixelBufferGetWidth(image)==1344,CVPixelBufferGetHeight(image)==624 else {throw Issue.badFormat}
        let request=VNGenerateForegroundInstanceMaskRequest()
        try VNImageRequestHandler(cvPixelBuffer:image,options:[:]).perform([request])
        guard let obs=request.results?.first else {
            var data=Data("P5\n512 512\n255\n".utf8);data.append(Data(count:512*512))
            try data.write(to:dir.appendingPathComponent(String(format:"%03d.pgm",n)))
            return
        }
        let mask=obs.instanceMask
        guard CVPixelBufferGetPixelFormatType(mask)==kCVPixelFormatType_OneComponent8 else {throw Issue.badFormat}
        CVPixelBufferLockBaseAddress(mask,.readOnly)
        defer {CVPixelBufferUnlockBaseAddress(mask,.readOnly)}
        let w=CVPixelBufferGetWidth(mask),h=CVPixelBufferGetHeight(mask)
        var data=Data("P5\n\(w) \(h)\n255\n".utf8)
        for y in 0..<h {data.append(CVPixelBufferGetBaseAddress(mask)!.advanced(by:y*CVPixelBufferGetBytesPerRow(mask)).assumingMemoryBound(to:UInt8.self),count:w)}
        try data.write(to:dir.appendingPathComponent(String(format:"%03d.pgm",n)))
      }
      n+=1
    }
    guard reader.status == .completed,n==96 else {throw Issue.decode}
    print(n)
 }
}
