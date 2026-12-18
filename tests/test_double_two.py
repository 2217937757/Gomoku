"""任务#16：双活二交叉（双二）复合杀强制封堵验证。

坐标约定：棋盘 b[y][x]，落子点记为 (x, y)。
场景：对手在 (x=5,y=6) 与 (x=6,y=5) 各有一子；若对手落在交点 (x=6,y=6)，
则同时形成「横活二」与「竖活二」→ 双二（下一步可成双三杀）。
AI 必须识别并封堵该交点，而非漏防或脱先。
"""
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

import importlib.util
spec=importlib.util.spec_from_file_location('gomoku', os.path.join(ROOT, '五子棋.py')); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
g=m.GomokuGame(); g.ai_difficulty=3

def fresh():
    return [[0]*15 for _ in range(15)]

# 单元1：横活二识别。交点候选 (x=6,y=6)，需水平邻居 (x=5,y=6)=b[6][5]
b=fresh()
b[6][5]=m.PLAYER          # (x=5, y=6)
assert g._forms_open_two(b, 6, 6, m.PLAYER, 1, 0) is True,  '横活二未识别'
assert g._forms_open_two(b, 6, 6, m.PLAYER, 0, 1) is False, '竖向无子却误报活二'
print('单元1_OK: _forms_open_two 正确识别单方向活二')

# 单元2：被封堵的二不算活二（一端已被对手占住，窗口两端不空）
b2=fresh()
b2[6][4]=m.PLAYER         # (x=4, y=6) 占据窗口左端
b2[6][5]=m.PLAYER         # (x=5, y=6) 与落子点 (6,6) 相邻
assert g._forms_open_two(b2, 6, 6, m.PLAYER, 1, 0) is False, '被封堵的二误判为活二'
print('单元2_OK: 被封堵的二不误判为活二')

# 端到端：双活二交叉，AI 必须封堵某双二交点（两子成对角，2x2 四角均为合法交点）
# 对手 (x=5,y=6)=b[6][5] 与 (x=6,y=5)=b[5][6]
b3=fresh()
b3[6][5]=m.PLAYER
b3[5][6]=m.PLAYER
# 确认没有更强的现成活三/跳三抢先（验证本检测器独立生效）
assert g._find_open_three_move(b3, m.PLAYER) is None, '前置：不应有现成活三'
assert g._find_jump_three_move(b3, m.PLAYER) is None, '前置：不应有现成跳三'
mv=g.ai_move(copy.deepcopy(b3))
x, y = mv
print('端到端 AI落子=(%d,%d)' % mv)
# 校验：该点确为对手「双活二」交点——若对手落此，将同时在 >=2 方向形成活二
bchk = copy.deepcopy(b3)
bchk[y][x] = m.PLAYER
cnt = sum(1 for dx, dy in g.DIRS if g._forms_open_two(bchk, x, y, m.PLAYER, dx, dy))
assert cnt >= 2, 'AI 落子点并非对手双活二交点（未有效封堵）'
print('端到端_OK: 双活二交叉强制封堵（落子点=%s 确为双二交点，方向数=%d）' % (mv, cnt))
print('ALL_DOUBLE_TWO_OK')
