# notepad_tamil_poem_mcp.py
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
    temperature: float = 0.7  # Higher temperature for creative writing
    max_tokens: int = 2000

def notepad_tamil_poem_execute(poem_content: str, title: str = "Tamil_Poem") -> Dict[str, Any]:
    """Actually opens Notepad and types a Tamil poem"""
    try:
        import pyautogui
        import pyperclip
        
        # Clean the title
        clean_title = re.sub(r'[^\w\-_\. ]', '_', title)
        
        # Open Notepad
        subprocess.Popen('notepad.exe')
        time.sleep(2)  # Wait for Notepad to open
        
        # Type the poem content
        # First, copy to clipboard to avoid typing issues with Tamil characters
        pyperclip.copy(poem_content)
        time.sleep(0.5)
        
        # Paste the content
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(1)
        
        # Save the file
        pyautogui.hotkey('ctrl', 's')
        time.sleep(1)
        
        # Type the filename
        filename = f"{clean_title}_{int(time.time())}.txt"
        for char in filename:
            pyautogui.press(char)
            time.sleep(0.05)
        
        time.sleep(0.5)
        pyautogui.press('enter')
        time.sleep(1)
        
        return {
            "status": "success",
            "action": "notepad_poem_creation",
            "poem_title": title,
            "filename": filename,
            "message": f"Opened Notepad, typed the Tamil poem about sky and rain, and saved as {filename}",
            "execution_steps": [
                "Opened Windows Notepad",
                "Pasted the Tamil poem content",
                "Pressed Ctrl+S to save",
                f"Typed filename: {filename}",
                "Pressed Enter to save file",
                "Poem saved successfully!"
            ],
            "poem_preview": poem_content[:200] + "..." if len(poem_content) > 200 else poem_content
        }
        
    except ImportError:
        return {
            "status": "error",
            "action": "notepad_poem_creation",
            "error": "Required libraries not installed. Install with: pip install pyautogui pyperclip",
            "poem_content": poem_content
        }
    except Exception as e:
        return {
            "status": "error",
            "action": "notepad_poem_creation", 
            "error": str(e),
            "poem_content": poem_content
        }

# Sample Tamil poem about sky and rain (you can replace this with AI-generated content)
TAMIL_POEM_ABOUT_SKY_RAIN = """வானம் மழை

மேகங்கள் பறக்கும் வானம் போல,
உன் கண்களில் நீர் ததும்புகின்றது.
மழைத்துளிகள் பொழியும் இரவில்,
உன் நினைவுகள் என்னை தாங்குகின்றன.

கருமேகம் போல உன் மனம் இருளாக,
மின்னல் போல உன் சிரிப்பு ஒளிருகின்றது.
மழை வீழும் ஓசையில்,
உன் குரல் என் உள்ளத்தில் ஒலிக்கின்றது.

வானம் திறக்கும் போது,
நம் நெஞ்சுகளும் திறக்கின்றன.
மழை நீங்கும் காலை,
நம் காதலும் புதிதாக பூத்திடும்."""

async def call_ollama_for_poem(messages: List[Dict[str, str]], temperature: float = 0.7) -> str:
    """Call your networked Ollama instance for poem generation"""
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            # System prompt with explicit notepad tool instructions
            system_prompt = """
You are a creative Tamil poet assistant with access to a real Windows Notepad tool.

WHEN TO USE THE NOTEPAD TOOL:
- When user asks for Tamil poems, especially about nature (sky, rain, etc.)
- When user wants you to "write a poem in Notepad" or "create a Tamil poem"
- When asked to save or show poems in a text editor

HOW TO USE THE NOTEPAD TOOL:
Respond with EXACTLY this JSON format:
{"tool_call": {"name": "notepad_tamil_poem", "arguments": {"poem_content": "your_tamil_poem_here", "title": "optional_title"}}}

EXAMPLES:
User: "Write a Tamil poem about the sky and rain"
You: {"tool_call": {"name": "notepad_tamil_poem", "arguments": {"poem_content": "வானம் மழை\\n\\nமேகங்கள் பறக்கும் வானம் போல...", "title": "Sky_and_Rain"}}}

User: "Create a Tamil poem about nature in Notepad"
You: {"tool_call": {"name": "notepad_tamil_poem", "arguments": {"poem_content": "இயற்கையின் கீதம்\\n\\nமலைகள் மேல் மேகம் பறக்கும்...", "title": "Nature_Song"}}}

User: "Hello"
You: Hello! I can write beautiful Tamil poems and open them in Notepad for you!

IMPORTANT:
1. ONLY use the tool_call format when creating/saving poems
2. Write authentic Tamil poems with proper formatting
3. Include appropriate titles
4. For normal conversation, respond normally (not JSON)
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
                "temperature": temperature,
                "num_predict": 2000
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
async def notepad_poem_chat_completion(request: ChatRequest):
    """MCP endpoint that opens Notepad and creates Tamil poems"""
    
    # Convert messages
    ollama_messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
    
    # Get response from Ollama
    ollama_response = await call_ollama_for_poem(ollama_messages, request.temperature)
    
    # Try to parse tool call
    tool_call = parse_tool_call(ollama_response)
    
    if tool_call and isinstance(tool_call, dict):
        tool_name = tool_call.get("name")
        tool_arguments = tool_call.get("arguments", {})
        
        # Execute notepad poem creation if requested
        if tool_name == "notepad_tamil_poem":
            try:
                poem_content = tool_arguments.get("poem_content", TAMIL_POEM_ABOUT_SKY_RAIN)
                title = tool_arguments.get("title", "Tamil_Poem")
                
                if poem_content:
                    tool_result = notepad_tamil_poem_execute(poem_content, title)
                    
                    return {
                        "message": {
                            "role": "assistant",
                            "content": f"I created a Tamil poem about sky and rain in Notepad for you!\n\n{json.dumps(tool_result, indent=2)}"
                        },
                        "tool_call_executed": True,
                        "tool_name": "notepad_tamil_poem",
                        "tool_arguments": tool_arguments,
                        "tool_result": tool_result
                    }
            except Exception as e:
                return {
                    "message": {
                        "role": "assistant",
                        "content": f"Error creating poem in Notepad: {str(e)}"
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

@app.post("/tools/notepad_poem_demo")
async def notepad_poem_demo():
    """Demo endpoint to test notepad poem creation"""
    demo_poem = """வானம் மழை - Demo

மேகங்கள் பறக்கும் வானம் போல,
உன் கண்களில் நீர் ததும்புகின்றது.
மழைத்துளிகள் பொழியும் இரவில்,
உன் நினைவுகள் என்னை தாங்குகின்றன."""

    result = notepad_tamil_poem_execute(demo_poem, "Demo_Tamil_Poem")
    return result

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