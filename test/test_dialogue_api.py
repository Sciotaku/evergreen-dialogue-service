#!/usr/bin/env python3
"""
Test script for creating a dialogue via the API.
Based on the first row of dialogues-tracker.csv, which corresponds to sample_dialogue.csv and its parsed counterpart.
"""
import requests
import json

# Read the sample CSV
with open('assets/sample-dialogue.csv', 'r', encoding='utf-8') as f:
    csv_content = f.read()

# First row from dialogues-tracker.csv:
# 4732,7/2025-7/26/25,10,Activity Scheduling + BA,Ryan Alahyari,Initial Behavioral Activation,Activity Scheduling Dialogue Flow,Trigger 3 - Initial Planning,7/25/2025,Yes,Yes (1),Anastasia,Anastasia,9/18/2025,4732,David Jiang,10/6/2025,,,Needs to be put into production,Rahul Gupta,,

dialogue_payload = {
    "dialogue_id": "00000000-0000-0000-0000-000000004732",
    "name": "Kindness for Low Mood (Test)",
    "week": "7/2025-7/26/25",
    "team": "4",
    "topic": "Acts of Kindness",
    "author_name": "Sample Author",
    "dialogue_sheet": csv_content,
    "tab_name": "Kindness Low Mood",
    "date_added": "2025-11-28",
    "meets_basic_requirements": "Yes",
    "reviewed_status": "Yes (1)",
    "basic_reviewer": "Test Reviewer",
    "advanced_reviewer": "Test Advanced Reviewer",
    "date_of_most_recent_review": "2025-11-28",
    "review_comments": "Test dialogue from sample CSV",
    "project_assistant_making_edits": None,
    "due_date_for_edits": None,
    "changes_made": None,
    "second_review": None,
    "production_status": "No",
    "dialogflow_team_member": None,
    "notes_from_production_team": None,
    "notes": "This is a test dialogue using the sample-dialogue.csv file"
}

print("=" * 60)
print("Testing Dialogue API")
print("=" * 60)
print(f"\nDialogue ID: {dialogue_payload['dialogue_id']}")
print(f"Name: {dialogue_payload['name']}")
print(f"Topic: {dialogue_payload['topic']}")
print(f"CSV Length: {len(csv_content)} characters")
print("\nSending POST request to http://localhost:8000/api/v1/dialogues...")

try:
    response = requests.post(
        "http://localhost:8000/api/v1/dialogues",
        json=dialogue_payload,
        timeout=60  # Give it time to parse with AI
    )
    
    print(f"\nStatus Code: {response.status_code}")
    
    if response.status_code == 201:
        print("✅ SUCCESS! Dialogue created successfully!")
        
        data = response.json()
        print(f"\nResponse:")
        print(f"  Dialogue ID: {data['dialogue_id']}")
        print(f"  Name: {data['name']}")
        print(f"  Topic: {data['topic']}")
        print(f"  Production Status: {data['production_status']}")
        
        if data.get('dialogue_json'):
            pages = data['dialogue_json'].get('pages', {})
            print(f"\n  Parsed Dialogue:")
            print(f"    Total pages: {len(pages)}")
            
            # Show a sample page
            if pages:
                first_page_id = list(pages.keys())[0]
                first_page = pages[first_page_id]
                print(f"\n    Sample page: {first_page_id}")
                print(f"      Bot message: {first_page['bot_message'][:60]}...")
                print(f"      Input type: {first_page['input_type']}")
                print(f"      Chips: {len(first_page['chips'])}")
        
        # Save the full response
        with open('test_dialogue_response.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
        print(f"\n  Full response saved to: test_dialogue_response.json")
        
    else:
        print(f"❌ ERROR! Status: {response.status_code}")
        print(f"Response: {response.text}")
        
except requests.exceptions.ConnectionError:
    print("❌ ERROR! Could not connect to server.")
    print("Make sure the server is running: uvicorn app.main:app --reload")
except requests.exceptions.Timeout:
    print("❌ ERROR! Request timed out (took longer than 60 seconds)")
except Exception as e:
    print(f"❌ ERROR! {str(e)}")

print("\n" + "=" * 60)
