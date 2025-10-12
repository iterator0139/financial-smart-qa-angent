"""
离线SQL生成评估模块

提供SQL生成、Ground Truth构建和准确性评估的完整工具链。
"""

from .sql_generation_eval import SQLGenerationEvaluator
from .sql_groundtruth_generator import SQLGroundTruthGenerator
from .sql_accuracy_evaluator import SQLAccuracyEvaluator

__all__ = [
    'SQLGenerationEvaluator',
    'SQLGroundTruthGenerator',
    'SQLAccuracyEvaluator',
]

__version__ = '1.0.0'

