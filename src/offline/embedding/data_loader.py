"""
数据加载器

用于读取和处理manifest.jsonl文件中的文本数据
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Iterator, Optional
import pandas as pd

logger = logging.getLogger(__name__)


class ManifestDataLoader:
    """Manifest数据加载器"""
    
    def __init__(self, manifest_path: str):
        """
        初始化数据加载器
        
        Args:
            manifest_path: manifest.jsonl文件路径
        """
        self.manifest_path = Path(manifest_path)
        if not self.manifest_path.exists():
            raise FileNotFoundError(f"Manifest文件不存在: {manifest_path}")
        
        logger.info(f"初始化数据加载器，文件路径: {manifest_path}")
    
    def load_chunks(self, filter_type: str = "chunk") -> List[Dict[str, Any]]:
        """
        加载所有chunk数据
        
        Args:
            filter_type: 过滤类型，默认为"chunk"
            
        Returns:
            chunk数据列表
        """
        chunks = []
        
        try:
            with open(self.manifest_path, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if not line:
                        continue
                    
                    try:
                        data = json.loads(line)
                        if data.get("type") == filter_type:
                            chunks.append(data)
                    except json.JSONDecodeError as e:
                        logger.warning(f"第{line_num}行JSON解析失败: {e}")
                        continue
            
            logger.info(f"成功加载{len(chunks)}个{filter_type}数据")
            return chunks
            
        except Exception as e:
            logger.error(f"加载manifest文件失败: {str(e)}")
            raise
    
    def load_texts_only(self, filter_type: str = "chunk") -> List[str]:
        """
        只加载文本内容
        
        Args:
            filter_type: 过滤类型
            
        Returns:
            文本列表
        """
        chunks = self.load_chunks(filter_type)
        texts = [chunk.get("text", "") for chunk in chunks]
        
        # 过滤空文本
        texts = [text.strip() for text in texts if text and text.strip()]
        
        logger.info(f"提取了{len(texts)}个有效文本")
        return texts
    
    def load_chunks_with_metadata(self, filter_type: str = "chunk") -> List[Dict[str, Any]]:
        """
        加载chunk数据并保留元数据
        
        Args:
            filter_type: 过滤类型
            
        Returns:
            包含元数据的chunk列表
        """
        chunks = self.load_chunks(filter_type)
        
        # 提取需要的元数据字段
        metadata_fields = ["doc_id", "chunk_id", "page_no", "chunk_idx", "section_path", "sha1"]
        
        processed_chunks = []
        for chunk in chunks:
            processed_chunk = {
                "text": chunk.get("text", ""),
                "metadata": {field: chunk.get(field) for field in metadata_fields if field in chunk}
            }
            processed_chunks.append(processed_chunk)
        
        logger.info(f"处理了{len(processed_chunks)}个chunk，包含元数据")
        return processed_chunks
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取数据统计信息
        
        Returns:
            统计信息字典
        """
        chunks = self.load_chunks()
        
        if not chunks:
            return {}
        
        # 统计信息
        total_chunks = len(chunks)
        total_text_length = sum(len(chunk.get("text", "")) for chunk in chunks)
        avg_text_length = total_text_length / total_chunks if total_chunks > 0 else 0
        
        # 文档统计
        doc_ids = set(chunk.get("doc_id") for chunk in chunks)
        
        # 页面统计
        page_nos = set(chunk.get("page_no") for chunk in chunks if chunk.get("page_no"))
        
        # 文本长度分布
        text_lengths = [len(chunk.get("text", "")) for chunk in chunks]
        min_length = min(text_lengths) if text_lengths else 0
        max_length = max(text_lengths) if text_lengths else 0
        
        stats = {
            "total_chunks": total_chunks,
            "total_text_length": total_text_length,
            "avg_text_length": round(avg_text_length, 2),
            "min_text_length": min_length,
            "max_text_length": max_length,
            "unique_docs": len(doc_ids),
            "unique_pages": len(page_nos),
            "doc_ids": list(doc_ids),
            "page_nos": sorted(list(page_nos))
        }
        
        logger.info(f"数据统计: {stats}")
        return stats
    
    def filter_by_doc_id(self, doc_id: str) -> List[Dict[str, Any]]:
        """
        按文档ID过滤chunk
        
        Args:
            doc_id: 文档ID
            
        Returns:
            过滤后的chunk列表
        """
        chunks = self.load_chunks()
        filtered_chunks = [chunk for chunk in chunks if chunk.get("doc_id") == doc_id]
        
        logger.info(f"按文档ID {doc_id} 过滤，找到{len(filtered_chunks)}个chunk")
        return filtered_chunks
    
    def filter_by_page_no(self, page_no: int) -> List[Dict[str, Any]]:
        """
        按页码过滤chunk
        
        Args:
            page_no: 页码
            
        Returns:
            过滤后的chunk列表
        """
        chunks = self.load_chunks()
        filtered_chunks = [chunk for chunk in chunks if chunk.get("page_no") == page_no]
        
        logger.info(f"按页码 {page_no} 过滤，找到{len(filtered_chunks)}个chunk")
        return filtered_chunks
    
    def export_to_dataframe(self, filter_type: str = "chunk") -> pd.DataFrame:
        """
        导出为DataFrame格式
        
        Args:
            filter_type: 过滤类型
            
        Returns:
            DataFrame
        """
        chunks = self.load_chunks(filter_type)
        
        if not chunks:
            return pd.DataFrame()
        
        # 转换为DataFrame
        df = pd.DataFrame(chunks)
        
        logger.info(f"导出DataFrame，形状: {df.shape}")
        return df
    
    def validate_chunks(self) -> Dict[str, Any]:
        """
        验证chunk数据的完整性
        
        Returns:
            验证结果
        """
        chunks = self.load_chunks()
        
        if not chunks:
            return {"valid": False, "errors": ["没有找到chunk数据"]}
        
        errors = []
        warnings = []
        
        required_fields = ["type", "doc_id", "chunk_id", "text"]
        
        for i, chunk in enumerate(chunks):
            # 检查必需字段
            for field in required_fields:
                if field not in chunk:
                    errors.append(f"第{i+1}个chunk缺少必需字段: {field}")
            
            # 检查文本内容
            text = chunk.get("text", "")
            if not text or not text.strip():
                warnings.append(f"第{i+1}个chunk文本内容为空")
            
            # 检查文本长度
            if len(text) > 10000:  # 假设最大长度为10000
                warnings.append(f"第{i+1}个chunk文本过长: {len(text)}字符")
        
        validation_result = {
            "valid": len(errors) == 0,
            "total_chunks": len(chunks),
            "errors": errors,
            "warnings": warnings,
            "error_count": len(errors),
            "warning_count": len(warnings)
        }
        
        logger.info(f"数据验证完成: {validation_result}")
        return validation_result 