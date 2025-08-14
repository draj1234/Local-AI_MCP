# improved_client.py
import httpx
import json
import os
import sys

def main():
    # Get the ABSOLUTE path of the current working directory
    current_dir = os.path.abspath(os.getcwd())
    print(f"Client running from absolute directory: {current_dir}")
    
    # Default prompt or user provided
    prompt = sys.argv[1] if len(sys.argv) > 1 else "Write a Tamil poem about sky and rain and save it in Notepad"
    
    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "client_working_directory": current_dir  # Send absolute path
    }
    
    try:
        print("Sending request to MCP server...")
        response = httpx.post("http://localhost:3000/chat/completions", json=payload, timeout=300.0)
        result = response.json()
        print("\nResponse from server:")
        print("=" * 60)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        print("=" * 60)
        
        # Also test directory handling
        print("\nTesting directory handling...")
        dir_test = httpx.post("http://localhost:3000/tools/test_directory", json={"client_directory": current_dir})
        print("Directory test result:")
        print(json.dumps(dir_test.json(), indent=2))
        
    except Exception as e:
        print(f"Error connecting to server: {e}")

if __name__ == "__main__":
    main()