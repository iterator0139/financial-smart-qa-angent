"""
Embedding处理器

负责协调数据加载、向量化和保存的整个流程
"""

import os
import json
import pickle
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
import pandas as pd
from datetime import datetime

from .aliyun_client import AliyunEmbeddingClient
from .data_loader import ManifestDataLoader

logger = logging.getLogger(__name__)


class EmbeddingProcessor:
    """Embedding处理器"""
    
    def __init__(self, 
                 manifest_path: str,
                 config: Optional[Dict] = None,
                 output_dir: str = "data/embeddings"):
        """
        初始化Embedding处理器
        
        Args:
            manifest_path: manifest.jsonl文件路径
            config: 配置字典
            output_dir: 输出目录
        """
        self.manifest_path = manifest_path
        self.config = config or {}
        self.output_dir = Path(output_dir)
        
        # 创建输出目录
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 初始化组件
        self.data_loader = ManifestDataLoader(manifest_path)
        self.embedding_client = AliyunEmbeddingClient(config=self.config.get("api", {}).get("aliyun", {}))
        
        # 处理配置
        self.batch_size = self.config.get("embedding", {}).get("batch_size", 10)
        self.max_text_length = self.config.get("embedding", {}).get("max_text_length", 2048)
        self.vector_format = self.config.get("embedding", {}).get("vector_format", "numpy")
        self.metadata_fields = self.config.get("embedding", {}).get("metadata_fields", 
            ["doc_id", "chunk_id", "page_no", "chunk_idx", "section_path", "sha1"])
        
        logger.info(f"初始化Embedding处理器，输出目录: {output_dir}")
    
    def process_all_chunks(self, 
                          filter_type: str = "chunk",
                          save_intermediate: bool = True,
                          max_chunks: Optional[int] = None) -> Dict[str, Any]:
        """
        处理所有chunk数据
        
        Args:
            filter_type: 过滤类型
            save_intermediate: 是否保存中间结果
            max_chunks: 最大处理chunk数量，None表示处理所有
            
        Returns:
            处理结果
        """
        logger.info("开始处理所有chunk数据")
        
        # 加载数据
        chunks = self.data_loader.load_chunks_with_metadata(filter_type)
        
        if max_chunks:
            chunks = chunks[:max_chunks]
            logger.info(f"限制处理数量为{max_chunks}个chunk")
        
        if not chunks:
            logger.warning("没有找到chunk数据")
            return {"success": False, "error": "没有找到chunk数据"}
        
        # 提取文本
        texts = [chunk["text"] for chunk in chunks]
        
        # 文本预处理
        processed_texts, valid_indices = self._preprocess_texts(texts)
        
        if not processed_texts:
            logger.warning("没有有效的文本数据")
            return {"success": False, "error": "没有有效的文本数据"}
        
        # 获取embedding
        logger.info(f"开始获取{len(processed_texts)}个文本的embedding")
        embeddings = self.embedding_client.get_embeddings_batch(
            processed_texts, 
            batch_size=self.batch_size
        )
        
        # 验证embedding
        valid_embeddings = []
        valid_chunks = []
        
        for i, (embedding, chunk) in enumerate(zip(embeddings, chunks)):
            if self.embedding_client.validate_embedding(embedding):
                valid_embeddings.append(embedding)
                valid_chunks.append(chunk)
            else:
                logger.warning(f"第{i+1}个chunk的embedding无效")
        
        if not valid_embeddings:
            logger.error("没有生成有效的embedding")
            return {"success": False, "error": "没有生成有效的embedding"}
        
        # 保存结果
        result = self._save_results(valid_embeddings, valid_chunks, save_intermediate)
        
        logger.info(f"处理完成，成功处理{len(valid_embeddings)}个chunk")
        return result
    
    def process_single_chunk(self, chunk: Dict[str, Any]) -> Optional[List[float]]:
        """
        处理单个chunk
        
        Args:
            chunk: chunk数据
            
        Returns:
            embedding向量
        """
        text = chunk.get("text", "")
        if not text or not text.strip():
            logger.warning("chunk文本为空")
            return None
        
        # 文本预处理
        processed_text = self._preprocess_single_text(text)
        if not processed_text:
            return None
        
        try:
            embedding = self.embedding_client.get_single_embedding(processed_text)
            if self.embedding_client.validate_embedding(embedding):
                return embedding
            else:
                logger.warning("生成的embedding无效")
                return None
        except Exception as e:
            logger.error(f"获取embedding失败: {str(e)}")
            return None
    
    def _preprocess_texts(self, texts: List[str]) -> tuple[List[str], List[int]]:
        """
        预处理文本列表
        
        Args:
            texts: 原始文本列表
            
        Returns:
            (处理后的文本列表, 有效索引列表)
        """
        processed_texts = []
        valid_indices = []
        
        for i, text in enumerate(texts):
            processed_text = self._preprocess_single_text(text)
            if processed_text:
                processed_texts.append(processed_text)
                valid_indices.append(i)
        
        logger.info(f"文本预处理完成，有效文本: {len(processed_texts)}/{len(texts)}")
        return processed_texts, valid_indices
    
    def _preprocess_single_text(self, text: str) -> Optional[str]:
        """
        预处理单个文本
        
        Args:
            text: 原始文本
            
        Returns:
            处理后的文本
        """
        if not text or not text.strip():
            return None
        
        # 去除首尾空白
        text = text.strip()
        
        # 限制文本长度
        if len(text) > self.max_text_length:
            text = text[:self.max_text_length]
            logger.debug(f"文本被截断到{self.max_text_length}字符")
        
        # 过滤表格内容（简单规则：如果包含大量数字和特殊字符，可能是表格）
        if self._is_table_content(text):
            logger.debug("检测到表格内容，跳过")
            return None
        
        return text
    
    def _is_table_content(self, text: str) -> bool:
        """
        判断是否为表格内容
        
        Args:
            text: 文本内容
            
        Returns:
            是否为表格
        """
        # 简单的表格检测规则
        lines = text.split('\n')
        if len(lines) < 3:
            return False
        
        # 检查是否包含大量数字和特殊字符
        digit_count = sum(1 for char in text if char.isdigit())
        special_char_count = sum(1 for char in text if char in '|+-=[]{}()')
        
        total_chars = len(text)
        if total_chars == 0:
            return False
        
        digit_ratio = digit_count / total_chars
        special_char_ratio = special_char_count / total_chars
        
        # 如果数字比例超过30%或特殊字符比例超过20%，可能是表格
        return digit_ratio > 0.3 or special_char_ratio > 0.2
    
    def _save_results(self, 
                     embeddings: List[List[float]], 
                     chunks: List[Dict[str, Any]],
                     save_intermediate: bool = True) -> Dict[str, Any]:
        """
        保存处理结果
        
        Args:
            embeddings: embedding向量列表
            chunks: chunk数据列表
            save_intermediate: 是否保存中间结果
            
        Returns:
            保存结果
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 保存embedding向量（固定文件名，覆盖历史文件）
        embedding_file = self.output_dir / f"embeddings.{self.vector_format}"
        embedding_saved = self._save_embeddings(embeddings, embedding_file)
        
        # 保存元数据（固定文件名，覆盖历史文件）
        metadata_file = self.output_dir / f"metadata.json"
        metadata_saved = self._save_metadata(chunks, metadata_file)
        
        # 保存完整结果（固定文件名，覆盖历史文件）
        result_file = self.output_dir / f"embedding_results.pkl"
        result_saved = self._save_complete_results(embeddings, chunks, result_file)
        
        # 保存处理报告（固定文件名，覆盖历史文件）
        report_file = self.output_dir / f"processing_report.json"
        report = self._generate_report(embeddings, chunks, timestamp)
        report_saved = self._save_report(report, report_file)
        
        # 如果启用中间结果保存
        if save_intermediate:
            intermediate_dir = self.output_dir / "intermediate"
            intermediate_dir.mkdir(exist_ok=True)
            
            # 保存批次结果
            for i in range(0, len(embeddings), self.batch_size):
                batch_embeddings = embeddings[i:i + self.batch_size]
                batch_chunks = chunks[i:i + self.batch_size]
                batch_num = i // self.batch_size + 1
                
                batch_file = intermediate_dir / f"batch_{batch_num}_{timestamp}.pkl"
                self._save_complete_results(batch_embeddings, batch_chunks, batch_file)
        
        result = {
            "success": True,
            "timestamp": timestamp,
            "total_chunks": len(chunks),
            "embedding_dimension": len(embeddings[0]) if embeddings else 0,
            "files": {
                "embeddings": str(embedding_file) if embedding_saved else None,
                "metadata": str(metadata_file) if metadata_saved else None,
                "complete_results": str(result_file) if result_saved else None,
                "report": str(report_file) if report_saved else None
            },
            "intermediate_saved": save_intermediate
        }
        
        logger.info(f"结果保存完成: {result}")
        return result
    
    def _save_embeddings(self, embeddings: List[List[float]], file_path: Path) -> bool:
        """保存embedding向量"""
        try:
            if self.vector_format == "numpy":
                np.save(file_path, np.array(embeddings))
            elif self.vector_format == "pickle":
                with open(file_path, 'wb') as f:
                    pickle.dump(embeddings, f)
            elif self.vector_format == "json":
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(embeddings, f, ensure_ascii=False, indent=2)
            else:
                logger.error(f"不支持的向量格式: {self.vector_format}")
                return False
            
            logger.info(f"Embedding向量已保存到: {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"保存embedding向量失败: {str(e)}")
            return False
    
    def _save_metadata(self, chunks: List[Dict[str, Any]], file_path: Path) -> bool:
        """保存元数据"""
        try:
            metadata = []
            for chunk in chunks:
                chunk_metadata = {
                    "text_length": len(chunk.get("text", "")),
                    "metadata": chunk.get("metadata", {})
                }
                metadata.append(chunk_metadata)
            
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)
            
            logger.info(f"元数据已保存到: {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"保存元数据失败: {str(e)}")
            return False
    
    def _save_complete_results(self, 
                              embeddings: List[List[float]], 
                              chunks: List[Dict[str, Any]], 
                              file_path: Path) -> bool:
        """保存完整结果"""
        try:
            results = {
                "embeddings": embeddings,
                "chunks": chunks,
                "timestamp": datetime.now().isoformat(),
                "config": self.config
            }
            
            with open(file_path, 'wb') as f:
                pickle.dump(results, f)
            
            logger.info(f"完整结果已保存到: {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"保存完整结果失败: {str(e)}")
            return False
    
    def _save_report(self, report: Dict[str, Any], file_path: Path) -> bool:
        """保存处理报告"""
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            
            logger.info(f"处理报告已保存到: {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"保存处理报告失败: {str(e)}")
            return False
    
    def _generate_report(self, 
                        embeddings: List[List[float]], 
                        chunks: List[Dict[str, Any]], 
                        timestamp: str) -> Dict[str, Any]:
        """生成处理报告"""
        # 统计信息
        total_chunks = len(chunks)
        total_text_length = sum(len(chunk.get("text", "")) for chunk in chunks)
        avg_text_length = total_text_length / total_chunks if total_chunks > 0 else 0
        
        # embedding统计
        embedding_dimension = len(embeddings[0]) if embeddings else 0
        embedding_stats = {
            "count": len(embeddings),
            "dimension": embedding_dimension,
            "total_elements": len(embeddings) * embedding_dimension if embeddings else 0
        }
        
        # 文档统计
        doc_ids = set(chunk.get("metadata", {}).get("doc_id") for chunk in chunks)
        page_nos = set(chunk.get("metadata", {}).get("page_no") for chunk in chunks)
        
        report = {
            "timestamp": timestamp,
            "processing_summary": {
                "total_chunks": total_chunks,
                "total_text_length": total_text_length,
                "avg_text_length": round(avg_text_length, 2),
                "unique_docs": len(doc_ids),
                "unique_pages": len(page_nos)
            },
            "embedding_summary": embedding_stats,
            "documents": list(doc_ids),
            "pages": sorted(list(page_nos)),
            "config": self.config,
            "files": {
                "manifest_path": self.manifest_path,
                "output_dir": str(self.output_dir)
            }
        }
        
        return report
    
    def get_processing_status(self) -> Dict[str, Any]:
        """获取处理状态"""
        try:
            # 检查输出目录中的文件
            files = list(self.output_dir.glob("*"))
            embedding_files = list(self.output_dir.glob("embeddings_*"))
            report_files = list(self.output_dir.glob("processing_report_*"))
            
            # 获取最新文件
            latest_embedding = max(embedding_files, key=lambda x: x.stat().st_mtime) if embedding_files else None
            latest_report = max(report_files, key=lambda x: x.stat().st_mtime) if report_files else None
            
            status = {
                "output_dir": str(self.output_dir),
                "total_files": len(files),
                "embedding_files": len(embedding_files),
                "report_files": len(report_files),
                "latest_embedding": str(latest_embedding) if latest_embedding else None,
                "latest_report": str(latest_report) if latest_report else None,
                "config": self.config
            }
            
            return status
            
        except Exception as e:
            logger.error(f"获取处理状态失败: {str(e)}")
            return {"error": str(e)} 