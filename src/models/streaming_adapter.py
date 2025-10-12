"""
Streaming LLM Adapter for LangChain

提供一个同时支持流式和非流式输出的LangChain适配器。
可以根据模型名称自动判断是否使用流式API并最终返回完整结果。
支持工具调用功能。
"""

from typing import Any, Dict, List, Optional, Union, Iterator, Callable
import time
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    FunctionMessage,
    HumanMessage,
    ToolMessage
)
from langchain_core.outputs import ChatGenerationChunk, ChatResult
from langchain_core.callbacks.manager import CallbackManagerForLLMRun
from langchain_core.tools import BaseTool
from src.utils.logger import get_logger
import dashscope
from src.config.config_manager import ConfigManager

log = get_logger()

# 流式输出的模型列表
STREAMING_MODELS = ['qwq-32b', 'qwq-plus', 'qwq-plus-latest']


class StreamingLLMAdapter(BaseChatModel):
    """
    同时支持流式和非流式输出的LangChain适配器
    
    特点:
    1. 自动根据模型名称决定使用流式或非流式API
    2. 对于流式API，会积累所有输出最终返回完整结果
    3. 完全兼容LangChain接口
    4. 支持回调，可用于UI展示流式输出
    5. 支持工具调用功能
    """
    
    model_version: str = "qwen-turbo"
    streaming_models: List[str] = STREAMING_MODELS
    stream_enabled: bool = True
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    default_params: Dict[str, Any] = {}
    _tools: Optional[List[BaseTool]] = None
    
    def __init__(
        self,
        model: str = "qwen-turbo",
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        streaming_models: Optional[List[str]] = None,
        stream_enabled: bool = True,
        **kwargs
    ):
        """
        初始化适配器
        
        Args:
            model: 模型名称
            api_key: API密钥
            base_url: API基础URL
            streaming_models: 支持流式输出的模型列表
            stream_enabled: 是否启用流式输出(如设为False将强制禁用流式)
            **kwargs: 其他参数，将作为默认参数传递给模型
        """
        super().__init__(**kwargs)
        self.model_version = model
        self.api_key = api_key
        self.base_url = base_url
        self.default_params = kwargs
        self.stream_enabled = stream_enabled
        self._tools = []
        
        # 如果未提供API密钥或streaming_models，从配置中获取
        if not self.api_key or streaming_models is None:
            config = ConfigManager()
            if not self.api_key:
                self.api_key = config.get("api.qwen.api_key")
                if not self.api_key:
                    raise ValueError("API key is required")
            
            # 从配置文件读取streaming_models
            if streaming_models is None:
                self.streaming_models = config.get("api.qwen.streaming_models", STREAMING_MODELS)
            else:
                self.streaming_models = streaming_models
        else:
            self.streaming_models = streaming_models
        
        # 设置DashScope API密钥
        dashscope.api_key = self.api_key
        
    @property
    def _llm_type(self) -> str:
        """返回LLM类型"""
        return "streaming-llm-adapter"
    
    def bind_tools(self, tools: List[BaseTool]) -> "StreamingLLMAdapter":
        """
        绑定工具到模型
        
        Args:
            tools: 工具列表
            
        Returns:
            绑定工具后的模型实例
        """
        # 创建一个新的实例，保持原有配置
        new_instance = StreamingLLMAdapter(
            model=self.model_version,
            api_key=self.api_key,
            base_url=self.base_url,
            streaming_models=self.streaming_models,
            stream_enabled=self.stream_enabled,
            **self.default_params
        )
        
        # 存储工具信息
        new_instance._tools = tools
        
        return new_instance
    
    def is_streaming_model(self) -> bool:
        """
        根据当前配置判断是否使用流式API
        
        Returns:
            是否使用流式API
        """
        return (
            self.stream_enabled and 
            self.model_version in self.streaming_models
        )

    def _convert_messages_to_prompt(self, messages: List[BaseMessage]) -> List[Dict[str, str]]:
        """
        将LangChain消息转换为DashScope API所需的格式
        
        Args:
            messages: LangChain消息列表
            
        Returns:
            DashScope API格式的消息列表
        """
        dashscope_messages = []
        
        for message in messages:
            if isinstance(message, HumanMessage):
                dashscope_messages.append({
                    "role": "user",
                    "content": message.content
                })
            elif isinstance(message, AIMessage):
                dashscope_messages.append({
                    "role": "assistant",
                    "content": message.content
                })
            elif isinstance(message, FunctionMessage):
                dashscope_messages.append({
                    "role": "function",
                    "name": message.name,
                    "content": message.content
                })
            elif isinstance(message, ToolMessage):
                dashscope_messages.append({
                    "role": "function",
                    "name": message.name,
                    "content": message.content
                })
            else:
                dashscope_messages.append({
                    "role": "user",  # 默认角色
                    "content": str(message.content)
                })
        
        return dashscope_messages
    
    def _create_tool_calling_prompt(self, messages: List[BaseMessage]) -> str:
        """
        创建包含工具信息的prompt
        
        Args:
            messages: 消息列表
            
        Returns:
            包含工具信息的prompt
        """
        if not self._tools:
            return messages[-1].content if messages else ""
        
        # 构建工具描述
        tools_description = "可用工具:\n"
        for tool in self._tools:
            tools_description += f"- {tool.name}: {tool.description}\n"
        
        # 构建工具调用格式说明 - 使用LangGraph ReAct格式
        format_instruction = """
请使用以下格式调用工具:

Question: 用户问题
Thought: 我需要思考如何解决这个问题
Action: 工具名称
Action Input: 工具输入参数
Observation: 工具输出结果
... (可以重复多次)
Thought: 我现在知道答案了
Final Answer: 最终答案

请根据用户需求选择合适的工具并调用。
"""
        
        # 获取用户消息
        user_message = messages[-1].content if messages else ""
        
        # 组合完整的prompt
        full_prompt = f"{tools_description}\n{format_instruction}\n\nQuestion: {user_message}\nThought:"
        
        return full_prompt
    
    def _parse_tool_calls(self, content: str) -> List[Dict[str, Any]]:
        """
        从模型输出中解析工具调用
        
        Args:
            content: 模型输出内容
            
        Returns:
            工具调用列表
        """
        tool_calls = []
        
        # 添加调试信息
        log.info(f"开始解析工具调用，内容长度: {len(content)}")
        log.info(f"内容预览: {content[:200]}...")
        
        # 解析LangGraph ReAct格式的工具调用
        lines = content.split('\n')
        current_action = None
        current_input = None
        
        for i, line in enumerate(lines):
            line = line.strip()
            
            # 匹配Action行
            if line.startswith('Action:'):
                current_action = line.replace('Action:', '').strip()
                log.info(f"找到Action: {current_action}")
                
            # 匹配Action Input行 - 修复格式匹配
            elif line.startswith('Action Input:'):
                current_input = line.replace('Action Input:', '').strip()
                log.info(f"找到Action Input: {current_input}")
                
                # 如果找到了工具名称和输入，创建工具调用
                if current_action and current_input:
                    # 尝试解析JSON格式的参数
                    try:
                        import json
                        args = json.loads(current_input)
                        log.info(f"JSON解析成功: {args}")
                    except (json.JSONDecodeError, ValueError):
                        # 如果不是JSON格式，将其作为字典参数
                        args = {"input": current_input}
                        log.info(f"使用默认参数格式: {args}")
                    
                    # 使用正确的LangChain工具调用格式
                    tool_call = {
                        "id": f"call_{len(tool_calls)}_{i}",
                        "type": "tool_call",
                        "name": current_action,
                        "args": args
                    }
                    
                    log.info(f"创建工具调用: {tool_call}")
                    tool_calls.append(tool_call)
                    current_action = None
                    current_input = None
        
        log.info(f"解析完成，共找到 {len(tool_calls)} 个工具调用")
        return tool_calls
    
    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs
    ) -> ChatResult:
        """
        生成回复
        
        Args:
            messages: 输入消息列表
            stop: 停止序列
            run_manager: 回调管理器
            **kwargs: 其他参数
            
        Returns:
            ChatResult对象
        """
        # 合并默认参数和传入的参数
        params = {**self.default_params, **kwargs}
        
        # 添加停止序列
        if stop:
            params["stop"] = stop
        
        # 如果有工具绑定，创建包含工具信息的prompt
        if self._tools:
            # 创建包含工具信息的prompt
            tool_prompt = self._create_tool_calling_prompt(messages)
            
            # 转换消息格式，使用工具prompt
            dashscope_messages = [{
                "role": "user",
                "content": tool_prompt
            }]
        else:
            # 转换消息格式
            dashscope_messages = self._convert_messages_to_prompt(messages)
        
        # 是否使用流式API
        use_stream = self.is_streaming_model()
        
        if use_stream:
            return self._stream_generate(dashscope_messages, run_manager, **params)
        else:
            return self._non_stream_generate(dashscope_messages, run_manager, **params)
    
    def _non_stream_generate(
        self,
        messages: List[Dict[str, str]],
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs
    ) -> ChatResult:
        """
        非流式生成回复
        
        Args:
            messages: DashScope格式的消息列表
            run_manager: 回调管理器
            **kwargs: 其他参数
            
        Returns:
            ChatResult对象
        """
        start_time = time.time()
        log.info(f"非流式调用模型 {self.model_version}")
        
        try:
            response = dashscope.Generation.call(
                model=self.model_version,
                messages=messages,
                result_format='message',
                **kwargs
            )
            
            end_time = time.time()
            log.info(f"模型调用完成，耗时: {end_time - start_time:.2f}秒")
            
            if response.status_code == 200:
                content = response.output.choices[0].message.content
        
                # 创建普通AIMessage
                message = AIMessage(content=content)
                
                # 回调
                if run_manager:
                    run_manager.on_llm_new_token(content)
                
                return ChatResult(generations=[{"message": message}])
            else:
                error_msg = response.message
                log.error(f"模型调用失败: {error_msg}")
                raise ValueError(f"Model call failed: {error_msg}")
                
        except Exception as e:
            log.error(f"模型调用异常: {str(e)}")
            raise
    
    def _stream_generate(
        self,
        messages: List[Dict[str, str]],
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs
    ) -> ChatResult:
        """
        流式生成回复
        
        Args:
            messages: DashScope格式的消息列表
            run_manager: 回调管理器
            **kwargs: 其他参数
            
        Returns:
            ChatResult对象
        """
        start_time = time.time()
        log.info(f"流式调用模型 {self.model_version}")
        try:
            # 完整回复内容
            answer_content = ""
            # 完整思考过程
            reasoning_content = ""
            # 标记是否已经打印过思考标记
            reasoning_printed = False
            
            response = dashscope.Generation.call(
                model=self.model_version,
                messages=messages,
                stream=True,
                **kwargs
            )
            
            for chunk in response:
                # 检查chunk.output是否为None
                if chunk.output is None:
                    log.debug(f"流式chunk.output为None，chunk类型: {type(chunk)}, chunk内容: {chunk}")
                    continue
                    
                # 检查是否是choices格式（思考模式）
                if (hasattr(chunk.output, 'choices') and 
                    chunk.output.choices is not None and 
                    len(chunk.output.choices) > 0 and
                    chunk.output.choices[0] is not None and
                    hasattr(chunk.output.choices[0], 'message')):
                    msg = chunk.output.choices[0].message
                    
                    # 检查message对象是否为None
                    if msg is None:
                        log.debug("流式chunk.output.choices[0].message为None，跳过")
                        continue
                    
                    # 在思考模式下，reasoning_content和content都是增量输出
                    # reasoning_content是思考过程，content是最终回复
                    if hasattr(msg, 'reasoning_content') and msg.reasoning_content:
                        reasoning_chunk = msg.reasoning_content
                        reasoning_content += reasoning_chunk
                        
                        # 只在第一个思考chunk时打印标记
                        if not reasoning_printed:
                            print(f"[思考] {reasoning_chunk}", end="", flush=True)
                            reasoning_printed = True
                        else:
                            print(f"{reasoning_chunk}", end="", flush=True)
                        
                        # 回调思考过程
                        if run_manager:
                            run_manager.on_llm_new_token(reasoning_chunk)
                    
                    # content是最终回复的增量
                    elif hasattr(msg, 'content') and msg.content:
                        content_chunk = msg.content
                        answer_content += content_chunk
                        # 回调回复内容
                        if run_manager:
                            run_manager.on_llm_new_token(content_chunk)
                
                # 检查是否是text格式（普通模式）
                elif hasattr(chunk.output, 'text') and chunk.output.text:
                    content_chunk = chunk.output.text
                    answer_content += content_chunk
                    # 回调回复内容
                    if run_manager:
                        run_manager.on_llm_new_token(content_chunk)
            
            end_time = time.time()
            log.info(f"流式调用完成，耗时: {end_time - start_time:.2f}秒")
            
            # 组合最终内容
            final_content = answer_content
            message = AIMessage(content=final_content)
            
            return ChatResult(generations=[{"message": message}])
            
        except Exception as e:
            log.error(f"流式调用异常: {str(e)}")
            raise
    
    def _stream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs
    ) -> Iterator[ChatGenerationChunk]:
        """
        流式生成回复
        
        Args:
            messages: 输入消息列表
            stop: 停止序列
            run_manager: 回调管理器
            **kwargs: 其他参数
            
        Yields:
            ChatGenerationChunk对象
        """
        # 合并默认参数和传入的参数
        params = {**self.default_params, **kwargs}
        
        # 添加停止序列
        if stop:
            params["stop"] = stop
        
        # 如果有工具绑定，创建包含工具信息的prompt
        if self._tools:
            # 创建包含工具信息的prompt
            tool_prompt = self._create_tool_calling_prompt(messages)
            
            # 转换消息格式，使用工具prompt
            dashscope_messages = [{
                "role": "user",
                "content": tool_prompt
            }]
        else:
            # 转换消息格式
            dashscope_messages = self._convert_messages_to_prompt(messages)
        
        # 是否使用流式API
        use_stream = self.is_streaming_model()
        
        if not use_stream:
            # 如果不支持流式，使用非流式API并模拟流式输出
            result = self._non_stream_generate(dashscope_messages, run_manager, **params)
            
            # 正确处理ChatGeneration对象
            if hasattr(result.generations[0], 'message'):
                message = result.generations[0].message
            else:
                # 如果是字典格式
                message = result.generations[0]["message"]
            
            # 模拟流式输出
            content = message.content
            for i in range(0, len(content), 10):  # 每次输出10个字符
                chunk_content = content[i:i+10]
                chunk = ChatGenerationChunk(message=AIMessageChunk(content=chunk_content))
                yield chunk
        else:
            # 使用真正的流式API
            start_time = time.time()
            log.info(f"流式调用模型 {self.model_version}")
            
            # 重置文本长度计数器（用于普通模式的增量输出）
            self._last_text_length = 0
            
            try:
                response = dashscope.Generation.call(
                    model=self.model_version,
                    messages=dashscope_messages,
                    stream=True,
                    **params
                )
                
                for chunk in response:
                    # 添加调试信息
                    log.debug(f"流式chunk类型: {type(chunk)}")
                    log.debug(f"流式chunk内容: {chunk}")
                    
                    # 检查chunk.output是否为None
                    if chunk.output is None:
                        log.debug(f"流式chunk.output为None，chunk类型: {type(chunk)}, chunk内容: {chunk}")
                        continue
                    
                    # 将dashscope的chunk转换为LangChain期望的格式
                    content_to_yield = None
                    
                    # 检查是否是choices格式（思考模式）
                    if (hasattr(chunk.output, 'choices') and 
                        chunk.output.choices is not None and 
                        len(chunk.output.choices) > 0 and
                        chunk.output.choices[0] is not None and
                        hasattr(chunk.output.choices[0], 'message')):
                        msg = chunk.output.choices[0].message
                        
                        # 检查message对象是否为None
                        if msg is None:
                            log.debug("流式chunk.output.choices[0].message为None，跳过")
                            continue
                        
                        # 在思考模式下，reasoning_content和content都是增量输出
                        # reasoning_content是思考过程，content是最终回复
                        if hasattr(msg, 'reasoning_content') and msg.reasoning_content:
                            # reasoning_content是增量的，直接使用
                            # content_to_yield = msg.reasoning_content
                            
                            # 积累reasoning内容，达到一定长度再打印
                            if not hasattr(self, '_reasoning_buffer'):
                                self._reasoning_buffer = ""
                            self._reasoning_buffer += msg.reasoning_content
                            
                            # 每积累50个字符或遇到换行符时打印一次
                            if len(self._reasoning_buffer) >= 2000 or '\n' in msg.reasoning_content:
                                # log.info(f"[REASONING_BATCH] {self._reasoning_buffer}")
                                self._reasoning_buffer = ""
                        
                        # content是最终回复的增量
                        elif hasattr(msg, 'content') and msg.content:
                            content_to_yield = msg.content
                    
                    # 检查是否是text格式（普通模式）
                    elif hasattr(chunk.output, 'text') and chunk.output.text:
                        # 计算增量内容
                        full_text = chunk.output.text
                        if not hasattr(self, '_last_text_length'):
                            self._last_text_length = 0
                        
                        # 只返回新增的部分
                        if len(full_text) > self._last_text_length:
                            content_to_yield = full_text[self._last_text_length:]
                            self._last_text_length = len(full_text)
                    
                    # 如果有内容需要yield
                    if content_to_yield:
                        langchain_chunk = ChatGenerationChunk(
                            message=AIMessageChunk(content=content_to_yield)
                        )
                        yield langchain_chunk
                    else:
                        log.debug("没有可yield的内容，跳过此chunk")

                
                end_time = time.time()
                log.info(f"流式调用完成，耗时: {end_time - start_time:.2f}秒")
                
            except Exception as e:
                log.error(f"流式调用异常: {str(e)}")
                raise 