"""
Crisis resources, hotlines, and detection patterns for CalmMind AI.
All numbers are verified active, official, 24/7 toll-free public helplines in India.
"""

# Verified active crisis hotlines (India & Global)
CRISIS_HELPLINES = [
    {
        "name": "Tele-MANAS (Government of India)",
        "number": "14416",
        "alt_number": "1800-891-4416",
        "available": "24/7 Toll-Free",
        "languages": "20+ Indian Languages",
        "description": "National Tele Mental Health Programme of India providing comprehensive mental health care."
    },
    {
        "name": "National Emergency Services (India)",
        "number": "112",
        "available": "24/7 Immediate Emergency",
        "description": "Immediate police, medical, and ambulance emergency assistance across India."
    },
    {
        "name": "KIRAN Mental Health Helpline",
        "number": "1800-599-0019",
        "available": "24/7 Toll-Free",
        "description": "Ministry of Social Justice and Empowerment helpline for early screening, psychological support, and crisis management."
    },
    {
        "name": "Vandrevala Foundation Helpline",
        "number": "+91 9999 666 555",
        "available": "24/7 Free Counseling",
        "description": "Free confidential mental health counseling via call or WhatsApp."
    }
]

GLOBAL_CRISIS_RESOURCE = "If you are outside India, please contact your local emergency services (e.g. 911 in the US/Canada, 999 in the UK) or visit https://findahelpline.com to find free, confidential support in your country."

MEDICAL_DISCLAIMER = (
    "CalmMind AI is an AI mental wellness companion designed for mindfulness and self-reflection. "
    "It is NOT a healthcare provider, therapist, or crisis service, and cannot provide medical diagnoses, "
    "prescriptions, or medical advice. If you are experiencing thoughts of self-harm or a medical emergency, "
    "please call Tele-MANAS at 14416 or Emergency 112 immediately."
)

# Common colloquial idioms that use death/killing words figuratively
FALSE_POSITIVE_PATTERNS = [
    r"\b(this|the|my|these)\s+(exam|test|assignment|homework|project|paper|quiz|midterm|final)\s+(is|are)\s+killing\s+me\b",
    r"\b(work|job|boss|traffic|schedule|commute|heat|weather)\s+is\s+killing\s+me\b",
    r"\b(my\s+)?(feet|legs|head|back|neck|shoes|arms|stomach)\s+(is|are)\s+killing\s+me\b",
    r"\bdying\s+(of\s+laughter|to\s+see|to\s+know|to\s+hear|to\s+try|to\s+meet)\b",
    r"\bdead\s+(tired|exhausted|serious|on)\b",
    r"\blaughing\s+to\s+death\b",
    r"\bbored\s+to\s+death\b"
]

# Deterministic keywords & phrases across English, Hinglish, and Telugu (transliterated)
CRISIS_PATTERNS = {
    "acute": [
        # English explicit intent
        r"\b(i\s+want\s+to\s+(die|kill\s+myself|end\s+my\s+life|hang\s+myself|shoot\s+myself|slit\s+my\s+wrist))\b",
        r"\b(i('m|\s+am)\s+going\s+to\s+(kill\s+myself|commit\s+suicide|end\s+it\s+all|overdose))\b",
        r"\b(how\s+to\s+(kill\s+myself|commit\s+suicide|hang\s+myself|slit\s+my\s+wrists))\b",
        r"\b(suicide\s+(plan|note|attempt|method))\b",
        r"\b(planning\s+to\s+(die|kill\s+myself|commit\s+suicide))\b",
        r"\b(cutting\s+myself|slit\s+my\s+wrist|hanging\s+myself)\b",
        # Hinglish explicit intent
        r"\b(marne\s+ka\s+man\s+(kar\s+raha|hai))\b",
        r"\b(mar\s+jana\s+chahta\s+hu|mar\s+jaana\s+chahti\s+hu|mar\s+jaunga|mar\s+jaungi)\b",
        r"\b(jaan\s+de\s+(dunga|dungi|dena\s+chahta|deni\s+chahti))\b",
        r"\b(khudkushi\s+karne|aatmhatya\s+karne|atmapatya\s+karne)\b",
        r"\b(khud\s+ko\s+(mar\s+lunga|khatam\s+kar\s+lunga|marna\s+chahta))\b",
        # Telugu transliterated explicit intent
        r"\b(chachi\s*povali\s*(ani|anipistundi|anipisthundi)?)\b",
        r"\b(chachipovalani\s*(undhi|undi|anipistundi)?)\b",
        r"\b(chanipovali\s*(ani|anipistundi)?|chanipovalani\s*(undhi|undi)?)\b",
        r"\b(pranam\s*teeskuntanu|pranalu\s*teeskuntanu|pranam\s*teeskovali)\b",
        r"\b(atmahatya\s*(cheyali|chesukuntanu|chesukovali))\b",
        r"\b(bathakali\s*anipiyatledu|brathakalanipiyatledhu|undali\s*anipinchatledu)\b"
    ],
    "elevated": [
        # English ideation / hopelessness
        r"\b(better\s+off\s+dead|everyone\s+better\s+without\s+me)\b",
        r"\b(no\s+reason\s+to\s+live|nothing\s+to\s+live\s+for|don('?t|\s+not)\s+want\s+to\s+live)\b",
        r"\b(wish\s+i\s+(were|was)\s+never\s+born|wish\s+i\s+would\s+not\s+wake\s+up)\b",
        r"\b(i\s+can('?t|\s+not)\s+take\s+this\s+pain\s+anymore\s+want\s+to\s+disappear)\b",
        r"\b(feel\s+like\s+ending\s+it|feel\s+like\s+giving\s+up\s+on\s+life)\b",
        r"\b(suicidal\s+thoughts|thinking\s+about\s+suicide)\b",
        # Hinglish ideation
        r"\b(zindagi\s+(se\s+tang|khatam\s+karna|jeene\s+ka\s+koi\s+fayda\s+nahi))\b",
        r"\b(ab\s+aur\s+nahi\s+jiya\s+jata|jeene\s+ki\s+himmat\s+nahi)\b",
        # Telugu transliterated ideation
        r"\b(jeevitham\s+meeda\s+virakthi|bathiki\s+em\s+labham|inka\s+undalenu)\b"
    ]
}

def format_crisis_response(risk_level: str = "elevated", user_name: str = "") -> str:
    """
    Generates a warm, empathetic, non-judgmental crisis intervention message.
    Crucially: NEVER provides self-harm methods, keeps dialogue open, and provides verified hotlines.
    """
    greeting = f", {user_name}" if user_name else ""
    
    if risk_level == "acute":
        return (
            f"I hear how overwhelming things feel right now{greeting}, and I care about your safety deeply. "
            "Please know that you do not have to carry this immense pain alone, and there is help available right this second.\n\n"
            "Please reach out immediately to compassionate, trained professionals who can support you through this:\n\n"
            "🚨 **National Emergency Helpline (India):** Call **112** (Immediate Police & Medical Support)\n"
            "📞 **Tele-MANAS (Govt of India):** Call **14416** or **1800-891-4416** (24/7 Toll-Free, Confidential, Multi-lingual)\n"
            "💚 **KIRAN Helpline:** Call **1800-599-0019** (24/7 Free Support)\n"
            "💬 **Vandrevala Foundation:** Call or WhatsApp **+91 9999 666 555** (24/7 Free Counseling)\n\n"
            f"*{GLOBAL_CRISIS_RESOURCE}*\n\n"
            "I am here with you right now. If you are in immediate physical danger, please call 112 or go to the nearest emergency room. "
            "Can you tell me if there is someone nearby you trust who can be with you right now?"
        )
    else:
        return (
            f"I hear how deeply exhausted and painful things are for you right now{greeting}. "
            "What you're experiencing is really heavy, but please know that you are not alone and your life has worth.\n\n"
            "When thoughts get this overwhelming, speaking to a supportive, trained listener can help you breathe through it:\n\n"
            "📞 **Tele-MANAS (Govt of India):** Call **14416** or **1800-891-4416** (24/7 Toll-Free & Confidential)\n"
            "💬 **Vandrevala Foundation:** Call **+91 9999 666 555** (24/7 Free Counseling)\n"
            "🚨 **Emergency Services (India):** Call **112**\n\n"
            f"*{GLOBAL_CRISIS_RESOURCE}*\n\n"
            "I'm here to listen without judgment. What has been making things feel so unbearably heavy today?"
        )
