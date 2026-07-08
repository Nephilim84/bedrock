import os
import httpx
from flask import Flask, request, jsonify, render_template_string
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# Safely fetch the API key to prevent startup crashes if not found
BEDROCK_TOKEN = os.environ.get("AWS_BEARER_TOKEN_BEDROCK", "")
REGION = "eu-central-1"

# Updated to the latest EU inference Sonnet model (Claude Sonnet 5)
MODEL_ID = "eu.anthropic.claude-sonnet-5"
ENDPOINT = f"https://bedrock-runtime.{REGION}.amazonaws.com/model/{MODEL_ID}/invoke"

HEADERS = {
    "Authorization": f"Bearer {BEDROCK_TOKEN}",
    "Content-Type": "application/json",
}

HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Bedrock Token Test</title>
  <style>
    body { font-family: sans-serif; max-width: 700px; margin: 40px auto; padding: 0 16px; }
    textarea { width: 100%; height: 80px; }
    pre { background: #f4f4f4; padding: 12px; white-space: pre-wrap; word-break: break-word; }
    button { margin-top: 8px; padding: 8px 18px; }
  </style>
</head>
<body>
  <h1>Bedrock Bearer Token Test</h1>
  <p>Region: <code>{{ region }}</code> &nbsp;|&nbsp; Model: <code>{{ model }}</code></p>
  <form method="post" action="/chat">
    <textarea name="message" placeholder="Type your message…" required></textarea><br>
    <button type="submit">Send</button>
  </form>
  {% if response %}
  <h2>Response</h2>
  <pre>{{ response }}</pre>
  {% endif %}
  {% if error %}
  <h2>Error</h2>
  <pre style="color:red">{{ error }}</pre>
  {% endif %}
</body>
</html>
"""

@app.get("/")
def index():
    return render_template_string(HTML, region=REGION, model=MODEL_ID)

@app.post("/chat")
def chat():
    message = request.form.get("message", "").strip()
    if not message:
        return render_template_string(HTML, region=REGION, model=MODEL_ID,
                                      error="Message cannot be empty.")
    try:
        resp = httpx.post(
            ENDPOINT,
            headers=HEADERS,
            json={
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 512,
                "messages": [{"role": "user", "content": message}],
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["content"][0]["text"]
        return render_template_string(HTML, region=REGION, model=MODEL_ID, response=text)
    except httpx.HTTPStatusError as e:
        return render_template_string(HTML, region=REGION, model=MODEL_ID,
                                      error=f"HTTP {e.response.status_code}: {e.response.text}")
    except Exception as e:
        return render_template_string(HTML, region=REGION, model=MODEL_ID, error=str(e))

@app.post("/api/chat")
def api_chat():
    body = request.get_json(force=True)
    message = (body or {}).get("message", "").strip()
    if not message:
        return jsonify({"error": "message required"}), 400
    try:
        resp = httpx.post(
            ENDPOINT,
            headers=HEADERS,
            json={
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 512,
                "messages": [{"role": "user", "content": message}],
            },
            timeout=30,
        )
        resp.raise_for_status()
        return jsonify(resp.json())
    except httpx.HTTPStatusError as e:
        return jsonify({"error": e.response.text}), e.response.status_code
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True, port=5000)