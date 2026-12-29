#!/bin/bash
# 一键重建 AITutorAir.app，安装到 /Applications，并更新桌面快捷方式。
# 用法：bash tutor/build_board_app.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP="$ROOT/tutor/build/AITutorAir.app"
INSTALL_APP="/Applications/AITutorAir.app"
ICON="$ROOT/tutor/assets/app_icon.icns"

rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
if [ -f "$ICON" ]; then
  cp "$ICON" "$APP/Contents/Resources/AppIcon.icns"
fi

cat > "$APP/Contents/MacOS/launcher" <<EOF
#!/bin/bash
ROOT="$ROOT"
OUT="\$HOME/Library/Application Support/SkydiveTutor"
mkdir -p "\$OUT"
cd "\$ROOT" || exit 1
exec "\$ROOT/.venv/bin/python" "\$ROOT/tutor/board.py" >> "\$OUT/board_launcher.log" 2>&1
EOF
chmod +x "$APP/Contents/MacOS/launcher"

cat > "$APP/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>CFBundleDevelopmentRegion</key><string>zh_CN</string>
	<key>CFBundleDisplayName</key><string>AITutorAir</string>
	<key>CFBundleExecutable</key><string>launcher</string>
	<key>CFBundleIconFile</key><string>AppIcon</string>
	<key>CFBundleIdentifier</key><string>ai.miniskydive.board</string>
	<key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
	<key>CFBundleName</key><string>AITutorAir</string>
	<key>CFBundlePackageType</key><string>APPL</string>
	<key>CFBundleShortVersionString</key><string>2.8.1</string>
	<key>CFBundleVersion</key><string>29</string>
	<key>LSMinimumSystemVersion</key><string>13.0</string>
	<key>LSMultipleInstancesProhibited</key><true/>
	<key>NSHighResolutionCapable</key><true/>
	<key>NSPrincipalClass</key><string>NSApplication</string>
	<key>NSCameraUsageDescription</key><string>用于查看纸质试卷。</string>
	<key>NSMicrophoneUsageDescription</key><string>用于监听孩子的提问并在本机识别为文字；音频不会上传。</string>
</dict>
</plist>
EOF

codesign --force --deep --sign - "$APP"
plutil -lint "$APP/Contents/Info.plist"

# 安装到系统“应用程序”目录（同一 bundle id，保留已有系统授权）
rm -rf "$INSTALL_APP"
ditto "$APP" "$INSTALL_APP"
codesign --force --deep --sign - "$INSTALL_APP"

# 桌面只保留最新的 AITutorAir 快捷方式，清理旧名软链
rm -f "$HOME/Desktop/MiniSkydive 解题板.app" "$HOME/Desktop/OpenSkydive.app" "$HOME/Desktop/openskydive.app" "$HOME/Desktop/AI 辅导.app" "$HOME/Desktop/AI 辅助.app"
rm -rf "$ROOT/tutor/build/AI 辅导.app"
ln -sfn "$INSTALL_APP" "$HOME/Desktop/AITutorAir.app"
echo "built: $APP"
echo "installed: $INSTALL_APP"
echo "desktop: $HOME/Desktop/AITutorAir.app"