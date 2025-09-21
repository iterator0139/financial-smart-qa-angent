#!/usr/bin/env python3
"""
Embedding工具函数测试脚本

测试语义搜索、文档检索等工具函数
"""

import sys
import os
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from src.tools.embedding_tool import (
    embedding_search,
    search_by_document,
    search_by_page_range,
    get_vector_database_stats,
    _text_to_vector,
    get_vector_service,
    _rerank_results,
    _format_search_results
)
from src.utils.logger import get_logger

log = get_logger()


def test_embedding_search():
    """测试语义搜索功能"""
    print("\n=== 测试语义搜索 ===")
    
    test_queries = [
        "公司的财务状况如何",
        "营业收入增长情况",
        "主要产品有哪些",
        "核心客户情况"
    ]
    
    for query in test_queries:
        print(f"\n查询: '{query}'")
        print("-" * 60)
        
        try:
            result = embedding_search(query, top_k=3)
            print(result)
        except Exception as e:
            print(f"搜索失败: {e}")

def test_embedding_search_with_filter(query, top_k, doc_filter, page_filter, include_metadata):    
    # 1. 将查询文本转换为向量
    log.info("正在将查询文本转换为向量...")
    query_vector = _text_to_vector(query)
    
    # 2. 执行向量搜索
    log.info("正在执行向量搜索...")
    vector_service = get_vector_service()
    
    # 构建过滤条件
    filter_conditions = []
    if doc_filter:
        filter_conditions.append(f'doc_id == "{doc_filter}"')
    if page_filter and len(page_filter) == 2:
        start_page, end_page = page_filter
        filter_conditions.append(f'page_no >= {start_page} and page_no <= {end_page}')
    
    filter_expr = " and ".join(filter_conditions) if filter_conditions else None
    
    # 执行搜索
    results = vector_service.semantic_search(
        query_vector=query_vector,
        top_k=top_k * 2,  # 获取更多结果用于重排序
        filter_expr=filter_expr,
        output_fields=["text", "doc_id", "page_no", "chunk_id", "section_path", "sha1"] if include_metadata 
                        else ["text", "doc_id", "page_no"]
    )
    # 3. 对结果进行重排序
    log.info(f"获得 {len(results)} 个搜索结果，正在重排序...")
    reranked_results = _rerank_results(query, results, top_k)
    
    # 4. 格式化返回结果
    formatted_result = _format_search_results(reranked_results, query)
    
    log.info(f"Embedding搜索完成，返回 {len(reranked_results)} 个结果")

    print(results)



def test_document_search():
    """测试按文档搜索功能"""
    print("\n=== 测试按文档搜索 ===")
    
    # 使用已知的文档ID
    doc_id = "03c625c108ac0137f413dfd4136adb55c74b3805"
    
    try:
        result = search_by_document(doc_id, top_k=3)
        print(result)
    except Exception as e:
        print(f"文档搜索失败: {e}")


def test_page_range_search():
    """测试页面范围搜索功能"""
    print("\n=== 测试页面范围搜索 ===")
    
    # 使用已知的文档ID和页面范围
    doc_id = "03c625c108ac0137f413dfd4136adb55c74b3805"
    start_page = 1
    end_page = 3
    
    try:
        result = search_by_page_range(doc_id, start_page, end_page)
        print(result)
    except Exception as e:
        print(f"页面搜索失败: {e}")


def test_filtered_search():
    """测试带过滤条件的搜索"""
    print("\n=== 测试带过滤条件的搜索 ===")
    
    query = "财务报表"
    doc_id = "03c625c108ac0137f413dfd4136adb55c74b3805"
    
    try:
        # 在特定文档中搜索
        result = embedding_search(
            query=query,
            top_k=3,
            doc_filter=doc_id
        )
        print(f"在文档 {doc_id} 中搜索 '{query}':")
        print(result)
        
        # 在特定页面范围搜索
        result = embedding_search(
            query=query,
            top_k=3,
            page_filter=(1, 10)
        )
        print(f"\n在第1-10页搜索 '{query}':")
        print(result)
        
    except Exception as e:
        print(f"过滤搜索失败: {e}")


def test_database_stats():
    """测试数据库统计信息"""
    print("\n=== 测试数据库统计信息 ===")
    
    try:
        result = get_vector_database_stats()
        print(result)
    except Exception as e:
        print(f"获取统计信息失败: {e}")


def test_simple_search():
    """测试简单搜索功能"""
    print("\n=== 测试简单搜索 ===")
    
    try:
        # 测试一个简单查询
        query = "财务"
        print(f"搜索: '{query}'")
        result = embedding_search(query, top_k=2)
        print(result)
        
    except Exception as e:
        print(f"简单搜索失败: {e}")


def main():
    """主测试函数"""
    print("=== Embedding工具函数测试 ===")
    
    # 确保环境变量设置
    if not os.getenv('QWEN_API_KEY'):
        print("错误: 请设置环境变量 QWEN_API_KEY")
        return False
    
    # 执行各项测试
    try:
        # # 先测试基础功能
        # test_database_stats()
        # test_document_search()
        # test_page_range_search()
        
        # # 再测试搜索功能
        # test_simple_search()
        # test_embedding_search()
        # test_filtered_search()
        query = "2014年大连派思燃气系统股份有限公司经营业绩下降的主要原因是什么？"
        top_k = 5
        doc_filter = "b8f5c3a1e4d7f9e2a0b8c6d5e4f3a2b1c0d9e8f7"
        include_metadata = True
        test_embedding_search_with_filter(query, top_k, doc_filter, page_filter=None, include_metadata=include_metadata)
        
        print("\n=== 所有测试完成 ===")
        return True
        
    except Exception as e:
        print(f"测试过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 