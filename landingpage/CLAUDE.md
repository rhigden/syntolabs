---
title: Landing Page
date: 2026-04-03
tags:
  - landingpage
  - website
  - nextjs
aliases:
  - Landing Page Workspace
  - Website
---

# CLAUDE.md — landing-page/

Next.js landing page for Syntolabs.

## What's here

```
src/app/            # Next.js App Router pages
src/components/     # React components
src/lib/            # Utilities and helpers
public/             # Static assets
docs/               # Page-specific documentation
```

## Environment Setup

```bash
cp .env.example .env.local  # Copy required environment variables
```

Required vars: `NEXT_PUBLIC_*` variables (check `.env.example` for full list).

## Commands

```bash
bun dev          # Development server
bun build        # Production build
bun lint         # Lint
vercel               # Deploy to preview URL
vercel --prod        # Deploy to production
vercel env pull      # Pull environment variables from Vercel
```

## Tech Stack

- Next.js 16 (App Router)
- TypeScript
- Tailwind CSS
- Vercel deployment

## Skills

Relevant skills: seo-audit, programmatic-seo, ai-seo