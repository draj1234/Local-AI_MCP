# safe_notepad_mcp.py
from fastapi import FastAPI
from pydantic import BaseModel
import httpx
import subprocess
import json
import time
import os
from typing import List, Dict, Any

app = FastAPI()

# Your Ollama configuration
OLLAMA_HOST = "http://192.168.1.13:11434"
OLLAMA_MODEL = "qwen3-coder:30b"

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    client_working_directory: str = None

def safe_file_based_notepad_handler(user_request: str, client_directory: str = None) -> Dict[str, Any]:
    """Safe Notepad handler that uses file operations instead of UI automation"""
    try:
        # Use client's directory
        target_dir = client_directory or os.getcwd()
        if not os.path.exists(target_dir):
            target_dir = os.getcwd()
        
        # Extract what user wants to write
        content_to_write = "Hello from MCP! This is an automated file creation."
        
        # Try to extract content from request
        if "write" in user_request.lower():
            parts = user_request.lower().split("write")
            if len(parts) > 1:
                content_part = parts[1].split("and")[0].split("then")[0].strip()
                if content_part and len(content_part) > 5:
                    content_to_write = content_part
        
        # Create filename
        filename = "mcp_notepad_file.txt"
        full_path = os.path.join(target_dir, filename)
        
        # Write content to file
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(content_to_write)
        
        # Only open Notepad at the very end, briefly
        if "open" in user_request.lower() or "show" in user_request.lower():
            # Open the file in Notepad
            subprocess.Popen(['notepad.exe', full_path])
            time.sleep(2)  # Brief moment to see it
            # Note: We don't try to close it automatically to avoid interference
            
        return {
            "status": "success",
            "message": f"Created file: {full_path}",
            "file_path": full_path,
            "content_written": content_to_write,
            "actions_performed": ["file_created"],
            "safe_execution": True,
            "note": "File created safely without UI automation"
        }
        
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "safe_execution": True
        }

@app.post("/chat/completions")
async def chat_completion(request: ChatRequest):
    try:
        user_message = request.messages[-1].content.lower()
        
        # Handle Notepad requests with safe file-based approach
        if "notepad" in user_message:
            result = safe_file_based_notepad_handler(user_message, request.client_working_directory)
            
            return {
                "message": {
                    "role": "assistant",
                    "content": json.dumps(result, indent=2)
                }
            }
        else:
            # Normal conversation with Ollama
            async with httpx.AsyncClient(timeout=300.0) as client:
                conversation = ""
                for msg in [{"role": msg.role, "content": msg.content} for msg in request.messages]:
                    conversation += f"{msg['role']}: {msg['content']}\n"
                
                payload = {
                    "model": OLLAMA_MODEL,
                    "prompt": conversation,
                    "stream": False
                }
                
                response = await client.post(f"{OLLAMA_HOST}/api/generate", json=payload)
                ai_response = response.json().get("response", "").strip()
                
                return {
                    "message": {
                        "role": "assistant",
                        "content": ai_response
                    }
                }
        
    except Exception as e:
        return {
            "message": {
                "role": "assistant",
                "content": f"Error: {str(e)}"
            }
        }

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "server_directory": os.getcwd(),
        "safe_mode": True,
        "message": "Safe file-based Notepad MCP - no UI automation"
    }

if __name__ == "__main__":
    import uvicorn
    print("Safe Notepad MCP Server Ready!")
    print("Uses file operations only - no risky UI automation")
    print("Try: python client.py \"notepad write hello world\"")
    uvicorn.run(app, host="0.0.0.0", port=3000)