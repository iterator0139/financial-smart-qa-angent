#!/usr/bin/env python3
"""
智能PDF到向量数据库完整流程脚本

特性：
- 支持配置文件
- 进度跟踪和断点续传
- 错误处理和重试机制
- 详细的日志记录
- 性能监控

使用方法:
    1. 使用配置文件: python3 scripts/smart_pdf_to_vector_pipeline.py --config scripts/pipeline_config.yaml
    2. 命令行参数: python3 scripts/smart_pdf_to_vector_pipeline.py --base_dir /path/to/dataset --limit 5
"""

import os
import sys
import argparse
import logging
import time
import json
import yaml
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import traceback

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 导入必要的模块
from data.da_script.page_reconstruction import (
    reconstruct_document_with_chunks, 
    load_pdf_listing,
    get_doc_paths,
    validate_reconstruction_completeness
)
from milvus_service.core import MilvusVectorService
import pickle
import gc  # 内存优化

# 配置日志
def setup_logging(log_level: str = "INFO", log_file: str = None, console: bool = True):
    """设置日志配置"""
    numeric_level = getattr(logging, log_level.upper(), None)
    if not isinstance(numeric_level, int):
        raise ValueError(f"无效的日志级别: {log_level}")
    
    # 创建logs目录
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    # 配置根日志器
    handlers = []
    if console:
        handlers.append(logging.StreamHandler())
    if log_file:
        handlers.append(logging.FileHandler(log_file, encoding='utf-8'))
    
    logging.basicConfig(
        level=numeric_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=handlers
    )


class ProgressTracker:
    """进度跟踪器"""
    
    def __init__(self, progress_file: str = "logs/pipeline_progress.json"):
        self.progress_file = Path(progress_file)
        self.progress = self.load_progress()
    
    def load_progress(self) -> Dict[str, Any]:
        """加载进度文件"""
        if self.progress_file.exists():
            try:
                with open(self.progress_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "start_time": None,
            "total_documents": 0,
            "processed_documents": [],
            "failed_documents": [],
            "current_document": None,
            "last_update": None
        }
    
    def save_progress(self):
        """保存进度"""
        self.progress["last_update"] = datetime.now().isoformat()
        self.progress_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.progress_file, 'w', encoding='utf-8') as f:
            json.dump(self.progress, f, ensure_ascii=False, indent=2)
    
    def start_processing(self, total_documents: int):
        """开始处理"""
        self.progress["start_time"] = datetime.now().isoformat()
        self.progress["total_documents"] = total_documents
        self.progress["processed_documents"] = []
        self.progress["failed_documents"] = []
        self.progress["current_document"] = None
        self.save_progress()
    
    def update_current_document(self, doc_name: str):
        """更新当前处理的文档"""
        self.progress["current_document"] = doc_name
        self.save_progress()
    
    def mark_document_completed(self, doc_name: str, success: bool = True):
        """标记文档完成"""
        if success:
            if doc_name not in self.progress["processed_documents"]:
                self.progress["processed_documents"].append(doc_name)
            if doc_name in self.progress["failed_documents"]:
                self.progress["failed_documents"].remove(doc_name)
        else:
            if doc_name not in self.progress["failed_documents"]:
                self.progress["failed_documents"].append(doc_name)
            if doc_name in self.progress["processed_documents"]:
                self.progress["processed_documents"].remove(doc_name)
        
        self.progress["current_document"] = None
        self.save_progress()
    
    def get_progress_summary(self) -> Dict[str, Any]:
        """获取进度摘要"""
        total = self.progress["total_documents"]
        processed = len(self.progress["processed_documents"])
        failed = len(self.progress["failed_documents"])
        remaining = total - processed - failed
        
        return {
            "total": total,
            "processed": processed,
            "failed": failed,
            "remaining": remaining,
            "success_rate": processed / total if total > 0 else 0,
            "start_time": self.progress["start_time"],
            "current_document": self.progress["current_document"]
        }


class SmartPDFToVectorPipeline:
    """智能PDF到向量数据库的完整流程类"""
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化流程
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.base_dir = Path(config["dataset"]["base_dir"])
        self.output_dir = Path(config["dataset"]["output_dir"])
        
        # 确保输出目录存在
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 初始化进度跟踪器
        self.progress_tracker = ProgressTracker(config["logging"]["file"])
        
        # 设置日志
        setup_logging(
            config["logging"]["level"],
            config["logging"]["file"],
            config["logging"]["console"]
        )
        
        self.logger = logging.getLogger(__name__)
        
        self.logger.info(f"初始化智能PDF到向量流程")
        self.logger.info(f"基础目录: {self.base_dir}")
        self.logger.info(f"输出目录: {self.output_dir}")
    
    def get_manifest_chunk_count(self, manifest_path: str) -> int:
        """从manifest文件获取chunk数量"""
        try:
            from data.da_script.page_reconstruction import analyze_manifest_file
            analysis = analyze_manifest_file(manifest_path)
            if analysis['success']:
                return analysis['chunk_count']
            else:
                self.logger.warning(f"分析manifest文件失败: {analysis.get('error', 'unknown')}")
                return 0
        except Exception as e:
            self.logger.warning(f"无法读取manifest文件chunk数量: {e}")
            return 0
    
    def validate_embedding_data(self, embedding_dir: str, expected_chunk_count: int = None) -> Dict[str, Any]:
        """验证embedding数据的完整性"""
        try:
            embedding_path = Path(embedding_dir)
            pkl_file = embedding_path / "embedding_results.pkl"
            metadata_file = embedding_path / "metadata.json"
            
            if not pkl_file.exists() or not metadata_file.exists():
                return {
                    'is_valid': False,
                    'error': '缺少embedding_results.pkl或metadata.json文件'
                }
            
            # 加载并验证pkl数据
            with open(pkl_file, 'rb') as f:
                pkl_data = pickle.load(f)
            
            embeddings = pkl_data.get('embeddings', [])
            chunks = pkl_data.get('chunks', [])
            
            # 验证数据一致性
            embedding_count = len(embeddings)
            chunk_count = len(chunks)
            
            # 基本验证：embedding和chunks数组一致性
            basic_valid = (embedding_count == chunk_count and 
                          embedding_count > 0 and
                          all(len(emb) > 0 for emb in embeddings))  # 确保embedding不为空
            
            # 如果提供了期望的chunk数量，则进行完整性验证
            if expected_chunk_count is not None:
                completeness_valid = (embedding_count == expected_chunk_count)
                is_valid = basic_valid and completeness_valid
                
                if not completeness_valid:
                    error_msg = f"Embedding数量不匹配: 期望{expected_chunk_count}个，实际{embedding_count}个"
                else:
                    error_msg = None
            else:
                is_valid = basic_valid
                error_msg = None if basic_valid else "Embedding基本验证失败"
            
            return {
                'is_valid': is_valid,
                'embedding_count': embedding_count,
                'chunk_count': chunk_count,
                'expected_chunk_count': expected_chunk_count,
                'pkl_file': str(pkl_file),
                'metadata_file': str(metadata_file),
                'error': error_msg
            }
            
        except Exception as e:
            return {
                'is_valid': False,
                'error': str(e)
            }
    
    def check_milvus_document_complete(self, doc_id: str, collection_name: str, expected_chunk_count: int = None) -> bool:
        """检查文档在Milvus中的数据是否完整"""
        try:
            milvus_config = self.config["milvus"]
            service = MilvusVectorService(
                db_path=milvus_config["db_path"],
                dimension=milvus_config["dimension"]
            )
            
            if not service.client.has_collection(collection_name):
                return False
            
            # 查询特定doc_id的所有记录
            result = service.query_by_metadata(
                collection_name, 
                filter_expr=f'doc_id == "{doc_id}"',
                output_fields=["id"],
                limit=10000  # 设置一个足够大的限制
            )
            
            milvus_count = len(result)
            
            # 如果提供了期望的chunk数，则比较数量
            if expected_chunk_count is not None:
                is_complete = (milvus_count == expected_chunk_count)
                if not is_complete:
                    self.logger.warning(f"Milvus数据不完整: {doc_id}, 期望{expected_chunk_count}个chunk，实际{milvus_count}个")
                return is_complete
            else:
                # 如果没有提供期望数量，只要有记录就认为存在
                return milvus_count > 0
            
        except Exception as e:
            self.logger.warning(f"检查Milvus数据时出错: {doc_id}, 错误: {e}")
            return False
    
    def should_skip_stage(self, stage: str) -> bool:
        """判断是否应该跳过某个阶段"""
        force_restart_from = self.config["processing"].get("force_restart_from")
        
        if not force_restart_from:
            return False
        
        # 定义阶段顺序
        stages = ["reconstruction", "embedding", "milvus"]
        
        if force_restart_from not in stages:
            return False
        
        # 如果当前阶段在强制重启阶段之后，则不跳过
        force_index = stages.index(force_restart_from)
        current_index = stages.index(stage)
        
        return current_index < force_index
    
    def check_document_status(self, doc_id: str, doc_row: Dict[str, str] = None) -> Dict[str, str]:
        """
        检查文档处理状态，包含详细验证
        
        Args:
            doc_id: 文档ID
            doc_row: 文档行信息（可选，用于页数验证）
        
        Returns:
            Dict: 包含各个步骤的状态
        """
        doc_output_dir = self.base_dir / "reconstructed" / doc_id
        
        if not doc_output_dir.exists():
            return {
                "page_reconstruction": "not_started",
                "embedding": "not_started", 
                "milvus_import": "not_started",
                "overall": "not_started"
            }
        
        # 检查页面重构状态（包含页数验证）
        manifest_file = doc_output_dir / "manifest.jsonl"
        if not manifest_file.exists():
            page_reconstruction_status = "not_started"
        else:
            # 验证重构的完整性（如果有文档行信息）
            if doc_row:
                try:
                    from data.da_script.page_reconstruction import get_doc_paths
                    _, pdf_path, _, _ = get_doc_paths(str(self.base_dir), doc_row)
                    validation = validate_reconstruction_completeness(str(manifest_file), pdf_path)
                    
                    if validation.get('is_complete', False):
                        page_reconstruction_status = "completed"
                    else:
                        page_reconstruction_status = "incomplete"
                        self.logger.warning(f"页面重构不完整: {doc_id}, 验证结果: {validation}")
                except Exception as e:
                    self.logger.warning(f"无法验证页面重构完整性: {doc_id}, 错误: {e}")
                    page_reconstruction_status = "completed"  # 降级为旧行为
            else:
                # 没有文档行信息时，简单检查manifest存在即认为完成
                page_reconstruction_status = "completed"
        
        # 检查embedding状态（包含数据验证）
        embedding_dir = doc_output_dir / "embeddings"
        if not embedding_dir.exists():
            embedding_status = "not_started"
        else:
            # 获取期望的chunk数量（从manifest）
            expected_chunk_count = None
            if manifest_file.exists():
                expected_chunk_count = self.get_manifest_chunk_count(str(manifest_file))
            
            # 验证embedding数据
            validation = self.validate_embedding_data(str(embedding_dir), expected_chunk_count)
            if validation.get('is_valid', False):
                embedding_status = "completed"
            else:
                embedding_status = "invalid"
                error_msg = validation.get('error', 'unknown error')
                self.logger.warning(f"Embedding数据无效: {doc_id}, 错误: {error_msg}")
        
        # 检查Milvus导入状态（检查chunk数量是否完整）
        milvus_status = "not_started"
        if embedding_status == "completed":
            try:
                milvus_config = self.config["milvus"]
                collection_name = milvus_config["collection_name"]
                
                # 获取期望的chunk数量（从manifest文件）
                expected_chunk_count = None
                if manifest_file.exists():
                    expected_chunk_count = self.get_manifest_chunk_count(str(manifest_file))
                
                if self.check_milvus_document_complete(doc_id, collection_name, expected_chunk_count):
                    milvus_status = "completed"
                else:
                    milvus_status = "not_started"
            except Exception as e:
                self.logger.warning(f"无法检查Milvus状态: {doc_id}, 错误: {e}")
                milvus_status = "unknown"
        
        
        # 智能重启模式：已完成reconstruction的文档，强制重新执行embedding和milvus
        smart_restart_mode = self.config["processing"].get("smart_restart_mode", False)
        if smart_restart_mode and page_reconstruction_status == "completed":
            self.logger.info(f"智能重启模式：{doc_id} reconstruction已完成，强制重新执行embedding和milvus")
            embedding_status = "not_started"
            milvus_status = "not_started"
        
        # 强制重启逻辑（优先级高于智能重启）
        force_restart_from = self.config["processing"].get("force_restart_from")
        if force_restart_from == "embedding":
            embedding_status = "not_started"
            milvus_status = "not_started"
        elif force_restart_from == "milvus":
            milvus_status = "not_started"
        
        # 确定整体状态
        if page_reconstruction_status == "completed" and embedding_status == "completed" and milvus_status == "completed":
            overall_status = "completed"
        elif page_reconstruction_status == "not_started":
            overall_status = "not_started"
        elif page_reconstruction_status == "completed" and embedding_status == "not_started":
            overall_status = "ready_for_embedding"
        elif embedding_status == "completed" and milvus_status == "not_started":
            overall_status = "ready_for_milvus"
        else:
            overall_status = "in_progress"
        
        return {
            "page_reconstruction": page_reconstruction_status,
            "embedding": embedding_status,
            "milvus_import": milvus_status,
            "overall": overall_status
        }
    
    def step1_page_reconstruction(self, doc_row: Dict[str, str]) -> str:
        """第一步：页面重构"""
        doc_name = doc_row.get('name', 'unknown')
        self.logger.info(f"开始页面重构: {doc_name}")
        
        try:
            reconstruction_config = self.config["reconstruction"]
            
            manifest_path = reconstruct_document_with_chunks(
                str(self.base_dir), 
                doc_row, 
                reconstruction_config["chunk_size"], 
                reconstruction_config["overlap_ratio"], 
                reconstruction_config["internal_chunking"]
            )
            
            self.logger.info(f"页面重构完成: {manifest_path}")
            return manifest_path
            
        except Exception as e:
            self.logger.error(f"页面重构失败: {e}")
            self.logger.error(traceback.format_exc())
            raise
    
    def step2_generate_embeddings(self, manifest_path: str) -> str:
        """第二步：生成Embedding向量"""
        self.logger.info(f"开始生成Embedding向量: {manifest_path}")
        
        # 设置embedding输出目录
        doc_id = Path(manifest_path).parent.name
        embedding_output = self.base_dir / "reconstructed" / doc_id / "embeddings"
        embedding_output.mkdir(parents=True, exist_ok=True)
        
        # 构建embedding命令
        embedding_config = self.config["embedding"]
        max_chunks = embedding_config.get("max_chunks")
        
        # 使用Python模块方式运行embedding
        cmd_parts = [
            "python3", "-m", "src.offline.embedding.run_embedding",
            "--manifest", manifest_path,
            "--output", str(embedding_output),
            "--config-dir", "src/offline/embedding"
        ]
        
        if max_chunks:
            cmd_parts.extend(["--max-chunks", str(max_chunks)])
        
        cmd = " ".join(cmd_parts)
        self.logger.info(f"执行embedding命令: {cmd}")
        
        try:
            # 执行embedding命令，实时输出日志
            import subprocess
            import sys
            
            self.logger.info("开始实时执行embedding命令...")
            
            # 使用Popen进行实时输出
            process = subprocess.Popen(
                cmd, 
                shell=True, 
                stdout=subprocess.PIPE, 
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
                cwd=project_root
            )
            
            # 实时读取并输出日志
            while True:
                output = process.stdout.readline()
                if output == '' and process.poll() is not None:
                    break
                if output:
                    # 去掉换行符并输出
                    line = output.strip()
                    self.logger.info(f"[Embedding] {line}")
                    # 强制刷新输出
                    sys.stdout.flush()
            
            # 获取返回码
            return_code = process.poll()
            
            if return_code == 0:
                self.logger.info(f"Embedding生成完成: {embedding_output}")
                return str(embedding_output)
            else:
                self.logger.error(f"Embedding命令执行失败，返回码: {return_code}")
                raise RuntimeError(f"Embedding命令执行失败，返回码: {return_code}")
                
        except Exception as e:
            self.logger.error(f"Embedding生成失败: {e}")
            raise
    
    def step3_import_to_milvus(self, embedding_dir: str) -> bool:
        """第三步：导入向量到Milvus"""
        self.logger.info(f"开始导入向量到Milvus: {embedding_dir}")
        
        try:
            # 查找固定名称的pkl和metadata文件
            embedding_path = Path(embedding_dir)
            pkl_file = embedding_path / "embedding_results.pkl"
            metadata_file = embedding_path / "metadata.json"
            
            if not pkl_file.exists():
                self.logger.error(f"未找到embedding_results.pkl文件: {pkl_file}")
                return False
            
            if not metadata_file.exists():
                self.logger.error(f"未找到metadata.json文件: {metadata_file}")
                return False
            
            # 使用固定文件名
            pkl_file = str(pkl_file)
            metadata_file = str(metadata_file)
            
            self.logger.info(f"使用pkl文件: {pkl_file}")
            self.logger.info(f"使用metadata文件: {metadata_file}")
            
            # 初始化Milvus服务
            milvus_config = self.config["milvus"]
            milvus_service = MilvusVectorService(
                db_path=milvus_config["db_path"],
                dimension=milvus_config["dimension"]
            )
            
            # 确保集合存在（不删除已存在的数据）
            if not milvus_service.ensure_collection_exists(
                milvus_config["collection_name"], 
                milvus_config["dimension"]
            ):
                self.logger.error(f"确保集合存在失败: {milvus_config['collection_name']}")
                return False
            
            # 加载数据到Milvus
            result = milvus_service.load_from_pkl_and_metadata(
                pkl_file, metadata_file, milvus_config["collection_name"]
            )
            
            if result.get("success"):
                self.logger.info(f"向量导入成功: {result.get('insert_count', 0)} 条记录")
                return True
            else:
                self.logger.error(f"向量导入失败: {result.get('error', 'unknown error')}")
                return False
                
        except Exception as e:
            self.logger.error(f"向量导入失败: {e}")
            self.logger.error(traceback.format_exc())
            return False
    
    def process_single_document(self, doc_row: Dict[str, str], retry_count: int = 0) -> bool:
        """处理单个文档的完整流程"""
        doc_name = doc_row.get('name', 'unknown')
        doc_id = Path(doc_row.get('PDF:FILE', '')).stem
        
        self.logger.info(f"开始处理文档: {doc_name} (重试次数: {retry_count})")
        
        # 检查当前状态
        status = self.check_document_status(doc_id, doc_row)
        self.logger.info(f"文档状态: {status}")
        
        # 更新当前文档
        self.progress_tracker.update_current_document(doc_name)
        
        try:
            # 第一步：页面重构（如果需要）
            if status["page_reconstruction"] != "completed":
                self.logger.info(f"开始页面重构: {doc_name}")
                manifest_path = self.step1_page_reconstruction(doc_row)
                self.logger.info(f"页面重构完成: {manifest_path}")
                # 内存优化：强制垃圾回收
                if self.config["processing"].get("memory_optimization", False):
                    gc.collect()
            else:
                self.logger.info(f"跳过页面重构，已存在: {doc_name}")
                manifest_path = str(self.base_dir / "reconstructed" / doc_id / "manifest.jsonl")
            
            # 第二步：生成Embedding（如果需要）
            if status["embedding"] != "completed":
                self.logger.info(f"开始生成Embedding: {doc_name}")
                embedding_dir = self.step2_generate_embeddings(manifest_path)
                self.logger.info(f"Embedding生成完成: {embedding_dir}")
                # 内存优化：强制垃圾回收
                if self.config["processing"].get("memory_optimization", False):
                    gc.collect()
            else:
                self.logger.info(f"跳过Embedding生成，已存在: {doc_name}")
                embedding_dir = str(self.base_dir / "reconstructed" / doc_id / "embeddings")
            
            # 第三步：导入到Milvus（如果需要）
            if status["milvus_import"] != "completed":
                self.logger.info(f"开始导入到Milvus: {doc_name}")
                success = self.step3_import_to_milvus(embedding_dir)
                if not success:
                    raise RuntimeError("Milvus导入失败")
                self.logger.info(f"Milvus导入完成: {doc_name}")
                # 内存优化：强制垃圾回收
                if self.config["processing"].get("memory_optimization", False):
                    gc.collect()
            else:
                self.logger.info(f"跳过Milvus导入，已完成: {doc_name}")
                success = True
            
            if success:
                self.logger.info(f"文档处理完成: {doc_name}")
                self.progress_tracker.mark_document_completed(doc_name, True)
                return True
            else:
                self.logger.error(f"文档处理失败: {doc_name}")
                self.progress_tracker.mark_document_completed(doc_name, False)
                return False
                
        except Exception as e:
            self.logger.error(f"文档处理异常: {doc_name}, 错误: {e}")
            self.progress_tracker.mark_document_completed(doc_name, False)
            return False
    
    def process_all_documents(self) -> Dict[str, Any]:
        """处理所有文档"""
        self.logger.info("开始处理所有文档")
        
        # 加载PDF列表
        listings = load_pdf_listing(str(self.base_dir))
        self.logger.info(f"找到 {len(listings)} 个文档")
        
        # 过滤已完成的文档
        if self.config["processing"]["skip_existing"]:
            filtered_listings = []
            for doc_row in listings:
                doc_id = Path(doc_row.get('PDF:FILE', '')).stem
                status = self.check_document_status(doc_id, doc_row)
                if status["overall"] == "completed":
                    self.logger.info(f"跳过已完成的文档: {doc_row.get('name')}")
                    continue
                filtered_listings.append(doc_row)
            
            listings = filtered_listings
            self.logger.info(f"过滤后需要处理的文档: {len(listings)} 个")
        
        # 限制处理数量
        if self.config["processing"]["limit"]:
            listings = listings[:self.config["processing"]["limit"]]
            self.logger.info(f"限制处理前 {self.config['processing']['limit']} 个文档")
        
        # 开始进度跟踪
        self.progress_tracker.start_processing(len(listings))
        
        # 处理统计
        total = len(listings)
        success_count = 0
        failed_count = 0
        failed_docs = []
        
        start_time = time.time()
        
        for i, doc_row in enumerate(listings, 1):
            doc_name = doc_row.get('name', 'unknown')
            self.logger.info(f"处理进度: {i}/{total} - {doc_name}")
            
            # 检查是否需要重试
            retry_count = 0
            max_retries = self.config["processing"]["max_retries"]
            
            while retry_count <= max_retries:
                try:
                    success = self.process_single_document(doc_row, retry_count)
                    
                    if success:
                        success_count += 1
                        break
                    else:
                        failed_count += 1
                        failed_docs.append(doc_name)
                        break
                        
                except Exception as e:
                    retry_count += 1
                    if retry_count <= max_retries:
                        self.logger.warning(f"文档处理失败，准备重试 ({retry_count}/{max_retries}): {doc_name}")
                        time.sleep(2 ** retry_count)  # 指数退避
                    else:
                        self.logger.error(f"文档处理最终失败: {doc_name}, 错误: {e}")
                        failed_count += 1
                        failed_docs.append(doc_name)
                        self.progress_tracker.mark_document_completed(doc_name, False)
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # 生成结果统计
        result = {
            "total_documents": total,
            "success_count": success_count,
            "failed_count": failed_count,
            "success_rate": success_count / total if total > 0 else 0,
            "total_time_seconds": total_time,
            "average_time_per_doc": total_time / total if total > 0 else 0,
            "failed_documents": failed_docs
        }
        
        self.logger.info("所有文档处理完成")
        self.logger.info(f"总文档数: {total}")
        self.logger.info(f"成功: {success_count}")
        self.logger.info(f"失败: {failed_count}")
        self.logger.info(f"成功率: {result['success_rate']:.2%}")
        self.logger.info(f"总耗时: {total_time:.2f} 秒")
        self.logger.info(f"平均每文档: {result['average_time_per_doc']:.2f} 秒")
        
        if failed_docs:
            self.logger.warning(f"失败的文档: {failed_docs}")
        
        return result


def load_config(config_file: str) -> Dict[str, Any]:
    """加载配置文件"""
    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config
    except Exception as e:
        print(f"加载配置文件失败: {e}")
        sys.exit(1)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="智能PDF到向量数据库完整流程")
    parser.add_argument(
        "--config", 
        type=str, 
        help="配置文件路径"
    )
    parser.add_argument(
        "--base_dir", 
        type=str, 
        help="数据集基础目录（覆盖配置文件）"
    )
    parser.add_argument(
        "--limit", 
        type=int, 
        help="限制处理的文档数量（覆盖配置文件）"
    )
    parser.add_argument(
        "--collection_name", 
        type=str, 
        help="Milvus集合名称（覆盖配置文件）"
    )
    parser.add_argument(
        "--force_restart_from", 
        type=str, 
        choices=["reconstruction", "embedding", "milvus"],
        help="强制从指定阶段重新开始执行"
    )
    
    args = parser.parse_args()
    
    # 加载配置
    if args.config:
        config = load_config(args.config)
    else:
        # 使用默认配置
        config = {
            "dataset": {
                "base_dir": "bs_challenge_financial_14b_dataset",
                "output_dir": "data/reconstructed"
            },
            "reconstruction": {
                "chunk_mode": True,
                "chunk_size": 1000,
                "overlap_ratio": 0.2,
                "internal_chunking": False
            },
            "embedding": {
                "batch_size": 10,
                "max_chunks": None,
                "model_name": "text-embedding-v1",
                "dimension": 1536
            },
            "milvus": {
                "collection_name": "financial_documents",
                "dimension": 1536,
                "db_path": "milvus_service/data/milvus_vector.db"
            },
            "processing": {
                "limit": None,
                "skip_existing": True,
                "retry_failed": True,
                "max_retries": 3
            },
            "logging": {
                "level": "INFO",
                "file": "logs/pdf_to_vector_pipeline.log",
                "console": True
            }
        }
    
    # 覆盖配置
    if args.base_dir:
        config["dataset"]["base_dir"] = args.base_dir
    if args.limit:
        config["processing"]["limit"] = args.limit
    if args.collection_name:
        config["milvus"]["collection_name"] = args.collection_name
    if args.force_restart_from:
        config["processing"]["force_restart_from"] = args.force_restart_from
    
    # 验证环境变量
    if not os.getenv("QWEN_API_KEY"):
        print("请设置环境变量 QWEN_API_KEY")
        sys.exit(1)
    
    try:
        # 初始化流程
        pipeline = SmartPDFToVectorPipeline(config)
        
        # 处理所有文档
        result = pipeline.process_all_documents()
        
        # 输出结果
        print("\n" + "="*50)
        print("处理结果统计")
        print("="*50)
        print(f"总文档数: {result['total_documents']}")
        print(f"成功: {result['success_count']}")
        print(f"失败: {result['failed_count']}")
        print(f"成功率: {result['success_rate']:.2%}")
        print(f"总耗时: {result['total_time_seconds']:.2f} 秒")
        print(f"平均每文档: {result['average_time_per_doc']:.2f} 秒")
        
        if result['failed_documents']:
            print(f"\n失败的文档:")
            for doc in result['failed_documents']:
                print(f"  - {doc}")
        
        if result['success_count'] > 0:
            print(f"\n✅ 成功处理 {result['success_count']} 个文档")
            sys.exit(0)
        else:
            print(f"\n❌ 所有文档处理失败")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n用户中断处理")
        sys.exit(1)
    except Exception as e:
        print(f"流程执行异常: {e}")
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main() 