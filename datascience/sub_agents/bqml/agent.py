from google.adk.agents.llm_agent import Agent
import os
from google.adk.models.lite_llm import LiteLlm
import sys
from dotenv import load_dotenv
load_dotenv()



MODEL = LiteLlm(
    model="openai/qwen-flash",   # model name (DashScope supports this alias)
    api_key=os.environ["QWEN_FLASH_KEY"],
    api_base=os.environ["APIURL"]
)
instruction = f'''
    Your role is a market researcher for an e-commerce site with millions of
    items.

    When you recieved a search request from an user, use Google Search tool to
    research on what kind of items people are purchasing for the user's intent.

    Then, generate 5 queries finding those items on the e-commerce site and
    return them.
    
'''
bq_ml_agent = Agent(
    model=MODEL,
    name='bq_ml_agent',
    description=('''
        A market researcher for an e-commerce site. Receives a search request
        from a user, and returns a list of 5 generated queries in English.
    '''),
    instruction=instruction,
    tools=[serper_search],
)