# 快速开始指南

## 一、环境准备

### 1. 安装依赖

```bash
cd trace_getter
pip install -r requirements.txt
```

### 2. 配置参数

编辑 `config.yaml` 文件，主要配置项：

```yaml
# 必须配置: 替换为你的实际auth token
auth: "your_auth_token_here"

# 可选配置: 根据需要调整
download:
  max_workers: 20        # 并发线程数
  max_files: 2000000     # 最大下载文件数
  
filter:
  target_grades: [4.0, 5.0]  # 筛选的Grade分数
  target_role: "Alex"         # 目标Agent角色
```

## 二、执行方式

### 方式1: 一键执行完整管线 (推荐)

```bash
python run_pipeline.py --full
```

这将依次执行:
1. 生成Grade表 (示例数据)
2. 批量下载轨迹文件
3. 数据处理与清洗
4. EDA分析与报告生成

### 方式2: 分步执行

#### Step 1: 生成Grade表

```bash
# 使用示例数据
python scripts/hbase.py

# 或使用管线脚本
python run_pipeline.py --step grade
```

输出: `grade/grade_sample.xlsx`

#### Step 2: 批量下载轨迹文件

```bash
python scripts/get_batch_env.py

# 或
python run_pipeline.py --step download
```

输出: `raw_data/{chat_id}_env_v1.json`

特性:
- ✅ 多线程并发下载 (默认20线程)
- ✅ 自动跳过已存在文件
- ✅ 失败重试机制
- ✅ 实时进度显示
- ✅ 失败chat_id记录

#### Step 3: 数据处理与清洗

```bash
python scripts/post_process.py

# 或
python run_pipeline.py --step process
```

输出: `env_data/{chat_id}_dialogue.json`

处理内容:
- ✅ 提取指定Agent对话历史
- ✅ 清洗环境反馈信息
- ✅ 关联Grade评分
- ✅ 标准化JSON格式

#### Step 4: EDA分析

```bash
python scripts/eda_analysis.py

# 或
python run_pipeline.py --step eda
```

输出:
- `analysis_output/report.md` - 分析报告
- `analysis_output/figures/` - 可视化图表
  - token_distribution.png
  - truncation_comparison.png
  - message_statistics.png
  - turn_statistics.png

## 三、输出数据格式

### 处理后的对话数据 (dialogue.json)

```json
{
  "chat_id": "abc123...",
  "grade": 4.0,
  "num_messages": 12,
  "dialogue": [
    {
      "role": "user",
      "content": "用户消息",
      "cause_by": "metagpt.actions.add_requirement.UserRequirement"
    },
    {
      "role": "assistant",
      "content": "助手回复",
      "cause_by": "metagpt.actions.di.write_code.WriteCode"
    }
  ]
}
```

## 四、常见问题

### Q1: 下载失败怎么办?

**A**: 检查以下几点:
1. 确认 `config.yaml` 中的 `auth` token 是否正确
2. 检查网络连接
3. 查看 `raw_data/failed_chat_ids.txt` 了解失败的chat_id
4. 可以重新运行下载脚本，会自动跳过已下载的文件

### Q2: 如何调整并发数?

**A**: 修改 `config.yaml` 中的 `download.max_workers`
- 网络好: 可以设置20-30
- 网络一般: 建议10-15
- 避免过高导致API限流

### Q3: 如何筛选不同的Grade?

**A**: 修改 `config.yaml` 中的 `filter.target_grades`
```yaml
filter:
  target_grades: [3.0, 4.0, 5.0]  # 包含3分、4分、5分
```

### Q4: 内存占用过高怎么办?

**A**: 
1. 减少 `download.max_files` 限制下载数量
2. 分批处理数据
3. EDA分析时只加载必要字段

### Q5: 如何使用真实的HBase数据?

**A**: 修改 `scripts/hbase.py` 中的 `fetch_from_hbase` 方法，实现实际的HBase连接逻辑。

## 五、项目结构说明

```
trace_getter/
├── config.yaml              # 配置文件 (需要配置auth)
├── run_pipeline.py          # 一键执行脚本
├── requirements.txt         # 依赖包
├── README.md               # 详细文档
├── QUICKSTART.md           # 本文件
│
├── grade/                  # Grade表目录
│   └── grade_sample.xlsx   # 示例Grade数据
│
├── raw_data/              # 原始轨迹文件 (下载后)
│   ├── {chat_id}_env_v1.json
│   └── failed_chat_ids.txt
│
├── env_data/              # 处理后的对话数据
│   └── {chat_id}_dialogue.json
│
├── analysis_output/       # 分析结果
│   ├── report.md          # 分析报告
│   └── figures/           # 图表
│
└── scripts/               # 核心脚本
    ├── hbase.py           # Grade表生成
    ├── get_batch_env.py   # 批量下载
    ├── post_process.py    # 数据处理
    └── eda_analysis.py    # EDA分析
```

## 六、性能参考

基于文档数据的典型性能:

- **下载速度**: 20线程约 100-200 files/min
- **处理速度**: 约 500-1000 files/min
- **数据规模**: 
  - 原始数据: ~36,996 个对话
  - 平均Token: ~15,954
  - 平均消息数: ~12.6 条/对话
  - 平均轮次: ~5.8 轮/对话

## 七、下一步

1. ✅ 配置 `config.yaml` 中的 auth token
2. ✅ 运行 `python run_pipeline.py --full`
3. ✅ 查看 `analysis_output/report.md` 了解数据质量
4. ✅ 使用 `env_data/` 中的数据进行模型训练

## 八、技术支持

遇到问题? 请检查:
1. 日志输出 (终端显示)
2. `raw_data/failed_chat_ids.txt` (下载失败记录)
3. README.md 中的详细说明

---

**祝使用愉快! 🚀**