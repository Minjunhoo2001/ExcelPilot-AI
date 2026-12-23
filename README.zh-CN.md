<div align="center">
  <img src="docs/assets/excelpilot-hero.webp" alt="ExcelPilot AI — 本地 AI 电子表格和科研统计工作区" width="100%">

# ExcelPilot AI

**让电子表格、自然语言 AI 与科研统计，在同一个本地工作区协同工作。**

[![Release](https://img.shields.io/github/v/release/Minjunhoo2001/ExcelPilot-AI?style=flat-square&color=176B56&label=release)](https://github.com/Minjunhoo2001/ExcelPilot-AI/releases/latest)
[![License](https://img.shields.io/badge/license-MIT-176B56?style=flat-square)](LICENSE)
[![Windows](https://img.shields.io/badge/platform-Windows-0078D4?style=flat-square)](https://github.com/Minjunhoo2001/ExcelPilot-AI/releases/latest)
[![Tests](https://img.shields.io/badge/backend%20tests-136%20passed-176B56?style=flat-square)](TEST_REPORT.md)
[![Local AI](https://img.shields.io/badge/AI-local%20%2F%20Ollama-176B56?style=flat-square)](#本地-ai-可选)

[![下载正式版](https://img.shields.io/badge/Download%20v1.0.0-Windows%20ZIP-176B56?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Minjunhoo2001/ExcelPilot-AI/releases/download/v1.0.0/ExcelPilot-AI-v1.0.0.zip)

[English](README.md) · [快速安装](#快速安装) · [功能介绍](#核心能力) · [使用指南](docs/USER_GUIDE.zh-CN.md) · [版本发布](https://github.com/Minjunhoo2001/ExcelPilot-AI/releases)

</div>

---

## 从电子表格到完整科研工作流

ExcelPilot AI 将多 Sheet 电子表格、本地统计计算和自然语言 AI Agent 整合在一个工作区。导入数据，用自然语言描述任务，预览拟执行的操作，确认后将结果保存到表格中。

**AI 负责理解与规划，Python 负责确定性计算，用户掌握最终确认权。** 常见操作无需调用大模型、使用云 API 或训练模型。

<div align="center">
  <img src="docs/assets/research-results.png" alt="内置模拟队列的真实分析结果：ROC、Kaplan–Meier 和 Logistic 回归森林图" width="100%">
  <br>
  <sub>由程序实际分析内置 240 条模拟记录得到的数据绘制，仅用于功能展示，不是临床发现或软件界面截图。</sub>
</div>

## 核心能力

<table>
<tr>
<td width="50%" valign="top">

### 📊 电子表格工作区
- Excel / CSV 导入与单元格编辑
- 多 Sheet、公式填充、XLSX 导出
- 本地项目自动保存与历史快照
- 不覆盖原始文件，支持恢复副本

</td>
<td width="50%" valign="top">

### ✨ AI 助手
- 自然语言生成、填充、解释公式
- 连续指令与上下文衔接
- 规则优先，可选 Ollama 本地推理
- 多步骤 Agent 规划与预览确认

</td>
</tr>
<tr>
<td valign="top">

### 🧹 数据清洗
- 检测与处理缺失值、重复值
- 排序、标准化与类型转换
- 筛选样本到**独立结果 Sheet**
- 分组汇总与多步骤处理

</td>
<td valign="top">

### 🔬 科研统计
- 描述统计、Table 1、假设检验
- Pearson / Spearman 相关分析
- Linear、Logistic、Cox 回归
- ROC / AUC、DeLong CI、KM 与 Log-rank

</td>
</tr>
</table>

### 可追溯的科研报告

自动整理已确认的工作流、统计方法、结果、图表和证据；输出 HTML、Markdown、JSON，完整统计表可随 XLSX 导出。AI 仅组织已有证据，不编造统计数值。

## 对 AI 说出你的任务

| 指令示例 | 执行结果 |
|---|---|
| `计算 E2:E7 的总收入，写入 E9` | 预览并填充 SUM 公式 |
| `筛选销量大于 100 的记录` | 生成独立筛选结果表 |
| `筛选 age 大于 40 岁的样本，按 disease 分组统计` | 预览多步骤数据任务 |
| `生成科研报告` | 从已确认科研结果构建报告 |

内置销售示例和模拟科研队列。复杂分析或跨语言指令需要检查模型与参数；当前界面和规则指令以中文为主。

## 快速安装

**Windows · Python 3.11 / 3.12 · 无需训练模型**

1. [下载正式版 ZIP](https://github.com/Minjunhoo2001/ExcelPilot-AI/releases/download/v1.0.0/ExcelPilot-AI-v1.0.0.zip)，解压到可写目录，例如 `D:\LLM\ExcelPilot-AI`。
2. 安装 Python 3.11 或 3.12。
3. 双击 **Install.cmd**，等待依赖安装及测试完成。
4. 双击 **Start.cmd**，浏览器自动打开本地工作区（8765–8795）。

预构建 ZIP 无需 Node.js 或 Microsoft Excel；首次 Python 依赖安装需要网络。

<details>
<summary><b>从源码安装 / Windows EXE 构建</b></summary>

GitHub 源码克隆或自动生成的 Source code ZIP 不含前端构建文件，须先安装 Node.js 22 LTS 或更新版本。

```powershell
git clone https://github.com/Minjunhoo2001/ExcelPilot-AI.git
cd ExcelPilot-AI
.\Install.cmd
.\Start.cmd
```

也可以直接执行 Install.ps1 和 Start.ps1。Windows 独立目录构建脚本为 Build-EXE.cmd；本次发布并非已经实机验证的独立 EXE，生成后需完整保留输出目录并在目标机验证。

</details>

### 本地 AI（可选）

安装并启动 Ollama：

```powershell
ollama pull qwen3:4b
```

常规操作和统计引擎无需 Ollama、GPU 或 API Key 即可使用。

## 系统架构

```mermaid
flowchart TD
    A["用户指令 + 工作簿"] --> B["React · TypeScript · Univer"]
    B --> C["FastAPI · 本地回环服务"]
    C --> D["规则优先 · AI Agent"]
    D -. 可选 .-> E["Ollama · 本地模型"]
    D --> F["Python 确定性统计工具"]
    F --> G["结果预览 · 确认 · 独立 Sheet"]
    G --> B
    F --> H["科研报告及图表"]
    C --> I[("SQLite 本地快照")]
    classDef core fill:#176b56,stroke:#176b56,color:#fff
    classDef tool fill:#e5f2ec,stroke:#7baf9d,color:#143d35
    class D,F core
    class E,G,H,I tool
```

<div align="center">

![React](https://img.shields.io/badge/React-182C32?style=flat-square&logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white)
![Univer](https://img.shields.io/badge/Univer-spreadsheet-176B56?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![SciPy](https://img.shields.io/badge/SciPy-4051B5?style=flat-square&logo=scipy&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)

</div>

## 项目状态

| 检查 | v1.0.0 |
|---|---|
| 后端单元测试和 API 测试 | 136 项通过 |
| TypeScript 与 Vite 生产构建 | 通过 |
| Linux 启动健康检查 | 通过 |
| 浏览器端到端 | RC2 通过；正式版复测因 Chromium 缺失未执行 |
| Windows 独立 EXE / Ollama 实际推理 | 待独立实机验证 |

<details>
<summary><b>数据处理、安全与限制</b></summary>

- 默认本机回环服务，不应暴露到公网；默认 Ollama 请求为本地请求。
- 工作簿原始文件不自动覆盖；本地项目保存在 SQLite 中，导出生成新副本。重要文件及时备份。
- 导入上限 20 MB、50 张 Sheet、20,000 行、512 列；分析数据区最多 200,000 格。高级 Excel 格式、图表、宏及复杂公式可能无法完整往返。
- 统计结果需结合研究设计与方法假设复核，不可作为临床诊断工具。复杂任务可能需拆分，统一对话历史与报告预览不跨会话持久化。
- Windows、RTX 4050 和真实 Ollama 性能仍需实机验证。

</details>

## 项目文档

- [详细用户指南](docs/USER_GUIDE.zh-CN.md)
- [版本记录](CHANGELOG.md) · [发布说明](RELEASE_NOTES.md) · [测试报告](TEST_REPORT.md)
- [提交问题或功能建议](https://github.com/Minjunhoo2001/ExcelPilot-AI/issues)

---

<div align="center">

**Designed by [Minjunhoo](https://github.com/Minjunhoo2001)**

为研究者、数据分析师，以及每一位与数据打交道的人而构建。

[MIT 开源许可证](LICENSE) · [第三方依赖许可证](THIRD_PARTY_NOTICES.txt)

</div>
