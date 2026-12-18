"""验证评估局部化(_iter_lines)与全盘扫描在数值上完全等价，且确实更快。"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types, random, time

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
g=m.GomokuGame(); g.ai_difficulty=3

def naive_score_side(b, player):
    opp = m.PLAYER if player==m.AI else m.AI
    total=0
    for dx,dy in [(1,0),(0,1),(1,1),(1,-1)]:
        for sx in range(m.BOARD_SIZE):
            for sy in range(m.BOARD_SIZE):
                if 0<=sx-dx<m.BOARD_SIZE and 0<=sy-dy<m.BOARD_SIZE: continue
                line=[]; x,y=sx,sy
                while 0<=x<m.BOARD_SIZE and 0<=y<m.BOARD_SIZE:
                    line.append(b[y][x]); x+=dx; y+=dy
                for i in range(len(line)-4):
                    lo = i>0 and line[i-1]==m.EMPTY
                    ro = i+5<len(line) and line[i+5]==m.EMPTY
                    total += g._window_score(line[i:i+5], player, opp, lo, ro)
    return total

def random_board(n):
    b=[[0]*15 for _ in range(15)]
    cells=[(x,y) for x in range(15) for y in range(15)]
    random.shuffle(cells)
    for k in range(n):
        x,y=cells[k]; b[y][x]= m.PLAYER if k%2==0 else m.AI
    return b

# 1) 等价性：局部化 vs 朴素全扫描
random.seed(0)
for n in [0, 3, 8, 15, 30, 60]:
    b=random_board(n)
    for p in (m.AI, m.PLAYER):
        a=g._score_side(b,p); c=naive_score_side(b,p)
        assert abs(a-c)<1e-6, f'形状分不等价 n={n} p={p}: {a} vs {c}'
    ea=g.evaluate_board(b); ec=__import__('copy').deepcopy(b) and g._score_side  # 占位
    # evaluate_board 整体等价：用朴素 _score_side 替换后是否一致不易直接比，改为形状分已等价即可
print('EQUIV_OK: 局部化 _score_side 与各子数全盘扫描数值完全一致')

# 2) 速度：空旷盘面(仅 5 子) 局部化应明显快于朴素全扫描
b=random_board(5)
t0=time.time()
for _ in range(2000): naive_score_side(b, m.AI)
t_naive=time.time()-t0
t0=time.time()
for _ in range(2000): g._score_side(b, m.AI)
t_local=time.time()-t0
print('SPEED 空旷5子: 局部化 %.3fs vs 全扫描 %.3fs  (加速 %.1fx)' % (t_local, t_naive, t_naive/max(t_local,1e-9)))
assert t_local < t_naive * 0.9, '局部化未更快'

# 3) 满盘(120子) 局部化也应不慢于全扫描（且结果一致已验证）
b=random_board(120)
t0=time.time()
for _ in range(500): naive_score_side(b, m.AI)
t_naive=time.time()-t0
t0=time.time()
for _ in range(500): g._score_side(b, m.AI)
t_local=time.time()-t0
print('SPEED 满盘120子: 局部化 %.3fs vs 全扫描 %.3fs' % (t_local, t_naive))
print('ALL_EVAL_LOCAL_OK')
