# PDF到向量数据库完整流程

这个目录包含了将PDF文档转换为向量数据库的完整流程脚本。

## 文件说明

- `smart_pdf_to_vector_pipeline.py` - 主要的智能pipeline脚本
- `pdf_to_vector_pipeline.py` - 基础pipeline脚本
- `pipeline_config.yaml` - 配置文件
- `run_pipeline.sh` - 启动脚本

## 快速开始

### 1. 环境准备

确保已安装必要的依赖：

```bash
# 安装Python依赖
pip install pymupdf rapidfuzz camelot-py pytesseract pillow pymilvus pyyaml

# 设置环境变量
export QWEN_API_KEY='your_aliyun_api_key_here'
```

### 2. 使用配置文件运行

```bash
# 使用配置文件运行
python3 scripts/smart_pdf_to_vector_pipeline.py --config scripts/pipeline_config.yaml

# 或者使用启动脚本
chmod +x scripts/run_pipeline.sh
./scripts/run_pipeline.sh
```

### 3. 使用命令行参数运行

```bash
# 处理所有文档
python3 scripts/smart_pdf_to_vector_pipeline.py --base_dir "bs_challenge_financial_14b_dataset"

# 限制处理数量
python3 scripts/smart_pdf_to_vector_pipeline.py --base_dir "bs_challenge_financial_14b_dataset" --limit 5

# 指定集合名称
python3 scripts/smart_pdf_to_vector_pipeline.py --base_dir "bs_challenge_financial_14b_dataset" --collection_name "my_documents"
```

## 流程说明

### 第一步：页面重构
- 从PDF提取文本、图片、表格等
- 支持分块模式和页面级分块
- 生成manifest.jsonl文件

### 第二步：Embedding生成
- 调用阿里云API生成向量
- 支持批处理和缓存
- 输出pkl和metadata文件

### 第三步：向量导入
- 将向量数据导入Milvus数据库
- 自动创建集合和索引
- 支持元数据关联

## 配置说明

### 数据集配置
```yaml
dataset:
  base_dir: "bs_challenge_financial_14b_dataset"  # 数据集基础目录
  output_dir: "data/reconstructed"  # 输出目录
```

### 页面重构配置
```yaml
reconstruction:
  chunk_mode: true  # 使用分块模式
  chunk_size: 1000  # 分块大小（字符数）
  overlap_ratio: 0.2  # 重叠比例
  internal_chunking: false  # 是否在页面内部分块
```

### Embedding配置
```yaml
embedding:
  batch_size: 10  # 批处理大小
  max_chunks: null  # 最大处理chunk数量
  model_name: "text-embedding-v1"  # 模型名称
  dimension: 1536  # 向量维度
```

### Milvus配置
```yaml
milvus:
  collection_name: "financial_documents"  # 集合名称
  dimension: 1536  # 向量维度
  db_path: "milvus_service/data/milvus_vector.db"  # 数据库路径
```

## 特性

- ✅ **智能进度跟踪** - 支持断点续传
- ✅ **错误处理和重试** - 自动重试失败的文档
- ✅ **跳过已处理** - 避免重复处理
- ✅ **详细日志** - 完整的处理记录
- ✅ **性能监控** - 处理时间和成功率统计
- ✅ **配置灵活** - 支持配置文件和命令行参数

## 输出结构

```
data/reconstructed/
├── doc_id_1/
│   ├── manifest.jsonl          # 页面重构结果
│   ├── images/                 # 提取的图片
│   ├── tables/                 # 提取的表格
│   └── embeddings/             # 生成的向量
│       ├── embeddings.pkl      # 向量数据
│       └── metadata.json       # 元数据
├── doc_id_2/
│   └── ...
└── ...
```

## 故障排除

### 常见问题

1. **环境变量未设置**
   ```bash
   export QWEN_API_KEY='your_api_key'
   ```

2. **依赖包缺失**
   ```bash
   pip install pymupdf rapidfuzz camelot-py pytesseract pillow pymilvus pyyaml
   ```

3. **权限问题**
   ```bash
   chmod +x scripts/run_pipeline.sh
   ```

4. **配置文件路径错误**
   确保配置文件路径正确，或使用绝对路径

### 日志查看

```bash
# 查看处理日志
tail -f logs/pdf_to_vector_pipeline.log

# 查看进度文件
cat logs/pipeline_progress.json
```

## 性能优化建议

1. **调整批处理大小** - 根据API限制调整batch_size
2. **使用分块模式** - 启用chunk_mode提高处理效率
3. **设置合理的重叠比例** - overlap_ratio建议0.1-0.3
4. **限制并发数量** - 避免API限流

## 扩展功能

- 支持更多文档格式（Word、PPT等）
- 集成更多向量数据库（Pinecone、Weaviate等）
- 添加文档预处理和后处理步骤
- 支持分布式处理

## 联系支持

如有问题，请查看日志文件或联系开发团队。 