# intelligent_client.py
import httpx
import json
import os
import sys

def main():
    current_dir = os.path.abspath(os.getcwd())
    prompt = sys.argv[1] if len(sys.argv) > 1 else "notepad write hello world to test.txt"
    
    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "client_working_directory": current_dir
    }
    
    try:
        print(f"Processing request: {prompt}")
        print(f"Working directory: {current_dir}")
        print("-" * 60)
        
        response = httpx.post("http://localhost:3000/chat/completions", json=payload, timeout=300.0)
        result = response.json()
        
        print("RESULT:")
        print("=" * 60)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        print("=" * 60)
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()