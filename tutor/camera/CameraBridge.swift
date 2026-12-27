import Foundation
import AVFoundation
import CoreImage
import CoreMedia
import ImageIO
import AppKit

let args = CommandLine.arguments
func argValue(_ name: String) -> String? {
    guard let i = args.firstIndex(of: name), i + 1 < args.count else { return nil }
    return args[i + 1]
}
let outDir = URL(fileURLWithPath: argValue("--out") ?? (NSHomeDirectory() + "/Library/Application Support/SkydiveTutor/camera"), isDirectory: true)
try? FileManager.default.createDirectory(at: outDir, withIntermediateDirectories: true)

func clamp(_ v: Double, _ lo: Double, _ hi: Double) -> Double { return min(hi, max(lo, v)) }
// 全分辨率（latest.jpg）与低清预览（latest_preview.jpg）分开节流：
// - 全分辨率空闲默认 0.5 fps（提问瞬间由 capture.request 立即触发，不等节拍）
// - 预览默认 2 fps，800 宽，只给 Qt 左侧实时画面使用（降 CPU，不牺牲 4K 抓拍清晰度）
let targetFullFPS = clamp(Double(argValue("--fps") ?? argValue("--photo-fps") ?? "1") ?? 1.0, 0.2, 15.0)
let targetPreviewFPS = clamp(Double(argValue("--preview-fps") ?? "2") ?? 2.0, 1.0, 15.0)
let previewWidth = max(320, Int(argValue("--preview-width") ?? "800") ?? 800)
let quality = clamp(Double(argValue("--quality") ?? "0.92") ?? 0.92, 0.4, 1.0)
let previewQuality = clamp(Double(argValue("--preview-quality") ?? "0.72") ?? 0.72, 0.3, 1.0)
let widthArg = (argValue("--width") ?? "auto").trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
// auto/max/0 = 不写死、不降采样，按设备最高格式输出；数字则作为最大宽度上限（兼容旧调用）
var maxWidthCap: Int? = nil
if widthArg != "auto" && widthArg != "max" && widthArg != "0" && widthArg != "" {
    if let w = Int(widthArg), w > 0 { maxWidthCap = w }
}
let requestedDevice = argValue("--device")?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
let listOnly = args.contains("--list")

var logURL: URL? = nil
func log(_ s: String) {
    let line = "[CameraBridge] \(Date().timeIntervalSince1970) \(s)\n"
    if let d = line.data(using: .utf8) { FileHandle.standardError.write(d) }
    if let u = logURL, let d = line.data(using: .utf8) {
        if FileManager.default.fileExists(atPath: u.path), let h = try? FileHandle(forWritingTo: u) {
            h.seekToEndOfFile(); h.write(d); try? h.close()
        } else { try? d.write(to: u) }
    }
}
logURL = outDir.appendingPathComponent("camera.log")

let discovery = AVCaptureDevice.DiscoverySession(
    deviceTypes: [.builtInWideAngleCamera, .externalUnknown, .continuityCamera, .deskViewCamera],
    mediaType: .video,
    position: .unspecified
)
let rawDevices = discovery.devices.filter { $0.isConnected }
let devices = rawDevices

func typeLabel(_ d: AVCaptureDevice) -> String {
    switch d.deviceType {
    case .builtInWideAngleCamera: return "built_in"
    case .continuityCamera: return "continuity"
    case .deskViewCamera: return "desk_view"
    case .externalUnknown: return "external"
    default: return "other"
    }
}

func formatInfo(_ f: AVCaptureDevice.Format) -> (w: Int, h: Int, area: Int, minFPS: Double, maxFPS: Double) {
    let dim = CMVideoFormatDescriptionGetDimensions(f.formatDescription)
    let ranges = f.videoSupportedFrameRateRanges
    let maxF = ranges.map { $0.maxFrameRate }.max() ?? 30.0
    let minF = ranges.map { $0.minFrameRate }.min() ?? 1.0
    return (Int(dim.width), Int(dim.height), Int(dim.width) * Int(dim.height), minF, maxF)
}

func bestFormat(for d: AVCaptureDevice) -> AVCaptureDevice.Format? {
    // 自动取设备支持的最高分辨率格式：先比像素面积，再比宽度，最后比可用最高帧率。
    // 不写死 4K：当前 UGREEN 4K 选 3840×2160，iPhone 1920×1440 自动落到它自己的最高。
    return d.formats.max { a, b in
        let ia = formatInfo(a), ib = formatInfo(b)
        if ia.area != ib.area { return ia.area < ib.area }
        if ia.w != ib.w { return ia.w < ib.w }
        return ia.maxFPS < ib.maxFPS
    }
}

// 默认排序：外置 USB 摄像头 > iPhone 连续互通（后置，朝向纸面）> 桌上视角（朝下）> 内建自拍相机
func preferenceScore(_ d: AVCaptureDevice) -> Int {
    let name = d.localizedName
    if d.deviceType == .builtInWideAngleCamera { return 5 }
    if name.contains("FaceTime") || name.contains("内建") { return 5 }
    switch d.deviceType {
    case .externalUnknown: return 100
    case .continuityCamera: return 95
    case .deskViewCamera: return 90
    default: return 60
    }
}
let sortedDevices = devices.sorted {
    let a = preferenceScore($0), b = preferenceScore($1)
    if a != b { return a > b }
    return $0.localizedName < $1.localizedName
}
let autoDevice: AVCaptureDevice? = sortedDevices.first

let deviceDicts: [[String: Any]] = sortedDevices.enumerated().map { (idx, d) in
    let bf = bestFormat(for: d)
    let bi = bf.map { formatInfo($0) }
    return [
        "id": d.uniqueID,
        "name": d.localizedName,
        "type": typeLabel(d),
        "type_raw": d.deviceType.rawValue,
        "position": d.position.rawValue,
        "connected": d.isConnected,
        "builtin": d.deviceType == .builtInWideAngleCamera,
        "by_user": d.deviceType == .builtInWideAngleCamera || d.localizedName.contains("FaceTime") || d.localizedName.contains("内建"),
        "score": preferenceScore(d),
        "recommended": idx == 0,
        "max_width": bi?.w ?? 0,
        "max_height": bi?.h ?? 0,
        "max_supported": bi.map { "\($0.w)x\($0.h)" } ?? "",
        "formats": d.formats.count
    ]
}
if listOnly {
    let payload: [String: Any] = ["devices": deviceDicts, "recommended_id": autoDevice?.uniqueID ?? ""]
    if let data = try? JSONSerialization.data(withJSONObject: payload, options: [.sortedKeys]),
       let s = String(data: data, encoding: .utf8) {
        print(s)
    }
    exit(0)
}
log("devices: " + sortedDevices.map { "\($0.localizedName)[\($0.uniqueID)]:\(typeLabel($0))" }.joined(separator: ", "))

var selected: AVCaptureDevice? = nil
var selectedAuto = true
if !requestedDevice.isEmpty {
    if let hit = devices.first(where: { $0.uniqueID == requestedDevice }) {
        selected = hit
        selectedAuto = false
    } else if let hit = devices.first(where: { $0.localizedName == requestedDevice }) {
        selected = hit
        selectedAuto = false
    } else {
        log("requested device not found: \(requestedDevice), fallback to auto")
    }
}
if selected == nil { selected = autoDevice }
guard let device = selected ?? AVCaptureDevice.default(for: .video) else {
    log("no camera device"); exit(2)
}
log("selected: \(device.localizedName)[\(device.uniqueID)], auto=\(selectedAuto ? 1 : 0), auth raw=\(AVCaptureDevice.authorizationStatus(for: .video).rawValue)")

let bestFmt = bestFormat(for: device)
let bestInfo = bestFmt.map { formatInfo($0) } ?? (w: 0, h: 0, area: 0, minFPS: 0, maxFPS: 0)
log("formats=\(device.formats.count) best_supported=\(bestInfo.w)x\(bestInfo.h) max_fps=\(String(format: "%.1f", bestInfo.maxFPS))")
let devicesInfo: [String: Any] = [
    "ts": Date().timeIntervalSince1970,
    "devices": deviceDicts,
    "recommended_id": autoDevice?.uniqueID ?? "",
    "selected_id": device.uniqueID,
    "selected_name": device.localizedName,
    "selected_auto": selectedAuto,
    "requested_id": requestedDevice
]
if let d = try? JSONSerialization.data(withJSONObject: devicesInfo, options: [.prettyPrinted, .sortedKeys]) {
    try? d.write(to: outDir.appendingPathComponent("devices.json.tmp"))
    let dst = outDir.appendingPathComponent("devices.json")
    _ = try? FileManager.default.replaceItemAt(dst, withItemAt: outDir.appendingPathComponent("devices.json.tmp"))
}

let session = AVCaptureSession()
session.beginConfiguration()
// 用 inputPriority + activeFormat 精确锁到设备最高分辨率格式，不依赖固定 preset（兼容不同摄像头）。
// macOS 没有 inputPriority preset：优先用 4K preset（若设备支持），否则 .high，
// 随后显式把 device.activeFormat 锁到设备枚举出的最高分辨率格式。
if session.canSetSessionPreset(.hd4K3840x2160) {
    session.sessionPreset = .hd4K3840x2160
} else if session.canSetSessionPreset(.high) {
    session.sessionPreset = .high
}
let input: AVCaptureDeviceInput
do { input = try AVCaptureDeviceInput(device: device) } catch { log("input error: \(error)"); exit(3) }
guard session.canAddInput(input) else { log("session.canAddInput=false"); exit(3) }
session.addInput(input)

if let bf = bestFmt {
    do {
        try device.lockForConfiguration()
        device.activeFormat = bf
        // 不强行改 activeVideoMinFrameDuration：某些 UVC 格式只允许精确的 30.00003fps，
        // 设 1/30 会抛 NSException；保持格式默认帧率，由 FrameSink 按 4fps 预览 / 1fps 全分辨率节流。
        device.unlockForConfiguration()
        log("activeFormat set \(bestInfo.w)x\(bestInfo.h) (format range \(String(format: "%.1f", bestInfo.minFPS))-\(String(format: "%.1f", bestInfo.maxFPS)) fps; throttled full=\(targetFullFPS)fps preview=\(targetPreviewFPS)fps)")
    } catch {
        log("lockForConfiguration/activeFormat failed: \(error), keep preset default")
    }
}
log("configured preset=\(session.sessionPreset.rawValue), canSet4K=\(session.canSetSessionPreset(.hd4K3840x2160))")

let output = AVCaptureVideoDataOutput()
// 不强制 videoSettings：实测只有让 AVCaptureVideoDataOutput 走设备 4K 格式的原生像素格式，
// sample buffer 才是真正的 3840×2160（强制 BGRA/NV12 会被 AVFoundation 静默降成 1920×1080）
output.alwaysDiscardsLateVideoFrames = true

final class FrameSink: NSObject, AVCaptureVideoDataOutputSampleBufferDelegate {
    let ctx = CIContext(options: [.useSoftwareRenderer: false])
    let colorSpace = CGColorSpaceCreateDeviceRGB()
    let session: AVCaptureSession
    let deviceName: String
    let deviceID: String
    let deviceType: String
    let selectedAuto: Bool
    let bestInfo: (w: Int, h: Int, area: Int, minFPS: Double, maxFPS: Double)
    let triggerURL: URL
    var lastTriggerMTime: Date? = nil
    var lastPreviewWrite = CFAbsoluteTimeGetCurrent() - 10
    var lastFullWrite = CFAbsoluteTimeGetCurrent() - 10
    var previewFrames = 0
    var fullFrames = 0
    var lastLog: CFAbsoluteTime = CFAbsoluteTimeGetCurrent()
    var lastFullDims = (0, 0)
    var lastPreviewDims = (0, 0)
    var lastFullBytes = 0
    var lastPreviewBytes = 0
    var firstFullLogged = false
    var mode = "max_format"

    init(session: AVCaptureSession, deviceName: String, deviceID: String, deviceType: String,
         selectedAuto: Bool, bestInfo: (w: Int, h: Int, area: Int, minFPS: Double, maxFPS: Double)) {
        self.session = session; self.deviceName = deviceName; self.deviceID = deviceID; self.deviceType = deviceType
        self.selectedAuto = selectedAuto; self.bestInfo = bestInfo
        self.triggerURL = outDir.appendingPathComponent("capture.request")
    }

    func jpegData(_ image: CIImage, quality q: Double) -> Data? {
        let opts: [CIImageRepresentationOption: Any] = [
            kCGImageDestinationLossyCompressionQuality as CIImageRepresentationOption: q
        ]
        return self.ctx.jpegRepresentation(of: image, colorSpace: self.colorSpace, options: opts)
    }

    func atomicWrite(_ data: Data, name: String) -> Bool {
        let tmp = outDir.appendingPathComponent(name + ".tmp")
        let dst = outDir.appendingPathComponent(name)
        do {
            try data.write(to: tmp)
            _ = try FileManager.default.replaceItemAt(dst, withItemAt: tmp)
            return true
        } catch {
            log("write \(name) error: \(error.localizedDescription)")
            return false
        }
    }

    func writeMeta(now: CFAbsoluteTime) {
        let elapsed = max(0.05, now - lastLog)
        var modeNow = mode
        if let cap = maxWidthCap, lastFullDims.0 > cap { modeNow = "capped_\(cap)" }
        var meta: [String: Any] = [
            "ts": Date().timeIntervalSince1970,
            "width": lastFullDims.0, "height": lastFullDims.1, "bytes": lastFullBytes,
            "preview_width": lastPreviewDims.0, "preview_height": lastPreviewDims.1, "preview_bytes": lastPreviewBytes,
            "device": deviceName, "device_id": deviceID, "device_type": deviceType,
            "selected_auto": selectedAuto,
            "fps": Double(fullFrames) / elapsed,
            "preview_fps": Double(previewFrames) / elapsed,
            "target_fps": targetFullFPS,
            "target_preview_fps": targetPreviewFPS,
            "quality": quality,
            "preview_quality": previewQuality,
            "max_supported": "\(bestInfo.w)x\(bestInfo.h)",
            "max_supported_width": bestInfo.w, "max_supported_height": bestInfo.h,
            "mode": modeNow,
            "format": "\(lastFullDims.0)x\(lastFullDims.1)@\(String(format: "%.1f", bestInfo.maxFPS))",
            "preset": session.sessionPreset.rawValue,
            "photo_mode": "video_max_format",
            "photo_note": "supportedMaxPhotoDimensions == video format dims; no higher still mode on this camera"
        ]
        meta["active_width"] = bestInfo.w
        meta["active_height"] = bestInfo.h
        if let data = try? JSONSerialization.data(withJSONObject: meta, options: [.sortedKeys]), let s = String(data: data, encoding: .utf8) {
            _ = atomicWrite(Data(s.utf8), name: "meta.json")
        }
        fullFrames = 0; previewFrames = 0; lastLog = now
    }

    func captureOutput(_ output: AVCaptureOutput, didOutput sampleBuffer: CMSampleBuffer, from connection: AVCaptureConnection) {
        let now = CFAbsoluteTimeGetCurrent()
        // 提问瞬间：board 只需 touch capture.request，这里下一帧立刻强制写一张全分辨率（不受 1fps 节流限制）
        var forceFull = false
        if let attrs = try? FileManager.default.attributesOfItem(atPath: triggerURL.path),
           let mt = attrs[.modificationDate] as? Date {
            if lastTriggerMTime == nil || mt > lastTriggerMTime! {
                lastTriggerMTime = mt
                forceFull = true
            }
        }
        let dueFull = forceFull || (now - lastFullWrite >= 1.0 / targetFullFPS)
        let duePreview = (now - lastPreviewWrite >= 1.0 / targetPreviewFPS)
        if !dueFull && !duePreview { return }
        guard let pb = CMSampleBufferGetImageBuffer(sampleBuffer) else { return }
        let base = CIImage(cvPixelBuffer: pb)
        let extent = base.extent
        guard extent.width > 1, extent.height > 1 else { return }

        if dueFull {
            let pbw = CVPixelBufferGetWidth(pb), pbh = CVPixelBufferGetHeight(pb)
            if !firstFullLogged { log("sample buffer dims: \(pbw)x\(pbh)") }
            var full = base
            if let cap = maxWidthCap, extent.width > CGFloat(cap) {
                let scale = CGFloat(cap) / extent.width
                full = base.transformed(by: CGAffineTransform(scaleX: scale, y: scale))
            }
            if let data = jpegData(full, quality: quality), atomicWrite(data, name: "latest.jpg") {
                lastFullWrite = now
                fullFrames += 1
                lastFullDims = (Int(full.extent.width), Int(full.extent.height))
                lastFullBytes = data.count
                if !firstFullLogged {
                    firstFullLogged = true
                    log("first full frame: \(lastFullDims.0)x\(lastFullDims.1) bytes=\(data.count) quality=\(quality)")
                }
            }
        }
        if duePreview {
            var prev = base
            if extent.width > CGFloat(previewWidth) {
                let scale = CGFloat(previewWidth) / extent.width
                prev = base.transformed(by: CGAffineTransform(scaleX: scale, y: scale))
            }
            if let data = jpegData(prev, quality: previewQuality), atomicWrite(data, name: "latest_preview.jpg") {
                lastPreviewWrite = now
                previewFrames += 1
                lastPreviewDims = (Int(prev.extent.width), Int(prev.extent.height))
                lastPreviewBytes = data.count
            }
        }
        if now - lastLog >= 1.0 {
            writeMeta(now: now)
        }
    }
}
let sink = FrameSink(session: session, deviceName: device.localizedName, deviceID: device.uniqueID,
                     deviceType: typeLabel(device), selectedAuto: selectedAuto, bestInfo: bestInfo)
output.setSampleBufferDelegate(sink, queue: DispatchQueue(label: "camera.frames", qos: .userInitiated))
guard session.canAddOutput(output) else { log("session.canAddOutput=false"); exit(4) }
session.addOutput(output); session.commitConfiguration()
let afAfter = CMVideoFormatDescriptionGetDimensions(device.activeFormat.formatDescription)
log("output added, configuration committed; device.activeFormat=\(afAfter.width)x\(afAfter.height) preset=\(session.sessionPreset.rawValue)")

NotificationCenter.default.addObserver(forName: .AVCaptureSessionRuntimeError, object: session, queue: .main) { n in
    log("runtime error: \(String(describing: n.userInfo))")
}
NotificationCenter.default.addObserver(forName: .AVCaptureSessionWasInterrupted, object: session, queue: .main) { _ in log("interrupted") }
NotificationCenter.default.addObserver(forName: .AVCaptureSessionInterruptionEnded, object: session, queue: .main) { _ in log("interruption ended") }

let authStatus = AVCaptureDevice.authorizationStatus(for: .video)
log("auth status raw=\(authStatus.rawValue)")
switch authStatus {
case .authorized:
    log("authorization: authorized")
    DispatchQueue.global(qos: .userInitiated).async { session.startRunning(); log("running") }
case .notDetermined:
    AVCaptureDevice.requestAccess(for: .video) { granted in
        log("authorization request -> \(granted)")
        if granted { DispatchQueue.global(qos: .userInitiated).async { session.startRunning(); log("running") } }
        else { exit(5) }
    }
default:
    log("authorization denied/restricted"); exit(5)
}
RunLoop.main.run()
