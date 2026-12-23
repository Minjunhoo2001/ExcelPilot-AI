<div align="center">

# ExcelPilot AI

**本地 AI 电子表格工作区 · v1.0.0**

[English](README.md) · [详细使用指南](docs/USER_GUIDE.zh-CN.md) · [版本记录](CHANGELOG.md) · [测试报告](TEST_REPORT.md)

</div>

ExcelPilot AI 将电子表格编辑、本地科研统计和自然语言 AI Agent整合在一个工作区。它不需要训练模型，支持在个人电脑上完成导入、清洗、计算、统计分析和可追溯的科研报告。

## 核心能力

| 模块 | 功能 |
| --- | --- |
| 电子表格 | Excel/CSV 导入、多 Sheet 编辑、公式填充、XLSX 导出 |
| 统一 AI 对话 | 自动识别任务、规则优先、可选 Ollama 模型规划、确认后写入 |
| 清洗与筛选 | 缺失值、去重、过滤、排序、分组汇总，生成独立结果表 |
| 科研统计 | 描述性统计、组间比较、相关性分析、Table 1 |
| 回归与评价 | 线性、Logistic、Cox 回归、ROC/AUC、Kaplan–Meier |
| 科研报告 | 方法、结果、统计图、HTML/Markdown/证据 JSON，浏览器打印 PDF |
| 本地项目 | 自动保存、历史快照、恢复副本、并发版本冲突保护 |

## Windows 安装

1. 下载正式源代码发布 ZIP，解压到可写目录。
2. 安装 Python 3.11 或 3.12。
3. 双击 `Install.cmd`，等待依赖安装和测试完成。
4. 双击 `Start.cmd`，浏览器自动打开本地工作区。

**预构建 ZIP** 已包含前端产物，不需要 Node.js 和 Microsoft Excel。GitHub 仓库克隆版本或自动生成的源代码压缩包需要 Node.js 22 LTS 或更新版本构建前端。

可选 AI 模型：安装并启动 Ollama，再执行：
```powershell
ollama pull qwen3:4b
```
普通表格编辑及确定性统计分析不需要 GPU、模型训练或 API Key。实际模型运行速度取决于硬件、内存和模型版本。

## 试试这些指令

- 计算 E2:E7 的总收入，写入 E9。
- 在 A1:E7 中选出销量大于 100 的记录。
- 筛选 age 大于 40 岁的样本，按 disease 分组统计。
- 打开科研模拟队列，执行一键科研报告。

每次执行先核对选区、统计方法和结果预览，然后确认。复杂指令可能需要核对变量、事件编码、参考组等参数。

## 数据与安全

默认服务仅在本机回环地址上运行，请勿暴露到公网。统计结果保存在本地项目 SQLite 数据库，原始导入文件不自动覆盖；导出 XLSX 生成新副本。重要文件应及时备份。科研结果需要研究者复核，不可作为临床诊断工具。

目前导入文件上限 20 MB，最多 50 张工作表、20,000 行、512 列；分析数据区最多 200,000 格。Excel 高级对象、复杂格式、图表和部分公式不能保证完整往返。统一对话和报告预览不跨会话持久化。

## EXE 打包

在 Windows 上运行 `Build-EXE.cmd`，按脚本提示尝试构建包含依赖的独立目录。**本次正式发布的是源码与预构建前端运行包，不是已经实机验证的 Windows EXE。** 打包后请保留整个输出目录，在实际 Windows 环境中验证后分发。

所有详细功能、限制、旧版本更新、故障排查可参阅[详细用户指南](docs/USER_GUIDE.zh-CN.md)和[测试报告](TEST_REPORT.md)。

## 作者

Designed by **Minjunhoo** · [GitHub](https://github.com/Minjunhoo2001)

第三方依赖遵循各自许可证，详情见 [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt)。

本项目源码采用 [MIT 许可证](LICENSE) 开源。
