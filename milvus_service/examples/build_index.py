#!/usr/bin/env python3
"""
构建Milvus向量索引示例
演示如何加载标准命名的文件并构建索引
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


def build_index():
    """构建向量索引"""
    print("🔧 构建Milvus向量索引")
    print("=" * 50)
    
    # 获取标准文件路径
    file_paths = get_default_file_paths()
    pkl_file = file_paths['pkl_file']
    
    print(f"📁 使用标准文件路径:")
    print(f"   pkl文件: {pkl_file}")
    print(f"   db文件: {file_paths['db_file']}")
    
    # 验证文件路径
    if not validate_file_paths(pkl_file):
        print("❌ 文件路径验证失败")
        return False
    
    # 创建服务
    milvus_service = create_milvus_service()
    
    try:
        # 1. 加载数据并构建索引
        print("\n📥 步骤1: 加载数据并构建索引")
        result = milvus_service.load_from_pkl_only(
            pkl_file=pkl_file,
            collection_name="documents"
        )
        
        if not result.get('success'):
            print(f"❌ 索引构建失败: {result.get('error')}")
            return False
        
        print(f"✅ 索引构建成功!")
        print(f"   插入记录数: {result.get('insert_count')}")
        print(f"   向量维度: {result.get('vector_dimension')}")
        print(f"   集合名称: {result.get('collection_name')}")
        
        # 2. 验证索引
        print("\n🔍 步骤2: 验证索引")
        
        # 获取集合信息
        info = milvus_service.get_collection_info("documents")
        print(f"   集合信息: {info}")
        
        # 3. 测试搜索
        print("\n🔍 步骤3: 测试向量搜索")
        
        # 生成测试查询向量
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
            
            print(f"✅ 搜索测试成功，找到 {len(formatted_results)} 条结果:")
            for i, result_item in enumerate(formatted_results, 1):
                print(f"\n结果 {i}:")
                print(f"  文档ID: {result_item['doc_id']}")
                print(f"  页码: {result_item['page_no']}")
                print(f"  相似度: {result_item['similarity']:.4f}")
                print(f"  文本: {result_item['text']}")
        else:
            print("❌ 搜索测试失败")
            return False
        
        # 4. 测试元数据查询
        print("\n🔍 步骤4: 测试元数据查询")
        
        # 查询第一页的内容
        metadata_results = milvus_service.query_by_metadata(
            "documents",
            filter_expr="page_no == 1",
            limit=2
        )
        
        if metadata_results:
            print(f"✅ 元数据查询成功，找到 {len(metadata_results)} 条记录:")
            for i, result_item in enumerate(metadata_results, 1):
                text = result_item.get('text', '')[:100] + "..." if len(result_item.get('text', '')) > 100 else result_item.get('text', '')
                chunk_id = result_item.get('chunk_id', 'N/A')
                
                print(f"\n记录 {i}:")
                print(f"  块ID: {chunk_id}")
                print(f"  文本: {text}")
        else:
            print("❌ 元数据查询失败")
            return False
        
        print("\n✅ 索引构建和验证完成！")
        print("\n💡 现在你可以:")
        print("1. 替换 data/ 目录下的文件")
        print("2. 重新运行此脚本构建新索引")
        print("3. 使用向量搜索和元数据查询功能")
        
        return True
        
    except Exception as e:
        print(f"❌ 索引构建过程中出现错误: {e}")
        logger.error(f"错误详情: {e}")
        return False
    
    finally:
        # 清理资源
        milvus_service.close()
        print("\n🔧 服务已关闭")


if __name__ == "__main__":
    success = build_index()
    if success:
        print("\n🎉 索引构建成功！")
    else:
        print("\n❌ 索引构建失败！") 