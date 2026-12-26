#!/usr/bin/env bash
set -euo pipefail
cd android
ndk=$ANDROID_HOME/ndk/28.2.13676358/toolchains/llvm/prebuilt/linux-x86_64/bin
export PATH="$ndk:$ANDROID_HOME/build-tools/35.0.0:$PATH"
export CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER=aarch64-linux-android28-clang
export CC_aarch64_linux_android=aarch64-linux-android28-clang
export AR_aarch64_linux_android=llvm-ar
cargo +stable build --target aarch64-linux-android
mkdir -p out/lib/arm64-v8a out/res/drawable-nodpi
cp ../assets/brand/DegenView-512-rounded.png out/res/drawable-nodpi/degenview.png
so=lib/arm64-v8a/libdegenview_pro.so
cp target/aarch64-linux-android/debug/libdegenview_pro.so out/$so
cd out
llvm-strip --strip-unneeded $so
llvm-nm -D $so > exports.txt
grep ' T ANativeActivity_onCreate' exports.txt
aapt2 compile --dir res -o res.zip
aapt2 link -I "$ANDROID_HOME/platforms/android-35/android.jar" --manifest ../AndroidManifest.xml -o raw.apk res.zip
zip -q raw.apk $so
zipalign -f 4 raw.apk aligned.apk
keytool -genkeypair -keystore debug.jks -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 3650 -dname 'CN=Android Debug,O=Android,C=US' -storepass android -keypass android
apksigner sign --ks debug.jks --ks-pass pass:android --out DegenView-Pro.apk aligned.apk
apksigner verify --verbose DegenView-Pro.apk
aapt dump badging DegenView-Pro.apk
sha256sum DegenView-Pro.apk
