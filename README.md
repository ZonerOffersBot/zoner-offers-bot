# MILAP — Har Zaroorat Ka Sahi Saathi

A simple, mobile-first local-services discovery website. Initial pilot: Meerut.

## Current foundation
- Responsive homepage and service categories
- Separate Customer / Service Provider email-password signup and login UI
- Supabase Auth integration
- Provider listing search (once Supabase is configured)
- Initial Supabase schema with row-level security
- No booking, platform payment, commission, or mandatory subscription

## Run locally
1. Install Node.js 20.9+.
2. Copy `.env.example` to `.env.local`.
3. Create a Supabase project and add its Project URL and anon/publishable key.
4. Run `supabase/schema.sql` in the Supabase SQL Editor.
5. Run `npm install` then `npm run dev`.
6. Open http://localhost:3000.

## Deploy
Connect this repository to a Next.js-compatible host such as Cloudflare Pages (using the current Next.js/OpenNext deployment instructions) or another free-tier host. Set the two environment variables from `.env.example`.

## Important
- Never put a Supabase service-role key in browser code or a NEXT_PUBLIC variable.
- Email/password signup needs email confirmation settings configured in Supabase.
- Phone/SMS OTP is intentionally not enabled because reliable SMS usually has a per-message cost.
- Admin verification and moderation controls are not yet implemented. Do not treat a provider as verified unless an admin has checked their evidence.
- Messaging, reviews moderation, provider profile editing, and admin dashboard are planned next.
- Free hosting/database plans have quotas and may change; check current provider limits before launch.
