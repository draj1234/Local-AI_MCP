# fixed_directory_mcp.py
from fastapi import FastAPI
from pydantic import BaseModel
import httpx
import subprocess
import json
import time
import os
from typing import List, Dict, Any

app = FastAPI()  # Fixed: was FastFastAPI

# Your Ollama configuration
OLLAMA_HOST = "http://192.168.1.13:11434"
OLLAMA_MODEL = "qwen3-coder:30b"

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    client_working_directory: str = None

def save_tamil_poem_to_client_directory(poem_content: str, client_directory: str = None) -> Dict[str, Any]:
    """Saves Tamil poem to client's directory"""
    try:
        # Use client's directory or fallback to a safe default
        if client_directory and os.path.exists(client_directory):
            target_dir = client_directory
        else:
            # Try common directories
            target_dir = os.path.expanduser("~/Documents")
            if not os.path.exists(target_dir):
                target_dir = os.path.expanduser("~/Desktop")
            if not os.path.exists(target_dir):
                target_dir = os.getcwd()  # Fallback to current directory
        
        print(f"Saving to client directory: {target_dir}")
        
        # Create the full file path
        filename = "tamil_poem1.txt"
        full_path = os.path.join(target_dir, filename)
        
        # Save the file directly to the target directory
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(poem_content)
        
        # Open the saved file in Notepad
        subprocess.Popen(['notepad.exe', full_path])
        time.sleep(1)  # Give Notepad time to open
        
        return {
            "status": "success",
            "message": f"Saved Tamil poem to {full_path} and opened in Notepad",
            "file_path": full_path,
            "directory_used": target_dir,
            "filename": filename,
            "method": "direct_file_save"
        }
        
    except Exception as e:
        return {
            "status": "error", 
            "error": str(e),
            "attempted_path": full_path if 'full_path' in locals() else "unknown"
        }

@app.post("/chat/completions")
async def chat_completion(request: ChatRequest):
    try:
        # Check if user wants a Tamil poem
        user_message = request.messages[-1].content.lower()
        
        if any(phrase in user_message for phrase in ["tamil poem", "poem about", "write poem", "notepad poem", "tamil poetry"]):
            # Generate poem using Ollama
            async with httpx.AsyncClient(timeout=300.0) as client:
                # Extract topic from user message
                topic = "sky and rain"
                if "about" in user_message:
                    parts = user_message.split("about")
                    if len(parts) > 1:
                        topic = parts[1].replace("in notepad", "").replace("and save", "").strip()
                elif "on" in user_message:
                    parts = user_message.split("on")
                    if len(parts) > 1:
                        topic = parts[1].replace("in notepad", "").replace("and save", "").strip()
                
                prompt = f"""Write a beautiful, original Tamil poem about {topic}.
                Make it 4-6 lines with proper Tamil poetry structure.
                Return ONLY the poem content, no explanations or extra text."""
                
                payload = {
                    "model": OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "temperature": 0.7
                }
                
                response = await client.post(f"{OLLAMA_HOST}/api/generate", json=payload)
                poem_content = response.json().get("response", "").strip()
                
                if poem_content and len(poem_content) > 20:
                    # Save to client's directory
                    result = save_tamil_poem_to_client_directory(poem_content, request.client_working_directory)
                    
                    return {
                        "message": {
                            "role": "assistant",
                            "content": f"நான் உங்கள் கோப்புறையில் ஒரு தமிழ் கவிதையை சேமித்தேன்!\n\n{json.dumps(result, indent=2, ensure_ascii=False)}"
                        }
                    }
                else:
                    return {
                        "message": {
                            "role": "assistant",
                            "content": "மன்னிக்கவும், சரியான கவிதையை உருவாக்க முடியவில்லை."
                        }
                    }
        
        # Default response
        return {
            "message": {
                "role": "assistant",
                "content": "I can write Tamil poems and save them in your directory! Just ask me to write a poem about any topic and save it in Notepad."
            }
        }
        
    except Exception as e:
        return {
            "message": {
                "role": "assistant",
                "content": f"Error: {str(e)}"
            }
        }

@app.post("/tools/test_directory")
async def test_directory(client_directory: str = None):
    """Test endpoint to verify directory handling"""
    return {
        "provided_directory": client_directory,
        "directory_exists": os.path.exists(client_directory) if client_directory else False,
        "server_current_directory": os.getcwd(),
        "home_directory": os.path.expanduser("~"),
        "documents_directory": os.path.expanduser("~/Documents")
    }

@app.get("/health")
async def health():
    return {
        "status": "ok", 
        "server_directory": os.getcwd(),
        "message": "Ready for Tamil poem creation with proper directory handling!"
    }

if __name__ == "__main__":
    import uvicorn
    print(f"MCP Server running in directory: {os.getcwd()}")
    print("Ready for Tamil poem creation!")
    uvicorn.run(app, host="0.0.0.0", port=3000)