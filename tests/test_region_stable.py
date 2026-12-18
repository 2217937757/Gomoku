"""任务#15：区域聚集稳定化 + 防脱先验证。

验证两点：
1) 贴身分割项不再镜像抵消为 0（同接触数下「me 贴身对手」应给出稳定正向贡献）。
2) 对手在偏角发育活二时，AI 不应脱先跳到远端边角，而应贴身接触对手（距离<=2）。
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

def nearest_opp_dist(b, x, y, opp=m.PLAYER):
    d=99
    for yy in range(15):
        for xx in range(15):
            if b[yy][xx]==opp:
                d=min(d, max(abs(xx-x), abs(yy-y)))  # 切比雪夫距离
    return d

# --- 验证1：贴身分割项给稳定正向贡献（接触 vs 无接触）---
b=fresh()
b[7][7]=m.PLAYER
# 无接触：AI 在很远
b2=copy.deepcopy(b); b2[11][11]=m.AI
v_no_contact=g._evaluate_for(b2, m.AI)
# 有接触：AI 紧贴对手 (7,7) 落在 (7,8)
b3=copy.deepcopy(b); b3[7][8]=m.AI
v_contact=g._evaluate_for(b3, m.AI)
print('验证1 无接触 eval=%.1f  贴身 eval=%.1f' % (v_no_contact, v_contact))
assert v_contact > v_no_contact, '贴身分割未给出正向贡献（区域项可能镜像抵消为0）'
print('验证1_OK: 贴身分割项稳定正向')

# --- 验证2：对手偏角发育活二，AI 不应脱先到远端边角 ---
b=fresh()
# 对手在偏角 (3,3)(3,4) 形成活二（非立即战术威胁，不会触发强制封堵）
b[3][3]=m.PLAYER; b[3][4]=m.PLAYER
# AI 自己在对角也有一子，制造「脱先去远端连片」的诱惑
b[12][12]=m.AI
mv=g.ai_move(copy.deepcopy(b))
x,y=mv
print('验证2 AI落子=(%d,%d) 距最近对手=%d' % (x,y, nearest_opp_dist(b,x,y)))
assert 0<=x<15 and 0<=y<15, '非法落子'
assert nearest_opp_dist(b,x,y) <= 2, 'AI 脱先：落子距对手过远（>2），未贴身分割'
print('验证2_OK: AI 贴身分割对手，未脱先远端边角')
print('ALL_REGION_STABLE_OK')
