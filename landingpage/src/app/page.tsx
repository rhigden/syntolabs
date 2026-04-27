"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import Image from "next/image";
import {
  ScrollReveal,
  SpringCard,
  SpringButton,
} from "@/components/spring-animations";
import { GradientOrb } from "@/components/gradient-orb";
import { ParticleCanvas } from "@/components/particle-bg";
import { MagneticButton } from "@/components/magnetic-button";
import { Tab, TabPanel, TabPanels } from "@headlessui/react";

const HeroBackground = dynamic(
  () => import("@/components/hero-background").then((mod) => mod.HeroBackground),
  { ssr: false }
);
import { FloatingCTA } from "@/components/floating-cta";
import { CalProvider, openCalModal, getCalLink } from "@/components/cal-provider";
import { BookingProvider } from "@/context/booking-context";
import { BookingToasts } from "@/components/booking-toasts";
import {
  Disclosure,
  DisclosureButton,
  DisclosurePanel,
} from "@headlessui/react";
import { CheckIcon, ChevronDownIcon } from "@heroicons/react/24/outline";
import { PricingCard } from "@/components/pricing-card";

export default function Home() {
  const faqSchema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    "mainEntity": [
      {
        "@type": "Question",
        "name": "You have no clients yet. Why should I trust this?",
        "acceptedAnswer": {
          "@type": "Answer",
          "text": "Fair question. The guarantee is simple: a 30-day full refund and a 47-second response SLA — if I can't deliver, you pay nothing. That shifts the risk to me, not you. The system works; I stand behind it."
        }
      },
      {
        "@type": "Question",
        "name": "How is this different from a chatbot on my website?",
        "acceptedAnswer": {
          "@type": "Answer",
          "text": "A chatbot waits for someone to click it. The Outbound Engine fires the moment a lead comes in — through your form, your ad, your landing page. It doesn't just answer questions, it qualifies leads and moves them toward a booked call. Think of it less like a chatbot and more like a fast, consistent sales rep who never sleeps and never misses a lead."
        }
      },
      {
        "@type": "Question",
        "name": "What does the $1,997/month cover?",
        "acceptedAnswer": {
          "@type": "Answer",
          "text": "Weekly performance reviews, response optimization based on real conversation data, and direct access to me. As your lead volume grows or you add new channels, I update and expand the system. The monthly retainer is what keeps the engine improving instead of just running."
        }
      },
      {
        "@type": "Question",
        "name": "What if I already have a CRM or lead management system?",
        "acceptedAnswer": {
          "@type": "Answer",
          "text": "Good — the Outbound Engine is built to plug into your existing stack, not replace it. It connects with tools like HubSpot, Salesforce, Pipedrive, Go High Level, and most major form tools. During the build, we map out your current setup and make sure the handoff from AI response to your CRM is clean."
        }
      },
      {
        "@type": "Question",
        "name": "How long does setup actually take?",
        "acceptedAnswer": {
          "@type": "Answer",
          "text": "48 hours from start to go-live in most cases. Day 1 is a 60-minute working session where we map your lead sources and build your response playbook. Day 2, the system is built and tested. By end of day, the first lead that comes in gets a <60-second response. More complex setups can take up to a week — I'll tell you upfront if that's the case."
        }
      },
      {
        "@type": "Question",
        "name": "Can I cancel the monthly retainer?",
        "acceptedAnswer": {
          "@type": "Answer",
          "text": "Yes. Month-to-month, no contracts, cancel anytime. If you cancel, the system stays in your stack — you keep everything we built. I don't hold your automation hostage."
        }
      }
    ]
  };

  const organizationSchema = {
    "@context": "https://schema.org",
    "@type": "Organization",
    "name": "Synto Labs",
    "url": "https://syntolabs.xyz",
    "email": "team@syntolabs.xyz",
    "sameAs": ["https://twitter.com/syntolabs"]
  };

  return (
    <CalProvider>
      <BookingProvider>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(faqSchema) }}
        />
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(organizationSchema) }}
        />
        <div className="min-h-screen bg-[#0a0a0a] text-[#fafafa]">
          {/* Global animated background */}
          <div className="fixed inset-0 z-0">
            <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_20%_20%,rgba(34,197,94,0.02)_0%,transparent_50%)]" />
            <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_80%_80%,rgba(34,197,94,0.015)_0%,transparent_50%)]" />
            <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_50%_50%,rgba(74,222,128,0.01)_0%,transparent_70%)]" />
            <div className="absolute inset-0 opacity-20 mix-blend-overlay bg-[url('data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI0IiBoZWlnaHQ9IjQiPgo8cmVjdCB3aWR0aD0iNCIgaGVpZ2h0PSI0IiBmaWxsPSIjZmZmIi8+CjxyZWN0IHdpZHRoPSIxIiBoZWlnaHQ9IjEiIGZpbGw9IiMwMDAiLz4KPHJlY3QgeD0iMiIgeT0iMiIgd2lkdGg9IjEiIGhlaWdodD0iMSIgZmlsbD0iIzAwMCIvPgo8L3N2Zz4=')]" />
          </div>

          {/* Content */}
          <div className="relative z-10">
            {/* Navigation */}
            <nav className="fixed top-6 left-1/2 z-50 -translate-x-1/2">
              <div className="flex items-center gap-4 rounded-full border border-white/10 bg-black/50 px-5 py-2.5 backdrop-blur-xl">
                <Link href="/" className="flex items-center gap-2.5 opacity-80 hover:opacity-100 transition-opacity">
                  <Image src="/logo.svg" alt="Syntolabs" width={20} height={20} />
                  <span className="text-sm font-medium">SYNTOLABS</span>
                </Link>
                <MagneticButton
                  onClick={() => openCalModal(getCalLink("discovery"))}
                  className="btn-primary !py-2 !px-4 !text-sm"
                >
                  Book a Free Lead Response Diagnostic
                </MagneticButton>
              </div>
            </nav>

            {/* Hero */}
            <section className="relative flex h-screen items-center justify-center overflow-hidden">
              <HeroBackground />
              <GradientOrb />
              <ParticleCanvas />

              <div className="relative z-10 mx-auto max-w-3xl px-6 text-center">
                <p className="mb-4 text-xs font-medium uppercase tracking-widest text-green-400/70 animate-fade-in" style={{ animationDelay: "0.1s" }}>
                  AI LEAD RESPONSE FOR MARKETING AGENCIES
                </p>
                <h1 className="mb-6 text-3xl md:text-5xl font-semibold tracking-tight text-white leading-snug animate-fade-in">
                  Stop losing good leads just because you responded too slowly.
                </h1>

                <p className="mx-auto mb-10 max-w-xl text-lg leading-relaxed text-neutral-400 animate-fade-in" style={{ animationDelay: "0.2s" }}>
                  The Outbound Engine responds to every inbound lead in 47 seconds — 24 hours a day, 7 days a week. Built for your business in 48 hours.
                </p>

                <div className="flex flex-col items-center justify-center gap-4 sm:flex-row">
                  <MagneticButton
                    onClick={() => {
                      document.getElementById("solution")?.scrollIntoView({ behavior: "smooth" });
                    }}
                    className="btn-secondary"
                  >
                    See How the Outbound Engine Works
                  </MagneticButton>
                  <MagneticButton
                    onClick={() => openCalModal(getCalLink("discovery"))}
                    className="btn-primary"
                  >
                    Book a Free Lead Response Diagnostic
                  </MagneticButton>
                </div>

                <p className="mt-8 text-sm text-neutral-500">
                  Responds in 47 seconds · Built in 48 hours · 30-day full refund if response time exceeds 47 seconds
                </p>
              </div>
            </section>

            {/* Problem Section */}
            <section id="problem" className="py-24 border-t border-white/5">
              <div className="mx-auto max-w-3xl px-6">
                <p className="mb-3 text-center text-xs font-medium uppercase tracking-widest text-green-400/70">THE PROBLEM</p>
                <h2 className="mb-12 text-center text-3xl font-semibold leading-tight">
                  The lead response gap is costing you clients<br />you&apos;ve already paid to acquire.
                </h2>

                <div className="space-y-6 text-neutral-300">
                  <p>
                    The average B2B business takes <span className="text-white font-semibold">47 hours</span> to respond to a new lead — if they respond at all. Most agencies are drowning in leads while the qualified ones slip through the cracks.
                  </p>
                  <p>
                    The average buyer expects a response in under <span className="text-white font-semibold">10 minutes</span>.
                  </p>
                  <p>
                    That gap isn&apos;t a minor inconvenience. It&apos;s the reason your pipeline stalls.
                  </p>
                  <p>
                    Research from MIT and InsideSales.com tracked 1.25 million leads.{" "}
                    <span className="text-white font-semibold">You&apos;re 21x more likely to qualify a lead if you respond within 5 minutes versus 30 minutes.</span>
                  </p>
                  <p>
                    <span className="text-white font-semibold">78% of buyers go with the first company that contacts them.</span>{" "}
                    Not the best pitch. Not the cheapest price. The first response.
                  </p>
                  <p className="pt-2 text-neutral-500">
                    The problem isn&apos;t your offer. It&apos;s your response time.
                  </p>
                </div>

                <div className="mt-16 grid grid-cols-1 gap-6 md:grid-cols-3 text-center">
                  <ScrollReveal delay={0}>
                    <div className="card">
                      <div className="text-4xl font-bold text-green-400 mb-2">47 hrs</div>
                      <div className="text-sm text-neutral-400">average B2B lead<br />response time</div>
                      <div className="mt-2 text-xs text-neutral-600">Drift / InsideSales.com</div>
                    </div>
                  </ScrollReveal>
                  <ScrollReveal delay={0.1}>
                    <div className="card">
                      <div className="text-4xl font-bold text-green-400 mb-2">21x</div>
                      <div className="text-sm text-neutral-400">more likely to qualify<br />when responding &lt; 5 min</div>
                      <div className="mt-2 text-xs text-neutral-600">MIT Lead Response<br />Management Study</div>
                    </div>
                  </ScrollReveal>
                  <ScrollReveal delay={0.2}>
                    <div className="card">
                      <div className="text-4xl font-bold text-green-400 mb-2">&lt; 60 sec</div>
                      <div className="text-sm text-neutral-400">how fast the<br />Outbound Engine responds</div>
                      <div className="mt-2 text-xs text-neutral-600">Synto Labs<br />product spec</div>
                    </div>
                  </ScrollReveal>
                </div>
              </div>
            </section>

            {/* Solution Section */}
            <section id="solution" className="py-24 border-t border-white/5 scroll-mt-24">
              <div className="mx-auto max-w-3xl px-6">
                <p className="mb-3 text-center text-xs font-medium uppercase tracking-widest text-green-400/70">THE SOLUTION</p>
                <h2 className="mb-4 text-center text-3xl font-semibold">Introducing the Outbound Engine</h2>
                <p className="mb-8 text-center text-lg text-neutral-400 max-w-xl mx-auto">
                  An AI system built for your business that responds to every inbound lead in 47 seconds — no matter when they reach out.
                </p>
                <p className="mb-16 text-center text-neutral-300 max-w-2xl mx-auto">
                  When a lead fills out your contact form, books a call, clicks a paid ad, or sends an inquiry — the Outbound Engine fires back within 47 seconds. It qualifies them, answers basic questions, and books a discovery call, all before your team sits down at their desk.
                </p>

                {/* How It Works — 4 Steps */}
                <div className="mb-16 space-y-8">
                  {[
                    {
                      step: "01",
                      title: "Connect your lead sources",
                      body: "Point the Outbound Engine at wherever leads come in — your website form, paid ads, landing pages, or CRM. Setup takes under a day.",
                    },
                    {
                      step: "02",
                      title: "We build your response playbook",
                      body: "Together, we map your lead types, qualifying questions, and next steps. Then we write the AI logic that handles each scenario — your voice, your offer, your rules.",
                    },
                    {
                      step: "03",
                      title: "Go live in 48 hours",
                      body: "Your Outbound Engine is built, tested, and running within 48 hours of starting. The first time a lead comes in after that, it responds — in 47 seconds or less — around the clock.",
                    },
                    {
                      step: "04",
                      title: "You review, we optimize",
                      body: "Every week, you see what's working. We tune the system based on real conversation data. You stay in control of what it says and does.",
                    },
                  ].map((item) => (
                    <ScrollReveal key={item.step} delay={0.05}>
                      <div className="flex gap-6">
                        <div className="flex-shrink-0 w-12 h-12 rounded-full border border-green-400/30 flex items-center justify-center">
                          <span className="text-sm font-mono text-green-400">{item.step}</span>
                        </div>
                        <div className="pt-2">
                          <h3 className="mb-1 font-semibold text-lg">{item.title}</h3>
                          <p className="text-sm text-neutral-400">{item.body}</p>
                        </div>
                      </div>
                    </ScrollReveal>
                  ))}
                </div>

                {/* Feature callouts */}
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  {[
                    { title: "Responds in 47 seconds", body: "Before your competitor has even seen the notification." },
                    { title: "Works at 3 AM", body: "Leads come in on weekends. On holidays. After hours. Now someone's always there." },
                    { title: "Qualifies before you talk", body: "You get on calls with people who already know what they want. No more 30-minute calls with the wrong fit." },
                    { title: "You own everything", body: "The system lives in your stack. No vendor lock-in. If you stop working with us, it keeps running." },
                  ].map((f) => (
                    <SpringCard key={f.title} className="card">
                      <h3 className="mb-1 font-medium text-green-400">{f.title}</h3>
                      <p className="text-sm text-neutral-400">{f.body}</p>
                    </SpringCard>
                  ))}
                </div>
              </div>
            </section>

            {/* How We Work Together — Tabs */}
            <section id="how-we-work" className="py-24 border-t border-white/5">
              <div className="mx-auto max-w-3xl px-6">
                <p className="mb-3 text-center text-xs font-medium uppercase tracking-widest text-green-400/70">HOW WE WORK</p>
                <h2 className="mb-12 text-center text-3xl font-semibold">
                  Three ways to work together.
                </h2>

                <Tab.Group>
                  <TabPanels>
                    {/* Tab 1 — Outbound Engine */}
                    <TabPanel className="outline-none">
                      <div className="card max-w-xl mx-auto">
                        <div className="mb-4 text-xs font-medium uppercase tracking-widest text-green-400/70">OUTBOUND ENGINE</div>
                        <h3 className="mb-4 text-xl font-semibold">
                          Start here. Respond to every lead in 47 seconds.
                        </h3>
                        <p className="mb-6 text-sm text-neutral-400">
                          The Outbound Engine is the fastest way to see what AI automation does for your business. One system. One clear outcome: no lead goes unanswered.
                        </p>
                        <ul className="mb-6 space-y-2">
                          {[
                            "Responds to every inbound inquiry in 47 seconds",
                            "Qualifies leads and books calls automatically",
                            "Works across your existing forms, ads, and landing pages",
                            "Built and live in 48 hours",
                            "30-day full refund if response time isn't under 47 seconds",
                          ].map((item) => (
                            <li key={item} className="flex items-start gap-3 text-sm text-neutral-300">
                              <CheckIcon className="h-5 w-5 flex-shrink-0 text-green-400 mt-0.5" />
                              {item}
                            </li>
                          ))}
                        </ul>
                        <p className="mb-6 text-sm text-neutral-500">
                          Starts at <span className="text-white font-semibold">$1,997/month</span>, no build fee. Or <span className="text-white font-semibold">$997</span> for a 30-day pilot to prove it out first.
                        </p>
                        <MagneticButton
                          onClick={() => openCalModal(getCalLink("discovery"))}
                          className="btn-primary w-full"
                        >
                          book my free lead response diagnostic
                        </MagneticButton>
                      </div>
                    </TabPanel>

                    {/* Tab 2 — Custom AI Builds */}
                    <TabPanel className="outline-none">
                      <div className="card max-w-xl mx-auto">
                        <div className="mb-4 text-xs font-medium uppercase tracking-widest text-green-400/70">CUSTOM AI BUILDS</div>
                        <h3 className="mb-4 text-xl font-semibold">
                          Got a specific workflow eating hours? We&apos;ll automate it.
                        </h3>
                        <p className="mb-4 text-sm text-neutral-400">
                          If you have a manual process your team does every week — data entry, report generation, lead research, client onboarding — we can probably automate most of it. We scope it, build it, and hand it off to you.
                        </p>
                        <p className="mb-4 text-sm font-medium text-neutral-300">What this looks like in practice:</p>
                        <ul className="mb-6 space-y-2">
                          {[
                            "Proposal generation from a CRM entry",
                            "Client reporting across multiple ad platforms, automated",
                            "Lead research and enrichment pipelines",
                            "Internal approval and notification workflows",
                          ].map((item) => (
                            <li key={item} className="flex items-start gap-3 text-sm text-neutral-300">
                              <CheckIcon className="h-5 w-5 flex-shrink-0 text-green-400 mt-0.5" />
                              {item}
                            </li>
                          ))}
                        </ul>
                        <p className="mb-6 text-sm text-neutral-400">
                          We start with a free 20-minute audit call. If we find real automation opportunities, we scope a project and quote a fixed price. No retainer required.
                        </p>
                        <MagneticButton
                          onClick={() => openCalModal(getCalLink("discovery"))}
                          className="btn-secondary w-full"
                        >
                          Book a Free Ops Audit
                        </MagneticButton>
                      </div>
                    </TabPanel>

                    {/* Tab 3 — Partnerships */}
                    <TabPanel className="outline-none">
                      <div className="card max-w-xl mx-auto">
                        <div className="mb-4 text-xs font-medium uppercase tracking-widest text-green-400/70">PARTNERSHIPS / CO-BUILDS</div>
                        <h3 className="mb-4 text-xl font-semibold">
                          Building something AI-powered? Let&apos;s talk.
                        </h3>
                        <p className="mb-4 text-sm text-neutral-400">
                          If you&apos;re an agency, consultant, or founder building a product or service that needs AI infrastructure — we&apos;re open to co-build arrangements. We contribute the technical build; you bring the market access, distribution, or industry expertise.
                        </p>
                        <p className="mb-6 text-sm text-neutral-400">
                          This isn&apos;t for everyone. But if you&apos;re already deep in a market and need an AI builder to move fast, reach out.
                        </p>
                        <MagneticButton
                          onClick={() => openCalModal(getCalLink("discovery"))}
                          className="btn-secondary w-full"
                        >
                          Tell Me About Your Project
                        </MagneticButton>
                      </div>
                    </TabPanel>
                  </TabPanels>

                  <Tab.List className="mt-8 flex items-center justify-center gap-2">
                    {[
                      { label: "Outbound Engine" },
                      { label: "Custom AI Builds" },
                      { label: "Co-Builds" },
                    ].map((tab) => (
                      <Tab
                      key={tab.label}
                      className={({ selected }: { selected: boolean }) =>
                        `rounded-full px-4 py-2 text-sm font-medium transition-all outline-none ${
                          selected
                            ? "bg-green-400 text-black"
                            : "bg-neutral-900 text-neutral-400 hover:bg-neutral-800 hover:text-white"
                        }`
                      }
                    >
                      {tab.label}
                    </Tab>
                  ))}
                  </Tab.List>
                </Tab.Group>
              </div>
            </section>

            {/* Pricing Section */}
            <section id="pricing" className="py-24 border-t border-white/5">
              <div className="mx-auto max-w-4xl px-6">
                <p className="mb-3 text-center text-xs font-medium uppercase tracking-widest text-green-400/70">PRICING</p>
                <h2 className="mb-4 text-center text-3xl font-semibold">Simple pricing. No surprises.</h2>
                <p className="mb-12 text-center text-neutral-400 max-w-xl mx-auto">
                  Month-to-month. No build fee. Cancel anytime. The 47-second guarantee removes all risk.
                </p>

                <div className="grid grid-cols-1 gap-8 md:grid-cols-2 md:items-start">
                  {/* Tier 1 — Pilot */}
                  <PricingCard
                    name="30-Day Pilot"
                    price="$997"
                    description="Full system, 30 days. See real results before committing."
                    features={[
                      "Full Outbound Engine, configured for your business",
                      "AI reply classifier + follow-up sequence",
                      "47-second response time guarantee",
                      "30-day metrics report",
                      "Credited toward Build + Run if you convert",
                    ]}
                    ctaText="Start with the Pilot"
                  />

                  {/* Tier 2 — Build + Run (highlighted) */}
                  <PricingCard
                    name="Build + Run"
                    price="$1,997/mo"
                    description="Everything from the pilot, plus ongoing management and direct access."
                    features={[
                      "Everything in the Pilot, plus:",
                      "Weekly performance reviews",
                      "Response optimization based on real conversation data",
                      "New lead source integrations as you grow",
                      "Direct access to Rhigden for questions and changes",
                      "Cancel anytime — you keep the system",
                    ]}
                    highlighted
                    badge="Recommended"
                    ctaText="Book a Lead Response Diagnostic"
                  />
                </div>

                {/* Enterprise row */}
                <div className="mt-8 card max-w-2xl mx-auto border border-dashed border-neutral-700">
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="text-xs font-medium uppercase tracking-widest text-neutral-500 mb-1">Custom Builds & Integrations</div>
                      <div className="text-xl font-semibold">Let&apos;s talk</div>
                      <div className="text-sm text-neutral-400 mt-1">
                        Multiple systems, custom integrations, or workflows that don&apos;t fit a standard build.
                      </div>
                    </div>
                    <MagneticButton
                      onClick={() => openCalModal(getCalLink("discovery"))}
                      className="btn-secondary flex-shrink-0 ml-4"
                    >
                      Tell Us What You&apos;re Building
                    </MagneticButton>
                  </div>
                </div>

                {/* Guarantee block */}
                <div className="mt-12 card max-w-xl mx-auto border-green-400/20 bg-green-400/5">
                  <div className="text-center">
                    <div className="text-lg font-semibold text-green-400 mb-2">30-day full refund guarantee</div>
                    <p className="text-sm text-neutral-400">
                      If your average lead response time isn&apos;t under 47 seconds after 30 days, you get every dollar back. No questions. No catch.
                    </p>
                  </div>
                </div>
              </div>
            </section>

            {/* Founder Section */}
            <section className="py-24 border-t border-white/5">
              <div className="mx-auto max-w-2xl px-6">
                <p className="mb-3 text-center text-xs font-medium uppercase tracking-widest text-green-400/70">WHO&apos;S BUILDING THIS</p>
                <h2 className="mb-8 text-center text-3xl font-semibold">Rhigden Sherpa</h2>
                <div className="card">
                  <p className="mb-4 text-neutral-300">
                    I&apos;m Rhigden Sherpa — a builder, not a salesperson. I&apos;m based in Toronto and I&apos;ve spent years building automations and AI systems for companies that couldn&apos;t afford the complexity of big agency engagements.
                  </p>
                  <p className="mb-4 text-neutral-300">
                    I started Synto Labs because I kept seeing the same problem: businesses losing leads they&apos;d already paid to acquire, just because no one responded fast enough. The Outbound Engine is the first thing I built to fix that — and I only work with companies where I&apos;m confident it&apos;ll actually move the needle.
                  </p>
                  <p className="text-neutral-300">
                    If you&apos;re not sure whether it&apos;s right for you, book a call. I&apos;ll tell you honestly if it is or isn&apos;t.
                  </p>
                  <p className="mt-6 text-neutral-500 text-sm">— Rhigden</p>
                </div>
              </div>
            </section>

            {/* FAQ */}
            <section className="py-24 border-t border-white/5">
              <div className="mx-auto max-w-2xl px-6">
                <p className="mb-3 text-center text-xs font-medium uppercase tracking-widest text-green-400/70">FAQs</p>
                <h2 className="mb-10 text-center text-3xl font-semibold">Questions you probably have</h2>

                <div className="space-y-2">
                  <Disclosure>
                    {({ open }) => (
                      <>
                        <DisclosureButton className="flex w-full items-center justify-between rounded-xl bg-neutral-900/50 px-5 py-4 text-left transition-colors hover:bg-neutral-900">
                          <span className="font-medium">You have no clients yet. Why should I trust this?</span>
                          <ChevronDownIcon className={`h-5 w-5 transition-transform ${open ? "rotate-180" : ""}`} />
                        </DisclosureButton>
                        <DisclosurePanel className="px-5 py-4 text-neutral-400">
                          Fair question. I don&apos;t have a client roster to show you yet — I&apos;m not going to pretend otherwise. What I do have: a functioning system, a 30-day full refund guarantee, and 48-hour delivery. If your average lead response time isn't under 47 seconds after 30 days, you get every dollar back. That&apos;s the only way I know how to earn trust at this stage — by making the risk mine, not yours.
                        </DisclosurePanel>
                      </>
                    )}
                  </Disclosure>

                  <Disclosure>
                    {({ open }) => (
                      <>
                        <DisclosureButton className="flex w-full items-center justify-between rounded-xl bg-neutral-900/50 px-5 py-4 text-left transition-colors hover:bg-neutral-900">
                          <span className="font-medium">How is this different from a chatbot on my website?</span>
                          <ChevronDownIcon className={`h-5 w-5 transition-transform ${open ? "rotate-180" : ""}`} />
                        </DisclosureButton>
                        <DisclosurePanel className="px-5 py-4 text-neutral-400">
                          A chatbot waits for someone to click it. The Outbound Engine fires the moment a lead comes in — through your form, your ad, your landing page. It doesn&apos;t just answer questions, it qualifies leads and moves them toward a booked call. Think of it less like a chatbot and more like a fast, consistent sales rep who never sleeps and never misses a lead.
                        </DisclosurePanel>
                      </>
                    )}
                  </Disclosure>

                  <Disclosure>
                    {({ open }) => (
                      <>
                        <DisclosureButton className="flex w-full items-center justify-between rounded-xl bg-neutral-900/50 px-5 py-4 text-left transition-colors hover:bg-neutral-900">
                          <span className="font-medium">What does the $1,997/month cover?</span>
                          <ChevronDownIcon className={`h-5 w-5 transition-transform ${open ? "rotate-180" : ""}`} />
                        </DisclosureButton>
                        <DisclosurePanel className="px-5 py-4 text-neutral-400">
                          Weekly performance reviews, response optimization based on real conversation data, and direct access to me. As your lead volume grows or you add new channels, I update and expand the system. The monthly retainer is what keeps the engine improving instead of just running.
                        </DisclosurePanel>
                      </>
                    )}
                  </Disclosure>

                  <Disclosure>
                    {({ open }) => (
                      <>
                        <DisclosureButton className="flex w-full items-center justify-between rounded-xl bg-neutral-900/50 px-5 py-4 text-left transition-colors hover:bg-neutral-900">
                          <span className="font-medium">What if I already have a CRM or lead management system?</span>
                          <ChevronDownIcon className={`h-5 w-5 transition-transform ${open ? "rotate-180" : ""}`} />
                        </DisclosureButton>
                        <DisclosurePanel className="px-5 py-4 text-neutral-400">
                          Good — the Outbound Engine is built to plug into your existing stack, not replace it. It connects with tools like HubSpot, Salesforce, Pipedrive, Go High Level, and most major form tools. During the build, we map out your current setup and make sure the handoff from AI response to your CRM is clean.
                        </DisclosurePanel>
                      </>
                    )}
                  </Disclosure>

                  <Disclosure>
                    {({ open }) => (
                      <>
                        <DisclosureButton className="flex w-full items-center justify-between rounded-xl bg-neutral-900/50 px-5 py-4 text-left transition-colors hover:bg-neutral-900">
                          <span className="font-medium">How long does setup actually take?</span>
                          <ChevronDownIcon className={`h-5 w-5 transition-transform ${open ? "rotate-180" : ""}`} />
                        </DisclosureButton>
                        <DisclosurePanel className="px-5 py-4 text-neutral-400">
                          48 hours from start to go-live in most cases. Day 1 is a 60-minute working session where we map your lead sources and build your response playbook. Day 2, the system is built and tested. By end of day, the first lead that comes in gets a &lt;60-second response. More complex setups can take up to a week — I&apos;ll tell you upfront if that&apos;s the case.
                        </DisclosurePanel>
                      </>
                    )}
                  </Disclosure>

                  <Disclosure>
                    {({ open }) => (
                      <>
                        <DisclosureButton className="flex w-full items-center justify-between rounded-xl bg-neutral-900/50 px-5 py-4 text-left transition-colors hover:bg-neutral-900">
                          <span className="font-medium">Can I cancel the monthly retainer?</span>
                          <ChevronDownIcon className={`h-5 w-5 transition-transform ${open ? "rotate-180" : ""}`} />
                        </DisclosureButton>
                        <DisclosurePanel className="px-5 py-4 text-neutral-400">
                          Yes. Month-to-month, no contracts, cancel anytime. If you cancel, the system stays in your stack — you keep everything we built. I don&apos;t hold your automation hostage.
                        </DisclosurePanel>
                      </>
                    )}
                  </Disclosure>
                </div>
              </div>
            </section>

            {/* Final CTA */}
            <section id="apply" className="py-24 border-t border-white/5">
              <div className="mx-auto max-w-2xl px-6 text-center">
                <p className="mb-3 text-xs font-medium uppercase tracking-widest text-green-400/70">START HERE</p>
                <h2 className="mb-3 text-4xl font-semibold">
                  Your next lead is coming in tonight.
                </h2>
                <p className="mb-4 text-neutral-400">
                  The Outbound Engine responds in 47 seconds.
                </p>
                <p className="mb-10 text-neutral-400">
                  If you respond tomorrow morning, you&apos;re probably third.
                </p>
                <p className="mb-10 text-neutral-500">
                  The call is free, takes 20 minutes, and I&apos;ll tell you honestly whether this is a fit for your business.
                </p>

                <div className="flex flex-col justify-center gap-3 sm:flex-row">
                  <SpringButton
                    onClick={() => openCalModal(getCalLink("discovery"))}
                    className="btn-primary"
                  >
                    Book My Free Lead Response Diagnostic
                  </SpringButton>
                </div>

                <p className="mt-8 text-sm text-neutral-500">
                  <a href="mailto:team@syntolabs.xyz" className="hover:text-white transition-colors">
                    team@syntolabs.xyz
                  </a>
                </p>
              </div>
            </section>

            {/* Footer */}
            <footer className="border-t border-white/5 py-10">
              <div className="mx-auto max-w-6xl px-6">
                <div className="flex flex-col items-center justify-between gap-4 sm:flex-row">
                  <Link href="/" className="flex items-center gap-2 opacity-70 hover:opacity-100 transition-opacity">
                    <Image src="/logo.svg" alt="Syntolabs" width={18} height={18} />
                    <span className="text-sm">SYNTOLABS</span>
                  </Link>
                  <p className="text-sm text-neutral-500">© 2026</p>
                </div>
              </div>
            </footer>

            <FloatingCTA />
          </div>
        </div>
        <BookingToasts />
      </BookingProvider>
    </CalProvider>
  );
}
