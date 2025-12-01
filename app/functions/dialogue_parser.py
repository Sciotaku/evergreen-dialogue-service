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
        # Phase 1: Parse CSV
        csv_reader = csv.DictReader(io.StringIO(dialogue))
        rows = list(csv_reader)
        
        if not rows:
            raise ValueError("CSV contains no data rows")
        
        # Phase 2: Build initial structure using heuristics
        pages: Dict[str, Any] = {}
        page_transitions: Dict[str, List[str]] = {}  # Track where each page can go
        
        for idx, row in enumerate(rows):
            try:
                page_name = row.get("Page Name", "").strip()
                intent_name = row.get("Intent Name", "").strip()
                bot_prompt = row.get("Bot Prompt", "").strip()
                suggested_chips = row.get("Suggested Chips", "")
                next_page_raw = row.get("Next Page / Transition", "")
                
                # Skip rows with no meaningful content
                if not page_name or not bot_prompt:
                    continue
                
                # Create unique page ID
                page_id = sanitize_page_id(page_name, intent_name)
                
                # Parse chips
                chip_list = parse_chips_from_string(suggested_chips)
                
                # Determine input type
                if chip_list:
                    input_type = "chips"
                elif "[user" in suggested_chips.lower() and "response" in suggested_chips.lower():
                    input_type = "free"
                else:
                    # No chips and no explicit free input - likely terminal page
                    input_type = "chips"  # Will be empty chips array
                
                # Parse next pages
                next_pages = parse_next_pages(next_page_raw)
                
                # Store page data
                pages[page_id] = {
                    "bot_message": bot_prompt,
                    "input_type": input_type,
                    "chips": chip_list
                }
                
                # Track transitions for later linking
                if next_pages:
                    page_transitions[page_id] = next_pages
                    
            except Exception as e:
                raise Exception(f"Error parsing row {idx + 1}: {str(e)}")
        
        if not pages:
            raise ValueError("No valid pages found in CSV")
        
        # Phase 3: Link chips to next_pages
        # The suggested chips are UI suggestions, but what matters is the actual next pages
        # All chips should lead to the available next_page destinations
        for page_id, next_page_names in page_transitions.items():
            page_data = pages[page_id]
            chips = page_data["chips"]
            
            # If we have chips and next pages, we need to create proper navigation
            if chips and next_page_names:
                # Find the actual page IDs that match the next page names
                next_page_ids = []
                for next_page_name in next_page_names:
                    matching_page_id = None
                    next_page_clean = next_page_name.replace(" ", "").replace("\n", "")
                    
                    for pid in pages.keys():
                        if next_page_clean in pid or pid.split("::")[0] == next_page_clean:
                            matching_page_id = pid
                            break
                    
                    if matching_page_id:
                        next_page_ids.append(matching_page_id)
                    else:
                        # Create a placeholder page ID
                        next_page_ids.append(sanitize_page_id(next_page_name, ""))
                
                # Now distribute next_pages to chips
                # Strategy: If we have more chips than destinations, cycle through destinations
                # If we have fewer chips than destinations, assign one-to-one then add remaining
                if len(chips) >= len(next_page_ids):
                    # Assign each chip to cycle through available destinations
                    for i, chip in enumerate(chips):
                        chip["next_page"] = next_page_ids[i % len(next_page_ids)]
                else:
                    # More destinations than chips - assign one-to-one first
                    for i, chip in enumerate(chips):
                        chip["next_page"] = next_page_ids[i]
                    # Add additional chips for remaining destinations
                    for i in range(len(chips), len(next_page_ids)):
                        chips.append({
                            "label": f"Option {i + 1}",
                            "next_page": next_page_ids[i]
                        })
            elif not chips and next_page_names and page_data["input_type"] == "free":
                # Free input pages have a single next destination
                # Find the actual page ID for the next page
                next_page_name = next_page_names[0]
                next_page_clean = next_page_name.replace(" ", "").replace("\n", "")
                
                matching_page_id = None
                for pid in pages.keys():
                    if next_page_clean in pid or pid.split("::")[0] == next_page_clean:
                        matching_page_id = pid
                        break
                
                if matching_page_id:
                    page_data["next_page"] = matching_page_id
                else:
                    # Create placeholder page ID if not found
                    page_data["next_page"] = sanitize_page_id(next_page_name, "")
        
        raw_structure = {"pages": pages}
        
        # Phase 4: AI Validation and Cleanup
        try:
            cleaned_structure = await validate_and_clean_dialogue(raw_structure)
        except Exception as e:
            raise Exception(f"AI validation failed: {str(e)}")
        
        # Phase 5: Final Validation
        if not cleaned_structure or "pages" not in cleaned_structure:
            raise ValueError("AI returned invalid structure: missing 'pages' key")
        
        validated_pages = cleaned_structure["pages"]
        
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
                # And it must point to an existing page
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