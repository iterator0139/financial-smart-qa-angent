# 离线Embedding生产模块

本模块提供离线文本向量化功能，使用阿里云Embedding API将manifest.jsonl文件中的文本数据转换为向量，用于后续向量数据库加载和检索。

## 功能特性

- 🚀 **高效处理**: 支持批量处理和API限流控制
- 🔧 **灵活配置**: 独立的配置文件，支持多种配置选项
- 📊 **数据验证**: 自动验证配置和数据的完整性
- 💾 **多格式输出**: 支持numpy、pickle、json等向量格式
- 📝 **详细日志**: 完整的处理日志和错误追踪
- 🧪 **测试友好**: 提供完整的测试套件和示例代码
- 🚫 **智能过滤**: 自动检测并过滤表格内容

## 快速开始

### 1. 环境准备

确保已激活正确的conda环境：

```bash
conda activate smart-qa
```

### 2. 配置API密钥

设置环境变量：

```bash
export QWEN_API_KEY="your_qwen_api_key_here"
```

### 3. 配置文件

模块使用独立的配置文件 `config.yaml`，包含所有必要的配置选项。

### 4. 基本使用

```python
from src.offline.embedding import EmbeddingProcessor

# 初始化处理器
processor = EmbeddingProcessor(
    manifest_path="path/to/manifest.jsonl",
    output_dir="data/embeddings"
)

# 处理所有chunk
result = processor.process_all_chunks()
print(f"处理完成: {result['total_chunks']} 个chunk")
```

## 命令行使用

### 基本命令

```bash
# 进入模块目录
cd src/offline/embedding

# 验证配置和数据
make validate

# 试运行模式
make dry-run

# 处理少量数据（测试用）
make process-test

# 处理所有数据
make process-all
```

### 可配置的路径

Makefile支持通过环境变量或命令行参数来自定义路径：

```bash
# 使用环境变量
export MANIFEST_PATH="/custom/path/to/manifest.jsonl"
export OUTPUT_DIR="/custom/output/directory"
make validate

# 使用命令行参数
make validate MANIFEST_PATH="/custom/path/manifest.jsonl"
make process-all OUTPUT_DIR="/custom/output" BATCH_SIZE=20

# 查看当前配置
make show-config
```

### 直接使用Python脚本

```bash
python run_embedding.py \
  --manifest ../../../bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl \
  --output ../../../data/embeddings \
  --batch-size 10
```

### 参数说明

- `--manifest`: manifest.jsonl文件路径（必需）
- `--output`: 输出目录（默认: data/embeddings）
- `--config-dir`: 配置文件目录（默认: .）
- `--max-chunks`: 最大处理chunk数量（用于测试）
- `--batch-size`: 批处理大小（默认: 10）
- `--log-level`: 日志级别（默认: INFO）
- `--validate-only`: 仅验证配置和数据，不执行处理
- `--dry-run`: 试运行模式，不调用API

### 使用示例

#### 验证配置和数据

```bash
make validate
```

#### 试运行模式

```bash
make dry-run
```

#### 限制处理数量（用于测试）

```bash
python run_embedding.py \
  --manifest ../../../bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl \
  --max-chunks 100 \
  --batch-size 5
```

## 配置文件

### 独立配置文件 (config.yaml)

```yaml
# 离线Embedding模块配置文件

# 阿里云Embedding API配置
api:
  aliyun:
    api_key: "${QWEN_API_KEY}"  # 环境变量
    endpoint: "https://dashscope.aliyuncs.com/api/v1/services/embeddings/text-embedding-v1/text-embedding"
    model_name: "text-embedding-v1"
    timeout: 30
    retry:
      max_attempts: 3
      initial_delay: 1
    rate_limit:
      requests_per_minute: 60
    default_params:
      text_type: "query"
      embedding_size: 1536

# Embedding处理配置
embedding:
  batch_size: 10
  max_text_length: 2048
  cache_dir: ".cache/aliyun_embeddings"
  output_dir: "data/embeddings"
  vector_format: "numpy"
  metadata_fields: ["doc_id", "chunk_id", "page_no", "chunk_idx", "section_path", "sha1"]

# 日志配置
logging:
  level: "INFO"
  format: "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
  file: "logs/embedding_production.log"

# 数据处理配置
data:
  filter_type: "chunk"
  save_intermediate: true
  table_detection:
    enabled: true
    digit_ratio_threshold: 0.3
    special_char_ratio_threshold: 0.2
    min_lines: 3
```

## 项目结构

```
src/offline/embedding/
├── __init__.py              # 模块导出
├── config.yaml              # 独立配置文件
├── config_loader.py         # 配置加载器
├── data_loader.py           # 数据加载器
├── aliyun_client.py         # 阿里云客户端
├── processor.py             # 主处理器
├── run_embedding.py         # 命令行入口
├── test_embedding.py        # 测试套件
├── example_usage.py         # 使用示例
├── quick_start.py           # 快速启动
├── Makefile                 # 构建工具
├── README.md                # 详细文档
├── data/                    # 输出数据目录
└── logs/                    # 日志目录
```

## API参考

### ConfigLoader

配置加载器，负责加载和验证配置文件。

```python
from src.offline.embedding import ConfigLoader

loader = ConfigLoader(".")
config = loader.load_embedding_config()
validation = loader.validate_config(config)
```

**主要方法:**
- `load_config(config_name)`: 加载指定配置文件
- `load_embedding_config()`: 加载embedding相关配置
- `validate_config(config)`: 验证配置有效性

### ManifestDataLoader

数据加载器，负责读取和处理manifest.jsonl文件。

```python
from src.offline.embedding import ManifestDataLoader

loader = ManifestDataLoader("manifest.jsonl")
chunks = loader.load_chunks()
texts = loader.load_texts_only()
stats = loader.get_statistics()
```

**主要方法:**
- `load_chunks(filter_type="chunk")`: 加载chunk数据
- `load_texts_only(filter_type="chunk")`: 只加载文本内容
- `get_statistics()`: 获取数据统计信息
- `validate_chunks()`: 验证数据完整性

### AliyunEmbeddingClient

阿里云Embedding API客户端，负责文本向量化。

```python
from src.offline.embedding import AliyunEmbeddingClient

client = AliyunEmbeddingClient(api_key="your_key")
embeddings = client.get_embeddings(["文本1", "文本2"])
single_embedding = client.get_single_embedding("单个文本")
```

**主要方法:**
- `get_embeddings(texts)`: 批量获取embedding
- `get_single_embedding(text)`: 获取单个文本的embedding
- `get_embeddings_batch(texts, batch_size)`: 批量处理
- `validate_embedding(embedding)`: 验证embedding有效性

### EmbeddingProcessor

主要的处理器，协调整个向量化流程。

```python
from src.offline.embedding import EmbeddingProcessor

processor = EmbeddingProcessor(
    manifest_path="manifest.jsonl",
    config=config,
    output_dir="output"
)

result = processor.process_all_chunks()
status = processor.get_processing_status()
```

**主要方法:**
- `process_all_chunks()`: 处理所有chunk数据
- `process_single_chunk(chunk)`: 处理单个chunk
- `get_processing_status()`: 获取处理状态

## 输出文件

处理完成后，会在输出目录生成以下文件：

- `embeddings_YYYYMMDD_HHMMSS.npy`: embedding向量文件
- `metadata_YYYYMMDD_HHMMSS.json`: 元数据文件
- `embedding_results_YYYYMMDD_HHMMSS.pkl`: 完整结果文件
- `processing_report_YYYYMMDD_HHMMSS.json`: 处理报告
- `intermediate/`: 中间结果目录（可选）

## 测试

运行测试套件：

```bash
make test
# 或者
python test_embedding.py
```

## 示例代码

查看完整的使用示例：

```bash
python example_usage.py
```

## 注意事项

1. **API密钥**: 确保正确设置`QWEN_API_KEY`环境变量
2. **配置文件**: 使用独立的`config.yaml`配置文件
3. **API限流**: 默认限制为60次/分钟，可根据需要调整
4. **文本长度**: 默认最大文本长度为2048字符，超长文本会被截断
5. **表格过滤**: 自动检测并过滤表格内容，避免对表格进行向量化
6. **错误处理**: 包含完整的重试机制和错误处理
7. **资源管理**: 支持批处理和中间结果保存

## 故障排除

### 常见问题

1. **API密钥错误**
   - 检查环境变量`QWEN_API_KEY`是否正确设置
   - 验证API密钥是否有效

2. **配置文件不存在**
   - 确保`config.yaml`文件存在
   - 检查文件权限

3. **API调用失败**
   - 检查网络连接
   - 验证API配额和限流设置
   - 查看详细错误日志

4. **内存不足**
   - 减少批处理大小
   - 使用`--max-chunks`限制处理数量

### 日志查看

查看详细日志：

```bash
tail -f logs/embedding_production.log
```

## 贡献

欢迎提交Issue和Pull Request来改进这个模块。

## 许可证

本项目采用MIT许可证。