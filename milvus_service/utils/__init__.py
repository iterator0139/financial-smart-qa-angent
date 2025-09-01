"""
Milvus服务工具函数
"""

import os
import logging
from typing import List, Dict, Any, Optional
import random

logger = logging.getLogger(__name__)


def generate_random_vector(dimension: int = 1536) -> List[float]:
    """
    生成随机向量用于测试
    
    Args:
        dimension: 向量维度
        
    Returns:
        List[float]: 随机向量
    """
    return [random.uniform(-1, 1) for _ in range(dimension)]


def format_search_results(results: List[Dict[str, Any]], max_text_length: int = 150) -> List[Dict[str, Any]]:
    """
    格式化搜索结果
    
    Args:
        results: 搜索结果列表
        max_text_length: 最大文本长度
        
    Returns:
        List[Dict[str, Any]]: 格式化后的结果
    """
    formatted_results = []
    
    for result in results:
        entity = result.get('entity', {})
        distance = result.get('distance', 0)
        
        # 截断文本
        text = entity.get('text', '')
        if len(text) > max_text_length:
            text = text[:max_text_length] + "..."
        
        formatted_result = {
            'text': text,
            'doc_id': entity.get('doc_id', 'N/A'),
            'chunk_id': entity.get('chunk_id', 'N/A'),
            'page_no': entity.get('page_no', 'N/A'),
            'section_path': entity.get('section_path', []),
            'distance': distance,
            'similarity': 1 - distance  # 相似度 = 1 - 距离
        }
        
        formatted_results.append(formatted_result)
    
    return formatted_results


def validate_file_paths(pkl_file: str) -> bool:
    """
    验证文件路径是否存在
    
    Args:
        pkl_file: PKL文件路径
        
    Returns:
        bool: 文件是否存在
    """
    if not os.path.exists(pkl_file):
        logger.error(f"PKL文件不存在: {pkl_file}")
        return False
    
    return True


def get_default_file_paths() -> Dict[str, str]:
    """
    获取默认文件路径
    
    Returns:
        Dict[str, str]: 文件路径字典
    """
    return {
        'pkl_file': "milvus_service/data/embeddings.pkl",
        'db_file': "milvus_service/data/milvus_vector.db"
    } 