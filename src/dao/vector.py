"""
向量查询数据服务

提供基于Milvus的向量相似度搜索、文档检索和相关的查询功能
"""

import json
import logging
from typing import List, Dict, Any, Optional, Union, Tuple
from pathlib import Path
import numpy as np
from pymilvus import Collection, connections, utility
from src.config import ConfigManager
from src.utils.logger import get_logger
from milvus_service.core import MilvusVectorService

log = get_logger()


class VectorQueryService:
    """向量查询服务，提供语义搜索和文档检索功能"""
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """初始化向量查询服务（单例模式）"""
        if not hasattr(self, '_initialized'):
            self.config_manager = ConfigManager()
            self.milvus_service = None
            self.collection_name = None
            self.embedding_dimension = None
            self._init_connection()
            self._initialized = True
    
    def _init_connection(self):
        """初始化Milvus连接"""
        try:
            # 从配置获取Milvus配置，如果没有配置则使用默认值
            milvus_config = {
                'db_path': self.config_manager.get('milvus.db_path', 'milvus_service/data/milvus_vector.db'),
                'collection_name': self.config_manager.get('milvus.collection_name', 'financial_documents'),
                'dimension': self.config_manager.get_int('milvus.dimension', 1536)
            }
            
            self.collection_name = milvus_config['collection_name']
            self.embedding_dimension = milvus_config['dimension']
            
            # 初始化Milvus服务
            self.milvus_service = MilvusVectorService(
                db_path=milvus_config['db_path'],
                dimension=milvus_config['dimension']
            )
            
            # 确保集合存在
            if not self.milvus_service.ensure_collection_exists(
                self.collection_name,
                milvus_config['dimension']
            ):
                log.warning(f"集合 {self.collection_name} 不存在，将在第一次查询时创建")
            
            log.info(f"向量查询服务初始化成功，集合: {self.collection_name}")
            
        except Exception as e:
            log.error(f"初始化向量查询服务失败: {str(e)}")
            raise
    
    def semantic_search(
        self,
        query_vector: Union[List[float], np.ndarray],
        top_k: int = 10,
        search_params: Optional[Dict[str, Any]] = None,
        filter_expr: Optional[str] = None,
        output_fields: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        语义搜索：基于查询向量找到最相似的文档片段
        
        Args:
            query_vector: 查询向量
            top_k: 返回结果数量
            search_params: 搜索参数
            filter_expr: 过滤表达式
            output_fields: 返回字段列表
            
        Returns:
            搜索结果列表，每个结果包含文档内容和相似度分数
        """
        try:
            if output_fields is None:
                output_fields = ["id", "doc_id", "text", "page_no", "chunk_id", "section_path"]
            
            # 确保查询向量是正确的格式
            if isinstance(query_vector, np.ndarray):
                query_vector = query_vector.tolist()
            
            if len(query_vector) != self.embedding_dimension:
                raise ValueError(f"查询向量维度不匹配: 期望{self.embedding_dimension}, 实际{len(query_vector)}")
            
            # 执行向量搜索
            if filter_expr:
                # 使用支持过滤的搜索方法
                results = self.milvus_service.search_with_filter(
                    collection_name=self.collection_name,
                    query_vector=query_vector,
                    filter_expr=filter_expr,
                    limit=top_k,
                    output_fields=output_fields
                )
            else:
                # 使用普通搜索方法
                results = self.milvus_service.search_with_vector(
                    collection_name=self.collection_name,
                    query_vector=query_vector,
                    limit=top_k,
                    output_fields=output_fields
                )
            
            # 格式化搜索结果
            formatted_results = []
            if results and len(results) > 0:
                for hit in results:  # search_with_vector直接返回结果列表
                    # 使用distance作为相似度分数
                    distance = float(hit.get('distance', 0))
                    result_item = {
                        'id': hit.get('id'),
                        'score':    distance, 
                        'distance': distance    
                    }
                    
                    for field in hit.fields:
                        if field in output_fields:
                            result_item[field] =  hit.fields[field]
                    
                    formatted_results.append(result_item)
            
            log.info(f"语义搜索完成，返回 {len(formatted_results)} 个结果")
            return formatted_results
            
        except Exception as e:
            log.error(f"语义搜索失败: {str(e)}")
            raise
    
    def search_by_text_similarity(
        self,
        query_text: str,
        embedding_function: callable,
        top_k: int = 10,
        filter_expr: Optional[str] = None,
        include_metadata: bool = True
    ) -> List[Dict[str, Any]]:
        """
        基于文本相似度搜索：先将查询文本转换为向量，然后执行语义搜索
        
        Args:
            query_text: 查询文本
            embedding_function: 文本转向量的函数
            top_k: 返回结果数量
            filter_expr: 过滤表达式
            include_metadata: 是否包含完整元数据
            
        Returns:
            搜索结果列表
        """
        try:
            # 将查询文本转换为向量
            query_vector = embedding_function(query_text)
            
            # 设置返回字段
            output_fields = ["id", "doc_id", "text", "page_no", "chunk_id"]
            if include_metadata:
                output_fields.extend(["section_path", "chunk_idx", "sha1"])
            
            # 执行语义搜索
            results = self.semantic_search(
                query_vector=query_vector,
                top_k=top_k,
                filter_expr=filter_expr,
                output_fields=output_fields
            )
            
            # 添加查询文本到结果中
            for result in results:
                result['query_text'] = query_text
            
            return results
            
        except Exception as e:
            log.error(f"文本相似度搜索失败: {str(e)}")
            raise
    
    def search_by_document(
        self,
        doc_id: str,
        top_k: int = 100,
        output_fields: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        按文档ID搜索：获取指定文档的所有chunk
        
        Args:
            doc_id: 文档ID
            top_k: 最大返回结果数量
            output_fields: 返回字段列表
            
        Returns:
            文档chunk列表
        """
        try:
            if output_fields is None:
                output_fields = ["id", "doc_id", "text", "page_no", "chunk_id", "section_path", "chunk_idx"]
            
            # 使用过滤表达式查询特定文档
            filter_expr = f'doc_id == "{doc_id}"'
            
            results = self.milvus_service.query_by_metadata(
                collection_name=self.collection_name,
                filter_expr=filter_expr,
                output_fields=output_fields,
                limit=top_k
            )
            
            log.info(f"文档查询完成，文档 {doc_id} 包含 {len(results)} 个chunk")
            return results
            
        except Exception as e:
            log.error(f"按文档搜索失败: {str(e)}")
            raise
    
    def search_by_page_range(
        self,
        doc_id: str,
        start_page: int,
        end_page: int,
        output_fields: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        按页面范围搜索：获取指定文档指定页面范围的chunk
        
        Args:
            doc_id: 文档ID
            start_page: 起始页码
            end_page: 结束页码
            output_fields: 返回字段列表
            
        Returns:
            页面范围内的chunk列表
        """
        try:
            if output_fields is None:
                output_fields = ["id", "doc_id", "text", "page_no", "chunk_id", "section_path"]
            
            # 构建过滤表达式
            filter_expr = f'doc_id == "{doc_id}" and page_no >= {start_page} and page_no <= {end_page}'
            
            results = self.milvus_service.query_by_metadata(
                collection_name=self.collection_name,
                filter_expr=filter_expr,
                output_fields=output_fields,
                limit=1000  # 设置合理的限制
            )
            
            # 按页码排序
            results.sort(key=lambda x: (x.get('page_no', 0), x.get('chunk_idx', 0)))
            
            log.info(f"页面范围查询完成，文档 {doc_id} 页面 {start_page}-{end_page} 包含 {len(results)} 个chunk")
            return results
            
        except Exception as e:
            log.error(f"按页面范围搜索失败: {str(e)}")
            raise
    
    def hybrid_search(
        self,
        query_vector: Union[List[float], np.ndarray],
        keyword_filter: Optional[str] = None,
        doc_filter: Optional[str] = None,
        page_filter: Optional[Tuple[int, int]] = None,
        top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """
        混合搜索：结合向量相似度和元数据过滤
        
        Args:
            query_vector: 查询向量
            keyword_filter: 关键词过滤（在文本中搜索）
            doc_filter: 文档ID过滤
            page_filter: 页面范围过滤 (start_page, end_page)
            top_k: 返回结果数量
            
        Returns:
            混合搜索结果列表
        """
        try:
            # 构建过滤表达式
            filter_conditions = []
            
            if doc_filter:
                filter_conditions.append(f'doc_id == "{doc_filter}"')
            
            if page_filter:
                start_page, end_page = page_filter
                filter_conditions.append(f'page_no >= {start_page} and page_no <= {end_page}')
            
            filter_expr = " and ".join(filter_conditions) if filter_conditions else None
            
            # 执行向量搜索
            results = self.semantic_search(
                query_vector=query_vector,
                top_k=top_k * 2,  # 获取更多结果以便后续过滤
                filter_expr=filter_expr,
                output_fields=["id", "doc_id", "text", "page_no", "chunk_id", "section_path"]
            )
            
            # 如果有关键词过滤，进行文本匹配
            if keyword_filter and results:
                keyword_lower = keyword_filter.lower()
                filtered_results = [
                    result for result in results
                    if keyword_lower in result.get('text', '').lower()
                ]
                results = filtered_results
            
            # 限制最终结果数量
            results = results[:top_k]
            
            log.info(f"混合搜索完成，返回 {len(results)} 个结果")
            return results
            
        except Exception as e:
            log.error(f"混合搜索失败: {str(e)}")
            raise
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """
        获取集合统计信息
        
        Returns:
            集合统计信息字典
        """
        try:
            stats = self.milvus_service.get_collection_info(self.collection_name)
            
            # 添加额外的统计信息
            entity_count = self.milvus_service.client.get_collection_stats(self.collection_name)
            stats['entity_count'] = entity_count
            
            log.info(f"获取集合统计信息完成: {stats}")
            return stats
            
        except Exception as e:
            log.error(f"获取集合统计信息失败: {str(e)}")
            return {}
    
    def health_check(self) -> Dict[str, Any]:
        """
        健康检查
        
        Returns:
            健康状态信息
        """
        try:
            # 检查Milvus连接
            is_connected = self.milvus_service.client.has_collection(self.collection_name)
            
            # 获取基本统计信息
            stats = {}
            if is_connected:
                try:
                    stats = self.get_collection_stats()
                except:
                    pass
            
            health_info = {
                'status': 'healthy' if is_connected else 'unhealthy',
                'collection_name': self.collection_name,
                'embedding_dimension': self.embedding_dimension,
                'is_connected': is_connected,
                'stats': stats
            }
            
            log.info(f"健康检查完成: {health_info['status']}")
            return health_info
            
        except Exception as e:
            log.error(f"健康检查失败: {str(e)}")
            return {
                'status': 'unhealthy',
                'error': str(e),
                'collection_name': self.collection_name,
                'embedding_dimension': self.embedding_dimension,
                'is_connected': False
            }


# 全局实例
vector_service = VectorQueryService()


def get_vector_service() -> VectorQueryService:
    """获取向量查询服务实例"""
    return vector_service
