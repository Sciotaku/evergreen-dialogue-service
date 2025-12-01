# Dialogue Management System - New Implementation

**Last Updated**: November 29, 2025  
**Version**: 1.0

---

## Overview

This document covers the **new dialogue management system** added to the Evergreen backend. The system allows storing, parsing, and serving chatbot dialogues with full metadata tracking and AI-powered validation.

### What's New
- ✅ REST API for dialogue CRUD operations
- ✅ CSV-to-JSON parser with OpenAI validation
- ✅ PostgreSQL storage with 22+ metadata fields
- ✅ Production workflow tracking

---

## New Files Added

### Core Components
```
app/
├── api/v1/routes/
│   └── dialogues.py              # ⭐ NEW: REST API endpoints
├── classes/
│   └── dialogues.py              # ⭐ NEW: Pydantic data models
├── functions/
│   └── dialogue_parser.py        # ⭐ NEW: CSV parsing logic
├── integrations/
│   └── openai.py                 # ⭐ NEW: AI validation
├── models/
│   └── dialogue.py               # ⭐ NEW: Database model
└── services/
    └── dialogue_service.py       # ⭐ NEW: Business logic
```

### Supporting Files
- `create_dialogues_table.py` - Database migration script
- `test_dialogue_api.py` - API testing script
- `assets/sample-dialogue.csv` - Sample dialogue data

---

## Database Schema

### Table: `dialogues`

**Key Fields** (22+ total):
- `dialogue_id` (UUID) - Primary key
- `name` (VARCHAR) - Dialogue title
- `topic` (VARCHAR) - Topic/category
- `dialogue_json` (JSONB) - **Parsed dialogue structure**
- `dialogue_sheet` (TEXT) - Original CSV content
- `production_status` (VARCHAR) - "No", "In Production", "Needs to be put into production", "Changes needed by CC"
- `week`, `team`, `author_name`, `tab_name` - Metadata
- `date_added`, `date_of_most_recent_review` - Tracking dates
- `meets_basic_requirements`, `reviewed_status` - Review tracking
- `basic_reviewer`, `advanced_reviewer` - Reviewer names
- `review_comments`, `notes` - Text fields
- `created_at`, `updated_at` - Auto-generated timestamps

**Run migration**: `python3 create_dialogues_table.py`

---

## Dialogue JSON Structure

### Schema
```json
{
  "pages": {
    "PageID::variant": {
      "bot_message": "Text with optional [User] placeholder",
      "input_type": "chips",  // or "free"
      "chips": [
        {
          "label": "Button text",
          "next_page": "NextPageID::variant"
        }
      ]
    }
  }
}
```

### Example
```json
{
  "pages": {
    "Start::welcome": {
      "bot_message": "Hi [User], how are you feeling today?",
      "input_type": "chips",
      "chips": [
        {
          "label": "Good",
          "next_page": "GoodMood::response"
        },
        {
          "label": "Not great",
          "next_page": "LowMood::response"
        }
      ]
    },
    "LowMood::response": {
      "bot_message": "I'm sorry to hear that. Would you like to try an activity?",
      "input_type": "chips",
      "chips": [
        {
          "label": "Yes, please",
          "next_page": "Activity::selection"
        },
        {
          "label": "No thanks",
          "next_page": "End::goodbye"
        }
      ]
    },
    "End::goodbye": {
      "bot_message": "That's okay. I'm here if you need me.",
      "input_type": "chips",
      "chips": []  // Terminal page
    }
  }
}
```

### Structure Rules
1. All chips **must** have `next_page`
2. All `next_page` references **must** point to existing page IDs
3. Terminal pages (conversation end) have **empty chips array**
4. Page IDs are unique within a dialogue
5. Replace `[User]` with actual user name when displaying

---

## API Endpoints

**Base URL**: `http://localhost:8000/api/v1/dialogues`

### 1. Get Dialogue by ID

```http
GET /api/v1/dialogues/{dialogue_id}
```

**Use Case**: Fetch a specific dialogue to display in mobile app

**Example**:
```javascript
const response = await fetch(
  `https://api.example.com/api/v1/dialogues/00000000-0000-0000-0000-000000004732`
);
const dialogue = await response.json();
```

**Response** (200 OK):
```json
{
  "dialogue_id": "00000000-0000-0000-0000-000000004732",
  "name": "Kindness for Low Mood",
  "topic": "Acts of Kindness",
  "production_status": "In Production",
  "dialogue_json": {
    "pages": {
      "Start::welcome": { "bot_message": "...", "input_type": "chips", "chips": [...] }
    }
  }
}
```

**Error Responses**:
- `404 Not Found` - Dialogue doesn't exist

---

### 2. List Dialogues (with Filters)

```http
GET /api/v1/dialogues?production_status=In Production&topic=Activity Scheduling
```

**Use Case**: Fetch all production dialogues or filter by criteria

**Query Parameters** (all optional):
- `production_status` - Filter by status
- `topic` - Filter by topic
- `team` - Filter by team
- `author_name` - Filter by author
- `week` - Filter by week

**Examples**:
```javascript
// Get all production dialogues
const response = await fetch(
  'https://api.example.com/api/v1/dialogues?production_status=In Production'
);

// Get dialogues for specific topic
const response = await fetch(
  'https://api.example.com/api/v1/dialogues?topic=Acts of Kindness'
);
```

**Response** (200 OK):
```json
[
  {
    "dialogue_id": "...",
    "name": "...",
    "topic": "...",
    "dialogue_json": { "pages": {...} }
  }
]
```

---

## Mobile App Integration

### TypeScript/React Native Types

```typescript
interface DialogueResponse {
  dialogue_id: string;
  name: string;
  topic: string;
  production_status: string;
  dialogue_json: {
    pages: {
      [pageId: string]: {
        bot_message: string;
        input_type: "chips" | "free";
        chips: Array<{
          label: string;
          next_page: string;
        }>;
      };
    };
  };
}
```

---

### Fetching Dialogues

```javascript
// Fetch all production dialogues on app start
const fetchDialogues = async () => {
  const response = await fetch(
    'https://api.example.com/api/v1/dialogues?production_status=In Production'
  );
  const dialogues = await response.json();
  
  // Cache locally for offline access
  await AsyncStorage.setItem('dialogues', JSON.stringify(dialogues));
  
  return dialogues;
};

// Get specific dialogue
const getDialogue = async (dialogueId: string) => {
  const response = await fetch(
    `https://api.example.com/api/v1/dialogues/${dialogueId}`
  );
  return response.json();
};
```

---

### Rendering a Dialogue

**Basic Flow**:

```javascript
const renderDialogue = async (dialogue, userName) => {
  // Start with first page
  let currentPageId = Object.keys(dialogue.dialogue_json.pages)[0];
  
  while (currentPageId) {
    const page = dialogue.dialogue_json.pages[currentPageId];
    
    // Display bot message (replace placeholder)
    const message = page.bot_message.replace('[User]', userName);
    displayMessage('bot', message);
    
    if (page.input_type === 'chips') {
      if (page.chips.length === 0) {
        // Terminal page - end conversation
        break;
      }
      
      // Show chip buttons and wait for selection
      const selectedChip = await showChips(page.chips);
      displayMessage('user', selectedChip.label);
      
      // Navigate to next page
      currentPageId = selectedChip.next_page;
      
    } else if (page.input_type === 'free') {
      // Show text input
      const userText = await getFreeTextInput();
      displayMessage('user', userText);
      
      // Handle free input navigation (may require additional logic)
      currentPageId = determineNextPage(userText);
    }
  }
};
```

---

### React Native Example

```jsx
import React, { useState, useEffect } from 'react';
import { View, Text, TouchableOpacity, ScrollView } from 'react-native';

const DialogueScreen = ({ dialogueId, userName }) => {
  const [dialogue, setDialogue] = useState(null);
  const [currentPageId, setCurrentPageId] = useState(null);
  const [messages, setMessages] = useState([]);

  useEffect(() => {
    // Fetch dialogue
    fetch(`https://api.example.com/api/v1/dialogues/${dialogueId}`)
      .then(res => res.json())
      .then(data => {
        setDialogue(data);
        const firstPage = Object.keys(data.dialogue_json.pages)[0];
        setCurrentPageId(firstPage);
        showBotMessage(firstPage, data.dialogue_json.pages);
      });
  }, [dialogueId]);

  const showBotMessage = (pageId, pages) => {
    const page = pages[pageId];
    const message = page.bot_message.replace('[User]', userName);
    setMessages(prev => [...prev, { type: 'bot', text: message }]);
  };

  const handleChipPress = (chip) => {
    // Add user message
    setMessages(prev => [...prev, { type: 'user', text: chip.label }]);
    
    // Navigate to next page
    const nextPageId = chip.next_page;
    if (dialogue.dialogue_json.pages[nextPageId]) {
      setCurrentPageId(nextPageId);
      showBotMessage(nextPageId, dialogue.dialogue_json.pages);
    }
  };

  if (!dialogue || !currentPageId) return <Text>Loading...</Text>;

  const currentPage = dialogue.dialogue_json.pages[currentPageId];
  const isEnd = currentPage.chips.length === 0;

  return (
    <View style={{ flex: 1 }}>
      <ScrollView style={{ flex: 1 }}>
        {messages.map((msg, i) => (
          <View key={i} style={{
            alignSelf: msg.type === 'bot' ? 'flex-start' : 'flex-end',
            backgroundColor: msg.type === 'bot' ? '#e3f2fd' : '#c8e6c9',
            padding: 12,
            margin: 8,
            borderRadius: 8,
            maxWidth: '80%'
          }}>
            <Text>{msg.text}</Text>
          </View>
        ))}
      </ScrollView>

      {!isEnd && currentPage.input_type === 'chips' && (
        <View style={{ padding: 16 }}>
          {currentPage.chips.map((chip, i) => (
            <TouchableOpacity
              key={i}
              onPress={() => handleChipPress(chip)}
              style={{
                backgroundColor: '#2196f3',
                padding: 12,
                marginBottom: 8,
                borderRadius: 8,
                alignItems: 'center'
              }}
            >
              <Text style={{ color: 'white' }}>{chip.label}</Text>
            </TouchableOpacity>
          ))}
        </View>
      )}
    </View>
  );
};

export default DialogueScreen;
```

---

### Caching Strategy

```javascript
// Cache dialogues for offline use
const cacheDialogues = async () => {
  try {
    const response = await fetch(
      'https://api.example.com/api/v1/dialogues?production_status=In Production'
    );
    const dialogues = await response.json();
    await AsyncStorage.setItem('cached_dialogues', JSON.stringify(dialogues));
    await AsyncStorage.setItem('cache_timestamp', Date.now().toString());
  } catch (error) {
    console.error('Failed to cache dialogues:', error);
  }
};

// Get dialogue with fallback to cache
const getDialogueWithCache = async (dialogueId) => {
  try {
    // Try API first
    const response = await fetch(
      `https://api.example.com/api/v1/dialogues/${dialogueId}`
    );
    if (response.ok) {
      return await response.json();
    }
  } catch (error) {
    console.log('API unavailable, using cache');
  }
  
  // Fallback to cache
  const cached = await AsyncStorage.getItem('cached_dialogues');
  if (cached) {
    const dialogues = JSON.parse(cached);
    return dialogues.find(d => d.dialogue_id === dialogueId);
  }
  
  return null;
};
```

---

## Important Notes for Mobile Team

### Production Dialogues
- **Always filter by** `production_status=In Production` to get active dialogues
- Other statuses ("No", "Needs to be put into production", "Changes needed by CC") are for internal workflow

### Navigation
- **First page**: Use first key in `dialogue_json.pages`
- **Terminal pages**: Have `chips: []` - this indicates conversation end
- **Next page**: Use `chip.next_page` to navigate

### User Placeholder
- Replace `[User]` in `bot_message` with actual user name
- Example: `"Hi [User], how are you?"` → `"Hi Sarah, how are you?"`

### Input Types
- **`chips`**: Show multiple choice buttons (chips)
- **`free`**: Show text input field (less common, may require additional logic)

### Offline Support
- Cache all production dialogues on app start
- Refresh cache daily or when network available
- Fallback to cached data if API unavailable

---

## Summary

### What Mobile Team Needs to Know

1. **Endpoint**: `GET /api/v1/dialogues?production_status=In Production`
2. **Response**: Array of dialogues with `dialogue_json.pages` structure
3. **Rendering**: Start with first page, follow `chip.next_page` for navigation
4. **Terminal**: Pages with `chips: []` indicate end of conversation
5. **Offline**: Cache dialogues locally for offline support
6. **Placeholder**: Replace `[User]` with actual user name

### Questions?

- Check repository code for implementation details
- Sample data: `assets/sample-dialogue.csv`
- Test script: `test_dialogue_api.py`
