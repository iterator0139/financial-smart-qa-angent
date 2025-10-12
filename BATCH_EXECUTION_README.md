# 智能问答系统 - 批量执行指南

本文档说明如何使用批量执行脚本来处理所有问题并生成符合提交要求的结果文件。

## 📁 文件说明

### 主要脚本
- `run_qa_batch.py` - 主要的批量处理脚本
- `quick_test.py` - 快速测试脚本，用于测试少量问题
- `run_qa.sh` - 便捷的执行脚本，提供多种执行模式
- `validate_result.py` - 结果验证脚本，检查输出格式

### 输入文件
- `bs_challenge_financial_14b_dataset/question.json` - 包含1000个问题的输入文件

### 输出文件
- `submit_result.jsonl` - 最终提交的结果文件（默认输出）
- `test_result_*.jsonl` - 测试模式的输出文件

## 🚀 快速开始

### 1. 环境准备

确保你的环境已经配置好：
```bash
# 检查Python环境
python3 --version

# 检查依赖
pip install -r requirements.txt  # 如果有的话

# 给执行脚本添加权限
chmod +x run_qa.sh
```

### 2. 快速测试

首先测试几个问题，确保系统正常工作：

```bash
# 测试前5个问题
./run_qa.sh test

# 测试指定范围的问题
./run_qa.sh test --start_id 10 --count 3
```

### 3. 批量处理

根据需要选择合适的处理方式：

#### 选项A: 处理所有问题（推荐）
```bash
# 处理所有1000个问题
./run_qa.sh all
```

#### 选项B: 分批处理
```bash
# 处理前100个问题
./run_qa.sh batch --start_id 0 --end_id 100

# 处理第100-200个问题
./run_qa.sh batch --start_id 100 --end_id 200
```

#### 选项C: 恢复处理
如果处理过程中断，可以从指定位置恢复：
```bash
# 从第50个问题开始恢复
./run_qa.sh resume --resume_from 50
```

### 4. 验证结果

处理完成后，验证结果文件的格式：

```bash
# 验证结果文件
python3 validate_result.py submit_result.jsonl

# 只验证格式，不对比完整性
python3 validate_result.py submit_result.jsonl --no_comparison
```

## 📋 详细使用说明

### 批量处理脚本参数

`run_qa_batch.py` 支持以下参数：

```bash
python3 run_qa_batch.py [选项]

选项:
  --question_file PATH   问题文件路径 (默认: bs_challenge_financial_14b_dataset/question.json)
  --output_file PATH     输出文件路径 (默认: submit_result.jsonl)
  --model MODEL          模型名称 (默认: qwen-plus-2025-09-11)
  --max_steps N          最大推理步骤数 (默认: 8)
  --start_id N           开始处理的问题ID (默认: 0)
  --end_id N             结束处理的问题ID
  --resume_from N        从指定ID恢复处理
```

### 便捷脚本命令

`run_qa.sh` 提供以下命令：

```bash
# 测试模式
./run_qa.sh test [--start_id N] [--count N]

# 批量处理
./run_qa.sh batch [--start_id N] [--end_id N]

# 恢复处理
./run_qa.sh resume --resume_from N

# 处理全部
./run_qa.sh all

# 显示帮助
./run_qa.sh help
```

## 📊 输出格式

生成的结果文件 `submit_result.jsonl` 格式如下：

```json
{"id": 0, "question": "问题内容", "answer": "答案内容"}
{"id": 1, "question": "问题内容", "answer": "答案内容"}
...
```

每行一个JSON对象，包含：
- `id`: 问题ID（整数）
- `question`: 问题内容（字符串）
- `answer`: 回答内容（字符串）

文件使用UTF-8编码保存。

## ⚠️ 注意事项

### 性能和时间
- 处理1000个问题预计需要 **2-4小时**（取决于问题复杂度和API响应速度）
- 每10个问题会自动保存一次结果，防止数据丢失
- 建议在稳定的网络环境下执行

### 错误处理
- 脚本会自动记录处理失败的问题
- 支持从中断点恢复处理
- 详细的日志记录在 `logs/` 目录下

### 资源消耗
- 确保API调用配额充足
- 监控网络连接稳定性
- 建议预留足够的磁盘空间

## 🛠️ 故障排除

### 常见问题

1. **API调用失败**
   - 检查API密钥配置
   - 确认网络连接
   - 检查API调用限制

2. **处理中断**
   - 使用恢复模式继续处理
   - 检查日志文件查看错误原因

3. **结果验证失败**
   - 检查输出文件格式
   - 确认所有问题都已处理
   - 查看验证报告中的具体错误

### 日志查看

```bash
# 查看最新日志
tail -f logs/smart_qa_agent.log

# 查看错误日志
grep ERROR logs/smart_qa_agent.log
```

## 📈 进度监控

处理过程中会显示进度信息：

```
已处理 50 个问题，成功 48 个
已处理 100 个问题，成功 95 个
...
```

可以通过日志文件查看详细的处理状态。

## 🎯 最佳实践

1. **分步骤执行**
   - 先用测试模式验证系统正常
   - 小批量处理验证结果质量
   - 再进行全量处理

2. **监控处理质量**
   - 定期检查生成的答案质量
   - 必要时调整模型参数

3. **备份和恢复**
   - 定期备份中间结果
   - 使用恢复模式处理中断

4. **最终验证**
   - 使用验证脚本检查结果格式
   - 确认所有问题都已回答
   - 检查答案质量

## 📤 提交前检查

在提交结果前，请确保：

1. ✅ 结果文件格式正确（通过 `validate_result.py` 验证）
2. ✅ 包含所有1000个问题的答案
3. ✅ 文件使用UTF-8编码
4. ✅ 文件名为 `submit_result.jsonl`
5. ✅ 答案内容合理，没有明显错误

```bash
# 最终验证命令
python3 validate_result.py submit_result.jsonl
```

验证通过后，即可提交 `submit_result.jsonl` 文件。 