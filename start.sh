#!/bin/bash

# WhatsApp Order Management Chatbot - Startup Script

echo "========================================="
echo "WhatsApp Order Management Chatbot 🍕"
echo "========================================="
echo ""

# Activate virtual environment
echo "Activating virtual environment..."
source .venv/bin/activate

# Check if OpenAI API key is set
if [ -z "$OPENAI_API_KEY" ]; then
    echo "WARNING: OPENAI_API_KEY not found in environment variables!"
    echo "Make sure to set it or add it to .env file"
    echo ""
fi

# Start Flask app
echo "Starting Flask server on http://localhost:5000..."
echo ""
echo "📱 To connect WhatsApp:"
echo "1. In another terminal, run: ./ngrok http 5000"
echo "2. Copy the ngrok HTTPS URL"
echo "3. Set it in Twilio WhatsApp Sandbox: https://console.twilio.com/us1/develop/sms/try-it-out/whatsapp-learn"
echo "4. Webhook URL: https://YOUR_NGROK_URL/webhook/whatsapp"
echo ""
python app.py
