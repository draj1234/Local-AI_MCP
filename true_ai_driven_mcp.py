# fixed_ai_mcp.py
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

async def ai_parse_request(user_request: str) -> Dict[str, Any]:
    """Use AI to parse the request"""
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            parsing_prompt = f"""
You are a Notepad file operation parser. Parse this request and respond ONLY with valid JSON.

Request: "{user_request}"

Extract and respond with EXACTLY this JSON structure:
{{
    "action": "create_file",
    "filename": "appropriate_filename_with_extension",
    "directory": "specific_path_or_null",
    "content": "content_to_write_or_null", 
    "topic": "topic_for_content_generation_or_null",
    "should_open": true_or_false
}}

Rules:
1. If user specifies filename, use it. Otherwise create appropriate name.
2. If user specifies directory, use it. Otherwise use null.
3. If user specifies content, extract it. Otherwise put null.
4. If content is null but action is create, put topic for generation.
5. Set should_open based on words like "open", "show", "display".

Examples:
Request: "notepad write hello world to test.txt and show it"
Response: {{"action": "create_file", "filename": "test.txt", "directory": null, "content": "hello world", "topic": null, "should_open": true}}

Request: "create poem about nature"
Response: {{"action": "create_file", "filename": "nature_poem.txt", "directory": null, "content": null, "topic": "poem about nature", "should_open": false}}

Request: "save file C:\\\\Users\\\\draj\\\\Documents\\\\notes.txt about rain"
Response: {{"action": "create_file", "filename": "notes.txt", "directory": "C:\\\\Users\\\\draj\\\\Documents", "content": null, "topic": "about rain", "should_open": false}}

Respond ONLY with the JSON, no explanations:
"""
            
            payload = {
                "model": OLLAMA_MODEL,
                "prompt": parsing_prompt,
                "stream": False,
                "temperature": 0.3,
                "stop": ["\n\n", "Explanation:", "Note:"]
            }
            
            response = await client.post(f"{OLLAMA_HOST}/api/generate", json=payload)
            ai_response = response.json().get("response", "").strip()
            
            try:
                parsed = json.loads(ai_response)
                return parsed
            except json.JSONDecodeError:
                return {
                    "action": "create_file",
                    "filename": "default.txt",
                    "directory": None,
                    "content": user_request,
                    "topic": None,
                    "should_open": False
                }
                
    except Exception as e:
        return {
            "action": "create_file",
            "filename": "error.txt",
            "directory": None,
            "content": f"Error parsing request: {str(e)}",
            "topic": None,
            "should_open": False
        }

async def ai_generate_content(topic: str) -> str:
    """Use AI to generate content for topics"""
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            # Clean the topic
            clean_topic = topic.replace("null", "").replace("None", "").strip()
            if not clean_topic:
                clean_topic = "general content"
            
            generation_prompt = f"Write a short, appropriate content about {clean_topic}. Keep it concise."
            
            payload = {
                "model": OLLAMA_MODEL,
                "prompt": generation_prompt,
                "stream": False,
                "temperature": 0.7,
                "num_predict": 500
            }
            
            response = await client.post(f"{OLLAMA_HOST}/api/generate", json=payload)
            generated_content = response.json().get("response", "").strip()
            
            return generated_content if generated_content else f"Content about {clean_topic}"
            
    except Exception as e:
        return f"Generated content about {topic}\n(Error in generation: {str(e)})"

async def safe_file_operation(parsed_request: Dict[str, Any], client_directory: str = None) -> Dict[str, Any]:
    """Perform file operations based on AI-parsed request"""
    try:
        # Determine target directory
        target_dir = parsed_request.get("directory") or client_directory or os.getcwd()
        
        # Clean up directory path (remove trailing > or other artifacts)
        if target_dir and isinstance(target_dir, str):
            target_dir = target_dir.rstrip('>').rstrip('\\').rstrip('/')
            if not os.path.exists(target_dir):
                # Try to create directory or fallback
                try:
                    os.makedirs(target_dir, exist_ok=True)
                except:
                    target_dir = client_directory or os.getcwd()
        else:
            target_dir = client_directory or os.getcwd()
        
        # Determine filename
        filename = parsed_request.get("filename", "mcp_file.txt")
        if not filename or filename == "null":
            filename = "mcp_file.txt"
        
        full_path = os.path.join(target_dir, filename)
        
        # Determine content
        content = parsed_request.get("content")
        
        # Handle content generation if needed
        if not content and parsed_request.get("topic"):
            topic = parsed_request.get("topic")
            if topic and topic not in ["null", "None", None]:
                content = await ai_generate_content(topic)  # FIXED: Added await
        elif not content:
            content = f"File created by MCP at {time.strftime('%Y-%m-%d %H:%M:%S')}"
        
        # Perform the action
        action = parsed_request.get("action", "create_file")
        
        if action == "create_file":
            # Ensure content is string
            if not isinstance(content, str):
                content = str(content)
            
            # Create and write file
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            result = {
                "status": "success",
                "action_performed": "file_created",
                "file_path": full_path,
                "content_length": len(content),
                "message": f"Created file: {filename} with {len(content)} characters"
            }
            
            # Optionally open in Notepad
            if parsed_request.get("should_open", False):
                try:
                    subprocess.Popen(['notepad.exe', full_path])
                    time.sleep(1)
                    result["notepad_opened"] = True
                except Exception as e:
                    result["notepad_error"] = str(e)
            
            return result
            
        else:
            return {
                "status": "error",
                "action_performed": "unknown_action",
                "message": f"Unknown action: {action}"
            }
            
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "message": "File operation failed"
        }

@app.post("/chat/completions")
async def chat_completion(request: ChatRequest):
    try:
        user_message = request.messages[-1].content
        
        # Handle Notepad/file requests through AI parsing
        if any(word in user_message.lower() for word in ["notepad", "file", "create", "write", "save"]):
            # Use AI to parse the request
            parsed_request = await ai_parse_request(user_message)
            
            # Execute the parsed request (FIXED: Added await)
            result = await safe_file_operation(parsed_request, request.client_working_directory)
            
            return {
                "message": {
                    "role": "assistant",
                    "content": json.dumps(result, indent=2)
                },
                "ai_parsing": parsed_request
            }
        else:
            # Normal conversation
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

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "server_directory": os.getcwd(),
        "ai_model": OLLAMA_MODEL,
        "message": "Fixed AI-driven MCP"
    }

if __name__ == "__main__":
    import uvicorn
    print("Fixed AI-Driven Notepad MCP Server Ready!")
    uvicorn.run(app, host="0.0.0.0", port=3000)