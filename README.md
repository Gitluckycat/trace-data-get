# 带分轨迹数据管线项目 (Agent Trajectory Data Pipeline)

## 项目简介

本项目用于从MGX平台线上数据中批量获取智能体对话轨迹，筛选高质量数据（美学评分4/5分），并进行探索性数据分析(EDA)，为Agent Model训练提供数据支持。

## 核心功能

1. **数据获取模块**
   - 多线程并发下载.MGXEnv.json文件
   - 支持断点续传和失败重试
   - 从Grade表筛选高质量对话

2. **数据处理模块**
   - 提取指定Agent的对话历史
   - 清洗环境反馈信息
   - 生成标准化JSON格式

3. **数据分析模块**
   - Token分布统计
   - 消息数量和轮次分析
   - 数据质量评估
   - 自动生成可视化报告

## 项目结构

```
trace_getter/
├── README.md              # 项目说明文档
├── config.yaml            # 配置文件
├── requirements.txt       # 依赖包列表
├── grade/                 # 存储grade表
│   └── grade_sample.xlsx  # 示例数据
├── raw_data/             # 原始.MGXEnv.json
├── env_data/             # 处理后的对话数据
├── analysis_output/      # 分析结果输出
│   ├── figures/          # 图表
│   └── report.md         # 分析报告
└── scripts/              # 核心脚本
    ├── __init__.py
    ├── get_batch_env.py   # 批量下载脚本
    ├── post_process.py    # 数据处理脚本
    ├── hbase.py          # Grade表获取
    └── eda_analysis.py   # EDA分析脚本
```

## 安装依赖

```bash
pip install -r requirements.txt
```

## 使用说明

### 1. 配置参数

编辑 `config.yaml` 文件，设置必要参数：

```yaml
# 认证信息
auth: "your_auth_token_here"

# 路径配置
paths:
  grade_file: "grade/grade_sample.xlsx"
  raw_data_dir: "raw_data"
  env_data_dir: "env_data"
  analysis_output_dir: "analysis_output"

# 筛选条件
filter:
  version_id: "v1"
  target_grades: [4.0, 5.0]
  target_role: "Alex"

# 下载配置
download:
  max_workers: 20
  max_files: 2000000
  timeout: 30
```

### 2. 获取Grade表数据

```bash
python scripts/hbase.py
```

这将生成包含chat_id和grade评分的Excel文件。

### 3. 批量下载轨迹文件

```bash
python scripts/get_batch_env.py
```

脚本会：
- 从Grade表筛选符合条件的chat_id
- 多线程并发下载.MGXEnv.json文件
- 显示实时进度和统计信息

### 4. 数据处理与清洗

```bash
python scripts/post_process.py
```

处理逻辑：
- 提取指定Agent的对话历史
- 删除末尾assistant消息中的环境反馈
- 关联Grade评分
- 输出标准化JSON格式

### 5. 探索性数据分析

```bash
python scripts/eda_analysis.py
```

生成分析报告，包括：
- Token数量分布统计
- Truncation比例分析
- 消息数量和轮次统计
- 数据质量问题检测
- 可视化图表

## 数据格式

### 输入格式 (.MGXEnv.json)

原始环境快照文件，包含完整的Agent执行轨迹。

### 输出格式 (dialogue.json)

```json
{
  "chat_id": "0a0bf07ac580495a978b23db35489d30",
  "grade": 4.0,
  "num_messages": 12,
  "dialogue": [
    {
      "role": "user",
      "content": "用户消息内容",
      "cause_by": "metagpt.actions.add_requirement.UserRequirement"
    },
    {
      "role": "assistant",
      "content": "助手回复内容",
      "cause_by": "metagpt.actions.di.write_analysis_code.WriteAnalysisCode"
    }
  ]
}
```

## 数据清洗规则

1. **添加System Prompt**: 为每个对话序列添加system角色消息
2. **删除环境反馈**: 
   - 检测最后一条消息是否为assistant，如果是且包含环境反馈，直接删除
   - 删除后检查新的最后一条是否为user，如果是也删除（保持对话完整性）
3. **Token截断处理**: 根据MAX_SEQ_LENGTH进行截断统计

## 关键指标

根据文档分析，典型数据集特征：

- **总样本数**: 34,514
- **平均Token长度**: 15,954
- **中位数Token长度**: 13,277
- **平均消息数**: 12.6条/样本
- **平均对话轮次**: 5.8轮
- **Grade 4/5占比**: 筛选后约36,996条高质量数据

## 注意事项

1. **认证配置**: 确保在config.yaml中配置有效的auth token
2. **网络稳定性**: 批量下载时可能因网络问题导致部分失败，脚本会记录失败的chat_id
3. **存储空间**: 原始数据和处理后数据可能占用较大空间，建议预留足够磁盘空间
4. **并发控制**: MAX_WORKERS设置过高可能导致API限流，建议保持20以内

## 技术栈

- Python 3.8+
- pandas: 数据处理
- requests: HTTP请求
- matplotlib/seaborn: 数据可视化
- pyyaml: 配置管理
- tqdm: 进度显示
- concurrent.futures: 并发处理

## 项目背景

本项目基于以下文档开发：
- 《带分轨迹获取.pdf》: 数据获取流程和脚本
- 《带分轨迹EDA.pdf》: 数据分析和质量评估

数据来源：MGX平台生产环境中的智能体对话轨迹

## 许可证

内部项目，仅供研究使用。

## 联系方式

如有问题，请联系项目维护者。