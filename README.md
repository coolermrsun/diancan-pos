# 点餐收银 —— Android 移动端

[![Python](https://img.shields.io/badge/Python-3.11-blue.svg?logo=python)](https://www.python.org/)
[![Framework-Kivy](https://img.shields.io/badge/Framework-Kivy%202.3-green.svg)](https://kivy.org/)
[![Platform-Android](https://img.shields.io/badge/Platform-Android%2010%2B-3DDC84.svg?logo=android)](https://www.android.com/)
[![Printer-ESC%2FPOS](https://img.shields.io/badge/Printer-Bluetooth%20ESC%2FPOS-blueviolet.svg)](printer.py)
[![Database-SQLite](https://img.shields.io/badge/Database-SQLite%203-lightgrey.svg?logo=sqlite)](https://www.sqlite.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

本项目基于 [Haroon-World/RestaurantPOS_Android](https://github.com/Haroon-World/RestaurantPOS_Android)（MIT 许可证）导入改造，保留原项目许可证与版权声明。

一款使用 **Python + Kivy** 开发、通过 **python-for-android / Buildozer** 打包的 **Android** 移动端点餐收银（POS）应用。支持离线 SQLite 数据存储、80mm/58mm 热敏小票 PDF 生成，以及通过 PyJNIus 直接连接安卓蓝牙 ESC/POS 打印机。

---

## 主要功能

- **移动端柜台与桌台开单**：快速选择商品、自定义备注行、自动计算配送费/服务费，实时计算总计。
- **蓝牙 ESC/POS 打印**：原生安卓蓝牙 RFCOMM 套接字接口，可直接连接便携式 58mm/80mm 热敏打印机（如 Goojprt、Milestone、Xprinter、Zebra），无需云端驱动。
- **内置文档引擎**：使用 ReportLab 生成热敏风格 PDF 小票，直接保存到安卓分区存储（`Documents/RestaurantPOS/Receipts/`）。
- **动态菜单管理**：随时新增、编辑、删除、改价菜品，支持实时模糊搜索。
- **自动化运营周期**：按可配置的数据保留规则自动归档/清理每日交易数据，优化 SQLite 性能。
- **GitHub Actions 持续集成**：每次推送或发版自动通过 Buildozer 容器编译生成 `.apk`。

---

## 界面预览

| 销售与收银界面 | 菜单管理界面 |
| :---: | :---: |
| ![安卓收银界面](docs/screenshots/pos_android_billing.png) | ![安卓菜单界面](docs/screenshots/pos_android_menu.png) |
| *实时购物车、费用与蓝牙打印* | *菜品录入与实时价格* |

---

## 系统架构与硬件链路

```mermaid
graph TD
    用户[触屏界面 / Kivy GUI] --> 控制器[应用协调层]
    控制器 --> 本地数据库[(应用私有 SQLite 存储)]
    控制器 --> PDF引擎[ReportLab PDF 引擎]
    控制器 --> 蓝牙服务[PyJNIus 蓝牙适配器]
    
    PDF引擎 --> 分区存储[安卓分区存储 / Documents]
    蓝牙服务 --> RFCOMM[安卓蓝牙 RFCOMM 套接字]
    RFCOMM --> 打印机[无线 58mm/80mm 热敏打印机]
```

---

## 技术规格

| 组件 | 技术 | 作用 |
| :--- | :--- | :--- |
| **编程语言** | Python 3.11 | 核心业务逻辑与数据库查询 |
| **界面框架** | Kivy 2.3.1 | 跨平台移动端触控控件与画布渲染 |
| **硬件桥接** | PyJNIus（`p4a`） | 安卓 Java 原生接口，用于蓝牙设备发现与套接字通信 |
| **小票渲染** | ReportLab 4.2+ | 生成带店铺 Logo 的 80mm 热敏小票 PDF |
| **文件选择** | Plyer 2.1.0 | 安卓原生 SAF 相册选择器，用于选择店铺 Logo |
| **打包工具** | Buildozer / P4A | 自动调用安卓 Gradle 工具链编译 APK |

---

## 快速开始与开发环境

### 桌面端测试与开发

部署到真机前，可先在电脑上运行移动端布局：

1. **克隆仓库：**
   ```bash
   git clone https://github.com/coolermrsun/diancan-pos.git
   cd diancan-pos
   ```

2. **创建并激活虚拟环境：**
   ```bash
   python -m venv .venv
   .\.venv\Scripts\activate
   ```

3. **安装依赖：**
   ```bash
   pip install -r requirements.txt
   ```

4. **运行 Kivy 应用：**
   ```bash
   python main.py
   ```

---

## 编译 Android APK

仓库已内置 `buildozer.spec`、`p4a-recipes/` 本地 recipe 与 GitHub Actions 自动构建流程（`.github/workflows/build_apk.yml`）。

### 方式一：云服务器一键构建（推荐，CentOS 9 / RHEL 9，4核4G 即可）

```bash
bash build_apk.sh
```

脚本会自动准备依赖、固定 python-for-android `v2026.05.09`、必要时创建 swap、配置下载镜像并执行 `buildozer -v android debug`。详细步骤与常见报错见 [BUILD_SERVER.md](BUILD_SERVER.md)。

### 方式二：本地 Linux / WSL2 构建

```bash
pip install buildozer
buildozer android debug
```

编译产物会生成在 `bin/` 目录下。

---

## 项目结构

```
diancan-pos/
├── .github/workflows/      # 自动 Buildozer 持续集成流程
├── database/
│   └── db.py               # SQLite 建表、增删改查与维护逻辑
├── docs/
│   └── screenshots/        # 移动端界面截图
├── screens/
│   ├── billing.py          # 收银台：购物车、订单计算、结账
│   ├── menu.py             # 菜品录入与菜单管理
│   ├── history.py          # 销售记录与补打小票弹窗
│   └── settings.py         # 店铺设置、费用与蓝牙打印机配对
├── buildozer.spec          # 安卓包名、版本与权限配置
├── build_apk.sh            # 云服务器构建脚本（CentOS/RHEL 9，兼容 Debian/Ubuntu）
├── BUILD_SERVER.md         # 服务器构建步骤与排错说明
├── p4a-recipes/
│   └── reportlab/          # reportlab 4.2.5 纯 Python 本地 p4a recipe
├── printer.py              # PyJNIus 蓝牙 ESC/POS 原始套接字驱动
├── receipt.py              # ReportLab PDF 小票生成器
├── main.py                 # Kivy 应用生命周期与页面管理
├── LICENSE                 # MIT 许可证
└── README.md               # 项目说明文档
```

---

## 许可证

本项目基于 [MIT 许可证](LICENSE) 发布。

---

## 原作者与联系信息

**Muhammad Haroon Siddique**  
AI & Software Engineer | Top Position, Arfa Karim Fellowship Program 2026  
- **LinkedIn**: [linkedin.com/in/muhammad-haroon-engr](https://www.linkedin.com/in/muhammad-haroon-engr)  
- **GitHub**: [@Haroon-World](https://github.com/Haroon-World)
