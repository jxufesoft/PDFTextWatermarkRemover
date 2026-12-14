# 构建与发布文档

| 项目 | 内容 |
| --- | --- |
| 产品 / 当前版本 | PDF通用文字水印去除工具 / 1.0.0 |
| 版本唯一来源 | `app/__init__.py` 中的 `__version__ = "1.0.0"` |
| 构建工具 | PyInstaller 6.11.1、dpkg-deb、Inno Setup 6（Windows）、hdiutil（macOS） |
| 目标平台 | Linux（麒麟 V10 / Ubuntu 18.04+）、Windows 10/11 x64、macOS 11+ |

## 1. 环境与依赖

| 组成 | 说明 |
| --- | --- |
| Python | 开发：3.9+；**运行时依赖决定了下限为 3.8**（pikepdf 9.x 是最后支持 3.8 的系列） |
| 运行时依赖 | `requirements.txt`：pikepdf 9.2.1、PySide6-Essentials 6.6.3.1（LGPL） |
| 开发依赖 | `requirements-dev.txt`：pytest 8.3.5、pyinstaller 6.11.1 |
| 系统工具 | Linux：`dpkg-deb`（构建 deb）；macOS：Xcode CLT（`sips`、`iconutil`、`hdiutil`）；Windows：Inno Setup 6（可选） |

> 本机（银河麒麟 V10）系统 Python 为 3.8.10，因此依赖版本在 9.2.1 / 6.6.3.1 处锁定，
> 升级依赖前请确认新版本仍支持 Python 3.8。

## 2. 开发环境准备

### 2.1 Linux / macOS

```bash
cd watermark-remover
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
python main.py                 # 启动图形界面
```

也可使用引导脚本自动建虚拟环境，然后启动：

```bash
./run.sh                       # 无 .venv 时自动调用 bootstrap.py 初始化
python3 bootstrap.py --check   # 只检查环境不安装
python3 bootstrap.py --offline # 仅用 wheels/ 目录离线安装
```

### 2.2 Windows

```bat
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
python main.py
```

或直接双击 `run.bat`（自动初始化并启动）。

### 2.3 国产系统（麒麟 KySec）注意事项

麒麟系统开启 KySec 后会**禁止在 `/home`、`/tmp`、`/var/tmp`、`/dev/shm` 执行新编译的二进制与 Python 脚本**，
表现为 `RuntimeError: Permission denied by kysec` 或启动 rc=126。构建/验证时请：

1. 把源码复制到可执行区（如 `/run/user/<uid>/`，tmpfs）再运行；
2. 避免用 `python - <<EOF` 通过标准输入执行脚本，改为写入文件后执行；
3. 正式分发使用 deb 安装包（安装到 `/opt`），由系统信任目录运行。

## 3. 测试

```bash
pytest -q
```

26 个用例覆盖判定规则、路径与文件名、设置、批量统计与 CLI（见 [测试计划](test-plan.md)）。
测试夹具 `tests/conftest.py` 使用 pikepdf 在临时目录合成 PDF，不依赖外部样本。

## 4. 打包：单文件可执行程序

### 4.1 生成图标

```bash
python packaging/make_icons.py        # 生成 packaging/assets/ 下的 png/ico
```

Windows/macOS 构建脚本会自动执行这一步；无显示器环境需加 `QT_QPA_PLATFORM=offscreen`。

### 4.2 PyInstaller（三平台通用）

```bash
pyinstaller packaging/watermark-remover.spec --noconfirm --clean
```

产物：`dist/watermark-remover`（Linux/macOS）/ `dist/watermark-remover.exe`（Windows），单文件，约 60 MB。

spec 要点（`packaging/watermark-remover.spec`）：

- 入口 `main.py`，`console=False`（Windows 下不弹黑框）；
- `EXCLUDES` 排除 `setuptools`、`pkg_resources`、`jaraco`、`backports`（**必须**，否则启动崩溃，见缺陷 DEF-001）、
  `tkinter`、`unittest`、`pytest`，以及未使用的 PySide6 子模块（QtWebEngine、QtQuick、QtNetwork 等）以减小体积；
- 图标取自 `packaging/assets/`。

### 4.3 冻结产物冒烟

```bash
./dist/watermark-remover --version
QT_QPA_PLATFORM=offscreen ./dist/watermark-remover &   # 6 秒后仍在运行即通过
./dist/watermark-remover --cli --dry-run 样本.pdf
```

预期：版本号 `watermark-remover 1.0.0`；dry-run 输出「页数=… 水印文字=… 正文文字=…」。

## 5. 发布流程

### 5.1 版本号

只修改 `app/__init__.py` 的 `__version__`；打包脚本通过参数接收版本号（默认 1.0.0），
发版时同步传入，例如 `python packaging/linux/build_deb.py --version 1.0.1`。
同时更新 `CHANGELOG.md`。

### 5.2 Linux（deb + 便携包）

在 Linux 上执行（需 `dpkg-deb`）：

```bash
pyinstaller packaging/watermark-remover.spec --noconfirm --clean
python packaging/linux/build_deb.py --version 1.0.0
```

产物（`dist/`）：

| 文件 | 说明 |
| --- | --- |
| `watermark-remover` | 单文件可执行程序 |
| `watermark-remover_1.0.0_amd64.deb` | 安装到 `/opt/watermark-remover`，命令 `/usr/bin/watermark-remover`，附菜单项与图标 |
| `watermark-remover-1.0.0-portable.tar.gz` | 便携包，内含二进制 + `run.sh` + `bootstrap.py` + 源码，可直接解压运行 |

`--skip-portable` 可只构建 deb。deb 的控制文件、菜单项、wrapper 由脚本生成，
图标以 0644 权限写入（DEF-003）。

安装/卸载验证：

```bash
sudo dpkg -i dist/watermark-remover_1.0.0_amd64.deb
watermark-remover --version
sudo dpkg -r watermark-remover
```

无 root 权限时用 `dpkg-deb -x` 解包检查目录结构。

### 5.3 Windows

在 Windows 上执行 `packaging\windows\build_win.bat`：安装依赖 → 生成图标 → PyInstaller → 若存在 Inno Setup 6，
自动调用 `ISCC.exe /DMyVersion=1.0.0 packaging\windows\installer.iss` 生成安装程序。

产物：`dist\watermark-remover.exe`（绿色版）与 `dist\watermark-remover-1.0.0-setup.exe`（安装程序）。
安装程序使用固定 AppId，升级安装会覆盖旧版本；**不创建任何自启动项**。

### 5.4 macOS

在 macOS 上执行 `bash packaging/macos/build_macos.sh 1.0.0`：安装依赖 → 生成图标与 `.icns` →
PyInstaller → 组装 `watermark-remover.app`（Info.plist：CFBundleIdentifier `com.watermark.remover`）→
`hdiutil` 生成 `dist/watermark-remover-1.0.0.dmg`。

> 未做代码签名与公证；首次打开需右键 → 打开（用户手册 2.3）。

### 5.5 持续集成

`.github/workflows/build.yml` 提供四个 job：`test`（pytest）、`linux-deb`、`windows`、`macos`，
分别构建并通过 Actions 工件上传。发布前确认四个 job 全绿。

### 5.6 发布检查单

1. `app/__init__.py` 版本号与 `CHANGELOG.md` 一致；
2. `pytest -q` 26 项全通过；
3. 三平台产物已构建，冻结产物冒烟通过（4.3）；
4. deb 安装/卸载、安装程序卸载在目标机验证一次；
5. 真实样本回归一次（至少一个 OA 公文 + 一个无水印对照）；
6. 更新 [测试计划](test-plan.md) 的执行记录与 [维护文档](maintenance.md) 的已知问题；
7. 打 tag 并归档 `dist/` 产物与校验值（`sha256sum`）。

## 6. 常见构建问题

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| 冻结产物启动即 `ModuleNotFoundError: No module named 'backports'` | PyInstaller 收集 pkg_resources 运行期钩子 | 确认 spec `EXCLUDES` 含 setuptools/pkg_resources/jaraco/backports（DEF-001） |
| 冻结产物启动后界面字体异常/空白 | 离屏/无字体环境 | 用 `QT_QPA_PLATFORM=offscreen` 冒烟；正式环境依赖系统 CJK 字体 |
| 打包产物过大（>100 MB） | 收集了未用 Qt 子模块 | 检查 spec 的 PySide6 排除列表 |
| `dpkg-deb` 未找到 | 非 Debian 系或无工具 | 在 Linux 上构建（打包不需要 root） |
| 启动报 `Permission denied by kysec` | KySec 禁止在 /home 执行 | 在 `/run/user/<uid>/` 下构建/运行，分发用 deb（第 2.3 节） |
| Inno Setup 未安装 | 未安装 ISCC | 只分发绿色版 exe，或安装 Inno Setup 6 后重跑 |
| macOS 打开提示「已损坏」 | 未签名 + 下载隔离属性 | `xattr -dr com.apple.quarantine /Applications/…app` |
