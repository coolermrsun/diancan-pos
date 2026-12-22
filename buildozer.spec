[app]
# ─── 应用标识 ──────────────────────────────────────────────────────────────────
title = 点餐收银
package.name = restaurantpos
package.domain = org.restaurantpos
version = 1.1

# ─── 源码 ──────────────────────────────────────────────────────────────────────
source.dir = .
# otf/ttf：fonts/ 下的中文字体（Noto Sans SC）与图标字体（Noto Emoji），必须打包进 APK
source.include_exts = py,png,jpg,kv,atlas,db,ico,otf,ttf,txt
# 不打包进 APK 的目录（构建工具链/文档，体积大且运行期用不到）
source.exclude_dirs = p4a-src, p4a-recipes, docs, bin, __pycache__

# ─── 依赖 ──────────────────────────────────────────────────────────────────────
# 目标工具链：buildozer 1.6.0 + python-for-android (p4a) v2026.05.09 + Python 3.11.9
# reportlab 4.x：纯 Python 实现（移除了在 Python 3.11 上编译失败的 _rl_accel C 扩展）。
#   自定义 p4a recipe（p4a-recipes/reportlab/）改为从 PyPI 下载，避免旧地址
#   hg.reportlab.com 对 4.x 标签返回 404。
# pillow：不写版本号，使用 p4a v2026.05.09 自带 Pillow recipe 的默认 11.3.0。
#   蓝图原本 pin 的 10.4.0 与 p4a 的 setup.py.patch 不兼容（实测 2/4 hunk 失败）。
# plyer 2.1.0：无 p4a recipe，作为纯 Python 依赖由 pip 安装。
requirements = python3==3.11.9,hostpython3==3.11.9,kivy==2.3.1,pillow,reportlab==4.2.5,plyer==2.1.0

# 自定义 p4a recipe 覆盖内置版本（修复 reportlab 4.x 下载地址问题）
p4a.local_recipes = ./p4a-recipes

# p4a 源码目录：由 build_apk.sh 在云服务器上自动改写为绝对路径
# （保留这一行，方便脚本用 sed 替换；本机没有 p4a-src 时 buildozer 不会用到它）
p4a.source_dir = ./p4a-src/python-for-android

# ─── 屏幕方向 ──────────────────────────────────────────────────────────────────
orientation = portrait

# ─── 安卓配置 ──────────────────────────────────────────────────────────────────
android.api = 34
android.permissions = WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE,INTERNET,READ_MEDIA_IMAGES,BLUETOOTH,BLUETOOTH_ADMIN,BLUETOOTH_CONNECT,BLUETOOTH_SCAN
android.minapi = 21
# p4a v2026.05.09 推荐 NDK 28c（MIN_NDK_VERSION=25、MAX_NDK_VERSION=25，>25 仅警告）
android.ndk = 28c
android.ndk_api = 21
android.archs = arm64-v8a

# 注意：不要配置 android.sdk —— 该项已废弃且会产生警告/错误
# SDK 由工作流或 Buildozer 自动管理

# 全屏模式（0 = 显示状态栏）
android.fullscreen = 0

# 自动接受 Android SDK 许可协议
android.accept_sdk_license = True

# ─── 外观 ──────────────────────────────────────────────────────────────────────
# presplash.filename = %(source.dir)s/assets/logo.png
# icon.filename      = %(source.dir)s/assets/icon.png

# ─── 构建配置 ──────────────────────────────────────────────────────────────────
[buildozer]
log_level = 2
warn_on_root = 1
