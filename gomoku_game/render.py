# -*- coding: utf-8 -*-
"""界面渲染（RenderMixin）：棋盘/棋子/菜单/弹窗/信息栏绘制。"""
import pygame
import math
import time
import random
import json
import os
from datetime import datetime

from .constants import *


class RenderMixin:
    
    def show_message(self, text, transparent_bg=False, show_new_game=False):
        """显示精美弹窗"""
        self.popup_show = True
        
        if GUI_AVAILABLE:
            # 分割标题和内容
            lines = text.split('\n')
            title = lines[0]
            content = '\n'.join(lines[1:]) if len(lines) > 1 else ""
            
            self.popup = UIPopup(
                self.screen,
                title=title,
                message=content,
                font_large=self.font_popup,
                font_small=self.font_small,
                transparent_bg=transparent_bg,
                show_new_game=show_new_game
            )
        else:
            # 基础版本（向后兼容）
            self.popup_text = text

    
    def close_popup(self):
        """关闭弹窗"""
        self.popup_show = False
        if hasattr(self, "popup"):
            self.popup = None

    
    def draw_popup(self):
        """绘制弹窗（增强版）"""
        if not self.popup_show:
            return
        
        if GUI_AVAILABLE and hasattr(self, 'popup') and self.popup:
            # 更新并绘制精美弹窗
            dt = self.clock.get_time() / 1000.0
            self.popup.update(dt)
            self.popup.draw(self.screen)
        else:
            # 基础版本（向后兼容）
            w, h = 300, 130
            x = (SCREEN_WIDTH - w) // 2
            y = (SCREEN_HEIGHT - h) // 2
            pygame.draw.rect(self.screen, (255, 255, 255), (x, y, w, h))
            pygame.draw.rect(self.screen, (0, 0, 0), (x, y, w, h), 2)
            
            txt = self.font_popup.render(self.popup_text, True, (0, 0, 0))
            ok = self.font_popup.render("确定", True, (0, 0, 0))
            
            self.screen.blit(txt, txt.get_rect(center=(SCREEN_WIDTH // 2, y + 45)))
            self.screen.blit(ok, ok.get_rect(center=(SCREEN_WIDTH // 2, y + 90)))


    def draw_menu_bar(self):
        """绘制菜单栏（带渐变效果）"""
        # 渐变背景
        for y in range(MENU_HEIGHT):
            alpha = int(240 - y * 0.5)
            color = (min(alpha, 255), min(alpha, 255), min(alpha + 20, 255))
            pygame.draw.line(self.screen, color, (0, y), (SCREEN_WIDTH, y))
        
        # 底部边框
        pygame.draw.line(self.screen, (180, 180, 180), (0, MENU_HEIGHT-1), (SCREEN_WIDTH, MENU_HEIGHT-1), 1)
        
        x = 12
        for i, item in enumerate(self.main_menu):
            txt = self.font_menu.render(item["name"], True, (0, 0, 0))
            
            # 悬停效果
            txt_rect = txt.get_rect(topleft=(x, 4))
            is_hover = txt_rect.collidepoint(self.mouse_pos)
            
            if self.active_menu == i or is_hover:
                # 圆角矩形背景
                padding = 6
                bg_rect = pygame.Rect(
                    x - padding, 
                    2, 
                    txt.get_width() + padding * 2, 
                    24
                )
                
                # 渐变背景
                if self.active_menu == i:
                    # 选中状态：蓝色渐变
                    for gy in range(24):
                        color_intensity = int(100 + 155 * (gy / 24))
                        pygame.draw.line(self.screen, (0, 0, color_intensity), 
                                       (bg_rect.left, bg_rect.top + gy), 
                                       (bg_rect.right, bg_rect.top + gy))
                else:
                    # 悬停状态：浅灰色
                    pygame.draw.rect(self.screen, (230, 230, 250), bg_rect, border_radius=4)
                
                # 边框
                pygame.draw.rect(self.screen, (100, 100, 150) if self.active_menu == i else (200, 200, 200), 
                               bg_rect, 1, border_radius=4)
                
                # 文字（选中时白色，否则黑色）
                text_color = (255, 255, 255) if self.active_menu == i else (0, 0, 0)
                text_surf = self.font_menu.render(item["name"], True, text_color)
                self.screen.blit(text_surf, (x, 4))
            else:
                self.screen.blit(txt, (x, 4))
            
            x += txt.get_width() + 28

    
    def draw_drop_menus(self):
        """绘制下拉菜单（带动画和图标）"""
        if self.active_menu is None or not self.menu_open:
            return
        
        items = self.main_menu[self.active_menu]["items"]
        x0 = 12 + self.active_menu * 85
        y0 = MENU_HEIGHT
        mw, mh = 200, len(items) * 32 + 10
        
        # 阴影效果
        for shadow_x in range(3, 0, -1):
            shadow_surface = pygame.Surface((mw + shadow_x * 2, mh + shadow_x * 2), pygame.SRCALPHA)
            alpha = int(30 * (1 - shadow_x / 3))
            pygame.draw.rect(shadow_surface, (0, 0, 0, alpha), 
                           (shadow_x * 2, shadow_x * 2, mw, mh), border_radius=5)
            self.screen.blit(shadow_surface, (x0 - shadow_x * 2, y0 + shadow_x * 2))
        
        # 主菜单背景
        pygame.draw.rect(self.screen, (255, 255, 255), (x0, y0, mw, mh), border_radius=5)
        
        # 边框
        pygame.draw.rect(self.screen, (150, 150, 150), (x0, y0, mw, mh), 2, border_radius=5)
        
        # 顶部标题栏
        title_y = y0 + 5
        pygame.draw.line(self.screen, (200, 200, 200), (x0 + 10, title_y), (x0 + mw - 10, title_y), 1)
        
        for i, item_data in enumerate(items):
            if item_data["text"] == "-":
                # 分隔线
                sep_y = y0 + 8 + i * 32
                pygame.draw.line(self.screen, (220, 220, 220), (x0 + 10, sep_y + 14), 
                               (x0 + mw - 10, sep_y + 14), 1)
                continue
            
            tx, ty = x0 + 15, y0 + 8 + i * 32
            
            # 检查是否悬停
            r = pygame.Rect(x0 + 5, ty - 2, mw - 10, 30)
            is_hover = r.collidepoint(self.mouse_pos)
            
            if is_hover:
                # 悬停高亮
                hover_surface = pygame.Surface((mw - 10, 30), pygame.SRCALPHA)
                pygame.draw.rect(hover_surface, (230, 240, 255, 180), (0, 0, mw - 10, 30), border_radius=3)
                self.screen.blit(hover_surface, (x0 + 5, ty - 2))
            
            # 绘制文字
            text_color = (0, 0, 0) if is_hover else (30, 30, 30)
            text_surf = self.font_menu.render(item_data["text"], True, text_color)
            self.screen.blit(text_surf, (tx, ty))
            
            # 绘制子菜单提示或快捷键
            rx = x0 + mw - 15
            if "sub" in item_data:
                sub_surf = self.font_small.render(item_data["sub"], True, (100, 100, 100))
                self.screen.blit(sub_surf, (rx - sub_surf.get_width(), ty + 2))
            elif "shortcut" in item_data:
                shortcut_surf = self.font_small.render(item_data["shortcut"], True, (150, 150, 150))
                self.screen.blit(shortcut_surf, (rx - shortcut_surf.get_width(), ty + 2))


    def draw_piece(self, x, y, is_black):
        """绘制棋子（带立体球状质感：底部投影 + 明暗渐变 + 高光反光）"""
        ox = MENU_HEIGHT
        cx = MARGIN + x * GRID
        cy = ox + MARGIN + y * GRID
        r = GRID // 2 - 2

        # 底部投影，营造棋子浮于棋盘之上的立体感
        pygame.draw.circle(self.screen, (110, 110, 110), (cx, cy + 2), r)

        if is_black:
            # 黑子：纯黑主体 + 左上灰色高光（受光面）
            pygame.draw.circle(self.screen, (0, 0, 0), (cx, cy), r)
            pygame.draw.circle(self.screen, (70, 70, 70), (cx - r // 3, cy - r // 3), r // 3)
            pygame.draw.circle(self.screen, (110, 110, 110), (cx - r // 4, cy - r // 4), r // 6)
        else:
            # 白子：径向渐变（中心亮白 -> 边缘浅灰），形成球体明暗
            for i in range(r, 0, -1):
                t = i / r                      # 外圈 1 -> 内圈 0
                v = int(255 - 55 * t)          # 边缘 ~200(灰) -> 中心 255(白)
                pygame.draw.circle(self.screen, (v, v, v), (cx, cy), i)
            # 边缘暗环，强化球体边界
            pygame.draw.circle(self.screen, (200, 200, 200), (cx, cy), r, 1)
            # 左上纯白高光（反光点，在浅灰边缘上明显可见）
            pygame.draw.circle(self.screen, (255, 255, 255), (cx - r // 3, cy - r // 3), r // 3)
            # 次级柔光，增加陶瓷/玻璃质感
            pygame.draw.circle(self.screen, (245, 245, 245), (cx - r // 5, cy - r // 5), r // 5)

    
    def draw_board(self):
        """绘制棋盘"""
        oy = MENU_HEIGHT
        self.screen.fill(BOARD_BG)
        
        # 绘制网格线
        for i in range(BOARD_SIZE):
            pygame.draw.line(self.screen, LINE_COLOR, 
                           (MARGIN, oy + MARGIN + i * GRID), 
                           (SCREEN_WIDTH - MARGIN, oy + MARGIN + i * GRID), 1)
            pygame.draw.line(self.screen, LINE_COLOR, 
                           (MARGIN + i * GRID, oy + MARGIN), 
                           (MARGIN + i * GRID, oy + MARGIN + GRID * (BOARD_SIZE - 1)), 1)
        
        # 绘制星位点
        for x, y in [(7, 7), (3, 3), (3, 11), (11, 3), (11, 11)]:
            pygame.draw.circle(self.screen, STAR_POINT, 
                             (MARGIN + x * GRID, oy + MARGIN + y * GRID), 4)
        
        # 最后一步高亮改在主循环"棋子绘制之后"进行，避免被棋子盖住（见 run 循环）

        # 绘制棋子（静态）
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                if self.board[y][x] != EMPTY:
                    cx = MARGIN + x * GRID
                    cy = oy + MARGIN + y * GRID
                    r = GRID // 2 - 2

                    # 底部投影，营造棋子浮于棋盘之上的立体感
                    pygame.draw.circle(self.screen, (110, 110, 110), (cx, cy + 2), r)

                    if self.board[y][x] == PLAYER:  # 黑子
                        # 纯黑主体 + 左上灰色高光（受光面）
                        pygame.draw.circle(self.screen, (0, 0, 0), (cx, cy), r)
                        pygame.draw.circle(self.screen, (70, 70, 70), (cx - r // 3, cy - r // 3), r // 3)
                        pygame.draw.circle(self.screen, (110, 110, 110), (cx - r // 4, cy - r // 4), r // 6)
                    else:  # 白子
                        # 径向渐变（中心亮白 -> 边缘浅灰），形成球体明暗
                        for i in range(r, 0, -1):
                            t = i / r
                            v = int(255 - 55 * t)
                            pygame.draw.circle(self.screen, (v, v, v), (cx, cy), i)
                        # 边缘暗环，强化球体边界
                        pygame.draw.circle(self.screen, (200, 200, 200), (cx, cy), r, 1)
                        # 左上纯白高光（反光点）
                        pygame.draw.circle(self.screen, (255, 255, 255), (cx - r // 3, cy - r // 3), r // 3)
                        # 次级柔光，增加陶瓷质感
                        pygame.draw.circle(self.screen, (245, 245, 245), (cx - r // 5, cy - r // 5), r // 5)
        
        # 绘制棋子动画（动态）
        if GUI_AVAILABLE:
            dt = self.clock.get_time() / 1000.0
            for anim in self.piece_animations[:]:
                anim.update(dt)
                anim.draw(self.screen, grid_size=GRID)
                if anim.finished:
                    self.piece_animations.remove(anim)

    
    def draw_win(self):
        """绘制胜利信息（已禁用，使用弹窗代替）"""
        # 不再显示，改用透明背景弹窗
        pass

    
    def draw_info(self):
        """绘制底部状态栏：上步(左) / 难度(中) / 步数+时间(右)。"""
        bar_top = SCREEN_HEIGHT - STATUS_HEIGHT
        # 状态栏背景面板 + 顶部分隔线
        pygame.draw.rect(self.screen, (238, 238, 242), (0, bar_top, SCREEN_WIDTH, STATUS_HEIGHT))
        pygame.draw.line(self.screen, (200, 200, 210), (0, bar_top), (SCREEN_WIDTH, bar_top), 1)

        player_time_str = self.timer.format_time(self.timer.get_player_time())
        ai_time_str = self.timer.format_time(self.timer.get_ai_time())

        # 单行：上步(左) / 难度(中) / 步数+时间(右)
        line1_y = bar_top + (STATUS_HEIGHT - 16) // 2

        # 难度（居中，蓝字 + 浅蓝底框）
        diff_text = f"难度：{self._diff_name()}"
        diff_surf = self.font_small.render(diff_text, True, (0, 90, 160))
        diff_x = SCREEN_WIDTH // 2 - diff_surf.get_width() // 2
        badge_rect = pygame.Rect(diff_x - 6, line1_y - 3, diff_surf.get_width() + 12, diff_surf.get_height() + 6)
        pygame.draw.rect(self.screen, (225, 235, 245), badge_rect, border_radius=4)
        self.screen.blit(diff_surf, (diff_x, line1_y))

        # 步数 + 时间（右对齐）
        info_text = f"步数:{self.step} | 玩家:{player_time_str} | AI:{ai_time_str}"
        info_surf = self.font_small.render(info_text, True, (0, 0, 0))
        self.screen.blit(info_surf, (SCREEN_WIDTH - info_surf.get_width() - 10, line1_y))

        # 上步（左对齐）
        if self.move_records:
            last_record = self.move_records[-1]
            player_name = '玩家' if last_record['player'] == PLAYER else 'AI'
            last_surf = self.font_small.render(f"上步:{player_name} {last_record['time']:.1f}秒", True, (0, 0, 0))
            self.screen.blit(last_surf, (10, line1_y))
