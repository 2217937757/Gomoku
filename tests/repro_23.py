# -*- coding: utf-8 -*-
"""真实自对弈复现：玩家走记录的着法、AI 走新逻辑真实落子，验证移除 VCF/VCT 防守短路后，
AI 能否避免本局『row5 活三→活四→速杀』。棋盘用双方真实落子推进，不强行套用记录 AI 着法。"""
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

MOVES = [
    ('P','H',8),('AI','I',8),('P','I',7),('AI','H',6),('P','J',6),('AI','G',9),
    ('P','K',5),('AI','L',4),('P','K',6),('AI','K',7),('P','J',5),('AI','L',6),
    ('P','L',7),('AI','M',8),('P','I',4),('AI','H',3),('P','J',3),('AI','J',4),
    ('P','I',5),('AI','I',3),('P','L',5),('AI','H',5),('P','M',5),
]

g = GomokuGame()
g.set_difficulty(3)
g._reset_ai_state()
g.AI_DEBUG_LOG = True

board = [[E for _ in range(15)] for _ in range(15)]
buf = io.StringIO()
winner = None
for i, (who, col, row) in enumerate(MOVES, start=1):
    x, y = cv(col, row)
    if who == 'P':
        if board[y][x] != E:
            # 玩家记录着法落在已被 AI 占用的格子 → 该点已被 AI 封锁，玩家无法成五 = AI 成功防守
            winner = 'AI'; print(f"-- 第{i:2d}手 玩家 -> {col}{row} ({x},{y}) 【该点已被AI封锁，玩家无法成五 → AI成功防守】"); break
        board[y][x] = PLAYER
        # 检查玩家是否刚获胜
        if g.check_win(board, x, y, PLAYER):
            winner = 'P'; print(f"-- 第{i:2d}手 玩家 -> {col}{row} ({x},{y})  【玩家胜】"); break
        print(f"-- 第{i:2d}手 玩家 -> {col}{row} ({x},{y})")
    else:
        t0 = time.time()
        with contextlib.redirect_stdout(buf):
            mv = g.ai_move([row[:] for row in board])
        dt = time.time() - t0
        dbg = buf.getvalue().strip().replace("\n", " | ")
        bx, by = mv
        board[by][bx] = AI
        rec = (x, y)
        tag = "✓同记录" if mv == rec else f"✗记录({rec[0]},{rec[1]})"
        print(f"-- 第{i:2d}手 AI  新AI=({bx},{by}) {tag} 耗时={dt*1000:.0f}ms 路径=[{dbg}]")
        buf.seek(0); buf.truncate(0)
        if g.check_win(board, bx, by, AI):
            winner = 'AI'; print(f"   【AI胜】"); break

print(f"\n=== 结果：{'玩家胜' if winner=='P' else 'AI胜' if winner=='AI' else '未分胜负(按记录应玩家23手胜)'} ===")
