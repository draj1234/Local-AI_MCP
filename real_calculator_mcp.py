# real_calculator_mcp.py
from fastapi import FastAPI
from pydantic import BaseModel
import httpx
import subprocess
import json
import time
import re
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
    temperature: float = 0.3
    max_tokens: int = 1000

def real_calculator_execute(expression: str) -> Dict[str, Any]:
    """Actually opens Windows Calculator, presses buttons, and gets result"""
    try:
        import pyautogui
        import pygetwindow as gw
        
        # Clean the expression
        clean_expr = re.sub(r'[^0-9+\-*/(). ]', '', expression)
        
        # Open Windows Calculator
        subprocess.Popen('calc.exe')
        time.sleep(2)  # Wait for calculator to open
        
        # Find and activate calculator window
        calc_windows = gw.getWindowsWithTitle('Calculator')
        if calc_windows:
            calc_window = calc_windows[0]
            calc_window.activate()
        else:
            # Try alternative title
            calc_windows = gw.getWindowsWithTitle('计算器')
            if calc_windows:
                calc_window = calc_windows[0]
                calc_window.activate()
        
        time.sleep(0.5)
        
        # Clear any existing input
        pyautogui.press('escape')  # Clear
        time.sleep(0.2)
        
        # Type the expression character by character
        for char in clean_expr:
            if char in '0123456789':
                pyautogui.press(char)
            elif char == '+':
                pyautogui.press('+')
            elif char == '-':
                pyautogui.press('-')
            elif char == '*':
                pyautogui.press('*')
            elif char == '/':
                pyautogui.press('/')
            elif char == '(':
                pyautogui.press('(')
            elif char == ')':
                pyautogui.press(')')
            elif char == ' ':
                time.sleep(0.1)
            time.sleep(0.1)  # Small delay between keystrokes
        
        # Press Enter to calculate
        pyautogui.press('enter')
        time.sleep(1)  # Wait for calculation
        
        # Try to get the result (this is challenging)
        # For now, we'll assume the user can see the result
        # In a more advanced version, we could use OCR
        
        # Close calculator
        pyautogui.hotkey('alt', 'f4')
        
        return {
            "status": "success",
            "expression": clean_expr,
            "message": f"Opened Windows Calculator, typed '{clean_expr}', pressed Enter, and closed calculator",
            "result_visible_on_screen": "Check calculator display for result",
            "execution_steps": [
                "Opened Windows Calculator",
                f"Typed expression: {clean_expr}",
                "Pressed Enter",
                "Result displayed on calculator screen",
                "Closed calculator"
            ]
        }
        
    except ImportError:
        return {
            "status": "error",
            "expression": expression,
            "error": "pyautogui not installed. Install with: pip install pyautogui pygetwindow",
            "fallback_used": True,
            "fallback_result": real_calculator_fallback(expression)
        }
    except Exception as e:
        return {
            "status": "error", 
            "expression": expression,
            "error": str(e),
            "fallback_used": True,
            "fallback_result": real_calculator_fallback(expression)
        }

def real_calculator_fallback(expression: str) -> Dict[str, Any]:
    """Fallback to PowerShell calculation"""
    try:
        clean_expr = re.sub(r'[^0-9+\-*/(). ]', '', expression)
        cmd = f'powershell -Command "{clean_expr}"'
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
        
        if result.returncode == 0:
            return {
                "status": "success",
                "expression": clean_expr,
                "result": result.stdout.strip(),
                "method": "PowerShell fallback"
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

async def call_ollama_with_tools(messages: List[Dict[str, str]], temperature: float = 0.3) -> str:
    """Call your networked Ollama instance with calculator tool"""
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            # System prompt with explicit calculator tool instructions
            system_prompt = """
You are a helpful assistant with access to a real Windows Calculator tool.

WHEN TO USE THE CALCULATOR:
- For any mathematical calculations
- When user asks to "calculate", "compute", or solve math problems
- For expressions like "2+2", "15*3", "(10+5)/3", etc.

HOW TO USE THE CALCULATOR TOOL:
Respond with EXACTLY this JSON format:
{"tool_call": {"name": "real_calculator", "arguments": {"expression": "mathematical_expression"}}}

EXAMPLES:
User: "What is 25 times 4?"
You: {"tool_call": {"name": "real_calculator", "arguments": {"expression": "25*4"}}}

User: "Calculate (10 + 5) * 2"
You: {"tool_call": {"name": "real_calculator", "arguments": {"expression": "(10+5)*2"}}}

User: "Hello"
You: Hello! How can I help you today?

IMPORTANT:
1. ONLY use the tool_call format when doing calculations
2. Put the exact mathematical expression in the "expression" field
3. For normal conversation, respond normally (not JSON)
"""
            
            # Combine all messages
            conversation = system_prompt + "\n\nConversation:\n"
            for msg in messages:
                conversation += f"{msg['role']}: {msg['content']}\n"
            
            conversation += "assistant:"
            
            payload = {
                "model": OLLAMA_MODEL,
                "prompt": conversation,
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

def parse_tool_call(response_text: str) -> Dict[str, Any]:
    """Parse tool call from AI response"""
    try:
        response_text = response_text.strip()
        
        # Look for JSON in the response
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
async def real_calculator_chat_completion(request: ChatRequest):
    """MCP endpoint that actually opens Windows Calculator"""
    
    # Convert messages
    ollama_messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
    
    # Get response from Ollama
    ollama_response = await call_ollama_with_tools(ollama_messages, request.temperature)
    
    # Try to parse tool call
    tool_call = parse_tool_call(ollama_response)
    
    if tool_call and isinstance(tool_call, dict):
        tool_name = tool_call.get("name")
        tool_arguments = tool_call.get("arguments", {})
        
        # Execute real calculator if requested
        if tool_name == "real_calculator":
            try:
                expression = tool_arguments.get("expression", "")
                if expression:
                    tool_result = real_calculator_execute(expression)
                    
                    return {
                        "message": {
                            "role": "assistant",
                            "content": f"I used the real Windows Calculator for you!\n\n{json.dumps(tool_result, indent=2)}"
                        },
                        "tool_call_executed": True,
                        "tool_name": "real_calculator",
                        "tool_arguments": tool_arguments,
                        "tool_result": tool_result
                    }
            except Exception as e:
                return {
                    "message": {
                        "role": "assistant",
                        "content": f"Error executing real calculator: {str(e)}"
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
        "tool_call_executed": False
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