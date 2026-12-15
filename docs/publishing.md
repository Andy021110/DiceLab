# 分发与检查

## 可以发给谁

- **只想玩**　给对方 `DiceLab.html` 即可。双击后可离线使用。推荐从「AI 教我玩一局」开始。
- **想让自己的助手参赛**　给对方完整仓库或完整包，指到 [PROMPTS.md](../PROMPTS.md)。支持本机 MCP 的助手可以按[接入说明](../research/DiceLab-Research/MCP接入.md)读规则和额度。
- **想在网页展示**　使用独立静态包，根目录只含 `index.html`、`DiceLab.html`、`MCP.html` 和 `.nojekyll`。部署后在站点地址末尾加 `#connect` 直达四条赛道，加 `#rounds` 直达历史循环赛，加 `#coaches` 直达新大师和最优跟练。加 `#benchmark` 可直达大师体检和 18 位专项陪练，保留组只显示汇总。四条赛道可以分别使用 `#connect/live-fixed`、`#connect/live-adaptive`、`#connect/research-fixed`、`#connect/research-adaptive`。上线网址由仓库所有者决定。

## 仓库和网页分开

公开完整包包含课程、示例、历史模型、经过复核的比赛记录和测试。只保留研究项目自带的 `switch-study`。项目根目录有 `.gitignore` 与 `.gitattributes`，避免混入本机试投、私有项目、联赛目录、凭据与缓存，避免改变受校验文件的换行。提交前仍应检查实际文件列表，特别是自己新增的笔记、录屏和研究报告。报告可能带有投稿源码。

网页包只读内置数据，不含本机服务器、原始研究数据库或接入环境。它不能自行调用访客电脑上的工具。不要公开执行不受信任的参赛程序。是否允许别人复用代码、模型与素材由仓库所有者决定。本项目没有自动选择发布许可证。

## 开发者手册

离线手册从 `research/DiceLab-Research` 里的两份 Markdown、模板和 `api/` 下已审阅的三个 JSON 构建。运行手册无需网络。维护者重建需要另行准备 Mistune 3.2.1，执行 `python3 -B research/DiceLab-Research/build_manual.py`。手册和示例只包含公开模板与隔离项目的示例程序，不要用个人研究报告替换内置样本。

## 本地验证

在项目根目录检查完整包校验和。修改文件后需要重新核对改动并更新清单。

```sh
shasum -a 256 -c SHA256SUMS
python3 -B scripts/build_release.py
```

打包程序按清单逐个校验文件，输出到被忽略的 `dist/`。完整包解压后以 `DiceLab/` 为仓库根目录。静态网页包直接解压到独立网站目录，别把整个研究工作区作为站点。

重新生成指令、矩阵数据和单文件应用时，先按[复现指南](../GUIDE.md)准备训练依赖，保留原来的结果目录。

```sh
python3 -B research/DiceLab-Research/tracks.py
python3 -B scripts/sync_rounds.py
python3 -B -m dicelab.export
```

只改界面时，用 `python3 scripts/bundle_web.py` 从已生成的资源重打单文件包。更新应变和跟练的计算与发布步骤见[新版说明](../research/Coach-Peak/README.md)。

浏览器测试使用 Python Playwright 和本机 Chrome。复制测试拦截系统剪贴板，不读取真实剪贴板。

```sh
python3 -B scripts/tracks_ui_check.py
python3 -B scripts/round_robin_ui_check.py
python3 -B scripts/difficulty_check.py
python3 -B scripts/peak_ui_check.py
```

[四条赛道试跑](../research/DiceLab-Research/MCP接入.md)用临时项目验证 600 局。研究赛定稿和分组另见[主持说明](../research/League/赛道分组.md)。
