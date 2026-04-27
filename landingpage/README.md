---
title: Synto Labs Landing Page
date: 2026-04-02
tags:
  - landing-page
  - nextjs
  - syntolabs
aliases:
  - Landing Page
  - Synto Labs Website
---

# Synto Labs Landing Page

Synto Labs agency website built with Next.js 16 and Tailwind CSS v4.

## Features

- Next.js 16 with App Router
- Tailwind CSS v4
- Cal.com booking integration
- AgentMail contact forms
- Responsive design
- SEO optimized
- Dark theme

## Development

> [!tip] Quick Start
> Run `bun install` first, then `bun run dev` to start the development server.

```bash
# Install dependencies
bun install

# Start development server
bun run dev

# Build for production
bun run build

# Run linter
bun run lint
```

## Project Structure

```
src/
├── app/              # Next.js App Router pages
├── components/       # React components
├── lib/              # Utility functions
├── hooks/            # Custom React hooks
├── context/          # React context providers
└── types/            # TypeScript type definitions
```

## Key Integrations

### Cal.com

Booking system with 4 event types:

- Discovery Call (15 min)
- Sales Call (30 min)
- Product Consult (60 min)
- Partner Up (45 min)

### AgentMail

Contact form handling with webhook support.

## Deployment

```bash
# Deploy to production
vercel --prod
```

## Environment Variables

> [!warning] Required Variables
> These must be set in the Vercel dashboard before deployment.

- `NEXT_PUBLIC_CAL_LINK_DISCOVERY`
- `NEXT_PUBLIC_CAL_LINK_SALES_CALL`
- `NEXT_PUBLIC_CAL_LINK_PRODUCT_CONSULT`
- `NEXT_PUBLIC_CAL_LINK_PARTNER_UP`
- `CAL_API_KEY`

See `.env.example` for full list.

## Documentation

- [[Cal.com Setup Guide|Cal.com Setup Guide]]
- [Code Style Guidelines](../AGENTS.md)
