"""
Milvus向量服务包
专门用于加载pkl文件和metadata文件的向量数据库服务
"""

from .core import MilvusVectorService, create_milvus_service
from .utils import (
    generate_random_vector,
    format_search_results,
    validate_file_paths,
    get_default_file_paths
)

__version__ = "1.0.0"
__author__ = "Smart QA Team"

__all__ = [
    "MilvusVectorService",
    "create_milvus_service",
    "generate_random_vector",
    "format_search_results",
    "validate_file_paths",
    "get_default_file_paths"
] 