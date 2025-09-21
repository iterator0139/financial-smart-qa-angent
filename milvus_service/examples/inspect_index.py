#!/usr/bin/env python3
"""
查看Milvus索引格式和结构
"""

import sys
import json
import pickle
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from milvus_service.core import create_milvus_service
from milvus_service.utils import get_default_file_paths


def inspect_pkl_format():
    """查看PKL文件的格式"""
    print("📦 查看PKL文件格式")
    print("=" * 50)
    
    file_paths = get_default_file_paths()
    pkl_file = file_paths['pkl_file']
    
    try:
        with open(pkl_file, 'rb') as f:
            data = pickle.load(f)
        
        print(f"📁 文件路径: {pkl_file}")
        print(f"📊 数据类型: {type(data)}")
        
        if isinstance(data, dict):
            print(f"🔑 字典键: {list(data.keys())}")
            print(f"📈 数据大小: {len(data)} 个键")
            
            for key, value in data.items():
                print(f"\n🔍 键 '{key}':")
                print(f"   类型: {type(value)}")
                if isinstance(value, list):
                    print(f"   长度: {len(value)}")
                    if len(value) > 0:
                        print(f"   第一个元素类型: {type(value[0])}")
                        if isinstance(value[0], list):
                            print(f"   第一个向量维度: {len(value[0])}")
                        elif isinstance(value[0], dict):
                            print(f"   第一个元素键: {list(value[0].keys())}")
                elif isinstance(value, dict):
                    print(f"   键数量: {len(value)}")
                    print(f"   键列表: {list(value.keys())}")
        
        print("\n" + "="*50)
        
    except Exception as e:
        print(f"❌ 读取PKL文件失败: {e}")


def inspect_metadata_format():
    """查看metadata文件的格式"""
    print("📋 查看Metadata文件格式")
    print("=" * 50)
    
    file_paths = get_default_file_paths()
    metadata_file = file_paths['metadata_file']
    
    try:
        with open(metadata_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        print(f"📁 文件路径: {metadata_file}")
        print(f"📊 数据类型: {type(data)}")
        
        if isinstance(data, dict):
            print(f"🔑 字典键: {list(data.keys())}")
            print(f"📈 数据大小: {len(data)} 个键")
            
            for key, value in data.items():
                print(f"\n🔍 键 '{key}':")
                print(f"   类型: {type(value)}")
                if isinstance(value, dict):
                    print(f"   键数量: {len(value)}")
                    if len(value) > 0:
                        sample_keys = list(value.keys())[:5]
                        print(f"   示例键: {sample_keys}")
                        if sample_keys:
                            sample_value = value[sample_keys[0]]
                            print(f"   示例值类型: {type(sample_value)}")
                            if isinstance(sample_value, dict):
                                print(f"   示例值键: {list(sample_value.keys())}")
                elif isinstance(value, list):
                    print(f"   长度: {len(value)}")
                    if len(value) > 0:
                        print(f"   第一个元素类型: {type(value[0])}")
                        if isinstance(value[0], dict):
                            print(f"   第一个元素键: {list(value[0].keys())}")
        
        print("\n" + "="*50)
        
    except Exception as e:
        print(f"❌ 读取metadata文件失败: {e}")


def inspect_milvus_collection():
    """查看Milvus集合的索引格式"""
    print("🗄️ 查看Milvus集合索引格式")
    print("=" * 50)
    
    # 创建服务
    milvus_service = create_milvus_service()
    
    try:
        collection_name = "documents"
        
        # 1. 获取集合信息
        print("📊 集合基本信息:")
        info = milvus_service.get_collection_info(collection_name)
        print(f"   集合名称: {info.get('collection_name')}")
        print(f"   记录数量: {info.get('record_count')}")
        print(f"   向量维度: {info.get('dimension')}")
        print(f"   集合存在: {info.get('exists')}")
        
        # 2. 查看集合schema
        print("\n📋 集合Schema:")
        try:
            schema = milvus_service.client.describe_collection(collection_name)
            print(f"   Schema: {schema}")
        except Exception as e:
            print(f"   获取Schema失败: {e}")
        
        # 3. 查看索引信息
        print("\n🔍 索引信息:")
        try:
            index_info = milvus_service.client.describe_index(collection_name)
            print(f"   索引类型: {index_info.get('index_type', 'N/A')}")
            print(f"   索引参数: {index_info.get('params', 'N/A')}")
            print(f"   索引状态: {index_info.get('state', 'N/A')}")
        except Exception as e:
            print(f"   获取索引信息失败: {e}")
        
        # 4. 查看示例数据
        print("\n📄 示例数据:")
        try:
            sample_data = milvus_service.query_by_metadata(
                collection_name,
                limit=2,
                output_fields=["text", "doc_id", "chunk_id", "page_no", "text_length"]
            )
            
            if sample_data:
                print(f"   找到 {len(sample_data)} 条示例记录:")
                for i, record in enumerate(sample_data, 1):
                    print(f"\n   记录 {i}:")
                    for key, value in record.items():
                        if key == 'text':
                            # 截断长文本
                            text_preview = value[:100] + "..." if len(value) > 100 else value
                            print(f"     {key}: {text_preview}")
                        else:
                            print(f"     {key}: {value}")
            else:
                print("   没有找到示例数据")
                
        except Exception as e:
            print(f"   获取示例数据失败: {e}")
        
        print("\n" + "="*50)
        
    except Exception as e:
        print(f"❌ 查看Milvus集合失败: {e}")
    
    finally:
        milvus_service.close()


def show_index_structure():
    """展示索引的完整结构"""
    print("🏗️ 索引结构概览")
    print("=" * 50)
    
    print("""
📁 文件结构:
├── embeddings.pkl          # 向量数据文件
│   ├── embeddings         # 向量列表 (List[List[float]])
│   └── chunks            # 文本块列表 (List[str])
│
├── metadata.json          # 元数据文件
│   ├── text_length       # 文本长度字典 {chunk_id: length}
│   └── metadata          # 元数据字典 {chunk_id: metadata_dict}
│
└── milvus_vector.db      # Milvus数据库文件
    └── documents          # 集合
        ├── id            # 主键 (int64)
        ├── vector        # 向量字段 (float32[1536])
        ├── text          # 文本字段 (varchar)
        ├── doc_id        # 文档ID (varchar)
        ├── chunk_id      # 块ID (varchar)
        ├── page_no       # 页码 (int64)
        ├── section_path  # 章节路径 (varchar)
        ├── text_length   # 文本长度 (int64)
        ├── source_pkl    # 来源文件 (varchar)
        ├── source_metadata # 来源元数据 (varchar)
        └── index         # 索引位置 (int64)
    """)
    
    print("\n🔍 索引字段说明:")
    print("""
• id: 主键，自动生成的唯一标识符
• vector: 1536维向量，用于相似度搜索
• text: 原始文本内容
• doc_id: 文档唯一标识符
• chunk_id: 文本块标识符
• page_no: 页码信息
• section_path: 章节路径
• text_length: 文本长度
• source_pkl: 来源PKL文件名
• source_metadata: 来源元数据文件名
• index: 在原始数据中的索引位置
    """)
    
    print("\n🔧 索引类型:")
    print("""
• 向量索引: 默认使用IVF_FLAT索引类型
• 主键索引: 自动创建的唯一索引
• 标量索引: 支持对doc_id、chunk_id等字段的精确查询
    """)


def main():
    """主函数"""
    print("🔍 查看Milvus索引格式")
    print("=" * 60)
    
    # 1. 查看PKL文件格式
    inspect_pkl_format()
    
    # 2. 查看metadata文件格式
    inspect_metadata_format()
    
    # 3. 查看Milvus集合格式
    inspect_milvus_collection()
    
    # 4. 展示索引结构
    show_index_structure()
    
    print("\n✅ 索引格式查看完成！")


if __name__ == "__main__":
    main() 