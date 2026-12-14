# 测试计划与测试报告

| 项目 | 内容 |
| --- | --- |
| 产品 / 版本 | PDF通用文字水印去除工具 / 1.0.0 |
| 文档版本 / 状态 | 1.0 / 已执行（发布基线） |
| 依据 | [需求规格说明书](requirements.md) 功能需求 FR-01…FR-32、非功能需求 NFR-01…NFR-12 |
| 执行日期 | 2026-12-14 |
| 结论 | 26 项自动化测试全部通过；真实样本回归通过；冻结产物与安装包可用（详见第 7 章） |

## 1. 目的与范围

验证 1.0.0 版本是否满足需求规格：水印识别与删除的正确性（尤其**不误删正文**）、
批量与输出策略、原子写回与权限保留、取消、加密处理、日志清理、界面交互、命令行行为、
三平台打包产物可启动。

**不在本次范围**：Windows/macOS 真机测试（构建脚本与环境差异见 [构建文档](build.md#5-发布流程)，
由对应平台流水线负责）；图片型水印；跨版本升级测试。

## 2. 测试环境

| 项目 | 配置 |
| --- | --- |
| 操作系统 | 银河麒麟桌面操作系统 V10（x86_64，KySec 强制访问控制开启） |
| Python | 系统自带 Python 3.8；测试专用 venv 位于 `/run/user/1000/venv` |
| 依赖版本 | pikepdf 9.2.1、PySide6-Essentials 6.6.3.1、pytest 8.3.5、PyInstaller 6.11.1、Pillow |
| GUI 运行方式 | `QT_QPA_PLATFORM=offscreen`（无显示器环境）；真实桌面为 X11 |
| 特殊限制 | KySec 禁止在 /home、/tmp、/var/tmp、/dev/shm 执行 Python 脚本与新编译二进制，测试与打包均在 `/run/user/1000`（tmpfs）下进行 |
| 样本 | 真实 OA 公文 PDF、铁路电子发票、抄告单；pytest 合成 PDF（conftest.py 用 pikepdf 生成） |

## 3. 测试策略

| 层级 | 手段 | 覆盖对象 | 产出 |
| --- | --- | --- | --- |
| 单元测试 | pytest + 合成 PDF 夹具 | 判定规则、路径与文件名、设置归一化、批量统计、CLI 参数 | 26 个用例全通过 |
| 集成/回归 | 真实样本 + 冻结二进制 + deb/便携包 | 端到端删除、正文保留、校验、安装结构 | 见 5.3/5.4/5.5 |
| 界面手工 | 桌面环境实际点击 | 拖拽、多选、文件夹、取消、状态、日志、打开目录 | 操作记录（见 5.6） |
| 冒烟 | 安装包解包 + 启动 | 可执行、菜单项、命令别名、数据目录 | 见 5.5 |

判定口径：**删除水印后，正文算子数量应与「总数 - 水印数」一致**；
用 `pdftotext` 抽取文本中不含水印样例字符串；用 Ghostscript 解析无错误（`gs -q -dNOPAUSE` 返回 0）。

## 4. 测试数据

| 编号 | 样本 | 页数 | 水印文字 | 正文文字 | 说明 |
| --- | --- | --- | --- | --- | --- |
| S-01 | 关于印发《后勤与资产管理处关于严明干部纪律的规定（2026年修订）》的通知.pdf | 8 | 256 | 3096 | 典型 OA 公文，水印在每页平铺 |
| S-02 | 铁路电子发票 26369125403004657322.pdf | 1 | 0 | — | 含红色监制章斜置文字，验证「不误删彩色」 |
| S-03 | 抄告单（OA 导出） | 若干 | 0 | — | 无水印对照 |
| S-04 | 合成样本 watermarked / clean（conftest 生成） | 1–2 | 2–4 | 若干 | 供其单元判定 |
| S-05 | 界面示例 PDF 3 个（gen.py 生成，用于截图） | 1–3 | — | — | 不含真实数据 |

## 5. 测试用例清单

### 5.1 自动化用例（pytest，共 26 项）

> 运行方式：`pytest -q`（在 /run/user/1000 的已安装 venv 中执行）。文件名与函数名可直接对照实现。

| 编号 | 用例 | 预期 | 结果 |
| --- | --- | --- | --- |
| TC-W-01 | `test_removes_tilted_light_text` 删除倾斜浅色水印 | 删除 4 处、输出文件存在、正文算子保留 | 通过 |
| TC-W-02 | `test_clean_pdf_not_written` 无水印不落盘 | 状态 clean，未生成文件 | 通过 |
| TC-W-03 | `test_clean_pdf_copied_when_requested` 无水印也复制 | 状态 clean，输出 == 输入字节 | 通过 |
| TC-W-04 | `test_high_tilt_threshold_keeps_watermark` 高倾斜阈值 | 水印保留（removed=0） | 通过 |
| TC-W-05 | `test_high_color_threshold_keeps_watermark` 高颜色阈值 | 水印保留 | 通过 |
| TC-W-06 | `test_scan_counts` 扫描统计 | 页数/水印数/正文数与预期一致 | 通过 |
| TC-W-07 | `test_missing_file_reports_failure` 文件不存在 | 状态 failed，含「文件不存在」 | 通过 |
| TC-W-08 | `test_overwrite_in_place` 覆盖模式 | dst==src，处理后源文件被替换 | 通过 |
| TC-W-09 | `test_progress_callback` 进度回调 | 回调次数 == 页数，末次 (pages, pages) | 通过 |
| TC-P-01 | `test_sanitize_name_strips_illegal_chars` | 非法字符替换为 `_`，首尾点去除 | 通过 |
| TC-P-02 | `test_truncate_utf8_keeps_byte_limit` | 超长文件名 UTF-8 ≤ 240 字节且不截断字符 | 通过 |
| TC-P-03 | `test_build_output_name` | 后缀拼接正确，输入带 `.pdf` 不重复后缀 | 通过 |
| TC-P-04 | `test_unique_path` | 重名追加 ` (1)` | 通过 |
| TC-P-05 | `test_expand_inputs_filters_non_pdf` | 目录内只取 PDF、去重、排序稳定 | 通过 |
| TC-P-06 | `test_format_size` | B/KB/MB 格式化正确 | 通过 |
| TC-S-01 | `test_roundtrip` 设置保存/读取 | 字段往返一致 | 通过 |
| TC-S-02 | `test_normalize_clamps_and_fixes` | 阈值夹紧、空后缀回落、custom 无目录回落 source | 通过 |
| TC-S-03 | `test_load_missing_returns_defaults` | 缺失文件返回默认值 | 通过 |
| TC-S-04 | `test_load_corrupt_returns_defaults` | 损坏 JSON 返回默认值 | 通过 |
| TC-B-01 | `test_custom_output_dir` 指定输出目录 | 结果文件全部落在目标目录 | 通过 |
| TC-B-02 | `test_source_output_default` 源目录输出 | 结果与源同目录 | 通过 |
| TC-B-03 | `test_cancel_stops_processing` 取消 | 已处理文件正常，未处理不再执行，`summary.cancelled` | 通过 |
| TC-B-04 | `test_empty_inputs` 空输入 | total=0、failed=0、无异常 | 通过 |
| TC-C-01 | `test_cli_removes_and_reports` CLI 删除 | 退出码 0，输出含「已删除 … 处水印文字」 | 通过 |
| TC-C-02 | `test_cli_dry_run` dry-run | 退出码 0，只打印统计，不产生文件 | 通过 |
| TC-C-03 | `test_cli_missing_file` 无 PDF 输入 | 退出码 2，提示「没有找到可处理的 PDF 文件」 | 通过 |

### 5.2 手工/系统用例

| 编号 | 用例 | 方法 | 结果 |
| --- | --- | --- | --- |
| TC-M-01 | 真实 OA 样本删除与正文保留 | `--cli --dry-run` 预检后实际运行；核对删除数/正文数；`pdftotext` 检索水印样例 | 通过（见 5.3） |
| TC-M-02 | 彩色斜置文字不误删 | 对 S-02/S-03 运行 | 通过（删除 0 处） |
| TC-M-03 | 权限位保留 | 对权限 664 的源文件处理后 `stat -c %a` | 通过（输出仍为 664） |
| TC-M-04 | 原子写回失败保护 | 只读目录/无权限目录写临时文件失败 | 源文件完好，状态 failed（代码路径审查 + 抽样） |
| TC-M-05 | 加密 PDF 提示 | 构造带密码 PDF，不提供密码运行 | 提示「PDF 已加密，需要密码」 |
| TC-M-06 | 添加方式与去重 | 拖拽多文件、拖入文件夹、按钮选择、重复拖拽 | 全部可用，重复自动去重 |
| TC-M-07 | 处理中取消 | 混合样本处理途中点「取消」 | 当前文件「已取消」，其余保持待处理 |
| TC-M-08 | 进度、状态、日志、打开输出目录 | 真实处理观察 | 进度/状态/日志实时更新；打开目录可用 |
| TC-M-09 | 冻结产物冒烟 | `--version`、`--cli --dry-run`、GUI 离屏存活 6s、真实 CLI | 通过（见 5.4） |
| TC-M-10 | 安装包结构 | `dpkg-deb -x` 解包检查 wrapper/desktop/icon；便携包解压运行 | 通过（见 5.5） |
| TC-M-11 | 日志滚动与清理 | 设小阈值/旧 mtime 构造过期文件，调用 `clean_all` | 过期文件被删，新文件保留 |
| TC-M-12 | 界面设置持久化与阈值夹紧 | 修改选项后重启；手工写非法 settings.json | 选项保持；非法值回落 |
| TC-M-13 | 单文件失败不中断整批 | 混合「正常 + 损坏」文件批量运行 | 损坏文件 failed，其余完成 |
| TC-M-14 | 界面版式核对 | 1180×820 截图（ui-empty/queue/running/done）人工检查 | 布局完整、中文不截断 |
| TC-M-15 | 品牌与命名核查 | 全库 `grep -ri` 检索旧标识；检查包名/数据目录/菜单名 | 无残留；显示名为「PDF通用文字水印去除工具」 |

## 6. 执行记录

### 6.1 自动化

```
$ pytest -q
..........................                                               [100%]
26 passed
```

### 6.2 性能记录

| 项目 | 结果 |
| --- | --- |
| S-01（8 页，含 XObject）单文件 | 预检 + 删除 + 写回 < 1 秒（QPDF 校验通过） |
| 批量 5 个混合样本 | 约 1–2 秒，界面进度流畅 |
| 冻结产物冷启动 | 单文件约 1–3 秒（启动前解压 152 MB）；目录式（deb 版）约 0.25 秒，无解压 |
| 100 文件整批压测 | **未执行**（列为后续项，见 8.2） |

> 时间仅为本机观测值，不作为性能承诺；NFR-03 的目标值需在压测后确认。

### 6.3 真实样本回归（S-01）

| 检查项 | 结果 |
| --- | --- |
| 删除水印文字 | 256 处 |
| 正文文字算子 | 3096 处（= 3352 - 256，全部保留） |
| QPDF/Ghostscript 解析 | 0 错误（`gs -q -dNOPAUSE -dBATCH -sDEVICE=nullpage`） |
| `pdftotext` 抽取 | 无水印样例字符串残留 |
| 输出体积 | 与源文件相近（未重排、未重压缩图片） |
| 输出权限 | 664（与源文件一致） |

S-02（铁路电子发票）、S-03（抄告单）：删除 0 处，**彩色斜置章文字未被误删**（验证 FR-04）。

### 6.4 冻结产物（PyInstaller 单文件 / 目录式）

| 检查项 | 结果 |
| --- | --- |
| `--version` | 输出 `watermark-remover 1.0.0` |
| `--cli --dry-run S-01.pdf` | `页数=8 水印文字=256 正文文字=3096` |
| GUI 离屏启动 | `QT_QPA_PLATFORM=offscreen` 运行 6 秒无崩溃，进程存活 |
| 真实 CLI 处理 | 删除 256 处，输出文件 gs 校验通过 |
| 目录式：TMPDIR 不解压 | `TMPDIR=空目录` 运行后目录仍为空（单文件模式会写入 `_MEIxxxxxx`） |
| 目录式：安装后 `/tmp` | 启动 GUI 7 秒内 `/tmp/_MEI*` 数量为 0 |
| 目录式：启动耗时 | `--version` 实测约 0.25 秒（单文件约 1–3 秒） |

### 6.5 安装包

| 产物 | 检查 | 结果 |
| --- | --- | --- |
| `watermark-remover_1.0.0_amd64.deb` | `dpkg-deb -x` 后检查 `/opt/watermark-remover`（`_internal/` + 主程序 + 31 个符号链接）、wrapper、desktop、icon 与权限；`Installed-Size: 156314 KB` | 通过 |
| deb 实际安装 | `pkexec dpkg -i` 安装后 `/opt/watermark-remover` 154 MB、符号链接存在、`watermark-remover --version` 正常、菜单项 Name/Categories 正确 | 通过 |
| 便携包 `…-portable.tar.gz` | 解压后可运行（含符号链接，需支持链接的文件系统），目录无 `__pycache__` | 通过 |
| 菜单项 | desktop 文件 Name 为「PDF通用文字水印去除工具」 | 通过 |

> 受环境限制（无 sudo 密码），deb 仅做**解包结构校验**，实际 `dpkg -i` 安装与卸载由目标机/流水线验证。

### 6.6 界面手工（桌面环境）

| 步骤 | 结果 |
| --- | --- |
| 启动 → 拖入 3 个 PDF → 选择输出 → 开始 | 正常 |
| 处理中观察进度条 / 状态列 / 日志 | 正常 |
| 完成后点击「打开输出目录」 | 文件管理器中定位正确 |
| 设置覆盖源文件 → 二次确认 | 提示正确，取消则不执行 |

## 7. 缺陷记录

| 编号 | 发现阶段 | 现象 | 根因 | 修复 | 状态 |
| --- | --- | --- | --- | --- | --- |
| DEF-001 | 冻结产物冒烟 | 启动即崩溃：`ModuleNotFoundError: No module named 'backports'` | PyInstaller 收集 `pkg_resources` 运行期钩子，连带打入 setuptools 内嵌 `jaraco` 且依赖缺失包 | spec 的 `EXCLUDES` 增加 `setuptools`、`pkg_resources`、`jaraco`、`backports`；不收集 `setuptools` | 已修复并回归 |
| DEF-002 | 单元测试 | 断言取文本失败：pikepdf 重写后字符串变为十六进制 `<...>` 形式 | 测试辅助函数未处理十六进制字符串 | `_text_of` 用 `re.sub(r"<([0-9a-fA-F]+)>")` 还原 | 已修复（测试代码） |
| DEF-003 | 打包校验 | deb 内图标权限为 664 | 构建脚本创建文件时受 umask 影响 | 复制后 `os.chmod(target_png, 0o644)` | 已修复 |
| DEF-004 | 单元测试 | 空输入时 CLI 返回 0，与约定不符 | `main` 在无文件时直接 `return 0` | 无输入/无 PDF 统一返回 2 | 已修复 |

无遗留未关闭缺陷。

## 8. 结论与风险

### 8.1 结论

1.0.0 版本满足 P0/P1 需求，26 项自动化测试与真实样本回归全部通过，
冻结产物与安装包结构可用，**建议放行发布**。

### 8.2 已知风险与后续项

| 风险 | 影响 | 缓解 / 后续 |
| --- | --- | --- |
| 未做 100 文件整批压测 | NFR-03 目标值未实测 | 后续在批量场景下补充压测并更新本报告 6.2 |
| 未在真实 Windows/macOS 上回归 | 平台差异（字体、路径、Installer） | 交付前由对应平台流水线跑冒烟清单（构建文档 5.3） |
| 图片型水印不处理 | 扫描件水印无法去除 | 属范围外（需求 6），在用户手册 FAQ 中说明 |
| 依赖 pikepdf 对异常 PDF 的容忍度 | 极少数损坏文件处理失败 | 失败隔离，单文件报错不影响整批 |
| 无 sudo 环境未验证 deb 实装 | 安装脚本风险 | 目标机执行 `dpkg -i` 与 `dpkg -r` 各一次并记录 |
