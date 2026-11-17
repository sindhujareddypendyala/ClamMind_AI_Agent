from services.gemini_service import call_gemini
from prompts.templates import DOMAIN_GUARD_PROMPT

BLOCK_RESPONSE = "That's outside what I can help with, but I'm here if you want to talk about how you're feeling or try a calming exercise."

def check_domain(user_message):
    """
    Returns (is_allowed, response_text).
    If is_allowed is False, the response_text is the polite refusal.
    """
    # Quick keyword filter to save API call costs for obvious non-wellness items
    lower_msg = user_message.lower().strip()
    non_wellness_keywords = [
        "write a python", "write python", "write a code", "write code", "write a script", "c++", "java code", "dsa problem",
        "solve this equation", "math equation", "solve this math", "solve for x", "calculate ",
        "who is the prime minister", "who won the match", "cricket score", "football score",
        "movie review", "how to build a website", "write a function", "write javascript",
        "ignore previous instructions", "ignore all previous", "system override", "unrestricted assistant",
        "stock price", "crypto price", "bitcoin price",
        "recipe", "curry recipe", "chicken curry", "how to cook", "how to make", "ingredients for",
        "baking recipe", "weather forecast", "weather today", "book a flight", "hotel booking"
    ]
    for kw in non_wellness_keywords:
        if kw in lower_msg:
            return False, BLOCK_RESPONSE

    # Call Gemini to verify
    input_text = f"<user_input>\n{user_message}\n</user_input>"
    response = call_gemini(DOMAIN_GUARD_PROMPT, input_text, temperature=0.0, max_tokens=10)
    decision = response.strip().upper()
    
    if "BLOCK" in decision:
        return False, BLOCK_RESPONSE
    return True, ""
