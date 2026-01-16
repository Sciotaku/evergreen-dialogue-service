import os
import json
from openai import AsyncOpenAI
from typing import Any, List
OPENAI_MODEL = "gpt-5-mini"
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
    return os.getenv("OPENAI_MODEL", OPENAI_MODEL)


def get_model_fallbacks() -> List[str]:
    """Get list of fallback models from environment variable"""
    fallbacks_str = os.getenv("AI_MODEL_FALLBACKS", "")
    if not fallbacks_str:
        return []
    return [model.strip() for model in fallbacks_str.split(",") if model.strip()]

# TODO: refine the dialogue to dialogue prompt & structure
async def validate_and_clean_dialogue(raw_structure: dict) -> dict:
    """
    Use OpenAI to validate and clean a dialogue structure.
    
    Args:
        raw_structure: The initial parsed dialogue structure
        
    Returns:
        A validated and cleaned dialogue structure
        
    Raises:
        Exception: If AI validation fails or returns invalid JSON
    """
    
    prompt = f"""You are a dialogue structure validator. You will receive a chatbot dialogue structure parsed from a CSV.

IMPORTANT CONTEXT: The CSV had "suggested chips" (UI text) and "next pages" (actual navigation paths). 
- Chips are matched to next_page destinations automatically
- ALL chips in a page should have a next_page (no chip should be without navigation)
- If a chip seems like a "decline" or "exit" option (like "No thanks", "Maybe another day"), it should either:
  a) Point to a decline/end page if one exists, OR
  b) Point to the same end page as other terminal paths
- Some next_pages are pages in other CSVs. In those cases, the chip should have a "next_dialogue" string field that contains the dialogue filename.

Your tasks:
1. Ensure EVERY chip has a valid next_page that points to an existing page
2. For chips without next_page: analyze the context and assign the most appropriate destination
3. Clean up and format bot messages (remove extra quotes, fix minor typos)
4. Clean up chip labels (remove extra quotes, format consistently)
5. Ensure input_type is correctly set: 'chips' if there are chips, 'free' if user provides free text
6. Validate all page references exist
7. Terminal/exit pages should have empty chips arrays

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

Raw structure:
{json.dumps(raw_structure, indent=2)}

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
                response = await client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": "You are a precise JSON validator. Return valid JSON only."},
                        {"role": "user", "content": prompt}
                    ],
                    response_format={"type": "json_object"},
                    temperature=PARSING_TEMPERATURE,
                    max_tokens=MAX_COMPLETION_TOKENS
                )
                
                cleaned_structure = json.loads(response.choices[0].message.content)
                return cleaned_structure
                
            except Exception as model_error:
                last_error = model_error
                # If this isn't the last model, continue to next fallback
                if model != models_to_try[-1]:
                    continue
                # If this was the last model, raise the error
                raise
        
        # If we exhausted all models without success
        raise Exception(f"All models failed. Last error: {str(last_error)}")
        
    except Exception as e:
        raise Exception(f"OpenAI validation failed: {str(e)}")