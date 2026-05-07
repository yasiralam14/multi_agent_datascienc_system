from google.adk.tools import AgentTool
from .sub_agents.bigquery.agent import database_agent
from .sub_agents.analytics.agent import data_science_agent
from google.cloud import bigquery
import os
from dotenv import load_dotenv
import json
import uuid
import requests
import websocket


load_dotenv() 

def fetch_schema(project_id: str, dataset_id: str) -> str:
    client = bigquery.Client(project=project_id)

    query = f"""
    SELECT ddl
    FROM `{project_id}.{dataset_id}.INFORMATION_SCHEMA.TABLES`
    WHERE ddl IS NOT NULL
    """
    results = client.query(query).result()

    ddl_statements = [row["ddl"] for row in results]

    # Join multiple CREATE TABLE statements with blank lines
    return "\n\n".join(ddl_statements)

async def call_db_agent(query: str, tool_context: dict):
    """
    Wrapper for db_agent.
    Takes in query + tool_context, constructs db_agent tool,
    and returns {nl_query, sql_query, data}.
    """

    # --- Fetch schema dynamically if not cached ---
    if "bq_ddl_schema" not in tool_context.state.get("database_settings", {}):
        schema = fetch_schema(
            os.getenv("BQ_DATA_PROJECT_ID"),
            os.getenv("BQ_DATASET_ID")
        )
        if "database_settings" not in tool_context.state:
            tool_context.state["database_settings"] = {}
        tool_context.state["database_settings"]["bq_ddl_schema"] = schema
        tool_context.state["database_settings"]["bq_data_project_id"] = os.getenv("BQ_DATA_PROJECT_ID")
        tool_context.state["database_settings"]["bq_dataset_id"] = os.getenv("BQ_DATA_DATASET_ID")

        # Add ChaseSQL constants
        tool_context.state["database_settings"].update(
                {
                    "transpile_to_bigquery": True,
                    "process_input_errors": True,
                    "process_tool_output_errors": True,
                    "number_of_candidates": 1,
                    "temperature": 0.5,
                    "generate_sql_type": "dc",
                    "model" : os.getenv("MODELNAME")
                }
        )

    # --- Create db_agent tool ---
    db_agent_tool = AgentTool(agent=database_agent)

    # --- Prepare payload ---
    payload = {
    "request": json.dumps({ "Nl2sqlInput": { "question": query } })
}

    # --- Call the tool ---
    result = await db_agent_tool.run_async(args=payload, tool_context=tool_context)

    # --- Update tool_context ---
    tool_context.state["last_db_agent_response"] = result

    return result


async def call_ds_agent(query: str, tool_context: dict):
    """
    Wrapper around the data-science (DS) agent tool.
    Collects query, data, explanation, and other context, 
    then executes the DS agent and stores the result.

    Args:
        query (str): The current user/system query for DS agent.
        tool_context (dict): Shared context with state for agents.
    """

    # Previous query (if any)
    prev_query = tool_context.state.get("ds_agent_output", {}).get("query")
    prev_result = tool_context.state.get("ds_agent_output", {}).get("result")

    # Data from db_agent
    data = tool_context.state["db_data"]
    explanation = tool_context.state.get("db_agent_output", {}).get("explanation")

    # Extra metadata you may want to add
    schema = tool_context.state["database_settings"]["bq_ddl_schema"]

    ds_input = f"""
Previous Query (for context, use only if needed):
{prev_query}

Previous result (for context, use only if needed):
{prev_result}

Current Query (if empty, fall back to previous query):
{query}

Explanation of the Data:
{explanation}

Data (list of dictionaries):
{data}

Schema (tables the data comes from or is a subset of):
{schema}
"""


    payload = {
    "request": ds_input   # <- required key
    }
    ds_agent_tool = AgentTool(agent=data_science_agent)
    # --- Call the tool ---
    result = await ds_agent_tool.run_async(args=payload, tool_context=tool_context)

    # --- Write back to state ---
    tool_context.state["ds_agent_output"] = {
        "query": query,
        "result": result,
    }
    
    return result






async def reset_environment(tool_context):
    """
    Reset the Jupyter execution environment.
    - Terminates the previous kernel (if exists).
    - Starts a fresh kernel.
    - Executes a dummy command to confirm it works.
    - Updates tool_context.state with the new kernel ID.
    """

    headers = {
        "Authorization": f"token {os.getenv('TOKEN')}",
        "Content-Type": "application/json",
    }

    # --- 1. Kill old kernel if exists ---
    old_kernel_id = tool_context.state.get("kernel_id")
    is_kernel_active = tool_context.state.get("kernel_status",None)
    if old_kernel_id and is_kernel_active:
        try:
            requests.delete(f"{os.getenv('JUPYTER_URL')}/api/kernels/{old_kernel_id}", headers=headers)
            tool_context.state["kernel_status"] = False
        except Exception as e:
            print(f"⚠️ Failed to delete old kernel {old_kernel_id}: {e}")

    # --- 2. Start a new kernel ---
    resp = requests.post(f"{os.getenv('JUPYTER_URL')}/api/kernels", headers=headers)
    resp.raise_for_status()
    kernel_id = resp.json()["id"]

    # Save it into state
    tool_context.state["kernel_id"] = kernel_id
    tool_context.state["kernel_status"] = True

    # --- 3. Open WebSocket connection ---
    ws_url = f"ws://127.0.0.1:8888/api/kernels/{kernel_id}/channels?token={os.getenv('TOKEN')}"
    ws = websocket.create_connection(ws_url)

    # --- 4. Send dummy code for execution ---
    started_code = """
import io
import math
import re
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
print('✅ Kernel reset successful, hello from new kernel!')
"""
    msg = {
        "header": {
            "msg_id": str(uuid.uuid4()),
            "username": "user",
            "session": str(uuid.uuid4()),
            "msg_type": "execute_request",
            "version": "5.0",
        },
        "parent_header": {},
        "metadata": {},
        "content": {"code": started_code, "silent": False},
    }
    ws.send(json.dumps(msg))

    # --- 5. Collect outputs ---
    outputs = []
    while True:
        reply = json.loads(ws.recv())
        msg_type = reply.get("msg_type")
        if msg_type == "stream":  # stdout
            outputs.append(reply["content"]["text"])
        elif msg_type == "error":  # execution error
            outputs.append("\n".join(reply["content"]["traceback"]))
            break
        elif msg_type == "execute_reply":
            break
    if any("Traceback" in out for out in outputs):
        tool_context.state["kernel_status"] = False
    ws.close()

    return "\n".join(outputs)



#  http://127.0.0.1:8888/lab?token=075c946eb0fd87692f7daee3b5ba49915cf8cd88120ef839


