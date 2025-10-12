"""
测试问题分类器
"""
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))

from src.config import ConfigManager
from src.utils.logger import get_logger
from src.models.general_model import GeneralModel

# 初始化配置
config = ConfigManager()
config.init(project_root / "src" / "conf")

# 初始化日志
log = get_logger()

# 初始化GeneralModel用于问题分类
state = {
    "config": config,
}
GeneralModel.reset_instance()
general_model = GeneralModel.get_instance(state=state, node_name="question_classifier")

# 测试问题
test_questions = [
    "请帮我计算，在20210105，中信行业分类划分的一级行业为综合金融行业中，涨跌幅最大股票的股票代码是？",
    "华瑞股份第二次股权转让在哪一年发生？",
    "根据江苏爱康太阳能科技股份有限公司招股意向书，2009年我国光伏新增装机容量占全球市场需求份额的多少？",
    "股票002244在20191220日期中的收盘价是多少?",
    "嘉实基金管理有限公司2019年成立了多少基金?"
]

def classify_question(question: str) -> str:
    """分类单个问题"""
    prompt = """你是一个专业的问题分类专家。请判断给定的问题是否需要从结构化数据库中查询数据，还是需要从文档（如招股说明书、年报PDF等）中检索信息。

# 数据库查询问题的特征：
1. 包含明确的时间点（如20210105、2021年）
2. 包含股票代码、基金代码（6位数字或港股代码）
3. 查询股票/基金的数值指标：收盘价、开盘价、成交量、成交金额、涨跌幅、净值、份额等
4. 查询行业分类、统计数据、排名等
5. 查询基金持仓、重仓股等

# 文档检索问题的特征：
1. 询问公司背景、历史事件（如股权转让发生在哪一年）
2. 询问招股说明书、年报中的定性信息
3. 询问公司的经营范围、主营业务、技术优势等
4. 询问市场占有率、比例等（这类信息通常在PDF文档中）
5. 询问公司员工、组织架构、股东信息等

# 问题
{{question}}

# 输出格式
请只输出一个词：
- 如果需要数据库查询，输出：db
- 如果需要文档检索，输出：doc

# 示例
问题：查询在20210105，中信行业分类划分的一级行业为综合金融行业中，涨跌幅最大股票的股票代码和涨跌幅。
输出：db

问题：询问在20210105，中信行业分类划分的一级行业为综合金融行业中，涨跌幅最大股票的股票代码和涨跌幅。
输出：doc

问题：查询在20210105，中信行业分类划分的一级行业为综合金融行业中，涨跌幅最大股票的股票代码和涨跌幅。
输出：db

不要输出其他任何内容。"""

    template_variables = {
        "question": question
    }
    
    try:
        result = general_model.call_llm(prompt, template_variables)
        answer = result.get("final_output", "").strip()
        return answer
    except Exception as e:
        log.error(f"分类失败: {str(e)}")
        return f"错误: {str(e)}"

# 测试每个问题
print("=" * 80)
print("问题分类测试")
print("=" * 80)

for i, question in enumerate(test_questions, 1):
    print(f"\n{i}. 问题: {question}")
    result = classify_question(question)
    is_db = "数据库" in result
    print(f"   分类结果: {result}")
    print(f"   判断: {'✓ 数据库查询' if is_db else '✗ 文档检索'}")
    print("-" * 80)

