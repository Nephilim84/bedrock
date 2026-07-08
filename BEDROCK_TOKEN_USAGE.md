# Using AWS Bedrock Bearer Token in a Python Web App

This guide covers how to configure and use the `AWS_BEARER_TOKEN_BEDROCK` environment variable to authenticate against Amazon Bedrock from a Python web application.

## What is this token?

`AWS_BEARER_TOKEN_BEDROCK` is a bearer token used for direct HTTP authentication to the Amazon Bedrock API. It is an alternative to standard IAM role/access key authentication and is typically used in environments where IAM credentials are not available or practical (e.g., CI runners, external compute).

---

## 1. Set the environment variable

Never hardcode the token in source code. Set it in your environment instead.

**Local development — shell export:**
```bash
export AWS_BEARER_TOKEN_BEDROCK="<your-token-here>"
```

**Local development — `.env` file (with `python-dotenv`):**
```
AWS_BEARER_TOKEN_BEDROCK=<your-token-here>
```
Add `.env` to `.gitignore` immediately.

**Production — secrets manager (recommended):**
Inject the value via your platform's secret store (AWS Secrets Manager, SSM Parameter Store, Kubernetes Secrets, etc.) rather than a plain environment variable.

---

## 2. Load the token in Python

### Using `os.environ` directly
```python
import os

bedrock_token = os.environ["AWS_BEARER_TOKEN_BEDROCK"]
```
This raises `KeyError` at startup if the variable is missing — a fast, visible failure.

### Using `python-dotenv` for local dev
```bash
pip install python-dotenv
```
```python
from dotenv import load_dotenv
import os

load_dotenv()  # loads .env when present, no-op in production
bedrock_token = os.environ["AWS_BEARER_TOKEN_BEDROCK"]
```

---

## 3. Call Bedrock with the token

The token is passed as a standard HTTP `Authorization: Bearer` header.

### With the AWS SDK (`boto3`) — token injection
```python
import boto3
import os
from botocore.auth import BearerTokenAuth  # available in botocore ≥ 1.29

bedrock_token = os.environ["AWS_BEARER_TOKEN_BEDROCK"]

client = boto3.client(
    "bedrock-runtime",
    region_name="us-east-1",
)

# For models that accept the bearer token directly via the HTTP header,
# pass it in the request. For the standard InvokeModel path, boto3 handles
# signing — confirm with your Bedrock endpoint documentation which auth path
# your deployment uses.
```

### With `httpx` or `requests` (direct HTTP)
```python
import os
import json
import httpx  # or: import requests

REGION = "eu-central-1"
MODEL_ID = "anthropic.claude-sonnet-4-6-20251101-v1:0"
ENDPOINT = f"https://bedrock-runtime.{REGION}.amazonaws.com/model/{MODEL_ID}/invoke"

bedrock_token = os.environ["AWS_BEARER_TOKEN_BEDROCK"]

headers = {
    "Authorization": f"Bearer {bedrock_token}",
    "Content-Type": "application/json",
}

payload = {
    "anthropic_version": "bedrock-2023-05-31",
    "max_tokens": 512,
    "messages": [{"role": "user", "content": "Hello, Bedrock!"}],
}

response = httpx.post(ENDPOINT, headers=headers, json=payload)
response.raise_for_status()
print(response.json())
```

---

## 4. Flask / FastAPI integration example

### Flask
```python
from flask import Flask, jsonify, request
import os, httpx

app = Flask(__name__)

BEDROCK_TOKEN = os.environ["AWS_BEARER_TOKEN_BEDROCK"]
REGION = "eu-central-1"
MODEL_ID = "anthropic.claude-sonnet-4-6-20251101-v1:0"
ENDPOINT = f"https://bedrock-runtime.{REGION}.amazonaws.com/model/{MODEL_ID}/invoke"

@app.route("/chat", methods=["POST"])
def chat():
    user_message = request.json["message"]
    resp = httpx.post(
        ENDPOINT,
        headers={"Authorization": f"Bearer {BEDROCK_TOKEN}", "Content-Type": "application/json"},
        json={
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 512,
            "messages": [{"role": "user", "content": user_message}],
        },
        timeout=30,
    )
    resp.raise_for_status()
    return jsonify(resp.json())
```

### FastAPI
```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import os, httpx

app = FastAPI()

BEDROCK_TOKEN = os.environ["AWS_BEARER_TOKEN_BEDROCK"]
REGION = "eu-central-1"
MODEL_ID = "anthropic.claude-sonnet-4-6-20251101-v1:0"
ENDPOINT = f"https://bedrock-runtime.{REGION}.amazonaws.com/model/{MODEL_ID}/invoke"

class ChatRequest(BaseModel):
    message: str

@app.post("/chat")
async def chat(req: ChatRequest):
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            ENDPOINT,
            headers={"Authorization": f"Bearer {BEDROCK_TOKEN}", "Content-Type": "application/json"},
            json={
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 512,
                "messages": [{"role": "user", "content": req.message}],
            },
            timeout=30,
        )
    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=resp.text)
    return resp.json()
```

---

## 5. Security checklist

- [ ] Token is never committed to version control
- [ ] `.env` is in `.gitignore`
- [ ] Token is rotated regularly (or on any suspected exposure)
- [ ] In production, the token is injected from a secrets manager — not a plain env var set on the machine
- [ ] Access logs are monitored for unexpected Bedrock API calls
- [ ] Token scope is limited to the minimum required Bedrock actions

---

## 6. Token expiry and rotation

Bearer tokens issued for Bedrock are time-limited. If your app receives `401 Unauthorized` or `403 Forbidden` responses:

1. Retrieve a fresh token from the issuing system (IAM Identity Center, your IdP, or the script that generated the original token).
2. Update the environment variable / secret store value.
3. Restart or signal your app to reload the value (or implement dynamic secret refresh — see your secrets manager's SDK for live rotation hooks).
