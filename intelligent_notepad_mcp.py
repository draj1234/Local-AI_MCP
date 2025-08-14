# intelligent_notepad_mcp.py
from fastapi import FastAPI
from pydantic import BaseModel
import httpx
import subprocess
import json
import time
import os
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
    client_working_directory: str = None

def intelligent_file_handler(user_request: str, client_directory: str = None) -> Dict[str, Any]:
    """Intelligently interprets Notepad requests and creates appropriate files"""
    try:
        # Use client's directory as default
        default_dir = client_directory or os.getcwd()
        if not os.path.exists(default_dir):
            default_dir = os.getcwd()
        
        # Parse the request to extract intent
        parsed_info = parse_notepad_request_intelligently(user_request, default_dir)
        
        # Extract information
        content = parsed_info["content"]
        filename = parsed_info["filename"]
        target_directory = parsed_info["directory"]
        action_type = parsed_info["action_type"]
        
        # Validate directory
        if not os.path.exists(target_directory):
            target_directory = default_dir
        
        # Full file path
        full_path = os.path.join(target_directory, filename)
        
        # Handle different action types
        if action_type == "create_and_write":
            # Generate content if not specified
            if not content or len(content.strip()) < 5:
                content = generate_content_for_topic(parsed_info["topic"] or "general")
            
            # Write to file
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            result = {
                "status": "success",
                "action": "file_created",
                "file_path": full_path,
                "content_length": len(content),
                "message": f"Created file '{filename}' with {len(content)} characters"
            }
            
        elif action_type == "open_existing":
            # Check if file exists
            if os.path.exists(full_path):
                result = {
                    "status": "success", 
                    "action": "file_found",
                    "file_path": full_path,
                    "message": f"Found existing file: {filename}"
                }
            else:
                result = {
                    "status": "error",
                    "action": "file_not_found", 
                    "file_path": full_path,
                    "message": f"File not found: {filename}"
                }
        
        # Optionally open in Notepad for viewing (briefly)
        if "open" in user_request.lower() or "show" in user_request.lower():
            if os.path.exists(full_path):
                subprocess.Popen(['notepad.exe', full_path])
                time.sleep(1)  # Brief moment to see it
                result["notepad_opened"] = True
        
        return result
        
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "original_request": user_request
        }

def parse_notepad_request_intelligently(user_request: str, default_directory: str) -> Dict[str, Any]:
    """Intelligently parse Notepad requests to extract file info and content"""
    
    # Initialize defaults
    content = ""
    filename = "mcp_notepad_file.txt"
    directory = default_directory
    action_type = "create_and_write"
    topic = "general"
    
    user_request_lower = user_request.lower()
    
    # Extract filename if specified
    filename_patterns = [
        r'save as ([\w\-\.]+\.txt)',
        r'filename ([\w\-\.]+\.txt)',
        r'file ([\w\-\.]+\.txt)',
        r'create ([\w\-\.]+\.txt)',
        r'write to ([\w\-\.]+\.txt)'
    ]
    
    for pattern in filename_patterns:
        match = re.search(pattern, user_request_lower)
        if match:
            filename = match.group(1)
            break
    
    # Extract directory if specified
    # Look for path patterns like "C:\path\to\file" or "save in C:\path"
    path_patterns = [
        r'(?:save in|in directory|path) ([a-zA-Z]:\\[^"]+)',
        r'([a-zA-Z]:\\(?:[^\\\s]+\\)*[^\\\s]*\.txt)'
    ]
    
    for pattern in path_patterns:
        match = re.search(pattern, user_request)
        if match:
            potential_path = match.group(1)
            if os.path.isabs(potential_path):
                if os.path.isdir(potential_path) or os.path.isdir(os.path.dirname(potential_path)):
                    if os.path.isdir(potential_path):
                        directory = potential_path
                    else:
                        directory = os.path.dirname(potential_path)
                        filename = os.path.basename(potential_path) or filename
            break
    
    # Extract content to write
    content_indicators = ["write", "type", "put", "add content"]
    for indicator in content_indicators:
        if indicator in user_request_lower:
            parts = user_request_lower.split(indicator)
            if len(parts) > 1:
                content_part = parts[1]
                # Remove common trailing phrases
                content_part = re.split(r'\s+(?:and|then|to|in)\s+', content_part)[0]
                content_part = content_part.replace("to notepad", "").replace("in notepad", "").strip()
                if content_part and len(content_part) > 3:
                    content = content_part
                    break
    
    # Extract topic for content generation
    topic_indicators = ["about", "on", "regarding"]
    for indicator in topic_indicators:
        if indicator in user_request_lower:
            parts = user_request_lower.split(indicator)
            if len(parts) > 1:
                topic_part = parts[1].split()[0:3]  # First 3 words
                topic = " ".join(topic_part).replace("notepad", "").replace("file", "").strip()
                break
    
    # Determine action type
    if "open" in user_request_lower or "read" in user_request_lower:
        action_type = "open_existing"
    elif "create" in user_request_lower or "write" in user_request_lower:
        action_type = "create_and_write"
    
    return {
        "content": content,
        "filename": filename,
        "directory": directory,
        "action_type": action_type,
        "topic": topic
    }

def generate_content_for_topic(topic: str) -> str:
    """Generate appropriate content based on topic"""
    topic_lower = topic.lower()
    
    if "poem" in topic_lower or "poetry" in topic_lower:
        return "This is a generated poem about " + topic + ".\n\nThe beauty of nature unfolds,\nIn every word that's been told.\n"
    elif "story" in topic_lower:
        return f"Once upon a time, there was a story about {topic}...\n\nThis is the beginning of an exciting tale."
    elif "note" in topic_lower or "memo" in topic_lower:
        return f"Memo about {topic}\n\nImportant points:\n1. This is an automated note\n2. Generated by MCP system\n3. Topic: {topic}"
    elif "list" in topic_lower:
        return f"List related to {topic}:\n\n1. First item\n2. Second item\n3. Third item\n\nEnd of list."
    else:
        return f"Content about {topic}\n\nThis file was automatically generated by the MCP system.\nRequest: {topic}"

async def call_ollama_for_content_generation(topic: str) -> str:
    """Use Ollama to generate content for specific topics"""
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            prompt = f"Write a short, appropriate content about {topic}. Keep it concise and relevant."
            
            payload = {
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "temperature": 0.7
            }
            
            response = await client.post(f"{OLLAMA_HOST}/api/generate", json=payload)
            generated_content = response.json().get("response", "").strip()
            
            return generated_content if generated_content else generate_content_for_topic(topic)
            
    except Exception as e:
        return generate_content_for_topic(topic)

@app.post("/chat/completions")
async def chat_completion(request: ChatRequest):
    try:
        user_message = request.messages[-1].content
        
        # Handle Notepad requests
        if "notepad" in user_message.lower() or "file" in user_message.lower():
            result = intelligent_file_handler(user_message, request.client_working_directory)
            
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

@app.post("/tools/file_operation")
async def direct_file_operation(request_data: Dict[str, Any], directory: str = None):
    """Direct endpoint for file operations"""
    user_request = request_data.get("request", "create file")
    result = intelligent_file_handler(user_request, directory)
    return result

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "server_directory": os.getcwd(),
        "safe_mode": True,
        "message": "Intelligent file-based Notepad MCP"
    }

if __name__ == "__main__":
    import uvicorn
    print("Intelligent Notepad MCP Server Ready!")
    print("Try requests like:")
    print('python client.py "notepad write hello world to test.txt"')
    print('python client.py "create file C:\\Users\\draj\\Documents\\my_notes.txt about rain"')
    print('python client.py "notepad save poem about nature as nature_poem.txt"')
    uvicorn.run(app, host="0.0.0.0", port=3000)