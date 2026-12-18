# -*- coding: utf-8 -*-
"""五子棋游戏包（模块化重构）。对外暴露 GomokuGame 与常用常量。"""
from .constants import (
    BOARD_SIZE, GRID, MARGIN, MENU_HEIGHT, STATUS_HEIGHT,
    SCREEN_WIDTH, SCREEN_HEIGHT,
    PLAYER, AI, EMPTY,
    GAME_RUNNING, PLAYER_WIN, AI_WIN, DRAW,
)
from .managers import SoundManager, GameTimer, Statistics, ConfigManager, ThemeManager
from .game import GomokuGame

__all__ = [
    'GomokuGame', 'BOARD_SIZE', 'GRID', 'MARGIN', 'MENU_HEIGHT', 'STATUS_HEIGHT',
    'SCREEN_WIDTH', 'SCREEN_HEIGHT', 'PLAYER', 'AI', 'EMPTY',
    'GAME_RUNNING', 'PLAYER_WIN', 'AI_WIN', 'DRAW',
    'SoundManager', 'GameTimer', 'Statistics', 'ConfigManager', 'ThemeManager',
]
