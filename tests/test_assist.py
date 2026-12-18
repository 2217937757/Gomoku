import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types

# ---- stub pygame (headless) ----
pygame_stub = types.ModuleType("pygame")
pygame_stub.init = lambda *a, **k: None
pygame_stub.quit = lambda *a, **k: None

class _Clock:
    def tick(self, *a): return 0
    def get_time(self): return 0

class _Surf:
    def get_width(self): return 0
    def get_rect(self): return _Rect()

class _Rect:
    def __init__(self): self.center = (0, 0)
    def inflate(self, *a): return _Rect()
    def collidepoint(self, *a): return False

class _Font:
    def render(self, *a, **k): return _Surf()

pygame_stub.display = types.SimpleNamespace(set_mode=lambda *a, **k: None, set_caption=lambda *a, **k: None)
pygame_stub.time = types.SimpleNamespace(get_ticks=lambda: 0, set_timer=lambda *a, **k: None, Clock=_Clock)
pygame_stub.font = types.SimpleNamespace(SysFont=lambda *a, **k: _Font())
pygame_stub.event = types.SimpleNamespace(get=lambda *a: [])
pygame_stub.draw = types.SimpleNamespace()
pygame_stub.SRCALPHA = 0
pygame_stub.mouse = types.SimpleNamespace(get_pos=lambda: (0, 0))
pygame_stub.Rect = _Rect
sys.modules["pygame"] = pygame_stub

# ---- stub gui_components ----
gc = types.ModuleType("gui_components")
gc.FadeAnimation = object
gc.ScaleAnimation = object
gc.UIMenuItem = object
gc.UIPopup = object
gc.UINotification = object
gc.PieceAnimation = object
gc.EmojiFont = type("EmojiFont", (), {"get_font": staticmethod(lambda size: _Font())})
sys.modules["gui_components"] = gc

# ---- import game module ----
import importlib.util
spec = importlib.util.spec_from_file_location("gomoku_mod", os.path.join(ROOT, '五子棋.py'))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

EMPTY, PLAYER, AI, BOARD_SIZE = mod.EMPTY, mod.PLAYER, mod.AI, mod.BOARD_SIZE
g = mod.GomokuGame()

# Test 1: 辅助搜索参数随难度挂钩
g.ai_difficulty = 1
assert g._assist_search_params() == (2, 10, 0.6), g._assist_search_params()
g.ai_difficulty = 2
assert g._assist_search_params() == (6, 14, 6.0)
g.ai_difficulty = 3
assert g._assist_search_params() == (12, 16, 12.0)
print("PASS: 辅助搜索参数随难度挂钩 简单(2,10,0.6) 困难(6,14,6.0) 大师(12,16,12.0)")

def fresh():
    return [[EMPTY] * BOARD_SIZE for _ in range(BOARD_SIZE)]

# Test 2: 必胜 - 玩家已有 4 连，落子即连五
b = fresh()
for x in (7, 8, 9, 10):
    b[7][x] = PLAYER
g.ai_difficulty = 2
sx, sy, win, lose = g._assist_suggest(b, PLAYER)
assert (sx, sy) in [(11, 7), (6, 7)], (sx, sy)
assert win is True and lose is False, (win, lose)
print(f"PASS: 必胜检测 -> 推荐({chr(65+sx)}{sy+1}) winning={win} losing={lose}")

# Test 3: 必败 - 对手已有活四（两端皆空），玩家无法同时封堵
b = fresh()
for x in (7, 8, 9, 10):
    b[7][x] = AI
g.ai_difficulty = 1  # 简单档(深度2)即可判定
sx, sy, win, lose = g._assist_suggest(b, PLAYER)
assert lose is True and win is False, (sx, sy, win, lose)
print(f"PASS: 必败检测(简单档) -> 推荐({chr(65+sx)}{sy+1}) winning={win} losing={lose}")

g.ai_difficulty = 3  # 大师档(深度6)同样判定
sx, sy, win, lose = g._assist_suggest(b, PLAYER)
assert lose is True and win is False, (sx, sy, win, lose)
print(f"PASS: 必败检测(大师档) -> 推荐({chr(65+sx)}{sy+1}) winning={win} losing={lose}")

# Test 4: 普通中盘 -> 返回 4 元组，非常胜非常败
b = fresh()
b[7][7] = PLAYER
b[7][8] = AI
g.ai_difficulty = 3
sx, sy, win, lose = g._assist_suggest(b, PLAYER)
assert isinstance(sx, int) and isinstance(sy, int)
assert (win, lose) == (False, False), (win, lose)
print(f"PASS: 普通中盘 -> 推荐({chr(65+sx)}{sy+1}) winning={win} losing={lose} (4元组正常)")

# Test 5: 空盘 -> 天元，4 元组
b = fresh()
g.ai_difficulty = 3
sx, sy, win, lose = g._assist_suggest(b, PLAYER)
assert (sx, sy) == (7, 7) and (win, lose) == (False, False)
print(f"PASS: 空盘 -> 天元({chr(65+sx)}{sy+1}) winning={win} losing={lose}")

print("\n=== 全部测试通过 ===")
