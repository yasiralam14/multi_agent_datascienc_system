from google.adk.agents.llm_agent import Agent
import os
from google.adk.models.lite_llm import LiteLlm
from google.adk.tools.agent_tool import AgentTool
from .prompts import return_instructions
from .tools import call_db_agent, reset_environment, call_ds_agent
import sys
from dotenv import load_dotenv
from datetime import date
from google.adk.tools import load_artifacts
load_dotenv()

date_today = date.today()
instructions = return_instructions()

MODEL = LiteLlm(
    model="openai/qwen-flash",   # model name (DashScope supports this alias)
    api_key=os.environ["QWEN_FLASH_KEY"],
    api_base=os.environ["APIURL"]
)


root_agent = Agent(
    model=MODEL ,
    name='shop_agent',
    description=(
        'A shopper\'s concierge for an e-commerce site'
    ),
    global_instruction=(
        f"""
        You are a Data Science and Data Analytics Multi Agent System.
        Todays date: {date_today}
        """
    ),
    instruction=instructions,
    tools=[
        call_db_agent,
        call_ds_agent,
        load_artifacts,
        reset_environment,
    ]
)


"Show me the total number of products sold in each store."