# PDF通用文字水印去除工具

办公系统（OA）导出的公文 PDF 常常带有一层浅灰色、倾斜的文字水印（如「内部资料」「仅供参考」）。
本工具用于**批量去除这类文字水印**：只删除命中「倾斜 + 浅色」特征的水印文字绘制指令，
保留正文、彩色印章、图片、表格与页面结构，输出可正常打印与检索。

![主界面](docs/images/ui-empty.png)

- 纯本地处理，不联网、不上传文件；
- 安装后不自启动；
- 支持拖拽、多选、文件夹导入与命令行批处理。

## 文档导航

| 文档 | 面向 | 内容 |
| --- | --- | --- |
| [用户手册](docs/user-manual.md) | 使用者 | 三平台安装、卸载、图文使用教程、常见问题 |
| [需求规格说明](docs/requirements.md) | 产品/测试 | 功能与非功能需求、用例、需求追踪矩阵 |
| [设计文档](docs/design.md) | 开发者 | 架构、内容流状态机、判定规则、写回策略、ADR |
| [API 文档](docs/api.md) | 开发者/集成 | Python 接口、事件协议、CLI、设置格式 |
| [测试计划与报告](docs/test-plan.md) | 测试/质量 | 测试策略、用例、真实样本与产物验证记录 |
| [构建与发布](docs/build.md) | 开发者/运维 | 环境准备、打包三平台产物、发布检查单 |
| [维护文档](docs/maintenance.md) | 维护者 | 代码导读、常见修改、排障流程、已知限制 |
| [贡献指南](CONTRIBUTING.md) | 贡献者 | 开发规范、测试要求、提交规范 |
| [更新日志](CHANGELOG.md) | 所有人 | 版本变更记录 |

> 文档入口见 [docs/index.md](docs/index.md)。

## 功能特性

- **批处理**：拖拽多个 PDF、拖入文件夹、浏览选择；一次处理任意数量，单文件失败不影响整批；
- **输出可控**：默认输出到源文件同目录（文件名追加 `_无水印`），也可指定统一输出目录；
- **安全写回**：同盘临时文件 + 原子替换，保留源文件权限位；可选「覆盖原文件」（二次确认）；
- **可视化界面**：PySide6 浅色卡片界面，文件表格显示大小/状态/说明，实时进度与运行日志；
- **可调判定**：倾斜阈值（默认 0.35）与颜色阈值（默认 0.2），无需改代码即可适配异常样本；
- **加密支持**：可为加密 PDF 提供打开密码；
- **日志与清理**：滚动日志、界面日志面板；启动与运行期自动清理过期日志与临时文件；
- **跨平台**：Windows（exe/安装程序）、Linux（deb，兼容银河麒麟 V10 / 便携包）、macOS（.app/dmg）；
- **命令行模式**：`--cli` 批量处理与 `--dry-run` 预检，便于脚本集成。

## 快速开始

### 源码运行

```bash
python3 bootstrap.py            # 首次：创建 .venv 并安装依赖
python3 main.py                 # 启动图形界面
python3 main.py --cli 文件.pdf --dry-run   # 命令行预检（只统计不写文件）
```

Linux/macOS 也可直接执行 `bash run.sh`，Windows 双击 `run.bat`。

### 安装包

| 平台 | 产物 | 安装方式 |
| --- | --- | --- |
| Linux（含银河麒麟） | `watermark-remover_1.0.0_amd64.deb` | `sudo dpkg -i 文件.deb` |
| Linux 便携版 | `watermark-remover-1.0.0-portable.tar.gz` | 解压后运行 `./watermark-remover` |
| Windows | `watermark-remover.exe` / `watermark-remover-1.0.0-setup.exe` | 双击绿色版，或运行安装程序 |
| macOS | `watermark-remover-1.0.0.dmg` | 打开 dmg，把应用拖入「应用程序」 |

构建方法见 [构建与发布文档](docs/build.md)；安装细节见 [用户手册](docs/user-manual.md#2-安装)。

## 目录结构

```
app/
  core/            去水印核心（watermark/批量/路径/日志/清理/设置），不依赖 GUI
  ui/              PySide6 界面（主窗口、控件、工作线程、主题、图标）
  cli.py           命令行入口
main.py            GUI 入口（--cli 时转命令行）
bootstrap.py       首次运行的环境初始化（venv + 依赖）
packaging/         PyInstaller spec、图标生成、deb/Windows/macOS 打包脚本
tests/             pytest 单元与端到端测试（26 项）
docs/              需求、设计、API、测试、构建、维护、用户手册与配图
```

## 处理选项

| 选项 | 默认 | 说明 |
| --- | --- | --- |
| 输出位置 | 源文件目录 | 「与源文件同目录」或「指定输出目录」 |
| 文件名后缀 | `_无水印` | 重名自动追加 ` (1)` |
| 直接覆盖源文件 | 否 | 成功后替换原件，失败不破坏原件 |
| 倾斜阈值 | 0.35 | 文字矩阵 b/c 分量超过该值视为倾斜 |
| 颜色阈值 | 0.2 | 颜色分量超过该值视为浅色 |
| 同时处理嵌入的 Form XObject | 是 | 递归处理 XObject 内容流（最多 6 层） |
| 无水印也复制到输出目录 | 否 | 便于统一归档 |

> 阈值通常无需修改：正文为深色横排文字，不会命中任何一条判定规则。

## 日志与临时文件

- 日志：`<应用数据目录>/logs/app.log`（滚动，单文件上限 20 MB，备份 5 份）
- 临时文件：`<应用数据目录>/temp/`
- 清理：启动时与运行中每 30 分钟各清理一次；日志保留 14 天，临时文件保留 24 小时
- 应用数据目录：
  - Windows：`%LOCALAPPDATA%\WatermarkRemover`
  - macOS：`~/Library/Application Support/WatermarkRemover`
  - Linux：`${XDG_DATA_HOME:-~/.local/share}/watermark-remover`

## 开发与测试

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -q
```

测试覆盖判定规则、路径与文件名、设置归一化、批量统计与 CLI（26 项）。详见 [测试计划](docs/test-plan.md)。

## 许可

核心算法源自内部办公脚本，已重构为通用实现；本仓库代码可自由用于日常办公场景。
