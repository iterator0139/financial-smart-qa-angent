"""
Milvus向量数据库服务核心类
专门用于加载pkl文件和metadata文件的向量数据库操作
"""

import os
import json
import logging
import pickle
from typing import List, Dict, Any, Optional, Union
import numpy as np
from pymilvus import MilvusClient

logger = logging.getLogger(__name__)


class MilvusVectorService:
    """Milvus向量数据库服务类"""
    
    def __init__(self, db_path: str = "milvus_service/data/milvus_vector.db", dimension: int = 1536):
        """
        初始化Milvus向量服务
        
        Args:
            db_path: 数据库文件路径，默认在milvus_service/data目录下
            dimension: 向量维度，默认1536（适配你的embedding维度）
        """
        self.db_path = db_path
        self.dimension = dimension
        self.client = MilvusClient(db_path)
        
    def create_collection(self, collection_name: str, dimension: Optional[int] = None) -> bool:
        try:
            dim = dimension or self.dimension
            
            # 如果集合已存在，直接返回True
            if self.client.has_collection(collection_name=collection_name):
                logger.info(f"集合已存在: {collection_name}")
                return True
            
            # 如果集合不存在，创建新集合
            self.client.create_collection(
                collection_name=collection_name,
                dimension=dim,
            )
            logger.info(f"成功创建集合: {collection_name}, 维度: {dim}")
            return True
            
        except Exception as e:
            logger.error(f"确保集合存在失败: {e}")
            return False
    
    def ensure_collection_exists(self, collection_name: str, dimension: Optional[int] = None) -> bool:
        """
        确保集合存在，如果不存在则创建，但不删除已存在的数据
        
        Args:
            collection_name: 集合名称
            dimension: 向量维度，默认使用初始化时的维度
            
        Returns:
            bool: 是否成功
        """
        try:
            dim = dimension or self.dimension
            
            # 如果集合已存在，直接返回True
            if self.client.has_collection(collection_name=collection_name):
                logger.info(f"集合已存在: {collection_name}")
                return True
            
            # 如果集合不存在，创建新集合
            self.client.create_collection(
                collection_name=collection_name,
                dimension=dim,
            )
            logger.info(f"成功创建集合: {collection_name}, 维度: {dim}")
            return True
            
        except Exception as e:
            logger.error(f"确保集合存在失败: {e}")
            return False
    
    def load_from_pkl_and_metadata(self, pkl_file: str, metadata_file: str, 
                                 collection_name: str = "documents") -> Dict[str, Any]:
        """
        从pkl文件和metadata文件加载数据
        
        Args:
            pkl_file: pkl文件路径（包含embeddings和chunks）
            metadata_file: metadata文件路径
            collection_name: 集合名称
            
        Returns:
            Dict[str, Any]: 加载结果
        """
        try:
            # 加载pkl文件
            logger.info(f"加载pkl文件: {pkl_file}")
            with open(pkl_file, 'rb') as f:
                pkl_data = pickle.load(f)
            
            embeddings = pkl_data['embeddings']
            chunks = pkl_data['chunks']
            
            logger.info(f"pkl文件包含 {len(embeddings)} 个向量和 {len(chunks)} 个文本块")
            
            # 加载metadata文件
            logger.info(f"加载metadata文件: {metadata_file}")
            with open(metadata_file, 'r', encoding='utf-8') as f:
                metadata_list = json.load(f)
            
            logger.info(f"metadata文件包含 {len(metadata_list)} 条记录")
            
            # 检查数据一致性
            if len(embeddings) != len(chunks) or len(chunks) != len(metadata_list):
                raise ValueError(f"数据不一致: embeddings({len(embeddings)}) != chunks({len(chunks)}) != metadata({len(metadata_list)})")
            
            # 获取向量维度
            vector_dim = len(embeddings[0]) if embeddings else 1536
            logger.info(f"向量维度: {vector_dim}")
            
            # 确保集合存在（不删除已存在的数据）
            self.ensure_collection_exists(collection_name, dimension=vector_dim)
            
            # 准备数据
            data = []
            for i, (embedding, chunk, metadata_info) in enumerate(zip(embeddings, chunks, metadata_list)):
                # 从chunk中提取文本
                if isinstance(chunk, dict):
                    text = chunk.get('text', '')
                else:
                    text = str(chunk)
                
                if not text:
                    continue
                
                # 从metadata_info中提取metadata
                chunk_metadata = metadata_info.get('metadata', {})
                
                # 合并所有元数据
                combined_metadata = {
                    **chunk_metadata,
                    'text_length': metadata_info.get('text_length', 0),
                    'source_pkl': pkl_file,
                    'source_metadata': metadata_file,
                    'index': i
                }
                
                # 准备插入数据
                item = {
                    'id': i,
                    'vector': embedding,
                    'text': text,
                    **combined_metadata
                }
                
                data.append(item)
            
            logger.info(f"准备插入 {len(data)} 条记录")
            
            # 批量插入
            result = self.client.insert(collection_name=collection_name, data=data)
            
            logger.info(f"成功插入 {result.get('insert_count', 0)} 条数据")
            
            return {
                'success': True,
                'insert_count': result.get('insert_count', 0),
                'collection_name': collection_name,
                'vector_dimension': vector_dim,
                'total_records': len(data)
            }
            
        except Exception as e:
            logger.error(f"加载数据失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def load_from_pkl_only(self, pkl_file: str, collection_name: str = "documents") -> Dict[str, Any]:
        """
        仅从PKL文件加载数据到Milvus
        
        Args:
            pkl_file: PKL文件路径
            collection_name: 集合名称
            
        Returns:
            Dict[str, Any]: 加载结果
        """
        try:
            # 加载PKL文件
            logger.info(f"加载PKL文件: {pkl_file}")
            with open(pkl_file, 'rb') as f:
                pkl_data = pickle.load(f)
            
            embeddings = pkl_data['embeddings']
            chunks = pkl_data['chunks']
            
            logger.info(f"PKL文件包含 {len(embeddings)} 个向量和 {len(chunks)} 个文本块")
            
            # 检查数据一致性
            if len(embeddings) != len(chunks):
                raise ValueError(f"数据不一致: embeddings({len(embeddings)}) != chunks({len(chunks)})")
            
            # 获取向量维度
            vector_dim = len(embeddings[0]) if embeddings else 1536
            logger.info(f"向量维度: {vector_dim}")
            
            # 确保集合存在（不删除已存在的数据）
            self.ensure_collection_exists(collection_name, dimension=vector_dim)
            
            # 准备数据
            data = []
            for i, (embedding, chunk) in enumerate(zip(embeddings, chunks)):
                # 从chunk中提取文本
                if isinstance(chunk, dict):
                    text = chunk.get('text', '')
                    metadata = chunk.get('metadata', {})
                else:
                    text = str(chunk)
                    metadata = {}
                
                if not text:
                    continue
                
                # 计算文本长度
                text_length = len(text)
                
                # 合并所有元数据
                combined_metadata = {
                    **metadata,
                    'text_length': text_length,
                    'source_pkl': pkl_file,
                    'index': i
                }
                
                # 准备插入数据
                item = {
                    'id': i,
                    'vector': embedding,
                    'text': text,
                    **combined_metadata
                }
                
                data.append(item)
            
            logger.info(f"准备插入 {len(data)} 条记录")
            
            # 批量插入
            result = self.client.insert(collection_name=collection_name, data=data)
            
            logger.info(f"成功插入 {result.get('insert_count', 0)} 条数据")
            
            return {
                'success': True,
                'insert_count': result.get('insert_count', 0),
                'collection_name': collection_name,
                'vector_dimension': vector_dim,
                'total_records': len(data)
            }
            
        except Exception as e:
            logger.error(f"加载数据失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def search_with_vector(self, collection_name: str, query_vector: List[float], 
                          limit: int = 10, output_fields: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        使用向量进行搜索
        
        Args:
            collection_name: 集合名称
            query_vector: 查询向量
            limit: 返回结果数量限制
            output_fields: 输出字段列表
            
        Returns:
            List[Dict[str, Any]]: 搜索结果列表
        """
        try:
            if output_fields is None:
                output_fields = ["text", "doc_id", "chunk_id", "page_no", "section_path"]
            
            # 执行搜索
            result = self.client.search(
                collection_name=collection_name,
                data=[query_vector],
                limit=limit,
                output_fields=output_fields
            )
            
            # 解析结果 - 返回的是List[List[dict]]，我们取第一个列表
            if result and len(result) > 0:
                return result[0]  # 返回第一个查询向量的结果列表
            
            return []
            
        except Exception as e:
            logger.error(f"向量搜索失败: {e}")
            return []
    
    def search_with_filter(self, collection_name: str, query_vector: List[float], 
                          filter_expr: Optional[str] = None,
                          limit: int = 10, output_fields: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        使用向量进行搜索，支持过滤条件
        
        Args:
            collection_name: 集合名称
            query_vector: 查询向量
            filter_expr: 过滤表达式
            limit: 返回结果数量限制
            output_fields: 输出字段列表
            
        Returns:
            List[Dict[str, Any]]: 搜索结果列表
        """
        try:
            if output_fields is None:
                output_fields = ["text", "doc_id", "chunk_id", "page_no", "section_path"]
            
            # 执行搜索，包含过滤条件
            search_params = {}
            if filter_expr:
                search_params["filter"] = filter_expr
            
            result = self.client.search(
                collection_name=collection_name,
                data=[query_vector],
                limit=limit,
                output_fields=output_fields,
                search_params=search_params
            )
            
            # 解析结果 - 返回的是List[List[dict]]，我们取第一个列表
            if result and len(result) > 0:
                return result[0]  # 返回第一个查询向量的结果列表
            
            return []
            
        except Exception as e:
            logger.error(f"带过滤的向量搜索失败: {e}")
            return []
    
    def query_by_metadata(self, collection_name: str, 
                         filter_expr: Optional[str] = None,
                         output_fields: Optional[List[str]] = None,
                         limit: int = 100) -> List[Dict[str, Any]]:
        """
        根据元数据查询
        
        Args:
            collection_name: 集合名称
            filter_expr: 过滤表达式
            output_fields: 输出字段列表
            limit: 返回结果数量限制
            
        Returns:
            List[Dict[str, Any]]: 查询结果列表
        """
        try:
            if output_fields is None:
                output_fields = ["text", "doc_id", "chunk_id", "page_no", "section_path"]
            
            result = self.client.query(
                collection_name=collection_name,
                filter=filter_expr if filter_expr else "",
                output_fields=output_fields,
                limit=limit
            )
            
            return result if result else []
            
        except Exception as e:
            logger.error(f"元数据查询失败: {e}")
            return []
    
    def get_collection_info(self, collection_name: str) -> Dict[str, Any]:
        """
        获取集合信息
        
        Args:
            collection_name: 集合名称
            
        Returns:
            Dict[str, Any]: 集合信息
        """
        try:
            # 查询集合中的记录数
            result = self.query_by_metadata(collection_name, output_fields=["id"], limit=1)
            count = len(result) if result else 0
            
            return {
                "collection_name": collection_name,
                "record_count": count,
                "dimension": self.dimension,
                "exists": self.client.has_collection(collection_name=collection_name)
            }
        except Exception as e:
            logger.error(f"获取集合信息失败: {e}")
            return {"error": str(e)}
    
    def drop_collection(self, collection_name: str) -> bool:
        """
        删除集合
        
        Args:
            collection_name: 集合名称
            
        Returns:
            bool: 是否删除成功
        """
        try:
            self.client.drop_collection(collection_name=collection_name)
            logger.info(f"成功删除集合: {collection_name}")
            return True
        except Exception as e:
            logger.error(f"删除集合失败: {e}")
            return False
    
    def close(self):
        """关闭连接"""
        try:
            if hasattr(self.client, 'close'):
                self.client.close()
            logger.info("Milvus连接已关闭")
        except Exception as e:
            logger.error(f"关闭连接失败: {e}")


# 便捷函数
def create_milvus_service(db_path: str = "milvus_service/data/milvus_vector.db", 
                         dimension: int = 1536) -> MilvusVectorService:
    """
    创建Milvus向量服务实例
    
    Args:
        db_path: 数据库文件路径
        dimension: 向量维度
        
    Returns:
        MilvusVectorService: 向量服务实例
    """
    return MilvusVectorService(db_path, dimension) 