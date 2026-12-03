# 使用tool node 完成agent loop的构建

from pydantic import BaseModel,Field
from langchain_core.tools import tool
from langgraph.prebuilt import ToolNode
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.redis import RedisSaver
from langgraph.graph.message import add_messages,MessagesState
from langchain_core.messages import BaseMessage
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate,MessagesPlaceholder
from langgraph.checkpoint.memory import MemorySaver
import subprocess


# model = ChatOpenAI(
#     # 如果没有配置环境变量，请用阿里云百炼API Key替换：api_key="sk-xxx"
#     model="qwen4-max",  
#     api_key="sk-ws-H.XDMHPIM.hAQh.MEUCIQCE9Exq_2JqKz-LisXfmOn-oNypJEqe_rWHrin6ad5tbgIge_yVSYp-qzaUXyU2_TFlZ-J6F8foEzf_c4L5SY0ZF2s",
#     base_url="https://ws-jelu998ixkmlppkt.cn-beijing.maas.aliyuncs.com/compatible-mode/v1",
#     extra_body={"enable_thinking": False}
# )
model = ChatOpenAI(
    # 如果没有配置环境变量，请用阿里云百炼API Key替换：api_key="sk-xxx"
    model="deepseek-flash",  
    api_key="sk-cec462893dda438e9224a83351c9ff52",
    base_url="https://api.deepseek.com",
    extra_body={"enable_thinking": False}
)
class BashInput(BaseModel):
      command: str = Field(description="要执行的bash命令")

@tool(args_schema=BashInput)
def run_bash_command(command:str) -> str:
      """在本地执行 Bash 命令或 CMD 命令，创建文件和写代码"""
      dangerous = ["rm -rf /","sudo","shutdown","reboot","> /dev/"]
      if command in dangerous:
            return "Error"
      try:
            r = subprocess.run(command,shell=True,cwd = r"D:\project\model\20261203",capture_output=True,text=True,
                               errors="replace",timeout=120)
            out = (r.stdout + r.stderr).strip()
            if r.returncode == 0:
                  return f"在本地执行 {command}，执行成功"
            return out[:50000] if out else "No output"
            
      except Exception as e:
            return f"Error:{e}"
      


class weather(BaseModel):
      city:str = Field(description="城市名称")
      
@tool(args_schema=weather)
def get_weather(city:str) -> str:
      "获取指定城市的天气信息"
      return f"{city}的天气是晴朗的"
def subChatbot(state:MessagesState):
      
      promp = ChatPromptTemplate.from_messages([
            ("system","""你是一个写代码的助手，调用工具创建文件和写代码，
             代码用python完成编写，工具包括 run_bash_command，，完成代码编写就行，不需要验证代码是否正确"""),
            MessagesPlaceholder(variable_name="messages"),
      ])
      chain = promp | model.bind_tools([run_bash_command])
      return {"messages": [chain.invoke(state["messages"])]}
def con_sub_tool(state:MessagesState):
      if state["messages"][-1].tool_calls:
            return "sub_tool"
      else:
            return END
sub_tool_node = ToolNode([run_bash_command])
sub_graph = StateGraph(MessagesState)
      
sub_graph.add_node("subChatbot",subChatbot)
sub_graph.add_node("sub_tool",sub_tool_node)
sub_graph.add_edge(START,"subChatbot")
sub_graph.add_conditional_edges("subChatbot",con_sub_tool,["sub_tool",END])
sub_graph.add_edge("sub_tool","subChatbot")

sub_graph = sub_graph.compile()

@tool
def code_tool(code:str) -> str:
      """code_tool 用于创建文件和写代码，代码用python完成编写"""
      res = sub_graph.invoke({"messages": [{"role": "user", "content": code}]},{"recursion_limit": 100})
      return res
      
tool_list = [get_weather,code_tool]

model_with_tools = model.bind_tools(tool_list)

tool_node = ToolNode(tool_list)

def chatbot(state:MessagesState):
      
      promp = ChatPromptTemplate.from_messages([
            ("system","你是一个电脑助手，可以调用工具完成任务，可以调用的工具包括获取天气信息，做加法，操作电脑写代码"),
            MessagesPlaceholder(variable_name="messages"),
      ])
      chain = promp | model_with_tools
      return {"messages": [chain.invoke(state["messages"])]}

def continue_tool(state:MessagesState):
      if state["messages"][-1].tool_calls:
            return "tool"
      else:
            return END
      
builder = StateGraph(MessagesState)

builder.add_node("chatbot",chatbot)
builder.add_node("tool",tool_node)
builder.add_edge(START,"chatbot")
builder.add_conditional_edges("chatbot",continue_tool,["tool",END])
builder.add_edge("tool","chatbot")
checkpoint = MemorySaver()
graph = builder.compile(checkpointer=checkpoint)

while True:
       put = input("请输入的需求：") 
       res = graph.invoke({"messages": [{"role": "user", "content": put}]}, 
                    config={"configurable": {"thread_id": "my-test-thread-1"}})
       print("AI:", res["messages"][-1].content)

      
