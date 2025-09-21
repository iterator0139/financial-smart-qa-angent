"""
离线Embedding生产主程序

用于执行离线embedding生产任务
"""

import os
import sys
import argparse
import logging
from pathlib import Path
from typing import Dict, Any

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from .config_loader import ConfigLoader
from .processor import EmbeddingProcessor
from .data_loader import ManifestDataLoader

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('logs/embedding_production.log', encoding='utf-8')
    ]
)

logger = logging.getLogger(__name__)


def setup_logging(log_level: str = "INFO", log_file: str = None):
    """设置日志配置"""
    numeric_level = getattr(logging, log_level.upper(), None)
    if not isinstance(numeric_level, int):
        raise ValueError(f"无效的日志级别: {log_level}")
    
    # 创建logs目录
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    # 配置根日志器
    logging.basicConfig(
        level=numeric_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_file or "logs/embedding_production.log", encoding='utf-8')
        ]
    )


def validate_environment():
    """验证运行环境"""
    logger.info("验证运行环境...")

    # 检查环境变量
    api_key = os.getenv("QWEN_API_KEY")
    if not api_key:
        logger.error("环境变量QWEN_API_KEY未设置")
        return False

    logger.info("环境变量检查通过")
    return True


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="离线Embedding生产工具")
    parser.add_argument(
        "--manifest", 
        type=str, 
        required=True,
        help="manifest.jsonl文件路径"
    )
    parser.add_argument(
        "--output", 
        type=str, 
        default="data/embeddings",
        help="输出目录"
    )
    parser.add_argument(
        "--config-dir",
        type=str,
        default=".",
        help="配置文件目录"
    )
    parser.add_argument(
        "--max-chunks", 
        type=int, 
        help="最大处理chunk数量（用于测试）"
    )
    parser.add_argument(
        "--batch-size", 
        type=int, 
        default=10,
        help="批处理大小"
    )
    parser.add_argument(
        "--log-level", 
        type=str, 
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="日志级别"
    )
    parser.add_argument(
        "--validate-only", 
        action="store_true",
        help="仅验证配置和数据，不执行处理"
    )
    parser.add_argument(
        "--dry-run", 
        action="store_true",
        help="试运行模式，不调用API"
    )
    
    args = parser.parse_args()
    
    # 设置日志
    setup_logging(args.log_level)
    
    logger.info("=" * 60)
    logger.info("离线Embedding生产工具启动")
    logger.info("=" * 60)
    
    try:
        # 验证环境
        if not validate_environment():
            logger.error("环境验证失败，程序退出")
            return 1
        
        # 加载配置
        logger.info("加载配置文件...")
        config_loader = ConfigLoader(args.config_dir)
        config = config_loader.load_embedding_config()
        
        # 验证配置
        logger.info("验证配置...")
        validation_result = config_loader.validate_config(config)
        if not validation_result["valid"]:
            logger.error("配置验证失败:")
            for error in validation_result["errors"]:
                logger.error(f"  - {error}")
            return 1
        
        if validation_result["warnings"]:
            logger.warning("配置警告:")
            for warning in validation_result["warnings"]:
                logger.warning(f"  - {warning}")
        
        # 更新配置
        if args.batch_size:
            config["embedding"]["batch_size"] = args.batch_size
        
        # 验证输入文件
        manifest_path = Path(args.manifest)
        if not manifest_path.exists():
            logger.error(f"Manifest文件不存在: {manifest_path}")
            return 1
        
        logger.info(f"Manifest文件: {manifest_path}")
        logger.info(f"输出目录: {args.output}")
        logger.info(f"批处理大小: {config['embedding']['batch_size']}")
        
        # 如果只是验证，则退出
        if args.validate_only:
            logger.info("配置和数据验证完成，程序退出")
            return 0
        
        # 初始化数据加载器
        logger.info("初始化数据加载器...")
        data_loader = ManifestDataLoader(str(manifest_path))
        
        # 获取数据统计
        stats = data_loader.get_statistics()
        logger.info(f"数据统计: {stats}")
        
        # 验证数据
        validation = data_loader.validate_chunks()
        if not validation["valid"]:
            logger.error("数据验证失败:")
            for error in validation["errors"]:
                logger.error(f"  - {error}")
            return 1
        
        if validation["warnings"]:
            logger.warning("数据警告:")
            for warning in validation["warnings"]:
                logger.warning(f"  - {warning}")
        
        # 试运行模式
        if args.dry_run:
            logger.info("试运行模式，跳过实际处理")
            logger.info("配置和数据验证完成")
            return 0
        
        # 初始化处理器
        logger.info("初始化Embedding处理器...")
        processor = EmbeddingProcessor(
            manifest_path=str(manifest_path),
            config=config,
            output_dir=args.output
        )
        
        # 执行处理
        logger.info("开始处理...")
        result = processor.process_all_chunks(
            filter_type="chunk",
            save_intermediate=True,
            max_chunks=args.max_chunks
        )
        
        if result["success"]:
            logger.info("=" * 60)
            logger.info("处理完成！")
            logger.info("=" * 60)
            logger.info(f"成功处理: {result['total_chunks']} 个chunk")
            logger.info(f"向量维度: {result['embedding_dimension']}")
            logger.info(f"输出文件:")
            for file_type, file_path in result['files'].items():
                if file_path:
                    logger.info(f"  {file_type}: {file_path}")
            
            # 获取处理状态
            status = processor.get_processing_status()
            logger.info(f"处理状态: {status}")
            
            return 0
        else:
            logger.error(f"处理失败: {result.get('error', '未知错误')}")
            return 1
            
    except KeyboardInterrupt:
        logger.info("用户中断，程序退出")
        return 130
    except Exception as e:
        logger.error(f"程序执行失败: {str(e)}", exc_info=True)
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code) 