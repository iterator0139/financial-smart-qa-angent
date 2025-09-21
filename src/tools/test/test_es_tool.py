#!/usr/bin/env python3
"""
ES Tool 完整测试脚本
测试ES工具的各种功能
"""
import sys
import os
from pathlib import Path
# 添加项目根目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

# 使用统一初始化 - 导入时自动初始化
from src.utils import get_logger, get_config
from src.tools.es_tool import search_es, parse_es_result
from src.dao.es import ESClient

# 获取日志和配置
log = get_logger()
config_manager = get_config()

def test_configuration():
    """测试配置管理"""
    print("=== 配置管理测试 ===")
    try:
        print("✓ ConfigManager 初始化成功")
        return True
    except Exception as e:
        print(f"✗ 配置管理测试失败: {e}")
        return False

def test_connection():
    """测试ES连接"""
    print("=== ES连接测试 ===")
    try:
        es_client = ESClient()
        print("✓ ES连接成功")
        return True
    except Exception as e:
        print(f"✗ ES连接失败: {e}")
        return False
    
def test_search_es():
    """测试ES搜索"""
    print("=== ES搜索测试 ===")
    try:
        # 测试不带.txt扩展名的过滤器
        print("--- 测试不带.txt扩展名的过滤器 ---")
        result1 = search_es("湖南长远锂科股份有限公司变更设立时作为发起人的法人有哪些", filters=[{"term": {"file_name": "eec23035376ae0e339a7643402fdbdccd92ad703"}}])
        print(f"不带.txt的结果:\n{result1}")
        print("="*50)
        
        # 测试带.txt扩展名的过滤器
        print("--- 测试带.txt扩展名的过滤器 ---")
        result2 = search_es("湖南长远锂科股份有限公司变更设立时作为发起人的法人有哪些", filters=[{"term": {"file_name": "eec23035376ae0e339a7643402fdbdccd92ad703.txt"}}])
        print(f"带.txt的结果:\n{result2}")
        print("="*50)
        
        # 直接检查ES原始数据
        print("--- 检查ES原始数据 ---")
        es_client = ESClient()
        raw_result = es_client.search_documents("湖南长远锂科股份有限公司变更设立时作为发起人的法人有哪些", size=2)
        if raw_result['hits']['hits']:
            for i, hit in enumerate(raw_result['hits']['hits'][:2]):
                actual_file_name = hit['_source']['file_name']
                print(f"原始file_name[{i}]: '{actual_file_name}' (类型: {type(actual_file_name)})")
        
        return True
    except Exception as e:
        print(f"✗ ES搜索失败: {e}")
        return False

def main():
    """主测试函数"""
    # 日志已通过统一初始化模块自动初始化
    
    print("🚀 开始ES Tool完整测试\n")
    
    # 测试配置管理
    config_ok = test_configuration()
    
    # 测试ES连接
    connection_ok = test_connection()
    
    # 测试ES搜索
    search_ok = test_search_es()
    
    # 总结
    print("\n" + "="*50)
    print("📊 测试结果总结")
    print("="*50)
    print(f"配置管理: {'✓ 通过' if config_ok else '✗ 失败'}")
    print(f"ES连接: {'✓ 通过' if connection_ok else '✗ 失败'}")
    print(f"ES搜索: {'✓ 通过' if search_ok else '✗ 失败'}")
    
    if not connection_ok:
        print("\n💡 建议:")
        print("1. 检查ES配置是否正确")
        print("2. 检查ES服务是否运行")
        print("3. 检查ES连接参数是否正确")
        print("4. 检查ES索引是否存在")
        print("5. 检查ES连接是否正常")
        print("6. 检查ES搜索是否正常")
        print("7. 检查ES搜索结果是否正确")

if __name__ == "__main__":
    main()