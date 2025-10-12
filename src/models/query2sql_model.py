from src.utils.logger import get_logger
from src.models.streaming_adapter import STREAMING_MODELS, StreamingLLMAdapter
from langchain_core.prompts import ChatPromptTemplate
from src.prompts import QUERY_TO_SQL_PROMPT
import threading
from typing import Annotated, TypedDict
from src.config import ConfigManager

# Define the state for query understanding subgraph
class Query2SQLState(TypedDict):
    """State for query understanding subgraph."""
    query: Annotated[str, "query"]
    error: str = None
    config: ConfigManager = None
    query2sql_model: str = None


class Query2SQLModel:
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, state=None, node_name=None):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(Query2SQLModel, cls).__new__(cls)
        return cls._instance
    
    def __init__(self, state, node_name):
        # 避免重复初始化
        if hasattr(self, '_initialized'):
            return
        self._initialized = True
        
        self.log = get_logger()
        self.state = state
        self.node_name = node_name
        self.model = self.get_model_by_node_name(node_name)
        self.prompt = self.get_prompt_by_node_name(node_name)
        self.template_variables = self.get_template_variables_by_node_name(node_name)
        self.qwen_llm = StreamingLLMAdapter(
            model=self.model,
            api_key=self.state["config"].get("api.qwen.api_key"),
            base_url=self.state["config"].get("api.qwen.base_url", ""),
            streaming_models=self.state["config"].get("api.qwen.streaming_models", STREAMING_MODELS),
            stream_enabled=self.state["config"].get("api.qwen.stream_enabled", True),
            **self.state["config"].get("api.qwen.default_params", {})
        )
    
    @classmethod
    def get_instance(cls, state=None, node_name=None):
        """获取单例实例的类方法"""
        if cls._instance is None:
            cls._instance = cls(state, node_name)
        return cls._instance
    
    @classmethod
    def reset_instance(cls):
        """重置单例实例（主要用于测试）"""
        cls._instance = None
    
    def get_model_by_node_name(self, node_name) -> str:
        if node_name == "query2sql":
            return self.state["config"].get("api.qwen.query2sql_model", "deepseek-r1")
        else:
            return None
    
    def get_prompt_by_node_name(self, node_name) -> str:
        if node_name == "query2sql":
            return QUERY_TO_SQL_PROMPT
        else:
            return None
    
    def get_template_variables_by_node_name(self, node_name) -> dict:
        if node_name == "query2sql":
            return {
                "query": self.state.get("query"),
                "database_schema": self.state.get("database_schema", "")
            }
        else:
            return None

    def call_llm(self, template_variables_override: dict = None) -> dict:
        """
        调用LLM生成结果
        
        Args:
            template_variables_override: 可选的模板变量覆盖字典，用于覆盖初始化时的模板变量
        """
        # 使用 Jinja2 风格的模板语法
        prompt = ChatPromptTemplate.from_template(
            self.prompt,
            template_format="jinja2"
        )
        # 创建链
        chain = prompt | self.qwen_llm
        
        # 合并模板变量：默认值 + 覆盖值
        template_vars = self.template_variables.copy()
        if template_variables_override:
            template_vars.update(template_variables_override)
        
        # 查看拼接后的prompt
        formatted_messages = prompt.format_messages(**template_vars)
        self.log.info(f"{self.node_name} prompt内容:")
        for message in formatted_messages:
            self.log.info(f"Role: {message.type}, Content: {message.content}")
        # 启用思考模式（针对支持的模型）
        params = {}
        if self.model in ['qwen-plus-2025-09-11', 'qwen-plus-2025-04-28', 'qwq-plus', 'qwq-32b']:
            params["enable_thinking"] = True
            params["enable_search"] = False
            params["result_format"] = "message"      # 思考模式必需
            params["incremental_output"] = True      # 流式思考模式必需
        try:
            
            result = self.qwen_llm.invoke(
                formatted_messages,
                params=params
            )
            
            # 检查是否有思考过程
            reasoning = None
            if hasattr(result, 'additional_kwargs') and 'reasoning' in result.additional_kwargs:
                reasoning = result.additional_kwargs['reasoning']
                self.log.info(f"{self.node_name}思考过程: {reasoning}")
            
            self.log.info(f"{self.node_name} 完成，结果长度: {len(result.content)}, 结果: {result.content}")
            
            # 返回结果，包括思考过程（如果有）
            result_dict = {"final_output": result.content}
            if reasoning:
                result_dict["final_reasoning"] = reasoning
                
            return result_dict
        except Exception as e:
            self.log.error(f"{self.node_name}失败: {str(e)}")
            raise