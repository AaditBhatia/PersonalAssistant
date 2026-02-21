/**
 * WhatsApp Web.js Microservice
 * 
 * Runs a local HTTP server that wraps whatsapp-web.js.
 * On first run: prints QR code in terminal — scan with your phone.
 * After that: session is saved to .wwebjs_auth/ and auto-reconnects.
 * 
 * Endpoints:
 *   GET  /status        → { ready: bool, status: string }
 *   POST /send          → { contact, message } → { success: bool }
 */

const { Client, LocalAuth } = require("whatsapp-web.js");
const qrcodeTerminal = require("qrcode-terminal");
const qrcode = require("qrcode");
const express = require("express");

const app = express();
app.use(express.json());
app.use((req, res, next) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  next();
});

// ── WhatsApp Client Setup ─────────────────────────────────────────────────────

let clientReady = false;
let clientStatus = "Initializing...";
let latestQrDataUrl = null;

const client = new Client({
  authStrategy: new LocalAuth({
    dataPath: "./.wwebjs_auth",
  }),
  puppeteer: {
    headless: true,
    args: [
      "--no-sandbox",
      "--disable-setuid-sandbox",
      "--disable-dev-shm-usage",
    ],
  },
});

client.on("qr", async (qr) => {
  clientStatus = "Waiting for QR scan...";
  console.log("\n📱 Scan this QR code with WhatsApp on your phone:\n");
  qrcodeTerminal.generate(qr, { small: true });
  console.log("\nGo to WhatsApp → Settings → Linked Devices → Link a Device\n");
  // Also store as data URL for the web UI
  try {
    latestQrDataUrl = await qrcode.toDataURL(qr, { width: 280, margin: 2 });
  } catch (e) {
    console.error("QR image error:", e);
  }
});

client.on("authenticated", () => {
  clientStatus = "Authenticated";
  latestQrDataUrl = null; // clear QR once authenticated
  console.log("✅ WhatsApp authenticated");
});

client.on("ready", () => {
  clientReady = true;
  clientStatus = "Ready";
  console.log("✅ WhatsApp client ready! Listening on port 3001...");
});

client.on("disconnected", (reason) => {
  clientReady = false;
  clientStatus = `Disconnected: ${reason}`;
  console.log("⚠️  WhatsApp disconnected:", reason);
  // Auto-reconnect
  setTimeout(() => client.initialize(), 5000);
});

client.initialize();

// ── Helper: Find contact by name ──────────────────────────────────────────────

async function findContact(name) {
  const contacts = await client.getContacts();
  const searchName = name.toLowerCase().trim();

  // Exact match first
  let match = contacts.find(
    (c) => c.name?.toLowerCase() === searchName || c.pushname?.toLowerCase() === searchName
  );

  // Partial match fallback
  if (!match) {
    match = contacts.find(
      (c) =>
        c.name?.toLowerCase().includes(searchName) ||
        c.pushname?.toLowerCase().includes(searchName)
    );
  }

  return match || null;
}

// ── HTTP Endpoints ────────────────────────────────────────────────────────────

app.get("/status", (req, res) => {
  res.json({ ready: clientReady, status: clientStatus });
});

app.get("/me", (req, res) => {
  if (!clientReady) {
    return res.json({ ready: false, phone: null, name: null });
  }
  try {
    const info = client.info;
    res.json({
      ready: true,
      phone: info.wid.user,
      name: info.pushname || null,
    });
  } catch {
    res.json({ ready: false, phone: null, name: null });
  }
});

app.post("/send-direct", async (req, res) => {
  const { phone, message } = req.body;
  if (!phone || !message) {
    return res.status(400).json({ success: false, error: "phone and message required" });
  }
  if (!clientReady) {
    return res.status(503).json({ success: false, error: `WhatsApp not ready: ${clientStatus}` });
  }
  try {
    const chatId = `${phone}@c.us`;
    await client.sendMessage(chatId, message);
    res.json({ success: true, to: phone, message });
  } catch (err) {
    console.error("send-direct error:", err);
    res.status(500).json({ success: false, error: err.message });
  }
});

app.get("/qr", (req, res) => {
  if (clientReady) {
    return res.json({ ready: true, qr: null });
  }
  if (latestQrDataUrl) {
    return res.json({ ready: false, qr: latestQrDataUrl, status: clientStatus });
  }
  res.json({ ready: false, qr: null, status: clientStatus });
});

app.post("/send", async (req, res) => {
  const { contact, message } = req.body;

  if (!contact || !message) {
    return res.status(400).json({ success: false, error: "contact and message are required" });
  }

  if (!clientReady) {
    return res.status(503).json({
      success: false,
      error: `WhatsApp not ready. Status: ${clientStatus}`,
    });
  }

  try {
    const found = await findContact(contact);

    if (!found) {
      return res.status(404).json({
        success: false,
        error: `Contact "${contact}" not found in your WhatsApp. Check the name matches exactly.`,
      });
    }

    await client.sendMessage(found.id._serialized, message);
    console.log(`📤 Sent to ${found.name || contact}: "${message}"`);

    res.json({
      success: true,
      to: found.name || contact,
      message,
    });
  } catch (err) {
    console.error("Send error:", err);
    res.status(500).json({ success: false, error: err.message });
  }
});

// ── Start Server ──────────────────────────────────────────────────────────────

const PORT = 3001;
app.listen(PORT, () => {
  console.log(`\n🚀 WhatsApp service starting on port ${PORT}`);
  console.log("   Waiting for WhatsApp to initialize...\n");
});
