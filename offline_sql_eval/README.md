# 离线SQL生成评估模块

本模块用于离线评估和优化SQL生成能力，独立于完整的QA流程，方便快速迭代和优化。

## 模块结构

```
offline_sql_eval/
├── README.md                          # 本文档
├── sql_generation_eval.py             # 第一部分：SQL生成可用性评估
├── sql_groundtruth_generator.py       # 第二部分：Ground Truth生成
├── sql_accuracy_evaluator.py          # 第三部分：准确性评估
├── results/                           # 评估结果目录
│   ├── eval_results_*.json           # 评估结果
│   ├── eval_results_*.txt            # 评估报告
│   └── intermediate_*.json           # 中间结果
└── groundtruth/                       # Ground Truth目录
    ├── groundtruth_*.json            # Ground Truth数据
    └── groundtruth_*.review.txt      # 人工审核清单
```

## 第一部分：SQL生成可用性评估

### 功能
- 从`question.json`中抽取数据库查询相关的问题
- 调用当前配置的模型批量生成SQL
- 对SQL进行数据库查询验证可用性
- 生成评估报告，统计成功率和失败原因
- **支持分步执行**: 筛选问题和生成SQL可以分开运行

### 使用方法

#### 模式1: 分步执行（推荐）

```bash
# Step 1: 筛选数据库查询问题（只需运行一次）
python offline_sql_eval/sql_generation_eval.py \
    --mode filter \
    --output filtered_questions.json

# Step 2: 基于筛选结果生成SQL（可多次运行，测试不同配置）
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/filtered_questions.json \
    --start 0 \
    --end 100 \
    --output eval_batch_0.json
```

#### 模式2: 一步到位（传统模式）

```bash
# 完整流程：筛选 + 生成 + 验证
python offline_sql_eval/sql_generation_eval.py \
    --mode full \
    --start 0 \
    --end 100 \
    --output eval_batch_0.json

# 或省略 --mode (默认为full)
python offline_sql_eval/sql_generation_eval.py \
    --start 0 \
    --end 100 \
    --output eval_batch_0.json
```

#### 参数说明

- `--mode`: 运行模式
  - `filter`: 只筛选问题，不生成SQL
  - `eval`: 只生成SQL和验证（需要 `--filtered-questions`）
  - `full`: 完整流程（默认）
- `--filtered-questions`: 筛选后的问题文件路径（eval模式必需）
- `--start`, `--end`: 批次范围
- `--output`: 输出文件名
- `--config`: 配置文件目录

### 输出文件
- `results/eval_results_*.json`: 详细的评估结果（JSON格式）
- `results/eval_results_*.txt`: 简化的统计报告（文本格式）
- `results/intermediate_*.json`: 中间结果（每10个问题保存一次）

### 评估结果结构

```json
{
  "batch_info": {
    "start_idx": 0,
    "end_idx": 100,
    "timestamp": "2025-01-01T12:00:00"
  },
  "stats": {
    "total": 100,
    "sql_generation_success": 95,
    "sql_generation_failed": 5,
    "sql_valid": 90,
    "sql_invalid": 5,
    "sql_generation_success_rate": 0.95,
    "sql_valid_rate": 0.947,
    "avg_time_per_question": 2.5
  },
  "results": [
    {
      "id": 0,
      "question": "请帮我计算...",
      "original_index": 0,
      "timestamp": "2025-01-01T12:00:00",
      "sql_generation": {
        "success": true,
        "sql": "SELECT ...",
        "error": null,
        "time_cost": 2.3
      },
      "sql_validation": {
        "valid": true,
        "result": [...],
        "error": null,
        "row_count": 1,
        "time_cost": 0.5
      }
    }
  ]
}
```

## 第二部分：Ground Truth生成

### 功能
- 使用DeepSeek R1等高性能模型生成高质量SQL
- 包含详细的推理过程
- 自动验证SQL可执行性
- 生成需要人工审核的清单

### 使用方法

```bash
# 使用DeepSeek R1生成前50个问题的ground truth
python offline_sql_eval/sql_groundtruth_generator.py \
    --model deepseek-r1 \
    --start 0 \
    --end 50 \
    --output groundtruth_batch_0.json

# 使用其他模型
python offline_sql_eval/sql_groundtruth_generator.py \
    --model qwen-plus-2025-09-11 \
    --start 50 \
    --end 100 \
    --output groundtruth_batch_1.json
```

### 输出文件
- `groundtruth/groundtruth_*.json`: Ground Truth数据
- `groundtruth/groundtruth_*.review.txt`: 需要人工审核的项目清单
- `groundtruth/intermediate_*.json`: 中间结果（每5个问题保存一次）

### Ground Truth结构

```json
{
  "batch_info": {
    "start_idx": 0,
    "end_idx": 50,
    "model": "deepseek-r1",
    "timestamp": "2025-01-01T12:00:00"
  },
  "stats": {
    "total": 50,
    "sql_generation_success": 48,
    "sql_valid": 46
  },
  "groundtruth": [
    {
      "id": 0,
      "question": "请帮我计算...",
      "model": "deepseek-r1",
      "sql_generation": {
        "success": true,
        "sql": "SELECT ...",
        "reasoning": "问题分析...\nSQL设计思路...",
        "full_response": "...",
        "time_cost": 5.2
      },
      "sql_validation": {
        "valid": true,
        "result": [...],
        "result_summary": "返回1行",
        "row_count": 1,
        "time_cost": 0.3
      },
      "is_valid_groundtruth": true,
      "needs_manual_review": false
    }
  ]
}
```

## 第三部分：准确性评估

### 功能
- 比较生成的SQL与ground truth的准确性
- 支持多种比对维度：
  - SQL语句相似度
  - 查询结果一致性
  - 语义等价性
- 生成详细的对比报告

### 使用方法

```bash
# 评估准确性
python offline_sql_eval/sql_accuracy_evaluator.py \
    --eval-result results/eval_batch_0.json \
    --groundtruth groundtruth/groundtruth_batch_0.json \
    --output accuracy_report_0.json
```

## 典型工作流程

### 1. 快速验证当前模型效果

```bash
# 使用full模式快速测试
python offline_sql_eval/sql_generation_eval.py \
    --mode full \
    --start 0 \
    --end 10 \
    --output test_eval.json

# 查看报告
cat offline_sql_eval/results/test_eval.txt
```

### 2. 优化迭代流程（使用分步模式）⭐

```bash
# Step 1: 筛选所有数据库查询问题（只需一次）
python offline_sql_eval/sql_generation_eval.py \
    --mode filter \
    --output filtered_all.json

# Step 2: 生成baseline（当前配置）
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/filtered_all.json \
    --start 0 \
    --end 100 \
    --output baseline.json

# Step 3: 修改prompt/模型配置
# 编辑 src/prompts/query_to_sql_prompt.py
# 或修改 src/conf/config.yaml 中的 query2sql_model

# Step 4: 重新生成（使用新配置）
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/filtered_all.json \
    --start 0 \
    --end 100 \
    --output improved.json

# Step 5: 对比结果
echo "=== Baseline ==="
grep -A 6 "统计信息" offline_sql_eval/results/baseline.txt
echo -e "\n=== Improved ==="
grep -A 6 "统计信息" offline_sql_eval/results/improved.txt

# Step 6: 如果效果好，继续迭代；否则回到Step 3
```

### 3. 完整评估流程（带Ground Truth）

```bash
# Step 1: 筛选问题（只需一次）
python offline_sql_eval/sql_generation_eval.py \
    --mode filter \
    --output filtered_all.json

# Step 2: 生成ground truth（使用DeepSeek R1）
python offline_sql_eval/sql_groundtruth_generator.py \
    --model deepseek-r1 \
    --start 0 \
    --end 100 \
    --output groundtruth_0_100.json

# Step 3: 人工审核（可选）
# 查看 groundtruth/groundtruth_0_100.review.txt
# 修正 groundtruth/groundtruth_0_100.json 中的错误

# Step 4: 评估当前模型
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/filtered_all.json \
    --start 0 \
    --end 100 \
    --output eval_0_100.json

# Step 5: 对比准确性
python offline_sql_eval/sql_accuracy_evaluator.py \
    --eval-result results/eval_0_100.json \
    --groundtruth groundtruth/groundtruth_0_100.json \
    --output accuracy_0_100.json

# Step 6: 查看报告
cat offline_sql_eval/results/accuracy_0_100.txt
```

### 3. 批量评估（所有问题）

```bash
# 分批次评估，避免一次性处理太多问题
for i in {0..9}; do
    start=$((i*100))
    end=$((start+100))
    
    # 评估当前批次
    python offline_sql_eval/sql_generation_eval.py \
        --start $start \
        --end $end \
        --output eval_batch_${i}.json
    
    echo "Batch $i completed"
    sleep 5  # 避免API限流
done

# 合并结果（可选）
python offline_sql_eval/merge_results.py --output eval_all_merged.json
```

## 优化迭代流程（分步模式的优势）⭐

使用分步模式可以大大加速优化迭代，因为筛选只需运行一次！

```bash
# 【一次性准备】筛选所有问题
python offline_sql_eval/sql_generation_eval.py \
    --mode filter \
    --output filtered_all.json

# 然后开始快速迭代...
```

### 迭代循环（每次只需几分钟）

```bash
# 1. 评估当前效果（获取baseline）
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/filtered_all.json \
    --start 0 --end 50 \
    --output iteration_1.json

# 2. 分析失败案例
cat offline_sql_eval/results/iteration_1.txt

# 3. 优化Prompt或配置
# 编辑 src/prompts/query_to_sql_prompt.py
# 或修改 src/conf/config.yaml

# 4. 重新评估（使用相同的筛选结果）
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/filtered_all.json \
    --start 0 --end 50 \
    --output iteration_2.json

# 5. 对比效果
echo "=== Iteration 1 ==="
grep -A 6 "统计信息" offline_sql_eval/results/iteration_1.txt
echo -e "\n=== Iteration 2 ==="
grep -A 6 "统计信息" offline_sql_eval/results/iteration_2.txt

# 6. 如果有改进，继续迭代；否则回到步骤3
# 重复步骤 3-5，直到满意...
```

### 优势对比

**传统模式 (full)**:
- 每次迭代都要重新筛选问题（浪费时间）
- 1000个问题 → 筛选600个数据库问题 + 生成SQL
- 每次迭代耗时: ~20分钟

**分步模式 (filter + eval)**:
- 筛选只需一次（节省大量时间）
- 后续迭代只生成SQL
- 首次: 筛选5分钟 + 生成15分钟 = 20分钟
- 后续迭代: 0分钟筛选 + 15分钟生成 = 15分钟 ✨
- 10次迭代节省时间: 50分钟！

## 配置说明

### 模型配置
在`src/conf/config.yaml`中配置：

```yaml
api:
  qwen:
    query2sql_model: "qwen-plus-2025-09-11"  # 可改为其他模型
    default_params:
      temperature: 0.01
      top_p: 0.99
      max_tokens: 3000
```

### 问题筛选规则
在`sql_generation_eval.py`和`sql_groundtruth_generator.py`的`is_db_query_question()`方法中调整筛选规则。

## 注意事项

1. **API限流**: 大批量评估时注意API调用频率限制
2. **成本控制**: DeepSeek R1等模型的调用成本较高，建议小批量测试
3. **中间结果**: 自动保存中间结果，避免因异常中断导致数据丢失
4. **人工审核**: Ground Truth需要人工审核确保质量
5. **数据库连接**: 确保数据库服务正常运行

## 扩展功能

### 添加新的评估维度
在`sql_accuracy_evaluator.py`中添加新的评估方法。

### 自定义筛选规则
修改`is_db_query_question()`方法的逻辑。

### 支持其他数据库
修改`src/tools/db_tool.py`的数据库连接配置。

## 常见问题

### Q: 如何快速测试单个问题？
```python
from offline_sql_eval.sql_generation_eval import SQLGenerationEvaluator

evaluator = SQLGenerationEvaluator()
question = "请查询..."
result = evaluator.generate_sql(question)
print(result)
```

### Q: Ground Truth的质量如何保证？
1. 使用高性能模型（如DeepSeek R1）生成
2. 自动验证SQL可执行性
3. 生成人工审核清单
4. 可以人工修正后保存

### Q: 如何对比不同模型的效果？
分别使用不同模型生成评估结果，然后对比统计数据。

## 贡献指南

欢迎提交改进建议和Pull Request！

## License

MIT License

