#!/usr/bin/env bash
# =============================================================================
#  diancan-pos · 云服务器 APK 构建脚本（CentOS 9 / RHEL 9 优先，兼容 Debian/Ubuntu）
#
#  用法：  bash build_apk.sh
#  可选环境变量：
#    MIRROR_BASE=https://gh-proxy.com/   GitHub 镜像前缀（服务器国内推荐）
#    P4A_TAG=v2026.05.09                 python-for-android 版本
#    HTTP_PROXY=http://127.0.0.1:7897    如服务器有代理，可加速下载
#    CLEAN=1                             清空 .buildozer 后重新构建
#
#  说明：
#  - 目标工具链：buildozer 1.6.0 + p4a v2026.05.09 + Python 3.11.9 + NDK 28c
#  - 4核4G 服务器：脚本会自动创建 4GB swap（如内存 < 8GB 且无 swap），并把
#    Gradle/JVM 内存限制在合理范围，避免 OOM。
#  - 产物：bin/*.apk
# =============================================================================
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"

MIRROR_BASE="${MIRROR_BASE:-https://gh-proxy.com/}"
P4A_TAG="${P4A_TAG:-v2026.05.09}"
P4A_DIR="$PROJECT_DIR/p4a-src/python-for-android"

echo "============================================="
echo " diancan-pos — Android APK 构建"
echo " 项目目录: $PROJECT_DIR"
echo "============================================="
cat /etc/os-release 2>/dev/null | head -n 4 || true
uname -m
free -h || true
df -h "$PROJECT_DIR" | tail -n 1 || true

# ── 0. 4核4G 内存保护：确保有 swap ───────────────────────────────────────────
TOTAL_MEM_MB=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 0)
SWAP_MB=$(awk '/SwapTotal/ {print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 0)
if [ "$TOTAL_MEM_MB" -lt 8192 ] && [ "$SWAP_MB" -lt 2048 ] && [ -w /etc/fstab ]; then
  echo "== 0/7 检测到内存 ${TOTAL_MEM_MB}MB、swap ${SWAP_MB}MB，创建 4GB swap =="
  if [ ! -f /swapfile ]; then
    sudo fallocate -l 4G /swapfile || sudo dd if=/dev/zero of=/swapfile bs=1M count=4096
    sudo chmod 600 /swapfile
    sudo mkswap /swapfile
    sudo swapon /swapfile
    grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
  else
    sudo swapon /swapfile 2>/dev/null || true
  fi
  free -h
fi

# ── 1. 系统依赖 ──────────────────────────────────────────────────────────────
echo "== 1/7 安装系统依赖 =="
if command -v dnf >/dev/null 2>&1; then
  sudo dnf install -y \
    git zip unzip java-17-openjdk-devel \
    autoconf automake libtool pkgconfig make cmake \
    zlib-devel openssl-devel bzip2-devel libffi-devel \
    ncurses-devel xz-devel gcc gcc-c++ \
    python3.11 python3.11-devel python3.11-pip \
    perl-FindBin perl-IPC-Cmd perl-JSON-PP \
    patch gettext curl
elif command -v apt-get >/dev/null 2>&1; then
  sudo apt-get update -y
  sudo apt-get install -y \
    git zip unzip openjdk-17-jdk \
    autoconf automake libtool pkg-config zlib1g-dev libncurses-dev libtinfo6 \
    libffi-dev libssl-dev cmake build-essential ccache lld \
    perl \
    python3 python3-pip python3-venv python3-dev \
    patch gettext curl
else
  echo "ERROR: 未识别的包管理器（需要 dnf 或 apt-get）"
  exit 1
fi

# ── 2. Python 3.11+ 构建虚拟环境 ────────────────────────────────────────────
echo "== 2/7 准备 Python 构建虚拟环境 =="
PYTHON_BIN=""
for cand in python3.11 python3.12 python3.13 python3; do
  if command -v "$cand" >/dev/null 2>&1; then
    if "$cand" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'; then
      PYTHON_BIN="$cand"
      break
    fi
  fi
done
if [ -z "$PYTHON_BIN" ]; then
  echo "ERROR: 未找到 Python 3.11+"
  exit 1
fi
VENV="${HOME}/.venv-diancan-build"
if [ ! -d "$VENV" ]; then
  "$PYTHON_BIN" -m venv "$VENV"
fi
# shellcheck disable=SC1090
source "$VENV/bin/activate"
python --version
python -m pip install --upgrade pip setuptools wheel
pip install "buildozer==1.6.0" "cython==0.29.37"

# ── 3. python-for-android 源码 ───────────────────────────────────────────────
echo "== 3/7 准备 python-for-android ${P4A_TAG} =="
mkdir -p "$PROJECT_DIR/p4a-src"
if [ ! -f "$P4A_DIR/pythonforandroid/toolchain.py" ]; then
  ARCHIVE="$PROJECT_DIR/p4a-src/p4a.tar.gz"
  P4A_TARBALL="https://github.com/kivy/python-for-android/archive/refs/tags/${P4A_TAG}.tar.gz"
  DOWNLOADED=0
  for PROXY in "$MIRROR_BASE" "https://ghproxy.imciel.com/" "https://gh-proxy.com/" ""; do
    URL="${PROXY}${P4A_TARBALL}"
    echo "尝试下载：$URL"
    if curl -fL --connect-timeout 20 --retry 2 -o "$ARCHIVE" "$URL"; then
      DOWNLOADED=1
      break
    fi
  done
  if [ "$DOWNLOADED" != "1" ]; then
    echo "ERROR: python-for-android 源码下载失败。可手动下载 ${P4A_TARBALL} 解压到 $P4A_DIR"
    exit 1
  fi
  tar -xzf "$ARCHIVE" -C "$PROJECT_DIR/p4a-src"
  rm -rf "$P4A_DIR"
  mv "$PROJECT_DIR/p4a-src"/python-for-android-* "$P4A_DIR"
  rm -f "$ARCHIVE"
fi
# p4a 安装到 venv（不修改位）
pip install --no-build-isolation -e "$P4A_DIR" 2>/dev/null || pip install -e "$P4A_DIR"

# 将实际路径写入 buildozer.spec 的 p4a.source_dir
if grep -q '^p4a.source_dir' buildozer.spec; then
  sed -i "s|^p4a.source_dir *=.*|p4a.source_dir = $P4A_DIR|" buildozer.spec
else
  # 没有该行时，插入到 [buildozer] 段之前（保持在 [app] 段内）
  sed -i "/^\[buildozer\]/i p4a.source_dir = $P4A_DIR" buildozer.spec
fi
grep -n '^p4a.source_dir' buildozer.spec

# ── 4. recipe 源码走镜像 ─────────────────────────────────────────────────────
echo "== 4/7 配置 p4a recipe 下载镜像 =="
export URL_kivy="${MIRROR_BASE}https://github.com/kivy/kivy/archive/{version}.zip"
export URL_pyjnius="${MIRROR_BASE}https://github.com/kivy/pyjnius/archive/{version}.zip"
export URL_python3="${MIRROR_BASE}https://github.com/python/cpython/archive/refs/tags/v{version}.tar.gz"
export URL_hostpython3="${MIRROR_BASE}https://github.com/python/cpython/archive/refs/tags/v{version}.tar.gz"
export URL_cython="${MIRROR_BASE}https://github.com/cython/cython/archive/{version}.tar.gz"
export URL_sdl2="${MIRROR_BASE}https://github.com/libsdl-org/SDL/releases/download/release-{version}/SDL2-{version}.tar.gz"
export URL_sdl2_image="${MIRROR_BASE}https://github.com/libsdl-org/SDL_image/releases/download/release-{version}/SDL2_image-{version}.tar.gz"
export URL_sdl2_mixer="${MIRROR_BASE}https://github.com/libsdl-org/SDL_mixer/releases/download/release-{version}/SDL2_mixer-{version}.tar.gz"
export URL_sdl2_ttf="${MIRROR_BASE}https://github.com/libsdl-org/SDL_ttf/releases/download/release-{version}/SDL2_ttf-{version}.tar.gz"
export URL_png="${MIRROR_BASE}https://github.com/glennrp/libpng/archive/v{version}.zip"
export URL_jpeg="${MIRROR_BASE}https://github.com/libjpeg-turbo/libjpeg-turbo/archive/{version}.tar.gz"
export URL_libffi="${MIRROR_BASE}https://github.com/libffi/libffi/archive/{version}.tar.gz"
export URL_sqlite3="${MIRROR_BASE}https://github.com/sqlite/sqlite/archive/refs/tags/version-{version}.tar.gz"
export URL_Pillow="${MIRROR_BASE}https://github.com/python-pillow/Pillow/archive/{version}.tar.gz"
export URL_openssl="${MIRROR_BASE}https://github.com/openssl/openssl/releases/download/openssl-{version}/openssl-{version}.tar.gz"
# reportlab 官方 recipe 指向已失效的 hg.reportlab.com；改用清华 PyPI 镜像上的 wheel
export URL_reportlab="https://pypi.tuna.tsinghua.edu.cn/packages/73/12/6444906db1bc65d3a8118afb089d53c7eeca0726164f51eb3599de1d0665/reportlab-4.2.5-py3-none-any.whl"
# PyPI 国内加速（避免 pip 安装 build/setuptools 时卡死；可用环境变量覆盖）
export PIP_INDEX_URL="${PIP_INDEX_URL:-https://pypi.tuna.tsinghua.edu.cn/simple}"
export PIP_TRUSTED_HOST="${PIP_TRUSTED_HOST:-pypi.tuna.tsinghua.edu.cn}"
# 非 GitHub 源
export URL_liblzma="https://sourceforge.net/projects/lzmautils/files/xz-{version}.tar.gz/download"
export URL_freetype="https://download.savannah.gnu.org/releases/freetype/freetype-{version}.tar.gz"
export URL_libiconv="https://mirrors.cloud.tencent.com/gnu/libiconv/libiconv-{version}.tar.gz"
export URL_libbz2="https://sourceware.org/pub/bzip2/bzip2-{version}.tar.gz"
export URL_harfbuzz="https://github.com/harfbuzz/harfbuzz/releases/download/{version}/harfbuzz-{version}.tar.xz"

# git clone（sdl2_image 子模块）也走镜像
export GIT_CONFIG_COUNT="${GIT_CONFIG_COUNT:-0}"
export GIT_CONFIG_KEY_0="url.${MIRROR_BASE}https://github.com/.insteadOf"
export GIT_CONFIG_VALUE_0="https://github.com/"
export GIT_TERMINAL_PROMPT=0

# ── 5. 修补 p4a 2026.5.9 的 sdl2_image recipe：只克隆 libwebp 子模块 ─────────
echo "== 5/7 修补 sdl2_image recipe（只拉 libwebp，跳过其余大子模块）=="
cat > "$P4A_DIR/pythonforandroid/recipes/sdl2_image/__init__.py" <<'PYEOF'
import os
import sh
from pythonforandroid.logger import shprint
from pythonforandroid.recipe import BootstrapNDKRecipe


class LibSDL2Image(BootstrapNDKRecipe):
    version = '2.8.2'
    url = 'https://github.com/libsdl-org/SDL_image/releases/download/release-{version}/SDL2_image-{version}.tar.gz'
    dir_name = 'SDL2_image'
    patches = ['enable-webp.patch']

    def get_include_dirs(self, arch):
        return [os.path.join(self.ctx.bootstrap.build_dir, "jni", "SDL2_image", "include")]

    def prebuild_arch(self, arch):
        build_dir = self.get_build_dir(arch.arch)
        gmodules = os.path.join(build_dir, ".gitmodules")
        if os.path.exists(gmodules):
            with open(gmodules, "r") as file:
                for section in file.read().split('[submodule "')[1:]:
                    line_split = section.split(" = ")
                    path = line_split[1].split("\n")[0].strip()
                    if os.path.basename(path) != "libwebp":
                        continue
                    url = line_split[2].split("\n")[0].strip()
                    branch = line_split[-1].strip()
                    clone_path = os.path.join(build_dir, path)
                    if not os.path.exists(clone_path) or not os.listdir(clone_path):
                        ok = False
                        for attempt in range(5):
                            try:
                                print("Cloning SDL2_image submodule libwebp (attempt %d)..." % (attempt + 1))
                                shprint(sh.git, "clone", url, "--depth", "1", "-b",
                                        branch, clone_path, "--recursive")
                                ok = True
                                break
                            except Exception as e:
                                print("libwebp clone failed: %s" % e)
                                sh.rm("-rf", clone_path)
                        if not ok:
                            raise Exception("Failed to clone SDL2_image libwebp submodule")
        super().prebuild_arch(arch)


recipe = LibSDL2Image()
PYEOF

# ── 6. 4核4G 资源限制 + SDK 镜像 ────────────────────────────────────────────
echo "== 6/7 配置 Gradle/JVM 内存限制 =="
# Gradle 默认会用机器内存的较大比例，4G 机器容易 OOM；在 bootstrap 模板里限制堆大小
GRADLE_TMPL="$P4A_DIR/pythonforandroid/bootstraps/common/build/templates/gradle.tmpl.properties"
if [ -f "$GRADLE_TMPL" ]; then
  if ! grep -q "org.gradle.jvmargs" "$GRADLE_TMPL"; then
    echo 'org.gradle.jvmargs=-Xmx1536m -XX:MaxMetaspaceSize=512m -Dfile.encoding=UTF-8' >> "$GRADLE_TMPL"
  fi
fi
export GRADLE_OPTS="${GRADLE_OPTS:--Xmx1024m -Dorg.gradle.daemon=false}"

# SDK/NDK 走腾讯云镜像（如不生效则回退 Google 官方源）
export SDK_MIRROR="${SDK_MIRROR:-https://mirrors.cloud.tencent.com/AndroidSDK/}"

# Gradle 分发包走腾讯云镜像：
# services.gradle.org 在国内经常卡死（实测 220MB 下到 140MB 后一小时不动）。
# 做法：构建前检查 ~/.gradle/wrapper/dists 里已有的半截/损坏包，改用腾讯镜像补齐；
# Wrapper 发现缓存里已有完整 zip 就会跳过联网下载，直接解压使用。
# 首次构建目录还不存在时，若本次卡在 "Downloading https://services.gradle.org/..."，
# 见 README / BUILD_SERVER.md 里的手动放置方法。
GRADLE_MIRROR="${GRADLE_MIRROR:-https://mirrors.cloud.tencent.com/gradle}"
for WDIR in "$HOME/.gradle/wrapper/dists"/gradle-*/*/; do
  [ -d "$WDIR" ] || continue
  ZNAME=$(basename "$(dirname "$WDIR")")   # 例如 gradle-8.14.3-all
  ZIP="$WDIR/${ZNAME}.zip"
  PART="$WDIR/${ZNAME}.zip.part"
  if [ -f "$ZIP" ] && unzip -tq "$ZIP" >/dev/null 2>&1; then
    continue                                 # 已有完整 zip，跳过
  fi
  if [ -f "$PART" ] || [ -f "$ZIP" ]; then
    echo "== 修复半截/损坏的 Gradle 包：$ZIP，改用腾讯镜像 =="
    rm -f "$PART" "$ZIP" "$WDIR"/*.lck
    if curl -fL --retry 3 --connect-timeout 20 -o "$ZIP" "${GRADLE_MIRROR}/${ZNAME}.zip"; then
      unzip -tq "$ZIP" >/dev/null 2>&1 || { echo "WARN: 下载的 Gradle 包校验失败"; rm -f "$ZIP"; }
    else
      echo "WARN: 腾讯镜像下载失败，Gradle Wrapper 将自行下载"
      rm -f "$ZIP"
    fi
  fi
done

if command -v java >/dev/null 2>&1; then java -version 2>&1 | head -n 2; fi
free -h || true

# ── 7. 构建 ──────────────────────────────────────────────────────────────────
echo "== 7/7 构建 debug APK =="
# 默认保留 .buildozer 便于断点续跑；CLEAN=1 清空后从头构建
if [ "${CLEAN:-0}" = "1" ]; then
  rm -rf .buildozer
fi
buildozer -v android debug 2>&1 | tee build.log

echo "============================================="
echo " BUILD COMPLETE"
ls -lh bin/*.apk 2>/dev/null || echo "未找到 bin/*.apk，请查看 build.log 尾部"
echo "============================================="
