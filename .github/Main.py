import os
if os.path.exists("/data/user/0/ru.iiec.pydroid3/files"):
    os.environ["KIVY_HOME"] = "/data/user/0/ru.iiec.pydroid3/files/kivy_home"
    os.makedirs(os.environ["KIVY_HOME"], exist_ok=True)
import json, uuid, time, hashlib, base64, socket, threading, hmac
from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle, Line, Triangle, Ellipse
from kivy.properties import NumericProperty
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

Window.clearcolor = (1,1,1,1)
BLUE, DARK, GREY, LIGHT = (0,.58,.96,1), (.05,.05,.08,1), (.45,.45,.5,1), (.93,.96,1,1)
BASE = "/data/user/0/ru.iiec.pydroid3/files" if os.path.exists("/data/user/0/ru.iiec.pydroid3/files") else "."
DATA, VAULT = os.path.join(BASE,"data.json"), os.path.join(BASE,"vault.enc")
PORT, MAX_SIZE = 5000, 10*1024*1024

def load():
    d = json.load(open(DATA,encoding="utf-8")) if os.path.exists(DATA) else {"profiles":{},"posts":[]}
    d.setdefault("relay",[]); d.setdefault("seen",[]); return d
def save(d): json.dump(d, open(DATA,"w",encoding="utf-8"), ensure_ascii=False)
def hash_pw(p): return hashlib.sha256(p.encode()).hexdigest()
def vault_key(pw,salt): return hashlib.pbkdf2_hmac("sha256",pw.encode(),salt,200000,32)
def crypt(data,key):
    out=bytearray()
    for i,b in enumerate(data):
        block=hashlib.sha256(key+(i//32).to_bytes(4,"big")).digest(); out.append(b^block[i%32])
    return bytes(out)
def reach_score(p):
    age=max(0,(time.time()-p.get("time",time.time()))/3600)
    return p["likes"]*3+p["smile"]*2+p["star"]*5+p["fire"]*4+p["views"]+max(0,50-age*2)

class Logo(Widget):
    def __init__(self,**kw):
        super().__init__(size_hint=(None,None),size=(150,150),**kw); self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.clear(); cx,cy=self.center
        with self.canvas:
            Color(*BLUE); RoundedRectangle(pos=(cx-65,cy-65),size=(130,130),radius=[28])
            Color(1,1,1,1)
            for i in range(4):
                y=cy-48+i*28
                RoundedRectangle(pos=(cx-52,y),size=(14,18),radius=[4])
                RoundedRectangle(pos=(cx+38,y),size=(14,18),radius=[4])
            Triangle(points=[cx-16,cy-24,cx-16,cy+24,cx+24,cy])
            Line(points=[cx-48,cy+48,cx+48,cy-48],width=5)

class Icon(Widget):
    bounce=NumericProperty(0)
    def __init__(self,name,color=BLUE,**kw):
        super().__init__(**kw); self.name,self.color=name,color
        self.bind(pos=self.draw,size=self.draw,bounce=self.draw)
    def draw(self,*a):
        self.canvas.clear(); cx=self.center_x; cy=self.center_y+self.bounce
        s=min(self.width,self.height)/2
        if s<=0: return
        with self.canvas:
            Color(*self.color)
            if self.name=="home":
                Line(points=[cx-s,cy,cx,cy+s,cx+s,cy],width=3)
                Line(points=[cx-s*.7,cy+s*.2,cx-s*.7,cy-s,cx+s*.7,cy-s,cx+s*.7,cy+s*.2],width=3)
            elif self.name=="film":
                Line(rounded_rectangle=(cx-s,cy-s*.8,s*2,s*1.6,6),width=3)
                Line(points=[cx-s*.55,cy-s*.8,cx-s*.55,cy+s*.8],width=2)
                Line(points=[cx+s*.55,cy-s*.8,cx+s*.55,cy+s*.8],width=2)
            elif self.name=="plus":
                Line(points=[cx-s,cy,cx+s,cy],width=4); Line(points=[cx,cy-s,cx,cy+s],width=4)
            elif self.name=="search":
                Line(circle=(cx-s*.2,cy+s*.2,s*.65),width=3)
                Line(points=[cx+s*.25,cy-s*.25,cx+s,cy-s],width=4)
            elif self.name=="profile":
                Line(circle=(cx,cy+s*.45,s*.42),width=3)
                Line(ellipse=(cx-s*.8,cy-s*1.25,s*1.6,s*1.15,0,180),width=3)

class Tab(ButtonBehavior,BoxLayout):
    def __init__(self,icon,text,**kw):
        super().__init__(orientation="horizontal",padding=6,spacing=2,size_hint_x=1,**kw)
        self.icon=Icon(icon,BLUE,size_hint_x=.5)
        self.label=Label(text=text,bold=True,color=(1,1,1,1),font_size=15,opacity=0,size_hint_x=.01)
        self.add_widget(self.icon); self.add_widget(self.label)
        self.active=False; self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear()
        if self.active:
            with self.canvas.before:
                Color(*BLUE); RoundedRectangle(pos=self.pos,size=self.size,radius=[30])
    def set_active(self,active,animate=True):
        self.active=active; self.icon.color=(1,1,1,1) if active else BLUE; self.icon.draw(); self.draw()
        Animation.cancel_all(self); Animation.cancel_all(self.label); Animation.cancel_all(self.icon)
        if animate:
            Animation(size_hint_x=2.0 if active else 1.0,d=.35,t="out_cubic").start(self)
            Animation(opacity=1 if active else 0,size_hint_x=.9 if active else .01,d=.3,t="out_cubic").start(self.label)
            if active:
                (Animation(bounce=9,d=.16,t="out_quad")+Animation(bounce=0,d=.22,t="out_bounce")).start(self.icon)
        else:
            self.size_hint_x=2.0 if active else 1.0
            self.label.opacity=1 if active else 0
            self.label.size_hint_x=.9 if active else .01

class Skeleton(Widget):
    glow=NumericProperty(.25)
    def __init__(self,**kw):
        super().__init__(size_hint_y=None,height=210,**kw)
        self.bind(pos=self.draw,size=self.draw,glow=self.draw)
        anim=Animation(glow=.75,d=.65,t="in_out_sine")+Animation(glow=.25,d=.65,t="in_out_sine")
        anim.repeat=True; anim.start(self); self.anim=anim
    def draw(self,*a):
        self.canvas.clear(); x,y,w=self.x,self.y,self.width
        with self.canvas:
            Color(.92,.94,.96,1); RoundedRectangle(pos=(x,y),size=(w,210),radius=[22])
            Color(.85,.88,.92,1); Ellipse(pos=(x+16,y+150),size=(46,46))
            RoundedRectangle(pos=(x+74,y+168),size=(w*.38,16),radius=[8])
            RoundedRectangle(pos=(x+74,y+142),size=(w*.24,13),radius=[6])
            RoundedRectangle(pos=(x+16,y+52),size=(w-32,76),radius=[16])
            RoundedRectangle(pos=(x+16,y+16),size=(w*.55,18),radius=[9])
            Color(1,1,1,self.glow); RoundedRectangle(pos=(x+w*self.glow,y),size=(70,210),radius=[22])

class UploadCard(BoxLayout):
    progress=NumericProperty(0)
    def __init__(self,**kw):
        super().__init__(orientation="vertical",size_hint_y=None,height=105,padding=14,spacing=6,**kw)
        self.add_widget(Label(text="Uploading Roats...",bold=True,color=DARK))
        self.percent=Label(text="0%",color=GREY); self.add_widget(self.percent)
        self.bind(pos=self.draw,size=self.draw,progress=self.draw)
    def draw(self,*a):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*LIGHT); RoundedRectangle(pos=self.pos,size=self.size,radius=[22])
            Color(.85,.9,.95,1); RoundedRectangle(pos=(self.x+14,self.y+13),size=(self.width-28,9),radius=[5])
            Color(*BLUE); RoundedRectangle(pos=(self.x+14,self.y+13),size=((self.width-28)*self.progress,9),radius=[5])
    def set_progress(self,value):
        Animation.cancel_all(self); Animation(progress=value,d=.25,t="out_cubic").start(self)
        self.percent.text=f"{int(value*100)}%"

class EmptyIcon(AnchorLayout):
    def __init__(self,name,**kw):
        super().__init__(size_hint_y=None,height=180,**kw)
        box=Widget(size_hint=(None,None),size=(160,160)); box.bind(pos=self.draw,size=self.draw)
        box.add_widget(Icon(name,BLUE)); self.add_widget(box)
    def draw(self,box,*a):
        box.canvas.before.clear(); cx,cy=box.center
        with box.canvas.before:
            Color(.9,.95,1,1); Ellipse(pos=(cx-75,cy-75),size=(150,150))
        for child in box.children: child.pos,child.size=(cx-45,cy-45),(90,90)

class Pill(ButtonBehavior,Label):
    def __init__(self,text,active=True,**kw):
        super().__init__(text=text,bold=True,size_hint_y=None,height=54,
                         color=(1,1,1,1) if active else DARK,**kw)
        self.active=active; self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*(BLUE if self.active else LIGHT)); RoundedRectangle(pos=self.pos,size=self.size,radius=[27])

class Record(ButtonBehavior,Widget):
    def __init__(self,**kw):
        super().__init__(size_hint=(None,None),size=(110,110),**kw); self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.clear(); cx,cy=self.center
        with self.canvas:
            Color(*BLUE); Ellipse(pos=(cx-55,cy-55),size=(110,110))
            Color(1,1,1,1); Ellipse(pos=(cx-42,cy-42),size=(84,84))
            Color(*BLUE); Line(circle=(cx,cy,42),width=3)

class Avatar(Widget):
    def __init__(self,letter="Y",**kw):
        super().__init__(size_hint=(None,None),size=(95,95),**kw)
        self.label=Label(text=letter,bold=True,font_size=38,color=(1,1,1,1))
        self.add_widget(self.label); self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear(); cx,cy=self.center
        with self.canvas.before:
            Color(*BLUE); Ellipse(pos=(cx-45,cy-45),size=(90,90))
            Color(1,1,1,1); Line(circle=(cx,cy,45),width=3)
        self.label.pos,self.label.size=self.pos,self.size

class ProCard(BoxLayout):
    def __init__(self,followers,**kw):
        super().__init__(orientation="vertical",size_hint_y=None,height=105,padding=14,spacing=6,**kw)
        self.followers=followers
        self.add_widget(Label(text="P   PRO        "+("LOCKED" if followers<100000 else "ON"),
                              bold=True,color=BLUE,font_size=20))
        self.add_widget(Label(text="Unlock creator tools",color=GREY,font_size=15))
        self.add_widget(Label(text=f"{followers} / 100K followers",color=GREY,font_size=14))
        self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*LIGHT); RoundedRectangle(pos=self.pos,size=self.size,radius=[22])
            Color(.85,.9,.95,1); RoundedRectangle(pos=(self.x+14,self.y+12),size=(self.width-28,7),radius=[4])
            Color(*BLUE); RoundedRectangle(pos=(self.x+14,self.y+12),
                size=((self.width-28)*min(1,self.followers/100000),7),radius=[4])

class Thumb(Widget):
    def __init__(self,views=0,image="",**kw):
        super().__init__(size_hint_y=None,height=135,**kw)
        self.image=image
        self.label=Label(text=f"Play {views}",color=(1,1,1,1),bold=True,font_size=13)
        if image and os.path.exists(image):
            self.photo=KivyImage(source=image,allow_stretch=True,keep_ratio=False)
            self.add_widget(self.photo)
        else: self.photo=None
        self.add_widget(self.label); self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear(); cx,cy=self.center
        with self.canvas.before:
            Color(.75,.88,1,1); RoundedRectangle(pos=self.pos,size=self.size,radius=[16])
            if not self.photo:
                Color(*BLUE); Triangle(points=[cx-14,cy-18,cx-14,cy+18,cx+18,cy])
        if self.photo: self.photo.pos,self.photo.size=self.pos,self.size
        self.label.pos,self.label.size=(self.x+6,self.y+4),(self.width-12,28)

class Yahya(App):
    def build(self):
        self.db,self.me,self.vault,self.vkey=load(),None,None,None
        self.selected=None; self.selected_photo=None; self.current=None
        self.root=BoxLayout(orientation="vertical",padding=12,spacing=8)
        self.content=BoxLayout(orientation="vertical",spacing=8); self.root.add_widget(self.content)
        self.make_nav(); self.root.add_widget(self.nav_bar)
        self.nav_bar.opacity=0; self.nav_bar.disabled=True
        self.show_login(); return self.root
    def make_nav(self):
        self.nav_bar=BoxLayout(size_hint_y=None,height=72,padding=6,spacing=4); self.tabs={}
        for icon,name,fn in [("home","Home",self.show_home),("film","Roats",self.show_roats),
                             ("plus","New",self.show_new),("search","Search",self.show_search),
                             ("profile","Profile",self.show_profile)]:
            tab=Tab(icon,name); tab.bind(on_press=lambda x,f=fn,n=name:self.go(n,f))
            self.tabs[name]=tab; self.nav_bar.add_widget(tab)
    def go(self,name,fn):
        if self.current==name: return
        self.current=name
        for n,tab in self.tabs.items(): tab.set_active(n==name)
        self.show_skeleton(fn)
    def show_skeleton(self,fn):
        self.content.clear_widgets()
        self.content.add_widget(Skeleton()); self.content.add_widget(Skeleton()); self.content.add_widget(Widget())
        Clock.schedule_once(lambda dt:fn(loading=False),.85)
    def clear(self): self.content.clear_widgets()
    def spacer(self): self.content.add_widget(Widget())
    def lbl(self,t,size=18,color=DARK,bold=False):
        l=Label(text=t,font_size=size,color=color,bold=bold,size_hint_y=None,height=48)
        self.content.add_widget(l); return l
    def btn(self,t,f,primary=True):
        b=Button(text=t,font_size=17,bold=primary,size_hint_y=None,height=56,
                 background_normal="",background_color=BLUE if primary else LIGHT,
                 color=(1,1,1,1) if primary else DARK)
        b.bind(on_press=lambda x:f()); self.content.add_widget(b); return b
    def inp(self,h,pw=False):
        i=TextInput(hint_text=h,multiline=False,password=pw,font_size=17,size_hint_y=None,height=54,
                    background_color=LIGHT,foreground_color=DARK)
        self.content.add_widget(i); return i
    def status(self,t): Clock.schedule_once(lambda dt:setattr(self.msg,"text",t))
    def post_list(self,posts,empty,icon="home"):
        if not posts:
            self.content.add_widget(EmptyIcon(icon)); self.lbl(empty,22,DARK,True)
            self.lbl("Be the first to share",16,GREY); self.spacer(); return
        scroll=ScrollView(); box=BoxLayout(orientation="vertical",size_hint_y=None,spacing=10)
        box.bind(minimum_height=box.setter("height"))
        for post in posts:
            box.add_widget(Label(text=f"@{post['owner']}\n{post['title']}",color=DARK,font_size=19,size_hint_y=None,height=75))
            if post.get("image") and os.path.exists(post["image"]):
                box.add_widget(KivyImage(source=post["image"],size_hint_y=None,height=300,
                                         allow_stretch=True,keep_ratio=True))
            row=BoxLayout(size_hint_y=None,height=50,spacing=4)
            for symbol,key in [("♥","likes"),("😊","smile"),("⭐","star"),("🔥","fire")]:
                b=Button(text=f"{symbol} {post[key]}",background_normal="",background_color=LIGHT,color=DARK)
                b.bind(on_press=lambda x,p=post,k=key:self.react(p,k)); row.add_widget(b)
            box.add_widget(row)
        scroll.add_widget(box); self.content.add_widget(scroll)
    def react(self,post,key):
        post[key]+=1; post["views"]+=1; save(self.db); self.show_home(loading=False)

    def enter_app(self):
        self.nav_bar.opacity=1; self.nav_bar.disabled=False; self.current="Home"
        for n,tab in self.tabs.items(): tab.set_active(n=="Home",animate=False)
        self.show_skeleton(lambda loading=False:self.show_home(loading=False))
    def show_home(self,loading=True):
        if loading: return self.go("Home",self.show_home)
        self.clear(); self.lbl("Yahya Media",28,BLUE,True); self.lbl("NO WIFI",15,GREY)
        self.post_list(sorted(self.db["posts"],key=reach_score,reverse=True),"No more publications","home")
    def show_roats(self,loading=True):
        if loading: return self.go("Roats",self.show_roats)
        self.clear(); self.lbl("Roats",30,DARK,True); self.lbl("For You    Following",16,GREY)
        roats=sorted([p for p in self.db["posts"] if p["type"]=="roats"],key=reach_score,reverse=True)
        self.post_list(roats,"No more Roats","film")
    def show_new(self,loading=True):
        if loading: return self.go("New",self.show_new)
        self.clear(); self.lbl("Create",28,DARK,True)
        toggle=BoxLayout(size_hint_y=None,height=54,spacing=6)
        pub,roats=Pill("Publication",False),Pill("Roats",True)
        pub.bind(on_press=lambda x:self.publish("publication")); roats.bind(on_press=lambda x:self.show_send())
        toggle.add_widget(pub); toggle.add_widget(roats); self.content.add_widget(toggle)
        self.lbl("Timer      Effects      Sounds",16,GREY); self.spacer()
        row=BoxLayout(size_hint_y=None,height=125,spacing=10)
        upload,flip=Pill("Upload",False),Pill("Flip",False)
        upload.bind(on_press=lambda x:self.show_send())
        row.add_widget(upload); row.add_widget(Record()); row.add_widget(flip); self.content.add_widget(row)
        self.lbl("Tap to record - Hold for Roats",15,GREY)
        self.btn("Receive / Relay",self.show_receive,False)
        self.btn(f"Forward Relay ({len(self.db['relay'])})",self.show_relay,False)
    def show_search(self,loading=True):
        if loading: return self.go("Search",self.show_search)
        self.clear(); self.lbl("Search",28,DARK,True)
        self.query=self.inp("Search users, Roats, places...")
        self.lbl("All   Videos   Photos   Users   Places   Tags",15,GREY)
        self.btn("Search",self.do_search); self.lbl("Near You",20,DARK,True)
        self.post_list(sorted(self.db["posts"],key=reach_score,reverse=True)[:5],"Nothing near you yet","search")
    def do_search(self):
        q=self.query.text.strip().lower()
        found=[p for p in self.db["posts"] if q in p["title"].lower() or q in p["owner"].lower()]
        self.clear(); self.lbl("Search",28,DARK,True)
        self.post_list(sorted(found,key=reach_score,reverse=True),"No results","search")
        self.btn("Back to Search",lambda:self.show_search(loading=False),False)
    def show_profile(self,loading=True):
        if loading: return self.go("Profile",self.show_profile)
        self.clear(); p=self.db["profiles"].get(self.me,{})
        self.lbl("@"+str(self.me),24,DARK,True)
        head=BoxLayout(size_hint_y=None,height=105,spacing=8)
        head.add_widget(Avatar(str(self.me)[:1].upper()))
        likes=sum(x["likes"] for x in self.db["posts"] if x["owner"]==self.me)
        head.add_widget(Label(text=f"{p.get('following',0)}\nFollowing",color=DARK,bold=True))
        head.add_widget(Label(text=f"{p.get('followers',0)}\nFollowers",color=DARK,bold=True))
        head.add_widget(Label(text=f"{likes}\nLikes",color=DARK,bold=True))
        self.content.add_widget(head); self.lbl("Morocco",16,GREY)
        row=BoxLayout(size_hint_y=None,height=54,spacing=8)
        row.add_widget(Pill("Edit Profile",True)); row.add_widget(Pill("Share Profile",False))
        self.content.add_widget(row); self.content.add_widget(ProCard(p.get("followers",0)))
        mine=[x for x in self.db["posts"] if x["owner"]==self.me]
        grid=GridLayout(cols=3,size_hint_y=None,height=145,spacing=8)
        for post in mine[:3]: grid.add_widget(Thumb(post["views"],post.get("image","")))
        if not mine:
            for i in range(3): grid.add_widget(Thumb(0))
        self.content.add_widget(grid); self.spacer()
        self.btn("Admin Vault",self.show_vault,False); self.btn("Logout",self.show_login,False)

    def show_vault(self):
        self.clear(); self.lbl("Admin Vault",28,BLUE,True)
        self.lbl("Create Vault Password" if not os.path.exists(VAULT) else "Unlock Vault",17,GREY)
        self.vp=self.inp("Vault password",True); self.spacer()
        self.btn("Open Vault",self.open_vault); self.btn("Back",lambda:self.show_profile(loading=False),False)
    def open_vault(self):
        pw=self.vp.text
        if not pw: return
        if not os.path.exists(VAULT):
            salt=os.urandom(16); self.vkey=vault_key(pw,salt)
            self.vault={"salt":base64.b64encode(salt).decode(),"accounts":{}}
            self.save_vault(); self.show_vault_home()
        else:
            raw=json.load(open(VAULT,encoding="utf-8"))
            self.vkey=vault_key(pw,base64.b64decode(raw["salt"]))
            data=crypt(base64.b64decode(raw["data"]),self.vkey)
            if hmac.compare_digest(hmac.new(self.vkey,data,hashlib.sha256).hexdigest(),raw["check"]):
                self.vault={"salt":raw["salt"],"accounts":json.loads(data)}; self.show_vault_home()
            else: self.lbl("Wrong vault password",17,(1,0,0,1))
    def save_vault(self):
        data=json.dumps(self.vault["accounts"]).encode()
        json.dump({"salt":self.vault["salt"],"data":base64.b64encode(crypt(data,self.vkey)).decode(),
                   "check":hmac.new(self.vkey,data,hashlib.sha256).hexdigest()},open(VAULT,"w",encoding="utf-8"))
    def show_vault_home(self):
        self.clear(); self.lbl("Vault Accounts",26,BLUE,True)
        for u in self.vault["accounts"]: self.lbl("@"+u,18,DARK)
        self.vu=self.inp("Username"); self.vpw=self.inp("Password",True); self.spacer()
        self.btn("Save account in vault",self.vault_add)
        self.btn("Lock vault",lambda:self.show_profile(loading=False),False)
    def vault_add(self):
        u=self.vu.text.strip()
        if u: self.vault["accounts"][u]=hash_pw(self.vpw.text); self.save_vault(); self.show_vault_home()

    def pick_file(self,filters,title,on_pick):
        start="/sdcard" if os.path.exists("/sdcard") else "."
        chooser=FileChooserListView(filters=filters,path=start)
        box=BoxLayout(orientation="vertical"); box.add_widget(chooser)
        popup=Popup(title=title,content=box,size_hint=(.95,.9))
        btn=Button(text="Select",size_hint_y=None,height=55,background_normal="",background_color=BLUE,color=(1,1,1,1))
        def pick(x):
            if chooser.selection: on_pick(chooser.selection[0])
            popup.dismiss()
        btn.bind(on_press=pick); box.add_widget(btn); popup.open()
    def send_path(self,ip,path,meta,on_progress=None):
        size=os.path.getsize(path)
        if size>MAX_SIZE: raise Exception("Video too big, max 10MB")
        meta=dict(meta); meta.update({"name":os.path.basename(path),"size":size})
        s=socket.create_connection((ip,PORT),timeout=15); s.sendall(json.dumps(meta).encode()+b"\n")
        sent=0
        with open(path,"rb") as f:
            while True:
                chunk=f.read(65536)
                if not chunk: break
                s.sendall(chunk); sent+=len(chunk)
                if on_progress: on_progress(sent/size if size else 1)
        s.close()
    def show_send(self):
        self.clear(); self.lbl("Send Roats",28,BLUE,True)
        self.msg=self.lbl("Choose a video under 10MB",16,GREY)
        self.to_user=self.inp("Send to username"); self.ip=self.inp("Next phone IP")
        self.upload_card=UploadCard(); self.content.add_widget(self.upload_card); self.spacer()
        self.btn("Choose Video",self.choose_video)
        self.btn("Send",lambda:threading.Thread(target=self.send_new,daemon=True).start())
        self.btn("Back",lambda:self.show_new(loading=False),False)
    def choose_video(self):
        def picked(path): self.selected=path; self.msg.text=os.path.basename(path)
        self.pick_file(["*.mp4","*.mov","*.mkv"],"Choose Video",picked)
    def send_new(self):
        try:
            if not self.selected: return self.status("Choose a video first")
            if not self.to_user.text.strip(): return self.status("Write destination username")
            meta={"id":str(uuid.uuid4()),"owner":self.me,"to":self.to_user.text.strip(),"ttl":25,"hops":[self.me]}
            self.status("Uploading...")
            self.send_path(self.ip.text.strip(),self.selected,meta,
                lambda v:Clock.schedule_once(lambda dt:self.upload_card.set_progress(v)))
            self.db["seen"].append(meta["id"]); save(self.db); self.status("Sent phone to phone")
        except Exception as e: self.status("Send failed: "+str(e))
    def show_receive(self):
        self.clear(); self.lbl("Receive / Relay",28,BLUE,True)
        self.msg=self.lbl("Press start, then send from the other phone",16,GREY); self.spacer()
        self.btn("Start Receiving",lambda:threading.Thread(target=self.receive_file,daemon=True).start())
        self.btn("Back",lambda:self.show_new(loading=False),False)
    def receive_file(self):
        try:
            self.status("Waiting...")
            server=socket.socket(); server.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            server.bind(("0.0.0.0",PORT)); server.listen(1)
            conn,addr=server.accept(); data=b""
            while b"\n" not in data: data+=conn.recv(4096)
            line,rest=data.split(b"\n",1); info=json.loads(line)
            if info["size"]>MAX_SIZE: raise Exception("Video too big")
            os.makedirs(os.path.join(BASE,"received"),exist_ok=True)
            path=os.path.join(BASE,"received",info["id"]+"_"+os.path.basename(info["name"]))
            received=len(rest)
            with open(path,"wb") as f:
                f.write(rest)
                while received<info["size"]:
                    chunk=conn.recv(65536)
                    if not chunk: break
                    f.write(chunk); received+=len(chunk)
            conn.close(); server.close()
            if info["id"] in self.db["seen"]:
                os.remove(path); return self.status("Already received before")
            self.db["seen"].append(info["id"])
            if info.get("to")==self.me:
                self.db["posts"].append({"id":info["id"],"owner":info["owner"],"type":"roats","title":info["name"],
                    "image":"","likes":0,"views":0,"shares":0,"smile":0,"star":0,"fire":0,"time":time.time()})
                save(self.db); self.status("Roats arrived for you")
            elif info.get("ttl",0)>0:
                info["path"]=path; info["hops"]=info.get("hops",[])+[self.me]
                self.db["relay"].append(info); save(self.db); self.status("Saved in Relay for @"+info.get("to",""))
            else:
                os.remove(path); save(self.db); self.status("Roats expired")
        except Exception as e: self.status("Receive failed: "+str(e))
    def show_relay(self):
        self.clear(); self.lbl("Relay",28,BLUE,True)
        self.msg=self.lbl(f"{len(self.db['relay'])} Roats waiting",17,GREY)
        for r in self.db["relay"][:5]: self.lbl(f"@{r['owner']} -> @{r['to']} | {r['ttl']} hops left",16,DARK)
        self.ip=self.inp("Next phone IP"); self.spacer()
        self.btn("Forward Relay",lambda:threading.Thread(target=self.forward_relay,daemon=True).start())
        self.btn("Back",lambda:self.show_new(loading=False),False)
    def forward_relay(self):
        try:
            if not self.db["relay"]: return self.status("Relay is empty")
            r=self.db["relay"][0]
            meta={"id":r["id"],"owner":r["owner"],"to":r["to"],"ttl":r["ttl"]-1,"hops":r.get("hops",[])}
            self.status("Forwarding..."); self.send_path(self.ip.text.strip(),r["path"],meta)
            r["ttl"]-=1
            if r["ttl"]<=0: self.db["relay"].pop(0)
            save(self.db); self.status("Forwarded, copy kept for more reach")
        except Exception as e: self.status("Forward failed: "+str(e))

    def show_login(self):
        self.clear(); self.nav_bar.opacity=0; self.nav_bar.disabled=True; self.current=None
        anchor=AnchorLayout(size_hint_y=None,height=170); anchor.add_widget(Logo()); self.content.add_widget(anchor)
        self.lbl("Yahya Media",34,BLUE,True); self.lbl("NO WIFI",18,GREY,True)
        self.u=self.inp("Username"); self.p=self.inp("Password",True); self.spacer()
        self.btn("Login",self.login); self.btn("Create account",self.register,False)
    def register(self):
        u=self.u.text.strip()
        if u and u not in self.db["profiles"]:
            self.db["profiles"][u]={"password":hash_pw(self.p.text),"followers":0,"following":0,"pro":False}
            save(self.db); self.me=u; self.enter_app()
        elif u in self.db["profiles"]: self.lbl("Username already exists, press Login",16,(1,0,0,1))
    def login(self):
        u=self.u.text.strip()
        if self.db["profiles"].get(u,{}).get("password")==hash_pw(self.p.text):
            self.me=u; self.enter_app()
        else: self.lbl("Wrong username or password",16,(1,0,0,1))
    def publish(self,typ):
        self.clear(); self.selected_photo=None
        self.lbl("New Publication",28,BLUE,True)
        self.preview=KivyImage(source="",size_hint_y=None,height=300,allow_stretch=True,keep_ratio=True)
        self.content.add_widget(self.preview)
        self.photo_name=self.lbl("No photo selected",16,GREY)
        self.post_title=self.inp("Title"); self.spacer()
        self.btn("Choose Photo from Gallery",self.choose_photo)
        self.btn("Publish",lambda:self.do_publish(typ))
        self.btn("Back",lambda:self.show_new(loading=False),False)
    def choose_photo(self):
        def picked(path):
            self.selected_photo=path; self.preview.source=path; self.preview.reload()
            self.photo_name.text=os.path.basename(path)
        self.pick_file(["*.jpg","*.jpeg","*.png","*.webp"],"Choose Photo",picked)
    def do_publish(self,typ):
        self.db["posts"].append({"id":str(uuid.uuid4()),"owner":self.me,"type":typ,
            "title":self.post_title.text,"image":self.selected_photo or "",
            "likes":0,"views":0,"shares":0,"smile":0,"star":0,"fire":0,"time":time.time()})
        save(self.db); self.current="Home"
        for n,tab in self.tabs.items(): tab.set_active(n=="Home")
        self.show_skeleton(lambda loading=False:self.show_home(loading=False))

Yahya().run() import os
if os.path.exists("/data/user/0/ru.iiec.pydroid3/files"):
    os.environ["KIVY_HOME"] = "/data/user/0/ru.iiec.pydroid3/files/kivy_home"
    os.makedirs(os.environ["KIVY_HOME"], exist_ok=True)
import json, uuid, time, hashlib, base64, socket, threading, hmac
from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle, Line, Triangle, Ellipse
from kivy.properties import NumericProperty
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

Window.clearcolor = (1,1,1,1)
BLUE, DARK, GREY, LIGHT = (0,.58,.96,1), (.05,.05,.08,1), (.45,.45,.5,1), (.93,.96,1,1)
BASE = "/data/user/0/ru.iiec.pydroid3/files" if os.path.exists("/data/user/0/ru.iiec.pydroid3/files") else "."
DATA, VAULT = os.path.join(BASE,"data.json"), os.path.join(BASE,"vault.enc")
PORT, MAX_SIZE = 5000, 10*1024*1024

def load():
    d = json.load(open(DATA,encoding="utf-8")) if os.path.exists(DATA) else {"profiles":{},"posts":[]}
    d.setdefault("relay",[]); d.setdefault("seen",[]); return d
def save(d): json.dump(d, open(DATA,"w",encoding="utf-8"), ensure_ascii=False)
def hash_pw(p): return hashlib.sha256(p.encode()).hexdigest()
def vault_key(pw,salt): return hashlib.pbkdf2_hmac("sha256",pw.encode(),salt,200000,32)
def crypt(data,key):
    out=bytearray()
    for i,b in enumerate(data):
        block=hashlib.sha256(key+(i//32).to_bytes(4,"big")).digest(); out.append(b^block[i%32])
    return bytes(out)
def reach_score(p):
    age=max(0,(time.time()-p.get("time",time.time()))/3600)
    return p["likes"]*3+p["smile"]*2+p["star"]*5+p["fire"]*4+p["views"]+max(0,50-age*2)

class Logo(Widget):
    def __init__(self,**kw):
        super().__init__(size_hint=(None,None),size=(150,150),**kw); self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.clear(); cx,cy=self.center
        with self.canvas:
            Color(*BLUE); RoundedRectangle(pos=(cx-65,cy-65),size=(130,130),radius=[28])
            Color(1,1,1,1)
            for i in range(4):
                y=cy-48+i*28
                RoundedRectangle(pos=(cx-52,y),size=(14,18),radius=[4])
                RoundedRectangle(pos=(cx+38,y),size=(14,18),radius=[4])
            Triangle(points=[cx-16,cy-24,cx-16,cy+24,cx+24,cy])
            Line(points=[cx-48,cy+48,cx+48,cy-48],width=5)

class Icon(Widget):
    bounce=NumericProperty(0)
    def __init__(self,name,color=BLUE,**kw):
        super().__init__(**kw); self.name,self.color=name,color
        self.bind(pos=self.draw,size=self.draw,bounce=self.draw)
    def draw(self,*a):
        self.canvas.clear(); cx=self.center_x; cy=self.center_y+self.bounce
        s=min(self.width,self.height)/2
        if s<=0: return
        with self.canvas:
            Color(*self.color)
            if self.name=="home":
                Line(points=[cx-s,cy,cx,cy+s,cx+s,cy],width=3)
                Line(points=[cx-s*.7,cy+s*.2,cx-s*.7,cy-s,cx+s*.7,cy-s,cx+s*.7,cy+s*.2],width=3)
            elif self.name=="film":
                Line(rounded_rectangle=(cx-s,cy-s*.8,s*2,s*1.6,6),width=3)
                Line(points=[cx-s*.55,cy-s*.8,cx-s*.55,cy+s*.8],width=2)
                Line(points=[cx+s*.55,cy-s*.8,cx+s*.55,cy+s*.8],width=2)
            elif self.name=="plus":
                Line(points=[cx-s,cy,cx+s,cy],width=4); Line(points=[cx,cy-s,cx,cy+s],width=4)
            elif self.name=="search":
                Line(circle=(cx-s*.2,cy+s*.2,s*.65),width=3)
                Line(points=[cx+s*.25,cy-s*.25,cx+s,cy-s],width=4)
            elif self.name=="profile":
                Line(circle=(cx,cy+s*.45,s*.42),width=3)
                Line(ellipse=(cx-s*.8,cy-s*1.25,s*1.6,s*1.15,0,180),width=3)

class Tab(ButtonBehavior,BoxLayout):
    def __init__(self,icon,text,**kw):
        super().__init__(orientation="horizontal",padding=6,spacing=2,size_hint_x=1,**kw)
        self.icon=Icon(icon,BLUE,size_hint_x=.5)
        self.label=Label(text=text,bold=True,color=(1,1,1,1),font_size=15,opacity=0,size_hint_x=.01)
        self.add_widget(self.icon); self.add_widget(self.label)
        self.active=False; self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear()
        if self.active:
            with self.canvas.before:
                Color(*BLUE); RoundedRectangle(pos=self.pos,size=self.size,radius=[30])
    def set_active(self,active,animate=True):
        self.active=active; self.icon.color=(1,1,1,1) if active else BLUE; self.icon.draw(); self.draw()
        Animation.cancel_all(self); Animation.cancel_all(self.label); Animation.cancel_all(self.icon)
        if animate:
            Animation(size_hint_x=2.0 if active else 1.0,d=.35,t="out_cubic").start(self)
            Animation(opacity=1 if active else 0,size_hint_x=.9 if active else .01,d=.3,t="out_cubic").start(self.label)
            if active:
                (Animation(bounce=9,d=.16,t="out_quad")+Animation(bounce=0,d=.22,t="out_bounce")).start(self.icon)
        else:
            self.size_hint_x=2.0 if active else 1.0
            self.label.opacity=1 if active else 0
            self.label.size_hint_x=.9 if active else .01

class Skeleton(Widget):
    glow=NumericProperty(.25)
    def __init__(self,**kw):
        super().__init__(size_hint_y=None,height=210,**kw)
        self.bind(pos=self.draw,size=self.draw,glow=self.draw)
        anim=Animation(glow=.75,d=.65,t="in_out_sine")+Animation(glow=.25,d=.65,t="in_out_sine")
        anim.repeat=True; anim.start(self); self.anim=anim
    def draw(self,*a):
        self.canvas.clear(); x,y,w=self.x,self.y,self.width
        with self.canvas:
            Color(.92,.94,.96,1); RoundedRectangle(pos=(x,y),size=(w,210),radius=[22])
            Color(.85,.88,.92,1); Ellipse(pos=(x+16,y+150),size=(46,46))
            RoundedRectangle(pos=(x+74,y+168),size=(w*.38,16),radius=[8])
            RoundedRectangle(pos=(x+74,y+142),size=(w*.24,13),radius=[6])
            RoundedRectangle(pos=(x+16,y+52),size=(w-32,76),radius=[16])
            RoundedRectangle(pos=(x+16,y+16),size=(w*.55,18),radius=[9])
            Color(1,1,1,self.glow); RoundedRectangle(pos=(x+w*self.glow,y),size=(70,210),radius=[22])

class UploadCard(BoxLayout):
    progress=NumericProperty(0)
    def __init__(self,**kw):
        super().__init__(orientation="vertical",size_hint_y=None,height=105,padding=14,spacing=6,**kw)
        self.add_widget(Label(text="Uploading Roats...",bold=True,color=DARK))
        self.percent=Label(text="0%",color=GREY); self.add_widget(self.percent)
        self.bind(pos=self.draw,size=self.draw,progress=self.draw)
    def draw(self,*a):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*LIGHT); RoundedRectangle(pos=self.pos,size=self.size,radius=[22])
            Color(.85,.9,.95,1); RoundedRectangle(pos=(self.x+14,self.y+13),size=(self.width-28,9),radius=[5])
            Color(*BLUE); RoundedRectangle(pos=(self.x+14,self.y+13),size=((self.width-28)*self.progress,9),radius=[5])
    def set_progress(self,value):
        Animation.cancel_all(self); Animation(progress=value,d=.25,t="out_cubic").start(self)
        self.percent.text=f"{int(value*100)}%"

class EmptyIcon(AnchorLayout):
    def __init__(self,name,**kw):
        super().__init__(size_hint_y=None,height=180,**kw)
        box=Widget(size_hint=(None,None),size=(160,160)); box.bind(pos=self.draw,size=self.draw)
        box.add_widget(Icon(name,BLUE)); self.add_widget(box)
    def draw(self,box,*a):
        box.canvas.before.clear(); cx,cy=box.center
        with box.canvas.before:
            Color(.9,.95,1,1); Ellipse(pos=(cx-75,cy-75),size=(150,150))
        for child in box.children: child.pos,child.size=(cx-45,cy-45),(90,90)

class Pill(ButtonBehavior,Label):
    def __init__(self,text,active=True,**kw):
        super().__init__(text=text,bold=True,size_hint_y=None,height=54,
                         color=(1,1,1,1) if active else DARK,**kw)
        self.active=active; self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*(BLUE if self.active else LIGHT)); RoundedRectangle(pos=self.pos,size=self.size,radius=[27])

class Record(ButtonBehavior,Widget):
    def __init__(self,**kw):
        super().__init__(size_hint=(None,None),size=(110,110),**kw); self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.clear(); cx,cy=self.center
        with self.canvas:
            Color(*BLUE); Ellipse(pos=(cx-55,cy-55),size=(110,110))
            Color(1,1,1,1); Ellipse(pos=(cx-42,cy-42),size=(84,84))
            Color(*BLUE); Line(circle=(cx,cy,42),width=3)

class Avatar(Widget):
    def __init__(self,letter="Y",**kw):
        super().__init__(size_hint=(None,None),size=(95,95),**kw)
        self.label=Label(text=letter,bold=True,font_size=38,color=(1,1,1,1))
        self.add_widget(self.label); self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear(); cx,cy=self.center
        with self.canvas.before:
            Color(*BLUE); Ellipse(pos=(cx-45,cy-45),size=(90,90))
            Color(1,1,1,1); Line(circle=(cx,cy,45),width=3)
        self.label.pos,self.label.size=self.pos,self.size

class ProCard(BoxLayout):
    def __init__(self,followers,**kw):
        super().__init__(orientation="vertical",size_hint_y=None,height=105,padding=14,spacing=6,**kw)
        self.followers=followers
        self.add_widget(Label(text="P   PRO        "+("LOCKED" if followers<100000 else "ON"),
                              bold=True,color=BLUE,font_size=20))
        self.add_widget(Label(text="Unlock creator tools",color=GREY,font_size=15))
        self.add_widget(Label(text=f"{followers} / 100K followers",color=GREY,font_size=14))
        self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*LIGHT); RoundedRectangle(pos=self.pos,size=self.size,radius=[22])
            Color(.85,.9,.95,1); RoundedRectangle(pos=(self.x+14,self.y+12),size=(self.width-28,7),radius=[4])
            Color(*BLUE); RoundedRectangle(pos=(self.x+14,self.y+12),
                size=((self.width-28)*min(1,self.followers/100000),7),radius=[4])

class Thumb(Widget):
    def __init__(self,views=0,image="",**kw):
        super().__init__(size_hint_y=None,height=135,**kw)
        self.image=image
        self.label=Label(text=f"Play {views}",color=(1,1,1,1),bold=True,font_size=13)
        if image and os.path.exists(image):
            self.photo=KivyImage(source=image,allow_stretch=True,keep_ratio=False)
            self.add_widget(self.photo)
        else: self.photo=None
        self.add_widget(self.label); self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear(); cx,cy=self.center
        with self.canvas.before:
            Color(.75,.88,1,1); RoundedRectangle(pos=self.pos,size=self.size,radius=[16])
            if not self.photo:
                Color(*BLUE); Triangle(points=[cx-14,cy-18,cx-14,cy+18,cx+18,cy])
        if self.photo: self.photo.pos,self.photo.size=self.pos,self.size
        self.label.pos,self.label.size=(self.x+6,self.y+4),(self.width-12,28)

class Yahya(App):
    def build(self):
        self.db,self.me,self.vault,self.vkey=load(),None,None,None
        self.selected=None; self.selected_photo=None; self.current=None
        self.root=BoxLayout(orientation="vertical",padding=12,spacing=8)
        self.content=BoxLayout(orientation="vertical",spacing=8); self.root.add_widget(self.content)
        self.make_nav(); self.root.add_widget(self.nav_bar)
        self.nav_bar.opacity=0; self.nav_bar.disabled=True
        self.show_login(); return self.root
    def make_nav(self):
        self.nav_bar=BoxLayout(size_hint_y=None,height=72,padding=6,spacing=4); self.tabs={}
        for icon,name,fn in [("home","Home",self.show_home),("film","Roats",self.show_roats),
                             ("plus","New",self.show_new),("search","Search",self.show_search),
                             ("profile","Profile",self.show_profile)]:
            tab=Tab(icon,name); tab.bind(on_press=lambda x,f=fn,n=name:self.go(n,f))
            self.tabs[name]=tab; self.nav_bar.add_widget(tab)
    def go(self,name,fn):
        if self.current==name: return
        self.current=name
        for n,tab in self.tabs.items(): tab.set_active(n==name)
        self.show_skeleton(fn)
    def show_skeleton(self,fn):
        self.content.clear_widgets()
        self.content.add_widget(Skeleton()); self.content.add_widget(Skeleton()); self.content.add_widget(Widget())
        Clock.schedule_once(lambda dt:fn(loading=False),.85)
    def clear(self): self.content.clear_widgets()
    def spacer(self): self.content.add_widget(Widget())
    def lbl(self,t,size=18,color=DARK,bold=False):
        l=Label(text=t,font_size=size,color=color,bold=bold,size_hint_y=None,height=48)
        self.content.add_widget(l); return l
    def btn(self,t,f,primary=True):
        b=Button(text=t,font_size=17,bold=primary,size_hint_y=None,height=56,
                 background_normal="",background_color=BLUE if primary else LIGHT,
                 color=(1,1,1,1) if primary else DARK)
        b.bind(on_press=lambda x:f()); self.content.add_widget(b); return b
    def inp(self,h,pw=False):
        i=TextInput(hint_text=h,multiline=False,password=pw,font_size=17,size_hint_y=None,height=54,
                    background_color=LIGHT,foreground_color=DARK)
        self.content.add_widget(i); return i
    def status(self,t): Clock.schedule_once(lambda dt:setattr(self.msg,"text",t))
    def post_list(self,posts,empty,icon="home"):
        if not posts:
            self.content.add_widget(EmptyIcon(icon)); self.lbl(empty,22,DARK,True)
            self.lbl("Be the first to share",16,GREY); self.spacer(); return
        scroll=ScrollView(); box=BoxLayout(orientation="vertical",size_hint_y=None,spacing=10)
        box.bind(minimum_height=box.setter("height"))
        for post in posts:
            box.add_widget(Label(text=f"@{post['owner']}\n{post['title']}",color=DARK,font_size=19,size_hint_y=None,height=75))
            if post.get("image") and os.path.exists(post["image"]):
                box.add_widget(KivyImage(source=post["image"],size_hint_y=None,height=300,
                                         allow_stretch=True,keep_ratio=True))
            row=BoxLayout(size_hint_y=None,height=50,spacing=4)
            for symbol,key in [("♥","likes"),("😊","smile"),("⭐","star"),("🔥","fire")]:
                b=Button(text=f"{symbol} {post[key]}",background_normal="",background_color=LIGHT,color=DARK)
                b.bind(on_press=lambda x,p=post,k=key:self.react(p,k)); row.add_widget(b)
            box.add_widget(row)
        scroll.add_widget(box); self.content.add_widget(scroll)
    def react(self,post,key):
        post[key]+=1; post["views"]+=1; save(self.db); self.show_home(loading=False)

    def enter_app(self):
        self.nav_bar.opacity=1; self.nav_bar.disabled=False; self.current="Home"
        for n,tab in self.tabs.items(): tab.set_active(n=="Home",animate=False)
        self.show_skeleton(lambda loading=False:self.show_home(loading=False))
    def show_home(self,loading=True):
        if loading: return self.go("Home",self.show_home)
        self.clear(); self.lbl("Yahya Media",28,BLUE,True); self.lbl("NO WIFI",15,GREY)
        self.post_list(sorted(self.db["posts"],key=reach_score,reverse=True),"No more publications","home")
    def show_roats(self,loading=True):
        if loading: return self.go("Roats",self.show_roats)
        self.clear(); self.lbl("Roats",30,DARK,True); self.lbl("For You    Following",16,GREY)
        roats=sorted([p for p in self.db["posts"] if p["type"]=="roats"],key=reach_score,reverse=True)
        self.post_list(roats,"No more Roats","film")
    def show_new(self,loading=True):
        if loading: return self.go("New",self.show_new)
        self.clear(); self.lbl("Create",28,DARK,True)
        toggle=BoxLayout(size_hint_y=None,height=54,spacing=6)
        pub,roats=Pill("Publication",False),Pill("Roats",True)
        pub.bind(on_press=lambda x:self.publish("publication")); roats.bind(on_press=lambda x:self.show_send())
        toggle.add_widget(pub); toggle.add_widget(roats); self.content.add_widget(toggle)
        self.lbl("Timer      Effects      Sounds",16,GREY); self.spacer()
        row=BoxLayout(size_hint_y=None,height=125,spacing=10)
        upload,flip=Pill("Upload",False),Pill("Flip",False)
        upload.bind(on_press=lambda x:self.show_send())
        row.add_widget(upload); row.add_widget(Record()); row.add_widget(flip); self.content.add_widget(row)
        self.lbl("Tap to record - Hold for Roats",15,GREY)
        self.btn("Receive / Relay",self.show_receive,False)
        self.btn(f"Forward Relay ({len(self.db['relay'])})",self.show_relay,False)
    def show_search(self,loading=True):
        if loading: return self.go("Search",self.show_search)
        self.clear(); self.lbl("Search",28,DARK,True)
        self.query=self.inp("Search users, Roats, places...")
        self.lbl("All   Videos   Photos   Users   Places   Tags",15,GREY)
        self.btn("Search",self.do_search); self.lbl("Near You",20,DARK,True)
        self.post_list(sorted(self.db["posts"],key=reach_score,reverse=True)[:5],"Nothing near you yet","search")
    def do_search(self):
        q=self.query.text.strip().lower()
        found=[p for p in self.db["posts"] if q in p["title"].lower() or q in p["owner"].lower()]
        self.clear(); self.lbl("Search",28,DARK,True)
        self.post_list(sorted(found,key=reach_score,reverse=True),"No results","search")
        self.btn("Back to Search",lambda:self.show_search(loading=False),False)
    def show_profile(self,loading=True):
        if loading: return self.go("Profile",self.show_profile)
        self.clear(); p=self.db["profiles"].get(self.me,{})
        self.lbl("@"+str(self.me),24,DARK,True)
        head=BoxLayout(size_hint_y=None,height=105,spacing=8)
        head.add_widget(Avatar(str(self.me)[:1].upper()))
        likes=sum(x["likes"] for x in self.db["posts"] if x["owner"]==self.me)
        head.add_widget(Label(text=f"{p.get('following',0)}\nFollowing",color=DARK,bold=True))
        head.add_widget(Label(text=f"{p.get('followers',0)}\nFollowers",color=DARK,bold=True))
        head.add_widget(Label(text=f"{likes}\nLikes",color=DARK,bold=True))
        self.content.add_widget(head); self.lbl("Morocco",16,GREY)
        row=BoxLayout(size_hint_y=None,height=54,spacing=8)
        row.add_widget(Pill("Edit Profile",True)); row.add_widget(Pill("Share Profile",False))
        self.content.add_widget(row); self.content.add_widget(ProCard(p.get("followers",0)))
        mine=[x for x in self.db["posts"] if x["owner"]==self.me]
        grid=GridLayout(cols=3,size_hint_y=None,height=145,spacing=8)
        for post in mine[:3]: grid.add_widget(Thumb(post["views"],post.get("image","")))
        if not mine:
            for i in range(3): grid.add_widget(Thumb(0))
        self.content.add_widget(grid); self.spacer()
        self.btn("Admin Vault",self.show_vault,False); self.btn("Logout",self.show_login,False)

    def show_vault(self):
        self.clear(); self.lbl("Admin Vault",28,BLUE,True)
        self.lbl("Create Vault Password" if not os.path.exists(VAULT) else "Unlock Vault",17,GREY)
        self.vp=self.inp("Vault password",True); self.spacer()
        self.btn("Open Vault",self.open_vault); self.btn("Back",lambda:self.show_profile(loading=False),False)
    def open_vault(self):
        pw=self.vp.text
        if not pw: return
        if not os.path.exists(VAULT):
            salt=os.urandom(16); self.vkey=vault_key(pw,salt)
            self.vault={"salt":base64.b64encode(salt).decode(),"accounts":{}}
            self.save_vault(); self.show_vault_home()
        else:
            raw=json.load(open(VAULT,encoding="utf-8"))
            self.vkey=vault_key(pw,base64.b64decode(raw["salt"]))
            data=crypt(base64.b64decode(raw["data"]),self.vkey)
            if hmac.compare_digest(hmac.new(self.vkey,data,hashlib.sha256).hexdigest(),raw["check"]):
                self.vault={"salt":raw["salt"],"accounts":json.loads(data)}; self.show_vault_home()
            else: self.lbl("Wrong vault password",17,(1,0,0,1))
    def save_vault(self):
        data=json.dumps(self.vault["accounts"]).encode()
        json.dump({"salt":self.vault["salt"],"data":base64.b64encode(crypt(data,self.vkey)).decode(),
                   "check":hmac.new(self.vkey,data,hashlib.sha256).hexdigest()},open(VAULT,"w",encoding="utf-8"))
    def show_vault_home(self):
        self.clear(); self.lbl("Vault Accounts",26,BLUE,True)
        for u in self.vault["accounts"]: self.lbl("@"+u,18,DARK)
        self.vu=self.inp("Username"); self.vpw=self.inp("Password",True); self.spacer()
        self.btn("Save account in vault",self.vault_add)
        self.btn("Lock vault",lambda:self.show_profile(loading=False),False)
    def vault_add(self):
        u=self.vu.text.strip()
        if u: self.vault["accounts"][u]=hash_pw(self.vpw.text); self.save_vault(); self.show_vault_home()

    def pick_file(self,filters,title,on_pick):
        start="/sdcard" if os.path.exists("/sdcard") else "."
        chooser=FileChooserListView(filters=filters,path=start)
        box=BoxLayout(orientation="vertical"); box.add_widget(chooser)
        popup=Popup(title=title,content=box,size_hint=(.95,.9))
        btn=Button(text="Select",size_hint_y=None,height=55,background_normal="",background_color=BLUE,color=(1,1,1,1))
        def pick(x):
            if chooser.selection: on_pick(chooser.selection[0])
            popup.dismiss()
        btn.bind(on_press=pick); box.add_widget(btn); popup.open()
    def send_path(self,ip,path,meta,on_progress=None):
        size=os.path.getsize(path)
        if size>MAX_SIZE: raise Exception("Video too big, max 10MB")
        meta=dict(meta); meta.update({"name":os.path.basename(path),"size":size})
        s=socket.create_connection((ip,PORT),timeout=15); s.sendall(json.dumps(meta).encode()+b"\n")
        sent=0
        with open(path,"rb") as f:
            while True:
                chunk=f.read(65536)
                if not chunk: break
                s.sendall(chunk); sent+=len(chunk)
                if on_progress: on_progress(sent/size if size else 1)
        s.close()
    def show_send(self):
        self.clear(); self.lbl("Send Roats",28,BLUE,True)
        self.msg=self.lbl("Choose a video under 10MB",16,GREY)
        self.to_user=self.inp("Send to username"); self.ip=self.inp("Next phone IP")
        self.upload_card=UploadCard(); self.content.add_widget(self.upload_card); self.spacer()
        self.btn("Choose Video",self.choose_video)
        self.btn("Send",lambda:threading.Thread(target=self.send_new,daemon=True).start())
        self.btn("Back",lambda:self.show_new(loading=False),False)
    def choose_video(self):
        def picked(path): self.selected=path; self.msg.text=os.path.basename(path)
        self.pick_file(["*.mp4","*.mov","*.mkv"],"Choose Video",picked)
    def send_new(self):
        try:
            if not self.selected: return self.status("Choose a video first")
            if not self.to_user.text.strip(): return self.status("Write destination username")
            meta={"id":str(uuid.uuid4()),"owner":self.me,"to":self.to_user.text.strip(),"ttl":25,"hops":[self.me]}
            self.status("Uploading...")
            self.send_path(self.ip.text.strip(),self.selected,meta,
                lambda v:Clock.schedule_once(lambda dt:self.upload_card.set_progress(v)))
            self.db["seen"].append(meta["id"]); save(self.db); self.status("Sent phone to phone")
        except Exception as e: self.status("Send failed: "+str(e))
    def show_receive(self):
        self.clear(); self.lbl("Receive / Relay",28,BLUE,True)
        self.msg=self.lbl("Press start, then send from the other phone",16,GREY); self.spacer()
        self.btn("Start Receiving",lambda:threading.Thread(target=self.receive_file,daemon=True).start())
        self.btn("Back",lambda:self.show_new(loading=False),False)
    def receive_file(self):
        try:
            self.status("Waiting...")
            server=socket.socket(); server.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            server.bind(("0.0.0.0",PORT)); server.listen(1)
            conn,addr=server.accept(); data=b""
            while b"\n" not in data: data+=conn.recv(4096)
            line,rest=data.split(b"\n",1); info=json.loads(line)
            if info["size"]>MAX_SIZE: raise Exception("Video too big")
            os.makedirs(os.path.join(BASE,"received"),exist_ok=True)
            path=os.path.join(BASE,"received",info["id"]+"_"+os.path.basename(info["name"]))
            received=len(rest)
            with open(path,"wb") as f:
                f.write(rest)
                while received<info["size"]:
                    chunk=conn.recv(65536)
                    if not chunk: break
                    f.write(chunk); received+=len(chunk)
            conn.close(); server.close()
            if info["id"] in self.db["seen"]:
                os.remove(path); return self.status("Already received before")
            self.db["seen"].append(info["id"])
            if info.get("to")==self.me:
                self.db["posts"].append({"id":info["id"],"owner":info["owner"],"type":"roats","title":info["name"],
                    "image":"","likes":0,"views":0,"shares":0,"smile":0,"star":0,"fire":0,"time":time.time()})
                save(self.db); self.status("Roats arrived for you")
            elif info.get("ttl",0)>0:
                info["path"]=path; info["hops"]=info.get("hops",[])+[self.me]
                self.db["relay"].append(info); save(self.db); self.status("Saved in Relay for @"+info.get("to",""))
            else:
                os.remove(path); save(self.db); self.status("Roats expired")
        except Exception as e: self.status("Receive failed: "+str(e))
    def show_relay(self):
        self.clear(); self.lbl("Relay",28,BLUE,True)
        self.msg=self.lbl(f"{len(self.db['relay'])} Roats waiting",17,GREY)
        for r in self.db["relay"][:5]: self.lbl(f"@{r['owner']} -> @{r['to']} | {r['ttl']} hops left",16,DARK)
        self.ip=self.inp("Next phone IP"); self.spacer()
        self.btn("Forward Relay",lambda:threading.Thread(target=self.forward_relay,daemon=True).start())
        self.btn("Back",lambda:self.show_new(loading=False),False)
    def forward_relay(self):
        try:
            if not self.db["relay"]: return self.status("Relay is empty")
            r=self.db["relay"][0]
            meta={"id":r["id"],"owner":r["owner"],"to":r["to"],"ttl":r["ttl"]-1,"hops":r.get("hops",[])}
            self.status("Forwarding..."); self.send_path(self.ip.text.strip(),r["path"],meta)
            r["ttl"]-=1
            if r["ttl"]<=0: self.db["relay"].pop(0)
            save(self.db); self.status("Forwarded, copy kept for more reach")
        except Exception as e: self.status("Forward failed: "+str(e))

    def show_login(self):
        self.clear(); self.nav_bar.opacity=0; self.nav_bar.disabled=True; self.current=None
        anchor=AnchorLayout(size_hint_y=None,height=170); anchor.add_widget(Logo()); self.content.add_widget(anchor)
        self.lbl("Yahya Media",34,BLUE,True); self.lbl("NO WIFI",18,GREY,True)
        self.u=self.inp("Username"); self.p=self.inp("Password",True); self.spacer()
        self.btn("Login",self.login); self.btn("Create account",self.register,False)
    def register(self):
        u=self.u.text.strip()
        if u and u not in self.db["profiles"]:
            self.db["profiles"][u]={"password":hash_pw(self.p.text),"followers":0,"following":0,"pro":False}
            save(self.db); self.me=u; self.enter_app()
        elif u in self.db["profiles"]: self.lbl("Username already exists, press Login",16,(1,0,0,1))
    def login(self):
        u=self.u.text.strip()
        if self.db["profiles"].get(u,{}).get("password")==hash_pw(self.p.text):
            self.me=u; self.enter_app()
        else: self.lbl("Wrong username or password",16,(1,0,0,1))
    def publish(self,typ):
        self.clear(); self.selected_photo=None
        self.lbl("New Publication",28,BLUE,True)
        self.preview=KivyImage(source="",size_hint_y=None,height=300,allow_stretch=True,keep_ratio=True)
        self.content.add_widget(self.preview)
        self.photo_name=self.lbl("No photo selected",16,GREY)
        self.post_title=self.inp("Title"); self.spacer()
        self.btn("Choose Photo from Gallery",self.choose_photo)
        self.btn("Publish",lambda:self.do_publish(typ))
        self.btn("Back",lambda:self.show_new(loading=False),False)
    def choose_photo(self):
        def picked(path):
            self.selected_photo=path; self.preview.source=path; self.preview.reload()
            self.photo_name.text=os.path.basename(path)
        self.pick_file(["*.jpg","*.jpeg","*.png","*.webp"],"Choose Photo",picked)
    def do_publish(self,typ):
        self.db["posts"].append({"id":str(uuid.uuid4()),"owner":self.me,"type":typ,
            "title":self.post_title.text,"image":self.selected_photo or "",
            "likes":0,"views":0,"shares":0,"smile":0,"star":0,"fire":0,"time":time.time()})
        save(self.db); self.current="Home"
        for n,tab in self.tabs.items(): tab.set_active(n=="Home")
        self.show_skeleton(lambda loading=False:self.show_home(loading=False))

Yahya().run() import os
if os.path.exists("/data/user/0/ru.iiec.pydroid3/files"):
    os.environ["KIVY_HOME"] = "/data/user/0/ru.iiec.pydroid3/files/kivy_home"
    os.makedirs(os.environ["KIVY_HOME"], exist_ok=True)
import json, uuid, time, hashlib, base64, socket, threading, hmac
from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle, Line, Triangle, Ellipse
from kivy.properties import NumericProperty
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

Window.clearcolor = (1,1,1,1)
BLUE, DARK, GREY, LIGHT = (0,.58,.96,1), (.05,.05,.08,1), (.45,.45,.5,1), (.93,.96,1,1)
BASE = "/data/user/0/ru.iiec.pydroid3/files" if os.path.exists("/data/user/0/ru.iiec.pydroid3/files") else "."
DATA, VAULT = os.path.join(BASE,"data.json"), os.path.join(BASE,"vault.enc")
PORT, MAX_SIZE = 5000, 10*1024*1024

def load():
    d = json.load(open(DATA,encoding="utf-8")) if os.path.exists(DATA) else {"profiles":{},"posts":[]}
    d.setdefault("relay",[]); d.setdefault("seen",[]); return d
def save(d): json.dump(d, open(DATA,"w",encoding="utf-8"), ensure_ascii=False)
def hash_pw(p): return hashlib.sha256(p.encode()).hexdigest()
def vault_key(pw,salt): return hashlib.pbkdf2_hmac("sha256",pw.encode(),salt,200000,32)
def crypt(data,key):
    out=bytearray()
    for i,b in enumerate(data):
        block=hashlib.sha256(key+(i//32).to_bytes(4,"big")).digest(); out.append(b^block[i%32])
    return bytes(out)
def reach_score(p):
    age=max(0,(time.time()-p.get("time",time.time()))/3600)
    return p["likes"]*3+p["smile"]*2+p["star"]*5+p["fire"]*4+p["views"]+max(0,50-age*2)

class Logo(Widget):
    def __init__(self,**kw):
        super().__init__(size_hint=(None,None),size=(150,150),**kw); self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.clear(); cx,cy=self.center
        with self.canvas:
            Color(*BLUE); RoundedRectangle(pos=(cx-65,cy-65),size=(130,130),radius=[28])
            Color(1,1,1,1)
            for i in range(4):
                y=cy-48+i*28
                RoundedRectangle(pos=(cx-52,y),size=(14,18),radius=[4])
                RoundedRectangle(pos=(cx+38,y),size=(14,18),radius=[4])
            Triangle(points=[cx-16,cy-24,cx-16,cy+24,cx+24,cy])
            Line(points=[cx-48,cy+48,cx+48,cy-48],width=5)

class Icon(Widget):
    bounce=NumericProperty(0)
    def __init__(self,name,color=BLUE,**kw):
        super().__init__(**kw); self.name,self.color=name,color
        self.bind(pos=self.draw,size=self.draw,bounce=self.draw)
    def draw(self,*a):
        self.canvas.clear(); cx=self.center_x; cy=self.center_y+self.bounce
        s=min(self.width,self.height)/2
        if s<=0: return
        with self.canvas:
            Color(*self.color)
            if self.name=="home":
                Line(points=[cx-s,cy,cx,cy+s,cx+s,cy],width=3)
                Line(points=[cx-s*.7,cy+s*.2,cx-s*.7,cy-s,cx+s*.7,cy-s,cx+s*.7,cy+s*.2],width=3)
            elif self.name=="film":
                Line(rounded_rectangle=(cx-s,cy-s*.8,s*2,s*1.6,6),width=3)
                Line(points=[cx-s*.55,cy-s*.8,cx-s*.55,cy+s*.8],width=2)
                Line(points=[cx+s*.55,cy-s*.8,cx+s*.55,cy+s*.8],width=2)
            elif self.name=="plus":
                Line(points=[cx-s,cy,cx+s,cy],width=4); Line(points=[cx,cy-s,cx,cy+s],width=4)
            elif self.name=="search":
                Line(circle=(cx-s*.2,cy+s*.2,s*.65),width=3)
                Line(points=[cx+s*.25,cy-s*.25,cx+s,cy-s],width=4)
            elif self.name=="profile":
                Line(circle=(cx,cy+s*.45,s*.42),width=3)
                Line(ellipse=(cx-s*.8,cy-s*1.25,s*1.6,s*1.15,0,180),width=3)

class Tab(ButtonBehavior,BoxLayout):
    def __init__(self,icon,text,**kw):
        super().__init__(orientation="horizontal",padding=6,spacing=2,size_hint_x=1,**kw)
        self.icon=Icon(icon,BLUE,size_hint_x=.5)
        self.label=Label(text=text,bold=True,color=(1,1,1,1),font_size=15,opacity=0,size_hint_x=.01)
        self.add_widget(self.icon); self.add_widget(self.label)
        self.active=False; self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear()
        if self.active:
            with self.canvas.before:
                Color(*BLUE); RoundedRectangle(pos=self.pos,size=self.size,radius=[30])
    def set_active(self,active,animate=True):
        self.active=active; self.icon.color=(1,1,1,1) if active else BLUE; self.icon.draw(); self.draw()
        Animation.cancel_all(self); Animation.cancel_all(self.label); Animation.cancel_all(self.icon)
        if animate:
            Animation(size_hint_x=2.0 if active else 1.0,d=.35,t="out_cubic").start(self)
            Animation(opacity=1 if active else 0,size_hint_x=.9 if active else .01,d=.3,t="out_cubic").start(self.label)
            if active:
                (Animation(bounce=9,d=.16,t="out_quad")+Animation(bounce=0,d=.22,t="out_bounce")).start(self.icon)
        else:
            self.size_hint_x=2.0 if active else 1.0
            self.label.opacity=1 if active else 0
            self.label.size_hint_x=.9 if active else .01

class Skeleton(Widget):
    glow=NumericProperty(.25)
    def __init__(self,**kw):
        super().__init__(size_hint_y=None,height=210,**kw)
        self.bind(pos=self.draw,size=self.draw,glow=self.draw)
        anim=Animation(glow=.75,d=.65,t="in_out_sine")+Animation(glow=.25,d=.65,t="in_out_sine")
        anim.repeat=True; anim.start(self); self.anim=anim
    def draw(self,*a):
        self.canvas.clear(); x,y,w=self.x,self.y,self.width
        with self.canvas:
            Color(.92,.94,.96,1); RoundedRectangle(pos=(x,y),size=(w,210),radius=[22])
            Color(.85,.88,.92,1); Ellipse(pos=(x+16,y+150),size=(46,46))
            RoundedRectangle(pos=(x+74,y+168),size=(w*.38,16),radius=[8])
            RoundedRectangle(pos=(x+74,y+142),size=(w*.24,13),radius=[6])
            RoundedRectangle(pos=(x+16,y+52),size=(w-32,76),radius=[16])
            RoundedRectangle(pos=(x+16,y+16),size=(w*.55,18),radius=[9])
            Color(1,1,1,self.glow); RoundedRectangle(pos=(x+w*self.glow,y),size=(70,210),radius=[22])

class UploadCard(BoxLayout):
    progress=NumericProperty(0)
    def __init__(self,**kw):
        super().__init__(orientation="vertical",size_hint_y=None,height=105,padding=14,spacing=6,**kw)
        self.add_widget(Label(text="Uploading Roats...",bold=True,color=DARK))
        self.percent=Label(text="0%",color=GREY); self.add_widget(self.percent)
        self.bind(pos=self.draw,size=self.draw,progress=self.draw)
    def draw(self,*a):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*LIGHT); RoundedRectangle(pos=self.pos,size=self.size,radius=[22])
            Color(.85,.9,.95,1); RoundedRectangle(pos=(self.x+14,self.y+13),size=(self.width-28,9),radius=[5])
            Color(*BLUE); RoundedRectangle(pos=(self.x+14,self.y+13),size=((self.width-28)*self.progress,9),radius=[5])
    def set_progress(self,value):
        Animation.cancel_all(self); Animation(progress=value,d=.25,t="out_cubic").start(self)
        self.percent.text=f"{int(value*100)}%"

class EmptyIcon(AnchorLayout):
    def __init__(self,name,**kw):
        super().__init__(size_hint_y=None,height=180,**kw)
        box=Widget(size_hint=(None,None),size=(160,160)); box.bind(pos=self.draw,size=self.draw)
        box.add_widget(Icon(name,BLUE)); self.add_widget(box)
    def draw(self,box,*a):
        box.canvas.before.clear(); cx,cy=box.center
        with box.canvas.before:
            Color(.9,.95,1,1); Ellipse(pos=(cx-75,cy-75),size=(150,150))
        for child in box.children: child.pos,child.size=(cx-45,cy-45),(90,90)

class Pill(ButtonBehavior,Label):
    def __init__(self,text,active=True,**kw):
        super().__init__(text=text,bold=True,size_hint_y=None,height=54,
                         color=(1,1,1,1) if active else DARK,**kw)
        self.active=active; self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*(BLUE if self.active else LIGHT)); RoundedRectangle(pos=self.pos,size=self.size,radius=[27])

class Record(ButtonBehavior,Widget):
    def __init__(self,**kw):
        super().__init__(size_hint=(None,None),size=(110,110),**kw); self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.clear(); cx,cy=self.center
        with self.canvas:
            Color(*BLUE); Ellipse(pos=(cx-55,cy-55),size=(110,110))
            Color(1,1,1,1); Ellipse(pos=(cx-42,cy-42),size=(84,84))
            Color(*BLUE); Line(circle=(cx,cy,42),width=3)

class Avatar(Widget):
    def __init__(self,letter="Y",**kw):
        super().__init__(size_hint=(None,None),size=(95,95),**kw)
        self.label=Label(text=letter,bold=True,font_size=38,color=(1,1,1,1))
        self.add_widget(self.label); self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear(); cx,cy=self.center
        with self.canvas.before:
            Color(*BLUE); Ellipse(pos=(cx-45,cy-45),size=(90,90))
            Color(1,1,1,1); Line(circle=(cx,cy,45),width=3)
        self.label.pos,self.label.size=self.pos,self.size

class ProCard(BoxLayout):
    def __init__(self,followers,**kw):
        super().__init__(orientation="vertical",size_hint_y=None,height=105,padding=14,spacing=6,**kw)
        self.followers=followers
        self.add_widget(Label(text="P   PRO        "+("LOCKED" if followers<100000 else "ON"),
                              bold=True,color=BLUE,font_size=20))
        self.add_widget(Label(text="Unlock creator tools",color=GREY,font_size=15))
        self.add_widget(Label(text=f"{followers} / 100K followers",color=GREY,font_size=14))
        self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*LIGHT); RoundedRectangle(pos=self.pos,size=self.size,radius=[22])
            Color(.85,.9,.95,1); RoundedRectangle(pos=(self.x+14,self.y+12),size=(self.width-28,7),radius=[4])
            Color(*BLUE); RoundedRectangle(pos=(self.x+14,self.y+12),
                size=((self.width-28)*min(1,self.followers/100000),7),radius=[4])

class Thumb(Widget):
    def __init__(self,views=0,image="",**kw):
        super().__init__(size_hint_y=None,height=135,**kw)
        self.image=image
        self.label=Label(text=f"Play {views}",color=(1,1,1,1),bold=True,font_size=13)
        if image and os.path.exists(image):
            self.photo=KivyImage(source=image,allow_stretch=True,keep_ratio=False)
            self.add_widget(self.photo)
        else: self.photo=None
        self.add_widget(self.label); self.bind(pos=self.draw,size=self.draw)
    def draw(self,*a):
        self.canvas.before.clear(); cx,cy=self.center
        with self.canvas.before:
            Color(.75,.88,1,1); RoundedRectangle(pos=self.pos,size=self.size,radius=[16])
            if not self.photo:
                Color(*BLUE); Triangle(points=[cx-14,cy-18,cx-14,cy+18,cx+18,cy])
        if self.photo: self.photo.pos,self.photo.size=self.pos,self.size
        self.label.pos,self.label.size=(self.x+6,self.y+4),(self.width-12,28)

class Yahya(App):
    def build(self):
        self.db,self.me,self.vault,self.vkey=load(),None,None,None
        self.selected=None; self.selected_photo=None; self.current=None
        self.root=BoxLayout(orientation="vertical",padding=12,spacing=8)
        self.content=BoxLayout(orientation="vertical",spacing=8); self.root.add_widget(self.content)
        self.make_nav(); self.root.add_widget(self.nav_bar)
        self.nav_bar.opacity=0; self.nav_bar.disabled=True
        self.show_login(); return self.root
    def make_nav(self):
        self.nav_bar=BoxLayout(size_hint_y=None,height=72,padding=6,spacing=4); self.tabs={}
        for icon,name,fn in [("home","Home",self.show_home),("film","Roats",self.show_roats),
                             ("plus","New",self.show_new),("search","Search",self.show_search),
                             ("profile","Profile",self.show_profile)]:
            tab=Tab(icon,name); tab.bind(on_press=lambda x,f=fn,n=name:self.go(n,f))
            self.tabs[name]=tab; self.nav_bar.add_widget(tab)
    def go(self,name,fn):
        if self.current==name: return
        self.current=name
        for n,tab in self.tabs.items(): tab.set_active(n==name)
        self.show_skeleton(fn)
    def show_skeleton(self,fn):
        self.content.clear_widgets()
        self.content.add_widget(Skeleton()); self.content.add_widget(Skeleton()); self.content.add_widget(Widget())
        Clock.schedule_once(lambda dt:fn(loading=False),.85)
    def clear(self): self.content.clear_widgets()
    def spacer(self): self.content.add_widget(Widget())
    def lbl(self,t,size=18,color=DARK,bold=False):
        l=Label(text=t,font_size=size,color=color,bold=bold,size_hint_y=None,height=48)
        self.content.add_widget(l); return l
    def btn(self,t,f,primary=True):
        b=Button(text=t,font_size=17,bold=primary,size_hint_y=None,height=56,
                 background_normal="",background_color=BLUE if primary else LIGHT,
                 color=(1,1,1,1) if primary else DARK)
        b.bind(on_press=lambda x:f()); self.content.add_widget(b); return b
    def inp(self,h,pw=False):
        i=TextInput(hint_text=h,multiline=False,password=pw,font_size=17,size_hint_y=None,height=54,
                    background_color=LIGHT,foreground_color=DARK)
        self.content.add_widget(i); return i
    def status(self,t): Clock.schedule_once(lambda dt:setattr(self.msg,"text",t))
    def post_list(self,posts,empty,icon="home"):
        if not posts:
            self.content.add_widget(EmptyIcon(icon)); self.lbl(empty,22,DARK,True)
            self.lbl("Be the first to share",16,GREY); self.spacer(); return
        scroll=ScrollView(); box=BoxLayout(orientation="vertical",size_hint_y=None,spacing=10)
        box.bind(minimum_height=box.setter("height"))
        for post in posts:
            box.add_widget(Label(text=f"@{post['owner']}\n{post['title']}",color=DARK,font_size=19,size_hint_y=None,height=75))
            if post.get("image") and os.path.exists(post["image"]):
                box.add_widget(KivyImage(source=post["image"],size_hint_y=None,height=300,
                                         allow_stretch=True,keep_ratio=True))
            row=BoxLayout(size_hint_y=None,height=50,spacing=4)
            for symbol,key in [("♥","likes"),("😊","smile"),("⭐","star"),("🔥","fire")]:
                b=Button(text=f"{symbol} {post[key]}",background_normal="",background_color=LIGHT,color=DARK)
                b.bind(on_press=lambda x,p=post,k=key:self.react(p,k)); row.add_widget(b)
            box.add_widget(row)
        scroll.add_widget(box); self.content.add_widget(scroll)
    def react(self,post,key):
        post[key]+=1; post["views"]+=1; save(self.db); self.show_home(loading=False)

    def enter_app(self):
        self.nav_bar.opacity=1; self.nav_bar.disabled=False; self.current="Home"
        for n,tab in self.tabs.items(): tab.set_active(n=="Home",animate=False)
        self.show_skeleton(lambda loading=False:self.show_home(loading=False))
    def show_home(self,loading=True):
        if loading: return self.go("Home",self.show_home)
        self.clear(); self.lbl("Yahya Media",28,BLUE,True); self.lbl("NO WIFI",15,GREY)
        self.post_list(sorted(self.db["posts"],key=reach_score,reverse=True),"No more publications","home")
    def show_roats(self,loading=True):
        if loading: return self.go("Roats",self.show_roats)
        self.clear(); self.lbl("Roats",30,DARK,True); self.lbl("For You    Following",16,GREY)
        roats=sorted([p for p in self.db["posts"] if p["type"]=="roats"],key=reach_score,reverse=True)
        self.post_list(roats,"No more Roats","film")
    def show_new(self,loading=True):
        if loading: return self.go("New",self.show_new)
        self.clear(); self.lbl("Create",28,DARK,True)
        toggle=BoxLayout(size_hint_y=None,height=54,spacing=6)
        pub,roats=Pill("Publication",False),Pill("Roats",True)
        pub.bind(on_press=lambda x:self.publish("publication")); roats.bind(on_press=lambda x:self.show_send())
        toggle.add_widget(pub); toggle.add_widget(roats); self.content.add_widget(toggle)
        self.lbl("Timer      Effects      Sounds",16,GREY); self.spacer()
        row=BoxLayout(size_hint_y=None,height=125,spacing=10)
        upload,flip=Pill("Upload",False),Pill("Flip",False)
        upload.bind(on_press=lambda x:self.show_send())
        row.add_widget(upload); row.add_widget(Record()); row.add_widget(flip); self.content.add_widget(row)
        self.lbl("Tap to record - Hold for Roats",15,GREY)
        self.btn("Receive / Relay",self.show_receive,False)
        self.btn(f"Forward Relay ({len(self.db['relay'])})",self.show_relay,False)
    def show_search(self,loading=True):
        if loading: return self.go("Search",self.show_search)
        self.clear(); self.lbl("Search",28,DARK,True)
        self.query=self.inp("Search users, Roats, places...")
        self.lbl("All   Videos   Photos   Users   Places   Tags",15,GREY)
        self.btn("Search",self.do_search); self.lbl("Near You",20,DARK,True)
        self.post_list(sorted(self.db["posts"],key=reach_score,reverse=True)[:5],"Nothing near you yet","search")
    def do_search(self):
        q=self.query.text.strip().lower()
        found=[p for p in self.db["posts"] if q in p["title"].lower() or q in p["owner"].lower()]
        self.clear(); self.lbl("Search",28,DARK,True)
        self.post_list(sorted(found,key=reach_score,reverse=True),"No results","search")
        self.btn("Back to Search",lambda:self.show_search(loading=False),False)
    def show_profile(self,loading=True):
        if loading: return self.go("Profile",self.show_profile)
        self.clear(); p=self.db["profiles"].get(self.me,{})
        self.lbl("@"+str(self.me),24,DARK,True)
        head=BoxLayout(size_hint_y=None,height=105,spacing=8)
        head.add_widget(Avatar(str(self.me)[:1].upper()))
        likes=sum(x["likes"] for x in self.db["posts"] if x["owner"]==self.me)
        head.add_widget(Label(text=f"{p.get('following',0)}\nFollowing",color=DARK,bold=True))
        head.add_widget(Label(text=f"{p.get('followers',0)}\nFollowers",color=DARK,bold=True))
        head.add_widget(Label(text=f"{likes}\nLikes",color=DARK,bold=True))
        self.content.add_widget(head); self.lbl("Morocco",16,GREY)
        row=BoxLayout(size_hint_y=None,height=54,spacing=8)
        row.add_widget(Pill("Edit Profile",True)); row.add_widget(Pill("Share Profile",False))
        self.content.add_widget(row); self.content.add_widget(ProCard(p.get("followers",0)))
        mine=[x for x in self.db["posts"] if x["owner"]==self.me]
        grid=GridLayout(cols=3,size_hint_y=None,height=145,spacing=8)
        for post in mine[:3]: grid.add_widget(Thumb(post["views"],post.get("image","")))
        if not mine:
            for i in range(3): grid.add_widget(Thumb(0))
        self.content.add_widget(grid); self.spacer()
        self.btn("Admin Vault",self.show_vault,False); self.btn("Logout",self.show_login,False)

    def show_vault(self):
        self.clear(); self.lbl("Admin Vault",28,BLUE,True)
        self.lbl("Create Vault Password" if not os.path.exists(VAULT) else "Unlock Vault",17,GREY)
        self.vp=self.inp("Vault password",True); self.spacer()
        self.btn("Open Vault",self.open_vault); self.btn("Back",lambda:self.show_profile(loading=False),False)
    def open_vault(self):
        pw=self.vp.text
        if not pw: return
        if not os.path.exists(VAULT):
            salt=os.urandom(16); self.vkey=vault_key(pw,salt)
            self.vault={"salt":base64.b64encode(salt).decode(),"accounts":{}}
            self.save_vault(); self.show_vault_home()
        else:
            raw=json.load(open(VAULT,encoding="utf-8"))
            self.vkey=vault_key(pw,base64.b64decode(raw["salt"]))
            data=crypt(base64.b64decode(raw["data"]),self.vkey)
            if hmac.compare_digest(hmac.new(self.vkey,data,hashlib.sha256).hexdigest(),raw["check"]):
                self.vault={"salt":raw["salt"],"accounts":json.loads(data)}; self.show_vault_home()
            else: self.lbl("Wrong vault password",17,(1,0,0,1))
    def save_vault(self):
        data=json.dumps(self.vault["accounts"]).encode()
        json.dump({"salt":self.vault["salt"],"data":base64.b64encode(crypt(data,self.vkey)).decode(),
                   "check":hmac.new(self.vkey,data,hashlib.sha256).hexdigest()},open(VAULT,"w",encoding="utf-8"))
    def show_vault_home(self):
        self.clear(); self.lbl("Vault Accounts",26,BLUE,True)
        for u in self.vault["accounts"]: self.lbl("@"+u,18,DARK)
        self.vu=self.inp("Username"); self.vpw=self.inp("Password",True); self.spacer()
        self.btn("Save account in vault",self.vault_add)
        self.btn("Lock vault",lambda:self.show_profile(loading=False),False)
    def vault_add(self):
        u=self.vu.text.strip()
        if u: self.vault["accounts"][u]=hash_pw(self.vpw.text); self.save_vault(); self.show_vault_home()

    def pick_file(self,filters,title,on_pick):
        start="/sdcard" if os.path.exists("/sdcard") else "."
        chooser=FileChooserListView(filters=filters,path=start)
        box=BoxLayout(orientation="vertical"); box.add_widget(chooser)
        popup=Popup(title=title,content=box,size_hint=(.95,.9))
        btn=Button(text="Select",size_hint_y=None,height=55,background_normal="",background_color=BLUE,color=(1,1,1,1))
        def pick(x):
            if chooser.selection: on_pick(chooser.selection[0])
            popup.dismiss()
        btn.bind(on_press=pick); box.add_widget(btn); popup.open()
    def send_path(self,ip,path,meta,on_progress=None):
        size=os.path.getsize(path)
        if size>MAX_SIZE: raise Exception("Video too big, max 10MB")
        meta=dict(meta); meta.update({"name":os.path.basename(path),"size":size})
        s=socket.create_connection((ip,PORT),timeout=15); s.sendall(json.dumps(meta).encode()+b"\n")
        sent=0
        with open(path,"rb") as f:
            while True:
                chunk=f.read(65536)
                if not chunk: break
                s.sendall(chunk); sent+=len(chunk)
                if on_progress: on_progress(sent/size if size else 1)
        s.close()
    def show_send(self):
        self.clear(); self.lbl("Send Roats",28,BLUE,True)
        self.msg=self.lbl("Choose a video under 10MB",16,GREY)
        self.to_user=self.inp("Send to username"); self.ip=self.inp("Next phone IP")
        self.upload_card=UploadCard(); self.content.add_widget(self.upload_card); self.spacer()
        self.btn("Choose Video",self.choose_video)
        self.btn("Send",lambda:threading.Thread(target=self.send_new,daemon=True).start())
        self.btn("Back",lambda:self.show_new(loading=False),False)
    def choose_video(self):
        def picked(path): self.selected=path; self.msg.text=os.path.basename(path)
        self.pick_file(["*.mp4","*.mov","*.mkv"],"Choose Video",picked)
    def send_new(self):
        try:
            if not self.selected: return self.status("Choose a video first")
            if not self.to_user.text.strip(): return self.status("Write destination username")
            meta={"id":str(uuid.uuid4()),"owner":self.me,"to":self.to_user.text.strip(),"ttl":25,"hops":[self.me]}
            self.status("Uploading...")
            self.send_path(self.ip.text.strip(),self.selected,meta,
                lambda v:Clock.schedule_once(lambda dt:self.upload_card.set_progress(v)))
            self.db["seen"].append(meta["id"]); save(self.db); self.status("Sent phone to phone")
        except Exception as e: self.status("Send failed: "+str(e))
    def show_receive(self):
        self.clear(); self.lbl("Receive / Relay",28,BLUE,True)
        self.msg=self.lbl("Press start, then send from the other phone",16,GREY); self.spacer()
        self.btn("Start Receiving",lambda:threading.Thread(target=self.receive_file,daemon=True).start())
        self.btn("Back",lambda:self.show_new(loading=False),False)
    def receive_file(self):
        try:
            self.status("Waiting...")
            server=socket.socket(); server.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            server.bind(("0.0.0.0",PORT)); server.listen(1)
            conn,addr=server.accept(); data=b""
            while b"\n" not in data: data+=conn.recv(4096)
            line,rest=data.split(b"\n",1); info=json.loads(line)
            if info["size"]>MAX_SIZE: raise Exception("Video too big")
            os.makedirs(os.path.join(BASE,"received"),exist_ok=True)
            path=os.path.join(BASE,"received",info["id"]+"_"+os.path.basename(info["name"]))
            received=len(rest)
            with open(path,"wb") as f:
                f.write(rest)
                while received<info["size"]:
                    chunk=conn.recv(65536)
                    if not chunk: break
                    f.write(chunk); received+=len(chunk)
            conn.close(); server.close()
            if info["id"] in self.db["seen"]:
                os.remove(path); return self.status("Already received before")
            self.db["seen"].append(info["id"])
            if info.get("to")==self.me:
                self.db["posts"].append({"id":info["id"],"owner":info["owner"],"type":"roats","title":info["name"],
                    "image":"","likes":0,"views":0,"shares":0,"smile":0,"star":0,"fire":0,"time":time.time()})
                save(self.db); self.status("Roats arrived for you")
            elif info.get("ttl",0)>0:
                info["path"]=path; info["hops"]=info.get("hops",[])+[self.me]
                self.db["relay"].append(info); save(self.db); self.status("Saved in Relay for @"+info.get("to",""))
            else:
                os.remove(path); save(self.db); self.status("Roats expired")
        except Exception as e: self.status("Receive failed: "+str(e))
    def show_relay(self):
        self.clear(); self.lbl("Relay",28,BLUE,True)
        self.msg=self.lbl(f"{len(self.db['relay'])} Roats waiting",17,GREY)
        for r in self.db["relay"][:5]: self.lbl(f"@{r['owner']} -> @{r['to']} | {r['ttl']} hops left",16,DARK)
        self.ip=self.inp("Next phone IP"); self.spacer()
        self.btn("Forward Relay",lambda:threading.Thread(target=self.forward_relay,daemon=True).start())
        self.btn("Back",lambda:self.show_new(loading=False),False)
    def forward_relay(self):
        try:
            if not self.db["relay"]: return self.status("Relay is empty")
            r=self.db["relay"][0]
            meta={"id":r["id"],"owner":r["owner"],"to":r["to"],"ttl":r["ttl"]-1,"hops":r.get("hops",[])}
            self.status("Forwarding..."); self.send_path(self.ip.text.strip(),r["path"],meta)
            r["ttl"]-=1
            if r["ttl"]<=0: self.db["relay"].pop(0)
            save(self.db); self.status("Forwarded, copy kept for more reach")
        except Exception as e: self.status("Forward failed: "+str(e))

    def show_login(self):
        self.clear(); self.nav_bar.opacity=0; self.nav_bar.disabled=True; self.current=None
        anchor=AnchorLayout(size_hint_y=None,height=170); anchor.add_widget(Logo()); self.content.add_widget(anchor)
        self.lbl("Yahya Media",34,BLUE,True); self.lbl("NO WIFI",18,GREY,True)
        self.u=self.inp("Username"); self.p=self.inp("Password",True); self.spacer()
        self.btn("Login",self.login); self.btn("Create account",self.register,False)
    def register(self):
        u=self.u.text.strip()
        if u and u not in self.db["profiles"]:
            self.db["profiles"][u]={"password":hash_pw(self.p.text),"followers":0,"following":0,"pro":False}
            save(self.db); self.me=u; self.enter_app()
        elif u in self.db["profiles"]: self.lbl("Username already exists, press Login",16,(1,0,0,1))
    def login(self):
        u=self.u.text.strip()
        if self.db["profiles"].get(u,{}).get("password")==hash_pw(self.p.text):
            self.me=u; self.enter_app()
        else: self.lbl("Wrong username or password",16,(1,0,0,1))
    def publish(self,typ):
        self.clear(); self.selected_photo=None
        self.lbl("New Publication",28,BLUE,True)
        self.preview=KivyImage(source="",size_hint_y=None,height=300,allow_stretch=True,keep_ratio=True)
        self.content.add_widget(self.preview)
        self.photo_name=self.lbl("No photo selected",16,GREY)
        self.post_title=self.inp("Title"); self.spacer()
        self.btn("Choose Photo from Gallery",self.choose_photo)
        self.btn("Publish",lambda:self.do_publish(typ))
        self.btn("Back",lambda:self.show_new(loading=False),False)
    def choose_photo(self):
        def picked(path):
            self.selected_photo=path; self.preview.source=path; self.preview.reload()
            self.photo_name.text=os.path.basename(path)
        self.pick_file(["*.jpg","*.jpeg","*.png","*.webp"],"Choose Photo",picked)
    def do_publish(self,typ):
        self.db["posts"].append({"id":str(uuid.uuid4()),"owner":self.me,"type":typ,
            "title":self.post_title.text,"image":self.selected_photo or "",
            "likes":0,"views":0,"shares":0,"smile":0,"star":0,"fire":0,"time":time.time()})
        save(self.db); self.current="Home"
        for n,tab in self.tabs.items(): tab.set_active(n=="Home")
        self.show_skeleton(lambda loading=False:self.show_home(loading=False))

Yahya().run() 