# KAAM SANGAM
**Tagline:** Har Zaroorat, Ek Jagah.  
Mobile-first local-services discovery platform starting in Meerut, India.

## Included in this foundation
- Responsive Hindi-first landing page, category cards and service/locality search.
- Separate Customer and Service Provider signup/login selection.
- Google OAuth button and callback flow (requires Supabase + Google provider configuration).
- Email/password signup and login.
- Supabase schema foundation with RLS and protection against self-changing account roles.
- Public contact fields are intended to be opt-in by providers.

## Business rules
- Free for customers and providers. No booking, platform payments, commission or mandatory subscription.
- Customers initiate contact; providers cannot approach customers unsolicited.
- Customers choose whether to share personal phone/location.
- Customer and provider negotiate labour, material and payment directly.
- Verification badge only after actual admin review. Admin review UI is not implemented yet.

## Setup
1. Use Node.js 20.9+ and create a Supabase project.
2. Copy .env.example to .env.local and set the Supabase Project URL and anon/publishable key.
3. Run supabase/schema.sql in the Supabase SQL Editor on a fresh project.
4. Enable Google provider in Supabase Authentication and add Google OAuth Client ID and Client Secret from Google Cloud Console.
5. Add Supabase Auth callback URL (https://YOUR_PROJECT.supabase.co/auth/v1/callback) to Google OAuth authorized redirect URIs.
6. In Supabase URL Configuration, add http://localhost:3000/auth/callback and your production site's /auth/callback to allowed redirect URLs.
7. Run npm install, npm run dev, then open http://localhost:3000.

## Environment
Only Supabase URL and public anon/publishable key belong in .env.local. Never expose the service-role key in browser code.

## Not yet implemented
Customer/provider dashboards, provider onboarding editor, real-time chat, image storage, saved-provider UI, admin verification/moderation panel, full review flow, abuse controls, legal pages, automated tests and production deployment. Not production-ready until these are built and tested.

## Deployment
Deploy to a Next.js-compatible host after build verification. Free-tier quotas and current adapter support must be checked. This repository update does not deploy a live website.
