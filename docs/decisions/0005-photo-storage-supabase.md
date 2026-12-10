# 0005 — Public photos in Supabase Storage

Status: implemented, tested offline (not yet deployed)

## Problem
Product and profile photos were saved to `data/uploads/` on the machine running the app.
- That folder is git-ignored, so photos uploaded on the PC never reach Render.
- Render's free plan has an ephemeral disk: photos uploaded there are wiped at every restart, sleep or deploy.
- The PC and Render share one Supabase database, so product rows pointed to photos that existed on neither machine.

## Decision
- `listings/` and `avatars/` photos go to a public Supabase Storage bucket (`media`) when `CB_MEDIA_STORAGE=supabase`.
- The database keeps the same `/media/<folder>/<file>` links. `web/routes_media.py` serves the local file if present,
  otherwise redirects to the Supabase public URL, or shows a neutral "no photo" picture when the photo is lost.
- Upload uses Python's standard library (no new packages). The secret key stays on the server.
- Complaint photos are private and stay on local disk for now (next step: private bucket + owner-checked route).

## Limits
- Photos already wiped on Render cannot be recovered; farmers must upload them again.
- The old `/media` routes in `routes_public.py` are no longer reached and can be removed later.
- `routes_customer.py` and `routes_harvest.py` show the generic "photo cannot be used" message when storage is down.
