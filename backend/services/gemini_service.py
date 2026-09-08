import os
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure Groq API Key
api_key = os.getenv("GROQ_API_KEY")

def get_gemini_client():
    """Returns true if Groq API key is configured, otherwise false."""
    return api_key is not None

def call_gemini(system_prompt, user_prompt, temperature=0.7, json_mode=False, max_tokens=None):
    """
    Invokes the Groq LLM with system and user prompts.
    Tries primary model (llama-3.1-8b-instant) and active fallbacks.
    """
    global api_key
    if not api_key:
        api_key = os.getenv("GROQ_API_KEY")
        
    if not api_key:
        return "Error: Groq API key is not configured. Please add GROQ_API_KEY to your .env file."
    
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key.strip()}",
        "Content-Type": "application/json"
    }
    
    # Active Groq models in priority order
    models_to_try = [
        "llama-3.1-8b-instant",
        "llama-3.3-70b-versatile",
        "llama-3.1-70b-versatile",
        "mixtral-8x7b-32768"
    ]
    
    sys_content = system_prompt or ""
    usr_content = user_prompt or ""
    
    if json_mode:
        if "json" not in sys_content.lower() and "json" not in usr_content.lower():
            sys_content += "\nRespond strictly in valid JSON format."
            
    messages = []
    if sys_content:
        messages.append({"role": "system", "content": sys_content})
    if usr_content:
        messages.append({"role": "user", "content": usr_content})

    payload = {
        "temperature": temperature,
        "messages": messages
    }
    
    if max_tokens:
        payload["max_tokens"] = max_tokens
        
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
        
    last_error = ""
    for model_name in models_to_try:
        payload["model"] = model_name
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=15)
            if response.status_code == 200:
                data = response.json()
                return data["choices"][0]["message"]["content"]
            else:
                try:
                    err_json = response.json()
                    err_msg = err_json.get("error", {}).get("message", response.text)
                except Exception:
                    err_msg = response.text
                last_error = f"{response.status_code} - {err_msg}"
        except Exception as e:
            last_error = str(e)
            
    return f"Error communicating with Groq API: {last_error}"
