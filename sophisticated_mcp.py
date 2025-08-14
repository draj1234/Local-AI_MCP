# sophisticated_mcp.py
from fastapi import FastAPI
from pydantic import BaseModel
import httpx
import subprocess
import json
from typing import List, Dict, Any
import re
import asyncio

app = FastAPI()

# Your Ollama configuration
OLLAMA_HOST = "http://192.168.1.13:11434"
OLLAMA_MODEL = "qwen3-coder:30b"

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    temperature: float = 0.3  # Lower temperature for more precise tool calling
    max_tokens: int = 1000

def calculate_expression(expression: str) -> Dict[str, Any]:
    """Safely calculate expression using PowerShell"""
    try:
        # Clean the expression
        clean_expr = re.sub(r'[^0-9+\-*/(). ]', '', expression)
        
        # Use PowerShell to calculate
        cmd = f'powershell -Command "{clean_expr}"'
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
        
        if result.returncode == 0:
            return {
                "status": "success",
                "expression": clean_expr,
                "result": result.stdout.strip(),
                "raw_output": result.stdout
            }
        else:
            return {
                "status": "error",
                "expression": clean_expr,
                "error": result.stderr,
                "result": None
            }
    except Exception as e:
        return {
            "status": "error",
            "expression": expression,
            "error": str(e),
            "result": None
        }

def search_web(query: str) -> Dict[str, Any]:
    """Simulate web search tool"""
    return {
        "status": "success",
        "query": query,
        "result": f"Search results for '{query}': [Simulated search results would appear here]",
        "tool_name": "web_search"
    }

def get_system_info() -> Dict[str, Any]:
    """Get basic system information"""
    try:
        # Get Windows version
        cmd = 'powershell -Command "(Get-WmiObject -Class Win32_OperatingSystem).Caption"'
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
        
        return {
            "status": "success",
            "tool_name": "system_info",
            "result": f"Operating System: {result.stdout.strip()}",
            "details": {
                "os": result.stdout.strip() if result.returncode == 0 else "Unknown"
            }
        }
    except Exception as e:
        return {
            "status": "error",
            "tool_name": "system_info", 
            "error": str(e),
            "result": None
        }

# Available tools
TOOLS = {
    "calculator": {
        "function": calculate_expression,
        "description": "Performs mathematical calculations using Windows PowerShell",
        "parameters": {
            "expression": "Mathematical expression to calculate (e.g., '2+2', '(10*5)/2')"
        }
    },
    "web_search": {
        "function": search_web,
        "description": "Searches the web for information",
        "parameters": {
            "query": "Search query string"
        }
    },
    "system_info": {
        "function": get_system_info,
        "description": "Gets basic system information",
        "parameters": {}
    }
}

async def call_ollama_with_tools(messages: List[Dict[str, str]], temperature: float = 0.3) -> str:
    """Call your networked Ollama instance with tool definitions"""
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            # Create detailed tool descriptions for the AI
            tool_descriptions = []
            for tool_name, tool_info in TOOLS.items():
                tool_desc = {
                    "name": tool_name,
                    "description": tool_info["description"],
                    "parameters": tool_info["parameters"]
                }
                tool_descriptions.append(tool_desc)
            
            # System prompt with explicit tool calling instructions
            system_prompt = f"""
You are a helpful assistant with access to the following tools:

TOOLS AVAILABLE:
{json.dumps(tool_descriptions, indent=2)}

TOOL CALLING INSTRUCTIONS:
When you need to use a tool, you MUST respond with a JSON object in EXACTLY this format:
{{"tool_call": {{"name": "tool_name", "arguments": {{"parameter_name": "parameter_value"}}}}}}

EXAMPLES:
For calculation: {{"tool_call": {{"name": "calculator", "arguments": {{"expression": "2+2"}}}}}}
For search: {{"tool_call": {{"name": "web_search", "arguments": {{"query": "weather today"}}}}}}
For system info: {{"tool_call": {{"name": "system_info", "arguments": {{}}}}}}

IMPORTANT RULES:
1. ONLY use the exact tool names listed above
2. ONLY return the JSON tool_call format when using tools
3. For normal conversation, respond normally (not in JSON)
4. If you make a mistake, correct it in the next response

Conversation History:
"""
            
            # Combine all messages
            conversation = system_prompt + "\n"
            for msg in messages:
                conversation += f"{msg['role']}: {msg['content']}\n"
            
            conversation += "assistant:"
            
            payload = {
                "model": OLLAMA_MODEL,
                "prompt": conversation,
                "stream": False,
                "temperature": temperature,
                "stop": ["\nUser:", "\nSystem:"]
            }
            
            response = await client.post(
                f"{OLLAMA_HOST}/api/generate",
                json=payload
            )
            
            result = response.json()
            return result.get("response", "").strip()
            
    except Exception as e:
        return f"Error calling Ollama: {str(e)}"

def parse_tool_call(response_text: str) -> Dict[str, Any]:
    """Parse tool call from AI response"""
    try:
        # Look for JSON in the response
        response_text = response_text.strip()
        
        # Try to find JSON object
        if '"tool_call"' in response_text:
            # Extract JSON part
            json_start = response_text.find('{')
            json_end = response_text.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                parsed = json.loads(json_str)
                if "tool_call" in parsed:
                    return parsed["tool_call"]
        
        # Try parsing entire response as JSON
        parsed = json.loads(response_text)
        if "tool_call" in parsed:
            return parsed["tool_call"]
            
    except json.JSONDecodeError:
        pass
    except Exception:
        pass
    
    return None

@app.post("/chat/completions")
async def sophisticated_chat_completion(request: ChatRequest):
    """Sophisticated MCP endpoint with proper JSON tool calling"""
    
    # Convert messages
    ollama_messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
    
    # Get response from Ollama
    ollama_response = await call_ollama_with_tools(ollama_messages, request.temperature)
    
    # Try to parse tool call
    tool_call = parse_tool_call(ollama_response)
    
    if tool_call and isinstance(tool_call, dict):
        tool_name = tool_call.get("name")
        tool_arguments = tool_call.get("arguments", {})
        
        # Check if tool exists
        if tool_name in TOOLS:
            try:
                # Execute the tool
                tool_function = TOOLS[tool_name]["function"]
                tool_result = tool_function(**tool_arguments)
                
                # Return tool execution result
                return {
                    "message": {
                        "role": "assistant",
                        "content": json.dumps(tool_result, indent=2)
                    },
                    "tool_call_executed": True,
                    "tool_name": tool_name,
                    "tool_arguments": tool_arguments,
                    "tool_result": tool_result
                }
            except Exception as e:
                return {
                    "message": {
                        "role": "assistant",
                        "content": f"Error executing tool '{tool_name}': {str(e)}"
                    },
                    "tool_call_executed": False,
                    "error": str(e)
                }
    
    # Return normal response if no valid tool call
    return {
        "message": {
            "role": "assistant",
            "content": ollama_response
        },
        "tool_call_executed": False,
        "raw_ai_response": ollama_response
    }

@app.get("/tools")
async def list_tools():
    """List available tools"""
    tool_list = []
    for name, info in TOOLS.items():
        tool_list.append({
            "name": name,
            "description": info["description"],
            "parameters": info["parameters"]
        })
    return {"tools": tool_list}

@app.post("/tools/execute")
async def execute_tool(tool_name: str, arguments: Dict[str, Any] = None):
    """Direct tool execution endpoint"""
    if arguments is None:
        arguments = {}
        
    if tool_name in TOOLS:
        try:
            tool_function = TOOLS[tool_name]["function"]
            result = tool_function(**arguments)
            return result
        except Exception as e:
            return {"status": "error", "error": str(e)}
    else:
        return {"status": "error", "error": f"Unknown tool: {tool_name}"}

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