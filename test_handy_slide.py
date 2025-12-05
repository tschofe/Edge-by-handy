
import json
import requests
import time
from typing import Dict, Any

def load_config():
    try:
        with open('config.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        print("Error: config.json not found")
        return None

def test_slide_endpoint(connection_key: str, min_pos: int, max_pos: int):
    base_url = "https://www.handyfeeling.com/api/handy/v2"
    headers = {
        'X-Connection-Key': connection_key,
        'Content-Type': 'application/json'
    }
    
    print(f"\nTesting Slide Range: {min_pos}% - {max_pos}%")
    
    # Test 1: PUT /slide (V2 standard)
    # The V2 documentation says there is a GET /slide but doesn't explicitly document PUT /slide Min/Max
    # But usually it's symmetrical. Let's try sending min/max object.
    print("Test 1: PUT /slide with min/max object...")
    try:
        data = {"min": min_pos, "max": max_pos}
        resp = requests.put(f"{base_url}/slide", json=data, headers=headers, timeout=5)
        print(f"Status: {resp.status_code}, Response: {resp.text}")
    except Exception as e:
        print(f"Error: {e}")

    # Test 2: PUT /slide/min and /slide/max (Legacy/Alternative)
    print("\nTest 2: PUT /slide/min and /slide/max...")
    try:
        # Min
        resp_min = requests.put(f"{base_url}/slide/min", json={"min": min_pos}, headers=headers, timeout=5)
        print(f"Min Status: {resp_min.status_code}, Response: {resp_min.text}")
        
        # Max
        resp_max = requests.put(f"{base_url}/slide/max", json={"max": max_pos}, headers=headers, timeout=5)
        print(f"Max Status: {resp_max.status_code}, Response: {resp_max.text}")
    except Exception as e:
        print(f"Error: {e}")
        
    # Test 3: PUT /hamp/velocity (Just to check connection)
    print("\nTest 3: Checking Connection (PUT /hamp/velocity)...")
    try:
        resp = requests.put(f"{base_url}/hamp/velocity", json={"velocity": 10}, headers=headers, timeout=5)
        print(f"Status: {resp.status_code}, Response: {resp.text}")
    except Exception as e:
        print(f"Error: {e}")

def main():
    config = load_config()
    if not config:
        return
        
    handy_config = config.get('handy', {})
    connection_key = handy_config.get('connection_key')
    
    if not connection_key:
        print("Error: No connection key found in config.json")
        # Try to find it in the HandyClient code if hardcoded (fallback)
        # But user should have it in config.
        return

    print(f"Found Connection Key: {connection_key[:5]}...")
    
    test_slide_endpoint(connection_key, 20, 80)

if __name__ == "__main__":
    main()
