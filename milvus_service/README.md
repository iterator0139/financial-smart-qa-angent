# Milvus向量服务

专门用于加载PKL文件的Milvus向量数据库服务。

## 目录结构

```
milvus_service/
├── README.md              # 使用说明
├── __init__.py            # 包初始化文件
├── core/                  # 核心服务模块
│   └── __init__.py       # MilvusVectorService类
├── utils/                 # 工具函数模块
│   └── __init__.py       # 工具函数
├── examples/             # 使用示例
│   ├── core_usage.py     # 核心使用用例
│   └── build_index.py    # 构建索引示例
└── data/                 # 数据目录
    ├── embeddings.pkl     # 向量数据文件
    └── milvus_vector.db  # Milvus数据库文件
```

## 快速开始

### 1. 环境准备
```bash
conda activate smart-qa
```

### 2. 运行核心用例
```bash
python milvus_service/examples/core_usage.py
```

### 3. 构建索引
```bash
python milvus_service/examples/build_index.py
```

### 4. 基本使用
```python
from milvus_service import create_milvus_service

# 创建服务
milvus_service = create_milvus_service()

# 加载数据
result = milvus_service.load_from_pkl_only(
    pkl_file="milvus_service/data/embeddings.pkl",
    collection_name="documents"
)

# 向量搜索
query_vector = [0.1, 0.2, ...]  # 你的查询向量
results = milvus_service.search_with_vector("documents", query_vector, limit=5)

# 元数据查询
metadata_results = milvus_service.query_by_metadata(
    "documents", 
    filter_expr="page_no == 1"
)
```

## 核心功能

- ✅ 加载PKL文件（embeddings + chunks + metadata）
- ✅ 向量相似度搜索
- ✅ 元数据过滤查询
- ✅ 本地部署（无需Docker）
- ✅ 简化文件管理（仅需一个PKL文件）

## 数据格式

### PKL文件格式
```python
{
    'embeddings': [vector1, vector2, ...],  # 1536维向量
    'chunks': [
        {
            'text': '文本内容',
            'metadata': {
                'doc_id': '文档ID',
                'chunk_id': '块ID',
                'page_no': 页码,
                'section_path': '章节路径',
                'sha1': '文件哈希'
            }
        }
    ],
    'timestamp': '20250820_172821',
    'config': {...}
}
```

## 依赖

- pymilvus
- numpy
- 其他依赖已在environment.yml中配置 