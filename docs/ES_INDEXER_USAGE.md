# ES索引器使用指南

## 概述

ES索引器用于将招股说明书PDF文本文件索引到Elasticsearch中，提供全文搜索功能。

## 功能特性

- ✅ 自动读取PDF文本文件
- ✅ 文档内容分块处理
- ✅ 批量索引到ES
- ✅ 全文搜索功能
- ✅ 索引状态监控
- ✅ 错误处理和重试

## 快速开始

### 1. 启动ES服务

```bash
# 使用Docker启动ES
docker-compose up -d

# 或使用本地ES
cd /path/to/elasticsearch
./bin/elasticsearch
```

### 2. 运行索引任务

```bash
# 运行完整的索引任务
python -m src.offline.es_indexer.task
```

### 3. 测试搜索功能

```python
from src.offline.es_indexer.task import ESIndexerTask

# 初始化任务
task = ESIndexerTask()

# 搜索文档
result = task.search_documents("招股说明书", size=5)
print(f"找到 {result['hits']['total']['value']} 个结果")
```

## 详细使用

### 基本用法

```python
from src.offline.es_indexer.task import ESIndexerTask

# 创建索引任务实例
task = ESIndexerTask()

# 索引PDF文本文件目录
result = task.index_pdf_txt_files("./bs_challenge_financial_14b_dataset/pdf_txt_file")

if result['success']:
    print(f"索引成功！处理了 {result['processed_files']} 个文件")
else:
    print(f"索引失败：{result['error']}")
```

### 获取索引状态

```python
# 获取索引统计信息
status = task.get_index_status()
print(f"文档数量: {status['document_count']}")
print(f"索引状态: {status['index_stats']}")
```

### 搜索文档

```python
# 基本搜索
result = task.search_documents("招股说明书")

# 高级搜索
result = task.search_documents("财务报表", size=20)

# 查看搜索结果
for hit in result['hits']['hits']:
    print(f"文档ID: {hit['_id']}")
    print(f"文件名: {hit['_source']['file_name']}")
    print(f"内容片段: {hit['_source']['content'][:200]}...")
    print(f"相关性得分: {hit['_score']}")
    print("---")
```

### 索引管理

```python
# 清空索引
task.clear_index()

# 重建索引
task.recreate_index()

# 检查索引状态
status = task.get_index_status()
```

## 配置说明

### ES配置

在 `src/conf/config.yaml` 中配置ES连接信息：

```yaml
elasticsearch:
  host: 'localhost'  # ES服务器地址
  port: 9200         # ES端口
  username: 'elastic' # ES用户名
  password: 'password' # ES密码
  use_ssl: false     # 是否使用SSL
  verify_certs: false # 是否验证证书
  timeout: 30        # 超时时间
  max_retries: 3     # 最大重试次数
  retry_on_timeout: true # 超时重试
  index_name: 'financial_documents' # 索引名称
  settings:
    number_of_shards: 1    # 分片数
    number_of_replicas: 0  # 副本数
```

### 索引映射

索引包含以下字段：

| 字段名 | 类型 | 说明 |
|--------|------|------|
| file_id | keyword | 文件唯一标识 |
| file_name | text | 文件名 |
| content | text | 文档内容 |
| content_type | keyword | 内容类型 |
| file_size | long | 文件大小 |
| created_at | date | 创建时间 |
| updated_at | date | 更新时间 |
| chunk_index | integer | 分块索引 |
| total_chunks | integer | 总分块数 |
| metadata | object | 元数据 |

## 高级功能

### 自定义搜索

```python
from src.dao.es import ESClient

# 直接使用ES客户端进行高级搜索
es_client = ESClient()

# 复杂查询
search_body = {
    "query": {
        "bool": {
            "must": [
                {"match": {"content": "招股说明书"}},
                {"match": {"content": "财务报表"}}
            ],
            "filter": [
                {"range": {"file_size": {"gte": 100000}}}
            ]
        }
    },
    "highlight": {
        "fields": {
            "content": {"fragment_size": 150, "number_of_fragments": 3}
        }
    },
    "sort": [{"_score": {"order": "desc"}}],
    "size": 10
}

result = es_client.client.search(index=es_client.index_name, body=search_body)
```

### 批量操作

```python
# 批量索引文档
documents = [
    {
        "file_id": "doc1",
        "file_name": "test1.txt",
        "content": "这是测试文档1",
        "content_type": "prospectus"
    },
    {
        "file_id": "doc2", 
        "file_name": "test2.txt",
        "content": "这是测试文档2",
        "content_type": "prospectus"
    }
]

es_client.bulk_index_documents(documents)
```

### 索引优化

```python
# 刷新索引
es_client.client.indices.refresh(index=es_client.index_name)

# 强制合并段
es_client.client.indices.forcemerge(index=es_client.index_name)

# 获取索引设置
settings = es_client.client.indices.get_settings(index=es_client.index_name)
```

## 性能优化

### 批量大小调整

```python
# 在 indexer.py 中调整批量大小
def _split_content_into_chunks(self, content: str, chunk_size: int = 5000):
    # 减小分块大小以提高索引速度
    pass
```

### 内存优化

```python
# 在ES配置中调整内存设置
settings:
  number_of_shards: 1
  number_of_replicas: 0
  "index.mapping.total_fields.limit": 1000
  "index.max_result_window": 10000
```

### 并发控制

```python
# 使用多线程处理大文件
import concurrent.futures

def process_files_parallel(file_list, max_workers=4):
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(task.index_single_file, file) for file in file_list]
        results = [future.result() for future in futures]
    return results
```

## 监控和维护

### 索引统计

```python
# 获取索引统计信息
stats = task.get_index_status()
print(f"文档总数: {stats['document_count']}")
print(f"索引大小: {stats['index_stats']['total']['store']['size_in_bytes']} bytes")
print(f"索引操作数: {stats['index_stats']['total']['indexing']['index_total']}")
```

### 性能监控

```python
# 监控索引性能
import time

start_time = time.time()
result = task.index_pdf_txt_files("./data")
end_time = time.time()

print(f"索引耗时: {end_time - start_time:.2f} 秒")
print(f"处理文件数: {result['processed_files']}")
print(f"平均速度: {result['processed_files'] / (end_time - start_time):.2f} 文件/秒")
```

### 错误处理

```python
# 检查失败的文件
if result['failed_files'] > 0:
    print(f"失败文件列表:")
    for file in result['failed_file_list']:
        print(f"  - {file}")
    
    # 重试失败的文件
    for file in result['failed_file_list']:
        success = task.index_single_file(file)
        if success:
            print(f"重试成功: {file}")
        else:
            print(f"重试失败: {file}")
```

## 故障排除

### 常见问题

1. **ES连接失败**
   ```bash
   # 检查ES服务状态
   curl -X GET "localhost:9200/_cluster/health?pretty"
   ```

2. **索引创建失败**
   ```python
   # 检查索引是否存在
   es_client.client.indices.exists(index=es_client.index_name)
   ```

3. **文件读取失败**
   ```python
   # 检查文件路径和权限
   import os
   os.path.exists(file_path)
   os.access(file_path, os.R_OK)
   ```

4. **内存不足**
   ```bash
   # 检查系统内存
   free -h
   
   # 调整ES内存设置
   # 修改 docker-compose.yml 中的 ES_JAVA_OPTS
   ```

### 日志分析

```python
# 启用详细日志
import logging
logging.basicConfig(level=logging.DEBUG)

# 查看ES日志
docker-compose logs elasticsearch
```

## 最佳实践

1. **定期备份索引**
2. **监控索引性能**
3. **合理设置分块大小**
4. **使用批量操作提高效率**
5. **定期清理无用数据**
6. **配置适当的超时时间**

## 扩展功能

### 自定义分析器

```python
# 在索引创建时配置自定义分析器
settings = {
    "analysis": {
        "analyzer": {
            "chinese_analyzer": {
                "type": "custom",
                "tokenizer": "standard",
                "filter": ["lowercase", "stop"]
            }
        }
    }
}
```

### 插件支持

```python
# 支持IK分词器
settings = {
    "analysis": {
        "analyzer": {
            "ik_analyzer": {
                "type": "ik_max_word"
            }
        }
    }
}
```

## 联系支持

如果遇到问题，请提供：
1. 错误日志
2. 系统环境信息
3. 配置文件内容
4. 复现步骤

更多信息请参考：[Elasticsearch官方文档](https://www.elastic.co/guide/index.html) 