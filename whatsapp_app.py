import json
import ssl
import os
import requests
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from config import WHATSAPP_TOKEN, WHATSAPP_PHONE_NUMBER_ID, WHATSAPP_VERIFY_TOKEN
from parser import parse_message
from task_manager import handle_action
from recurring import generate_recurring_tasks_for_today

CERT_PATH = "/home/opc/certificates"


class WhatsAppWebhookHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        """Handle webhook verification from Meta"""
        parsed_url = urlparse(self.path)
        params = parse_qs(parsed_url.query)

        mode = params.get("hub.mode", [None])[0]
        token = params.get("hub.verify_token", [None])[0]
        challenge = params.get("hub.challenge", [None])[0]

        if mode == "subscribe" and token == WHATSAPP_VERIFY_TOKEN:
            print("✅ Webhook verified successfully")
            self.send_response(200)
            self.send_header("Content-type", "text/plain")
            self.end_headers()
            self.wfile.write(challenge.encode())
        else:
            print("❌ Webhook verification failed")
            self.send_response(403)
            self.end_headers()

    def do_POST(self):
        """Handle incoming WhatsApp messages"""
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)

        # Always respond 200 immediately (Meta requires this)
        self.send_response(200)
        self.send_header("Content-type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"status": "ok"}')

        try:
            data = json.loads(body)
            # Extract message from Meta's webhook payload
            entry = data.get("entry", [{}])[0]
            changes = entry.get("changes", [{}])[0]
            value = changes.get("value", {})
            messages = value.get("messages", [])

            if not messages:
                return

            message = messages[0]
            if message.get("type") != "text":
                return

            sender = message["from"]  # phone number
            text = message["text"]["body"]

            print(f"📩 Message from {sender}: {text}")

            # Generate recurring tasks
            generate_recurring_tasks_for_today()

            # Parse and handle (same logic as Telegram)
            parsed = parse_message(text)
            reply = handle_action(parsed)

            # Send reply via WhatsApp Cloud API
            send_whatsapp_message(sender, reply)

        except Exception as e:
            print(f"❌ Error processing message: {e}")

    def log_message(self, format, *args):
        """Custom logging to keep output clean"""
        print(f"[WhatsApp] {args[0]}")


def send_whatsapp_message(to, text):
    """Send a message via WhatsApp Cloud API"""
    url = f"https://graph.facebook.com/v21.0/{WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text}
    }

    response = requests.post(url, headers=headers, json=payload)
    if response.status_code == 200:
        print(f"✅ Reply sent to {to}")
    else:
        print(f"❌ Failed to send reply: {response.status_code} {response.text}")


def main():
    """Start the WhatsApp HTTPS webhook server"""
    generate_recurring_tasks_for_today()

    server = HTTPServer(("0.0.0.0", 443), WhatsAppWebhookHandler)
    server.socket = ssl.wrap_socket(
        server.socket,
        keyfile=os.path.join(CERT_PATH, "privkey.pem"),
        certfile=os.path.join(CERT_PATH, "fullchain.pem"),
        server_side=True
    )

    print("🤖 WhatsApp Task Bot running on https://0.0.0.0:443")
    print("Webhook URL: https://dd-taskbot.duckdns.org/webhook")
    server.serve_forever()


if __name__ == "__main__":
    main()