# mcp_ollama_calculator.py (CORRECTED)
from fastapi import FastAPI
from pydantic import BaseModel
import httpx
import subprocess
import json
from typing import List, Dict, Any
import re

app = FastAPI()

# Your Ollama configuration
OLLAMA_HOST = "http://192.168.1.13:11434"
OLLAMA_MODEL = "qwen3-coder:30b"

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    temperature: float = 0.7
    max_tokens: int = 1000

def calculate_expression(expression: str) -> str:
    """Safely calculate expression using PowerShell"""
    try:
        # Clean the expression
        clean_expr = re.sub(r'[^0-9+\-*/(). ]', '', expression)
        
        # Use PowerShell to calculate
        cmd = f'powershell -Command "{clean_expr}"'
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
        
        if result.returncode == 0:
            return result.stdout.strip()
        else:
            return f"Error: {result.stderr}"
    except Exception as e:
        return f"Error calculating: {str(e)}"

async def call_ollama(messages: List[Dict[str, str]], temperature: float = 0.7) -> str:
    """Call your networked Ollama instance"""
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            # Prepare messages for Ollama
            prompt_parts = []
            for msg in messages:
                prompt_parts.append(f"{msg['role']}: {msg['content']}")
            
            full_prompt = "\n".join(prompt_parts) + "\nassistant:"
            
            payload = {
                "model": OLLAMA_MODEL,
                "prompt": full_prompt,
                "stream": False,
                "temperature": temperature
            }
            
            response = await client.post(
                f"{OLLAMA_HOST}/api/generate",
                json=payload
            )
            
            result = response.json()
            return result.get("response", "").strip()
            
    except Exception as e:
        return f"Error calling Ollama: {str(e)}"

@app.post("/chat/completions")
async def chat_completion(request: ChatRequest):
    """MCP endpoint that uses your networked Ollama with calculator tool"""
    
    # Convert messages to the format Ollama expects
    ollama_messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
    
    # Get response from Ollama
    ollama_response = await call_ollama(ollama_messages, request.temperature)
    
    # Simple check for calculation requests
    user_content = request.messages[-1].content.lower()
    if any(word in user_content for word in ["calculate", "compute", "what is", "what's"]) or re.search(r'\d+[\+\-\*\/]\d+', user_content):
        # Extract expression
        expr_match = re.search(r'[\d\+\-\*\/\(\)\. ]+', user_content)
        if expr_match:
            expression = expr_match.group().strip()
            if expression and len(expression) > 1:  # Make sure it's a valid expression
                calculation_result = calculate_expression(expression)
                return {
                    "message": {
                        "role": "assistant",
                        "content": f"I calculated that for you: {expression} = {calculation_result}"
                    },
                    "tool_used": "calculator",
                    "tool_result": calculation_result
                }
    
    # Return normal Ollama response
    return {
        "message": {
            "role": "assistant",
            "content": ollama_response
        },
        "tool_used": None
    }

@app.get("/health")
async def health_check():
    """Check if we can reach your Ollama instance"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{OLLAMA_HOST}/api/tags")
            if response.status_code == 200:
                return {
                    "status": "healthy",
                    "ollama_reachable": True,
                    "host": OLLAMA_HOST,
                    "model": OLLAMA_MODEL
                }
            else:
                return {
                    "status": "unhealthy",
                    "ollama_reachable": False,
                    "error": f"Status code: {response.status_code}"
                }
    except Exception as e:
        return {
            "status": "unhealthy",
            "ollama_reachable": False,
            "error": str(e)
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=3000)