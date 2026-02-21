"""
WhatsApp action — sends message via the Node.js whatsapp-web.js microservice
The Node service runs on localhost:3001
"""

import httpx

WHATSAPP_SERVICE_URL = "http://localhost:3001"
TIMEOUT = 30.0  # Sending can take a moment


async def send_whatsapp(contact: str, message: str) -> tuple[bool, str]:
    """
    Send a WhatsApp message to a contact by name.
    Returns (success: bool, message: str)
    """
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as http:
            response = await http.post(
                f"{WHATSAPP_SERVICE_URL}/send",
                json={"contact": contact, "message": message},
            )
            data = response.json()

            if response.status_code == 200 and data.get("success"):
                return True, f"✅ WhatsApp sent to {contact}: \"{message}\""
            else:
                error = data.get("error", "Unknown error")
                return False, f"❌ Failed to send WhatsApp: {error}"

    except httpx.ConnectError:
        return False, (
            "❌ WhatsApp service not running.\n"
            "Start it with: cd whatsapp-service && node index.js\n"
            "Then scan the QR code with your phone."
        )
    except Exception as e:
        return False, f"❌ WhatsApp error: {str(e)}"


async def get_whatsapp_status() -> dict:
    """Check if WhatsApp service is running and authenticated."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as http:
            response = await http.get(f"{WHATSAPP_SERVICE_URL}/status")
            return response.json()
    except Exception:
        return {"ready": False, "status": "Service not running"}
