# 维护文档

| 项目 | 内容 |
| --- | --- |
| 适用版本 | 1.0.0 |
| 维护对象 | PDF通用文字水印去除工具（`app/` 源码、`packaging/` 打包脚本、`tests/`） |
| 关联文档 | [设计文档](design.md)、[API 文档](api.md)、[构建文档](build.md)、[测试计划](test-plan.md) |

## 1. 代码结构导读

```
app/
├── __init__.py          # 版本号 __version__
├── cli.py               # 命令行入口（--cli）
├── core/
│   ├── watermark.py     # 核心：扫描、判定、删除、写回（无 UI 依赖）
│   ├── batch.py         # 批量执行、输出策略、进度事件
│   ├── paths.py         # 数据目录、输出命名、去重、展开输入
│   ├── settings.py      # settings.json 读写与归一化
│   ├── logging_setup.py # 日志初始化与滚动
│   └── cleanup.py       # 日志/临时文件清理
└── ui/
    ├── main_window.py   # 主窗口、拖拽、状态机
    ├── worker.py        # QThread 工作线程与信号
    ├── widgets.py       # 通用控件（文件表格、日志面板等）
    ├── theme.py         # 配色与样式表
    └── icons.py         # 内嵌图标
main.py                  # 入口：GUI / --cli / --version
bootstrap.py             # 首次运行的运行环境引导
packaging/               # 三平台打包脚本与资源
tests/                   # pytest 用例
```

依赖方向单向：`ui → core`，`core` 不导入任何 UI 模块（便于 CLI 与测试复用）。

## 2. 常见维护任务

### 2.1 调整水印判定规则

判定集中在 `app/core/watermark.py`：

| 位置 | 内容 | 修改影响 |
| --- | --- | --- |
| `DEFAULT_TILT_THRESHOLD = 0.35` | 倾斜阈值默认值 | 界面与 CLI 的默认值 |
| `DEFAULT_COLOR_THRESHOLD = 0.2` | 颜色阈值默认值 | 同上 |
| `GRAY_TOLERANCE = 0.25` | RGB 三分量最大差，用于「浅灰」判定 | 放宽会误删更多彩色文字，谨慎 |
| `MAX_XOBJECT_DEPTH = 6` | Form XObject 递归层数 | 加深可处理更多嵌套，增加耗时 |
| `TEXT_OPERATORS` | 视为文字绘制的算子 | 新增算子需同步状态机 |
| `COLOR_OPERATORS` | 记录填充色的算子 | 新增色彩空间需补转换函数 |

修改后**必须**同步：

1. `tests/test_watermark.py` 的期望值；
2. `docs/design.md` 第 4 章判定规则与 `docs/requirements.md` FR-03/FR-04；
3. 真实样本回归（用户手册 Q1/Q2 的阈值建议）。

### 2.2 支持新的色彩空间

在 `_light_from_operands` / `_rgb_is_light` / `_cmyk_is_light` 旁增加转换函数，
并在状态机里为新算子登记；注意 `sc/scn` 的结果取决于当前色彩空间（`cs` 算子），
现有实现取「最近一次显式颜色算子」的策略，新增空间时需保持同一策略。

### 2.3 修改界面文案 / 默认设置

- 文案与控件在 `app/ui/main_window.py`、`app/ui/widgets.py`，改后核对 `docs/user-manual.md`；
- 默认值在 `app/core/settings.py` 的 `Settings` 字段默认值，改后核对 `docs/api.md` 的 Settings 表；
- 新增设置字段时：加字段 → `normalize` 加校验 → `save/load` 自动覆盖 → 界面控件绑定 → 文档同步。

### 2.4 升级依赖

- `requirements.txt` 中 pikepdf / PySide6 锁定版本；升级前确认仍支持 **Python 3.8**（本机系统 Python）；
- 升级后跑 `pytest -q` 与真实样本回归；PyInstaller 打包后必做冻结产物冒烟（build.md 4.3）；
- PySide6 大版本升级需检查 `QMessageBox`、样式表与信号签名兼容性。

### 2.5 修改输出命名规则

`app/core/paths.py` 的 `build_output_name` / `sanitize_name` / `truncate_utf8`（240 字节上限）/
`unique_path`。修改后更新 `tests/test_paths.py` 与 `docs/api.md`。

## 3. 故障排查流程

1. **确认版本与平台**：`watermark-remover --version`，记录 OS 与 Python 版本；
2. **取日志**：`~/.local/share/watermark-remover/logs/app.log`（Windows 为 `%LOCALAPPDATA%\WatermarkRemover\logs\app.log`），
   日志级别调为 `DEBUG`（界面选项或 `--log-level DEBUG`）后复现；
3. **隔离问题**：用 `--cli --dry-run` 判断是「未识别」还是「写回失败」；
4. **最小复现**：尽量拿到能复现的 PDF；注意不要外传含敏感信息的公文，可用 `pikepdf` 删减页/替换文字构造样本；
5. **常见错误对照**：

| 日志/现象 | 含义 | 处理 |
| --- | --- | --- |
| `文件不存在: …` | 输入路径失效 | 检查路径与权限 |
| `未覆盖模式时输出路径不能与源文件相同` | 目标路径冲突 | 改为不同目录/后缀，或勾选覆盖 |
| `PDF 已加密，需要密码` | 加密 PDF 未提供密码 | 提供密码或先解密 |
| `无法打开 PDF: …` | 文件损坏/格式异常 | 用其他阅读器验证；属单文件失败，不影响整批 |
| `已删除 0 处水印文字` + 状态「无水印」 | 未命中特征 | 调整阈值或确认是否图片水印 |
| 启动崩溃 `No module named 'backports'` | 打包 spec 缺 EXCLUDES | 见 build.md 第 6 章 DEF-001 |

## 4. 已知问题与限制

| 编号 | 问题 | 影响 | 缓解 |
| --- | --- | --- | --- |
| K-01 | 只处理文字水印 | 图片/矢量图形水印无法去除 | 用户手册 FAQ Q4 说明 |
| K-02 | 依赖启发式判定（倾斜+浅色） | 极端样本可能漏删或误删 | 阈值可调，先用 dry-run 预检 |
| K-03 | 移除内容会破坏数字签名 | 已签章文件不可用 | 用户手册 Q8 警告 |
| K-04 | 未做 100 文件级压测 | 性能上限未知 | 测试计划 8.2 列为后续项 |
| K-05 | 未做 Windows/macOS 真机回归 | 平台差异风险 | 发布前流水线冒烟 |
| K-06 | 未签名发布 | Windows SmartScreen / macOS Gatekeeper 提示 | 用户手册安装章节说明绕过方式 |
| K-07 | 极端畸形 PDF 可能失败 | 单文件报错 | 失败隔离，不影响整批 |

## 5. 版本管理与兼容策略

- 版本号语义化：`MAJOR.MINOR.PATCH`，唯一来源 `app/__init__.py`；
- 数据兼容：`settings.json` 读取容错（缺失/损坏回落默认），新增字段需给默认值，**不删除**旧字段；
- 日志/临时目录结构保持稳定，清理策略参数可调；
- 输出文件命名规则属于用户可见契约，变更需在 CHANGELOG 标注并说明迁移方式。

## 6. 安全与隐私

- 全部处理在本地完成，**不联网**；
- 日志只记录文件路径与结果摘要，不记录 PDF 内容；
- 临时文件写在输出目录同盘的 `.part` 文件，成功后原子替换，失败自动清理；
- 输出文件继承源文件权限位，避免在共享目录中产生权限泄漏；
- 需要时删除数据目录即可清空全部本地痕迹（用户手册第 7 章）。

## 7. 变更管理

1. 问题/需求 → 在 CHANGELOG 的「未发布」下记录；
2. 修改代码 + 测试（新增用例编号沿用 TC-* 规则）；
3. 更新文档：受影响的 requirements/design/api/test-plan/user-manual；
4. 按 build.md 第 5 章构建与冒烟；
5. 测试计划补充执行记录，主分支合并前 CI 四 job 全绿。

## 8. 应急处理

| 场景 | 动作 |
| --- | --- |
| 新版出现批量误删 | 立即下架产物；用 1.0.0 产物回退；收集最小样本定位 |
| 新版安装包无法启动 | 保留旧版 deb/安装程序；检查 spec EXCLUDES 与依赖版本 |
| 用户报告文件损坏 | 确认输出是否为原子替换（失败不应破坏源文件）；必要时引导从备份恢复 |