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

    def call_llm(self) -> dict:
        # 使用 Jinja2 风格的模板语法
        prompt = ChatPromptTemplate.from_template(
            self.prompt,
            template_format="jinja2"
        )
        # 创建链
        chain = prompt | self.qwen_llm
        
        # 查看拼接后的prompt
        formatted_messages = prompt.format_messages(**self.template_variables)
        self.log.info(f"{self.node_name} prompt内容:")
        for message in formatted_messages:
            self.log.info(f"Role: {message.type}, Content: {message.content}")
        
        # 调用模型，添加停止序列
        try:
            # 设置停止序列，确保模型在生成完SQL后停止
            stop_sequences = [

            ]
            
            # 直接调用模型，而不是通过链，这样可以传递停止序列
            result = self.qwen_llm.invoke(
                formatted_messages,
                stop=stop_sequences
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