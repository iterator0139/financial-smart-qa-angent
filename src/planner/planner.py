import sys
from pathlib import Path
import logging
from typing import TypedDict, List, Dict, Optional, Any, Annotated, Literal
from dataclasses import dataclass, field
from datetime import datetime
import json
import hashlib
from abc import ABC, abstractmethod
from pydantic import BaseModel
from langchain_core.prompts import PromptTemplate
from langchain_core.tools import Tool
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langchain_core.callbacks import BaseCallbackHandler
import re
from dotenv import load_dotenv
import inspect
import json

from src.planner.response_parser import StepParser, ActionStep

# 加载环境变量
load_dotenv()

# Add project root to path first
project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))
    

# Now import local modules
from src.models.streaming_adapter import StreamingLLMAdapter
from src.utils.logger import get_logger
from src.config.config_manager import ConfigManager
from src.tools.db_tool import query_db, check_db_info
from src.tools.embedding_tool import embedding_search
from src.tools.es_tool import search_es
from src.tools.query2sql import query_to_sql
from src.tools.common_tool import get_conterxt_info, select_file, finish
from src.prompts import REACT_PROMPT

logger = get_logger()

tools = [
    Tool(
        name="ESSearch",
        description="Search the ES index， parameter of function is a query str, return the result str",
        func=search_es
    ),
    Tool(
        name="QueryDB",
        description="Query the DB,  parameter of function is a SQL query, return the result",
        func=query_db
    ),
    Tool(
        name="EmbeddingSearch",
        description="Search the embedding index, input is a query str and doc_filter str for filter the doc by doc_id, return the result str",
        func=embedding_search
    ),
    Tool(
        name="QueryToSQL",
        description="Query the DB to SQL, input is a query str, return the SQL str",
        func=query_to_sql
    ),
    Tool(
        name="SelectFile",
        description="Select the file, input is a query str, return the doc id str",
        func=select_file
    ),
    Tool(
        name="CheckDBInfo",
        description="Check the DB info, return the DB info",
        func=check_db_info
    ),

    Tool(
        name="GetContextInfo",
        description="Get the context info, return the context info",
        func=get_conterxt_info
    ),
    Tool(
        name="Finish[SUPPORTS]",
        description="Finish the task, return the result",
        func=finish
    ),
]

# 定义状态类型
class AgentState(TypedDict):
    """Agent执行状态"""
    messages: List[Dict[str, Any]]  # 消息历史
    current_step: int  # 当前步骤
    max_steps: int  # 最大步骤数
    scratchpad: str  # 推理过程记录
    tool_results: List[Dict[str, Any]]  # 工具执行结果
    final_answer: Optional[str]  # 最终答案
    error: Optional[str]  # 错误信息
    is_finished: bool  # 是否完成


class ResponseFormat(BaseModel):
    """Response format for the agent."""
    result: str


class ToolExecutionCallback(BaseCallbackHandler):
    """工具执行回调处理器，用于监控工具调用"""
    
    def __init__(self):
        self.log = get_logger()
        self.tool_calls = []
        self.current_tool = None
    
    def on_tool_start(self, serialized: Dict[str, Any], input_str: str, **kwargs):
        """工具开始执行时的回调"""
        tool_name = serialized.get("name", "unknown")
        self.log.info(f"[TOOL_START] {tool_name} 开始执行")
        self.log.info(f"[TOOL_INPUT] {tool_name} 输入: {input_str}")
        
        self.current_tool = {
            "name": tool_name,
            "input": input_str,
            "start_time": datetime.now()
        }
    
    def on_tool_end(self, output: str, **kwargs):
        """工具执行结束时的回调"""
        if self.current_tool:
            tool_name = self.current_tool["name"]
            end_time = datetime.now()
            duration = (end_time - self.current_tool["start_time"]).total_seconds()
            
            self.log.info(f"[TOOL_END] {tool_name} 执行完成 (耗时: {duration:.2f}s)")
            self.log.info(f"[TOOL_OUTPUT] {tool_name} 输出: {output}")
            
            self.tool_calls.append({
                **self.current_tool,
                "output": output,
                "end_time": end_time,
                "duration": duration
            })
            self.current_tool = None
    
    def on_tool_error(self, error: str, **kwargs):
        """工具执行错误时的回调"""
        if self.current_tool:
            tool_name = self.current_tool["name"]
            self.log.error(f"[TOOL_ERROR] {tool_name} 执行失败: {error}")
            
            self.tool_calls.append({
                **self.current_tool,
                "error": error,
                "end_time": datetime.now()
            })
            self.current_tool = None
    
    def on_llm_start(self, serialized: Dict[str, Any], prompts: List[str], **kwargs):
        """LLM开始执行时的回调"""
        self.log.info(f"[LLM_START] 模型开始推理")
    
    def on_llm_end(self, response, **kwargs):
        """LLM执行结束时的回调"""
        self.log.info(f"[LLM_END] 模型推理完成")
    
    def on_llm_error(self, error: str, **kwargs):
        """LLM执行错误时的回调"""
        self.log.error(f"[LLM_ERROR] 模型推理失败: {error}")
    
    def get_tool_execution_summary(self):
        """获取工具执行摘要"""
        return {
            "total_tools": len(self.tool_calls),
            "tools": self.tool_calls
        }


class CustomReActAgent:
    """
    自定义ReAct Agent实现
    
    基于流式输出和工具调用中断模式，支持：
    - 流式推理过程
    - 工具调用中断和回填
    - 状态管理
    - 错误处理
    - 详细的执行日志
    - 可定制的推理步骤
    """
    
    def __init__(
        self,
        model_name: str = "qwen-turbo",
        tools: Optional[List[Tool]] = None,
        prompt: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
        max_steps: int = 10,
        **kwargs
    ):
        """
        初始化自定义ReAct Agent
        
        Args:
            model_name: 模型名称
            tools: 工具列表
            prompt: 自定义prompt
            config: 配置管理器
            max_steps: 最大推理步骤数
            **kwargs: 其他参数
        """
        self.model_name = model_name
        self.tools = tools or []
        self.prompt = prompt or REACT_PROMPT
        self.config = config
        self.max_steps = max_steps
        self.log = get_logger()
        
        # 初始化单步解析器
        self.step_parser = StepParser(self.log)
        
        # 初始化回调处理器
        self.callback_handler = ToolExecutionCallback()
        
        # 初始化模型
        self.llm = StreamingLLMAdapter(
            model=model_name,
            api_key=self.config.get("api.qwen.api_key"),
            base_url=self.config.get("api.qwen.base_url"),
            streaming_models=self.config.get("api.qwen.streaming_models"),
            stream_enabled=self.config.get("api.qwen.stream_enabled"),
            default_params=self.config.get("api.qwen.default_params"),
            **kwargs
        )
        
        # 创建工具映射
        self.tool_map = {tool.name: tool for tool in self.tools}
        
        self.log.info(f"Custom ReAct Agent initialized with model: {model_name}, max_steps: {max_steps}")
    
    def _build_prompt(self, state: AgentState) -> str:
        """
        构建完整的prompt
        
        Args:
            state: 当前状态
            
        Returns:
            完整的prompt字符串
        """
        # 获取工具描述和完整签名信息
        tools_description = "\n".join([
            self._format_tool_info(tool)
            for tool in self.tools
        ])
        
        # 获取用户输入
        user_input = ""
        if state["messages"]:
            user_input = state["messages"][-1].get("content", "")
        
        # 构建prompt
        prompt = self.prompt.format(
            tools=tools_description,
            input=user_input,
            agent_scratchpad=state["scratchpad"]
        )
        
        return prompt
    
    def _format_tool_info(self, tool: Tool) -> str:
        """
        格式化工具信息，包含函数签名
        
        Args:
            tool: LangChain Tool对象
            
        Returns:
            格式化的工具信息字符串
        """
        # 基本信息
        info = f"- {tool.name}: {tool.description}"
        
        # 获取函数签名
        try:
            sig = inspect.signature(tool.func)
            params_info = []
            
            for name, param in sig.parameters.items():
                # 格式化参数信息
                param_str = f"{name}"
                if param.annotation != param.empty:
                    # 简化类型显示
                    type_str = str(param.annotation)
                    type_str = type_str.replace("typing.", "").replace("<class '", "").replace("'>", "")
                    param_str += f": {type_str}"
                if param.default != param.empty:
                    param_str += f" = {param.default}"
                params_info.append(param_str)
            
            if params_info:
                info += f"\n  Parameters: {', '.join(params_info)}"
            else:
                info += f"\n  Parameters: None"
                
        except Exception as e:
            self.log.warning(f"无法获取工具 {tool.name} 的签名信息: {e}")
        
        return info
    
    def _parse_streaming_response(self, response_stream) -> Dict[str, Any]:
        """
        解析流式响应，检测完整的行动步骤并中断
        
        Args:
            response_stream: 流式响应生成器
            
        Returns:
            解析结果字典
        """
        # 重置解析器状态
        self.step_parser.reset()
        
        try:
            for chunk in response_stream:
                # 处理思考模式的chunk结构
                content = ""
                
                # 处理标准的LangChain chunk对象
                if hasattr(chunk, 'message') and hasattr(chunk.message, 'content'):
                    content = chunk.message.content
                elif hasattr(chunk, 'content'):
                    content = chunk.content
                elif hasattr(chunk, 'text'):
                    content = chunk.text
                elif isinstance(chunk, str):
                    content = chunk
                else:
                    # 尝试获取chunk的内容
                    try:
                        if hasattr(chunk, 'message'):
                            content = chunk.message.content if hasattr(chunk.message, 'content') else str(chunk)
                        else:
                            content = str(chunk)
                    except Exception as e:
                        self.log.warning(f"无法解析chunk内容: {e}, chunk类型: {type(chunk)}")
                        content = ""
                
                if content:
                    # 使用单步解析器解析chunk
                    step = self.step_parser.feed_chunk(content)
                    
                    # 如果检测到完整步骤，立即返回
                    if step.is_complete:
                        self.log.info(f"检测到完整步骤: T={step.thought[:20]}..., A={step.action}, AI={step.action_input[:30]}...")
                        return {
                            "thought": step.thought,
                            "action": step.action,
                            "action_type": step.action_type,
                            "action_input": step.action_input,
                            "full_response": self.step_parser.buffer
                        }
            
            # 流式响应结束，但没有检测到完整步骤
            # 尝试从当前buffer解析部分结果
            partial_step = self.step_parser._create_continue_step()
            return {
                "thought": partial_step.thought,
                "action": partial_step.action,
                "action_type": partial_step.action_type or "continue",
                "action_input": partial_step.action_input,
                "full_response": partial_step.full_response
            }
                
        except Exception as e:
            self.log.error(f"Failed to parse streaming response: {e}")
            return {
                "thought": "",
                "action": "",
                "action_type": "error",
                "action_input": str(e),
                "full_response": getattr(self.step_parser, 'buffer', '')
            }
    

    

    


    def _execute_tool(self, tool_name: str, tool_input: str) -> str:
        """
        执行工具
        
        Args:
            tool_name: 工具名称
            tool_input: 工具输入（JSON格式字符串）
            
        Returns:
            工具执行结果
        """
        try:
            if tool_name not in self.tool_map:
                return f"Error: Tool '{tool_name}' not found"
            tool = self.tool_map[tool_name]
            # 检查工具是否需要参数
            sig = inspect.signature(tool.func)
            param_names = list(sig.parameters.keys())
            if len(param_names) == 0:
                # 工具不需要参数
                result = tool.func()
            else:
                # 解析JSON输入
                try:
                    # 尝试解析为JSON
                    if tool_input.strip().startswith('{') and tool_input.strip().endswith('}'):
                        parsed_input = json.loads(tool_input)
                        self.log.info(f"[TOOL_EXECUTION] 解析JSON输入: {parsed_input}")
                        
                        # 简单处理：如果JSON只有一个值，使用该值；否则按关键字传递
                        if len(parsed_input) == 1:
                            result = tool.func(list(parsed_input.values())[0])
                        else:
                            result = tool.func(**parsed_input)
                    else:
                        result = tool.func(tool_input)
                except json.JSONDecodeError:
                    self.log.warning(f"[TOOL_EXECUTION] JSON解析失败，使用原始字符串: {tool_input}")
                    result = tool.func(tool_input)
            self.log.info(f"[TOOL_EXECUTION] 工具 {tool_name} 执行成功: {result}")
            return str(result)
        except Exception as e:
            error_msg = f"Tool execution failed: {str(e)}"
            self.log.error(f"[TOOL_EXECUTION] {error_msg}")
            return error_msg
    

    
    def invoke(self, input_text: str) -> Dict[str, Any]:
        """
        执行agent推理（流式模式）
        
        Args:
            input_text: 输入文本
        Returns:
            agent执行结果
        """
        try:
            self.log.info(f"[AGENT_START] 开始执行Agent推理")
            self.log.info(f"[AGENT_INPUT] 输入: {input_text}")
            
            # 初始化状态
            state = {
                "messages": [{"role": "user", "content": input_text}],
                "current_step": 0,
                "max_steps": self.max_steps,
                "scratchpad": "",
                "tool_results": [],
                "final_answer": None,
                "error": None,
                "is_finished": False
            }
            
            # 主推理循环 - 每个步骤是一个完整的思考-行动-观察循环
            while not state["is_finished"] and state["current_step"] < state["max_steps"]:
                state["current_step"] += 1
                self.log.info(f"[AGENT_STEP] 步骤 {state['current_step']} - 开始推理")
                
                # 构建prompt（包含之前所有的推理历史）
                full_prompt = self._build_prompt(state)
                
                # 一次性流式调用LLM，让模型完整输出
                response_stream = self.llm.stream(full_prompt)
                
                # 流式监控，检测完整的Action步骤（Thought + Action + ActionInput）
                parsed_response = self._parse_streaming_response(response_stream)
                
                self.log.info(f"[AGENT_STEP] 解析结果: {parsed_response}")
                
                if parsed_response["action_type"] == "finish":
                    # 完成推理
                    # 更新scratchpad（标准格式）
                    if parsed_response["thought"]:
                        state["scratchpad"] += f"\nThought {state['current_step']}: {parsed_response['thought']}"
                    if parsed_response["action"]:
                        state["scratchpad"] += f"\nAction {state['current_step']}: {parsed_response['action']}"
                    if parsed_response["action_input"]:
                        state["scratchpad"] += f"\nActionInput {state['current_step']}: {parsed_response['action_input']}"
                    
                    state["final_answer"] = parsed_response["action_input"]
                    state["is_finished"] = True
                    self.log.info(f"[AGENT_STEP] 推理完成，最终答案: {state['final_answer']}")
                    
                elif parsed_response["action_type"] == "tool":
                    # 执行工具
                    # 更新scratchpad（标准格式）
                    if parsed_response["thought"]:
                        state["scratchpad"] += f"\nThought {state['current_step']}: {parsed_response['thought']}"
                    if parsed_response["action"]:
                        state["scratchpad"] += f"\nAction {state['current_step']}: {parsed_response['action']}"
                    if parsed_response["action_input"]:
                        state["scratchpad"] += f"\nActionInput {state['current_step']}: {parsed_response['action_input']}"
                    
                    # 执行工具
                    tool_name = parsed_response["action"].strip()
                    tool_input = parsed_response["action_input"]
                    tool_result = self._execute_tool(tool_name, tool_input)
                    
                    # 记录工具结果
                    state["tool_results"].append({
                        "tool": tool_name,
                        "input": tool_input,
                        "output": tool_result,
                        "step": state["current_step"]
                    })
                    
                    # 添加观察结果到scratchpad（这是关键 - 工具结果会影响下一轮LLM调用）
                    state["scratchpad"] += f"\nObservation {state['current_step']}: {tool_result}"
                    
                    self.log.info(f"[AGENT_STEP] 工具执行完成: {tool_name}({tool_input}) -> {tool_result}")
                    # 继续下一个步骤（下一次循环将包含这个Observation）
                    
                elif parsed_response["action_type"] == "continue":
                    # 没有检测到完整的Action - 这种情况下跳过这个步骤
                    # 但会消耗一个步骤计数（防止无限循环）
                    self.log.warning(f"[AGENT_STEP] 步骤 {state['current_step']} 未检测到完整Action，跳过此步骤")
                    
                elif parsed_response["action_type"] == "error":
                    # 发生错误
                    state["error"] = parsed_response["action_input"]
                    state["is_finished"] = True
                    self.log.error(f"[AGENT_STEP] 解析错误: {parsed_response['action_input']}")
            
            # 检查是否超时
            if not state["is_finished"] and state["current_step"] >= state["max_steps"]:
                state["error"] = f"Maximum steps ({state['max_steps']}) reached"
                state["is_finished"] = True
            
            self.log.info(f"[AGENT_END] Agent推理完成")
            
            # 构建返回结果
            response = {
                "final_answer": state.get("final_answer"),
                "error": state.get("error"),
                "scratchpad": state.get("scratchpad"),
                "tool_results": state.get("tool_results", []),
                "steps_taken": state.get("current_step", 0)
            }
            
            # 添加工具执行摘要
            if self.callback_handler:
                tool_summary = self.callback_handler.get_tool_execution_summary()
                response["tool_execution_summary"] = tool_summary
                self.log.info(f"[TOOL_SUMMARY] 工具执行摘要: {tool_summary}")
            
            return response
            
        except Exception as e:
            self.log.error(f"[AGENT_ERROR] Agent执行失败: {e}")
            raise
    
    def stream(self, input_text: str):
        """
        流式执行agent推理
        
        Args:
            input_text: 输入文本
            
        Yields:
            流式输出结果
        """
        try:
            self.log.info(f"[AGENT_STREAM_START] 开始流式执行Agent推理")
            self.log.info(f"[AGENT_INPUT] 输入: {input_text}")
            
            # 初始化状态
            initial_state = {
                "messages": [{"role": "user", "content": input_text}],
                "current_step": 0,
                "max_steps": self.max_steps,
                "scratchpad": "",
                "tool_results": [],
                "final_answer": None,
                "error": None,
                "is_finished": False
            }
            
            # 准备回调
            callbacks = [self.callback_handler]
            
            # 流式执行图
            for chunk in self.app.stream(initial_state, config={"callbacks": callbacks}):
                yield chunk
                
            self.log.info(f"[AGENT_STREAM_END] 流式执行完成")
                
        except Exception as e:
            self.log.error(f"[AGENT_STREAM_ERROR] 流式执行失败: {e}")
            raise
    
    def add_tool(self, tool: Tool):
        """
        添加工具到agent
        
        Args:
            tool: 要添加的工具
        """
        self.tools.append(tool)
        self.tool_map[tool.name] = tool
        self.log.info(f"Added tool: {tool.name}")
    
    def remove_tool(self, tool_name: str):
        """
        从agent中移除工具
        
        Args:
            tool_name: 要移除的工具名称
        """
        self.tools = [tool for tool in self.tools if tool.name != tool_name]
        if tool_name in self.tool_map:
            del self.tool_map[tool_name]
        self.log.info(f"Removed tool: {tool_name}")
    
    def get_tools(self) -> List[Tool]:
        """
        获取当前所有工具
        
        Returns:
            工具列表
        """
        return self.tools.copy()
    
    def update_prompt(self, new_prompt: str):
        """
        更新agent的prompt
        
        Args:
            new_prompt: 新的prompt模板
        """
        self.prompt = new_prompt
        self.log.info("Updated agent prompt")
    
    def set_max_steps(self, max_steps: int):
        """
        设置最大推理步骤数
        
        Args:
            max_steps: 最大步骤数
        """
        self.max_steps = max_steps
        self.log.info(f"Updated max steps to: {max_steps}")
    
    def get_execution_summary(self) -> Dict[str, Any]:
        """
        获取执行摘要
        
        Returns:
            执行摘要信息
        """
        if self.callback_handler:
            return self.callback_handler.get_tool_execution_summary()
        return {"total_tools": 0, "tools": []}

    def single_query(self, query: str) -> str:
        """
        单次查询
        """
        logger.info("开始执行查询...")
        print("=" * 50)
        print("查询结果:")
        print("=" * 50)
    
        try:
            # 使用新版本的invoke方法
            result = self.invoke(query)
            print(f"最终答案: {result.get('final_answer')}")
            print(f"推理步骤: {result.get('steps_taken')}")
            print(f"工具调用次数: {len(result.get('tool_results', []))}")
            
            if result.get('error'):
                print(f"错误信息: {result['error']}")
            # logger.info(f"查询结果: {result}")
        except Exception as e:
            print(f"❌ 查询执行失败: {e}")
            logger.error(f"查询执行失败: {e}")
        
        print("=" * 50)
        logger.info("查询完成")
        return result.get('final_answer')


# 创建默认的自定义ReAct Agent实例
def create_default_custom_react_agent(
    model_name: str = "qwen-plus-2025-09-11",
    custom_tools: Optional[List[Tool]] = None,
    custom_prompt: Optional[str] = None,
    max_steps: int = 10,
    config: Optional[Dict[str, Any]] = None,
    **kwargs
) -> CustomReActAgent:
    """
    创建默认的自定义ReAct Agent实例
    
    Args:
        model_name: 模型名称
        custom_tools: 自定义工具列表
        custom_prompt: 自定义prompt
        max_steps: 最大推理步骤数
        config: 配置管理器
        **kwargs: 其他参数
        
    Returns:
        CustomReActAgent实例
    """
    # 使用默认工具或自定义工具
    agent_tools = custom_tools if custom_tools is not None else tools
    
    return CustomReActAgent(
        model_name=model_name,
        tools=agent_tools,
        prompt=custom_prompt,
        config=config,
        max_steps=max_steps,
        **kwargs
    )


def main():
    """主示例函数"""
    # 初始化日志系统
    from src.utils.logger import logger as async_logger
    async_logger.init()  # 初始化日志系统
    
    # 获取日志器
    logger = get_logger()
    config = ConfigManager()
    
    # 初始化配置
    config_dir = Path(__file__).resolve().parent.parent / "conf"
    config.init(config_dir)
    
    # 创建自定义ReAct Agent
    logger.info("初始化自定义ReAct Agent...")
    agent = create_default_custom_react_agent(
        model_name="qwen-plus-2025-09-11",
        config=config,
        max_steps=8
    )
    
    # 示例查询列表
    # query = "请帮我查询出20210415日，建筑材料一级行业涨幅超过5%（不包含）的股票数量。"
    # result = agent.single_query(query)
    # print(f"查询结果: {result}")


    query = "请查询在2021年度，688338股票涨停天数？   解释：（收盘价/昨日收盘价-1）》=9.8% 视作涨停"
    result = agent.single_query(query)
    print(f"查询结果: {result}")

    
    
    print("=" * 50)
    logger.info("查询完成")

    print("=" * 50)
    logger.info("查询完成")


def demo_streaming():
    """演示流式输出功能"""
    print("\n" + "="*60)
    print("🔄 流式输出演示")
    print("="*60)
    
    # 创建agent
    agent = create_default_custom_react_agent()
    
    # 流式查询
    query = "请帮我检查数据库信息"
    
    try:
        print(f"🔍 流式查询: {query}")
        print("-" * 40)
        
        for chunk in agent.stream(query):
            print(f"📦 数据块: {chunk}")
            
    except Exception as e:
        print(f"❌ 流式查询失败: {e}")


if __name__ == "__main__":
    # 运行基本示例
    main()    
    # 运行其他演示
    # demo_streaming()
