import requests
import websocket
import json
import uuid
import base64

# http://127.0.0.1:8888/lab?token=5f18f35bc6c5524f86a55ccf537e2846b63adb51021ae8b3


def run_in_jupyter(code: str) -> dict:
    headers = {"Authorization": f"token {TOKEN}", "Content-Type": "application/json"}

    # 1. Start a new kernel
    resp = requests.post(f"{JUPYTER_URL}/api/kernels", headers=headers)
    resp.raise_for_status()
    kernel_id = resp.json()["id"]

    # 2. Connect to kernel WebSocket
    ws_url = f"ws://127.0.0.1:8888/api/kernels/{kernel_id}/channels?token={TOKEN}"
    ws = websocket.create_connection(ws_url)

    # 3. Build execute message
    msg = {
        "header": {
            "msg_id": str(uuid.uuid4()),
            "username": "user",
            "session": str(uuid.uuid4()),
            "msg_type": "execute_request",
            "version": "5.0"
        },
        "parent_header": {},
        "metadata": {},
        "content": {"code": code, "silent": False}
    }

    # 4. Send code for execution
    ws.send(json.dumps(msg))

    # 5. Collect outputs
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

    # 6. Try to fetch output.png if it exists
    image_b64 = None
    file_url = f"{JUPYTER_URL}/api/contents/output.png?content=1"
    resp = requests.get(file_url, headers=headers)
    if resp.status_code == 200:
        file_data = resp.json()
        if file_data.get("type") == "file" and "content" in file_data:
            image_b64 = file_data["content"]  # base64 string

    # 7. Return text + optional image
    return {
        "text": "".join(outputs),
        "media": image_b64  # None if no image
    }


# Example usage
if __name__ == "__main__":
    code = """
import mediapy as media
import numpy as np
img = media.read_image('https://github.com/hhoppe/data/raw/main/image.png')
media.write_image("output.png", img)
print("Saved image with shape", img.shape)
"""
    result = run_in_jupyter(code)
    print("Text output:\n", result["text"])
    if result["media"]:
        with open("downloaded.png", "wb") as f:
            f.write(base64.b64decode(result["media"]))
        print("✅ Image saved as downloaded.png")
