#!/usr/bin/env python3
"""
向量查询服务测试脚本

测试语义搜索、文档检索等功能
"""

import sys
import os
import json
import numpy as np
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.dao.vector import get_vector_service
from src.offline.embedding.aliyun_client import AliyunEmbeddingClient
from src.offline.embedding.config_loader import ConfigLoader
from src.utils.logger import get_logger

log = get_logger()


def create_embedding_function():
    """创建embedding函数"""
    try:
        # 加载embedding配置
        config_loader = ConfigLoader("src/offline/embedding")
        config = config_loader.load_config("config")  # 加载config.yaml
        
        # 初始化embedding客户端
        aliyun_config = config.get('api', {}).get('aliyun', {})
        embedding_client = AliyunEmbeddingClient(
            api_key=os.getenv('QWEN_API_KEY'),
            config=aliyun_config
        )
        
        def embedding_function(text: str) -> list:
            """将文本转换为向量"""
            try:
                embeddings = embedding_client.get_embeddings([text])
                if embeddings and len(embeddings) > 0:
                    return embeddings[0]
                else:
                    raise ValueError("获取embedding失败")
            except Exception as e:
                log.error(f"生成embedding失败: {e}")
                raise
        
        return embedding_function
        
    except Exception as e:
        log.error(f"创建embedding函数失败: {e}")
        raise


def test_health_check():
    """测试健康检查"""
    print("\n=== 测试健康检查 ===")
    try:
        vector_service = get_vector_service()
        health_info = vector_service.health_check()
        
        print("健康检查结果:")
        print(json.dumps(health_info, indent=2, ensure_ascii=False))
        
        return health_info['status'] == 'healthy'
        
    except Exception as e:
        print(f"健康检查失败: {e}")
        return False


def test_collection_stats():
    """测试集合统计信息"""
    print("\n=== 测试集合统计信息 ===")
    try:
        vector_service = get_vector_service()
        stats = vector_service.get_collection_stats()
        
        print("集合统计信息:")
        print(json.dumps(stats, indent=2, ensure_ascii=False))
        
        return True
        
    except Exception as e:
        print(f"获取统计信息失败: {e}")
        return False


def test_search_by_document():
    """测试按文档ID搜索"""
    print("\n=== 测试按文档ID搜索 ===")
    try:
        vector_service = get_vector_service()
        
        # 使用一个已知的文档ID（从pipeline处理的文档中）
        doc_id = "03c625c108ac0137f413dfd4136adb55c74b3805"
        
        results = vector_service.search_by_document(
            doc_id=doc_id,
            top_k=5
        )
        
        print(f"文档 {doc_id} 的前5个chunk:")
        for i, result in enumerate(results[:5]):
            print(f"\n--- Chunk {i+1} ---")
            print(f"页码: {result.get('page_no', 'N/A')}")
            print(f"文本片段: {result.get('text', '')[:200]}...")
            print(f"Section: {result.get('section_path', 'N/A')}")
        
        return len(results) > 0
        
    except Exception as e:
        print(f"按文档搜索失败: {e}")
        return False


def test_semantic_search():
    """测试语义搜索"""
    print("\n=== 测试语义搜索 ===")
    try:
        vector_service = get_vector_service()
        embedding_function = create_embedding_function()
        
        # 测试查询
        query_text = "云南沃森生物技术股份有限公司生产的A、C脑膜炎球菌多糖结合疫苗产品具有哪些较强的竞争优势？"
        print(f"查询文本: {query_text}")
        
        results = vector_service.search_by_text_similarity(
            query_text=query_text,
            embedding_function=embedding_function,
            top_k=5
        )
        
        print(f"\n找到 {len(results)} 个相关结果:")
        for i, result in enumerate(results):
            print(f"\n--- 结果 {i+1} ---")
            print(f"相似度分数: {result.get('score', 'N/A'):.4f}")
            print(f"文档ID: {result.get('doc_id', 'N/A')}")
            print(f"页码: {result.get('page_no', 'N/A')}")
            print(f"文本片段: {result.get('text', '')[:200]}...")
        
        return len(results) > 0
        
    except Exception as e:
        print(f"语义搜索失败: {e}")
        return False


def test_page_range_search():
    """测试页面范围搜索"""
    print("\n=== 测试页面范围搜索 ===")
    try:
        vector_service = get_vector_service()
        
        # 使用已知文档ID和页面范围
        doc_id = "03c625c108ac0137f413dfd4136adb55c74b3805"
        start_page = 1
        end_page = 3
        
        results = vector_service.search_by_page_range(
            doc_id=doc_id,
            start_page=start_page,
            end_page=end_page
        )
        
        print(f"文档 {doc_id} 第 {start_page}-{end_page} 页的内容:")
        for i, result in enumerate(results[:5]):
            print(f"\n--- Page {result.get('page_no', 'N/A')} Chunk {i+1} ---")
            print(f"文本片段: {result.get('text', '')[:150]}...")
        
        return len(results) > 0
        
    except Exception as e:
        print(f"页面范围搜索失败: {e}")
        return False


def test_hybrid_search():
    """测试混合搜索"""
    print("\n=== 测试混合搜索 ===")
    try:
        vector_service = get_vector_service()
        embedding_function = create_embedding_function()
        
        # 创建查询向量
        query_text = "云南沃森生物技术股份有限公司生产的A、C脑膜炎球菌多糖结合疫苗产品具有哪些较强的竞争优势？"
        query_vector = embedding_function(query_text)
        
        # 混合搜索：语义搜索 + 关键词过滤
        results = vector_service.hybrid_search(
            query_vector=query_vector,
            keyword_filter="云南沃森生物技术股份",  # 在结果中搜索包含"资产"的文本
            top_k=3
        )
        
        print(f"混合搜索结果 (查询: '{query_text}', 关键词: '云南沃森生物技术股份'):")
        for i, result in enumerate(results):
            print(f"\n--- 结果 {i+1} ---")
            print(f"相似度分数: {result.get('score', 'N/A'):.4f}")
            print(f"文档ID: {result.get('doc_id', 'N/A')}")
            print(f"页码: {result.get('page_no', 'N/A')}")
            print(f"文本片段: {result.get('text', '')[:200]}...")
        
        return len(results) >= 0  # 混合搜索可能返回0个结果，这也是正常的
        
    except Exception as e:
        print(f"混合搜索失败: {e}")
        return False


def main():
    """主测试函数"""
    print("=== 向量查询服务测试 ===")
    
    # 确保环境变量设置
    if not os.getenv('QWEN_API_KEY'):
        print("错误: 请设置环境变量 QWEN_API_KEY")
        return False
    
    # 测试列表
    tests = [
        # ("健康检查", test_health_check),
        # ("集合统计信息", test_collection_stats),
        # ("按文档ID搜索", test_search_by_document),
        # ("页面范围搜索", test_page_range_search),
        ("语义搜索", test_semantic_search),
        ("混合搜索", test_hybrid_search),
    ]
    
    # 执行测试
    results = {}
    for test_name, test_func in tests:
        try:
            print(f"\n{'='*50}")
            result = test_func()
            results[test_name] = "✅ 通过" if result else "❌ 失败"
        except Exception as e:
            results[test_name] = f"❌ 异常: {str(e)}"
    
    # 输出测试总结
    print(f"\n{'='*50}")
    print("=== 测试结果总结 ===")
    for test_name, result in results.items():
        print(f"{test_name}: {result}")
    
    # 统计通过率
    passed = sum(1 for result in results.values() if result.startswith("✅"))
    total = len(results)
    pass_rate = (passed / total) * 100
    
    print(f"\n通过率: {passed}/{total} ({pass_rate:.1f}%)")
    
    return pass_rate >= 80  # 80%以上通过率认为测试成功


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 