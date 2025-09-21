#!/usr/bin/env python3
"""
分析PKL文件和Metadata文件的关系
回答：PKL文件是否已经包含metadata，是否还需要单独的metadata文件
"""

import sys
import json
import pickle
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from milvus_service.utils import get_default_file_paths


def analyze_data_structure():
    """分析数据结构"""
    print("🔍 分析PKL文件和Metadata文件的关系")
    print("=" * 60)
    
    file_paths = get_default_file_paths()
    pkl_file = file_paths['pkl_file']
    metadata_file = file_paths['metadata_file']
    
    # 加载PKL文件
    with open(pkl_file, 'rb') as f:
        pkl_data = pickle.load(f)
    
    # 加载metadata文件
    with open(metadata_file, 'r', encoding='utf-8') as f:
        metadata_data = json.load(f)
    
    print("📦 PKL文件分析:")
    print(f"   文件路径: {pkl_file}")
    print(f"   包含键: {list(pkl_data.keys())}")
    
    if 'chunks' in pkl_data:
        chunks = pkl_data['chunks']
        print(f"   chunks数量: {len(chunks)}")
        
        if chunks:
            first_chunk = chunks[0]
            print(f"   第一个chunk类型: {type(first_chunk)}")
            print(f"   第一个chunk键: {list(first_chunk.keys())}")
            
            if 'metadata' in first_chunk:
                pkl_metadata = first_chunk['metadata']
                print(f"   PKL中的metadata: {pkl_metadata}")
    
    print("\n📋 Metadata文件分析:")
    print(f"   文件路径: {metadata_file}")
    print(f"   数据类型: {type(metadata_data)}")
    print(f"   记录数量: {len(metadata_data)}")
    
    if metadata_data:
        first_metadata = metadata_data[0]
        print(f"   第一条记录: {first_metadata}")
    
    print("\n" + "="*60)


def compare_metadata_content():
    """比较PKL和Metadata文件中的metadata内容"""
    print("🔍 比较PKL和Metadata文件中的metadata内容")
    print("=" * 60)
    
    file_paths = get_default_file_paths()
    pkl_file = file_paths['pkl_file']
    metadata_file = file_paths['metadata_file']
    
    # 加载数据
    with open(pkl_file, 'rb') as f:
        pkl_data = pickle.load(f)
    
    with open(metadata_file, 'r', encoding='utf-8') as f:
        metadata_data = json.load(f)
    
    print("📊 内容比较:")
    
    # 比较前3条记录
    for i in range(min(3, len(pkl_data['chunks']), len(metadata_data))):
        print(f"\n记录 {i+1}:")
        
        # PKL中的metadata
        pkl_chunk = pkl_data['chunks'][i]
        pkl_metadata = pkl_chunk.get('metadata', {})
        print(f"  PKL metadata: {pkl_metadata}")
        
        # Metadata文件中的metadata
        metadata_record = metadata_data[i]
        metadata_file_metadata = metadata_record.get('metadata', {})
        print(f"  Metadata文件: {metadata_file_metadata}")
        
        # 比较是否相同
        if pkl_metadata == metadata_file_metadata:
            print(f"  ✅ 内容相同")
        else:
            print(f"  ❌ 内容不同")
    
    print("\n" + "="*60)


def analyze_current_loading_logic():
    """分析当前的加载逻辑"""
    print("🔍 分析当前的加载逻辑")
    print("=" * 60)
    
    print("""
📋 当前加载逻辑分析:

1. 📦 PKL文件结构:
   {
     "embeddings": [向量列表],
     "chunks": [
       {
         "text": "文本内容",
         "metadata": {
           "doc_id": "...",
           "chunk_id": "...",
           "page_no": 1,
           "chunk_idx": 0,
           "section_path": [],
           "sha1": "..."
         }
       }
     ]
   }

2. 📋 Metadata文件结构:
   [
     {
       "text_length": 453,
       "metadata": {
         "doc_id": "...",
         "chunk_id": "...", 
         "page_no": 1,
         "chunk_idx": 0,
         "section_path": [],
         "sha1": "..."
       }
     }
   ]

3. 🔄 当前加载逻辑:
   - 从PKL文件读取embeddings和chunks
   - 从Metadata文件读取metadata_list
   - 将两者zip合并: zip(embeddings, chunks, metadata_list)
   - 从chunk中提取text
   - 从metadata_info中提取metadata
   - 合并所有元数据并插入Milvus

4. ❓ 问题分析:
   - PKL文件中的chunks已经包含了完整的metadata
   - Metadata文件中的metadata与PKL中的metadata基本相同
   - 当前逻辑需要两个文件，但实际上PKL文件已经足够
    """)
    
    print("\n" + "="*60)


def propose_simplified_loading():
    """提出简化的加载方案"""
    print("💡 提出简化的加载方案")
    print("=" * 60)
    
    print("""
🚀 简化方案:

方案1: 仅使用PKL文件 (推荐)
   ✅ 优点:
   - 只需要一个文件
   - 数据完整性更好
   - 减少文件依赖
   - 避免数据不一致问题
   
   📋 新的加载逻辑:
   ```python
   def load_from_pkl_only(self, pkl_file: str, collection_name: str = "documents"):
       # 加载PKL文件
       with open(pkl_file, 'rb') as f:
           pkl_data = pickle.load(f)
       
       embeddings = pkl_data['embeddings']
       chunks = pkl_data['chunks']
       
       # 准备数据
       data = []
       for i, (embedding, chunk) in enumerate(zip(embeddings, chunks)):
           text = chunk.get('text', '')
           metadata = chunk.get('metadata', {})
           
           item = {
               'id': i,
               'vector': embedding,
               'text': text,
               **metadata,
               'source_pkl': pkl_file,
               'index': i
           }
           data.append(item)
       
       # 插入数据
       return self.client.insert(collection_name, data)
   ```

方案2: 保持当前双文件结构
   ✅ 优点:
   - 向后兼容
   - 可以添加额外的metadata字段
   
   ❌ 缺点:
   - 需要维护两个文件
   - 可能出现数据不一致
   - 文件管理复杂
    """)
    
    print("\n" + "="*60)


def show_recommendation():
    """给出建议"""
    print("🎯 建议")
    print("=" * 60)
    
    print("""
📋 最终建议:

1. 🎯 推荐方案: 仅使用PKL文件
   - PKL文件已经包含了完整的metadata信息
   - 不需要单独的metadata文件
   - 简化文件管理和数据加载逻辑
   - 避免数据不一致问题

2. 🔧 实施步骤:
   a) 修改load_from_pkl_and_metadata方法
   b) 重命名为load_from_pkl_only
   c) 移除metadata_file参数
   d) 直接从chunks中提取metadata
   e) 更新所有调用此方法的地方

3. 📁 文件结构简化:
   当前:
   ├── embeddings.pkl
   ├── metadata.json
   └── milvus_vector.db
   
   简化后:
   ├── embeddings.pkl  (包含所有必要信息)
   └── milvus_vector.db

4. 💡 额外好处:
   - 减少50%的文件数量
   - 简化部署和备份
   - 降低数据不一致风险
   - 提高加载效率
    """)
    
    print("\n" + "="*60)


def main():
    """主函数"""
    # 1. 分析数据结构
    analyze_data_structure()
    
    # 2. 比较metadata内容
    compare_metadata_content()
    
    # 3. 分析当前加载逻辑
    analyze_current_loading_logic()
    
    # 4. 提出简化方案
    propose_simplified_loading()
    
    # 5. 给出建议
    show_recommendation()
    
    print("\n✅ 分析完成！")


if __name__ == "__main__":
    main() 