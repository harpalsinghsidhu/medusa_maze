import math, os, random, struct, wave
from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.window import Window 
from kivy.graphics import Color, Rectangle, Ellipse, Line 
from kivy.metrics import dp, sp
from kivy.uix.label import Label 
from kivy.uix.widget import Widget 

SIZE, COLS, FOV = 15, 100, 1.15

def make_maze():
    g = [[1] * SIZE for _ in range(SIZE)]
    g[1][1] = 0
    stack = [(1, 1)]
    while stack:
        x, y = stack[-1]
        nxt = [(x+dx, y+dy, dx, dy) for dx, dy in ((2,0), (-2,0), (0,2), (0,-2))
               if 0 < x+dx < SIZE-1 and 0 < y+dy < SIZE-1 and g[y+dy][x+dx]]
        if not nxt:
            stack.pop()
            continue
        nx, ny, dx, dy = random.choice(nxt)
        g[y+dy//2][x+dx//2] = g[ny][nx] = 0
        stack.append((nx, ny))
    for _ in range(10): # extra openings, so you can escape around her
        x, y = random.randrange(1, SIZE-1), random.randrange(1, SIZE-1)
        g[y][x] = 0
    g[SIZE-2][SIZE-1] = 2  # exit door
    g[SIZE-2][SIZE-2] = 0
    return g
    
def hiss(path, left, right):
    last, data = 0, bytearray()
    for i in range(22050):
        n = random.uniform(-1, 1)
        v = (n - last) * 9000 * (0.6 + 0.4 * math.sin(i / 22050 * math.pi * 6))
        last = n
        data += struct.pack('<hh', int(v * left), int(v * right))
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(22050)
        w.writeframes(bytes(data))
    s = SoundLoader.load(path)
    s.loop, s.volume = True, 0
    s.play()
    return s
    
def buzz(t):
    try:
        from plyer import vibrator
        vibrator.vibrate(t)
    except Exception:
        pass 
        
class Game(Widget):
    def __init__(self, folder, **kw):
        super().__init__(**kw)
        self.sounds = [hiss(os.path.join(folder, n + '.wav'), l, r)
                       for n, l, r in (('left', 1, .1), ('mid', .7, .7), ('right', .1, 1))]
        self.label = Label(font_size=sp(22), halign='center')
        self.add_widget(self.label)
        self.new_game()
        Clock.schedule_interval(self.update, 1 / 30)
        
    def new_game(self):
        self.g = make_maze()
        self.x = self.y = 1.5
        self.a = 0 if not self.g[1][2] else math.pi / 2
        self.mx, self.my = SIZE - 2.5, 1.5
        self.target = None
        self.move = self.eyes = None  # touch ids
        self.drag = (0, 0)
        self.fear = self.gaze = self.forced = self.bump = 0
        self.state, self.t = 'play', 0
        
    def on_touch_down(self, touch):
        if self.state != 'play':
            if self.t > 1:
                self.new_game()
        elif touch.x < self.width / 2:
            self.move = touch.uid
        else:
            self.eyes = touch.uid
        return True
        
    def on_touch_move(self, touch):
        if touch.uid == self.move:
            r = dp(60)
            self.drag = (max(-1, min(1, (touch.x - touch.ox) / r)),
                         max(-1, min(1, (touch.y - touch.oy) / r)))
                         
    def on_touch_up(self, touch):
        if touch.uid == self.move:
            self.move, self.drag = None, (0, 0)
        if touch.uid == self.eyes:
            self.eyes = None
            
    def wall(self, x, y):
        return self.g[int(y)][int(x)]
        
    def sees(self, x1, y1, x2, y2):
        n = int(math.hypot(x2-x1, y2-y1) * 10) + 1
        return not any(self.wall(x1+(x2-x1)*i/n, y1+(y2-y1)*i/n) for i in range(n))
        
    def next_cell(self, start, goal):
        prev, queue = {goal: goal}, [goal]
        for x, y in queue:
            for c in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
                if c not in prev and not self.g[c[1]][c[0]]:
                    prev[c] = (x, y)
                    queue.append(c)
        return prev.get(start, start)
        
    def far_cell(self):
        return random.choice([(x, y) for x in range(1, SIZE-1) for y in range(1, SIZE-1)
                              if not self.g[y][x] and math.hypot(x-self.x, y-self.y) > 7])
                              
    def move_medusa(self, dt, dist, shut):
        if dist < 0.9:
            if shut:  # she brushes past and vanishes
                x, y = self.far_cell()
                self.mx, self.my, self.target = x + .5, y + .5, None
                buzz(.4)
            return 
        here = (int(self.mx), int(self.my))
        hunting = dist < 5
        if not self.target or here == self.target:
            self.target = self.far_cell()
        goal = (int(self.x), int(self.y)) if hunting else self.target
        cx, cy = self.next_cell(here, goal)
        dx, dy = cx + .5 - self.mx, cy + .5 - self.my
        d = math.hypot(dx, dy)
        if d > .02:
            step = min(d, (1.0 if hunting else 0.7) * dt)
            self.mx += dx / d * step
            self.my += dy / d * step
            
    def update(self, dt):
        dt = min(dt, .1)
        self.t += dt
        if self.state != 'play':
            return self.draw(False)
        self.forced = max(0, self.forced - dt)
        shut = self.eyes is not None and not self.forced
        self.fear = max(0, min(1, self.fear + (dt / 6 if shut else -dt / 8)))
        if self.fear >= 1:
            self.forced, self.fear, shut = 2.5, .6, False
            buzz(.2)
        turn, walk = self.drag 
        self.a -= turn * 2.2 * dt
        dx = math.cos(self.a) * walk * 1.7 * dt
        dy = math.sin(self.a) * walk * 1.7 * dt
        hit = False
        if self.wall(self.x + dx + math.copysign(.2, dx), self.y) == 1:
            hit = abs(dx) > .02
        else:
            self.x += dx
        if self.wall(self.x, self.y + dy + math.copysign(.2, dy)) == 1:
            hit = hit or abs(dy) > .02
        else:
            self.y += dy
        self.bump -= dt
        if hit and self.bump < 0:
            buzz(.05)
            self.bump = .5
        dist = math.hypot(self.mx - self.x, self.my - self.y)
        self.move_medusa(dt, dist, shut)
        dist = math.hypot(self.mx - self.x, self.my - self.y)
        rel = math.atan2(self.my - self.y, self.mx - self.x) - self.a
        rel = math.atan2(math.sin(rel), math.cos(rel))
        vol = max(0, 1 - dist / 9) ** 1.5
        side = 0 if rel > .5 else 2 if rel < -.5 else 1
        for i, s in enumerate(self.sounds):
            s.volume = vol if i == side else 0
        looking = (not shut and dist < 6 and abs(rel) < FOV * .4
                   and self.sees(self.x, self.y, self.mx, self.my))
        self.gaze = self.gaze + dt if looking else max(0, self.gaze - dt)
        if self.gaze > .7:
            self.end('dead')
        elif self.wall(self.x + .3, self.y) == 2:
            self.end('won')
        self.draw(shut)
        
    def end(self, state):
        self.state, self.t = state, 0
        buzz(1)
        for s in self.sounds:
            s.volume = 0
            
    def cast(self, a):
        dx, dy = math.cos(a) or 1e-6, math.sin(a) or 1e-6
        mx, my = int(self.x), int(self.y)
        sx, sy = 1 if dx > 0 else -1, 1 if dy > 0 else -1
        tx, ty = abs(1 / dx), abs(1 / dy)
        nx = (mx + 1 - self.x if dx > 0 else self.x - mx) * tx
        ny = (my + 1 - self.y if dy > 0 else self.y - my) * ty
        while True:
            if nx < ny:
                d, nx, mx, side = nx, nx + tx, mx + sx, 1
            else:
                d, ny, my, side = ny, ny + ty, my + sy, .7
            if self.g[my][mx]:
                return d, side, self.g[my][mx]
                
    def draw(self, shut):
        W, H = self.size 
        self.canvas.before.clear()
        text = ''
        with self.canvas.before:
            if self.state == 'play' and not shut:
                cw = W / COLS
                for i in range(COLS):
                    off = FOV / 2 - FOV * (i + .5) / COLS
                    d, side, kind = self.cast(self.a + off)
                    d *= math.cos(off)
                    h = min(H, H * .8 / max(d, .01))
                    k = max(.04, 1 - d / 7) * side
                    Color(*((0, k + .2, .2) if kind == 2 else (.45*k, .5*k, .4*k)))
                    Rectangle(pos=(i * cw, (H - h) / 2), size=(cw + 1, h))
                self.draw_medusa(W, H)
                if self.forced:
                    text = 'You could not keep them shut!'
            elif self.state == 'dead':
                Color(.35, .35, .35)
                Rectangle(size=(W, H))
                Color(0, 0, 0)
                for i in range(7):
                    x = W * (i + .5) / 7
                    Line(points=[W/2, H/2, x, H * (i % 2), x + dp(40), H * (i % 2)], width=dp(2))
                text = 'You turned to stone.\nTap to try again'
            elif self.state == 'won':
                text = 'You escaped!\nTap for a new maze'
            else:
                Color(.5, .1, .1)
                Rectangle(pos=(W * .3, dp(20)), size=(W * .4 * self.fear, dp(10)))
                text = 'Eyes closed'
            if self.state == 'play' and not shut and self.t < 6:
                text = 'Left: drag to walk and turn\nRight: hold to close your eyes\nFind the green door'
        self.label.text, self.label.size = text, self.size 
        self.label.text_size = self.size 
        self.label.valign = 'middle'
        
    def draw_medusa(self, W, H):
        dist = math.hypot(self.mx - self.x, self.my - self.y)
        rel = math.atan2(self.my - self.y, self.mx - self.x) - self.a
        rel = math.atan2(math.sin(rel), math.cos(rel))
        if dist > 7 or abs(rel) > FOV * .65 or not self.sees(self.x, self.y, self.mx, self.my):
            return 
        h = min(H, H * .65 / max(dist, .3))
        x, y = W * (.5 - rel / FOV), H / 2 + h * .15
        Color(.75, .9, .85, .75)
        Ellipse(pos=(x - h*.35, y - h*.75), size=(h*.7, h*.8))  # robe
        Ellipse(pos=(x - h*.18, y - h*.1), size=(h*.36, h*.45))  # face
        Color(.2, .55, .25)
        for i in range(9):
            a = i * math.pi / 8
            c, s = math.cos(a), math.sin(a)
            wig = math.sin(self.t * 6 + i) * h * .08
            Line(bezier=[x + c*h*.15, y + h*.15 + s*h*.18,
                         x + c*h*.3 + wig, y + h*.15 + s*h*.3,
                         x + c*h*.45, y + h*.15 + s*h*.45 + wig], width=max(1, h*.015))
        Color(1, .1, .05)
        for side in (-1, 1):
            Ellipse(pos=(x + side*h*.07 - h*.03, y + h*.15), size=(h*.06, h*.04))
        
class MedusaApp(App):
    def build(self):
        Window.clearcolor = (0, 0, 0, 1)
        return Game(self.user_data_dir)
        
    def on_pause(self):
        for s in self.root.sounds:
            s.stop()
        return True
        
    def on_resume(self):
        for s in self.root.sounds:
            s.play()
            
MedusaApp().run()

