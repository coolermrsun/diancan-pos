# 服务器构建说明（diancan-pos）

本项目是 Kivy + Buildozer 的 Android 应用，`buildozer` 只能在 Linux / macOS 上运行。
推荐在 4核4G 的 CentOS / RHEL 云服务器上构建。

## 一、服务器准备

- 系统：CentOS Stream 9 / RHEL 9 x86_64（也兼容 Debian / Ubuntu，脚本会自动识别 `dnf` 或 `apt-get`）。
- 内存：4核4G 可以构建。脚本会在内存 < 8GB 且无 swap 时自动创建 4GB swap，避免 SDK/NDK/Gradle 编译 OOM。
- 磁盘：至少 15GB 可用空间（首次会下载 Android SDK、NDK r28c (~722MB)、Python 源码、SDL2 等）。
- 网络：脚本默认通过 `https://gh-proxy.com/` 镜像下载 GitHub 资源；如果服务器有代理，可设置 `HTTP_PROXY` / `HTTPS_PROXY`。

## 二、上传代码

把本地 `E:\点餐系统\diancan-pos` 整个目录传到服务器，例如 `/home/<user>/diancan-pos`：

```powershell
scp -r "E:\点餐系统\diancan-pos" user@server:/home/youruser/
```

服务器上必须包含：
- `main.py`
- `buildozer.spec`
- `build_apk.sh`
- `p4a-recipes/reportlab/__init__.py`（本地 reportlab recipe）
- `database/`、`screens/`、`printer.py`、`receipt.py`、`requirements.txt`

本地测试产物（`__pycache__`、`*.db`、`pos_startup*.log`、`bin/`、`.buildozer/`）不需要上传。

## 三、在服务器上执行

```bash
cd /home/youruser/diancan-pos
chmod +x build_apk.sh
bash build_apk.sh
```

脚本依次做这些事：

1. 检查内存，4G 机器自动开 4GB swap。
2. 安装系统依赖（JDK 17、autoconf、libtool、cmake、Python 3.11 等）。
3. 创建虚拟环境 `~/.venv-diancan-build`，安装 `buildozer==1.6.0` 和 `cython==0.29.37`。
4. 从镜像下载 python-for-android `v2026.05.09` 到 `p4a-src/python-for-android`，并写入 `buildozer.spec` 的 `p4a.source_dir`。
5. 通过 `URL_<recipe>` 环境变量把 p4a recipe 源码下载地址挂到镜像。
6. 修补 p4a 的 `sdl2_image` recipe：只克隆 `libwebp` 子模块（其余 libjxl/libavif 等大仓库不参与编译，跳过避免断流）。
7. 给 Gradle 模板加 `org.gradle.jvmargs=-Xmx1536m`，限制 4G 机器上的堆内存。
8. 执行 `buildozer -v android debug`，产物在 `bin/*.apk`。

首次构建会下载 Android SDK/NDK、编译 Python/SDL2/Pillow 等，可能需要 **30–90 分钟**。
默认保留 `.buildozer` 支持断点续跑；如需从头构建：`CLEAN=1 bash build_apk.sh`。

## 四、当前工具链版本（与蓝图差异说明）

| 项 | 蓝图（RestaurantPOS_Android） | 本项目（diancan-pos） |
|---|---|---|
| python3 / hostpython3 | 3.11.9 | 3.11.9（不变） |
| p4a | buildozer 默认 master | 固定 v2026.05.09，由脚本下载 |
| kivy | 2.3.1 | 2.3.1 |
| pillow | 10.4.0 | 不写版本，用 p4a v2026.05.09 自带 recipe 的默认 11.3.0（实测 10.4.0 与 p4a 的 `setup.py.patch` 不兼容，2/4 hunk 失败；11.3.0 补丁可干净应用） |
| reportlab | 4.2.5 | 4.2.5，使用本地 recipe `p4a-recipes/reportlab/` |
| android.api | 34 | 34 |
| android.ndk | 25b | **28c**（p4a v2026.05.09 的 `RECOMMENDED_NDK_VERSION=28c`；≤25 警告） |
| android.archs | arm64-v8a | arm64-v8a |

## 五、常见报错

- **`git clone ... Connection reset by peer`**：服务器直连 github.com 不稳定。脚本已用镜像下载 p4a 并通过 `URL_<recipe>` 走镜像；若仍失败，把 `build.log` 里失败前 30 行贴出来，再给对应 recipe 加镜像。
- **`Resource temporarily unavailable` / `Killed`**：内存不足。确认 swap 已启用（`free -h`），或临时只打单架构（`android.archs = arm64-v8a` 已经只打一个）。
- **Pillow 补丁失败（`patch` hunk 不匹配）**：确认 `buildozer.spec` 里 `pillow` 没有写版本号（应让 p4a 使用与其补丁匹配的默认 11.3.0），然后 `CLEAN=1 bash build_apk.sh`。
- **NDK 版本警告**：`p4a` 对 NDK > 25 只是警告，r28c 是它自身推荐版本。
- **`p4a.source_dir` 路径不存在**：确认 `p4a-src/python-for-android/pythonforandroid/toolchain.py` 存在（脚本第 3 步会下载解压）。

## 六、产物

构建成功后 APK 在 `bin/` 下，文件名形如 `restaurantpos-1.1-…-arm64-v8a-debug.apk`。传回本地后安装到安卓手机即可。
