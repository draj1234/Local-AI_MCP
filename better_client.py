# better_client.py
import httpx
import json
import os
import sys

def main():
    # Get the directory where this script is run from
    current_dir = os.getcwd()
    print(f"Client running from directory: {current_dir}")
    
    # Default prompt or user provided
    prompt = sys.argv[1] if len(sys.argv) > 1 else "Write a Tamil poem about sky and clouds and save it in Notepad"
    
    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "client_working_directory": current_dir  # Send the current directory
    }
    
    try:
        print("Sending request to MCP server...")
        response = httpx.post("http://localhost:3000/chat/completions", json=payload, timeout=300.0)
        result = response.json()
        print("\nResponse from server:")
        print("=" * 50)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        print("=" * 50)
        
    except Exception as e:
        print(f"Error connecting to server: {e}")

if __name__ == "__main__":
    main()