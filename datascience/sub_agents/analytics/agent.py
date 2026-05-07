from google.adk.agents.llm_agent import Agent
import os
from google.adk.models.lite_llm import LiteLlm
import sys
from .prompt import return_instructions_ds
from dotenv import load_dotenv
from .tools import execute_code_in_jupyter
load_dotenv()



MODEL = LiteLlm(
    model="openai/qwen-flash",   # model name (DashScope supports this alias)
    api_key=os.environ["QWEN_FLASH_KEY"],
    api_base=os.environ["APIURL"]
)
instruction = return_instructions_ds()
data_science_agent = Agent(
    model=MODEL,
    name='data_science_agent',
    instruction=instruction,
    tools=[execute_code_in_jupyter],
)