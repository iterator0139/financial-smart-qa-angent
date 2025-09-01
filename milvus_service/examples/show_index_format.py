#!/usr/bin/env python3
"""
查看索引的详细内容和格式示例
"""

import sys
import json
import pickle
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from milvus_service.utils import get_default_file_paths


def show_pkl_content_example():
    """显示PKL文件的具体内容示例"""
    print("📦 PKL文件内容示例")
    print("=" * 50)
    
    file_paths = get_default_file_paths()
    pkl_file = file_paths['pkl_file']
    
    try:
        with open(pkl_file, 'rb') as f:
            data = pickle.load(f)
        
        print(f"📁 文件: {pkl_file}")
        print(f"📊 总大小: {len(data)} 个键")
        
        # 显示embeddings示例
        if 'embeddings' in data:
            embeddings = data['embeddings']
            print(f"\n🔢 embeddings:")
            print(f"   类型: {type(embeddings)}")
            print(f"   数量: {len(embeddings)} 个向量")
            print(f"   维度: {len(embeddings[0])} (每个向量)")
            print(f"   示例向量前5个值: {embeddings[0][:5]}")
        
        # 显示chunks示例
        if 'chunks' in data:
            chunks = data['chunks']
            print(f"\n📝 chunks:")
            print(f"   类型: {type(chunks)}")
            print(f"   数量: {len(chunks)} 个文本块")
            print(f"   第一个chunk类型: {type(chunks[0])}")
            
            if chunks and isinstance(chunks[0], dict):
                first_chunk = chunks[0]
                print(f"   第一个chunk键: {list(first_chunk.keys())}")
                if 'text' in first_chunk:
                    text = first_chunk['text']
                    preview = text[:100] + "..." if len(text) > 100 else text
                    print(f"   第一个chunk文本预览: {preview}")
                if 'metadata' in first_chunk:
                    print(f"   第一个chunk元数据: {first_chunk['metadata']}")
        
        # 显示其他信息
        if 'timestamp' in data:
            print(f"\n⏰ timestamp: {data['timestamp']}")
        
        if 'config' in data:
            print(f"\n⚙️ config:")
            config = data['config']
            for key, value in config.items():
                print(f"   {key}: {value}")
        
        print("\n" + "="*50)
        
    except Exception as e:
        print(f"❌ 读取PKL文件失败: {e}")


def show_metadata_content_example():
    """显示metadata文件的具体内容示例"""
    print("📋 Metadata文件内容示例")
    print("=" * 50)
    
    file_paths = get_default_file_paths()
    metadata_file = file_paths['metadata_file']
    
    try:
        with open(metadata_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        print(f"📁 文件: {metadata_file}")
        print(f"📊 数据类型: {type(data)}")
        
        if isinstance(data, list):
            print(f"   数量: {len(data)} 条记录")
            if len(data) > 0:
                print(f"   第一条记录类型: {type(data[0])}")
                if isinstance(data[0], dict):
                    first_record = data[0]
                    print(f"   第一条记录键: {list(first_record.keys())}")
                    print(f"   第一条记录内容:")
                    for key, value in first_record.items():
                        if isinstance(value, str) and len(value) > 100:
                            preview = value[:100] + "..."
                            print(f"     {key}: {preview}")
                        else:
                            print(f"     {key}: {value}")
        
        elif isinstance(data, dict):
            print(f"   键数量: {len(data)}")
            for key, value in data.items():
                print(f"\n🔍 键 '{key}':")
                if isinstance(value, dict):
                    print(f"   类型: 字典，包含 {len(value)} 个条目")
                    if len(value) > 0:
                        sample_key = list(value.keys())[0]
                        sample_value = value[sample_key]
                        print(f"   示例条目 '{sample_key}': {sample_value}")
                elif isinstance(value, list):
                    print(f"   类型: 列表，包含 {len(value)} 个元素")
                    if len(value) > 0:
                        print(f"   第一个元素: {value[0]}")
        
        print("\n" + "="*50)
        
    except Exception as e:
        print(f"❌ 读取metadata文件失败: {e}")


def show_milvus_schema_details():
    """显示Milvus集合的详细schema"""
    print("🗄️ Milvus集合Schema详情")
    print("=" * 50)
    
    try:
        from milvus_service.core import create_milvus_service
        
        milvus_service = create_milvus_service()
        collection_name = "documents"
        
        # 获取schema
        schema = milvus_service.client.describe_collection(collection_name)
        
        print(f"📋 集合名称: {schema['collection_name']}")
        print(f"🔧 自动ID: {schema['auto_id']}")
        print(f"📊 分片数: {schema['num_shards']}")
        print(f"📝 描述: {schema['description']}")
        
        print(f"\n🏗️ 字段定义:")
        for field in schema['fields']:
            print(f"\n   字段: {field['name']}")
            print(f"     字段ID: {field['field_id']}")
            print(f"     类型: {field['type']}")
            print(f"     是否主键: {field['is_primary']}")
            print(f"     描述: {field['description']}")
            if field['params']:
                print(f"     参数: {field['params']}")
        
        print(f"\n📈 集合属性:")
        print(f"   一致性级别: {schema['consistency_level']}")
        print(f"   分区数: {schema['num_partitions']}")
        print(f"   动态字段: {schema['enable_dynamic_field']}")
        
        milvus_service.close()
        
    except Exception as e:
        print(f"❌ 获取Milvus schema失败: {e}")
    
    print("\n" + "="*50)


def show_index_format_summary():
    """显示索引格式总结"""
    print("📋 索引格式总结")
    print("=" * 50)
    
    print("""
🔍 索引格式详解:

1. 📦 PKL文件格式 (embeddings.pkl):
   {
     "embeddings": [
       [0.123, 0.456, 0.789, ...],  # 1536维向量
       [0.234, 0.567, 0.890, ...],  # 1536维向量
       ...
     ],
     "chunks": [
       {
         "text": "原始文本内容...",
         "metadata": {
           "doc_id": "文档ID",
           "chunk_id": "块ID", 
           "page_no": 页码,
           "section_path": "章节路径"
         }
       },
       ...
     ],
     "timestamp": "2025-08-20 17:28:21",
     "config": {
       "api": "配置信息",
       "embedding": "嵌入配置",
       "logging": "日志配置", 
       "data": "数据配置"
     }
   }

2. 📋 Metadata文件格式 (metadata.json):
   [
     {
       "chunk_id": "chunk_000001",
       "doc_id": "文档ID",
       "page_no": 1,
       "section_path": "章节路径",
       "text_length": 453,
       "metadata": {
         "其他元数据字段": "值"
       }
     },
     ...
   ]

3. 🗄️ Milvus数据库格式 (milvus_vector.db):
   集合: documents
   {
     "id": 0,                    # 主键 (int64)
     "vector": [0.123, ...],     # 向量 (float32[1536])
     "text": "文本内容",          # 文本 (varchar)
     "doc_id": "文档ID",         # 文档ID (varchar)
     "chunk_id": "块ID",         # 块ID (varchar)
     "page_no": 1,               # 页码 (int64)
     "section_path": "路径",      # 章节路径 (varchar)
     "text_length": 453,         # 文本长度 (int64)
     "source_pkl": "文件名",      # 来源文件 (varchar)
     "source_metadata": "文件名", # 来源元数据 (varchar)
     "index": 0                  # 索引位置 (int64)
   }
    """)
    
    print("\n🔧 索引类型和用途:")
    print("""
• 向量索引: 用于相似度搜索，支持余弦相似度、欧几里得距离等
• 主键索引: 用于唯一标识和快速查找
• 标量索引: 用于精确查询和过滤
• 复合索引: 支持多字段组合查询
    """)
    
    print("\n💡 使用场景:")
    print("""
• 语义搜索: 通过向量相似度找到相关内容
• 文档检索: 通过doc_id、page_no等字段精确查找
• 内容过滤: 通过section_path、text_length等字段过滤
• 批量操作: 通过index字段进行批量处理
    """)


def main():
    """主函数"""
    print("🔍 查看索引详细格式")
    print("=" * 60)
    
    # 1. 查看PKL文件内容示例
    show_pkl_content_example()
    
    # 2. 查看metadata文件内容示例
    show_metadata_content_example()
    
    # 3. 查看Milvus schema详情
    show_milvus_schema_details()
    
    # 4. 显示索引格式总结
    show_index_format_summary()
    
    print("\n✅ 索引格式查看完成！")


if __name__ == "__main__":
    main() 