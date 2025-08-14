# error_handling_mcp.py
from fastapi import FastAPI
from pydantic import BaseModel
import httpx
import subprocess
import json
import time
import os
from typing import List, Dict, Any

app = FastAPI()

OLLAMA_HOST = "http://192.168.1.13:11434"  # What if this is wrong?
OLLAMA_MODEL = "qwen3-coder:30b"          # What if this model doesn't exist?

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    client_working_directory: str = None

async def ai_parse_request(user_request: str) -> Dict[str, Any]:
    """AI parsing with error handling"""
    print(f"\n🔍 AI ATTEMPTING TO PARSE: '{user_request}'")
    
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            parsing_prompt = f"""
You are a Notepad file operation parser. Parse this request and respond ONLY with valid JSON.

Request: "{user_request}"

Respond with EXACTLY this JSON:
{{
    "action": "create_file",
    "filename": "filename.txt",
    "directory": "path_or_null",
    "content": "content_or_null", 
    "topic": "topic_or_null",
    "should_open": true_or_false
}}
"""
            
            print(f"📡 SENDING TO OLLAMA AT {OLLAMA_HOST}...")
            
            payload = {
                "model": OLLAMA_MODEL,
                "prompt": parsing_prompt,
                "stream": False,
                "temperature": 0.3
            }
            
            response = await client.post(f"{OLLAMA_HOST}/api/generate", json=payload)
            
            # Check if request was successful
            if response.status_code == 200:
                ai_response = response.json().get("response", "").strip()
                print(f"✅ OLLAMA RESPONDED: {ai_response[:100]}...")
                
                try:
                    parsed = json.loads(ai_response)
                    print(f"✅ SUCCESSFULLY PARSED: {parsed}")
                    return parsed
                except json.JSONDecodeError:
                    print(f"❌ INVALID JSON FROM OLLAMA: '{ai_response}'")
                    return get_fallback_parsing(user_request)
            else:
                print(f"❌ OLLAMA ERROR - STATUS {response.status_code}")
                print(f"   Response: {response.text}")
                return get_fallback_parsing(user_request)
                
    except httpx.ConnectError as e:
        print(f"❌ CANNOT CONNECT TO OLLAMA AT {OLLAMA_HOST}")
        print(f"   Error: {e}")
        return get_fallback_parsing(user_request, connection_error=True)
        
    except httpx.TimeoutException as e:
        print(f"❌ OLLAMA TIMED OUT")
        print(f"   Error: {e}")
        return get_fallback_parsing(user_request, timeout_error=True)
        
    except Exception as e:
        print(f"❌ UNEXPECTED ERROR IN AI PARSING: {e}")
        return get_fallback_parsing(user_request, other_error=str(e))

def get_fallback_parsing(user_request: str, **error_info) -> Dict[str, Any]:
    """Fallback parsing when AI fails"""
    print("🔄 USING FALLBACK PARSING DUE TO AI FAILURE")
    
    # Simple keyword-based parsing as last resort
    user_lower = user_request.lower()
    
    # Extract filename
    filename = "mcp_file.txt"
    import re
    filename_match = re.search(r'(\w+\.(?:txt|md|py|js))', user_request)
    if filename_match:
        filename = filename_match.group(1)
    
    # Determine action based on keywords
    if any(word in user_lower for word in ["open", "read"]):
        action = "open_file"
    else:
        action = "create_file"
    
    # Extract topic/content hints
    topic = "general"
    if "poem" in user_lower:
        topic = "poem"
    elif "story" in user_lower:
        topic = "story"
    elif "list" in user_lower:
        topic = "list"
    
    fallback_result = {
        "action": action,
        "filename": filename,
        "directory": None,
        "content": None,
        "topic": topic,
        "should_open": "open" in user_lower,
        "fallback_used": True
    }
    
    if error_info:
        fallback_result["error_info"] = error_info
    
    print(f"⚠️  FALLBACK RESULT: {fallback_result}")
    return fallback_result

async def ai_generate_content(topic: str) -> str:
    """Content generation with error handling"""
    print(f"\n✍️  ATTEMPTING TO GENERATE CONTENT ABOUT: '{topic}'")
    
    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            generation_prompt = f"Write a short, appropriate content about {topic}. Keep it concise."
            
            print(f"📡 SENDING TO OLLAMA FOR CONTENT GENERATION...")
            
            payload = {
                "model": OLLAMA_MODEL,
                "prompt": generation_prompt,
                "stream": False,
                "temperature": 0.7
            }
            
            response = await client.post(f"{OLLAMA_HOST}/api/generate", json=payload)
            
            if response.status_code == 200:
                ai_response = response.json().get("response", "").strip()
                if ai_response:
                    print(f"✅ CONTENT GENERATED ({len(ai_response)} chars)")
                    return ai_response
                else:
                    print(f"❌ OLLAMA RETURNED EMPTY RESPONSE")
                    return get_fallback_content(topic)
            else:
                print(f"❌ OLLAMA CONTENT GENERATION FAILED - STATUS {response.status_code}")
                return get_fallback_content(topic)
                
    except Exception as e:
        print(f"❌ ERROR IN CONTENT GENERATION: {e}")
        return get_fallback_content(topic)

def get_fallback_content(topic: str) -> str:
    """Fallback content when AI fails"""
    print("🔄 USING FALLBACK CONTENT GENERATION")
    
    fallback_templates = {
        "poem": "This is a generated poem about {topic}.\n\nThe beauty unfolds,\nIn every word that's been told.\n",
        "story": "Once upon a time, there was a story about {topic}...\n\nThis is the beginning of an exciting tale.",
        "list": "List related to {topic}:\n\n1. First item\n2. Second item\n3. Third item\n\nEnd of list.",
        "general": "Content about {topic}\n\nThis file was automatically generated.\nRequest topic: {topic}"
    }
    
    template = fallback_templates.get(topic.lower(), fallback_templates["general"])
    content = template.format(topic=topic)
    print(f"⚠️  FALLBACK CONTENT ({len(content)} chars): {content[:50]}...")
    return content

async def safe_file_operation(parsed_request: Dict[str, Any], client_directory: str = None) -> Dict[str, Any]:
    """File operations with comprehensive error handling"""
    print(f"\n💾 ATTEMPTING FILE OPERATION")
    print(f"📋 Request: {parsed_request}")
    
    try:
        # Validate and set up paths
        target_dir = parsed_request.get("directory") or client_directory or os.getcwd()
        print(f"📂 Target directory: {target_dir}")
        
        # Validate directory exists
        if not os.path.exists(target_dir):
            print(f"❌ DIRECTORY DOESN'T EXIST, TRYING TO CREATE...")
            try:
                os.makedirs(target_dir, exist_ok=True)
                print(f"✅ DIRECTORY CREATED")
            except Exception as e:
                print(f"❌ CANNOT CREATE DIRECTORY: {e}")
                target_dir = os.getcwd()
                print(f"🔄 FALLING BACK TO: {target_dir}")
        
        filename = parsed_request.get("filename", "mcp_file.txt")
        full_path = os.path.join(target_dir, filename)
        print(f"📍 Full path: {full_path}")
        
        # Handle content
        content = parsed_request.get("content")
        if not content and parsed_request.get("topic"):
            print(f"🤖 NEED TO GENERATE CONTENT FOR: {parsed_request.get('topic')}")
            content = await ai_generate_content(parsed_request["topic"])
        elif not content:
            content = f"File created at {time.strftime('%Y-%m-%d %H:%M:%S')}"
            print(f"📝 USING DEFAULT CONTENT")
        
        # Ensure content is string
        if not isinstance(content, str):
            content = str(content)
        print(f"🔤 CONTENT LENGTH: {len(content)} characters")
        
        # Write file
        print(f"💾 WRITING FILE...")
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"✅ FILE SUCCESSFULLY WRITTEN")
        
        result = {
            "status": "success",
            "action_performed": "file_created",
            "file_path": full_path,
            "content_length": len(content),
            "message": f"Created file: {filename} with {len(content)} characters"
        }
        
        # Handle Notepad opening
        if parsed_request.get("should_open", False):
            print(f"🖥️  ATTEMPTING TO OPEN NOTEPAD...")
            try:
                subprocess.Popen(['notepad.exe', full_path])
                time.sleep(1)
                result["notepad_opened"] = True
                print(f"✅ NOTEPAD OPENED")
            except Exception as e:
                result["notepad_error"] = str(e)
                print(f"❌ ERROR OPENING NOTEPAD: {e}")
        
        # Report if fallback was used
        if parsed_request.get("fallback_used"):
            result["fallback_used"] = True
            result["warning"] = "AI services unavailable, used fallback methods"
            print(f"⚠️  WARNING: FALLBACK METHODS USED")
        
        print(f"🎉 FILE OPERATION COMPLETED")
        return result
            
    except PermissionError as e:
        error_msg = f"Permission denied: {str(e)}"
        print(f"❌ PERMISSION ERROR: {error_msg}")
        return {
            "status": "error",
            "error": "permission_denied",
            "message": error_msg,
            "file_path": full_path if 'full_path' in locals() else "unknown"
        }
        
    except FileNotFoundError as e:
        error_msg = f"File not found: {str(e)}"
        print(f"❌ FILE NOT FOUND: {error_msg}")
        return {
            "status": "error", 
            "error": "file_not_found",
            "message": error_msg
        }
        
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        print(f"❌ UNEXPECTED ERROR: {error_msg}")
        return {
            "status": "error",
            "error": "unexpected",
            "message": error_msg
        }

@app.post("/chat/completions")
async def chat_completion(request: ChatRequest):
    print("\n" + "🔥" * 60)
    print("🚀 NEW MCP REQUEST RECEIVED")
    print("🔥" * 60)
    
    user_message = request.messages[-1].content
    print(f"👤 USER: {user_message}")
    
    try:
        if any(word in user_message.lower() for word in ["notepad", "file", "create", "write", "save"]):
            print("📝 DETECTED FILE OPERATION REQUEST")
            
            # Parse request (with error handling)
            parsed_request = await ai_parse_request(user_message)
            
            # Execute file operation (with error handling)
            result = await safe_file_operation(parsed_request, request.client_working_directory)
            
            print(f"🏁 FINAL RESULT: {result.get('status', 'unknown')}")
            print("🔥" * 60)
            
            return {
                "message": {
                    "role": "assistant",
                    "content": json.dumps(result, indent=2)
                },
                "ai_parsing": parsed_request,
                "debug_info": {
                    "ollama_host": OLLAMA_HOST,
                    "ollama_model": OLLAMA_MODEL
                }
            }
        else:
            print("💬 GENERAL CONVERSATION REQUEST")
            # Normal conversation with error handling
            try:
                async with httpx.AsyncClient(timeout=300.0) as client:
                    conversation = ""
                    for msg in [{"role": msg.role, "content": msg.content} for msg in request.messages]:
                        conversation += f"{msg['role']}: {msg['content']}\n"
                    
                    print(f"📡 SENDING TO OLLAMA: {conversation[:100]}...")
                    
                    payload = {
                        "model": OLLAMA_MODEL,
                        "prompt": conversation,
                        "stream": False
                    }
                    
                    response = await client.post(f"{OLLAMA_HOST}/api/generate", json=payload)
                    
                    if response.status_code == 200:
                        ai_response = response.json().get("response", "").strip()
                        print(f"✅ OLLAMA RESPONDED: {ai_response[:100]}...")
                        print("🔥" * 60)
                        return {
                            "message": {
                                "role": "assistant",
                                "content": ai_response
                            }
                        }
                    else:
                        print(f"❌ OLLAMA ERROR: {response.status_code}")
                        print("🔥" * 60)
                        return {
                            "message": {
                                "role": "assistant",
                                "content": f"Sorry, I couldn't process that request. Ollama returned error {response.status_code}"
                            }
                        }
                        
            except Exception as e:
                print(f"❌ CONVERSATION ERROR: {e}")
                print("🔥" * 60)
                return {
                    "message": {
                        "role": "assistant", 
                        "content": f"Sorry, I'm having trouble connecting to my AI service: {str(e)}"
                    }
                }
        
    except Exception as e:
        error_response = {
            "message": {
                "role": "assistant",
                "content": f"I encountered an error while processing your request: {str(e)}"
            }
        }
        print(f"❌ FATAL ERROR: {e}")
        print("🔥" * 60)
        return error_response

@app.get("/health")
async def health():
    print("🏥 HEALTH CHECK REQUESTED")
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{OLLAMA_HOST}/api/tags")
            if response.status_code == 200:
                print("✅ OLLAMA IS RESPONDING")
                return {
                    "status": "healthy",
                    "ollama_reachable": True,
                    "host": OLLAMA_HOST,
                    "message": "All systems operational"
                }
            else:
                print(f"❌ OLLAMA UNHEALTHY - STATUS {response.status_code}")
                return {
                    "status": "unhealthy",
                    "ollama_reachable": False,
                    "host": OLLAMA_HOST,
                    "error": f"Status code: {response.status_code}"
                }
    except Exception as e:
        print(f"❌ CANNOT REACH OLLAMA: {e}")
        return {
            "status": "unhealthy",
            "ollama_reachable": False,
            "host": OLLAMA_HOST,
            "error": str(e)
        }

if __name__ == "__main__":
    import uvicorn
    print("📢 ERROR-HANDLING MCP SERVER STARTING")
    print("Shows exactly what happens when things go wrong!")
    print(f"OLLAMA HOST: {OLLAMA_HOST}")
    print(f"OLLAMA MODEL: {OLLAMA_MODEL}")
    uvicorn.run(app, host="0.0.0.0", port=3000)