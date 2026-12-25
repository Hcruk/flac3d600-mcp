![FLAC3D 6.0 MCP](docs/overview.svg)

# 用 Codex 运行 FLAC3D 6.0

在 Codex 里用中文提交本机算例、查询计算进度、读取应力和应变历史。模型由你电脑上的 FLAC3D 控制台计算。

**[下载 Windows x64 便携版 · 26.1 MiB](https://github.com/Hcruk/flac3d600-mcp/releases/download/v0.1.0-preview.4/flac3d600-mcp-v0.1.0-preview.4-standalone.zip)**　｜　[中文手册 PDF](https://github.com/Hcruk/flac3d600-mcp/releases/download/v0.1.0-preview.4/FLAC3D600-MCP-v0.1.0-preview.4.pdf)　｜　[文件校验值](https://github.com/Hcruk/flac3d600-mcp/releases/download/v0.1.0-preview.4/SHA256SUMS.txt)

`v0.1.0-preview.4 预览版`　`已测 FLAC3D 6.00.69`　`MIT`

> 第一次使用请选择 **standalone 便携版**。无需 GitHub 账号、Git 或预装 Python。你需要能正常运行的 FLAC3D 6.0 和可用的 Codex CLI（codex.exe）。GitHub 的 **Code → Download ZIP** 只含源码，不含便携运行库。

## 把这段话复制给 Codex

在准备安装的 Windows 电脑上，打开能下载文件和运行本机命令的 Codex，复制下方整段。若提示找不到附件，请先查看[版本发布页](https://github.com/Hcruk/flac3d600-mcp/releases)，不要改用来源不明的安装包。

```text
请在本机为 Codex 安装 FLAC3D 6.0 MCP 便携版。
下载 https://github.com/Hcruk/flac3d600-mcp/releases/download/v0.1.0-preview.4/flac3d600-mcp-v0.1.0-preview.4-standalone.zip
核对 SHA-256 为 9dc9db9454f3cce55134f266684287cb1035495a89f8c2aa9d5f1f43c3410962
若下载或校验失败请停止。校验通过后，完整解压到新的短路径目录。
请先读 INSTALL.md 并检查脚本，用包内 runtime/python.exe 检测环境并安装。
不要安装系统 Python，不要覆盖已有同名服务，不要上传模型或配置。
请用中文报告弹性算例结果、注册状态、工作区位置和重启后的检查方法。
```

也可以自行核对校验值，右键 ZIP 选择“全部提取”，双击 **启动安装助手.cmd**，按 **1** 安装。看到注册成功后记下模型工作区位置，重启 Codex。

## 用一个算例确认安装

**第一步**　在新会话中发送下面的指令。两项结果均为 `true` 后再运行模型。

> 请调用 flac3d600 的 get_capabilities，确认 engine_found 和 workspace_ready，并告诉我引擎版本。

**第二步**　把解压目录和工作区位置告诉 Codex。默认工作区是用户主目录下的 `FLAC3D600-Cases`。

> 请把解压包里的 checks/elastic.f3dat 复制到工作区，不要覆盖文件。用 flac3d600 运行副本，提交时选择 axial_stress 和 axial_strain。等待计算成功，按步号列出两条历史，并核对末步值。

| [单元压缩示例](checks/elastic.f3dat) | 应得到的结果 |
| --- | --- |
| 采样记录 | 两条曲线各 6 点，步号一一对应 |
| 第 6 步轴向应力 | −20,000 Pa，即 −20 kPa |
| 第 6 步轴向应变 | −0.00006，即 −0.006% |

负号表示本例中的压缩。安装自检还会运行一个[故意写错的算例](checks/invalid.f3dat)，看到 `Invalid case rejected` 表示错误处理正常。

## 工作流程

```text
Codex  →  本地 MCP 服务  →  临时算例副本  →  FLAC3D 控制台
  ↑                                            │
  └────────── 任务状态、步号和 History 数值 ───────┘
```

| 想做什么 | MCP 工具 | 使用要点 |
| --- | --- | --- |
| 检查环境 | `get_capabilities` | 确认引擎、工作区、支持的文件类型 |
| 提交算例 | `run_dat` | 指定 .dat 或 .f3dat 和需要的 History 名称，记下 run_id |
| 查询进度 | `get_run_status` | 用同一会话的 run_id 查询，成功后再读取数据 |
| 读取历史 | `read_history` | 按 next_offset 分页取完数据，按步号配对 |

原生 Plot 绘图仍在独立试验中。当前四个工具不包含直接打开 SAV 出图的功能。

## 选版本、更新与排错

| 版本 | 适合谁 | 依赖 |
| --- | --- | --- |
| [便携版](https://github.com/Hcruk/flac3d600-mcp/releases/download/v0.1.0-preview.4/flac3d600-mcp-v0.1.0-preview.4-standalone.zip) | 首次安装、电脑上没有 Python | 内含 Python 3.13.17 和 30 个依赖包，安装时无需访问 PyPI |
| [轻量版](https://github.com/Hcruk/flac3d600-mcp/releases/download/v0.1.0-preview.4/flac3d600-mcp-v0.1.0-preview.4-lite.zip) | 已有外部 64 位 Python 3.12 或 3.13 | 首次安装从 PyPI 下载依赖 |

在解压目录打开安装助手，按 **2** 检查。更新时先保存计算结果，从核验过的**新包**按 **3** 更新。按 **4** 卸载受管服务，模型目录会保留。遇到同名服务冲突，请先确认旧配置的来源。

- [新手手册与常见问题](USER_GUIDE.md) · [安装及维护命令](INSTALL.md) · [AI 助手操作规范](AGENTS.md)
- [查看版本记录](https://github.com/Hcruk/flac3d600-mcp/releases) · [反馈问题](https://github.com/Hcruk/flac3d600-mcp/issues)。请注明版本、失败步骤和脱敏后的错误摘要。

## 使用前请注意

只运行可信算例。模型命令可读写外部文件或执行脚本，临时副本不能隔离这些操作。计算在本机完成，返回给 AI 客户端的内容包括请求的历史数值。请先确认数据适合交给所用客户端处理。

<details>
<summary>工作区、诊断和开发者复核</summary>

## 本地复核

以下命令仅供源码开发者复核。使用 Python 3.12 或更高版本，在独立环境安装 requirements.txt。启动 src/server.py 前，在 MCP 客户端的服务环境中显式设置以下变量。

| 环境变量 | 取值 |
| --- | --- |
| FLAC3D600_CONSOLE | 可信安装目录下 flac3d600_console.exe 的本机绝对路径 |
| FLAC3D600_WORKSPACE | 存放可信模型的专用本地目录绝对路径，不能为盘符根目录 |
| FLAC3D600_DIAGNOSTICS | 默认关闭。设为 1 并重启服务后，客户端可以看到绝对路径、错误详情和原始日志尾部 |

在仓库根目录运行以下命令。第二项需要预先设置 FLAC3D600_CONSOLE，测试会为子进程单独指定 checks 工作区并关闭详细诊断。

```powershell
python checks/test_boundaries.py
python checks/verify.py
```

## 使用边界

- 为兼容 6.0 内置解释器，请使用当前用户独享的 ASCII 临时目录。中文入口文件在临时目录中使用英文别名，原件不变。多文件算例请保持子目录及内部引用使用 ASCII。

- 只运行经过核查的算例及依赖。模型可通过引擎调用脚本、加载插件或访问外部文件，执行权限来自本机账户。输入检查和临时副本不提供进程沙箱。请勿将本服务开放给不可信客户端。
- 默认仅复制指定的 .dat 或 .f3dat。多文件模式使用专门的工作区子目录，会遍历该子目录。仅接收 .dat、.f3dat、.sav、.f3sav、.fis、.txt、.csv、.grd 和 .f3grid。目录内含其他文件、点开头的名称或链接会导致失败。避免混放私人数据，运行期间不要修改目录。
- 需要随算例复制 Python 脚本或 DLL 的任务暂不支持。引擎仅继承选定的 Windows 运行环境变量。依赖其他环境变量的安装需要另行验证。
- 状态与历史查询限当前会话。输出保留在本机临时目录下以 run_id 命名的子目录。诊断默认隐藏路径和日志，所请求的历史数据仍会返回客户端。日志和算例输出可能含私人信息，分享前请检查并脱敏。日志文本只作诊断数据使用。
- [MCP 本地服务安全建议](https://modelcontextprotocol.io/specification/latest/basic/security_best_practices)

</details>

## 便携运行库

便携版附带 [CPython 3.13.17 Windows x64 嵌入包](https://www.python.org/downloads/release/python-31317/)，修改了 python313._pth 以限制模块搜索路径。运行库不含 pip，使用随包依赖及本地 pywin32 DLL。runtime/LICENSE.txt 为 Python 许可，runtime/NOTICES.txt 记录各依赖的来源、许可文件位置及打包调整，runtime/sources.json 列出原始归档 SHA-256。第三方组件保留各自许可，不适用本项目 MIT 授权。

## 授权与致谢

这是非官方第三方项目，与 Itasca 无隶属关系。安装包不含 FLAC3D 程序或商业授权，请自行取得使用许可。

本项目以 [MIT 许可证](LICENSE) 发布，署名 Hcruk。感谢 Yusong Han 和 Nagisa Toyoura 的 [itasca-mcp](https://github.com/yusong652/itasca-mcp) 为本项目提供设计参考。保留[原项目许可声明](THIRD_PARTY_NOTICES.txt)。第三方依赖及 FLAC3D 软件分别适用其自身许可。

