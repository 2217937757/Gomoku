# -*- coding: utf-8 -*-
"""按真实历史局面复现 38 手大师局：用记录里的玩家与 AI 着法重建真实棋盘，
在每个 AI 回合（真实局面）调用当前源码 ai_move，测量耗时与路径，
判断『当前源码是否仍会 0.03s 锁死』。"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import os, time, io, contextlib
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
from gomoku_game.game import GomokuGame
from gomoku_game.constants import EMPTY as E, PLAYER, AI

def cv(col, row):
    return (ord(col) - ord('A'), row - 1)

# (who, col, row)  — 来自 38 手棋谱
MOVES = [
    ('P','H',8),('AI','G',7),('P','I',7),('AI','J',6),('P','J',8),('AI','I',8),
    ('P','K',9),('AI','H',6),('P','J',10),('AI','I',6),('P','K',6),('AI','F',8),
    ('P','I',5),('AI','G',6),('P','F',6),('AI','G',8),('P','G',9),('AI','E',9),
    ('P','D',10),('AI','G',5),('P','G',4),('AI','H',7),('P','J',9),('AI','J',11),
    ('P','I',11),('AI','L',8),('P','H',12),('AI','G',13),('P','L',9),('AI','I',9),
    ('P','M',9),('AI','N',9),('P','F',10),('AI','E',11),('P','C',10),('AI','E',10),
    ('P','E',12),('AI','F',9),
]

g = GomokuGame()
g.set_difficulty(3)
g._reset_ai_state()
g.AI_DEBUG_LOG = True

board = [[E for _ in range(15)] for _ in range(15)]
buf = io.StringIO()
fast = 0
deep = 0
for i, (who, col, row) in enumerate(MOVES, start=1):
    x, y = cv(col, row)
    if who == 'P':
        board[y][x] = PLAYER
        print(f"第{i:2d}手 玩家 -> {col}{row} ({x},{y})")
    else:
        t0 = time.time()
        with contextlib.redirect_stdout(buf):
            mv = g.ai_move([row[:] for row in board])
        dt = time.time() - t0
        dbg = buf.getvalue().strip().replace("\n", " | ")
        buf.seek(0); buf.truncate(0)
        bx, by = mv
        path = dbg
        is_fast = ('耗时≈0s' in dbg) or dt < 0.2
        if is_fast:
            fast += 1
        else:
            deep += 1
        print(f"第{i:2d}手 AI   实际落子=({x},{y})  新AI=({bx},{by}) 耗时={dt*1000:.0f}ms 路径=[{path}]")
        # 应用真实历史着法以保持局面 faithful
        board[y][x] = AI

print(f"\n=== 当前源码复现统计：快速落子(≤0.2s)={fast} 手，深搜/算杀(>0.2s)={deep} 手，共 {fast+deep} 手 ===")
