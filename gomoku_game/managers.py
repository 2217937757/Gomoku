# -*- coding: utf-8 -*-
"""独立管理器类：音效 / 计时 / 战绩统计 / 配置 / 主题。均不依赖 GomokuGame。"""
import pygame
import json
import os

from .constants import *


# ====================== 音效 ======================
class SoundManager:
    """音效管理器"""
    def __init__(self):
        self.enabled = True
        self.volume = 0.5  # 默认音量 50%
        try:
            pygame.mixer.init()
            # 生成简单的提示音
            self.click_sound = self.generate_click_sound()
            self.win_sound = self.generate_win_sound()
        except:
            self.enabled = False
            self.click_sound = None
            self.win_sound = None
    
    def generate_click_sound(self):
        """生成落子音效（简单频率）"""
        # 简化处理，使用系统声音或静音
        return None
    
    def generate_win_sound(self):
        """生成胜利音效"""
        return None
    
    def play_click(self):
        """播放落子音效"""
        if self.enabled and self.click_sound:
            self.click_sound.set_volume(self.volume)
            self.click_sound.play()
    
    def play_win(self):
        """播放胜利音效"""
        if self.enabled and self.win_sound:
            self.win_sound.set_volume(self.volume)
            self.win_sound.play()
    
    def set_volume(self, volume):
        """设置音量 (0.0-1.0)"""
        self.volume = max(0.0, min(1.0, volume))

# ====================== 计时器 ======================
class GameTimer:
    """游戏计时器"""
    def __init__(self):
        self.player_time = 0
        self.ai_time = 0
        self.start_time = 0
        self.is_running = False
        self.active_side = PLAYER  # 当前正在计时的对象：PLAYER 或 AI
        self.last_move_time = 0  # 最后一步用时
    
    def start(self):
        self.start_time = pygame.time.get_ticks()
        self.is_running = True
    
    def stop(self):
        if self.is_running:
            elapsed = (pygame.time.get_ticks() - self.start_time) / 1000.0
            if elapsed < 100:  # 防止溢出
                self.last_move_time = elapsed
                # 归属到当前正在计时的对象，避免错算
                if self.active_side == AI:
                    self.ai_time += elapsed
                else:
                    self.player_time += elapsed
        self.is_running = False
    
    def lap(self, is_ai=False):
        """计圈，记录当前步用时，并把计时权交给下一步行棋方"""
        if self.is_running:
            elapsed = (pygame.time.get_ticks() - self.start_time) / 1000.0
            if elapsed < 100:
                self.last_move_time = elapsed
                if is_ai:
                    self.ai_time += elapsed
                else:
                    self.player_time += elapsed
                self.start_time = pygame.time.get_ticks()
            # 一步落定后，下一步轮到对方行棋
            self.active_side = PLAYER if is_ai else AI
    
    def get_player_time(self):
        if self.is_running and self.active_side == PLAYER:
            return self.player_time + (pygame.time.get_ticks() - self.start_time) / 1000.0
        return self.player_time
    
    def get_ai_time(self):
        if self.is_running and self.active_side == AI:
            return self.ai_time + (pygame.time.get_ticks() - self.start_time) / 1000.0
        return self.ai_time
    
    def reset(self):
        self.player_time = 0
        self.ai_time = 0
        self.last_move_time = 0
        self.is_running = False
        self.active_side = PLAYER
    
    def format_time(self, seconds):
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins}:{secs:02d}"

# ====================== 战绩统计 ======================
class Statistics:
    """游戏战绩统计"""
    def __init__(self):
        self.games_played = 0
        self.player_wins = 0
        self.ai_wins = 0
        self.draws = 0
        self.total_steps = 0
        self.total_time = 0.0
    
    def record_game(self, result, steps, player_time):
        """记录一局游戏"""
        self.games_played += 1
        self.total_steps += steps
        self.total_time += player_time
        
        if result == PLAYER_WIN:
            self.player_wins += 1
        elif result == AI_WIN:
            self.ai_wins += 1
        else:
            self.draws += 1
    
    def get_win_rate(self):
        """获取胜率"""
        if self.games_played == 0:
            return 0.0
        return (self.player_wins / self.games_played) * 100
    
    def get_avg_steps(self):
        """获取平均步数"""
        if self.games_played == 0:
            return 0
        return self.total_steps / self.games_played
    
    def get_avg_time(self):
        """获取平均每局用时"""
        if self.games_played == 0:
            return 0.0
        return self.total_time / self.games_played
    
    @staticmethod
    def format_time(seconds):
        """格式化时间为 MM:SS"""
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins}:{secs:02d}"
    
    def to_dict(self):
        """转换为字典"""
        return {
            'games_played': self.games_played,
            'player_wins': self.player_wins,
            'ai_wins': self.ai_wins,
            'draws': self.draws,
            'total_steps': self.total_steps,
            'total_time': self.total_time
        }
    
    def from_dict(self, data):
        """从字典加载"""
        self.games_played = data.get('games_played', 0)
        self.player_wins = data.get('player_wins', 0)
        self.ai_wins = data.get('ai_wins', 0)
        self.draws = data.get('draws', 0)
        self.total_steps = data.get('total_steps', 0)
        self.total_time = data.get('total_time', 0.0)

# ====================== 配置管理 ======================
# ====================== 配置管理 ======================
class ConfigManager:
    """配置管理器"""
    def __init__(self):
        self.config_file = "config.json"
        self.config = {
            'difficulty': 2,  # 1=简单，2=困难
            'volume': 0.5,    # 音量 0.0-1.0
            'theme': 'classic',  # 主题：classic, bamboo, stone, dark
            'window_size': (SCREEN_WIDTH, SCREEN_HEIGHT),
            'fullscreen': False
        }
        self.load_config()
    
    def load_config(self):
        """加载配置"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    saved_config = json.load(f)
                    self.config.update(saved_config)
                print(f"✓ 配置已加载：{self.config_file}")
        except Exception as e:
            print(f"✗ 加载配置失败：{e}")
    
    def save_config(self):
        """保存配置"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
            print(f"✓ 配置已保存：{self.config_file}")
        except Exception as e:
            print(f"✗ 保存配置失败：{e}")
    
    def set(self, key, value):
        """设置配置项"""
        self.config[key] = value
    
    def get(self, key, default=None):
        """获取配置项"""
        return self.config.get(key, default)

# ====================== 主题系统 ======================
class ThemeManager:
    """主题管理器"""
    def __init__(self):
        self.themes = {
            'classic': {  # 经典木质
                'name': '经典木质',
                'board_bg': (194, 154, 84),
                'line_color': (30, 30, 30),
                'star_point': (0, 0, 0),
                'piece_black_gradient': True,
                'piece_white_outline': True
            },
            'bamboo': {  # 竹制风格
                'name': '清新竹制',
                'board_bg': (210, 180, 140),
                'line_color': (60, 40, 20),
                'star_point': (80, 50, 20),
                'piece_black_gradient': True,
                'piece_white_outline': False
            },
            'stone': {  # 石制风格
                'name': '古朴石制',
                'board_bg': (128, 128, 128),
                'line_color': (200, 200, 200),
                'star_point': (180, 180, 180),
                'piece_black_gradient': False,
                'piece_white_outline': True
            },
            'dark': {  # 深色主题
                'name': '深色竞技',
                'board_bg': (40, 40, 60),
                'line_color': (200, 200, 220),
                'star_point': (255, 200, 100),
                'piece_black_gradient': True,
                'piece_white_outline': True
            }
        }
        self.current_theme = 'classic'
    
    def set_theme(self, theme_name):
        """切换主题"""
        if theme_name in self.themes:
            self.current_theme = theme_name
            return self.themes[theme_name]
        return self.themes['classic']
    
    def get_current_colors(self):
        """获取当前主题颜色"""
        theme = self.themes[self.current_theme]
        return {
            'board_bg': theme['board_bg'],
            'line_color': theme['line_color'],
            'star_point': theme['star_point']
        }
