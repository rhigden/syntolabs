import { Resend } from "resend";

const resend = new Resend(process.env.RESEND_API_KEY);

async function listWebhooks() {
  const { data, error } = await resend.webhooks.list();

  if (error) {
    console.error("[Resend] Error listing webhooks:", error);
    process.exit(1);
  }

  console.log("[Resend] Webhooks:");
  console.log(JSON.stringify(data, null, 2));
}

listWebhooks();
