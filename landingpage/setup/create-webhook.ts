import { Resend } from "resend";

const resend = new Resend(process.env.RESEND_API_KEY);

async function createWebhook() {
  const { data, error } = await resend.webhooks.create({
    endpoint: "https://syntolabs.xyz/api/webhooks/resend",
    events: ["email.received"],
  });

  if (error) {
    console.error("[Resend] Error creating webhook:", error);
    process.exit(1);
  }

  console.log("[Resend] Webhook created successfully!");
  console.log("Webhook ID:", data?.id);
  console.log("Signing Secret:", data?.signing_secret);
}

createWebhook();
