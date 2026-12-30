// Read only the requested PDF pages. Recognition stays on the Mac.
import Foundation
import PDFKit
import Vision

let input = FileHandle.standardInput.readDataToEndOfFile()
guard let document = PDFDocument(data: input) else { exit(1) }
var results = [String: String]()
for arg in CommandLine.arguments.dropFirst() {
    autoreleasepool {
        guard let n = Int(arg), let page = document.page(at: n - 1) else { return }
        let image = page.thumbnail(of: NSSize(width: 1400, height: 1800), for: .mediaBox)
        guard let data = image.tiffRepresentation else { return }
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.recognitionLanguages = ["en-US"]
        do {
            try VNImageRequestHandler(data: data, options: [:]).perform([request])
            results[arg] = request.results?.compactMap { $0.topCandidates(1).first?.string }.joined(separator: " ")
        } catch { return }
    }
}
FileHandle.standardOutput.write(try JSONEncoder().encode(results))
