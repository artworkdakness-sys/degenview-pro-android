# SPDX-License-Identifier: GPL-3.0-only
"""Adapt the desktop checkout in a temporary build tree. No simulation fallback."""
from pathlib import Path


def change(name, before, after, count=1):
    path = Path(name)
    source = path.read_text()
    if source.count(before) != count:
        raise ValueError(f'Check upstream changes in {name}: {before[:60]}')
    path.write_text(source.replace(before, after))


change('Cargo.toml', '[lib]', '[lib]\ncrate-type = ["cdylib"]')
change('Cargo.toml', 'opt-level = 2', 'opt-level = 0')
change('src/lib.rs', 'pub fn run_gui()', '''
use winit::platform::android::activity::AndroidApp;
thread_local! {
    static ACTIVITY: std::cell::RefCell<Option<AndroidApp>> = const { std::cell::RefCell::new(None) };
}

#[unsafe(no_mangle)]
fn android_main(app: AndroidApp) {
    ACTIVITY.with(|slot| slot.replace(Some(app)));
    if let Err(error) = run_gui() { panic!("DegenView startup: {error}"); }
}

pub fn run_gui()''')
# Android's app-private storage belongs to the activity, not a shell HOME.
change('src/paths.rs', 'pub fn data_dir() -> Option<PathBuf> {', '''pub fn data_dir() -> Option<PathBuf> {
    if let Some(dir) = ANDROID_DIR.get() { return Some(dir.join("data")); }''')
change('src/paths.rs', 'pub fn cache_dir() -> Option<PathBuf> {', '''pub fn cache_dir() -> Option<PathBuf> {
    if let Some(dir) = ANDROID_DIR.get() { return Some(dir.join("cache")); }''')
with open('src/paths.rs', 'a') as file:
    file.write('\npub static ANDROID_DIR: std::sync::OnceLock<PathBuf> = std::sync::OnceLock::new();\n')
change('src/lib.rs','    ACTIVITY.with(|slot| slot.replace(Some(app)));','''    if let Some(path) = app.internal_data_path() { let _ = paths::ANDROID_DIR.set(path); }
    ACTIVITY.with(|slot| slot.replace(Some(app)));''')
lib = Path('src/lib.rs').read_text()
start = lib.index('            viewport: egui::ViewportBuilder::default()')
stop = lib.index('            ..Default::default()',start)
change('src/lib.rs', lib[start:stop], '''            android_app: ACTIVITY.with(|slot| slot.borrow().clone()),
            run_and_return: false,
            viewport: egui::ViewportBuilder::default().with_title("DegenView Pro").with_icon(icon.clone()),
''')
change('src/lib.rs', 'let window = creation.egui_ctx.clone();', '''let window = creation.egui_ctx.clone();
                window.set_embed_viewports(true);''')
# Show the real active chart directly on the visible native surface.
change('src/app/mod.rs','        self.sync_viewports(ctx);','')
change('src/app/mod.rs','        self.sync_viewports(&ctx);','        self.sync_viewports(&ctx, ui);')
change('src/app/window.rs','fn sync_viewports(&self, ctx: &egui::Context)', 'fn sync_viewports(&self, ctx: &egui::Context, root: &mut egui::Ui)')
win = Path('src/app/window.rs').read_text()
start = win.index('            ctx.show_viewport_deferred(')
stop = win.index('        // With a Pine Studio open',start)
change('src/app/window.rs',win[start:stop],'''            let _ = builder;
            show_window(root, &env, window_id, chart_info.clone());
            break;
        }
''')
change('android/AndroidManifest.xml','id.degenview.pro"','id.degenview.pro.desktop"')
change('android/AndroidManifest.xml','0.1.0','0.2.0-alpha')
change('android/AndroidManifest.xml','<application ','''<uses-permission android:name="android.permission.INTERNET" />
  <application ''')
change('android/build.sh','cargo +stable build --target aarch64-linux-android','''export CXX_aarch64_linux_android=aarch64-linux-android28-clang++
export CARGO_TARGET_DIR="$PWD/target"
cargo +stable build --manifest-path ../Cargo.toml -p degenview --lib --target aarch64-linux-android --features winit/android-native-activity''')
change('android/build.sh','debug/libdegenview_pro.so','debug/libdegenview.so')
