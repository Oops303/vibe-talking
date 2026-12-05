import CryptoKit
import Foundation

struct WhisperModel: Sendable {
    let name: String
    let file: String
    let sha256: String

    static func choose(memory: UInt64) -> WhisperModel {
        let gib = memory / 1_073_741_824
        if gib >= 6 {
            return WhisperModel(name: "large-v3-turbo", file: "ggml-large-v3-turbo-q5_0.bin",
                                sha256: "394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2")
        }
        if gib >= 4 {
            return WhisperModel(name: "small", file: "ggml-small-q5_1.bin",
                                sha256: "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb")
        }
        return WhisperModel(name: "base", file: "ggml-base-q5_1.bin",
                            sha256: "422f1ae452ade6f30a004d7e5c6a43195e4433bc370bf23fac9cc591f01a8898")
    }

    func prepare(in cache: URL, willDownload: @Sendable () async -> Void) async throws -> URL {
        let files = FileManager.default
        try files.createDirectory(at: cache, withIntermediateDirectories: true)
        let model = cache.appendingPathComponent(file)
        if files.fileExists(atPath: model.path), try matchesChecksum(model) {
            return model
        }

        await willDownload()
        let source = URL(string: "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/")!
            .appendingPathComponent(file)
        let (temporary, response) = try await URLSession.shared.download(from: source)
        defer { try? files.removeItem(at: temporary) }
        guard let http = response as? HTTPURLResponse, http.statusCode == 200 else {
            throw DictationError.message("模型下载失败，请检查网络后重试。")
        }
        guard try matchesChecksum(temporary) else {
            throw DictationError.message("下载的模型校验失败，请重试。")
        }

        // Stage on the cache's volume before publishing the verified model.
        let staged = cache.appendingPathComponent(UUID().uuidString + ".partial")
        try files.moveItem(at: temporary, to: staged)
        defer { try? files.removeItem(at: staged) }
        if files.fileExists(atPath: model.path) {
            if try matchesChecksum(model) { return model }
            _ = try files.replaceItemAt(model, withItemAt: staged)
        } else {
            do {
                try files.moveItem(at: staged, to: model)
            } catch {
                // A second app instance may have finished downloading first.
                guard files.fileExists(atPath: model.path), try matchesChecksum(model) else { throw error }
            }
        }
        return model
    }

    private func matchesChecksum(_ url: URL) throws -> Bool {
        let file = try FileHandle(forReadingFrom: url)
        defer { try? file.close() }
        var hash = SHA256()
        while let block = try file.read(upToCount: 1_048_576), !block.isEmpty {
            hash.update(data: block)
        }
        return hash.finalize().map { String(format: "%02x", $0) }.joined() == sha256
    }
}

enum DictationError: LocalizedError {
    case message(String)

    var errorDescription: String? {
        switch self { case let .message(text): return text }
    }
}

struct Whisper: Sendable {
    let executable: URL
    let model: URL

    func transcribe(_ recording: URL, language: String) throws -> String {
        let folder = recording.deletingLastPathComponent()
        let output = folder.appendingPathComponent("transcript")
        let diagnostics = folder.appendingPathComponent("whisper.log")
        guard FileManager.default.createFile(atPath: diagnostics.path, contents: nil) else {
            throw DictationError.message("无法创建识别使用的临时文件。")
        }
        let errors = try FileHandle(forWritingTo: diagnostics)
        defer { try? errors.close() }

        let process = Process()
        process.executableURL = executable
        process.arguments = ["-m", model.path, "-f", recording.path, "-l", language,
                             "-otxt", "-of", output.path, "-nt"]
        process.standardOutput = FileHandle.nullDevice
        process.standardError = errors
        try process.run()
        process.waitUntilExit()

        let log = try String(contentsOf: diagnostics, encoding: .utf8)
        guard log.contains("whisper_backend_init_gpu: using "),
              !log.contains("whisper_backend_init_gpu: failed to initialize") else {
            throw DictationError.message("Whisper 未能启用 Metal GPU。")
        }
        guard process.terminationStatus == 0 else {
            throw DictationError.message("Whisper 识别失败（退出码 \(process.terminationStatus)）。")
        }
        let text = try String(contentsOf: output.appendingPathExtension("txt"), encoding: .utf8)
        return text.split(whereSeparator: \.isNewline)
            .map { $0.trimmingCharacters(in: .whitespaces) }
            .joined(separator: language == "zh" ? "" : " ")
            .trimmingCharacters(in: .whitespacesAndNewlines)
    }
}
