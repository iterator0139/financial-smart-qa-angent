# 快速入门指南

## 5分钟快速体验

### 方法1: 使用快速测试脚本（推荐）

```bash
# Unix/Linux/Mac
cd /Users/hom/smart-qa-agent
./offline_sql_eval/quick_test.sh

# 或使用Python脚本（跨平台）
python offline_sql_eval/quick_test.py
```

### 方法2: 使用示例代码

```bash
# 单个示例
python offline_sql_eval/example_usage.py 1  # 评估单个问题
python offline_sql_eval/example_usage.py 2  # 批量评估
python offline_sql_eval/example_usage.py 3  # 生成Ground Truth
```

## 两种工作模式

### 🆕 模式1: 分步执行（推荐 - 更灵活）

**适用场景**: 需要多次调整模型/prompt来生成SQL

```bash
# Step 1: 先筛选出所有数据库查询问题（只需运行一次）
python offline_sql_eval/sql_generation_eval.py \
    --mode filter \
    --output filtered_questions.json

# Step 2: 基于筛选后的问题生成SQL（可以多次运行，测试不同配置）
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/filtered_questions.json \
    --start 0 \
    --end 10 \
    --output eval_v1.json

# Step 3: 修改prompt或模型配置后，再次生成SQL
# 编辑 src/prompts/query_to_sql_prompt.py 或 src/conf/config.yaml
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/filtered_questions.json \
    --start 0 \
    --end 10 \
    --output eval_v2.json

# Step 4: 对比两次结果
diff offline_sql_eval/results/eval_v1.txt offline_sql_eval/results/eval_v2.txt
```

### 模式2: 一步到位（传统模式）

**适用场景**: 快速测试，不需要反复调整

```bash
python offline_sql_eval/sql_generation_eval.py \
    --mode full \
    --start 0 \
    --end 10 \
    --output quick_eval.json
```

## 常用命令

### 1. 筛选数据库查询问题

```bash
# 筛选所有问题，只需运行一次
python offline_sql_eval/sql_generation_eval.py \
    --mode filter \
    --output filtered_questions.json
```

输出文件: `offline_sql_eval/results/filtered_questions.json`

### 2. 基于筛选结果生成SQL（10个问题）

```bash
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/filtered_questions.json \
    --start 0 \
    --end 10 \
    --output test_eval.json
```

查看结果:
```bash
cat offline_sql_eval/results/test_eval.txt
```

### 2. 生成Ground Truth（10个问题）

```bash
python offline_sql_eval/sql_groundtruth_generator.py \
    --model deepseek-r1 \
    --start 0 \
    --end 10 \
    --output quick_gt.json
```

查看结果:
```bash
cat offline_sql_eval/groundtruth/quick_gt.json
```

### 3. 评估准确性

```bash
python offline_sql_eval/sql_accuracy_evaluator.py \
    --eval-result offline_sql_eval/results/quick_eval.json \
    --groundtruth offline_sql_eval/groundtruth/quick_gt.json \
    --output accuracy.json
```

查看结果:
```bash
cat offline_sql_eval/results/accuracy.txt
```

## 典型使用场景

### 场景1: 测试新的Prompt（分步模式）⭐

```bash
# 1. 先筛选问题（只需一次）
python offline_sql_eval/sql_generation_eval.py \
    --mode filter \
    --output filtered_all.json

# 2. 使用原始prompt生成baseline
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/filtered_all.json \
    --start 0 \
    --end 50 \
    --output baseline.json

# 3. 修改 src/prompts/query_to_sql_prompt.py

# 4. 用新prompt重新生成
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/filtered_all.json \
    --start 0 \
    --end 50 \
    --output new_prompt.json

# 5. 对比结果
echo "=== Baseline ==="
cat offline_sql_eval/results/baseline.txt | grep "统计信息" -A 10
echo ""
echo "=== New Prompt ==="
cat offline_sql_eval/results/new_prompt.txt | grep "统计信息" -A 10
```

### 场景2: 对比不同模型（分步模式）⭐

```bash
# 1. 先筛选问题（只需一次）
python offline_sql_eval/sql_generation_eval.py \
    --mode filter \
    --output filtered_all.json

# 2. 测试模型A
# 修改 config.yaml: query2sql_model: "qwen-plus-2025-09-11"
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/filtered_all.json \
    --end 100 \
    --output model_qwen.json

# 3. 测试模型B
# 修改 config.yaml: query2sql_model: "deepseek-r1"
python offline_sql_eval/sql_generation_eval.py \
    --mode eval \
    --filtered-questions offline_sql_eval/results/filtered_all.json \
    --end 100 \
    --output model_deepseek.json

# 4. 对比结果
echo "=== Qwen Model ==="
cat offline_sql_eval/results/model_qwen.txt | grep -A 6 "统计信息"
echo ""
echo "=== DeepSeek Model ==="
cat offline_sql_eval/results/model_deepseek.txt | grep -A 6 "统计信息"
```

### 场景3: 构建完整的测试集

```bash
# Step 1: 生成Ground Truth（分批）
for i in {0..9}; do
    start=$((i*50))
    end=$((start+50))
    python offline_sql_eval/sql_groundtruth_generator.py \
        --model deepseek-r1 \
        --start $start \
        --end $end \
        --output gt_batch_${i}.json
    sleep 5  # 避免API限流
done

# Step 2: 人工审核（可选）
# 查看每个 gt_batch_*.review.txt 文件
# 修正 gt_batch_*.json 中的错误

# Step 3: 合并Ground Truth（需要自己实现合并脚本）
# 或者分批评估
```

## 配置调整

### 修改模型配置

编辑 `src/conf/config.yaml`:

```yaml
api:
  qwen:
    query2sql_model: "deepseek-r1"  # 改为你想测试的模型
    default_params:
      temperature: 0.01   # 调整温度
      max_tokens: 3000    # 调整token数
```

### 修改问题筛选规则

编辑 `offline_sql_eval/sql_generation_eval.py` 中的 `is_db_query_question()` 方法。

## 输出说明

### 评估结果文件

- `*.json`: 完整的评估数据（可用于后续分析）
- `*.txt`: 简化的统计报告（便于快速查看）
- `intermediate_*.json`: 中间结果（防止中断丢失数据）

### 目录结构

```
offline_sql_eval/
├── results/                      # 评估结果
│   ├── eval_*.json              # 详细数据
│   ├── eval_*.txt               # 统计报告
│   └── accuracy_*.json          # 准确性数据
└── groundtruth/                 # Ground Truth
    ├── groundtruth_*.json       # GT数据
    └── groundtruth_*.review.txt # 需要审核的项
```

## 常见问题

### Q: API调用太慢怎么办？
A: 可以分小批次评估，每批5-10个问题。

### Q: DeepSeek R1成本太高？
A: 可以用其他模型生成GT，或者只对关键问题生成GT。

### Q: 如何快速定位问题？
A: 查看 `.txt` 报告中的"失败案例分析"部分。

### Q: 中间结果保存在哪？
A: 每10个问题（评估）或5个问题（GT生成）自动保存到 `intermediate_*.json`。

## 性能优化建议

1. **小批量测试**: 先测试10个问题，确认流程正常
2. **分批处理**: 大批量评估时分成多个小批次
3. **缓存结果**: 中间结果自动保存，可以断点续传
4. **并行处理**: 多个进程同时处理不同批次（需自己实现）

## 下一步

- 阅读完整文档: [README.md](README.md)
- 查看代码示例: [example_usage.py](example_usage.py)
- 了解实现细节: 查看各个 `.py` 文件的文档字符串

## 获取帮助

```bash
# 查看命令行帮助
python offline_sql_eval/sql_generation_eval.py --help
python offline_sql_eval/sql_groundtruth_generator.py --help
python offline_sql_eval/sql_accuracy_evaluator.py --help
```

## 贡献

发现问题或有改进建议？欢迎提 Issue 或 PR！

