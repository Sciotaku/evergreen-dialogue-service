"""
Test script for dialogue parser.
Run this to test the parser with the sample CSV.
"""
import asyncio
import sys
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add the app directory to the path
sys.path.insert(0, os.path.dirname(__file__))

from app.functions.parse import parse_dialogue_data


async def test_parser():
    """Test the dialogue parser with the sample CSV."""
    
    # Read the sample CSV
    csv_path = "assets/sample-dialogue..csv"
    
    print(f"Reading CSV from: {csv_path}")
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        csv_content = f.read()
    
    print(f"CSV content length: {len(csv_content)} characters")
    print("\nParsing dialogue...")
    
    try:
        result = await parse_dialogue_data(csv_content)
        
        print("\n✅ Parsing successful!")
        print(f"\nNumber of pages: {len(result.get('pages', {}))}")
        
        # Show a sample of pages
        pages = result.get('pages', {})
        print("\nSample pages:")
        for i, (page_id, page_data) in enumerate(list(pages.items())[:3]):
            print(f"\n{i+1}. {page_id}")
            print(f"   Bot message: {page_data.get('bot_message', '')[:80]}...")
            print(f"   Input type: {page_data.get('input_type')}")
            print(f"   Chips: {len(page_data.get('chips', []))}")
        
        # Save result to file
        import json
        output_path = "assets/parsed-dialogue.json"
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2)
        
        print(f"\n✅ Result saved to: {output_path}")
        
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_parser())
