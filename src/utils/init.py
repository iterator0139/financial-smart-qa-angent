"""
统一初始化模块
在模块导入时自动处理日志和配置的初始化
"""

import os
import logging
import threading
from pathlib import Path

# 处理可选依赖
try:
    from dotenv import load_dotenv
    HAS_DOTENV = True
except ImportError:
    HAS_DOTENV = False

# 全局锁，确保只初始化一次
_init_lock = threading.Lock()
_initialized = False

def _auto_init():
    """
    自动初始化日志和配置系统
    这个函数是幂等的，可以安全地多次调用
    """
    global _initialized
    
    if _initialized:
        return
    
    with _init_lock:
        if _initialized:
            return
        
        try:
            # 1. 确定项目根目录
            project_root = Path(__file__).resolve().parent.parent.parent
            
            # 2. 加载环境变量（如果dotenv可用）
            if HAS_DOTENV:
                env_path = project_root / ".env"
                if env_path.exists():
                    load_dotenv(env_path)
            
            # 3. 初始化日志系统
            from src.utils.logger import logger
            logger.init(log_level=logging.INFO)
            
            # 4. 初始化配置管理器
            from src.config import ConfigManager
            config_manager = ConfigManager()
            config_dir = project_root / "src" / "conf"
            if config_dir.exists():
                config_manager.init(config_dir)
            
            _initialized = True
            
        except Exception as e:
            # 如果初始化失败，记录错误但不抛出异常
            print(f"Warning: Auto initialization failed: {e}")

def get_logger(name=None):
    """
    获取日志器
    
    Args:
        name: 日志器名称，如果为None则使用调用者的模块名称
        
    Returns:
        Logger: 日志器实例
    """
    from src.utils.logger import get_logger as _get_logger
    return _get_logger(name)

def get_config():
    """
    获取配置管理器
    
    Returns:
        ConfigManager: 配置管理器实例
    """
    from src.config import ConfigManager
    return ConfigManager()

# 在模块导入时自动初始化
_auto_init() 