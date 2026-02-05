# test_unbound.py
import requests
import json

UNBOUND_API_KEY = "c87829d8a0dd941e60fa2a2e265728f039534d4061b36f6a572159678eab3bca8829550ada87bc4f496d150dc4d0420a"
UNBOUND_API_URL = "https://api.getunbound.ai/v1/chat/completions"

# Test 1: Bearer token
print("=" * 60)
print("TEST 1: Using Bearer token")
print("=" * 60)

headers1 = {
    "Authorization": f"Bearer {UNBOUND_API_KEY}",
    "Content-Type": "application/json"
}

payload = {
    "model": "kimi-k2p5",
    "messages": [
        {"role": "user", "content": "Say hello"}
    ],
    "temperature": 0.7,
    "max_tokens": 100
}

try:
    response = requests.post(UNBOUND_API_URL, json=payload, headers=headers1, timeout=30)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Error: {type(e).__name__}: {str(e)}")

print("\n")

# Test 2: X-API-Key header
print("=" * 60)
print("TEST 2: Using X-API-Key header")
print("=" * 60)

headers2 = {
    "X-API-Key": UNBOUND_API_KEY,
    "Content-Type": "application/json"
}

try:
    response = requests.post(UNBOUND_API_URL, json=payload, headers=headers2, timeout=30)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Error: {type(e).__name__}: {str(e)}")

print("\n")

# Test 3: api-key in header (lowercase)
print("=" * 60)
print("TEST 3: Using api-key header")
print("=" * 60)

headers3 = {
    "api-key": UNBOUND_API_KEY,
    "Content-Type": "application/json"
}

try:
    response = requests.post(UNBOUND_API_URL, json=payload, headers=headers3, timeout=30)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Error: {type(e).__name__}: {str(e)}")

print("\n")

# Test 4: Just the key without Bearer
print("=" * 60)
print("TEST 4: Using Authorization header without Bearer")
print("=" * 60)

headers4 = {
    "Authorization": UNBOUND_API_KEY,
    "Content-Type": "application/json"
}

try:
    response = requests.post(UNBOUND_API_URL, json=payload, headers=headers4, timeout=30)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Error: {type(e).__name__}: {str(e)}")

print("\n")

# Test 5: Try with verify=False (SSL bypass)
print("=" * 60)
print("TEST 5: Using Bearer token with SSL verification disabled")
print("=" * 60)

try:
    response = requests.post(UNBOUND_API_URL, json=payload, headers=headers1, timeout=30, verify=False)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Error: {type(e).__name__}: {str(e)}")