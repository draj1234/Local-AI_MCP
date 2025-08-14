# tamil_poem_fixed.py
from fastapi import FastAPI
from pydantic import BaseModel
import httpx
import subprocess
import json
import time
import os
import pyperclip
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

def tamil_notepad_with_clipboard(poem_content: str, directory: str = None) -> Dict[str, Any]:
    """Handles Tamil text properly using clipboard"""
    try:
        # Use provided directory or current directory
        target_dir = directory or os.getcwd()
        print(f"Target directory: {target_dir}")
        
        # Change to target directory
        original_dir = os.getcwd()
        os.chdir(target_dir)
        
        # Open fresh Notepad
        subprocess.Popen('notepad.exe')
        time.sleep(2)  # Wait for Notepad to open
        
        # Copy Tamil content to clipboard (more reliable for Unicode)
        pyperclip.copy(poem_content)
        time.sleep(0.5)
        
        # Paste the content
        import pyautogui
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(1)
        
        # Save the file
        pyautogui.hotkey('ctrl', 's')
        time.sleep(1.5)
        
        # Type the filename
        filename = "tamil_poem1.txt"
        for char in filename:
            pyautogui.write(char)
            time.sleep(0.05)
        
        time.sleep(0.5)
        pyautogui.press('enter')
        time.sleep(1)
        
        # Handle file overwrite if needed
        pyautogui.press('left')  # Select 'Yes' to replace
        time.sleep(0.2)
        pyautogui.press('enter')
        time.sleep(0.5)
        
        # Return to original directory
        os.chdir(original_dir)
        
        full_path = os.path.join(target_dir, filename)
        return {
            "status": "success",
            "message": f"Copied and saved Tamil poem to {full_path}",
            "file_path": full_path,
            "directory_used": target_dir,
            "filename": filename,
            "method": "clipboard_paste"  # Indicate we used clipboard for Tamil text
        }
        
    except ImportError:
        # Fallback: Save to file directly if pyautogui not available
        try:
            filename = "tamil_poem1.txt"
            full_path = os.path.join(target_dir, filename)
            
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(poem_content)
            
            subprocess.Popen(['notepad.exe', full_path])
            
            return {
                "status": "success",
                "message": f"Saved Tamil poem to {full_path} and opened in Notepad",
                "file_path": full_path,
                "directory_used": target_dir,
                "filename": filename,
                "method": "file_save_and_open"
            }
        except Exception as e:
            return {"status": "error", "error": f"Fallback method failed: {str(e)}"}
            
    except Exception as e:
        return {"status": "error", "error": str(e)}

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
                
                prompt = f"""Write a beautiful, original Tamil poem about {topic}.
                Make it 4-6 lines with proper Tamil poetry structure.
                Return ONLY the poem content, no explanations or extra text.
                
                Example format:
                வானம் மேகங்களால்
                
                சூரியன் மறைந்து
                நீர் பெய்யும் அழகு"""
                
                payload = {
                    "model": OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "temperature": 0.7
                }
                
                response = await client.post(f"{OLLAMA_HOST}/api/generate", json=payload)
                poem_content = response.json().get("response", "").strip()
                
                if poem_content and len(poem_content) > 20:
                    # Handle Tamil text properly
                    result = tamil_notepad_with_clipboard(poem_content, request.client_working_directory)
                    
                    return {
                        "message": {
                            "role": "assistant",
                            "content": f"நான் உண்மையில் Notepad இல் ஒரு தமிழ் கவிதையை சேமித்தேன்!\n\n{json.dumps(result, indent=2, ensure_ascii=False)}"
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
                "content": "I can write Tamil poems and save them in Notepad! Just ask me to write a poem about any topic and save it in Notepad."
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
        "message": "Ready for Tamil poem creation!"
    }

if __name__ == "__main__":
    import uvicorn
    print(f"MCP Server starting in directory: {os.getcwd()}")
    print("Ready for Tamil poem creation with proper Unicode handling!")
    uvicorn.run(app, host="0.0.0.0", port=3000)