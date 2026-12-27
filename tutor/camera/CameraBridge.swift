import Foundation
import AVFoundation
import CoreImage
import AppKit

let args = CommandLine.arguments
func argValue(_ name: String) -> String? {
    guard let i = args.firstIndex(of: name), i + 1 < args.count else { return nil }
    return args[i + 1]
}
let outDir = URL(fileURLWithPath: argValue("--out") ?? (NSHomeDirectory() + "/Library/Application Support/SkydiveTutor/camera"), isDirectory: true)
try? FileManager.default.createDirectory(at: outDir, withIntermediateDirectories: true)
let targetFPS = max(1.0, min(15.0, Double(argValue("--fps") ?? "4") ?? 4.0))
let maxWidth = Int(argValue("--width") ?? "1920") ?? 1920
let quality = Double(argValue("--quality") ?? "0.82") ?? 0.82
let requestedDevice = argValue("--device")?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
let listOnly = args.contains("--list")

var logURL: URL? = nil
func log(_ s: String) {
    let line = "[CameraBridge] \(s)\n"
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

// 默认排序：外置 USB 摄像头 > iPhone 连续互通（后置，朝向纸面）> 桌上视角（朝下）> 内建自拍相机
// 原则：有非内建摄像头时绝不默认选内建 FaceTime（它朝人拍）。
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
        "recommended": idx == 0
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

// 把设备清单写给解题板，用于顶部“摄像头”选择键（无需再次枚举）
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
if session.canSetSessionPreset(.hd1280x720) { session.sessionPreset = .hd1280x720 }
else if session.canSetSessionPreset(.high) { session.sessionPreset = .high }
log("configured preset=\(session.sessionPreset.rawValue), canSet720=\(session.canSetSessionPreset(.hd1280x720))")
let input: AVCaptureDeviceInput
do { input = try AVCaptureDeviceInput(device: device) } catch { log("input error: \(error)"); exit(3) }
guard session.canAddInput(input) else { log("session.canAddInput=false"); exit(3) }
session.addInput(input); log("input added, preset=\(session.sessionPreset.rawValue)")

let output = AVCaptureVideoDataOutput()
output.videoSettings = [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA]
output.alwaysDiscardsLateVideoFrames = true

final class FrameSink: NSObject, AVCaptureVideoDataOutputSampleBufferDelegate {
    let ctx = CIContext(options: [.useSoftwareRenderer: false])
    var lastWrite = CFAbsoluteTimeGetCurrent() - 10
    var frames = 0
    var lastLog = CFAbsoluteTimeGetCurrent()
    let session: AVCaptureSession
    let deviceName: String
    let deviceID: String
    let deviceType: String
    init(session: AVCaptureSession, deviceName: String, deviceID: String, deviceType: String) {
        self.session = session; self.deviceName = deviceName; self.deviceID = deviceID; self.deviceType = deviceType
    }

    func captureOutput(_ output: AVCaptureOutput, didOutput sampleBuffer: CMSampleBuffer, from connection: AVCaptureConnection) {
        let now = CFAbsoluteTimeGetCurrent()
        if now - lastWrite < 1.0 / targetFPS { return }
        lastWrite = now
        guard let pb = CMSampleBufferGetImageBuffer(sampleBuffer) else { return }
        var ci = CIImage(cvPixelBuffer: pb)
        let extent = ci.extent
        if extent.width > CGFloat(maxWidth) {
            let scale = CGFloat(maxWidth) / extent.width
            ci = ci.transformed(by: CGAffineTransform(scaleX: scale, y: scale))
        }
        guard let cg = ctx.createCGImage(ci, from: ci.extent) else { return }
        let rep = NSBitmapImageRep(cgImage: cg)
        guard let data = rep.representation(using: .jpeg, properties: [.compressionFactor: quality]) else { return }
        let tmp = outDir.appendingPathComponent("latest.jpg.tmp")
        let dst = outDir.appendingPathComponent("latest.jpg")
        do {
            try data.write(to: tmp)
            _ = try FileManager.default.replaceItemAt(dst, withItemAt: tmp)
            frames += 1
            if now - lastLog >= 1.0 {
                let meta: [String: Any] = [
                    "ts": Date().timeIntervalSince1970,
                    "width": Int(cg.width), "height": Int(cg.height),
                    "device": deviceName, "device_id": deviceID, "device_type": deviceType,
                    "selected_auto": selectedAuto,
                    "fps": Double(frames) / (now - lastLog),
                    "bytes": data.count
                ]
                let metaTmp = outDir.appendingPathComponent("meta.json.tmp")
                let metaDst = outDir.appendingPathComponent("meta.json")
                try? JSONSerialization.data(withJSONObject: meta).write(to: metaTmp)
                _ = try? FileManager.default.replaceItemAt(metaDst, withItemAt: metaTmp)
                frames = 0; lastLog = now
            }
        } catch { log("write error: \(error.localizedDescription)") }
    }
}
let sink = FrameSink(session: session, deviceName: device.localizedName, deviceID: device.uniqueID, deviceType: typeLabel(device))
output.setSampleBufferDelegate(sink, queue: DispatchQueue(label: "camera.frames", qos: .userInitiated))
guard session.canAddOutput(output) else { log("session.canAddOutput=false"); exit(4) }
session.addOutput(output); session.commitConfiguration(); log("output added, configuration committed")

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
