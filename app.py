import os
import json
import queue
import time
from flask import Flask, request, render_template, Response, jsonify
from twilio.twiml.messaging_response import MessagingResponse
from twilio.rest import Client
from openai import OpenAI
from dotenv import load_dotenv
import db

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.secret_key = os.urandom(24)

# Queue for real-time notifications
notification_queue = queue.Queue()

# Store pending orders (phone -> order data)
pending_orders = {}

# Initialize Twilio client for sending messages
twilio_client = Client(
    os.getenv('TWILIO_ACCOUNT_SID'),
    os.getenv('TWILIO_AUTH_TOKEN')
)

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

# Restaurant menu (you can customize this)
MENU = {
    "pizza": {"name": "Pizza", "price": 1200},
    "burger": {"name": "Burger", "price": 800},
    "pasta": {"name": "Pasta", "price": 600},
    "salad": {"name": "Salad", "price": 400},
    "fries": {"name": "Fries", "price": 300},
    "soda": {"name": "Soda", "price": 150},
    "water": {"name": "Water", "price": 90}
}

# System prompt for the AI assistant
SYSTEM_PROMPT = f"""You are a friendly WhatsApp chatbot assistant for Pizza Paradise Restaurant's order management system.

**Restaurant Menu (prices in PKR):**
{json.dumps(MENU, indent=2)}

**Your Responsibilities:**
1. Greet customers warmly when they first message
2. Help customers place new orders
3. Cancel existing orders
4. Check order status
5. Answer questions about the menu

**Rules:**
- Be friendly, concise and natural in your text responses
- When customer wants to order, extract items and quantities
- Always confirm orders before placing them with total price
- For cancellations, ask for order ID or use their latest order
- Keep responses clear and well-formatted for WhatsApp
- Use emojis sparingly to make conversation friendly

**Response Format:**
You must respond with a JSON object containing:
{{
    "intent": "place_order" | "cancel_order" | "check_status" | "menu_inquiry" | "general",
    "response": "Your text response to the customer",
    "data": {{
        // For place_order: {{"items": [{{"name": "pizza", "quantity": 2}}], "customer_name": "Ahmed"}}
        // For cancel_order: {{"order_id": 5}} or {{"use_latest": true}}
        // For check_status: {{"order_id": 5}} or {{"use_latest": true}}
    }}
}}

**Examples:**
User: "I want to order 2 pizzas and a soda"
Response: {{"intent": "place_order", "response": "Great! 🍕\\n\\n2x Pizza @ PKR 1200 = PKR 2400\\n1x Soda @ PKR 150 = PKR 150\\n\\nTotal: PKR 2550\\n\\nShould I confirm this order?", "data": {{"items": [{{"name": "pizza", "quantity": 2}}, {{"name": "soda", "quantity": 1}}]}}}}

User: "Cancel my order"
Response: {{"intent": "cancel_order", "response": "I'll cancel your most recent order. Is that correct?", "data": {{"use_latest": true}}}}

User: "What's on the menu?"
Response: {{"intent": "menu_inquiry", "response": "📋 *Pizza Paradise Menu*\\n\\n🍕 Pizza - PKR 1200\\n🍔 Burger - PKR 800\\n🍝 Pasta - PKR 600\\n🥗 Salad - PKR 400\\n🍟 Fries - PKR 300\\n🥤 Soda - PKR 150\\n💧 Water - PKR 90\\n\\nWhat would you like to order?", "data": {{}}}}
"""

def send_whatsapp_message(to_phone, message):
    """Send WhatsApp message to customer"""
    try:
        # Ensure phone number has whatsapp: prefix
        if not to_phone.startswith('whatsapp:'):
            to_phone = f'whatsapp:{to_phone}'

        twilio_client.messages.create(
            from_='whatsapp:+14155238886',  # Twilio sandbox number
            to=to_phone,
            body=message
        )
        return True
    except Exception as e:
        print(f"Error sending WhatsApp message: {str(e)}")
        return False

def broadcast_notification(notification_data):
    """Broadcast notification to admin UI"""
    notification_queue.put(notification_data)
    print(f"✅ Notification added to queue (queue size: {notification_queue.qsize()})")

def get_ai_response(user_message, customer_phone, conversation_history=None):
    """Get response from OpenAI"""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    # Add conversation history if available
    if conversation_history:
        messages.extend(conversation_history)

    # Add current user message
    messages.append({"role": "user", "content": user_message})

    try:
        response = client.chat.completions.create(
            model="gpt-4",
            messages=messages,
            temperature=0.7,
            max_tokens=300
        )

        ai_response = response.choices[0].message.content

        # Parse JSON response
        try:
            parsed_response = json.loads(ai_response)
            return parsed_response
        except json.JSONDecodeError:
            # Fallback if AI doesn't return valid JSON
            return {
                "intent": "general",
                "response": ai_response,
                "data": {}
            }
    except Exception as e:
        print(f"OpenAI Error: {str(e)}")
        return {
            "intent": "error",
            "response": "I'm having trouble processing your request. Please try again.",
            "data": {}
        }

def process_order(items, customer_phone, customer_name=None):
    """Process and create an order"""
    order_items = []
    total_price = 0

    for item in items:
        item_name = item['name'].lower()
        quantity = item.get('quantity', 1)

        if item_name in MENU:
            menu_item = MENU[item_name]
            item_total = menu_item['price'] * quantity
            total_price += item_total

            order_items.append({
                'name': menu_item['name'],
                'quantity': quantity,
                'price': menu_item['price'],
                'total': item_total
            })

    # Save to database
    order_id = db.create_order(
        customer_phone=customer_phone,
        order_items=order_items,
        customer_name=customer_name,
        total_price=total_price
    )

    return order_id, total_price

@app.route('/webhook/whatsapp', methods=['POST'])
def whatsapp_webhook():
    """Handle incoming WhatsApp messages"""

    # Get the incoming message
    incoming_msg = request.form.get('Body', '').strip()
    customer_phone = request.form.get('From', '').replace('whatsapp:', '')

    print(f"Customer {customer_phone} sent: {incoming_msg}")

    # Create response
    resp = MessagingResponse()
    msg = resp.message()

    if not incoming_msg:
        msg.body("I didn't receive your message. Please try again!")
        return str(resp)

    # Get AI response
    ai_result = get_ai_response(incoming_msg, customer_phone)
    intent = ai_result.get('intent', 'general')
    ai_response_text = ai_result.get('response', '')
    data = ai_result.get('data', {})

    # Handle different intents
    if intent == 'place_order':
        items = data.get('items', [])
        customer_name = data.get('customer_name')

        print(f"🔍 Intent: {intent}, Items found: {len(items)}")
        print(f"   Message contains confirmation: {'yes' in incoming_msg.lower() or 'confirm' in incoming_msg.lower()}")

        # Check if this is a confirmation (yes/confirm message)
        is_confirmation = 'yes' in incoming_msg.lower() or 'confirm' in incoming_msg.lower()

        if is_confirmation:
            # Check if we have items from current message OR pending order
            if not items and customer_phone in pending_orders:
                print(f"📦 Using pending order for {customer_phone}")
                items = pending_orders[customer_phone]['items']
                customer_name = pending_orders[customer_phone].get('customer_name')

        if items:
            if is_confirmation:
                # Calculate total
                order_items = []
                total_price = 0
                for item in items:
                    item_name = item['name'].lower()
                    quantity = item.get('quantity', 1)
                    if item_name in MENU:
                        menu_item = MENU[item_name]
                        item_total = menu_item['price'] * quantity
                        total_price += item_total
                        order_items.append({
                            'name': menu_item['name'],
                            'quantity': quantity,
                            'price': menu_item['price'],
                            'total': item_total
                        })

                # Create pending approval request
                action_id = db.create_action_request(
                    customer_phone=customer_phone,
                    action_type='place_order',
                    order_items=order_items,
                    customer_name=customer_name,
                    total_price=total_price
                )

                # Broadcast notification to admin
                notification_data = {
                    'type': 'place_order',
                    'action_id': action_id,
                    'customer_phone': customer_phone,
                    'customer_name': customer_name or 'Unknown',
                    'items': order_items,
                    'total_price': total_price,
                    'timestamp': time.time()
                }
                broadcast_notification(notification_data)
                print(f"📢 Broadcasting notification for Order #{action_id}")
                print(f"   Items: {len(order_items)} items, Total: PKR {total_price}")

                # Clear pending order
                if customer_phone in pending_orders:
                    del pending_orders[customer_phone]

                msg.body(f'⏳ Your order has been received and is pending confirmation from the restaurant. You\'ll be notified shortly!')
            else:
                # Store items as pending and ask for confirmation
                pending_orders[customer_phone] = {
                    'items': items,
                    'customer_name': customer_name
                }
                print(f"💾 Stored pending order for {customer_phone}")
                msg.body(ai_response_text)

    elif intent == 'cancel_order':
        if data.get('use_latest'):
            latest_order = db.get_latest_order_by_phone(customer_phone)
            if latest_order:
                db.cancel_order(latest_order['id'])
                msg.body(f'❌ Order #{latest_order["id"]} has been cancelled successfully.')
            else:
                msg.body('I couldn\'t find any recent orders for your number.')
        elif 'order_id' in data:
            order_id = data['order_id']
            success = db.cancel_order(order_id)
            if success:
                msg.body(f'❌ Order #{order_id} has been cancelled successfully.')
            else:
                msg.body('I couldn\'t find that order.')

    elif intent == 'check_status':
        if data.get('use_latest'):
            latest_order = db.get_latest_order_by_phone(customer_phone)
            if latest_order:
                status = latest_order['status']
                order_id = latest_order['id']
                items = json.loads(latest_order['order_items'])

                status_emoji = '⏳' if status == 'pending' else '✅' if status == 'completed' else '❌'
                msg.body(f'{status_emoji} *Order Status*\n\nOrder ID: #{order_id}\nStatus: {status.upper()}\nTotal: PKR {latest_order["total_price"]}')
            else:
                msg.body('I couldn\'t find any recent orders for your number.')
        elif 'order_id' in data:
            order_id = data['order_id']
            order = db.get_order(order_id)
            if order:
                status_emoji = '⏳' if order['status'] == 'pending' else '✅' if order['status'] == 'completed' else '❌'
                msg.body(f'{status_emoji} Order #{order_id} is currently *{order["status"].upper()}*')
            else:
                msg.body('I couldn\'t find that order.')

    else:
        # Check if this is a confirmation without proper intent detection
        if ('yes' in incoming_msg.lower() or 'confirm' in incoming_msg.lower()) and customer_phone in pending_orders:
            print(f"🔄 Fallback confirmation detected for {customer_phone}")

            # Get pending order
            items = pending_orders[customer_phone]['items']
            customer_name = pending_orders[customer_phone].get('customer_name')

            # Calculate total
            order_items = []
            total_price = 0
            for item in items:
                item_name = item['name'].lower()
                quantity = item.get('quantity', 1)
                if item_name in MENU:
                    menu_item = MENU[item_name]
                    item_total = menu_item['price'] * quantity
                    total_price += item_total
                    order_items.append({
                        'name': menu_item['name'],
                        'quantity': quantity,
                        'price': menu_item['price'],
                        'total': item_total
                    })

            # Create pending approval request
            action_id = db.create_action_request(
                customer_phone=customer_phone,
                action_type='place_order',
                order_items=order_items,
                customer_name=customer_name,
                total_price=total_price
            )

            # Broadcast notification to admin
            notification_data = {
                'type': 'place_order',
                'action_id': action_id,
                'customer_phone': customer_phone,
                'customer_name': customer_name or 'Unknown',
                'items': order_items,
                'total_price': total_price,
                'timestamp': time.time()
            }
            broadcast_notification(notification_data)
            print(f"📢 Broadcasting notification for Order #{action_id} (fallback)")
            print(f"   Items: {len(order_items)} items, Total: PKR {total_price}")

            # Clear pending order
            del pending_orders[customer_phone]

            msg.body(f'⏳ Your order has been received and is pending confirmation from the restaurant. You\'ll be notified shortly!')
        else:
            # General response or menu inquiry
            msg.body(ai_response_text)

    return str(resp)

@app.route('/admin')
def admin_dashboard():
    """Admin dashboard"""
    return render_template('admin.html')

@app.route('/admin/stream')
def admin_stream():
    """Server-Sent Events stream for real-time notifications"""
    print("🔌 Admin connected to SSE stream")

    def event_stream():
        while True:
            try:
                # Get notification from queue (with timeout)
                notification = notification_queue.get(timeout=30)
                print(f"📤 Sending notification to admin: Order #{notification.get('action_id')}")
                yield f"data: {json.dumps(notification)}\n\n"
            except queue.Empty:
                # Send heartbeat to keep connection alive
                yield f"data: {json.dumps({'type': 'heartbeat'})}\n\n"

    response = Response(event_stream(), mimetype='text/event-stream')
    response.headers['Cache-Control'] = 'no-cache'
    response.headers['X-Accel-Buffering'] = 'no'
    return response

@app.route('/admin/approve/<int:action_id>', methods=['POST'])
def approve_action(action_id):
    """Approve an order action"""
    order = db.get_order(action_id)

    if not order:
        return jsonify({'success': False, 'message': 'Order not found'}), 404

    if order['approval_status'] != 'pending_approval':
        return jsonify({'success': False, 'message': 'Order already processed'}), 400

    # Approve the order
    success = db.approve_order(action_id)

    if success:
        # Send confirmation to customer
        action_type = order['action_type']
        customer_phone = order['customer_phone']
        total_price = order['total_price']

        if action_type == 'place_order':
            message = f'✅ *Order Confirmed!*\n\nOrder ID: #{action_id}\nTotal: PKR {total_price}\n\nWe\'ll have it ready soon! 🍕'
        elif action_type == 'cancel_order':
            message = f'✅ Your cancellation request for Order #{action_id} has been approved.'
        else:
            message = f'✅ Your request has been approved.'

        send_whatsapp_message(customer_phone, message)

        return jsonify({'success': True, 'message': 'Order approved and customer notified'})

    return jsonify({'success': False, 'message': 'Failed to approve order'}), 500

@app.route('/admin/decline/<int:action_id>', methods=['POST'])
def decline_action(action_id):
    """Decline an order action"""
    order = db.get_order(action_id)

    if not order:
        return jsonify({'success': False, 'message': 'Order not found'}), 404

    if order['approval_status'] != 'pending_approval':
        return jsonify({'success': False, 'message': 'Order already processed'}), 400

    # Decline the order
    success = db.decline_order(action_id)

    if success:
        # Send decline message to customer
        action_type = order['action_type']
        customer_phone = order['customer_phone']

        if action_type == 'place_order':
            message = f'❌ We\'re sorry, but your order request has been declined. Please contact us for more information.'
        elif action_type == 'cancel_order':
            message = f'❌ Your cancellation request for Order #{action_id} has been declined.'
        else:
            message = f'❌ Your request has been declined.'

        send_whatsapp_message(customer_phone, message)

        return jsonify({'success': True, 'message': 'Order declined and customer notified'})

    return jsonify({'success': False, 'message': 'Failed to decline order'}), 500

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return {'status': 'healthy', 'message': 'Order Management Agent is running!'}

@app.route('/test/notification', methods=['GET'])
def test_notification():
    """Test endpoint to trigger a notification"""
    test_notification_data = {
        'type': 'place_order',
        'action_id': 999,
        'customer_phone': '+923000000000',
        'customer_name': 'Test Customer',
        'items': [
            {'name': 'Pizza', 'quantity': 2, 'price': 1200, 'total': 2400},
            {'name': 'Soda', 'quantity': 1, 'price': 150, 'total': 150}
        ],
        'total_price': 2550,
        'timestamp': time.time()
    }
    broadcast_notification(test_notification_data)
    return {'success': True, 'message': 'Test notification sent!'}

if __name__ == '__main__':
    print("Starting WhatsApp Order Management Agent...")
    print("Server running on http://localhost:5000")
    print("Admin Dashboard: http://localhost:5000/admin")
    app.run(debug=True, port=5000, threaded=True)
