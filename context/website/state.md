# Website — Landing Page State

Next.js site for Syntolabs at `landingpage/`.

## Tech Stack

- Next.js 15+ (App Router)
- TypeScript
- Tailwind CSS
- Vercel deployment

## Commands

```bash
npm run dev          # Development server
npm run build        # Production build
npm run lint         # Lint
vercel               # Deploy to preview URL
vercel --prod        # Deploy to production
vercel env pull      # Pull environment variables from Vercel
```

## Environment Setup

```bash
cp .env.example .env.local
```

Required vars: `NEXT_PUBLIC_*` variables (check `.env.example`).

## Key Files

```
src/app/            # Next.js App Router pages
src/components/     # React components
src/lib/            # Utilities and helpers
public/             # Static assets
docs/               # Page-specific documentation
```

## Domain

syntolabs.com — hosted via Vercel
