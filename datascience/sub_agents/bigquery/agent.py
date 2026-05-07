from google.adk.agents.llm_agent import Agent
import os
from google.adk.models.lite_llm import LiteLlm
import sys
from .prompt import return_instructions_bigquery
from dotenv import load_dotenv
from .chase_sql.chase_db_tools import initial_bq_nl2sql
from .tools import execute_sql
load_dotenv()



MODEL = LiteLlm(
    model="openai/qwen-flash",   # model name (DashScope supports this alias)
    api_key=os.environ["QWEN_FLASH_KEY"],
    api_base=os.environ["APIURL"]
)
instructions = return_instructions_bigquery()
database_agent = Agent(
    model=MODEL,
    name='database_agent',
    instruction=instructions,
    tools=[initial_bq_nl2sql,execute_sql],
)