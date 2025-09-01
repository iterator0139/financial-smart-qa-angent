#!/usr/bin/env python3
"""
Milvus向量服务核心使用用例
演示如何加载PKL文件，并进行向量搜索
"""

import sys
import logging
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from milvus_service.core import create_milvus_service
from milvus_service.utils import (
    generate_random_vector, 
    format_search_results, 
    validate_file_paths,
    get_default_file_paths
)

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    """核心使用用例"""
    print("🚀 Milvus向量服务核心使用用例")
    print("=" * 50)
    
    # 获取文件路径
    file_paths = get_default_file_paths()
    pkl_file = file_paths['pkl_file']
    
    # 验证文件路径
    if not validate_file_paths(pkl_file):
        print("❌ 文件路径验证失败")
        return
    
    print(f"✅ 找到pkl文件: {pkl_file}")
    
    # 创建服务
    milvus_service = create_milvus_service()
    
    try:
        # 1. 加载数据
        print("\n📥 步骤1: 加载数据")
        result = milvus_service.load_from_pkl_only(
            pkl_file=pkl_file,
            collection_name="documents"
        )
        
        if not result.get('success'):
            print(f"❌ 加载失败: {result.get('error')}")
            return
        
        print(f"✅ 成功加载 {result.get('insert_count')} 条记录")
        print(f"   向量维度: {result.get('vector_dimension')}")
        print(f"   集合名称: {result.get('collection_name')}")
        
        # 2. 向量搜索
        print("\n🔍 步骤2: 向量搜索")
        
        # 生成查询向量（实际应用中，这里应该是你的查询文本的embedding）
        query_vector = generate_random_vector(result.get('vector_dimension', 1536))
        
        # 执行搜索
        search_results = milvus_service.search_with_vector(
            "documents",
            query_vector,
            limit=3
        )
        
        if search_results:
            # 格式化结果
            formatted_results = format_search_results(search_results)
            
            print(f"✅ 找到 {len(formatted_results)} 条相关结果:")
            for i, result_item in enumerate(formatted_results, 1):
                print(f"\n结果 {i}:")
                print(f"  文档ID: {result_item['doc_id']}")
                print(f"  页码: {result_item['page_no']}")
                print(f"  相似度: {result_item['similarity']:.4f}")
                print(f"  文本: {result_item['text']}")
        else:
            print("❌ 搜索失败或没有结果")
        
        # 3. 元数据查询
        print("\n🔍 步骤3: 元数据查询")
        
        # 查询第一页的内容
        metadata_results = milvus_service.query_by_metadata(
            "documents",
            filter_expr="page_no == 1",
            limit=2
        )
        
        if metadata_results:
            print(f"✅ 第1页找到 {len(metadata_results)} 条记录:")
            for i, result_item in enumerate(metadata_results, 1):
                text = result_item.get('text', '')[:100] + "..." if len(result_item.get('text', '')) > 100 else result_item.get('text', '')
                chunk_id = result_item.get('chunk_id', 'N/A')
                
                print(f"\n记录 {i}:")
                print(f"  块ID: {chunk_id}")
                print(f"  文本: {text}")
        else:
            print("❌ 元数据查询失败或没有结果")
        
        print("\n✅ 核心使用用例完成！")
        
    except Exception as e:
        print(f"❌ 运行出错: {e}")
        logger.error(f"错误详情: {e}")
    
    finally:
        milvus_service.close()
        print("\n🔧 服务已关闭")


if __name__ == "__main__":
    main() 