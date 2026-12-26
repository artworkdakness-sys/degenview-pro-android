// SPDX-License-Identifier: GPL-3.0-only
// Unofficial Android port. No network, orders or account access.
use degenview_chart_core::axis::price::{PriceAxis, marks, min_gap};
use degenview_market_core::Kline;
use eframe::egui::*;
use winit::platform::android::activity::AndroidApp;

#[unsafe(no_mangle)]
fn android_main(app: AndroidApp) {
    let options = eframe::NativeOptions {
        android_app: Some(app), run_and_return: false, ..Default::default()
    };
    eframe::run_native("DegenView Pro", options, Box::new(|_| Ok(Box::new(Tablet::new())))).expect("Android renderer");
}

fn demo() -> Vec<Kline> {
    let mut seed = 12345u32;
    let mut last = 3340.0_f64;
    (0..14400_i64).map(|i| {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        let open = last;
        last += (seed as f64 / u32::MAX as f64 - 0.5) * 1.5 + 0.07*(i as f64/51.).sin();
        Kline { open_time:i*60000, close_time:(i+1)*60000-1, open, close:last,
            high:open.max(last)+0.23, low:open.min(last)-0.19, volume:1.0 }
    }).collect()
}
fn aggregate(input:&[Kline], minutes:usize)->Vec<Kline> {
    input.chunks(minutes).map(|chunk| {
        let mut candle=chunk[0].clone();
        for next in &chunk[1..] { candle.absorb(next); candle.close_time=next.close_time; }
        candle
    }).collect()
}
struct Tablet { raw: Vec<Kline>, bars: Vec<Kline>, tf:usize, count:f32, offset:f32, ema:bool, level:Option<f64>, placing:bool }
impl Tablet {
    fn new()->Self {
        let raw=demo();
        Self {bars:aggregate(&raw,5), raw,tf:5,count:90.,offset:0.,ema:true,level:None,placing:false}
    }
}
impl eframe::App for Tablet {
    fn update(&mut self, ctx:&Context, _: &mut eframe::Frame) {
        let bg=Color32::from_rgb(13,19,30);
        let mint=Color32::from_rgb(41,204,172);
        let gold=Color32::from_rgb(246,190,94);
        let muted=Color32::from_rgb(155,173,199);
        TopBottomPanel::top("tools").show(ctx,|ui| {
            ui.spacing_mut().interact_size.y=36.;
            ui.horizontal_wrapped(|ui| {
                ui.heading("DegenView");ui.colored_label(mint,"PRO");ui.separator();
                for (tf,label) in [(1,"1m"),(5,"5m"),(15,"15m"),(60,"1h")] {
                    if ui.selectable_label(self.tf==tf,label).clicked(){
                        self.tf=tf;self.bars=aggregate(&self.raw,tf);self.offset=0.;
                    }
                }
                ui.toggle_value(&mut self.ema,"EMA 9 / 21");
                ui.toggle_value(&mut self.placing,"Level");
                if ui.button("Hapus level").clicked(){self.level=None;self.placing=false;}
                if ui.button("  -  ").clicked(){self.count*=1.25;}
                if ui.button("  +  ").clicked(){self.count*=0.8;}
                if ui.button("Reset").clicked(){self.offset=0.;self.count=90.;}
            });
        });
        TopBottomPanel::bottom("status").show(ctx,|ui|{ui.horizontal_wrapped(|ui|{
            ui.colored_label(gold,"SIMULASI  /  OFFLINE");ui.label("DegenView Pro 0.1   ·   Port Android tidak resmi   ·   GPL-3.0");
        });});
        CentralPanel::default().frame(Frame::NONE.fill(bg)).show(ctx,|ui|{
            let (res,p)=ui.allocate_painter(ui.available_size(),Sense::click_and_drag());
            let r=res.rect.shrink2(vec2(12.,32.));let w=r.width()-76.;if w<80.||r.height()<60.{return;}
            let (zoom,scroll)=ctx.input(|i|(i.zoom_delta(),i.smooth_scroll_delta.y));
            self.count=(self.count/zoom*(1.-scroll*0.002).clamp(0.7,1.3)).clamp(20.,220.);
            let n=self.count as usize;let dx=w/n as f32;
            if res.dragged(){self.offset+=res.drag_delta().x/dx;}
            self.offset=self.offset.clamp(0.,(self.bars.len()-n) as f32);
            let end=self.bars.len()-self.offset as usize;let start=end-n;let bars=&self.bars[start..end];
            let hi=bars.iter().map(|b|b.high).fold(f64::NEG_INFINITY,f64::max);
            let lo=bars.iter().map(|b|b.low).fold(f64::INFINITY,f64::min);
            let y=|v:f64|((hi-v)/(hi-lo)) as f32*r.height();
            let line=|a,b,color|{p.line_segment([a,b],Stroke::new(1.,color));};
            let text=|a,s:String,col|{p.text(a,Align2::LEFT_CENTER,s,FontId::monospace(12.),col);};
            text(pos2(r.left(),r.top()-16.),format!("XAUUSD  /  {}m    C {:.2}    SIMULASI",self.tf,bars[n-1].close),gold);
            let right=r.left()+w;
            for m in marks(&PriceAxis{top:hi,bottom:lo,height:r.height(),min_gap:min_gap(14.),decimals:Some(2),logarithmic:false,y:&y}) {
                let h=r.top()+y(m.value);line(pos2(r.left(),h),pos2(right,h),Color32::from_rgb(32,43,60));
                text(pos2(right+7.,h),format!("{:.2}",m.value),if m.bold{Color32::WHITE}else{muted});
            }
            for (j,b) in bars.iter().enumerate(){
                let x=r.left()+dx*(j as f32+0.5);let col=if b.is_up(){mint}else{Color32::from_rgb(245,97,123)};
                line(pos2(x,r.top()+y(b.high)),pos2(x,r.top()+y(b.low)),col);
                let h=r.top()+y(b.open.max(b.close));
                p.rect_filled(Rect::from_min_size(pos2(x-dx*0.34,h),vec2((dx*0.68).max(1.),(y(b.close)-y(b.open)).abs().max(1.))),0.,col);
                if j%(80./dx).ceil() as usize==0 {let m=b.open_time/60000;text(pos2(x,r.bottom()+17.),format!("{:02}:{:02}",m/60%24,m%60),muted);}
            }
            if self.ema {for (period,col) in [(9.,gold),(21.,Color32::LIGHT_BLUE)]{
                let mut ema=self.bars[0].close;let mut prev=None;
                for (i,b) in self.bars[..end].iter().enumerate(){ema+=(b.close-ema)*2./(period+1.);
                    if i>=start {let point=pos2(r.left()+dx*((i-start) as f32+0.5),r.top()+y(ema));
                    if let Some(last)=prev{p.with_clip_rect(r).line_segment([last,point],Stroke::new(1.4,col));}prev=Some(point);}
                }
            }}
            if self.placing && res.clicked(){if let Some(pt)=res.interact_pointer_pos().filter(|pt|r.contains(*pt)){
                self.level=Some(hi-((pt.y-r.top())/r.height()) as f64*(hi-lo));self.placing=false;
            }}
            if let Some(v)=self.level.filter(|v|*v>=lo&&*v<=hi){let h=r.top()+y(v);line(pos2(r.left(),h),pos2(right,h),gold);text(pos2(r.left(),h-9.),format!("{v:.2}"),gold);}
        });
    }
}
