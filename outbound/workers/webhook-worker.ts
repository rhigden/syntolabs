/**
 * Webhook Worker — Receives Resend webhooks, stores in KV
 * Replaces local Flask server
 *
 * Routes:
 *   POST /webhook        — Resend events
 *   GET  /events         — Fetch recent events (for Python scripts)
 *   GET  /health         — Health check
 *   GET  /track/open     — Tracking pixel (1x1 gif)
 */

export interface Env {
  WEBHOOK_KV: KVNamespace;
  WEBHOOK_SECRET: string;
}

const TRACKING_GIF = new Uint8Array([
  0x47, 0x49, 0x46, 0x38, 0x39, 0x61, 0x01, 0x00, 0x01, 0x00,
  0x80, 0x00, 0x00, 0xff, 0xff, 0xff, 0x00, 0x00, 0x00, 0x2c,
  0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x01, 0x00, 0x00, 0x02,
  0x02, 0x44, 0x01, 0x00, 0x3b,
]);

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    // ── Resend webhook ──
    if (url.pathname === "/webhook" && request.method === "POST") {
      const body = await request.json().catch(() => null);
      if (!body) return new Response("Bad body", { status: 400 });

      const event = {
        type: body.type || "unknown",
        email: body.data?.email || body.email_id || "unknown",
        timestamp: Date.now(),
        payload: body,
      };

      // Store in KV: key = timestamp:email, value = event JSON
      const key = `${event.timestamp}:${event.email}`;
      await env.WEBHOOK_KV.put(key, JSON.stringify(event), {
        expirationTtl: 60 * 60 * 24 * 30, // 30 days
      });

      return new Response("OK", { status: 200 });
    }

    // ── Fetch events (for Python scripts) ──
    if (url.pathname === "/events" && request.method === "GET") {
      const since = parseInt(url.searchParams.get("since") || "0");
      const limit = parseInt(url.searchParams.get("limit") || "100");

      // List keys since timestamp
      const list = await env.WEBHOOK_KV.list({ prefix: `${since}:` });
      const keys = list.keys.slice(0, limit);

      const events = [];
      for (const k of keys) {
        const val = await env.WEBHOOK_KV.get(k.name);
        if (val) events.push(JSON.parse(val));
      }

      return new Response(JSON.stringify(events), {
        headers: { "Content-Type": "application/json" },
      });
    }

    // ── Tracking pixel ──
    if (url.pathname.startsWith("/track/open")) {
      const leadId = url.pathname.split("/").pop() || url.searchParams.get("e");

      if (leadId) {
        const event = {
          type: "open",
          email: leadId,
          timestamp: Date.now(),
          source: "pixel",
        };
        const key = `${event.timestamp}:pixel:${leadId}`;
        await env.WEBHOOK_KV.put(key, JSON.stringify(event), {
          expirationTtl: 60 * 60 * 24 * 30,
        });
      }

      return new Response(TRACKING_GIF, {
        headers: {
          "Content-Type": "image/gif",
          "Cache-Control": "no-store",
        },
      });
    }

    // ── Health ──
    if (url.pathname === "/health") {
      return new Response(JSON.stringify({ status: "ok", ts: Date.now() }), {
        headers: { "Content-Type": "application/json" },
      });
    }

    return new Response("Not found", { status: 404 });
  },
};
