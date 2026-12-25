#!/usr/bin/python3
"""Hapana: a small, local-only, animated desktop companion."""
import argparse
import fcntl
import math
import os
import random
import sys
import time
from pathlib import Path

# XWayland permits positioning desktop windows under GNOME Wayland.
if os.environ.get("DISPLAY") and "GDK_BACKEND" not in os.environ:
    os.environ["GDK_BACKEND"] = "x11"

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import cairo
from ollama_client import MODEL, OllamaError, check_model
from chat_window import ChatWindow

W, H = 184, 178
COLORS = {"ink": "#162d43", "soft": "#25465a", "white": "#f5fbff",
          "blue": "#a7e2ee", "teal": "#45efd4", "yellow": "#ffca78"}

def color(cr, hexcode, alpha=1):
    hexcode = COLORS.get(hexcode, hexcode).lstrip("#")
    cr.set_source_rgba(*(int(hexcode[i:i+2], 16)/255 for i in (0,2,4)), alpha)

def rounded(cr,x,y,w,h,r):
    r=min(r,w/2,h/2)
    cr.new_sub_path()
    for cx,cy,ang in [(x+w-r,y+r,-90),(x+w-r,y+h-r,0),(x+r,y+h-r,90),(x+r,y+r,180)]:
        cr.arc(cx,cy,r,math.radians(ang),math.radians(ang+90))
    cr.close_path()

def shape(cr,fill,outline=None,width=2):
    color(cr,fill)
    if outline:
        cr.fill_preserve(); color(cr,outline); cr.set_line_width(width); cr.stroke()
    else: cr.fill()

def rect(cr,x,y,w,h,r,fill,outline=None,width=2):
    rounded(cr,x,y,w,h,r); shape(cr,fill,outline,width)

def ellipse(cr,x,y,rx,ry,fill,alpha=1):
    cr.save(); cr.translate(x,y); cr.scale(rx,ry); cr.arc(0,0,1,0,math.tau)
    color(cr,fill,alpha); cr.fill(); cr.restore()

def line(cr,points,c,width=3):
    cr.new_path(); cr.move_to(*points[0])
    for p in points[1:]: cr.line_to(*p)
    color(cr,c); cr.set_line_width(width); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.stroke()

def gradient(cr,x,y,w,h,r,top,bottom,outline="ink"):
    rounded(cr,x,y,w,h,r)
    g=cairo.LinearGradient(x,y,x+w*.35,y+h)
    for n,hexcode in [(0,top),(1,bottom)]:
        hexcode=COLORS.get(hexcode,hexcode).lstrip("#")
        g.add_color_stop_rgb(n,*(int(hexcode[i:i+2],16)/255 for i in (0,2,4)))
    cr.set_source(g); cr.fill_preserve(); color(cr,outline); cr.set_line_width(2.5); cr.stroke()

def label(cr,txt,x,y,size,fill="white",bold=False):
    cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size); color(cr,fill)
    ext=cr.text_extents(txt); cr.move_to(x-ext.x_bearing-ext.width/2,y); cr.show_text(txt)

DEFAULT_SIZE=.42

def geometry(s):
    # Keep the greeting text readable without making the pet itself larger.
    w=round(max(W,W*s)); oy=max(0,40*(1-s))
    h=round(H*s+oy)
    return w,h,(w-W*s)/2,oy

def draw_bubble(cr,msg,x=92,y=3):
    rect(cr,x-88,y,176,31,12,"#39445f")
    cr.move_to(x-8,y+30); cr.line_to(x,y+38); cr.line_to(x+8,y+30); cr.close_path()
    shape(cr,"#39445f")
    label(cr,msg,x,y+20,11,"white",True)

def draw_pet(cr,t=0,state="walk",direction=1,message=""):
    walking=state in ("walk","follow"); sleeping=state=="sleep"; happy=state=="happy"
    phase=t*10
    bob=math.sin(phase*2)*1.6 if walking else math.sin(t*3)*.85
    jump=abs(math.sin(t*8))*10 if happy else 0
    outline="#685f79"; fur="#fff9ef"; pale="#eadbcf"; pink="#f7a7b9"; mint="#a5dfd2"
    ellipse(cr,92,163,30-jump*.5,4.5,"#635b73",.18)
    cr.save(); cr.translate(92,0); cr.scale(1 if direction>=0 else -1,1); cr.translate(-92,-jump+bob)
    if sleeping: cr.translate(0,3)
    # A curled spring tail, rounded and soft rather than mechanical.
    cr.new_path(); cr.move_to(117,135); cr.curve_to(150,140,152,109+math.sin(t*4)*5,140,111)
    color(cr,outline); cr.set_line_width(10); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.stroke_preserve()
    color(cr,pale); cr.set_line_width(6); cr.stroke()
    # Little padded feet, swinging opposite each other as Hapana walks.
    for i,x in enumerate((78,106)):
        stride=math.sin(phase+i*math.pi)*7 if walking else 0
        lift=max(0,math.cos(phase+i*math.pi))*4 if walking else 0
        line(cr,[(x,141),(x+stride*.6,151-lift)],outline,9)
        gradient(cr,x+stride-10,149-lift,20,12,6,fur,pale,outline)
        ellipse(cr,x+stride,156-lift,4,2,pink)
    # Squishy tiny body, collar and heart-shaped pendant.
    gradient(cr,68,109,48,42,21,fur,pale,outline)
    for i,x in enumerate((66,118)):
        swing=math.sin(phase+i*math.pi)*4 if walking else 0
        cr.save(); cr.translate(x,121); cr.rotate((-.6 if i==0 else .6)*(.9 if happy else .3)+swing*.06)
        gradient(cr,-5,-1,11,21,5,fur,pale,outline)
        ellipse(cr,0,15,3,4,pink,.7); cr.restore()
    rect(cr,76,119,32,9,4,mint,outline,1.4)
    cr.move_to(92,134); cr.curve_to(78,127,87,121,92,127); cr.curve_to(97,121,106,127,92,134); cr.close_path()
    shape(cr,pink,outline,1.2)
    # Oversized marshmallow helmet with softly rounded kitten ears.
    for sign in (-1,1):
        cr.save(); cr.translate(92,0); cr.scale(sign,1)
        cr.move_to(21,80); cr.curve_to(23,62,28,42,34,42)
        cr.curve_to(40,42,51,60,54,78); cr.close_path()
        shape(cr,fur,outline,2.4)
        cr.move_to(29,70); cr.curve_to(30,59,33,49,36,49); cr.curve_to(40,51,45,62,47,72); cr.close_path(); shape(cr,pink)
        cr.restore()
    gradient(cr,47,60,90,65,30,fur,"#e8dbd5",outline)
    gradient(cr,54,72,76,44,20,"#3c4b64","#29354c",outline)
    # Soft, glassy eyes and little pink cheeks.
    blinking=(t%4.8)>4.64
    for x in (76,108):
        if sleeping or blinking:
            line(cr,[(x-6,95),(x,97),(x+6,95)],mint,2.8)
        elif happy:
            cr.new_path(); cr.arc(x,95,6,math.pi,math.tau); color(cr,mint); cr.set_line_width(3); cr.stroke()
        else:
            ellipse(cr,x,92,8.8,10.5,"#182738")
            ellipse(cr,x,92,7,9,mint)
            ellipse(cr,x,94,4.7,5.5,"#527c83")
            ellipse(cr,x-2,88,3,3,"#ffffff")
            ellipse(cr,x+3,95,1.4,1.4,"#ffffff",.85)
        ellipse(cr,x-8 if x==76 else x+8,105,5,2.6,pink,.95)
    # Tiny cat mouth, nose and rosy face accents.
    cr.move_to(89,99); cr.line_to(95,99); cr.line_to(92,102); cr.close_path(); shape(cr,pink)
    cr.new_path(); cr.move_to(92,102); cr.curve_to(91,106,88,106,87,103)
    cr.move_to(92,102); cr.curve_to(93,106,96,106,97,103)
    color(cr,mint); cr.set_line_width(1.5); cr.stroke()
    ellipse(cr,92,65,10,2.2,"#ffffff",.9)
    cr.restore()
    if sleeping:
        label(cr,"z",139,72,14,outline,True); label(cr,"Z",150,57,19,outline,True)
    if message: draw_bubble(cr,message)

def cpu_sample():
    try:
        values=list(map(int,Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))
        return sum(values),values[3]+values[4]
    except (OSError,ValueError,IndexError): return None

def get_status(cpu_percent=None):
    battery=None
    for p in Path("/sys/class/power_supply").glob("*"):
        try:
            if (p/"type").read_text().strip()=="Battery":
                battery=int((p/"capacity").read_text().strip()); break
        except (OSError,ValueError): pass
    parts=[]
    if cpu_percent is not None: parts.append(f"CPU {cpu_percent}%")
    if battery is not None: parts.append(f"Battery {battery}%")
    return " | ".join(parts) or "All systems ready"

def config_dir():
    return Path(os.environ.get("XDG_CONFIG_HOME",Path.home()/".config"))

def autostart_path():
    return config_dir()/"autostart"/"hapana.desktop"

def toggle_autostart(enabled):
    p=autostart_path()
    if enabled:
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text("[Desktop Entry]\nType=Application\nName=Hapana\nExec=/usr/bin/hapana\nX-GNOME-Autostart-enabled=true\n")
    else: p.unlink(missing_ok=True)

class Pet(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("Hapana Desktop Pet"); self.set_decorated(False)
        self.set_resizable(False); self.set_keep_above(True); self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True); self.set_accept_focus(False); self.set_focus_on_map(False)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY); self.stick(); self.set_app_paintable(True)
        self.set_visual(self.get_screen().get_rgba_visual() or self.get_screen().get_system_visual())
        self.scale_factor_pet=DEFAULT_SIZE; self.speed=46.; self.mode="roam"; self.direction=1
        self.state="idle"; self.message="Click me to chat!"; self.message_until=time.monotonic()+5
        self.chat_window=None
        self.x=self.y=0.; self.target=None; self.drag=None; self.last=time.monotonic()
        self.next_change=self.last+2; self.happy_until=0.; self.last_pointer=None; self.last_activity=self.last
        self.cpu_last=cpu_sample(); self.cpu_percent=None; self.cpu_time=self.last
        self.resize_pet(DEFAULT_SIZE)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK|Gdk.EventMask.POINTER_MOTION_MASK)
        self.connect("draw",self.on_draw); self.connect("button-press-event",self.on_press)
        self.connect("button-release-event",self.on_release); self.connect("motion-notify-event",self.on_motion)
        self.connect("realize",self.on_realize); self.connect("destroy",lambda *_:Gtk.main_quit())
        self.connect("size-allocate",lambda *_:self.update_input_shape())
        self.show_all()
        a=self.area(); self.x=a.x+max(0,a.width-self.get_size()[0]-16)
        self.y=a.y+max(0,a.height-self.get_size()[1]-8)
        self.move(int(self.x),int(self.y))
        GLib.timeout_add(40,self.tick)
    def area(self):
        d=self.get_display(); m=d.get_primary_monitor() or d.get_monitor(0)
        return m.get_workarea()
    def on_realize(self,*_):
        self.update_input_shape()
    def update_input_shape(self):
        win=self.get_window()
        if win:
            s=self.scale_factor_pet; _,_,ox,oy=geometry(s)
            try:
                region=cairo.Region(cairo.RectangleInt(int(ox+35*s),int(oy+34*s),math.ceil(118*s),math.ceil(136*s)))
                win.input_shape_combine_region(region,0,0)
            except (TypeError,AttributeError): pass
    def resize_pet(self,s):
        self.scale_factor_pet=s
        w,h,_,_=geometry(s)
        self.set_size_request(w,h)
        self.resize(w,h); self.target=None; self.update_input_shape()
        if self.get_realized():
            self.x,self.y=self.clamp(self.x,self.y); self.move(round(self.x),round(self.y))
    def say(self,msg,seconds=3):
        self.message=msg; self.message_until=time.monotonic()+seconds
    def on_draw(self,_,cr):
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0,0,0,0); cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        w,h,ox,oy=geometry(self.scale_factor_pet)
        now=time.monotonic()
        cr.save(); cr.translate(ox,oy); cr.scale(self.scale_factor_pet,self.scale_factor_pet)
        draw_pet(cr,now,self.state,self.direction)
        cr.restore()
        if self.chat_window and self.chat_window.busy:
            draw_bubble(cr,"Thinking" + "."*(1+int(now*2)%3),w/2)
        elif now<self.message_until: draw_bubble(cr,self.message,w/2)
        return False
    def bounds(self):
        a=self.area(); w,h,ox,_=geometry(self.scale_factor_pet)
        margin=ox+32*self.scale_factor_pet
        return (a.x-margin,a.x+max(0,a.width-w)+margin,
                a.y,a.y+max(0,a.height-h)+2*self.scale_factor_pet)
    def clamp(self,x,y):
        x0,x1,y0,y1=self.bounds(); return max(x0,min(x1,x)),max(y0,min(y1,y))
    def tick(self):
        now=time.monotonic(); dt=min(.12,now-self.last); self.last=now
        if now-self.cpu_time>=2:
            current=cpu_sample()
            if current and self.cpu_last:
                total=current[0]-self.cpu_last[0]; idle=current[1]-self.cpu_last[1]
                if total>0: self.cpu_percent=max(0,min(100,round(100*(total-idle)/total)))
            self.cpu_last=current; self.cpu_time=now
        try:
            pointer=self.get_display().get_default_seat().get_pointer().get_position()
            pos=(pointer[-2],pointer[-1])
        except (AttributeError,TypeError): pos=None
        if pos!=self.last_pointer:
            self.last_pointer=pos; self.last_activity=now
        if self.drag:
            self.state="idle"
        elif now<self.happy_until:
            self.state="happy"
        elif self.chat_window and (self.chat_window.busy or self.chat_window.get_visible()):
            self.state="idle"
        elif self.mode=="pause":
            self.state="idle"
        elif now-self.last_activity>90 and self.mode=="roam":
            self.state="sleep"
        elif self.mode=="follow" and pos:
            # Keep a little distance so the pet does not obstruct clicking.
            w,h,ox,oy=geometry(self.scale_factor_pet)
            tx=pos[0]-w*.5+30
            ty=pos[1]-h*.65+24
            self.travel(*self.clamp(tx,ty),dt,follow=True)
        else:
            if now>=self.next_change:
                if self.target:
                    self.target=None; self.next_change=now+random.uniform(2,5)
                else:
                    lo,hi,y0,y1=self.bounds()
                    self.target=(random.uniform(lo,hi),self.clamp(self.x,self.y)[1])
                    self.next_change=now+random.uniform(6,13)
            if self.target:
                if self.travel(*self.target,dt): self.target=None; self.next_change=now+random.uniform(2,5)
            else: self.state="idle"
        self.queue_draw(); return True
    def travel(self,tx,ty,dt,follow=False):
        dx,dy=tx-self.x,ty-self.y; dist=math.hypot(dx,dy)
        if dist<(28 if follow else 3):
            self.state="idle"; return True
        self.direction=1 if dx>=0 else -1
        step=min(dist,self.speed*(1.7 if follow else 1)*dt)
        self.x,self.y=self.clamp(self.x+dx/dist*step,self.y+dy/dist*step)
        self.move(round(self.x),round(self.y)); self.state="follow" if follow else "walk"
        return False
    def on_press(self,_,event):
        if event.button==3: self.menu(event); return True
        if event.button==1:
            # Move manually so dragging works even for a non-focusable pet.
            self.drag=(event.x_root,event.y_root,self.x,self.y); return True
        return False
    def on_motion(self,_,event):
        if self.drag:
            ox,oy,x,y=self.drag
            if abs(event.x_root-ox)+abs(event.y_root-oy)>4:
                self.x,self.y=self.clamp(x+event.x_root-ox,y+event.y_root-oy)
                self.move(round(self.x),round(self.y)); self.target=None
        return True
    def on_release(self,_,event):
        if event.button==1 and self.drag:
            ox,oy,_,_=self.drag; self.drag=None
            if abs(event.x_root-ox)+abs(event.y_root-oy)<9:
                self.happy_until=time.monotonic()+1.1
                self.say("Let's chat!")
                self.open_chat()
        return True
    def open_chat(self):
        if self.chat_window is None:
            def avatar(widget,cr):
                w=widget.get_allocated_width(); h=widget.get_allocated_height()
                scale=min(w/120,h/135)
                cr.translate(w/2-92*scale,h/2-104*scale)
                cr.scale(scale,scale)
                draw_pet(cr,0.2,"idle")
                return False
            self.chat_window=ChatWindow(self,avatar)
        self.chat_window.show_chat()
    def set_mode(self,mode):
        self.mode=mode; self.target=None; self.next_change=time.monotonic()+.5
        self.say({"roam":"Let's go!","follow":"Following you!","pause":"Taking a break."}[mode])
    def menu(self,event):
        menu=Gtk.Menu()
        title=Gtk.MenuItem(label="Hapana • Desktop companion"); title.set_sensitive(False); menu.append(title)
        menu.append(Gtk.SeparatorMenuItem())
        def item(label,fn,parent=menu):
            it=Gtk.MenuItem(label=label); it.connect("activate",lambda *_:fn()); parent.append(it); return it
        item("Chat with Hapana",self.open_chat)
        menu.append(Gtk.SeparatorMenuItem())
        for mode,label_ in [("roam","Walk around"),("follow","Follow mouse"),("pause","Stay here")]:
            it=Gtk.CheckMenuItem(label=label_); it.set_draw_as_radio(True); it.set_active(self.mode==mode)
            it.connect("activate",lambda _,m=mode:self.set_mode(m)); menu.append(it)
        item("Say hello",lambda:self.say("Hello, human!"))
        item("System status",lambda:self.say(get_status(self.cpu_percent),6))
        size_menu=Gtk.Menu(); parent=Gtk.MenuItem(label="Pet size"); parent.set_submenu(size_menu); menu.append(parent)
        for s,label_ in [(.42,"Tiny (default)"),(.60,"Mini"),(.80,"Small"),(1.,"Normal"),(1.5,"Large")]: item(label_,lambda s=s:self.resize_pet(s),size_menu)
        speed_menu=Gtk.Menu(); parent=Gtk.MenuItem(label="Walking speed"); parent.set_submenu(speed_menu); menu.append(parent)
        for v,label_ in [(26,"Relaxed"),(46,"Normal"),(80,"Fast")]: item(label_,lambda v=v:setattr(self,"speed",v),speed_menu)
        start=Gtk.CheckMenuItem(label="Start when I log in"); start.set_active(autostart_path().exists())
        def login_change(widget):
            try: toggle_autostart(widget.get_active()); self.say("Login preference saved")
            except OSError: self.say("Could not save preference")
        start.connect("toggled",login_change); menu.append(start)
        menu.append(Gtk.SeparatorMenuItem()); item("Quit Hapana",self.destroy)
        menu.show_all(); menu.popup_at_pointer(event)

def render_preview(path):
    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,W*3,H*3)
    cr=cairo.Context(surface); cr.scale(3,3); draw_pet(cr,.4,"happy",1,"Hi! I'm Hapana.")
    surface.write_to_png(path)

def self_test():
    for state in ("walk","follow","sleep","happy","idle"):
        for direction in (-1,1):
            for t in (0,.25,1,5.1):
                surf=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H); cr=cairo.Context(surf)
                draw_pet(cr,t,state,direction,"Hello!")
                assert any(surf.get_data()), "Empty sprite"
    for s in (.42,.60,.80,1.,1.5):
        w,h,ox,oy=geometry(s)
        assert w>=W and ox>=0 and oy>=0
        assert abs(ox+W*s/2-w/2)<1 and abs(oy+H*s-h)<1
    print("Hapana animation rendering: PASS (40 poses; 5 size layouts)")
    print("System status:",get_status())

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-preview",metavar="FILE"); parser.add_argument("--self-test",action="store_true")
    parser.add_argument("--check-model",action="store_true",help="Check whether the local Ollama model is installed")
    args=parser.parse_args()
    if args.render_preview: render_preview(args.render_preview); return
    if args.self_test: self_test(); return
    if args.check_model:
        try:
            models=check_model()
            print("Ollama is reachable. Installed models:",", ".join(models) or "(none)")
            if MODEL not in models:
                print(f"Expected model {MODEL} not found.",file=sys.stderr); sys.exit(2)
            print(f"{MODEL} is ready for Hapana."); return
        except OllamaError as exc:
            print(exc,file=sys.stderr); sys.exit(1)
    ok,_=Gtk.init_check([])
    if not ok:
        print("Hapana needs a graphical Ubuntu session with X11 or XWayland.",file=sys.stderr); sys.exit(1)
    if Gdk.Display.get_default().get_name().startswith("wayland"):
        print("Hapana requires XWayland for free window positioning. Enable XWayland or log into an Xorg session.",file=sys.stderr); sys.exit(1)
    runtime=Path(os.environ.get("XDG_RUNTIME_DIR",config_dir()/"hapana")); runtime.mkdir(parents=True,exist_ok=True)
    lock=(runtime/"hapana.lock").open("a")
    try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: print("Hapana is already running."); return
    pet=Pet(); Gtk.main()

if __name__=="__main__": main()
