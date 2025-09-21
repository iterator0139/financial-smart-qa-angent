"""
离线Embedding模块使用示例

展示如何使用离线embedding模块处理manifest.jsonl文件
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.offline.embedding import (
    ConfigLoader, 
    ManifestDataLoader, 
    AliyunEmbeddingClient, 
    EmbeddingProcessor
)


def example_basic_usage():
    """基本使用示例"""
    print("=" * 60)
    print("基本使用示例")
    print("=" * 60)
    
    # 1. 加载配置
    print("\n1. 加载配置...")
    config_loader = ConfigLoader("src/conf")
    config = config_loader.load_embedding_config()
    
    print(f"配置加载完成，批处理大小: {config['embedding']['batch_size']}")
    
    # 2. 验证配置
    print("\n2. 验证配置...")
    validation = config_loader.validate_config(config)
    if validation["valid"]:
        print("✓ 配置验证通过")
    else:
        print("✗ 配置验证失败:")
        for error in validation["errors"]:
            print(f"  - {error}")
        return
    
    # 3. 数据加载器示例
    print("\n3. 数据加载器示例...")
    manifest_path = "bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl"
    
    if not Path(manifest_path).exists():
        print(f"⚠️  Manifest文件不存在: {manifest_path}")
        print("请确保文件路径正确")
        return
    
    data_loader = ManifestDataLoader(manifest_path)
    
    # 获取统计信息
    stats = data_loader.get_statistics()
    print(f"数据统计: {stats}")
    
    # 验证数据
    validation = data_loader.validate_chunks()
    if validation["valid"]:
        print("✓ 数据验证通过")
    else:
        print("✗ 数据验证失败:")
        for error in validation["errors"]:
            print(f"  - {error}")
        return
    
    # 4. 阿里云客户端示例
    print("\n4. 阿里云客户端示例...")
    try:
        aliyun_config = config_loader.get_aliyun_config()
        client = AliyunEmbeddingClient(config=aliyun_config)
        
        model_info = client.get_model_info()
        print(f"模型信息: {model_info}")
        
    except Exception as e:
        print(f"⚠️  阿里云客户端初始化失败: {e}")
        print("请检查API密钥配置")
        return
    
    # 5. 处理器示例
    print("\n5. 处理器示例...")
    processor = EmbeddingProcessor(
        manifest_path=manifest_path,
        config=config,
        output_dir="data/embeddings"
    )
    
    print("✓ 处理器初始化完成")
    
    # 6. 获取处理状态
    print("\n6. 获取处理状态...")
    status = processor.get_processing_status()
    print(f"处理状态: {status}")
    
    print("\n基本使用示例完成！")


def example_advanced_usage():
    """高级使用示例"""
    print("\n" + "=" * 60)
    print("高级使用示例")
    print("=" * 60)
    
    # 1. 自定义配置
    print("\n1. 自定义配置示例...")
    custom_config = {
        "embedding": {
            "batch_size": 5,  # 较小的批处理大小
            "max_text_length": 1024,  # 限制文本长度
            "vector_format": "pickle"  # 使用pickle格式
        }
    }
    
    print(f"自定义配置: {custom_config}")
    
    # 2. 数据过滤示例
    print("\n2. 数据过滤示例...")
    manifest_path = "bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl"
    
    if Path(manifest_path).exists():
        data_loader = ManifestDataLoader(manifest_path)
        
        # 按文档ID过滤
        doc_id = "0b46f7a2d67b5b59ad67cafffa0e12a9f0837790"
        filtered_chunks = data_loader.filter_by_doc_id(doc_id)
        print(f"文档 {doc_id} 包含 {len(filtered_chunks)} 个chunk")
        
        # 按页码过滤
        page_chunks = data_loader.filter_by_page_no(1)
        print(f"第1页包含 {len(page_chunks)} 个chunk")
        
        # 导出为DataFrame
        df = data_loader.export_to_dataframe()
        print(f"DataFrame形状: {df.shape}")
    
    # 3. 批量处理示例
    print("\n3. 批量处理示例...")
    print("可以使用以下命令进行批量处理:")
    print("python src/offline/embedding/run_embedding.py \\")
    print("  --manifest bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl \\")
    print("  --output data/embeddings \\")
    print("  --batch-size 5 \\")
    print("  --max-chunks 100 \\")
    print("  --log-level INFO")
    
    # 4. 测试模式示例
    print("\n4. 测试模式示例...")
    print("验证配置和数据:")
    print("python src/offline/embedding/run_embedding.py \\")
    print("  --manifest bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl \\")
    print("  --validate-only")
    
    print("试运行模式:")
    print("python src/offline/embedding/run_embedding.py \\")
    print("  --manifest bs_challenge_financial_14b_dataset/reconstructed/0b46f7a2d67b5b59ad67cafffa0e12a9f0837790/manifest.jsonl \\")
    print("  --dry-run")
    
    print("\n高级使用示例完成！")


def example_error_handling():
    """错误处理示例"""
    print("\n" + "=" * 60)
    print("错误处理示例")
    print("=" * 60)
    
    # 1. 配置错误处理
    print("\n1. 配置错误处理...")
    try:
        config_loader = ConfigLoader("nonexistent_dir")
        config = config_loader.load_config("nonexistent_config")
        print(f"配置: {config}")
    except Exception as e:
        print(f"✓ 配置错误被正确捕获: {type(e).__name__}: {e}")
    
    # 2. 数据错误处理
    print("\n2. 数据错误处理...")
    try:
        data_loader = ManifestDataLoader("nonexistent_file.jsonl")
        chunks = data_loader.load_chunks()
        print(f"Chunks: {len(chunks)}")
    except FileNotFoundError as e:
        print(f"✓ 文件不存在错误被正确捕获: {e}")
    
    # 3. API错误处理
    print("\n3. API错误处理...")
    try:
        client = AliyunEmbeddingClient(api_key="invalid_key")
        embeddings = client.get_embeddings(["测试文本"])
        print(f"Embeddings: {len(embeddings)}")
    except Exception as e:
        print(f"✓ API错误被正确捕获: {type(e).__name__}: {e}")
    
    print("\n错误处理示例完成！")


def main():
    """主函数"""
    print("离线Embedding模块使用示例")
    print("请确保已设置环境变量 ALIYUN_API_KEY")
    print("请确保manifest.jsonl文件路径正确")
    
    try:
        # 运行示例
        example_basic_usage()
        example_advanced_usage()
        example_error_handling()
        
        print("\n" + "=" * 60)
        print("所有示例运行完成！")
        print("=" * 60)
        
    except KeyboardInterrupt:
        print("\n用户中断，程序退出")
    except Exception as e:
        print(f"\n程序执行失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main() 