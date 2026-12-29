#!/bin/bash
# Signed, notarised, stapled DMG + zip for Apple silicon and Intel in dist/, with one latest-mac.yml for in-app updates.
# electron-builder signs, notarises and staples the apps; the DMGs are notarised here. Needs the Developer ID cert and a keychain
# profile named "notary" (xcrun notarytool store-credentials notary --apple-id <id> --team-id <team-id>).
# Intel on Apple silicon also needs Rosetta and: uv python install cpython-3.15-macos-x86_64-none
set -euo pipefail
cd "$(dirname "$0")/.."
export APPLE_KEYCHAIN_PROFILE=notary
for ARCH in arm64 x64; do [ -x "resources/python-$ARCH/bin/python3" ] || tools/make-python.sh "$ARCH"; done
if [ ! -x resources/sldl-x64 ]; then
  TMP=$(mktemp -d)
  gh release download v2.5.0 -R fiso64/slsk-batchdl -p sldl_osx-x64.zip -D "$TMP"
  unzip -oq "$TMP/sldl_osx-x64.zip" sldl -d "$TMP" && mv "$TMP/sldl" resources/sldl-x64 && chmod +x resources/sldl-x64
  rm -rf "$TMP"
fi
rm -rf dist
npx electron-builder --mac dmg zip --arm64 --x64 --publish never
for DMG in dist/*.dmg; do
  xcrun notarytool submit "$DMG" --keychain-profile notary --wait
  xcrun stapler staple "$DMG"
done
# fails the release if electron-builder skipped notarising
for APP in dist/mac-arm64/myPod.app dist/mac/myPod.app; do xcrun stapler validate "$APP"; spctl -a -vv "$APP"; done
echo "RELEASE OK: $(ls dist/*.dmg | tr '\n' ' ')"
