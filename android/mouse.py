# SPDX-License-Identifier: GPL-3.0-only
"""Stage a private copy of the locked winit Android backend for this build."""
import os
from pathlib import Path
import shutil
import subprocess

# Android sends both Down and ButtonPress on some mice. Only forward edges.
state = '''
fn buttons(old: u32, raw: u32, down: bool, end: bool, moving: bool) -> (u32, u32) {
    let mask = raw & 31;
    let new = if end { 0 } else if mask != 0 { mask } else if down { 1 }
        else if moving { old } else { 0 };
    (new, old ^ new)
}
#[test]
fn press_drag_release() {
    assert_eq!(buttons(0,1,true,false,false),(1,1));
    assert_eq!(buttons(1,1,false,false,false),(1,0));
    assert_eq!(buttons(1,0,false,false,true),(1,0));
    assert_eq!(buttons(1,0,false,true,false),(0,1));
    assert_eq!(buttons(0,0,false,true,false),(0,0));
}
#[test]
fn right_middle_and_cancel() {
    assert_eq!(buttons(0,2,true,false,false),(2,2));
    assert_eq!(buttons(2,6,false,false,false),(6,4));
    assert_eq!(buttons(6,4,false,false,false),(4,2));
    assert_eq!(buttons(4,4,false,true,false),(0,4));
    assert_eq!(buttons(0,0,true,false,false),(1,1));
}
'''
handler = '''
                use android_activity::input::{Axis, Source, ToolType};
                use event::{ElementState, MouseButton, MouseScrollDelta, WindowEvent};
                let action = motion_event.action();
                if motion_event.pointer_count() > 0 {
                    let ptr = motion_event.pointer_at_index(0);
                    if matches!(ptr.tool_type(), ToolType::Mouse) || matches!(motion_event.source(), Source::Mouse) {
                        let mut emit = |event| callback(event::Event::WindowEvent { window_id, event }, self.window_target());
                        if matches!(action, MotionAction::HoverEnter) {
                            emit(WindowEvent::CursorEntered { device_id });
                        }
                        if !matches!(action, MotionAction::HoverExit | MotionAction::Cancel) {
                            let position = PhysicalPosition { x: ptr.x() as f64, y: ptr.y() as f64 };
                            emit(WindowEvent::CursorMoved { device_id, position });
                        }
                        if matches!(action, MotionAction::Scroll) {
                            let delta = MouseScrollDelta::LineDelta(ptr.axis_value(Axis::Hscroll), ptr.axis_value(Axis::Vscroll));
                            emit(WindowEvent::MouseWheel { device_id, delta, phase: event::TouchPhase::Moved });
                        }
                        if matches!(action, MotionAction::HoverExit) {
                            emit(WindowEvent::CursorLeft { device_id });
                        }
                        let old = self.mouse_mask;
                        let (new, changed) = if matches!(action, MotionAction::HoverExit | MotionAction::Scroll) {
                            (old, 0)
                        } else {
                            buttons(old, motion_event.button_state().0, matches!(action, MotionAction::Down),
                                matches!(action, MotionAction::Up | MotionAction::Cancel), matches!(action, MotionAction::Move))
                        };
                        for (bit, button) in [(1,MouseButton::Left),(2,MouseButton::Right),(4,MouseButton::Middle),(8,MouseButton::Back),(16,MouseButton::Forward)] {
                            if changed & bit != 0 {
                                let state = if new & bit == 0 { ElementState::Released } else { ElementState::Pressed };
                                emit(WindowEvent::MouseInput { device_id, state, button });
                            }
                        }
                        self.mouse_mask = new;
                        return InputStatus::Handled;
                    }
                }
'''
Path('android/mouse_test.rs').write_text(state)
subprocess.run(['rustc','+stable','--test','android/mouse_test.rs','-o','android/mouse_test'],check=True)
subprocess.run(['android/mouse_test'],check=True)
subprocess.run(['cargo','+stable','fetch','--target','aarch64-linux-android'],check=True)
home = Path(os.environ.get('CARGO_HOME',Path.home()/'.cargo'))
source, = (home/'registry/src').glob('*/winit-0.30.13')
dest = Path('android/winit')
shutil.copytree(source,dest)
backend = dest/'src/platform_impl/android/mod.rs'
code = backend.read_text()
for before, after in [
    ('    pending_redraw: bool,','    mouse_mask: u32,\n    pending_redraw: bool,'),
    ('            pending_redraw: false,','            mouse_mask: 0,\n            pending_redraw: false,'),
    ('MainEvent::LostFocus => {','MainEvent::LostFocus => {\n                    self.mouse_mask = 0;'),
    ('let phase = match motion_event.action() {',handler+'\n                let phase = match motion_event.action() {')]:
    assert code.count(before)==1, before
    code = code.replace(before,after)
backend.write_text(code+'\n'+state)
with open('Cargo.toml','a') as f:
    f.write('\n[patch.crates-io.winit]\npath = "android/winit"\n')
manifest = Path('android/AndroidManifest.xml')
manifest.write_text(manifest.read_text().replace('id.degenview.pro.desktop"','id.degenview.pro.desktop.mouse"').replace('0.2.0-alpha','0.2.1-alpha').replace('android:versionCode="1"','android:versionCode="2"').replace('android:label="DegenView Pro"','android:label="DegenView Pro 0.2.1"'))
