# -*- coding: utf-8 -*-
"""全局常量与 GUI 组件导入的集中处。

各 mixin 模块通过 `from .constants import *` 获取棋盘尺寸、颜色、玩家/状态枚举，
以及 gui_components 里的动画/弹窗/字体组件（不可用时降级为 None，GUI_AVAILABLE=False）。
"""
import sys

# ====================== 配置 ======================
BOARD_SIZE = 15
GRID = 40
MARGIN = 40
MENU_HEIGHT = 28
STATUS_HEIGHT = 40  # 底部状态栏高度（步数/时间/难度）

SCREEN_WIDTH = MARGIN * 2 + GRID * (BOARD_SIZE - 1)
SCREEN_HEIGHT = MENU_HEIGHT + MARGIN * 2 + GRID * (BOARD_SIZE - 1) + STATUS_HEIGHT

# 高级棋盘
BOARD_BG = (194, 154, 84)
LINE_COLOR = (30, 30, 30)
STAR_POINT = (0, 0, 0)

# 菜单
MENU_BAR = (240, 240, 240)
MENU_PANEL = (255, 255, 255)
MENU_HOVER = (0, 0, 128)

# 游戏常量
PLAYER = 1
AI = 2
EMPTY = 0

# 游戏状态
GAME_RUNNING = 0
PLAYER_WIN = 1
AI_WIN = 2
DRAW = 3

# ====================== GUI 组件导入 ======================
try:
    from gui_components import (
        FadeAnimation,
        ScaleAnimation,
        UIMenuItem,
        UIPopup,
        UINotification,
        PieceAnimation,
        EmojiFont,  # Emoji 字体支持
    )
    GUI_AVAILABLE = True
except ImportError:
    GUI_AVAILABLE = False
    FadeAnimation = ScaleAnimation = UIMenuItem = None
    UIPopup = UINotification = PieceAnimation = EmojiFont = None
    print("警告：gui_components.py 未找到，使用基础 UI")

# 标准输出改为 UTF-8 容错，避免 ✓/⚠️ 等符号在 GBK 控制台打印时崩溃
for _s in (sys.stdout, sys.stderr):
    if _s is not None and hasattr(_s, "reconfigure"):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
