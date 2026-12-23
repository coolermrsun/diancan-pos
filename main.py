"""
点餐收银 —— Kivy 安卓应用
===================================
程序入口。快速三阶段启动模型：

  阶段 1  build()       —— 仅创建加载页 → 立即渲染
  阶段 2  on_start()    —— 数据库初始化在后台线程中执行（不阻塞界面）
  阶段 3  _add_*()      —— 数据库就绪后每帧创建一个页面
                           让安卓布局引擎在添加下一个页面之前先确定各页面的尺寸，
                           避免页面堆叠在一起。

桌面端运行：  python main.py
打包 APK：    参见 build_apk.sh（需要 WSL2 / Linux + Buildozer）
"""

import os
import sys
import traceback
import threading

# ── 必须在导入 kivy 模块之前配置 Kivy 运行环境 ────────────────────────────────
if os.name == "nt":
    os.environ["KIVY_GL_BACKEND"] = "angle_sdl2"   # 兼容 Windows

# ─── 中文字体 ──────────────────────────────────────────────────────────────────
# Kivy 默认字体（Roboto / DejaVu）不含汉字，安卓端未装中文字体时中文全部显示为 □。
# 因此在导入 kivy.core.text 之前，把随包携带的 Noto Sans SC 设为全局默认字体；
# 必须早于任何 kivy.core.text / kivy.uix 的导入，否则 DEFAULT_FONT 已被固化。
_APP_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
_FONT_DIR = os.path.join(_APP_DIR, "fonts")


def _setup_cjk_default_font():
    from kivy.config import Config
    from kivy.resources import resource_add_path

    resource_add_path(_FONT_DIR)
    Config.set("kivy", "default_font", [
        "NotoSansSC",
        "NotoSansSC-Regular.otf",   # regular
        "NotoSansSC-Regular.otf",   # italic（无斜体文件，用 regular 代替）
        "NotoSansSC-Bold.otf",      # bold
        "NotoSansSC-Bold.otf",      # bolditalic
    ])


if os.path.exists(os.path.join(_FONT_DIR, "NotoSansSC-Regular.otf")):
    try:
        _setup_cjk_default_font()
    except Exception:
        traceback.print_exc()

# ─── 启动日志 ──────────────────────────────────────────────────────────────────
def safe_log_startup(message):
    print(f"[启动] {message}")
    try:
        log_dir = "."
        if os.name == 'posix':
            log_dir = "/data/data/org.restaurantpos.restaurantpos/files/app"
        os.makedirs(log_dir, exist_ok=True)
        with open(os.path.join(log_dir, "pos_startup.log"), "a", encoding="utf-8") as f:
            import datetime
            f.write(f"{datetime.datetime.now()}: {message}\n")
    except Exception as e:
        print(f"[日志错误] {e}")

def safe_log_crash(tb_msg):
    print(f"[崩溃]\n{tb_msg}", file=sys.stderr)
    try:
        log_dir = "."
        if os.name == 'posix':
            log_dir = "/data/data/org.restaurantpos.restaurantpos/files/app"
        os.makedirs(log_dir, exist_ok=True)
        with open(os.path.join(log_dir, "pos_startup_crash.log"), "a", encoding="utf-8") as f:
            import datetime
            f.write(f"{datetime.datetime.now()}:\n{tb_msg}\n")
    except Exception:
        pass

safe_log_startup("应用进程已启动。")

# ─── 阶段 1 导入 —— 只导入显示加载页所需的模块 ──────────────────────────────────
try:
    from kivy.app import App
    from kivy.uix.screenmanager import ScreenManager, Screen, FadeTransition
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.button import Button
    from kivy.uix.label import Label
    from kivy.metrics import dp
    from kivy.core.window import Window
    from kivy.core.text import LabelBase
    from kivy.graphics import Color, Rectangle
    from kivy.clock import Clock

    # 图标字体（单色 Noto Emoji）：Kivy 无字体回退机制，emoji 必须用
    # [font=EmojiFont]…[/font] 标记指定该字体才能显示，否则在安卓端是 □。
    _emoji_font = os.path.join(_FONT_DIR, "NotoEmoji.ttf")
    if os.path.exists(_emoji_font):
        LabelBase.register("EmojiFont", _emoji_font, _emoji_font, _emoji_font, _emoji_font)

    # 这里只导入数据库初始化相关函数 —— 各页面模块按需延迟导入
    from database.db import initialize_database, perform_daily_cleanup

    safe_log_startup("核心模块导入完成。")
except Exception as e:
    safe_log_crash(traceback.format_exc())
    sys.exit(1)


# ─── 配色方案 ──────────────────────────────────────────────────────────────────
BG_DARK  = (0.08, 0.08, 0.10, 1)
NAV_BG   = (0.10, 0.11, 0.14, 1)
ACCENT   = (0.12, 0.33, 0.55, 1)
TEXT     = (0.95, 0.95, 0.95, 1)
SUBTEXT  = (0.55, 0.55, 0.60, 1)
DANGER   = (0.86, 0.20, 0.21, 1)

Window.clearcolor = BG_DARK


# ─── 加载页 ────────────────────────────────────────────────────────────────────
class LoadingScreen(Screen):
    """启动时立即显示的最简页面，不依赖数据库。"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        layout = BoxLayout(orientation='vertical', padding=dp(20), spacing=dp(16))
        with layout.canvas.before:
            Color(*BG_DARK)
            self._bg = Rectangle(pos=layout.pos, size=layout.size)
        layout.bind(pos=lambda i, v: setattr(self._bg, 'pos', v),
                    size=lambda i, v: setattr(self._bg, 'size', v))

        layout.add_widget(Label(size_hint_y=0.25))

        layout.add_widget(Label(
            text='[font=EmojiFont]🍴[/font]',
            markup=True,
            font_size=dp(56),
            size_hint_y=None,
            height=dp(70),
            halign='center',
        ))

        layout.add_widget(Label(
            text='点餐收银',
            font_size=dp(24),
            color=TEXT,
            bold=True,
            halign='center',
            size_hint_y=None,
            height=dp(40),
        ))

        self._status_lbl = Label(
            text='正在启动。',
            font_size=dp(14),
            color=SUBTEXT,
            halign='center',
            size_hint_y=None,
            height=dp(28),
        )
        layout.add_widget(self._status_lbl)
        layout.add_widget(Label(size_hint_y=0.5))

        self.add_widget(layout)

        # 动态省略号 —— 立即给出视觉反馈，表明应用仍在运行
        self._dots = 0
        Clock.schedule_interval(self._tick_dots, 0.45)

    def _tick_dots(self, dt):
        self._dots = (self._dots % 3) + 1
        self._status_lbl.text = '正在启动' + '。' * self._dots

    def show_error(self, message):
        Clock.unschedule(self._tick_dots)
        self._status_lbl.text = f'[color=ff4444]{message}[/color]'
        self._status_lbl.markup = True
        self._status_lbl.color = (1, 1, 1, 1)


# ─── 底部导航栏 ────────────────────────────────────────────────────────────────
class NavBar(BoxLayout):
    """底部横向导航栏。页面尚未注册前，点击标签会被忽略。"""

    TABS = [
        ('billing',  '🧾', '收银'),
        ('menu',     '📋', '菜单'),
        ('history',  '📊', '历史'),
        ('settings', '⚙',  '设置'),
    ]

    def __init__(self, screen_manager, **kwargs):
        super().__init__(
            orientation='horizontal',
            size_hint_y=None,
            height=dp(62),
            spacing=0,
            **kwargs
        )
        self.sm = screen_manager
        self._btns = {}

        with self.canvas.before:
            Color(*NAV_BG)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda i, v: setattr(self._bg, 'pos', v),
                  size=lambda i, v: setattr(self._bg, 'size', v))

        for name, icon, label in self.TABS:
            btn = Button(
                text=f'[font=EmojiFont]{icon}[/font]\n{label}',
                markup=True,
                background_normal='',
                background_color=NAV_BG,
                color=SUBTEXT,
                font_size=dp(11),
                bold=False,
                halign='center',
                valign='middle',
            )
            btn.bind(on_press=lambda _, n=name: self.switch(n))
            self._btns[name] = btn
            self.add_widget(btn)

        self.sm.bind(current=self.on_screen_change)
        self.on_screen_change(None, self.sm.current)

    def switch(self, name):
        """切换到指定标签页。页面尚未就绪时静默忽略。"""
        if self.sm.has_screen(name):
            self.sm.current = name

    def on_screen_change(self, instance, current_screen):
        if current_screen == 'loading':
            # 处于加载页时完全隐藏导航栏
            self.height = 0
            self.opacity = 0
            self.disabled = True
        else:
            self.height = dp(62)
            self.opacity = 1
            self.disabled = False
            for n, btn in self._btns.items():
                if n == current_screen:
                    btn.background_color = ACCENT
                    btn.color = TEXT
                    btn.bold = True
                else:
                    btn.background_color = NAV_BG
                    btn.color = SUBTEXT
                    btn.bold = False


# ─── 主应用 ────────────────────────────────────────────────────────────────────
class RestaurantPOSApp(App):
    title = '点餐收银'

    # ── 阶段 1：build() —— 快速构建，不操作数据库，不加载重页面 ───────────────
    def build(self):
        safe_log_startup("阶段 1：构建最简界面...")
        try:
            root = BoxLayout(orientation='vertical')
            with root.canvas.before:
                Color(*BG_DARK)
                self._root_bg = Rectangle(pos=root.pos, size=root.size)
            root.bind(
                pos=lambda i, v: setattr(self._root_bg, 'pos', v),
                size=lambda i, v: setattr(self._root_bg, 'size', v),
            )

            sm = ScreenManager(transition=FadeTransition(duration=0.15))
            self.sm = sm

            # 仅添加加载页 —— 没有任何其他内容阻塞首帧渲染
            loading = LoadingScreen(name='loading')
            loading.pos_hint = {'x': 0, 'y': 0}   # 页面始终对齐 ScreenManager，见 _add_screen_to_sm
            sm.add_widget(loading)

            nav = NavBar(screen_manager=sm)
            self.nav = nav

            root.add_widget(sm)
            root.add_widget(nav)

            safe_log_startup("阶段 1 完成 —— 加载页已渲染。")
            return root

        except Exception as e:
            safe_log_crash(traceback.format_exc())
            return Label(
                text=f"启动失败：\n\n{traceback.format_exc()}",
                color=(1, 0.3, 0.3, 1),
                font_size=dp(11),
                halign='left',
                valign='top',
            )

    # ── 阶段 2：on_start() —— 启动后台数据库任务 ──────────────────────────────
    def on_start(self):
        safe_log_startup("阶段 2：调度后台数据库初始化...")
        if os.name != 'nt':
            try:
                from android.permissions import request_permissions, Permission
                request_permissions([
                    Permission.WRITE_EXTERNAL_STORAGE,
                    Permission.READ_EXTERNAL_STORAGE,
                    "android.permission.READ_MEDIA_IMAGES"
                ])
                safe_log_startup("已请求安卓权限。")
            except Exception as e:
                safe_log_startup(f"无法请求权限：{e}")
        # 稍作延迟，让加载页动画至少渲染一次
        Clock.schedule_once(self._launch_bg_thread, 0.15)

    def _launch_bg_thread(self, dt):
        threading.Thread(target=self._bg_db_init, daemon=True).start()

    def _bg_db_init(self):
        """在后台线程中运行，通过 Clock 切回主线程。"""
        try:
            safe_log_startup("后台线程：initialize_database()...")
            initialize_database()
            safe_log_startup("后台线程：perform_daily_cleanup()...")
            perform_daily_cleanup()
            safe_log_startup("后台线程：数据库已就绪 —— 调度首个页面。")
            Clock.schedule_once(self._add_billing_screen, 0)
        except Exception as e:
            safe_log_crash(traceback.format_exc())
            Clock.schedule_once(
                lambda dt: self._show_db_error(str(e)), 0
            )

    # ── 阶段 3：分帧创建页面 —— 每帧一个 ─────────────────────────────────────
    # 每个方法只创建一个页面，然后调度下一个页面。
    # 这样把控件构建分散到不同帧中，让安卓布局引擎在两次添加之间计算尺寸，
    # 避免控件全部堆叠到左上角的问题。

    def _add_screen_to_sm(self, screen):
        """把页面加入 ScreenManager，并始终对齐到 ScreenManager 当前的位置。

        Kivy 2.3.1 的 FadeTransition 在切页动画期间会把旧页面移出 children，
        导致 ScreenManager.pos 变化时（底部导航栏出现后 ScreenManager 上移）
        页面没有跟着移动，仍停在 (0, 0)，页面底部会被底部导航栏盖住。
        通过 pos_hint 让 FloatLayout 在每次布局时都把页面重新定位到
        ScreenManager.pos，彻底避免这种错位。
        """
        screen.pos_hint = {'x': 0, 'y': 0}
        self.sm.add_widget(screen)

    def _add_billing_screen(self, dt):
        safe_log_startup("帧：添加收银页...")
        try:
            from screens.billing import BillingScreen
            screen = BillingScreen(name='billing')
            self._add_screen_to_sm(screen)
            # 下一帧再切换，确保布局引擎先确定控件边界
            Clock.schedule_once(lambda dt: self._switch_to_billing(screen), 0)
        except Exception:
            safe_log_crash(traceback.format_exc())
        # 下一帧调度菜单页
        Clock.schedule_once(self._add_menu_screen, 0)

    def _switch_to_billing(self, screen):
        self.sm.current = 'billing'
        screen.refresh_data()
        safe_log_startup("收银页已激活 —— 应用可用。")

    def _add_menu_screen(self, dt):
        safe_log_startup("帧：添加菜单页...")
        try:
            from screens.menu import MenuScreen
            self._add_screen_to_sm(MenuScreen(name='menu'))
        except Exception:
            safe_log_crash(traceback.format_exc())
        Clock.schedule_once(self._add_history_screen, 0)

    def _add_history_screen(self, dt):
        safe_log_startup("帧：添加历史页...")
        try:
            from screens.history import HistoryScreen
            self._add_screen_to_sm(HistoryScreen(name='history'))
        except Exception:
            safe_log_crash(traceback.format_exc())
        Clock.schedule_once(self._add_settings_screen, 0)

    def _add_settings_screen(self, dt):
        safe_log_startup("帧：添加设置页...")
        try:
            from screens.settings import SettingsScreen
            self._add_screen_to_sm(SettingsScreen(name='settings'))
            safe_log_startup("所有页面已就绪。")
        except Exception:
            safe_log_crash(traceback.format_exc())

    def _show_db_error(self, message):
        """数据库初始化失败时在加载页显示错误。"""
        for screen in self.sm.screens:
            if screen.name == 'loading':
                screen.show_error(f"数据库错误：\n{message}")
                break


# ─── 程序入口 ──────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    try:
        RestaurantPOSApp().run()
    except Exception as e:
        safe_log_crash(traceback.format_exc())
        sys.exit(1)
