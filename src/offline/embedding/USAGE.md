# 离线Embedding模块使用说明

## 🚀 快速开始

### 1. 环境准备
```bash
# 激活conda环境
conda activate smart-qa

# 设置API密钥
export QWEN_API_KEY="your_api_key_here"
```

### 2. 进入模块目录
```bash
cd src/offline/embedding
```

### 3. 验证配置和数据
```bash
make validate
```

### 4. 试运行（推荐首次使用）
```bash
make dry-run
```

### 5. 处理数据
```bash
# 处理少量数据（测试用）
make process-test

# 处理所有数据
make process-all
```

## 📋 常用命令

| 命令 | 说明 | 用途 |
|------|------|------|
| `make validate` | 验证配置和数据 | 检查环境配置和输入文件 |
| `make dry-run` | 试运行模式 | 验证流程但不调用API |
| `make process-test` | 处理少量数据 | 测试功能，处理10个chunk |
| `make process-all` | 处理所有数据 | 生产环境使用 |
| `make test` | 运行测试套件 | 验证模块功能 |
| `make clean` | 清理输出文件 | 删除生成的数据文件 |
| `make setup` | 创建必要目录 | 创建输出和日志目录 |
| `make show-config` | 显示当前配置 | 查看所有可配置变量 |

## ⚙️ 配置说明

### 配置文件
配置文件：`config.yaml`

主要配置项：
- **API配置**: 模型名称、超时时间、重试策略
- **批处理**: 批处理大小、最大文本长度
- **输出格式**: 向量格式、元数据字段
- **表格检测**: 自动过滤表格内容

### 可配置的路径变量

Makefile支持以下可配置变量，可以通过环境变量或命令行参数来设置：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `MANIFEST_PATH` | `../../../bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl` | manifest.jsonl文件路径 |
| `OUTPUT_DIR` | `../../../data/embeddings` | 输出目录 |
| `CONFIG_DIR` | `.` | 配置文件目录 |
| `BATCH_SIZE` | `10` | 批处理大小 |
| `MAX_CHUNKS` | `10` | 最大处理chunk数量（测试用） |
| `LOG_LEVEL` | `INFO` | 日志级别 |

### 自定义路径示例

#### 使用环境变量
```bash
# 设置自定义路径
export MANIFEST_PATH="/custom/path/to/manifest.jsonl"
export OUTPUT_DIR="/custom/output/directory"

# 使用默认命令
make validate
make process-test
```

#### 使用命令行参数
```bash
# 指定自定义manifest文件
make validate MANIFEST_PATH="/path/to/your/manifest.jsonl"

# 指定自定义输出目录
make process-all OUTPUT_DIR="/custom/output/dir"

# 指定自定义配置目录
make validate CONFIG_DIR="/path/to/config"

# 组合使用
make process-test \
  MANIFEST_PATH="/path/to/manifest.jsonl" \
  OUTPUT_DIR="/custom/output" \
  MAX_CHUNKS=5 \
  BATCH_SIZE=5
```

#### 创建配置文件
你也可以创建一个配置文件来设置这些变量：

```bash
# 创建 .env 文件
cat > .env << EOF
MANIFEST_PATH=/custom/path/to/manifest.jsonl
OUTPUT_DIR=/custom/output/directory
CONFIG_DIR=/custom/config
BATCH_SIZE=20
MAX_CHUNKS=50
LOG_LEVEL=DEBUG
EOF

# 加载环境变量
source .env

# 使用配置
make validate
```

## 📁 输出文件

处理完成后会生成：
- `embeddings_*.npy` - 向量文件
- `metadata_*.json` - 元数据
- `processing_report_*.json` - 处理报告
- `intermediate/` - 中间结果

## 🔧 自定义配置

### 修改批处理大小
```bash
make process-test BATCH_SIZE=20
```

### 限制处理数量
```bash
make process-test MAX_CHUNKS=100
```

### 指定输出目录
```bash
make process-all OUTPUT_DIR=/custom/output/dir
```

### 指定manifest文件
```bash
make validate MANIFEST_PATH=/path/to/your/manifest.jsonl
```

## 📊 监控和日志

### 查看处理状态
```bash
make logs
# 或者
tail -f logs/embedding_production.log
```

### 检查输出文件
```bash
ls -la $(OUTPUT_DIR)
```

### 显示当前配置
```bash
make show-config
```

## 🚨 注意事项

1. **API密钥**: 必须设置 `QWEN_API_KEY` 环境变量
2. **文件路径**: 确保manifest.jsonl文件路径正确
3. **网络连接**: 需要稳定的网络连接访问阿里云API
4. **API配额**: 注意API调用频率限制
5. **存储空间**: 确保有足够的磁盘空间存储输出文件
6. **路径配置**: 使用绝对路径或相对于模块目录的路径

## 🆘 故障排除

### 常见错误
- **配置验证失败**: 检查 `config.yaml` 文件
- **API调用失败**: 检查网络和API密钥
- **文件不存在**: 检查manifest文件路径
- **权限错误**: 检查目录写入权限

### 获取帮助
```bash
# 查看所有可用命令
make help

# 检查环境配置
make check-env

# 显示当前配置
make show-config

# 运行测试
make test
```

## 📚 更多信息

- 详细文档：`README.md`
- 示例代码：`example_usage.py`
- 快速启动：`quick_start.py`
- 测试套件：`test_embedding.py` 