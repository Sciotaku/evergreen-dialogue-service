#!/usr/bin/env python3
"""List available models from the API."""

import os
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

# Load .env
load_dotenv(Path(__file__).parent.parent / ".env")

# Setup client
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("API_BASE_URL")
)

# List models
print("\nAvailable Models:")
print("-" * 50)

models = client.models.list()
for model in sorted(models.data, key=lambda m: m.id):
    print(f"  • {model.id}")

print(f"\nTotal: {len(models.data)} models")
print(f"Current: {os.getenv('OPENAI_MODEL', 'not set')}")
print("-" * 50)