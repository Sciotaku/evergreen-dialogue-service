import csv
import io
import re
from typing import Dict, List, Any
from ..integrations.openai import validate_and_clean_dialogue


def sanitize_page_id(page_name: str, intent_name: str = "") -> str:
    """
    Create a unique, clean page ID from page name and intent.
    Uses heuristics to create consistent IDs.
    """
    # Clean up the page name
    page_name = page_name.strip().replace("\n", "").replace(" ", "")
    
    # Create intent from intent_name or generate from page_name
    if intent_name and intent_name.strip():
        intent = intent_name.strip().lower().replace(" ", "_").replace("-", "_")
    else:
        # Generate intent from page name
        intent = page_name.lower().replace(" ", "_")
    
    # Remove special characters
    intent = re.sub(r'[^a-z0-9_]', '', intent)
    
    return f"{page_name}::{intent}"


def parse_chips_from_string(chips_str: str) -> List[Dict[str, str]]:
    """
    Parse chip labels from the CSV's Suggested Chips column.
    Handles various formats with quotes and commas.
    """
    if not chips_str or chips_str.strip() == "":
        return []
    
    # Check if this is a free input indicator
    if "[user" in chips_str.lower() and "response" in chips_str.lower():
        return []
    
    chips = []
    
    # Handle double-quoted strings (CSV escaping)
    # Replace "" with a placeholder, then extract quotes
    temp_str = chips_str.replace('""', '«QUOTE»')
    
    # Match quoted strings
    pattern = r'"([^"]+)"'
    matches = re.findall(pattern, temp_str)
    
    for match in matches:
        # Restore the quotes
        cleaned = match.replace('«QUOTE»', '"').strip()
        if cleaned:
            chips.append({"label": cleaned})
    
    # If no matches found with quotes, try splitting by commas or newlines
    if not chips:
        parts = re.split(r'[,\n]', chips_str)
        for part in parts:
            cleaned = part.strip().strip('"').strip()
            if cleaned and not cleaned.startswith('['):
                chips.append({"label": cleaned})
    
    return chips


def parse_next_pages(next_page_str: str) -> List[str]:
    """
    Parse next page destinations from the CSV.
    Can be a single page or multiple pages separated by newlines.
    """
    if not next_page_str or next_page_str.strip() == "":
        return []
    
    # Split by newlines and clean
    pages = [p.strip() for p in next_page_str.split("\n") if p.strip()]
    return pages


async def parse_dialogue_data(dialogue: str) -> dict:
    """
    Parse dialogue data from a stringified CSV representation.
    
    Args:
        dialogue: A string containing CSV data with newline characters
        
    Returns:
        A validated dialogue structure in JSON format
        
    Raises:
        Exception: If parsing fails at any stage with detailed error message
    """
    
    if not dialogue or not isinstance(dialogue, str):
        raise ValueError("Invalid input: 'dialogue' must be a non-empty string")
    
    try:

        # Phase 4: AI Validation and Cleanup
        try:
            cleaned_structure = await validate_and_clean_dialogue(dialogue)
        except Exception as e:
            raise Exception(f"AI validation failed: {str(e)}")
        
        # Phase 5: Final Validation
        if not cleaned_structure or "pages" not in cleaned_structure:
            raise ValueError("AI returned invalid structure: missing 'pages' key")
        
        validated_pages = cleaned_structure["pages"]
        
        # CRITICAL: Explicitly capture the start page (first page in the dialogue)
        # This prevents issues with JSON key ordering when storing/retrieving from PostgreSQL JSONB
        if validated_pages and not cleaned_structure.get("start_page"):
            first_page_key = next(iter(validated_pages.keys()))
            cleaned_structure["start_page"] = first_page_key
            print(f"[Parser] Set start_page to: {first_page_key}")
        
        # Validate all next_page references exist and are present
        all_page_ids = set(validated_pages.keys())
        for page_id, page_data in validated_pages.items():
            for chip_idx, chip in enumerate(page_data.get("chips", [])):
                next_page = chip.get("next_page")
                # All chips must have next_page
                if not next_page:
                    raise ValueError(
                        f"Invalid structure: Page '{page_id}' has chip #{chip_idx + 1} ('{chip.get('label', 'NO LABEL')}') without next_page"
                    )
                # Check if it's pointing to another dialogue via the "next_dialogue" flag.
                next_dialogue = chip.get("next_dialogue")
                if next_dialogue:
                    # This chip points to another dialogue, so next_page doesn't need to exist in this dialogue
                    print(f"[Parser] Page '{page_id}' chip '{chip.get('label')}' points to dialogue '{next_dialogue}' page '{next_page}'")
                    continue
                    
                # For same-dialogue navigation, next_page must exist
                if next_page not in all_page_ids:
                    raise ValueError(
                        f"Invalid reference: Page '{page_id}' has chip pointing to non-existent page '{next_page}'"
                    )
        
        # Validate structure of each page
        for page_id, page_data in validated_pages.items():
            if "bot_message" not in page_data:
                raise ValueError(f"Page '{page_id}' missing 'bot_message'")
            if "input_type" not in page_data:
                raise ValueError(f"Page '{page_id}' missing 'input_type'")
            if page_data["input_type"] not in ["chips", "free"]:
                raise ValueError(f"Page '{page_id}' has invalid input_type: '{page_data['input_type']}'")
            if "chips" not in page_data:
                raise ValueError(f"Page '{page_id}' missing 'chips' array")
            
            # Validate free input pages have next_page
            if page_data["input_type"] == "free" and not page_data.get("next_page") and page_data["chips"] == []:
                # Free input pages should have a next_page unless they're terminal pages
                # This is acceptable - just log it
                pass
        
        return cleaned_structure
        
    except csv.Error as e:
        raise Exception(f"CSV parsing error: {str(e)}")
    except Exception as e:
        # Re-raise with context if not already detailed
        if "Error parsing row" in str(e) or "validation" in str(e).lower():
            raise
        raise Exception(f"Unexpected error during dialogue parsing: {str(e)}")