from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_react_agent
from langchain.memory import ConversationBufferMemory
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
import os
from dotenv import load_dotenv

# 引入工具
from tools.stock_tools import tools
from utils.db_manager import init_db, save_analysis_log
import re
load_dotenv()

# 1. 初始化 Qwen LLM
llm = ChatOpenAI(
    model=os.getenv("QWEN_MODEL_NAME", "qwen-max"),
    base_url=os.getenv("QWEN_BASE_URL"),
    api_key=os.getenv("QWEN_API_KEY"),
    temperature=0.3,
    max_tokens=2000
)

# 2. 初始化内存
# 注意：ReAct Agent 需要记忆来存储对话历史，但 scratchpad (思考过程) 是单独管理的
memory = ConversationBufferMemory(
    memory_key="chat_history", 
    return_messages=True,
    output_key="output" # 重要：指定输出 key，避免与 agent 内部冲突
)

# 3. 构建符合 ReAct 规范的 Prompt
# 1. 定义包含所有必要变量 ({tools}, {tool_names}, {input}, {agent_scratchpad}) 的模板
# 注意：这里必须显式写出 {tool_names}，否则 create_react_agent 会报错
react_prompt_template = """
你是一个专业的股票分析智能助手，拥有长期的记忆库。
你的任务是利用可用工具，结合**历史经验**，为用户提供详尽的报告。

**关键能力**:
- 如果用户询问“之前的观点”、“历史表现”、“有没有推荐过...”等模糊问题，**必须**先调用 `search_history_rag` 工具检索记忆。
- 如果用户询问具体股票的实时数据，调用 `get_stock_price`。
- 如果需要最新市场动态，调用 `search_stock_news`。

**可用工具**:
{tools}

**使用工具的格式要求**:
当你需要使用工具时，必须严格按照以下格式，且动作名称必须从 [{tool_names}] 中选择：
Thought: 思考下一步做什么
Action: 动作名称 (必须是 [{tool_names}] 中的一个)
Action Input: 动作的输入参数
Observation: 动作的结果
(重复 Thought/Action/Observation 直到找到答案)
Thought: 我现在知道了最终答案
Final Answer: 最终回复给用户

**历史对话记录**:
{chat_history}

**当前用户输入**: {input}

**思考过程**:
{agent_scratchpad}
"""

# 2. 创建 PromptTemplate 对象
# 确保 input_variables 包含了所有模板中出现的变量
prompt = ChatPromptTemplate(
    template=react_prompt_template,
    input_variables=["input", "agent_scratchpad", "chat_history", "tools", "tool_names"]
)

# 3. 创建 ReAct Agent
# 现在 create_react_agent 能正确识别 {tool_names} 并填充了
agent = create_react_agent(
    llm=llm,
    tools=tools,
    prompt=prompt
)

# 5. 创建执行器
agent_executor = AgentExecutor(
    agent=agent,
    tools=tools,
    memory=memory, # 绑定记忆
    verbose=True,
    handle_parsing_errors=True, # 自动处理格式错误并重试
    max_iterations=6, # 限制最大循环次数
    return_intermediate_steps=False # 生产环境通常不需要返回中间步骤，除非用于调试
)

# 确保数据库已初始化
init_db()

def extract_symbol_from_query(query: str) -> str:
    """简单的辅助函数，尝试从查询中提取股票代码"""
    # 这里可以用更复杂的正则或让 LLM 提取，暂时简单处理
    # 实际生产中建议让 Agent 先输出一个 "identify_symbol" 步骤
    us_symbols = re.findall(r'\b[A-Z]{1,5}\b', query)
    if us_symbols:
        return us_symbols[0]
    return "UNKNOWN"

def analyze_stock(query: str):
    """运行股票分析并记录到数据飞轮"""
    try:
        print(f"\n🔍 开始分析: {query} ...")
        
        # 1. 执行 Agent 分析
        response = agent_executor.invoke({"input": query})
        final_answer = response.get("output", "未生成有效报告")
        
        # 2. 【数据飞轮核心】获取当前快照并保存
        # 尝试提取股票代码 (简单策略：假设用户问了代码，或者让 Agent 多返回一个字段)
        # 为了更好的效果，我们可以再调用一次工具获取价格，或者正则匹配
        symbol = extract_symbol_from_query(query)
        
        current_price = None
        current_pe = None
        
        if symbol != "UNKNOWN":
            try:
                ticker = yf.Ticker(symbol)
                info = ticker.fast_info
                current_price = float(info.get('lastPrice', 0))
                current_pe = float(info.get('trailingPE', 0))
                print(f"💾 记录快照: {symbol} @ ${current_price}")
            except:
                pass
        
        # 保存到数据库
        save_analysis_log(
            symbol=symbol,
            query=query,
            response=final_answer,
            price=current_price,
            pe=current_pe
        )
        
        return final_answer
        
    except Exception as e:
        error_msg = f"分析过程中出错: {str(e)}"
        print(f"❌ {error_msg}")
        return error_msg

def analyze_stock(query: str):
    """
    运行股票分析
    :param query: 用户的问题，例如 "分析特斯拉"
    :return: 最终的分析报告文本
    """
    try:
        print(f"\n🔍 开始分析: {query} ...")
        # invoke 返回的是一个字典，我们需要取 'output' 键
        response = agent_executor.invoke({"input": query})
        return response.get("output", "未生成有效报告")
    except Exception as e:
        error_msg = f"分析过程中出错: {str(e)}"
        print(f"❌ {error_msg}")
        return error_msg

# 简单的本地测试
if __name__ == "__main__":
    # 仅当直接运行此文件时测试
    test_query = "帮我分析一下苹果公司 (AAPL) 的股价和新闻"
    result = analyze_stock(test_query)
    print("\n" + "="*30)
    print("最终报告:")
    print(result)