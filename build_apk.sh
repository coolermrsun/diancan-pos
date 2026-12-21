#!/usr/bin/env bash
# =============================================================================
#  build_apk.sh —— 点餐收银 Android APK 构建脚本
#  在 WSL2（Ubuntu 20.04+）或任意原生 Linux 环境中运行。
#  用法：  bash build_apk.sh
# =============================================================================

set -e

echo "============================================="
echo " 点餐收银 —— Android APK 构建器"
echo "============================================="

# ── 1. 系统依赖 ───────────────────────────────────────────────────────────────
echo "[1/5] 正在安装系统依赖..."
sudo apt-get update -qq
sudo apt-get install -y \
    python3 python3-pip python3-venv \
    git zip unzip openjdk-17-jdk \
    libffi-dev libssl-dev \
    build-essential ccache \
    autoconf libtool \
    libltdl-dev

# ── 2. Python 包 ──────────────────────────────────────────────────────────────
echo "[2/5] 正在安装 Python 构建工具..."
pip3 install --upgrade pip
pip3 install buildozer cython

# ── 3. Android SDK/NDK（由 Buildozer 自动处理）─────────────────────────────────
echo "[3/5] Buildozer 将在首次运行时自动下载 Android SDK 与 NDK。"
echo "      （约 2 GB 下载，首次构建耗时较长。）"

# ── 4. 构建 APK ───────────────────────────────────────────────────────────────
echo "[4/5] 正在构建 debug APK..."
cd "$(dirname "$0")"

buildozer -v android debug

# ── 5. 复制到交付目录 ─────────────────────────────────────────────────────────
echo "[5/5] 正在复制 APK 到 RestaurantPOS_Android_Build/ ..."
mkdir -p ../RestaurantPOS_Android_Build
cp bin/*.apk ../RestaurantPOS_Android_Build/RestaurantPOS.apk

echo ""
echo "============================================="
echo " 构建完成！"
echo " APK 已保存至：RestaurantPOS_Android_Build/RestaurantPOS.apk"
echo "============================================="
