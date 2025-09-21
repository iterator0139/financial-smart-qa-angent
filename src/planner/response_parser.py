#!/usr/bin/env python3
"""
单步行动解析器模块
专门检测Agent生成的单个完整行动步骤，包括Thought、Action和ActionInput
"""

import re
import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass


@dataclass
class ActionStep:
    """表示一个完整的Action步骤"""
    thought: str = ""
    action: str = ""
    action_input: str = ""
    action_type: str = "continue"  # 'tool', 'continue', 'error'
    is_complete: bool = False
    full_response: str = ""
    error_message: str = ""


class StepParser:
    """专门用于解析Agent响应的解析器"""
    
    def __init__(self, logger):
        self.log = logger
        self.buffer = ""
        
        # 定义完整步骤的正则模式 - 使用明确的起始和结束标记
        # 匹配: <START_OF_STEP>\nThought N: content\nAction N: tool\nActionInput N: input\n<END_OF_STEP>
        self.step_pattern = re.compile(
            r'<START_OF_STEP>\s*\n'                    # 起始标记
            r'Thought\s*(\d+)\s*[:\s]+(.+?)\n'        # Thought部分
            r'Action\s*\1\s*[:\s]+(.+?)\n'            # Action部分（使用相同的数字）
            r'ActionInput\s*\1\s*[:\s]*(.*?)\n'       # ActionInput部分
            r'<END_OF_STEP>',                         # 结束标记
            re.MULTILINE | re.DOTALL | re.IGNORECASE
        )
        
        # 备用模式：兼容旧格式和无标记格式
        self.loose_step_pattern = re.compile(
            r'(?:^|\n)Thought\s*(\d*)\s*[:\s]*(.+?)(?=\n|$)'  # Thought部分
            r'(?:.*?\n)?Action\s*\1?\s*[:\s]*(.+?)(?=\n|$)'  # Action部分
            r'(?:.*?\n)?ActionInput\s*\1?\s*[:\s]*(.*?)(?=\n(?:Observation|Thought)\s*\d|\n\n|\Z)',  # ActionInput部分
            re.MULTILINE | re.DOTALL | re.IGNORECASE
        )
    
    def reset(self):
        """重置解析器状态"""
        self.buffer = ""
    
    def feed_chunk(self, chunk: str) -> ActionStep:
        """
        接收新的文本块并尝试解析
        
        Args:
            chunk: 新的文本块
            
        Returns:
            ActionStep: 解析结果，如果未完成则is_complete=False
        """
        self._is_streaming = True  # 标记为流式解析
        self.buffer += chunk
        return self._parse_current_buffer()
    
    
    def _parse_current_buffer(self) -> ActionStep:
        """解析当前缓冲区，寻找完整的步骤"""
        try:
            # 检查是否有明确的结束标记
            has_end_marker = self._has_clear_end_marker()
            
            # 只有在有明确结束标记时才尝试完整匹配
            if has_end_marker:
                # 首先尝试严格模式匹配
                matches = list(self.step_pattern.finditer(self.buffer))
                if matches:
                    return self._extract_step_from_match(matches[-1], strict=True)
                
                # 如果严格模式失败，尝试宽松模式
                matches = list(self.loose_step_pattern.finditer(self.buffer))
                if matches:
                    return self._extract_step_from_match(matches[-1], strict=False)
            
            # 没有结束标记或者没匹配到，返回继续状态
            return self._create_continue_step()
            
        except Exception as e:
            self.log.error(f"解析失败: {e}")
            error_step = ActionStep()
            error_step.action_type = "error"
            error_step.error_message = str(e)
            return error_step
    
    def _extract_step_from_match(self, match, strict=True) -> ActionStep:
        """从正则匹配中提取步骤信息"""
        step = ActionStep()
        
        try:
            if strict:
                # 严格模式：(step_num, thought, action, action_input)
                step_num, thought, action, action_input = match.groups()
                step.thought = thought.strip()
                step.action = action.strip()
                step.action_input = action_input.strip() if action_input else ""
            else:
                # 宽松模式：可能缺少某些部分
                groups = match.groups()
                step_num = groups[0] if groups[0] else "1"
                step.thought = groups[1].strip() if groups[1] else ""
                step.action = groups[2].strip() if groups[2] else ""
                step.action_input = groups[3].strip() if len(groups) > 3 and groups[3] else ""
            
            # 设置完整响应，移除标识符
            cleaned_response = self.buffer.replace('<START_OF_STEP>', '').replace('<END_OF_STEP>', '').strip()
            step.full_response = cleaned_response
            
            # 验证是否为完整步骤
            # 如果ActionInput标记存在但内容为空（只有冒号后面没内容），在流式解析中应该视为不完整
            actioninput_marker_found = "ActionInput" in self.buffer
            actioninput_has_content = step.action_input.strip() != ""
            
            if step.thought and step.action and (not actioninput_marker_found or actioninput_has_content):
                step.is_complete = True
                
                # 检查是否是finish action
                if step.action.lower().startswith('finish') or 'finish[' in step.action.lower():
                    step.action_type = "finish"
                    # 对于finish action，使用thought内容作为最终答案
                    step.action_input = step.thought
                    self.log.info(f"解析到完成步骤: Thought='{step.thought[:30]}...', Action='{step.action}'")
                else:
                    step.action_type = "tool"
                    self.log.info(f"解析到工具步骤: Thought='{step.thought[:30]}...', Action='{step.action}', ActionInput='{step.action_input[:30]}...'")
            else:
                step.action_type = "continue"
                reason = []
                if not step.thought: reason.append("thought缺失")
                if not step.action: reason.append("action缺失")
                if actioninput_marker_found and not actioninput_has_content: reason.append("actioninput为空")
                self.log.debug(f"部分步骤: {', '.join(reason) if reason else '未知原因'}")
            
            return step
            
        except Exception as e:
            self.log.error(f"提取步骤信息失败: {e}")
            error_step = ActionStep()
            error_step.action_type = "error"
            error_step.error_message = str(e)
            return error_step
    
    def _has_clear_end_marker(self) -> bool:
        """检查缓冲区是否有明确的结束标记"""
        # 新格式的结束标记：
        # 1. <END_OF_STEP> 标记（优先）
        # 2. 双换行（空行）
        # 3. Observation标记
        # 4. 新的Thought标记（下一步开始）
        # 5. 文本结束（对于完整文本解析）
        
        # 首先检查明确的结束标记
        if '<END_OF_STEP>' in self.buffer:
            self.log.debug("检测到明确的结束标记: <END_OF_STEP>")
            return True
        
        # 对于新格式（有<START_OF_STEP>），只有<END_OF_STEP>才算结束标记
        if '<START_OF_STEP>' in self.buffer:
            return False  # 只有<END_OF_STEP>才是结束标记
        
        # 兼容旧格式的结束标记
        end_patterns = [
            r'\n\s*\n',  # 空行
            r'\nObservation\s*\d*\s*:',  # Observation标记
            r'\nThought\s*\d*\s*[:\s]',  # 新的Thought标记
        ]
        
        for pattern in end_patterns:
            if re.search(pattern, self.buffer, re.IGNORECASE):
                self.log.debug(f"检测到兼容结束标记: {pattern}")
                return True
        
        # 注意：现在只使用feed_chunk方法，不再有"文本结束"的概念
            
        return False
    
    def _create_continue_step(self) -> ActionStep:
        """创建继续状态的步骤"""
        step = ActionStep()
        step.action_type = "continue"
        step.full_response = self.buffer
        self.log.debug("未检测到完整步骤或结束标记，继续等待")
        return step 