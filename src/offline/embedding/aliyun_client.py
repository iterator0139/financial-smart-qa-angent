"""
阿里云Embedding API客户端

提供文本向量化功能，支持批量处理和错误重试
"""

import os
import time
import json
import logging
from typing import List, Dict, Any, Optional
import dashscope
from dashscope import TextEmbedding
import numpy as np

logger = logging.getLogger(__name__)


class AliyunEmbeddingClient:
    """阿里云Embedding API客户端"""
    
    def __init__(self, api_key: Optional[str] = None, config: Optional[Dict] = None):
        """
        初始化阿里云Embedding客户端
        
        Args:
            api_key: API密钥，如果为None则从环境变量获取
            config: 配置字典
        """
        self.api_key = api_key or os.getenv("QWEN_API_KEY")
        if not self.api_key:
            raise ValueError("API密钥未设置，请设置环境变量QWEN_API_KEY或传入api_key参数")
        
        # 设置API密钥
        dashscope.api_key = self.api_key
        
        # 配置参数
        self.config = config or {}
        self.model_name = self.config.get("model_name", "text-embedding-v1")
        self.timeout = self.config.get("timeout", 30)
        self.max_retries = self.config.get("retry", {}).get("max_attempts", 3)
        self.initial_delay = self.config.get("retry", {}).get("initial_delay", 1)
        self.max_delay = self.config.get("retry", {}).get("max_delay", 10)
        self.factor = self.config.get("retry", {}).get("factor", 2)
        self.rate_limit = self.config.get("rate_limit", {}).get("requests_per_minute", 60)
        
        # 默认参数
        self.default_params = self.config.get("default_params", {})
        self.text_type = self.default_params.get("text_type", "query")
        self.embedding_size = self.default_params.get("embedding_size", 1536)
        
        # 限流控制
        self.last_request_time = 0
        self.min_interval = 60.0 / self.rate_limit
        
        logger.info(f"初始化阿里云Embedding客户端，模型: {self.model_name}, 向量维度: {self.embedding_size}")
    
    def _rate_limit_control(self):
        """限流控制"""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.min_interval:
            sleep_time = self.min_interval - time_since_last
            time.sleep(sleep_time)
        self.last_request_time = time.time()
    
    def _retry_with_backoff(self, func, *args, **kwargs):
        """带退避的重试机制"""
        delay = self.initial_delay
        last_exception = None
        
        for attempt in range(self.max_retries):
            try:
                self._rate_limit_control()
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                last_exception = e
                logger.warning(f"第{attempt + 1}次尝试失败: {str(e)}")
                
                if attempt < self.max_retries - 1:
                    time.sleep(delay)
                    delay = min(delay * self.factor, self.max_delay)
        
        logger.error(f"所有重试都失败了，最后错误: {str(last_exception)}")
        raise last_exception
    
    def _call_embedding_api(self, texts: List[str]) -> List[List[float]]:
        """
        调用阿里云Embedding API
        
        Args:
            texts: 文本列表
            
        Returns:
            向量列表
        """
        try:
            # 调用阿里云API
            response = TextEmbedding.call(
                model=self.model_name,
                input=texts,
                text_type=self.text_type,
                dimension=self.embedding_size
            )
            
            if response.status_code == 200 or str(response.status_code) == "HTTPStatus.OK":
                # 添加调试信息
                logger.debug(f"API响应类型: {type(response)}")
                logger.debug(f"API响应内容: {response}")
                logger.debug(f"API响应属性: {dir(response)}")
                
                # 检查响应结构
                if hasattr(response, 'output'):
                    logger.debug(f"output属性类型: {type(response.output)}")
                    logger.debug(f"output属性内容: {response.output}")
                    logger.debug(f"output属性键: {list(response.output.keys()) if isinstance(response.output, dict) else 'N/A'}")
                    
                    if hasattr(response.output, 'embeddings'):
                        embeddings = []
                        for item in response.output.embeddings:
                            embeddings.append(item.embedding)
                        return embeddings
                    elif isinstance(response.output, dict) and 'embeddings' in response.output:
                        # 如果output是字典且包含embeddings键
                        embeddings = []
                        for item in response.output['embeddings']:
                            if hasattr(item, 'embedding'):
                                embeddings.append(item.embedding)
                            elif isinstance(item, dict) and 'embedding' in item:
                                embeddings.append(item['embedding'])
                            else:
                                logger.warning(f"无法解析embedding项: {item}")
                        return embeddings
                    else:
                        logger.error(f"output中没有embeddings属性，可用属性: {dir(response.output)}")
                        raise Exception(f"API响应格式错误: 缺少embeddings属性")
                else:
                    logger.error(f"响应中没有output属性，可用属性: {dir(response)}")
                    raise Exception(f"API响应格式错误: 缺少output属性")
            else:
                raise Exception(f"API调用失败: {response.message}")
                
        except Exception as e:
            logger.error(f"调用阿里云Embedding API失败: {str(e)}")
            raise
    
    def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        获取文本的embedding向量
        
        Args:
            texts: 文本列表
            
        Returns:
            向量列表
        """
        if not texts:
            return []
        
        # 过滤空文本
        valid_texts = [text.strip() for text in texts if text and text.strip()]
        if not valid_texts:
            return []
        
        logger.info(f"开始处理{len(valid_texts)}个文本的embedding")
        
        try:
            embeddings = self._retry_with_backoff(self._call_embedding_api, valid_texts)
            logger.info(f"成功获取{len(embeddings)}个embedding向量")
            return embeddings
        except Exception as e:
            logger.error(f"获取embedding失败: {str(e)}")
            raise
    
    def get_single_embedding(self, text: str) -> List[float]:
        """
        获取单个文本的embedding向量
        
        Args:
            text: 输入文本
            
        Returns:
            向量
        """
        if not text or not text.strip():
            raise ValueError("输入文本不能为空")
        
        embeddings = self.get_embeddings([text])
        return embeddings[0] if embeddings else []
    
    def get_embeddings_batch(self, texts: List[str], batch_size: int = 10) -> List[List[float]]:
        """
        批量获取文本的embedding向量
        
        Args:
            texts: 文本列表
            batch_size: 批处理大小
            
        Returns:
            向量列表
        """
        if not texts:
            return []
        
        all_embeddings = []
        total_batches = (len(texts) + batch_size - 1) // batch_size
        
        logger.info(f"开始批量处理，总批次数: {total_batches}")
        
        for i in range(0, len(texts), batch_size):
            batch_texts = texts[i:i + batch_size]
            batch_num = i // batch_size + 1
            
            logger.info(f"处理第{batch_num}/{total_batches}批，包含{len(batch_texts)}个文本")
            
            try:
                batch_embeddings = self.get_embeddings(batch_texts)
                all_embeddings.extend(batch_embeddings)
                
                # 批次间延迟，避免API限流
                if i + batch_size < len(texts):
                    time.sleep(0.1)
                    
            except Exception as e:
                logger.error(f"第{batch_num}批处理失败: {str(e)}")
                # 为失败的批次填充空向量
                failed_count = len(batch_texts)
                empty_embedding = [0.0] * self.embedding_size
                all_embeddings.extend([empty_embedding] * failed_count)
        
        logger.info(f"批量处理完成，总共获取{len(all_embeddings)}个embedding向量")
        return all_embeddings
    
    def validate_embedding(self, embedding: List[float]) -> bool:
        """
        验证embedding向量的有效性
        
        Args:
            embedding: 向量
            
        Returns:
            是否有效
        """
        if not embedding:
            return False
        
        # 检查维度
        if len(embedding) != self.embedding_size:
            return False
        
        # 检查是否全为零（可能表示失败）
        if all(x == 0.0 for x in embedding):
            return False
        
        # 检查是否包含NaN或无穷大
        if any(not np.isfinite(x) for x in embedding):
            return False
        
        return True
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        获取模型信息
        
        Returns:
            模型信息字典
        """
        return {
            "model_name": self.model_name,
            "embedding_size": self.embedding_size,
            "text_type": self.text_type,
            "rate_limit": self.rate_limit,
            "timeout": self.timeout
        } 