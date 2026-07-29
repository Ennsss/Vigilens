# VigiLens frontend

React 19 + Vite dashboard for VigiLens. See the [project README](../README.md)
for setup, and [`MODEL_CARD.md`](../MODEL_CARD.md) for what the detector does and
does not claim.

```bash
npm ci
npm run dev      # :5173, proxies /api and /processed to the backend on :5000
npm run build    # emits dist/, which the backend serves in production
npx eslint .
```

The dev server needs the backend running (`cd ../backend && python run_all.py`);
every route except `/login` requires a session.

## Layout

```
src/
  pages/        one component per route
  components/   dashboard cards, layout, settings widgets
  hooks/        useAuth — session context
  services/
    api.js      every backend call lives here
    videoUtils.js
```

## Two things to know

**Live video goes through the authenticated proxy.** `CamerasPage` points at the
relative path `/api/stream/<camera_id>`, which requires a session. Do not point
it at the relay on `:8080` — that has no authentication and is bound to loopback
precisely so it cannot be reached.

**`ProtectedRoute` is a convenience, not a security control.** It hides UI from
users without a session; the backend enforces access on every route. Never rely
on a client-side check to protect data.
