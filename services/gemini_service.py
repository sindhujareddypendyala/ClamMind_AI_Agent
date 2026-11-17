import os
import json
import requests
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

client = None
api_key = None

def get_groq_client():
    global client
    if client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if api_key:
            client = Groq(api_key=api_key)
    return client

def get_chat_response(history, api_key=None):
    conversation = ""

    for msg in history[-10:]:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        conversation += f"{role}: {content}\n"

    prompt = f"""
You are CalmMind AI, a mental wellness assistant.

Analyze the user's emotional state and return ONLY valid JSON.

Required JSON format:

{{
    "response": "empathetic response",
    "mood": "😊 Positive",
    "stress_level": "Low",
    "confidence_score": 90,
    "recommendations": [
        "Take a short walk",
        "Practice breathing"
    ],
    "affirmation": "I am capable and resilient."
}}

Conversation:
{conversation}
"""

    cli = get_groq_client()
    if not cli:
        return {
            "response": "Error: Groq API key is not configured. Please add GROQ_API_KEY to your env/Render settings.",
            "mood": "💭 Reflective",
            "stress_level": "Medium",
            "confidence_score": 50,
            "recommendations": [],
            "affirmation": ""
        }

    try:
        completion = cli.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {
                    "role": "system",
                    "content": "You are CalmMind AI."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7
        )

        content = completion.choices[0].message.content

        try:
            return json.loads(content)
        except Exception:
            return {
                "response": content,
                "mood": "💭 Reflective",
                "stress_level": "Medium",
                "confidence_score": 85,
                "recommendations": [
                    "Take a few deep breaths",
                    "Practice self-care"
                ],
                "affirmation": "You are stronger than you think."
            }

    except Exception as e:
        return {
            "response": f"Error: {str(e)}",
            "mood": "💭 Reflective",
            "stress_level": "Medium",
            "confidence_score": 50,
            "recommendations": [],
            "affirmation": ""
        }


def generate_wellness_plan(user_data, api_key=None):
    prompt = f"""
Create a wellness plan for:

Name: {user_data.get('name', '')}
Occupation: {user_data.get('occupation', '')}
Stress Level: {user_data.get('stress_level', '')}
Sleep Hours: {user_data.get('sleep_hours', '')}
Goal: {user_data.get('goal', '')}
Challenge: {user_data.get('challenge', '')}

Return ONLY JSON:

{{
    "morning_routine": [],
    "afternoon_routine": [],
    "evening_routine": [],
    "breathing_exercise": {{
        "name": "",
        "instructions": "",
        "duration": "",
        "benefits": ""
    }},
    "affirmation": "",
    "weekly_guidance": []
}}
"""

    cli = get_groq_client()
    if not cli:
        raise ValueError("Groq client not configured")

    try:
        completion = cli.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7
        )

        content = completion.choices[0].message.content

        try:
            return json.loads(content)
        except Exception:
            return {
                "morning_routine": [
                    "Drink water",
                    "Stretch"
                ],
                "afternoon_routine": [
                    "Walk 10 minutes"
                ],
                "evening_routine": [
                    "Journal thoughts"
                ],
                "breathing_exercise": {
                    "name": "Box Breathing",
                    "instructions": "4-4-4-4 cycle",
                    "duration": "5 minutes",
                    "benefits": "Reduces stress"
                },
                "affirmation": "I am calm and capable.",
                "weekly_guidance": [
                    "Take breaks",
                    "Sleep consistently"
                ]
            }

    except Exception:
        return {
            "morning_routine": [],
            "afternoon_routine": [],
            "evening_routine": [],
            "breathing_exercise": {},
            "affirmation": "",
            "weekly_guidance": []
        }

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
        
    import time
    last_error = ""
    for model_name in models_to_try:
        payload["model"] = model_name
        for attempt in range(2):  # Try model up to 2 times with backoff on rate-limits
            try:
                response = requests.post(url, headers=headers, json=payload, timeout=20)
                if response.status_code == 200:
                    data = response.json()
                    return data["choices"][0]["message"]["content"]
                elif response.status_code == 429:
                    last_error = f"Rate limited on {model_name}"
                    time.sleep(1.0 * (attempt + 1))
                    continue
                elif response.status_code in [500, 502, 503, 504]:
                    last_error = f"Server temporary error {response.status_code} on {model_name}"
                    time.sleep(0.5 * (attempt + 1))
                    continue
                else:
                    try:
                        err_json = response.json()
                        err_msg = err_json.get("error", {}).get("message", response.text)
                    except Exception:
                        err_msg = response.text
                    last_error = f"{response.status_code} - {err_msg}"
                    break
            except requests.Timeout:
                last_error = f"Timeout (20s) requesting {model_name}"
                break
            except Exception as e:
                last_error = str(e)
                break
            
    return f"Error communicating with Groq API: {last_error}"