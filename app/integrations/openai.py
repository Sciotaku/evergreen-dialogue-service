import os
import json
from openai import AsyncOpenAI
from typing import Any, List

# Default model - can be overridden by OPENAI_MODEL env var
DEFAULT_OPENAI_MODEL = "google_genai.gemini-2.5-flash"

# Parameters for deterministic dialogue parsing
PARSING_TEMPERATURE = 0.0  # Deterministic (0-0.2 recommended for parsing)
MAX_COMPLETION_TOKENS = 4000  # Conservative limit for dialogue validation


def get_openai_client() -> AsyncOpenAI:
    """Get or create OpenAI client with API key from environment"""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY environment variable is not set")
    api_url = os.getenv("API_BASE_URL")
    if api_url:
        return AsyncOpenAI(base_url=api_url, api_key=api_key) #using custom API base URL, like dartmouth'ss
    return AsyncOpenAI(api_key=api_key)


def get_model() -> str:
    """Get model from environment variable or use default"""
    return os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL)


def get_model_fallbacks() -> List[str]:
    """Get list of fallback models from environment variable"""
    fallbacks_str = os.getenv("AI_MODEL_FALLBACKS", "")
    if not fallbacks_str:
        return []
    return [model.strip() for model in fallbacks_str.split(",") if model.strip()]

# TODO: refine the dialogue to dialogue prompt & structure
async def validate_and_clean_dialogue(raw_csv: str) -> dict:
    """
    Use OpenAI to parse and validate a dialogue CSV.
    
    Args:
        raw_csv: The raw CSV string containing dialogue data
        
    Returns:
        A validated and cleaned dialogue structure
        
    Raises:
        Exception: If AI validation fails or returns invalid JSON
    """
    
    prompt = f"""You are a dialogue structure parser and validator. You will receive a chatbot dialogue CSV.

The CSV format typically has columns like:
- Page Name / Intent
- Bot Message
- Suggested Chips (user choices)
- Next Page (navigation destinations)
- And possibly media columns (image_url, video_url, etc.)

IMPORTANT PARSING RULES:
1. Parse the CSV into a dialogue structure with pages
2. Each chip should be matched with its corresponding next_page destination
3. ALL chips must have a next_page (no chip should be without navigation)
4. If a chip seems like a "decline" or "exit" option (like "No thanks", "Maybe another day"), it should either:
   a) Point to a decline/end page if one exists, OR
   b) Point to the same end page as other terminal paths
5. Some next_pages reference other dialogues - in those cases, add a "next_dialogue" field with the dialogue name
6. Clean up bot messages (remove extra quotes, fix minor typos)
7. Clean up chip labels (remove extra quotes, format consistently)
8. Set input_type correctly: 'chips' if there are chips, 'free' if user provides free text
9. Terminal/exit pages should have empty chips arrays
10. Extract media URLs and types if present in the CSV

CRITICAL: Return ONLY valid JSON matching this exact schema:
{{
  "start_page": "string (required - the page_id of the entry/first page)",
  "pages": {{
    "page_id": {{
      "bot_message": "string",
      "input_type": "chips" | "free",
      "chips": [
        {{"label": "string", "next_page": "string", "next_dialogue": "string (optional - used for cross-dialogue navigation only)"}}
      ],
      "next_page": "string (optional - used for free input types)",
      "media_url": "string (optional - URL to image/video/audio file)",
      "media_type": "string (optional - 'image', 'video', 'audio', or 'other')"
    }}
  }}
}}

CSV data:
{raw_csv}

Return cleaned JSON only, no explanations."""

    try:
        client = get_openai_client()
        primary_model = get_model()
        fallback_models = get_model_fallbacks()
        
        # Build model list: primary first, then fallbacks
        models_to_try = [primary_model] + fallback_models
        
        last_error = None
        for model in models_to_try:
            try:
                print(f"[OpenAI] Attempting dialogue parsing with model: {model}")
                response = await client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": "You are a precise JSON validator. You must return valid JSON only, with no additional text or explanations."},
                        {"role": "user", "content": prompt}
                    ],
                    response_format={"type": "json_object"},
                    temperature=PARSING_TEMPERATURE,
                    max_tokens=MAX_COMPLETION_TOKENS
                )
                
                content = response.choices[0].message.content
                if not content:
                    raise Exception(f"Model {model} returned empty content")
                
                cleaned_structure = json.loads(content)
                
                # Validate the structure has required keys
                if "pages" not in cleaned_structure:
                    raise Exception(f"Model {model} returned structure without 'pages' key")
                
                if not isinstance(cleaned_structure["pages"], dict):
                    raise Exception(f"Model {model} returned 'pages' as non-dict: {type(cleaned_structure['pages'])}")
                
                if len(cleaned_structure["pages"]) == 0:
                    raise Exception(f"Model {model} returned empty pages dict")
                
                print(f"[OpenAI] Successfully parsed dialogue with {model} - {len(cleaned_structure['pages'])} pages")
                return cleaned_structure
                
            except Exception as model_error:
                last_error = model_error
                error_msg = str(model_error)
                print(f"[OpenAI] Model {model} failed: {error_msg[:200]}")
                
                # If this isn't the last model, continue to next fallback
                if model != models_to_try[-1]:
                    print(f"[OpenAI] Trying next fallback model...")
                    continue
                # If this was the last model, raise the error
                raise
        
        # If we exhausted all models without success
        raise Exception(f"All models failed. Last error: {str(last_error)}")
        
    except Exception as e:
        raise Exception(f"OpenAI validation failed: {str(e)}")