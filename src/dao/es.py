import json
import logging
from typing import List, Dict, Any, Optional, Union
from elasticsearch import Elasticsearch, helpers
from elasticsearch.exceptions import NotFoundError, ConnectionError, RequestError
from src.config import ConfigManager
from src.utils.logger import get_logger

log = get_logger()


class ESClient:
    """Elasticsearch客户端，提供文档索引和搜索功能"""
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """初始化ES客户端（单例模式）"""
        if not hasattr(self, '_initialized'):
            self.config_manager = ConfigManager()
            self.client = None
            self.index_name = None
            self._init_connection()
            self._initialized = True
    
    def _init_connection(self):
        """初始化ES连接"""
        try:
            # 从配置管理器获取ES配置
            es_config = {
                'host': self.config_manager.get('elasticsearch.host', 'localhost'),
                'port': self.config_manager.get_int('elasticsearch.port', 9200),
                'username': self.config_manager.get('elasticsearch.username', 'elastic'),
                'password': self.config_manager.get('elasticsearch.password', 'password'),
                'use_ssl': self.config_manager.get_boolean('elasticsearch.use_ssl', False),
                'verify_certs': self.config_manager.get_boolean('elasticsearch.verify_certs', False),
                'timeout': self.config_manager.get_int('elasticsearch.timeout', 30),
                'max_retries': self.config_manager.get_int('elasticsearch.max_retries', 3),
                'retry_on_timeout': self.config_manager.get_boolean('elasticsearch.retry_on_timeout', True)
            }
            
            # 构建ES连接URL
            if es_config['use_ssl']:
                url = f"https://{es_config['host']}:{es_config['port']}"
            else:
                url = f"http://{es_config['host']}:{es_config['port']}"
            
            # 创建ES客户端
            self.client = Elasticsearch(
                [url],
                basic_auth=(es_config['username'], es_config['password']),
                verify_certs=es_config['verify_certs'],
                timeout=es_config['timeout'],
                max_retries=es_config['max_retries'],
                retry_on_timeout=es_config['retry_on_timeout']
            )
            
            # 获取索引名称
            self.index_name = self.config_manager.get('elasticsearch.index_name', 'financial_documents')
            
            log.info("ES客户端初始化成功")
            
        except Exception as e:
            log.error(f"初始化ES连接失败: {e}")
            raise
    
    def check_connection(self) -> bool:
        """检查ES连接状态"""
        try:
            return self.client.ping()
        except Exception as e:
            log.error(f"ES连接检查失败: {e}")
            return False
    
    def create_index(self, settings: Optional[Dict[str, Any]] = None) -> bool:
        """创建索引"""
        try:
            if settings is None:
                settings = self.config_manager.get('elasticsearch.settings', {})
            
            # 检查索引是否已存在
            if self.client.indices.exists(index=self.index_name):
                log.info(f"索引 {self.index_name} 已存在")
                return True
            
            # 创建索引
            response = self.client.indices.create(
                index=self.index_name,
                body={
                    'settings': settings,
                    'mappings': {
                        'properties': {
                            'file_id': {'type': 'keyword'},
                            'file_name': {'type': 'text'},
                            'content': {'type': 'text'},
                            'content_type': {'type': 'keyword'},
                            'file_size': {'type': 'long'},
                            'created_at': {'type': 'date'},
                            'updated_at': {'type': 'date'},
                            'metadata': {'type': 'object', 'enabled': False}
                        }
                    }
                }
            )
            
            log.info(f"索引 {self.index_name} 创建成功")
            return True
            
        except Exception as e:
            log.error(f"创建索引失败: {e}")
            return False
    
    def delete_index(self) -> bool:
        """删除索引"""
        try:
            if self.client.indices.exists(index=self.index_name):
                response = self.client.indices.delete(index=self.index_name)
                log.info(f"索引 {self.index_name} 删除成功")
                return True
            else:
                log.info(f"索引 {self.index_name} 不存在")
                return True
        except Exception as e:
            log.error(f"删除索引失败: {e}")
            return False
    
    def index_document(self, doc_id: str, document: Dict[str, Any]) -> bool:
        """索引单个文档"""
        try:
            response = self.client.index(
                index=self.index_name,
                id=doc_id,
                body=document
            )
            log.info(f"文档 {doc_id} 索引成功")
            return True
        except Exception as e:
            log.error(f"索引文档 {doc_id} 失败: {e}")
            return False
    
    def bulk_index_documents(self, documents: List[Dict[str, Any]]) -> bool:
        """批量索引文档"""
        try:
            actions = []
            for doc in documents:
                action = {
                    '_index': self.index_name,
                    '_id': doc.get('file_id'),
                    '_source': doc
                }
                actions.append(action)
            
            success, failed = 0, 0
            for ok, result in helpers.bulk(self.client, actions, chunk_size=1000):
                if ok:
                    success += 1
                else:
                    failed += 1
            
            log.info(f"批量索引完成: 成功 {success} 个, 失败 {failed} 个")
            return failed == 0
            
        except Exception as e:
            log.error(f"批量索引失败: {e}")
            return False
    
    def get_document(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """获取单个文档"""
        try:
            response = self.client.get(index=self.index_name, id=doc_id)
            return response['_source']
        except NotFoundError:
            log.warning(f"文档 {doc_id} 不存在")
            return None
        except Exception as e:
            log.error(f"获取文档 {doc_id} 失败: {e}")
            return None
    
    def update_document(self, doc_id: str, document: Dict[str, Any]) -> bool:
        """更新文档"""
        try:
            response = self.client.update(
                index=self.index_name,
                id=doc_id,
                body={'doc': document}
            )
            log.info(f"文档 {doc_id} 更新成功")
            return True
        except Exception as e:
            log.error(f"更新文档 {doc_id} 失败: {e}")
            return False
    
    def delete_document(self, doc_id: str) -> bool:
        """删除文档"""
        try:
            response = self.client.delete(index=self.index_name, id=doc_id)
            log.info(f"文档 {doc_id} 删除成功")
            return True
        except NotFoundError:
            log.warning(f"文档 {doc_id} 不存在")
            return True
        except Exception as e:
            log.error(f"删除文档 {doc_id} 失败: {e}")
            return False
    
    def search_documents(self, query: str, size: int = 10, from_: int = 0, filters: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """搜索文档
        
        Args:
            query: 搜索查询字符串
            size: 返回结果数量
            from_: 偏移量
            filters: 过滤条件列表，每个条件为字典格式
                例如: [{"term": {"content_type": "pdf"}}, {"range": {"file_size": {"gte": 1000}}}]
        """
        try:
            search_body = {
                'query': {
                    'bool': {
                        'must': {
                            'multi_match': {
                                'query': query,
                                'fields': ['content^2', 'file_name'],
                                'type': 'best_fields',
                                'fuzziness': 'AUTO'
                            }
                        }
                    }
                },
                'highlight': {
                    'fields': {
                        'content': {},
                        'file_name': {}
                    }
                },
                'size': size,
                'from': from_
            }
            
            # 处理过滤条件
            if filters:
                processed_filters = []
                for filter_condition in filters:
                    # 检查是否是file_name的term查询
                    if 'term' in filter_condition and 'file_name' in filter_condition['term']:
                        # 将file_name的term查询转换为match_phrase查询以处理text字段
                        file_name_value = filter_condition['term']['file_name']
                        processed_filters.append({
                            'match_phrase': {
                                'file_name': file_name_value
                            }
                        })
                    else:
                        # 保持其他过滤条件不变
                        processed_filters.append(filter_condition)
                
                search_body['query']['bool']['filter'] = processed_filters
            
            response = self.client.search(index=self.index_name, body=search_body)
            return response
            
        except Exception as e:
            log.error(f"搜索文档失败: {e}")
            return {'hits': {'total': {'value': 0}, 'hits': []}}
    
    def count_documents(self) -> int:
        """统计文档数量"""
        try:
            response = self.client.count(index=self.index_name)
            return response['count']
        except Exception as e:
            log.error(f"统计文档数量失败: {e}")
            return 0
    
    def get_index_stats(self) -> Dict[str, Any]:
        """获取索引统计信息"""
        try:
            response = self.client.indices.stats(index=self.index_name)
            return response['indices'][self.index_name]
        except Exception as e:
            log.error(f"获取索引统计信息失败: {e}")
            return {}
    
    def close(self):
        """关闭ES连接"""
        if self.client:
            self.client.close()
            log.info("ES连接已关闭")
