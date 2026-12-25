# AI Agent 安装与验收指南

适用版本 v0.1.0-preview.4 · Windows 64 位 · Hcruk

## 安装助手操作流程

只在用户授权的本地电脑上操作。先区分安装、检查、更新和卸载。全程使用中文反馈。无需登录 GitHub，禁止索取访问令牌、上传模型或转发完整配置。

### 01  核对安装包

默认使用 standalone 便携版 ZIP。核对独立提供的 SHA-256，缺少校验值时先获取。链接失效、版本不符或摘要不一致时停止，不以自动生成的源码包或其他镜像替代。

在 ZIP 所在目录执行下列 PowerShell 命令，文件名以实际版本为准。确认结果一致后再解压到新目录。核查 README.md、LICENSE、requirements.txt、manage.py 及相关脚本。

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'flac3d600-mcp-v0.1.0-preview.4-standalone.zip'
~~~

### 02  检查环境

在解压目录用 PowerShell 执行。便携版自带 Python，无需安装系统 Python 或运行 pip。确认有 codex.exe 和已授权的 FLAC3D 6.0。仅轻量版需将下文的 .\runtime\python.exe 换成本机 64 位 python（推荐 3.13 或 3.12），并联网安装依赖。

~~~powershell
.\runtime\python.exe -B -X utf8 doctor.py
~~~

核对控制台程序是否来自可信安装。多版本请用户选择。若 TEMP 或 TMP 不适用，请在当前进程指定用户独享、可写且已存在的 ASCII 临时目录。不要直接修改全局环境变量。

### 03  安装与验收

~~~powershell
.\runtime\python.exe -B -X utf8 manage.py install
~~~

按需追加 --console "控制台程序绝对路径" 和 --workspace "专用模型目录绝对路径"。若退出码非零，暂停后续步骤并排查原因。若同版已注册，请执行 check。不要强制覆盖同名配置。

验收需区分安装器测试、CLI 注册和新会话加载。报告六步弹性结果与故意错误被拒绝的情况、实际工作区和重启要求。重启后调用 get_capabilities，核对 engine_found 与 workspace_ready 均为 true。

## 维护与工具调用

服务名为 flac3d600。安装器在用户 LocalAppData 下的 FLAC3D600-MCP 中按 CODEX_HOME 区分安装。排查前确认用户身份和配置一致，避免打印其他服务信息。

### 管理命令

以下命令按需单独执行。不要顺序执行全部命令。卸载仅在用户明确要求时执行。

| 操作 | 在解压目录中执行 |
| --- | --- |
| 检查注册和示例 | .\runtime\python.exe -B -X utf8 manage.py check |
| 从已核验的新包更新 | .\runtime\python.exe -B -X utf8 manage.py update |
| 卸载受管服务 | .\runtime\python.exe -B -X utf8 manage.py uninstall |

切换包类型也请使用 update。更新继承旧引擎和工作区。新环境验收后才切换。若操作中断，先核实注册及安装记录。保留用户修改、占用文件、失败诊断目录与计算结果，不要清空配置根目录。

### 四个 MCP 工具

| 工具 | 调用要点 |
| --- | --- |
| get_capabilities | 核对引擎、工作区、输入类型和多文件允许后缀。默认隐藏路径。 |
| run_dat | 提供 dat_path，按需指定 case_directory、history_names 和 timeout_seconds。默认 600 秒，可设 1 至 86400 秒。 |
| get_run_status | 用 run_id 查询。queued 或 running 时等待，只有 succeeded 才读取历史。失败或超时后停止。 |
| read_history | 传入 run_id 和 name。从 offset=0 开始，limit 为 1 至 5000，按 next_offset 继续，直到其为空。 |

最多选 64 个不重复的历史名称，每个最多 80 个字符，可用英文字母、数字、空格、点、下划线和短横线。多文件模式拒绝链接、点开头名称及不允许的后缀。按步号对齐数据，保留缺失值。

卸载不会删除科研目录、历史任务或下载包。仅在本机核查日志。不要为诊断私自改写受管配置。原始路径、错误和模型内容可能敏感。软件采用 MIT 许可，感谢 Yusong Han 和 Nagisa Toyoura 的 itasca-mcp 项目提供设计参考。
