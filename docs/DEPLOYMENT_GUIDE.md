# Cloud Deployment Guide (Render + Vercel)

## 1. Deploy Backend + PostgreSQL on Render
1. Push this repository to GitHub/GitLab.
2. In the [Render Dashboard](https://dashboard.render.com/), click **New → Blueprint** and select your repository. Render will automatically detect `render.yaml` and create:
   - **`agent-studio-db`** (Managed PostgreSQL)
   - **`agent-studio-api`** (FastAPI Web Service in `backend/`)
3. Set the required secret environment variables in Render (`agent-studio-api → Environment`):
   - `GEMINI_API_KEY`: your Google Gemini API key
   - `SECRETS_FERNET_KEY`: generate one via `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
   - `ALLOWED_ORIGINS`: your Vercel URL (e.g. `https://agent-studio.vercel.app`)
4. Once deployed, verify `https://<your-render-service>.onrender.com/health` returns `{"status": "ok", ...}`.

*(Optional)* After first boot, seed the B2B Sales Agent & demo CRM data by calling `POST /api/sales/seed` and `POST /api/sales/seed-agent` via `https://<your-render-service>.onrender.com/docs`.

---

## 2. Deploy Frontend on Vercel
1. In the [Vercel Dashboard](https://vercel.com/new), import the same repository.
2. Set **Root Directory** to `frontend`.
3. Add the environment variable:
   - `VITE_API_URL` = `https://<your-render-service>.onrender.com` *(no trailing slash)*
4. Click **Deploy**. `frontend/vercel.json` handles SPA routing for `/login`, `/agents/:id`, and `/chat/:slug`.
5. Copy your final Vercel URL back into Render's `ALLOWED_ORIGINS` env var so CORS allows requests from your deployed frontend.
