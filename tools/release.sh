#!/bin/bash
# Signed, notarised, stapled DMG + zip in dist/. Needs the Developer ID cert and a keychain profile named "notary"
# (xcrun notarytool store-credentials notary --apple-id <id> --team-id <team-id>).
set -euo pipefail
cd "$(dirname "$0")/.."
ARCH="${1:-arm64}"   # arm64 (Apple Silicon) or x64 (Intel)
case "$ARCH" in
  arm64) OUT=dist; APP="$OUT/mac-arm64/myPod.app"; PYDIR=resources/python ;;
  x64) OUT=dist/x64; APP="$OUT/mac/myPod.app"; PYDIR=resources/python-x64 ;;
  *) echo "usage: $0 [arm64|x64]" >&2; exit 1 ;;
esac
rm -rf "$OUT"; mkdir -p "$OUT"
[ -x "$PYDIR/bin/python3" ] || tools/make-python.sh "$ARCH"
CONFIG=()
if [ "$ARCH" = x64 ]; then
  # Intel: the same build config as package.json, with the Intel Python and sldl.
  if [ ! -x resources/sldl-x64 ]; then
    TMP=$(mktemp -d)
    gh release download v2.5.0 -R fiso64/slsk-batchdl -p sldl_osx-x64.zip -D "$TMP"
    unzip -oq "$TMP/sldl_osx-x64.zip" sldl -d "$TMP" && mv "$TMP/sldl" resources/sldl-x64 && chmod +x resources/sldl-x64
    rm -rf "$TMP"
  fi
  node -e 'const b=require("./package.json").build; for (const r of b.extraResources) if (r.to==="python"||r.to==="sldl") r.from+="-x64"; b.directories={...b.directories,output:"dist/x64"}; require("fs").writeFileSync("dist/x64/builder.json",JSON.stringify(b))'
  CONFIG=(--config dist/x64/builder.json)
fi
npx electron-builder --mac dir --"$ARCH" ${CONFIG[@]+"${CONFIG[@]}"}
ditto -c -k --keepParent "$APP" "$OUT/app.zip"
xcrun notarytool submit "$OUT/app.zip" --keychain-profile notary --wait
xcrun stapler staple "$APP"
rm "$OUT/app.zip"
npx electron-builder --mac dmg zip --"$ARCH" --prepackaged "$APP" ${CONFIG[@]+"${CONFIG[@]}"}
DMG=$(ls "$OUT"/*.dmg)
xcrun notarytool submit "$DMG" --keychain-profile notary --wait
xcrun stapler staple "$DMG"
spctl -a -vv "$APP" 2>&1 | head -3
echo "RELEASE OK: $DMG"
