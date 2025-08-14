# working_mcp_tamil_poem.py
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

def simple_notepad_save(poem_content: str, directory: str = None) -> Dict[str, Any]:
    """Simple function to save poem and open in Notepad"""
    try:
        target_dir = directory or os.getcwd()
        filename = "tamil_poem1.txt"
        full_path = os.path.join(target_dir, filename)
        
        # Save to file
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(poem_content)
        
        # Open in Notepad
        subprocess.Popen(['notepad.exe', full_path])
        
        return {
            "status": "success",
            "message": f"Saved poem to {full_path} and opened in Notepad",
            "file_path": full_path,
            "directory": target_dir
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}

@app.post("/chat/completions")
async def chat_completion(request: ChatRequest):
    try:
        # Simple direct approach - if user asks for Tamil poem, generate and save it
        user_message = request.messages[-1].content.lower()
        
        if any(word in user_message for word in ["tamil poem", "poem about", "write a poem", "notepad poem"]):
            # Generate poem using Ollama
            async with httpx.AsyncClient(timeout=300.0) as client:
                prompt = f"""Write a beautiful Tamil poem about {user_message}. 
                Make it original and creative. Return ONLY the poem content, no explanations."""
                
                payload = {
                    "model": OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "temperature": 0.7
                }
                
                response = await client.post(f"{OLLAMA_HOST}/api/generate", json=payload)
                poem_content = response.json().get("response", "").strip()
                
                if poem_content:
                    # Save and open in Notepad
                    result = simple_notepad_save(poem_content, request.client_working_directory)
                    return {
                        "message": {
                            "role": "assistant", 
                            "content": f"நான் ஒரு தமிழ் கவிதையை உருவாக்கி tamil_poem1.txt என சேமித்தேன்!\n\n{json.dumps(result, indent=2, ensure_ascii=False)}"
                        }
                    }
        
        # Default response
        return {
            "message": {
                "role": "assistant",
                "content": "I can write Tamil poems and save them in Notepad. Just ask me to write a poem about any topic!"
            }
        }
        
    except Exception as e:
        return {
            "message": {
                "role": "assistant",
                "content": f"Error: {str(e)}"
            }
        }

@app.post("/tools/save_poem")
async def save_poem_directly(poem_content: str, directory: str = None):
    """Direct endpoint to save poem"""
    result = simple_notepad_save(poem_content, directory)
    return result

@app.get("/health")
async def health():
    return {"status": "ok", "server_directory": os.getcwd()}

if __name__ == "__main__":
    import uvicorn
    print(f"Server running in: {os.getcwd()}")
    print("Ready to create Tamil poems!")
    uvicorn.run(app, host="0.0.0.0", port=3000)