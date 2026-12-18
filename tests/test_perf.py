import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types, time, random
pygame = types.ModuleType('pygame'); pygame.QUIT=256; pygame.MOUSEBUTTONDOWN=5; pygame.USEREVENT=24
class _F:
    def __init__(self,*a,**k): pass
    def render(self,t,*a,**k): return types.SimpleNamespace(get_width=lambda: len(t)*9, get_height=lambda:16)
pygame.font=types.SimpleNamespace(SysFont=lambda *a,**k:_F(),init=lambda:None)
pygame.time=types.SimpleNamespace(get_ticks=lambda:1000,Clock=lambda:types.SimpleNamespace(tick=lambda x:None,get_time=lambda:0),set_timer=lambda *a,**k:None)
pygame.display=types.SimpleNamespace(set_mode=lambda *a,**k:types.SimpleNamespace(blit=lambda *a,**k:None,fill=lambda *a,**k:None),set_caption=lambda *a,**k:None,update=lambda *a,**k:None,flip=lambda *a,**k:None)
pygame.draw=types.SimpleNamespace(line=lambda *a,**k:None,circle=lambda *a,**k:None,rect=lambda *a,**k:None)
class _S:
    def __init__(self,*a,**k): pass
    def blit(self,*a,**k): pass
    def fill(self,*a,**k): pass
    def get_rect(self,*a,**k): return types.SimpleNamespace(center=(0,0))
pygame.Surface=_S; pygame.Rect=lambda x,y,w,h: types.SimpleNamespace(x=x,y=y,width=w,height=h); pygame.init=lambda:None; pygame.quit=lambda:None; pygame.event=types.SimpleNamespace(get=lambda:[])
sys.modules['pygame']=pygame
import importlib.util
spec=importlib.util.spec_from_file_location('gomoku', os.path.join(ROOT, '五子棋.py')); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

def play_seq(seed, n, difficulty=3, label=''):
    g=m.GomokuGame(); g.ai_difficulty=difficulty
    b=[[0]*15 for _ in range(15)]
    times=[]
    for step in range(n):
        # 轮流：偶数为「对手/玩家」随机落子，奇数为 AI
        if step % 2 == 0:
            # 随机合法落子（贴近真实对局散度）
            empties=[(x,y) for y in range(15) for x in range(15) if b[y][x]==0]
            x,y=empties[(seed*7+step*13) % len(empties)]
            b[y][x]=m.PLAYER
        else:
            t0=time.time()
            mv=g.ai_move([row[:] for row in b])
            dt=time.time()-t0
            times.append((step, dt))
            x,y=mv
            b[y][x]=m.AI
        if g.check_win(b, x, y, b[y][x]):
            break
    return times

print('=== 大师档 前 20 步 ai_move 单步耗时（模拟真实对局）===')
random.seed(0)
times=play_seq(1, 20, 3, 'mix')
for step, dt in times:
    bar='#'*int(dt*4)
    print('  step %2d  AI耗时 %6.3fs %s' % (step, dt, bar))
print('  max=%.3fs  mean=%.3fs  >5s次数=%d  >11s次数=%d' % (
    max(dt for _,dt in times), sum(dt for _,dt in times)/len(times),
    sum(1 for _,dt in times if dt>5), sum(1 for _,dt in times if dt>11)))
