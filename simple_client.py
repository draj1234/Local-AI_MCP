# simple_client.py
import httpx
import json
import os
import sys

def main():
    prompt = sys.argv[1] if len(sys.argv) > 1 else "Write a Tamil poem about sky and rain in Notepad"
    current_dir = os.getcwd()
    
    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "client_working_directory": current_dir
    }
    
    try:
        response = httpx.post("http://localhost:3000/chat/completions", json=payload, timeout=300.0)
        print(json.dumps(response.json(), indent=2, ensure_ascii=False))
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()