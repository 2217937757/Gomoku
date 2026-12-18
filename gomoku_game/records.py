# -*- coding: utf-8 -*-
"""棋谱与关于（RecordMixin）：自动保存、棋谱导出、关于信息。"""
import pygame
import math
import time
import random
import json
import os
from datetime import datetime

from .constants import *


class RecordMixin:
    
    def show_about(self):
        """显示关于信息"""
        self.show_message("五子棋 v2.0\n作者：AI 助手\n\n功能：人机对战、悔棋、难度选择\n       保存棋谱、思考时间显示")

    
    def auto_save_record(self, force_save=False):
        """自动保存棋谱（静默保存，不显示提示）
        
        Args:
            force_save: 是否强制保存（游戏结束时使用）
        """
        if not self.move_records:
            return
        
        # 游戏进行中不保存，只在游戏结束时保存
        if not force_save and self.game_state == GAME_RUNNING:
            return
        
        try:
            import os
            import time
            
            # 创建棋谱文件夹
            records_dir = os.path.join(os.getcwd(), "game_records")
            os.makedirs(records_dir, exist_ok=True)
            
            # 使用时间戳文件名，格式：gomoku_20240402_143052.txt
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = os.path.join(records_dir, f"gomoku_{timestamp}.txt")
            
            with open(filename, 'w', encoding='utf-8') as f:
                f.write("╔════════════════════╗\n")
                f.write("║      五子棋棋谱     ║\n")
                f.write("╚════════════════════╝\n\n")
                f.write(f"对局时间：{time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"总步数：{self.step}\n")
                result_text = '玩家获胜' if self.game_state == PLAYER_WIN else 'AI 获胜' if self.game_state == AI_WIN else '平局'
                f.write(f"结果：{result_text}\n")
                f.write(f"玩家用时：{self.timer.format_time(self.timer.player_time)}\n")
                f.write(f"AI 用时：{self.timer.format_time(self.timer.ai_time)}\n")
                f.write(f"难度：{self._diff_name()}\n")
                f.write(f"保存时间：{time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("\n" + "═" * 50 + "\n\n")
                
                for i, record in enumerate(self.move_records, 1):
                    move_type = "● 玩家" if record['player'] == PLAYER else "○ AI"
                    time_used = record.get('time', 0)
                    f.write(f"第{i:3d}步 {move_type:6s} -> {record['coord']:4s} "
                           f"(用时：{time_used:>5.2f}秒)\n")
            
            # 只在控制台输出，不弹窗提示
            print(f"[自动保存] 对局结束 -> game_records/{filename.split(os.sep)[-1]}")
            
        except Exception as e:
            # 自动保存失败不弹窗，只记录日志
            print(f"[自动保存失败] {type(e).__name__}: {str(e)}")

    
    def save_game_record(self):
        """手动保存棋谱到文件（带提示）"""
        if not self.move_records:
            self.show_message("还没有落子记录\n请先开始游戏")
            return
        
        try:
            import os
            import time
            
            # 创建棋谱文件夹
            records_dir = os.path.join(os.getcwd(), "game_records")
            os.makedirs(records_dir, exist_ok=True)
            
            # 生成带时间戳的文件名，格式：gomoku_20240402_143052.txt
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = os.path.join(records_dir, f"gomoku_{timestamp}.txt")
            
            print(f"准备保存棋谱到：game_records/{filename.split(os.sep)[-1]}")
            
            with open(filename, 'w', encoding='utf-8') as f:
                f.write("╔══════════════════════════════════════════╗\n")
                f.write("║          五子棋棋谱                      ║\n")
                f.write("╚══════════════════════════════════════════╝\n\n")
                f.write(f"对局时间：{time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"总步数：{self.step}\n")
                result_text = '玩家获胜' if self.game_state == PLAYER_WIN else 'AI 获胜' if self.game_state == AI_WIN else '平局'
                f.write(f"结果：{result_text}\n")
                f.write(f"玩家用时：{self.timer.format_time(self.timer.player_time)}\n")
                f.write(f"AI 用时：{self.timer.format_time(self.timer.ai_time)}\n")
                f.write(f"难度：{self._diff_name()}\n")
                f.write("\n" + "═" * 50 + "\n\n")
                
                for i, record in enumerate(self.move_records, 1):
                    move_type = "● 玩家" if record['player'] == PLAYER else "○ AI"
                    time_used = record.get('time', 0)
                    f.write(f"第{i:3d}步 {move_type:6s} -> {record['coord']:4s} "
                           f"(用时：{time_used:>5.2f}秒)\n")
            
            # 关闭弹窗，避免重复显示
            self.popup_show = False
            
            # 使用精美通知（不阻塞游戏）
            if GUI_AVAILABLE:
                self.notification = UINotification(
                    self.screen,
                    "💾 棋谱已保存",
                    position='bottom-center',
                    duration=2.0
                )
            else:
                self.show_message("✓ 保存成功！")
            
            print(f"✓ 棋谱已保存到：game_records/{filename.split(os.sep)[-1]}")
            
        except PermissionError as e:
            error_msg = f"❌ 保存失败\n\n没有写入权限\n请检查文件夹权限设置"
            self.show_message(error_msg)
            print(f"✗ 保存棋谱失败（权限错误）：{str(e)}")
        except FileNotFoundError as e:
            error_msg = f"❌ 保存失败\n\n路径不存在\n{str(e)}"
            self.show_message(error_msg)
            print(f"✗ 保存棋谱失败（路径错误）：{str(e)}")
        except Exception as e:
            error_msg = f"❌ 保存失败\n\n{type(e).__name__}\n{str(e)}"
            self.show_message(error_msg)
            print(f"✗ 保存棋谱失败（未知错误）：{str(e)}")
            import traceback
            traceback.print_exc()
