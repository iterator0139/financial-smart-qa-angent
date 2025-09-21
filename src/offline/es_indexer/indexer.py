import os
import hashlib
import json
from datetime import datetime
from typing import List, Dict, Any, Optional, Generator
from pathlib import Path
import re

from src.dao.es import ESClient
from src.utils.logger import get_logger

log = get_logger()


class DocumentIndexer:
    """文档索引器，用于将招股说明书文档索引到ES"""
    
    def __init__(self):
        """初始化文档索引器"""
        self.es_client = ESClient()
        self.processed_files = set()
        self.failed_files = set()
    
    def _generate_file_id(self, file_path: str) -> str:
        """生成文件ID"""
        return hashlib.md5(file_path.encode()).hexdigest()
    
    def _extract_file_metadata(self, file_path: str) -> Dict[str, Any]:
        """提取文件元数据"""
        file_stat = os.stat(file_path)
        return {
            'file_size': file_stat.st_size,
            'created_at': datetime.fromtimestamp(file_stat.st_ctime).isoformat(),
            'updated_at': datetime.fromtimestamp(file_stat.st_mtime).isoformat(),
            'file_path': file_path
        }
    
    def _clean_text_content(self, content: str) -> str:
        """清理文本内容"""
        # 移除多余的空白字符
        content = re.sub(r'\s+', ' ', content)
        # 移除特殊字符
        content = re.sub(r'[^\w\s\u4e00-\u9fff]', '', content)
        return content.strip()
    
    def _split_content_into_chunks(self, content: str, chunk_size: int = 10000) -> List[str]:
        """将内容分割成块"""
        if len(content) <= chunk_size:
            return [content]
        
        chunks = []
        start = 0
        while start < len(content):
            end = start + chunk_size
            if end < len(content):
                # 尝试在句号处分割
                last_period = content.rfind('。', start, end)
                if last_period > start:
                    end = last_period + 1
            
            chunk = content[start:end]
            if chunk.strip():
                chunks.append(chunk.strip())
            start = end
        
        return chunks
    
    def _process_single_file(self, file_path: str) -> List[Dict[str, Any]]:
        """处理单个文件"""
        try:
            # 检查文件是否存在
            if not os.path.exists(file_path):
                log.error(f"文件不存在: {file_path}")
                self.failed_files.add(file_path)
                return []
            
            # 读取文件内容
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 清理内容
            content = self._clean_text_content(content)
            if not content:
                log.warning(f"文件内容为空: {file_path}")
                self.failed_files.add(file_path)
                return []
            
            # 提取元数据
            metadata = self._extract_file_metadata(file_path)
            file_name = os.path.basename(file_path)
            file_id = self._generate_file_id(file_path)
            
            # 分割内容
            chunks = self._split_content_into_chunks(content)
            
            documents = []
            for i, chunk in enumerate(chunks):
                doc = {
                    'file_id': f"{file_id}_{i}",
                    'file_name': file_name,
                    'content': chunk,
                    'content_type': 'prospectus',
                    'file_size': metadata['file_size'],
                    'created_at': metadata['created_at'],
                    'updated_at': metadata['updated_at'],
                    'chunk_index': i,
                    'total_chunks': len(chunks),
                    'metadata': {
                        'original_file_id': file_id,
                        'file_path': metadata['file_path']
                    }
                }
                documents.append(doc)
            
            log.info(f"文件 {file_name} 处理完成，生成了 {len(documents)} 个文档块")
            return documents
            
        except Exception as e:
            log.error(f"处理文件 {file_path} 失败: {e}")
            self.failed_files.add(file_path)
            return []
    
    def index_single_file(self, file_path: str) -> bool:
        """索引单个文件"""
        try:
            documents = self._process_single_file(file_path)
            if not documents:
                return False
            
            # 批量索引文档
            success = self.es_client.bulk_index_documents(documents)
            if success:
                self.processed_files.add(file_path)
                log.info(f"文件 {file_path} 索引成功")
            else:
                self.failed_files.add(file_path)
                log.error(f"文件 {file_path} 索引失败")
            
            return success
            
        except Exception as e:
            log.error(f"索引文件 {file_path} 时发生错误: {e}")
            self.failed_files.add(file_path)
            return False
    
    def index_directory(self, directory_path: str, file_pattern: str = "*.txt") -> Dict[str, Any]:
        """索引目录中的所有文件"""
        try:
            if not os.path.exists(directory_path):
                log.error(f"目录不存在: {directory_path}")
                return {'success': False, 'error': '目录不存在'}
            
            # 获取所有匹配的文件
            pattern = Path(directory_path)
            files = list(pattern.glob(file_pattern))
            
            if not files:
                log.warning(f"目录 {directory_path} 中没有找到匹配的文件")
                return {'success': False, 'error': '没有找到匹配的文件'}
            
            log.info(f"找到 {len(files)} 个文件需要处理")
            
            # 确保索引存在
            if not self.es_client.create_index():
                return {'success': False, 'error': '创建索引失败'}
            
            # 处理每个文件
            processed_count = 0
            failed_count = 0
            
            for file_path in files:
                if self.index_single_file(str(file_path)):
                    processed_count += 1
                else:
                    failed_count += 1
            
            # 返回处理结果
            result = {
                'success': True,
                'total_files': len(files),
                'processed_files': processed_count,
                'failed_files': failed_count,
                'processed_file_list': list(self.processed_files),
                'failed_file_list': list(self.failed_files)
            }
            
            log.info(f"目录索引完成: 成功 {processed_count} 个文件, 失败 {failed_count} 个文件")
            return result
            
        except Exception as e:
            log.error(f"索引目录 {directory_path} 时发生错误: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_index_stats(self) -> Dict[str, Any]:
        """获取索引统计信息"""
        try:
            stats = self.es_client.get_index_stats()
            doc_count = self.es_client.count_documents()
            
            return {
                'document_count': doc_count,
                'index_stats': stats,
                'processed_files': len(self.processed_files),
                'failed_files': len(self.failed_files)
            }
        except Exception as e:
            log.error(f"获取索引统计信息失败: {e}")
            return {}
    
    def search_documents(self, query: str, size: int = 10, filters: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """搜索文档"""
        try:
            return self.es_client.search_documents(query, size, filters=filters)
        except Exception as e:
            log.error(f"搜索文档失败: {e}")
            return {'hits': {'total': {'value': 0}, 'hits': []}}
    
    def clear_index(self) -> bool:
        """清空索引"""
        try:
            return self.es_client.delete_index()
        except Exception as e:
            log.error(f"清空索引失败: {e}")
            return False
    
    def recreate_index(self) -> bool:
        """重建索引"""
        try:
            # 删除现有索引
            self.es_client.delete_index()
            # 创建新索引
            return self.es_client.create_index()
        except Exception as e:
            log.error(f"重建索引失败: {e}")
            return False


class IndexerService:
    """索引服务，提供索引相关的API接口"""
    
    def __init__(self):
        """初始化索引服务"""
        self.indexer = DocumentIndexer()
    
    def index_pdf_txt_files(self, directory_path: str) -> Dict[str, Any]:
        """索引PDF文本文件目录"""
        return self.indexer.index_directory(directory_path, "*.txt")
    
    def get_index_status(self) -> Dict[str, Any]:
        """获取索引状态"""
        return self.indexer.get_index_stats()
    
    def search_documents(self, query: str, size: int = 10, filters: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """搜索文档"""
        return self.indexer.search_documents(query, size)
    
    def clear_index(self) -> Dict[str, Any]:
        """清空索引"""
        success = self.indexer.clear_index()
        return {'success': success}
    
    def recreate_index(self) -> Dict[str, Any]:
        """重建索引"""
        success = self.indexer.recreate_index()
        return {'success': success}
