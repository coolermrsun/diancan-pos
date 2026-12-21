[app]
# ─── 应用标识 ──────────────────────────────────────────────────────────────────
title = 点餐收银
package.name = restaurantpos
package.domain = org.restaurantpos
version = 1.1

# ─── 源码 ──────────────────────────────────────────────────────────────────────
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,db,ico

# ─── 依赖 ──────────────────────────────────────────────────────────────────────
# reportlab 4.x：纯 Python 实现（移除了在 Python 3.11 上编译失败的 _rl_accel C 扩展）
# 自定义 p4a recipe（p4a-recipes/reportlab/）改为从 PyPI 下载，
# 避免旧地址 hg.reportlab.com 对 4.x 标签返回 404。
# pillow==10.4.0：固定版本，确保 p4a 交叉编译环境能够正确解析。
requirements = python3==3.11.9,hostpython3==3.11.9,kivy==2.3.1,pillow==10.4.0,reportlab==4.2.5,plyer==2.1.0

# 自定义 p4a recipe 覆盖内置版本（修复 reportlab 4.x 下载地址问题）
p4a.local_recipes = ./p4a-recipes

# ─── 屏幕方向 ──────────────────────────────────────────────────────────────────
orientation = portrait

# ─── 安卓配置 ──────────────────────────────────────────────────────────────────
android.api = 34
android.permissions = WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE,INTERNET,READ_MEDIA_IMAGES,BLUETOOTH,BLUETOOTH_ADMIN,BLUETOOTH_CONNECT,BLUETOOTH_SCAN
android.minapi = 21
android.ndk = 25b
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
