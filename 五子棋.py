# -*- coding: utf-8 -*-
"""五子棋 - 人机对战（程序入口 / 兼容薄壳）。

历史上本文件是 2900+ 行的单体实现，已按职责重构为 gomoku_game/ 包：
  - constants.py  全局常量 + GUI 组件导入
  - managers.py   音效 / 计时 / 战绩 / 配置 / 主题 管理器
  - evaluation.py 局面评估与候选排序（EvaluationMixin）
  - threats.py    棋型识别与战术着法（ThreatMixin）
  - search.py     VCF/VCT + Minimax 搜索引擎（SearchMixin）
  - assist.py     必赢辅助（AssistMixin）
  - render.py     界面渲染（RenderMixin）
  - records.py    棋谱与关于（RecordMixin）
  - game.py       GomokuGame 主类（组装 mixin + 主流程）

本文件仅作为入口与向后兼容层：保留 `from 五子棋 import GomokuGame, BOARD_SIZE, ...`
与直接运行 `python 五子棋.py` 的用法不变。
"""
from gomoku_game.constants import (
    BOARD_SIZE, GRID, MARGIN, MENU_HEIGHT, STATUS_HEIGHT,
    SCREEN_WIDTH, SCREEN_HEIGHT,
    BOARD_BG, LINE_COLOR, STAR_POINT,
    MENU_BAR, MENU_PANEL, MENU_HOVER,
    PLAYER, AI, EMPTY,
    GAME_RUNNING, PLAYER_WIN, AI_WIN, DRAW,
    GUI_AVAILABLE,
)
from gomoku_game.managers import (
    SoundManager, GameTimer, Statistics, ConfigManager, ThemeManager,
)
from gomoku_game.game import GomokuGame

__all__ = [
    "GomokuGame",
    "BOARD_SIZE", "GRID", "MARGIN", "MENU_HEIGHT", "STATUS_HEIGHT",
    "SCREEN_WIDTH", "SCREEN_HEIGHT",
    "BOARD_BG", "LINE_COLOR", "STAR_POINT",
    "MENU_BAR", "MENU_PANEL", "MENU_HOVER",
    "PLAYER", "AI", "EMPTY",
    "GAME_RUNNING", "PLAYER_WIN", "AI_WIN", "DRAW",
    "GUI_AVAILABLE",
    "SoundManager", "GameTimer", "Statistics", "ConfigManager", "ThemeManager",
]


# ====================== 主程序入口 ======================
if __name__ == "__main__":
    game = GomokuGame()
    game.run()
