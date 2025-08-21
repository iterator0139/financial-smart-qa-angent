"""
Embedding Index Loader Module

This module provides functionality to load document chunks from manifest.jsonl files,
create embeddings, and build searchable vector indices using Aliyun Embedding API.
"""

from .config_loader import ConfigLoader
from .data_loader import ManifestDataLoader
from .aliyun_client import AliyunEmbeddingClient
from .processor import EmbeddingProcessor

__all__ = [
    'ConfigLoader',
    'ManifestDataLoader', 
    'AliyunEmbeddingClient',
    'EmbeddingProcessor'
]

__version__ = '1.0.0' 