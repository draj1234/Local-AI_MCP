# tamil_poem_notepad_mcp.py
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
    temperature: float = 0.7
    max_tokens: int = 2000

def tamil_poem_notepad_execute(poem_content: str) -> Dict[str, Any]:
    """Opens fresh Notepad, types Tamil poem, saves as tamil_poem1.txt"""
    try:
        import pyautogui
        import pyperclip
        
        # Close any existing Notepad instances first (optional)
        # subprocess.run(['taskkill', '/f', '/im', 'notepad.exe'], capture_output=True)
        
        # Open fresh Notepad
        subprocess.Popen('notepad.exe')
        time.sleep(2)  # Wait for Notepad to open
        
        # Clear any potential default content (Ctrl+A then Delete)
        pyautogui.hotkey('ctrl', 'a')
        time.sleep(0.2)
        pyautogui.press('delete')
        time.sleep(0.2)
        
        # Copy poem to clipboard (safer for Tamil characters)
        pyperclip.copy(poem_content)
        time.sleep(0.5)
        
        # Paste the poem content
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(1)
        
        # Save as tamil_poem1.txt
        pyautogui.hotkey('ctrl', 's')
        time.sleep(1)
        
        # Type the exact filename: tamil_poem1.txt
        filename = "tamil_poem1.txt"
        for char in filename:
            pyautogui.press(char)
            time.sleep(0.05)
        
        time.sleep(0.5)
        pyautogui.press('enter')
        time.sleep(1)
        
        # Optional: Bring Notepad to foreground
        pyautogui.hotkey('alt', 'tab')
        time.sleep(0.2)
        
        return {
            "status": "success",
            "action": "tamil_poem_creation",
            "filename": filename,
            "message": f"Created fresh Notepad file and saved Tamil poem as '{filename}'",
            "execution_steps": [
                "Opened fresh Windows Notepad",
                "Cleared any default content",
                "Pasted the Tamil poem content",
                "Pressed Ctrl+S to save",
                f"Typed exact filename: {filename}",
                "Pressed Enter to save file",
                f"File '{filename}' created successfully!"
            ],
            "poem_preview": poem_content[:150] + "..." if len(poem_content) > 150 else poem_content
        }
        
    except ImportError:
        return {
            "status": "error",
            "action": "tamil_poem_creation",
            "error": "Required libraries not installed. Install with: pip install pyautogui pyperclip",
            "poem_content": poem_content
        }
    except Exception as e:
        return {
            "status": "error",
            "action": "tamil_poem_creation", 
            "error": str(e),
            "poem_content": poem_content
        }

# Beautiful Tamil poem about sky and rain
TAMIL_POEM_SKY_RAIN = """மேக வானம்

வானம் மேகங்களால் மூடப்பட்டு,
மழைத்துளிகள் பொழிகின்றன.
காற்றின் இசையுடன் இலைகள் ஆட,
இயற்கை ஒரு கீதம் பாடுகின்றது.

மின்னல் வெளிச்சம் குறுகிய நேரம்,
முழு வானமும் இருளாகி விடுகின்றது.
ஆனால் மழை நீங்கிய பின்பு,
மீண்டும் சூரியன் கதிர்கள் பிரகாசிக்கின்றன.

வானம் என்றால் விரிவும், ஆழமும்,
மழை என்றால் உயிருக்கான தண்ணீரும்.
இயற்கையின் இந்த அழகு தொடர்ந்து,
நம் உள்ளத்தில் அமைதியை பரப்புகின்றது."""

async def call_ollama_for_tamil_poem(messages: List[Dict[str, str]], temperature: float = 0.7) -> str:
    """Call your networked Ollama for Tamil poem generation"""
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            system_prompt = """
You are a Tamil poet assistant who can create poems and save them in Notepad.

WHEN TO USE NOTEPAD TOOL:
- When asked to write Tamil poems about nature (sky, rain, etc.)
- When asked to save poems in Notepad
- When user wants to see poems in a text file

HOW TO USE THE TOOL:
Respond with EXACTLY this JSON format:
{"tool_call": {"name": "tamil_poem_notepad", "arguments": {"poem_content": "your_complete_tamil_poem_here"}}}

EXAMPLE:
User: "Write a Tamil poem about sky and rain in Notepad"
You: {"tool_call": {"name": "tamil_poem_notepad", "arguments": {"poem_content": "மேக வானம்\\n\\nவானம் மேகங்களால் மூடப்பட்டு..."}}}

User: "Create a Tamil poem about rain"
You: {"tool_call": {"name": "tamil_poem_notepad", "arguments": {"poem_content": "மழை மலர்களை தூய்மை செய்கின்றது..."}}}

IMPORTANT:
1. Generate complete Tamil poems with proper titles and formatting
2. Use the EXACT tool_call JSON format when saving to Notepad
3. For normal conversation, respond normally
"""
            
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
        
        if '"tool_call"' in response_text:
            json_start = response_text.find('{')
            json_end = response_text.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                parsed = json.loads(json_str)
                if "tool_call" in parsed:
                    return parsed["tool_call"]
        
        parsed = json.loads(response_text)
        if "tool_call" in parsed:
            return parsed["tool_call"]
            
    except json.JSONDecodeError:
        pass
    except Exception:
        pass
    
    return None

@app.post("/chat/completions")
async def tamil_poem_chat_completion(request: ChatRequest):
    """MCP endpoint for Tamil poem creation in Notepad"""
    
    ollama_messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
    ollama_response = await call_ollama_for_tamil_poem(ollama_messages, request.temperature)
    
    tool_call = parse_tool_call(ollama_response)
    
    if tool_call and isinstance(tool_call, dict):
        tool_name = tool_call.get("name")
        tool_arguments = tool_call.get("arguments", {})
        
        if tool_name == "tamil_poem_notepad":
            try:
                poem_content = tool_arguments.get("poem_content", TAMIL_POEM_SKY_RAIN)
                
                if poem_content:
                    tool_result = tamil_poem_notepad_execute(poem_content)
                    
                    return {
                        "message": {
                            "role": "assistant",
                            "content": f"அருமை! நான் உங்களுக்காக தமிழில் ஒரு கவிதை எழுதி Notepad இல் tamil_poem1.txt என சேமித்தேன்!\n\n{json.dumps(tool_result, indent=2, ensure_ascii=False)}"
                        },
                        "tool_call_executed": True,
                        "tool_name": "tamil_poem_notepad",
                        "tool_arguments": tool_arguments,
                        "tool_result": tool_result
                    }
            except Exception as e:
                return {
                    "message": {
                        "role": "assistant",
                        "content": f"பிழை: Notepad இல் கவிதையை உருவாக்குவதில் சிக்கல்: {str(e)}"
                    },
                    "tool_call_executed": False,
                    "error": str(e)
                }
    
    return {
        "message": {
            "role": "assistant",
            "content": ollama_response
        },
        "tool_call_executed": False
    }

@app.get("/demo/tamil_poem")
async def demo_tamil_poem():
    """Demo endpoint - creates tamil_poem1.txt with sample poem"""
    result = tamil_poem_notepad_execute(TAMIL_POEM_SKY_RAIN)
    return result

@app.get("/health")
async def health_check():
    """Check if we can reach your Ollama instance"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{OLLAMA_HOST}/api/tags")
            return {
                "status": "healthy" if response.status_code == 200 else "unhealthy",
                "ollama_reachable": response.status_code == 200,
                "host": OLLAMA_HOST,
                "model": OLLAMA_MODEL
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