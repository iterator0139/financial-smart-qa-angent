"""
Embedding搜索工具

提供基于语义相似度的文档搜索功能，供Agent使用
"""

import os
import json
from typing import List, Dict, Any, Optional
from src.utils.logger import get_logger
from src.dao.vector import get_vector_service
from src.offline.embedding.aliyun_client import AliyunEmbeddingClient
from src.offline.embedding.config_loader import ConfigLoader

log = get_logger()

# 全局embedding客户端（延迟初始化）
_embedding_client = None


def _get_embedding_client():
    """获取embedding客户端（单例模式）"""
    global _embedding_client
    if _embedding_client is None:
        try:
            # 加载embedding配置
            config_loader = ConfigLoader("src/offline/embedding")
            config = config_loader.load_config("config")
            
            # 初始化embedding客户端
            aliyun_config = config.get('api', {}).get('aliyun', {})
            _embedding_client = AliyunEmbeddingClient(
                api_key=os.getenv('QWEN_API_KEY'),
                config=aliyun_config
            )
            log.info("Embedding客户端初始化成功")
        except Exception as e:
            log.error(f"初始化embedding客户端失败: {e}")
            raise
    
    return _embedding_client


def _text_to_vector(text: str) -> List[float]:
    """将文本转换为向量"""
    try:
        client = _get_embedding_client()
        embeddings = client.get_embeddings([text])
        if embeddings and len(embeddings) > 0:
            return embeddings[0]
        else:
            raise ValueError("获取embedding失败")
    except Exception as e:
        log.error(f"文本向量化失败: {e}")
        raise


def _rerank_results(query: str, results: List[Dict[str, Any]], top_k: int = 5) -> List[Dict[str, Any]]:
    """
    对搜索结果进行重排序
    
    Args:
        query: 查询文本
        results: 搜索结果列表
        top_k: 返回的结果数量
        
    Returns:
        重排序后的结果列表
    """
    try:
        # 简单的重排序逻辑：基于距离分数排序
        # 更复杂的重排序可以考虑文本匹配度、关键词密度等
        reranked = sorted(results, key=lambda x: x.get('distance', 1.0))
        
        # 添加排序后的rank信息
        for i, result in enumerate(reranked[:top_k]):
            result['rank'] = i + 1
        
        return reranked[:top_k]
        
    except Exception as e:
        log.error(f"结果重排序失败: {e}")
        return results[:top_k]


def _format_search_results(results: List[Dict[str, Any]], query: str) -> str:
    """
    格式化搜索结果为易读的文本格式
    
    Args:
        results: 搜索结果列表
        query: 查询文本
        
    Returns:
        格式化后的结果字符串
    """
    if not results:
        return f"未找到与查询 '{query}' 相关的内容。"
    
    formatted_text = f"基于查询 '{query}' 找到 {len(results)} 个相关结果：\n\n"
    
    for i, result in enumerate(results, 1):
        # 获取基本信息
        doc_id = result.get('doc_id', 'Unknown')
        page_no = result.get('page_no', 'N/A')
        distance = result.get('distance', 0)
        similarity = 1.0 - distance if distance < 1.0 else 0.0
        text = result.get('text', '')
        
        # 保留完整文本内容，不进行截断
        formatted_text += f"【结果 {i}】\n"
        formatted_text += f"相似度: {similarity:.3f}\n"
        formatted_text += f"文档ID: {doc_id}\n"
        formatted_text += f"页码: {page_no}\n"
        formatted_text += f"内容: {text}\n"
        formatted_text += "-" * 50 + "\n\n"
    
    return formatted_text


def embedding_search(
    query: str, 
    top_k: int = 5, 
    doc_filter: Optional[str] = None,
    page_filter: Optional[tuple] = None,
    include_metadata: bool = True
) -> str:
    """
    基于语义相似度的文档搜索
    
    Args:
        query: 查询文本
        top_k: 返回结果数量，默认5个
        doc_filter: 文档ID过滤，可选
        page_filter: 页面范围过滤，格式为(start_page, end_page)，可选
        include_metadata: 是否包含详细元数据，默认True
        
    Returns:
        格式化的搜索结果文本
    """
    try:
        log.info(f"开始执行embedding搜索，查询: '{query}', top_k: {top_k}")
        
        # 检查必要的环境变量
        if not os.getenv('QWEN_API_KEY'):
            return "错误: 缺少QWEN_API_KEY环境变量，无法执行embedding搜索。"
        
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
        return formatted_result
        
    except Exception as e:
        error_msg = f"Embedding搜索失败: {str(e)}"
        log.error(error_msg)
        return error_msg


def search_by_document(doc_id: str, top_k: int = 10) -> str:
    """
    按文档ID搜索，获取指定文档的内容
    
    Args:
        doc_id: 文档ID
        top_k: 返回结果数量
        
    Returns:
        格式化的文档内容
    """
    try:
        log.info(f"搜索文档: {doc_id}")
        
        vector_service = get_vector_service()
        results = vector_service.search_by_document(doc_id=doc_id, top_k=top_k)
        
        if not results:
            return f"未找到文档ID为 '{doc_id}' 的内容。"
        
        formatted_text = f"文档 {doc_id} 的内容（共 {len(results)} 个片段）：\n\n"
        
        for i, result in enumerate(results, 1):
            page_no = result.get('page_no', 'N/A')
            text = result.get('text', '')
            
            formatted_text += f"【片段 {i}】页码: {page_no}\n"
            formatted_text += f"{text}\n"
            formatted_text += "-" * 50 + "\n\n"
        
        return formatted_text
        
    except Exception as e:
        error_msg = f"按文档搜索失败: {str(e)}"
        log.error(error_msg)
        return error_msg


def search_by_page_range(doc_id: str, start_page: int, end_page: int) -> str:
    """
    按页面范围搜索文档内容
    
    Args:
        doc_id: 文档ID
        start_page: 起始页码
        end_page: 结束页码
        
    Returns:
        格式化的页面内容
    """
    try:
        log.info(f"搜索文档 {doc_id} 第 {start_page}-{end_page} 页")
        
        vector_service = get_vector_service()
        results = vector_service.search_by_page_range(
            doc_id=doc_id,
            start_page=start_page,
            end_page=end_page
        )
        
        if not results:
            return f"未找到文档 '{doc_id}' 第 {start_page}-{end_page} 页的内容。"
        
        formatted_text = f"文档 {doc_id} 第 {start_page}-{end_page} 页的内容：\n\n"
        
        for result in results:
            page_no = result.get('page_no', 'N/A')
            text = result.get('text', '')
            
            formatted_text += f"【页码 {page_no}】\n"
            formatted_text += f"{text}\n"
            formatted_text += "-" * 50 + "\n\n"
        
        return formatted_text
        
    except Exception as e:
        error_msg = f"按页面搜索失败: {str(e)}"
        log.error(error_msg)
        return error_msg


def get_vector_database_stats() -> str:
    """
    获取向量数据库统计信息
    
    Returns:
        数据库统计信息文本
    """
    try:
        vector_service = get_vector_service()
        health_info = vector_service.health_check()
        
        if health_info['status'] == 'healthy':
            stats = health_info.get('stats', {})
            entity_count = stats.get('entity_count', {}).get('row_count', 'N/A')
            
            info_text = f"""
向量数据库状态信息：
- 状态: {health_info['status']}
- 集合名称: {health_info['collection_name']}
- 向量维度: {health_info['embedding_dimension']}
- 记录总数: {entity_count}
- 连接状态: {'正常' if health_info['is_connected'] else '异常'}
"""
            return info_text.strip()
        else:
            return f"向量数据库状态异常: {health_info.get('error', '未知错误')}"
            
    except Exception as e:
        error_msg = f"获取数据库统计信息失败: {str(e)}"
        log.error(error_msg)
        return error_msg   