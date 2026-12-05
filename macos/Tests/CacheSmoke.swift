import Foundation

@main
struct CacheSmoke {
    static func main() async throws {
        let gib: UInt64 = 1_073_741_824
        precondition(WhisperModel.choose(memory: 3 * gib).name == "base")
        precondition(WhisperModel.choose(memory: 5 * gib).name == "small")
        precondition(WhisperModel.choose(memory: 8 * gib).name == "large-v3-turbo")

        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: directory) }
        let model = WhisperModel(name: "fixture", file: "fixture.bin",
                                 sha256: "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        let file = directory.appendingPathComponent(model.file)
        try Data("abc".utf8).write(to: file)
        let cached = try await model.prepare(in: directory) {
            fatalError("A valid cached model should not trigger a download")
        }
        precondition(cached == file)
    }
}
