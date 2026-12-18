"""针对用户报告 4 项优先级的端到端行为验证（不改动代码，仅观察 ai_move 输出）。"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types, copy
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
import importlib.util, time
spec=importlib.util.spec_from_file_location('gomoku', os.path.join(ROOT, '五子棋.py')); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
g=m.GomokuGame(); g.ai_difficulty=3
def fresh(): return [[0]*15 for _ in range(15)]

# A：横向分散三子（中段分割）
b=fresh()
for x in (4,7,10): b[7][x]=m.PLAYER   # 横 y=7: (4,7),(7,7),(10,7) 三段
mvA=g.ai_move(copy.deepcopy(b)); print("A 横向分散三子 ->", mvA, "(期望中段 (7,7))")

# B：普通活三（VCF 防守堵端点）
b=fresh(); b[7][5]=m.PLAYER; b[7][6]=m.PLAYER; b[7][7]=m.PLAYER
mvB=g.ai_move(copy.deepcopy(b)); print("B 普通活三 ->", mvB, "(期望堵端 (6,7) 或 (8,7))")

# C：斜线分散三子（中段分割）
b=fresh()
for (x,y) in ((5,5),(7,7),(9,9)): b[y][x]=m.PLAYER
mvC=g.ai_move(copy.deepcopy(b)); print("C 斜线分散三子 ->", mvC, "(期望中段 (7,7))")

# D：边角压低——无威胁时 AI 不应漂向最远边角
b=fresh(); b[7][7]=m.PLAYER   # 仅一子在天元
mvD=g.ai_move(copy.deepcopy(b))
d=max(abs(mvD[0]-7),abs(mvD[1]-7))
print("D 中心开局仅一子 ->", mvD, "距中心=", d, "(期望靠近中心，不应是边角 dist>=6)")

# E：多区域均衡——对手在左下发育活二，AI 远角也有子，不应脱先远端
b=fresh(); b[3][3]=m.PLAYER; b[3][4]=m.PLAYER; b[12][12]=m.AI
mvE=g.ai_move(copy.deepcopy(b))
def nd(b,x,y,opp=m.PLAYER):
    return min(max(abs(xx-x),abs(yy-y)) for yy in range(15) for xx in range(15) if b[yy][xx]==opp)
print("E 多区域(左下活二+右上AI子) ->", mvE, "距对手=", nd(b,mvE[0],mvE[1]), "(期望<=2, 贴身牵制)")

# F：后盘降深——>35 子不应卡死
b=fresh()
import random
random.seed(1)
n=40
cells=[(x,y) for y in range(15) for x in range(15)]
random.shuffle(cells)
for i,(x,y) in enumerate(cells[:n]):
    b[y][x]= m.PLAYER if i%2==0 else m.AI
t0=time.time(); mvF=g.ai_move(copy.deepcopy(b)); dt=time.time()-t0
print("F 后盘 %d 子 -> %s 耗时=%.2fs (>5s 即异常)"%(n,mvF,dt))

# G：双二强制封堵（回归确认）
b=fresh(); b[6][5]=m.PLAYER; b[5][6]=m.PLAYER
mvG=g.ai_move(copy.deepcopy(b))
cnt=sum(1 for dx,dy in g.DIRS if g._forms_open_two(b,mvG[0],mvG[1],m.PLAYER,dx,dy))
print("G 双二 ->", mvG, "确为双二交点方向数=", cnt, "(期望>=2)")
print("=== 验证完成 ===")
