import type { Metadata } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";

const plusJakarta = Plus_Jakarta_Sans({
  variable: "--font-plus-jakarta",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

export const metadata: Metadata = {
  title: "Synto Labs — AI Automation for Agencies | Respond to Every Lead in Under 60 Seconds",
  description:
    "The Outbound Engine responds to every inbound lead in under 60 seconds, 24/7. Built for marketing agencies and B2B service teams. Live in 48 hours. 30-day full refund guaranteed.",
  openGraph: {
    title: "78% of buyers choose the first responder. Synto Labs makes sure that's you.",
    description:
      "The Outbound Engine by Synto Labs responds to every new lead in under 60 seconds. Built for agencies and B2B service teams. Live in 48 hours, guaranteed.",
  },
  icons: {
    icon: "/logo.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <head></head>
      <body
        className={`${plusJakarta.variable} antialiased`}
      >
        {children}
      </body>
    </html>
  );
}
