import os
from typing import Dict, Any, Optional, List
from pathlib import Path

from src.offline.es_indexer.indexer import IndexerService
from src.utils.logger import get_logger

log = get_logger()


class ESIndexerTask:
    """ES索引建库任务"""
    
    def __init__(self):
        """初始化索引任务"""
        self.indexer_service = IndexerService()
    
    def index_pdf_txt_files(self, directory_path: str) -> Dict[str, Any]:
        """
        索引PDF文本文件目录
        
        Args:
            directory_path: PDF文本文件目录路径
            
        Returns:
            索引结果
        """
        log.info(f"开始索引PDF文本文件目录: {directory_path}")
        
        # 检查目录是否存在
        if not os.path.exists(directory_path):
            error_msg = f"目录不存在: {directory_path}"
            log.error(error_msg)
            return {'success': False, 'error': error_msg}
        
        # 检查目录是否为空
        txt_files = list(Path(directory_path).glob("*.txt"))
        if not txt_files:
            error_msg = f"目录中没有找到.txt文件: {directory_path}"
            log.warning(error_msg)
            return {'success': False, 'error': error_msg}
        
        log.info(f"找到 {len(txt_files)} 个.txt文件")
        
        # 执行索引任务
        try:
            result = self.indexer_service.index_pdf_txt_files(directory_path)
            log.info(f"索引任务完成: {result}")
            return result
        except Exception as e:
            error_msg = f"索引任务执行失败: {str(e)}"
            log.error(error_msg)
            return {'success': False, 'error': error_msg}
    
    def get_index_status(self) -> Dict[str, Any]:
        """
        获取索引状态
        
        Returns:
            索引状态信息
        """
        log.info("获取索引状态")
        try:
            status = self.indexer_service.get_index_status()
            log.info(f"索引状态: {status}")
            return status
        except Exception as e:
            error_msg = f"获取索引状态失败: {str(e)}"
            log.error(error_msg)
            return {'error': error_msg}
    
    def search_documents(self, query: str, size: int = 10, filters: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """
        搜索文档
        
        Args:
            query: 搜索查询
            size: 返回结果数量
            
        Returns:
            搜索结果
        """
        log.info(f"搜索文档: {query}")
        try:
            result = self.indexer_service.search_documents(query, size, filters=filters)
            log.info(f"搜索完成，找到 {result.get('hits', {}).get('total', {}).get('value', 0)} 个结果")
            return result
        except Exception as e:
            error_msg = f"搜索文档失败: {str(e)}"
            log.error(error_msg)
            return {'hits': {'total': {'value': 0}, 'hits': []}, 'error': error_msg}
    
    def clear_index(self) -> Dict[str, Any]:
        """
        清空索引
        
        Returns:
            清空结果
        """
        log.info("清空索引")
        try:
            result = self.indexer_service.clear_index()
            log.info(f"清空索引完成: {result}")
            return result
        except Exception as e:
            error_msg = f"清空索引失败: {str(e)}"
            log.error(error_msg)
            return {'success': False, 'error': error_msg}
    
    def recreate_index(self) -> Dict[str, Any]:
        """
        重建索引
        
        Returns:
            重建结果
        """
        log.info("重建索引")
        try:
            result = self.indexer_service.recreate_index()
            log.info(f"重建索引完成: {result}")
            return result
        except Exception as e:
            error_msg = f"重建索引失败: {str(e)}"
            log.error(error_msg)
            return {'success': False, 'error': error_msg}


def main():
    """主函数 - 示例用法"""
    # 初始化任务
    task = ESIndexerTask()
    
    # PDF文本文件目录路径
    pdf_txt_dir = "./bs_challenge_financial_14b_dataset/pdf_txt_file"
    
    print("=" * 50)
    print("ES索引建库任务")
    print("=" * 50)
    
    # 1. 检查索引状态
    print("\n1. 检查索引状态...")
    status = task.get_index_status()
    print(f"索引状态: {status}")
    
    # 2. 执行索引任务
    print(f"\n2. 开始索引PDF文本文件目录: {pdf_txt_dir}")
    result = task.index_pdf_txt_files(pdf_txt_dir)
    
    if result.get('success'):
        print(f"✅ 索引任务成功完成!")
        print(f"   总文件数: {result.get('total_files', 0)}")
        print(f"   成功处理: {result.get('processed_files', 0)}")
        print(f"   失败文件: {result.get('failed_files', 0)}")
        
        if result.get('failed_file_list'):
            print(f"   失败文件列表: {result['failed_file_list']}")
    else:
        print(f"❌ 索引任务失败: {result.get('error')}")
    
    # 3. 再次检查索引状态
    print("\n3. 索引完成后的状态...")
    final_status = task.get_index_status()
    print(f"最终索引状态: {final_status}")
    
    # 4. 测试搜索功能
    print("\n4. 测试搜索功能...")
    search_result = task.search_documents("湖南长远锂科股份有限公司变更设立时作为发起人的法人有哪些", size=5)
    search_result = task.search_documents("湖南长远锂科股份有限公司变更设立时作为发起人的法人有哪些", size=5, filters=[{"term": {"file_name": "eec23035376ae0e339a7643402fdbdccd92ad703"}}])
    print(f"搜索'招股说明书'的结果数量: {search_result.get('hits', {}).get('total', {}).get('value', 0)}")
    
    print("\n" + "=" * 50)
    print("任务完成!")
    print("=" * 50)


if __name__ == "__main__":
    main() 