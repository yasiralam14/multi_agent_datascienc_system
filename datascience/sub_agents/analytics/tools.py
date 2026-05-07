import requests
import websocket
import json
import uuid
import base64
from dotenv import load_dotenv
import os
import asyncio
import google.genai.types as types
import os, base64, requests
import textwrap
import re


load_dotenv()



async def run_in_jupyter(code: str, tool_context) -> str:
    """
    Run Python code in an active Jupyter kernel.
    If no kernel is active, reset_environment() will be called
    to start a new one.

    Args:
        code: Python code string to execute.
        tool_context: Shared agent state.

    Returns:
        Captured stdout/error output as a string.
    """
    code = re.sub(r"\bplt\.show\s*\([^)]*\)", 'save_if_plot_exists("agent_plot")', code)

# Wrap everything with saver definition and final safety call
    code = textwrap.dedent("""\
    import matplotlib.pyplot as plt
    import os

    print("CWD is:", os.getcwd())
    print("Files here:", os.listdir("."))

    def save_if_plot_exists(name_prefix="plot"):
        if plt.get_fignums():
            for i, num in enumerate(plt.get_fignums()):
                fig = plt.figure(num)
                fname = f"{name_prefix}_{i}.png"
                fig.savefig(fname)
                print(f"✅ Saved figure {num} as {fname}")
""") + '\n' + code + '\n' + textwrap.dedent("""\
    # Final catch in case agent didn’t call saver
    save_if_plot_exists("agent_plot")
""")
    
    old_kernel_id = tool_context.state.get("kernel_id")
    is_kernel_active = tool_context.state.get("kernel_status", None)
    if not (old_kernel_id and is_kernel_active):
        await reset_environment(tool_context)

    headers = {
        "Authorization": f"token {os.getenv('TOKEN')}",
        "Content-Type": "application/json",
    }

    kernel_id = tool_context.state.get("kernel_id")

    # --- Connect to kernel WebSocket ---
    ws_url = f"ws://127.0.0.1:8888/api/kernels/{kernel_id}/channels?token={os.getenv('TOKEN')}"
    ws = websocket.create_connection(ws_url)

    # --- Build execute message ---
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
        "content": {"code": code, "silent": False},
    }

    # --- Send code for execution ---
    ws.send(json.dumps(msg))

    # --- Collect outputs ---
    outputs = []
    while True:
        reply = json.loads(ws.recv())
        msg_type = reply.get("msg_type")
        if msg_type == "stream":  # stdout
            outputs.append(reply["content"]["text"])
        elif msg_type == "error":  # errors
            outputs.append("\n".join(reply["content"]["traceback"]))
        elif msg_type == "execute_reply":
            break

    ws.close()

    # --- Try to fetch output.png if it exists ---
    plots_b64 = fetch_plot_base64s(headers)

    # If you want to save them back to disk:
    for fname, b64 in plots_b64.items():
        file_path = f"visualisation_{fname}"  # prefix to avoid overwriting original
    # 1. Save decoded PNG to disk
        with open(file_path, "wb") as f:
            f.write(base64.b64decode(b64))

    # 2. Save as artifact in ADK
        with open(file_path, "rb") as f:
            file_bytes = f.read()

        artifact = types.Part(
            inline_data=types.Blob(
            mime_type="image/png",
            data=file_bytes
            )
        )
        version = await tool_context.save_artifact(filename=file_path, artifact=artifact)
        print(f"✅ Saved artifact {file_path} v{version}")

    output = "\n".join(outputs)
    print(f"code executor function was ran and the output was this {output}")
    print(f"This code was ran in jupyter {code} **********************************************************************************")
    
    return output


async def execute_code_in_jupyter(code: str, tool_context) -> str:
    """
    High-level entry point to execute Python code in Jupyter.

    Args:
        code: The Python code string to execute.
        tool_context: Dictionary holding shared agent state.

    Returns:
        Captured stdout/error output as a string.
    """
    return await run_in_jupyter(code, tool_context)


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
import datetime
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

    output = "\n".join(outputs)
    
    print(f"The environment was created and the output was this {output}***************************************************************************")
    
    return output



def fetch_plot_base64s(headers):
    """
    List auto-saved plots in the Jupyter working directory,
    fetch them via the Contents API, and return as {filename: base64_str}.
    """
    plots = {}

    # 1. List all files in root directory
    dir_url = f"{os.getenv('JUPYTER_URL')}/api/contents/"
    resp = requests.get(dir_url, headers=headers)
    if resp.status_code != 200:
        print(f"❌ Failed to list directory: {resp.status_code}")
        return plots

    files = [
        f["name"] for f in resp.json().get("content", [])
        if f["type"] == "file"
    ]
    print(f"Inside the fetch plot these are the files that were fetched... {files}")

    # 2. Filter only our saved plots
    plot_files = [f for f in files if f.startswith("agent_plot") and f.endswith(".png")]

    # 3. Fetch each plot as base64
    for fname in plot_files:
        file_url = f"{os.getenv('JUPYTER_URL')}/api/contents/{fname}?content=1"
        r = requests.get(file_url, headers=headers)
        if r.status_code != 200:
            continue

        file_data = r.json()
        if file_data.get("type") == "file" and "content" in file_data:
            plots[fname] = file_data["content"]  # keep base64 string
            print(f"✅ Captured {fname} as base64")

    if not plots:
        print("ℹ️ No plots found.")
    return plots
