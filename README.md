# 🍕 WhatsApp Order Management Chatbot with Admin Dashboard

An AI-powered WhatsApp chatbot for restaurant order management with real-time admin approval system, built for hackathon using:
- **Twilio WhatsApp API** - Message handling
- **OpenAI GPT-4** - Natural language understanding
- **Flask** - Backend server
- **SQLite** - Order database
- **Real-time Admin Dashboard** - Approve/Decline orders with pop-up notifications

---

Create your .env file with following:

''''''
TWILIO_ACCOUNT_SID = ""
TWILIO_AUTH_TOKEN= ""

## OpenAI API Key (will be loaded from system environment)
## If not set in system, add it here:
## OPENAI_API_KEY=your_openai_api_key_here
''''''

# My Twilio phone number ---- +19208755561

---
## 🚀 Quick Start

### 1. Start the server:
```bash
./start.sh
```

### 2. Expose server (in new terminal):
```bash
./ngrok http 5000
```

### 3. Set up Twilio WhatsApp Sandbox:
- Go to: https://console.twilio.com/us1/develop/sms/try-it-out/whatsapp-learn
- Join sandbox from your WhatsApp
- Set webhook: `https://YOUR_NGROK_URL/webhook/whatsapp`

### 4. Open Admin Dashboard:
```
http://localhost:5000/admin
```

### 5. Start chatting on WhatsApp! 📱

---

## 📖 Full Documentation

- **[WHATSAPP_SETUP_GUIDE.md](WHATSAPP_SETUP_GUIDE.md)** - WhatsApp setup instructions

---

## ✅ Features

### **Customer Side (WhatsApp):**
- ✨ Natural language understanding (no rigid commands)
- 📝 Place orders with AI assistance
- ❌ Cancel orders
- 📊 Check order status
- 🇵🇰 Pakistani Rupee (PKR) pricing

### **Restaurant Side (Admin Dashboard):**
- 🔔 Real-time pop-up notifications for new orders
- ✅ Approve/Decline orders with one click
- 👤 View customer details and order items
- 📱 Automatic WhatsApp confirmation to customers
- 📋 Queue system for multiple orders
- 🎵 Sound alerts for new orders

---

## 🧪 Test Locally (Without WhatsApp)

```bash
python test_bot.py
```

This lets you test the AI logic without setting up WhatsApp.

---


## 📊 View Orders

```bash
sqlite3 orders.db "SELECT * FROM orders;"
```
