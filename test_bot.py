#!/usr/bin/env python3
"""
Quick test script to verify the chatbot logic without WhatsApp
"""

import os
from dotenv import load_dotenv
from app import get_ai_response, MENU

load_dotenv()

def test_chatbot():
    print("=" * 50)
    print("WhatsApp Order Bot - Local Test")
    print("=" * 50)
    print("\nMenu:")
    for item, details in MENU.items():
        print(f"  {details['name']}: PKR {details['price']}")
    print("\n" + "=" * 50)
    print("Type your messages (or 'quit' to exit)")
    print("=" * 50 + "\n")

    test_phone = "+923001234567"  # Test phone number

    while True:
        user_input = input("You: ").strip()

        if user_input.lower() in ['quit', 'exit', 'q']:
            print("\nGoodbye! 👋")
            break

        if not user_input:
            continue

        # Get AI response
        result = get_ai_response(user_input, test_phone)

        print(f"\nBot: {result['response']}")
        print(f"Intent: {result['intent']}")
        if result.get('data'):
            print(f"Data: {result['data']}")
        print()

if __name__ == "__main__":
    # Check if OpenAI API key is set
    if not os.getenv('OPENAI_API_KEY'):
        print("ERROR: OPENAI_API_KEY not found!")
        print("Set it with: export OPENAI_API_KEY='your-key-here'")
        exit(1)

    test_chatbot()
