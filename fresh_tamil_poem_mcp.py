# fresh_tamil_poem_mcp.py
from fastapi import FastAPI
from pydantic import BaseModel
import httpx
import subprocess
import json
import time
import re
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
    temperature: float = 0.7
    max_tokens: int = 2000

def fresh_tamil_poem_notepad_execute(poem_content: str, save_directory: str = None) -> Dict[str, Any]:
    """Generates fresh Tamil poem and saves in current directory"""
    try:
        import pyautogui
        import pyperclip
        
        # Use current working directory if not specified
        if save_directory is None:
            save_directory = os.getcwd()
        
        # Full path for the file
        filename = "tamil_poem1.txt"
        full_path = os.path.join(save_directory, filename)
        
        # Write to file first (more reliable)
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(poem_content)
        
        # Now open the file in Notepad to show the user
        subprocess.Popen(['notepad.exe', full_path])
        time.sleep(2)  # Wait for Notepad to open
        
        # Optional: Bring to foreground
        pyautogui.hotkey('alt', 'tab')
        time.sleep(0.5)
        
        return {
            "status": "success",
            "action": "fresh_tamil_poem_creation",
            "filename": filename,
            "full_path": full_path,
            "directory": save_directory,
            "message": f"Generated fresh Tamil poem and saved as '{filename}' in current directory",
            "execution_steps": [
                f"Created file: {full_path}",
                "Wrote Tamil poem content to file",
                f"Opened {filename} in Notepad",
                "File saved in current working directory"
            ],
            "poem_preview": poem_content[:150] + "..." if len(poem_content) > 150 else poem_content
        }
        
    except ImportError:
        return {
            "status": "error",
            "action": "fresh_tamil_poem_creation",
            "error": "Required libraries not installed. Install with: pip install pyautogui pyperclip",
            "poem_content": poem_content,
            "attempted_path": os.path.join(save_directory or os.getcwd(), "tamil_poem1.txt") if save_directory else "unknown"
        }
    except Exception as e:
        return {
            "status": "error",
            "action": "fresh_tamil_poem_creation", 
            "error": str(e),
            "poem_content": poem_content,
            "attempted_path": os.path.join(save_directory or os.getcwd(), "tamil_poem1.txt") if save_directory else "unknown"
        }

async def call_ollama_generate_fresh_poem(messages: List[Dict[str, str]], temperature: float = 0.7) -> str:
    """Call your networked Ollama to generate fresh Tamil poem"""
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            system_prompt = """
You are a creative Tamil poet. When asked to write Tamil poems:
1. Generate completely original Tamil poetry (not copied)
2. Focus on the requested theme (sky, rain, nature, etc.)
3. Use proper Tamil grammar and poetic style
4. Include appropriate line breaks and formatting

WHEN TO SAVE TO NOTEPAD:
When user asks to save/write/create a Tamil poem in Notepad, respond with EXACTLY this JSON:
{"tool_call": {"name": "fresh_tamil_poem_notepad", "arguments": {"poem_content": "your_freshly_generated_tamil_poem_here"}}}

EXAMPLE:
User: "Write a fresh Tamil poem about rain in Notepad"
You: {"tool_call": {"name": "fresh_tamil_poem_notepad", "arguments": {"poem_content": "மழை மலர்களை தூய்மை செய்கின்றது\\n\\nவானம் இருளாகி...[your original content]"}}}

User: "Create a new Tamil poem about sky"
You: {"tool_call": {"name": "fresh_tamil_poem_notepad", "arguments": {"poem_content": "வானம் மேகங்களால் மூடப்பட்டு...[your original content]"}}}

IMPORTANT:
1. ALWAYS generate fresh, original Tamil content
2. NEVER copy from examples
3. Use EXACT tool_call JSON format for Notepad saving
4. For normal conversation, respond normally (not JSON)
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
async def fresh_tamil_poem_chat_completion(request: ChatRequest):
    """MCP endpoint for fresh Tamil poem generation"""
    
    ollama_messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
    ollama_response = await call_ollama_generate_fresh_poem(ollama_messages, request.temperature)
    
    tool_call = parse_tool_call(ollama_response)
    
    if tool_call and isinstance(tool_call, dict):
        tool_name = tool_call.get("name")
        tool_arguments = tool_call.get("arguments", {})
        
        if tool_name == "fresh_tamil_poem_notepad":
            try:
                poem_content = tool_arguments.get("poem_content", "")
                
                if poem_content and len(poem_content.strip()) > 10:  # Ensure it's substantial content
                    # Save in current working directory
                    current_dir = os.getcwd()
                    tool_result = fresh_tamil_poem_notepad_execute(poem_content, current_dir)
                    
                    return {
                        "message": {
                            "role": "assistant",
                            "content": f"நான் புதிய ஒரு தமிழ் கவிதையை உருவாக்கி உங்கள் தற்போதைய கோப்புறையில் tamil_poem1.txt என சேமித்தேன்!\n\n{json.dumps(tool_result, indent=2, ensure_ascii=False)}"
                        },
                        "tool_call_executed": True,
                        "tool_name": "fresh_tamil_poem_notepad",
                        "tool_arguments": tool_arguments,
                        "tool_result": tool_result
                    }
                else:
                    return {
                        "message": {
                            "role": "assistant",
                            "content": "மன்னிக்கவும், எனக்கு சரியான கவிதை உருவாக்க முடியவில்லை. மீண்டும் முயற்சிக்கவும்!"
                        },
                        "tool_call_executed": False
                    }
            except Exception as e:
                return {
                    "message": {
                        "role": "assistant",
                        "content": f"பிழை: கவிதையை உருவாக்குவதில் சிக்கல்: {str(e)}"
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

@app.post("/generate/tamil_poem")
async def generate_fresh_tamil_poem_endpoint(theme: str = "sky and rain"):
    """Direct endpoint to generate fresh Tamil poem"""
    messages = [{
        "role": "user", 
        "content": f"Write a fresh Tamil poem about {theme} and save it in Notepad"
    }]
    
    # This will trigger the AI to generate and save the poem
    request_data = ChatRequest(messages=messages)
    result = await fresh_tamil_poem_chat_completion(request_data)
    return result

@app.get("/current_directory")
async def get_current_directory():
    """Get current working directory"""
    return {
        "current_directory": os.getcwd(),
        "message": "This is where tamil_poem1.txt will be saved"
    }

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
                "model": OLLAMA_MODEL,
                "current_working_directory": os.getcwd()
            }
    except Exception as e:
        return {
            "status": "unhealthy",
            "ollama_reachable": False,
            "error": str(e),
            "current_working_directory": os.getcwd()
        }

if __name__ == "__main__":
    import uvicorn
    print(f"Starting server in directory: {os.getcwd()}")
    print("Tamil poem will be saved in this directory")
    uvicorn.run(app, host="0.0.0.0", port=3000)