**English** | [العربية](DEPLOY.ar.md)

# Day 5: deploy FURSAH on Render

You will put two services on Render:
- **the backend**, a Docker web service;
- **the frontend**, a static site.

Deploy the backend first and check it on its own, then deploy the frontend. **Read the whole page first.** Keep each service's **Logs** page open while it deploys.

**Done when:** your frontend's `onrender.com` URL shows real search results from your backend, and that URL is written at the top of your project's README.

## Before you start

- **Your code is pushed to GitHub,** and Render can read the repository.
- **Your prepared data is committed.** Run `git ls-files data/prepared`: it must list your store. The Docker image copies `data/` from the repository, so a store that is not committed does not exist on Render. See [GUIDE §7](GUIDE.md#7-the-data-the-eval-and-tracing).
- **The libraries you use are in `backend/requirements.txt`.** The Dockerfile installs that file and nothing else.
- **The local checks pass.** Run the block checks from [GUIDE §5](GUIDE.md#5-the-blocks-one-by-one) and `python -m evals.run_eval` in `backend/`. In `frontend/`, run `npm run build` with `VITE_API_BASE_URL` set (your `frontend/.env` sets it). Render runs the same build and fails on the same errors.
- **You have your OpenRouter key and the model ID.** Settings live in the environment, never in the code or in git.
- **You know Render's free-tier limits** (they may change; check render.com/docs/free):
  - A free web service **sleeps after 15 minutes** without traffic. The first request after that is slow. The frontend shows a "takes longer than usual" note while it waits, and it waits up to 100 seconds.
  - Files the app writes to disk are **lost on every restart or deploy**.

Feedback on Render is slow, and some errors are silent. Run the checks locally first.

## Step 1: deploy the backend

In Render, create a new **Web Service** from your repository, with these settings:

| Setting | Value |
|---|---|
| Language / Runtime | `Docker` |
| Root Directory | `fursah-starter` (the folder that holds `Dockerfile`, `backend/` and `data/`). **Not** `fursah-starter/backend`: the Dockerfile needs the whole folder. |
| Dockerfile Path | `./Dockerfile` |
| Health Check Path | `/health` |
| Instance type | `Free` |

Then add these under **Environment**:

| Variable | Value |
|---|---|
| `OPENROUTER_API_KEY` | Your key from the bootcamp |
| `FURSAH_MODEL` | The model ID you use locally |
| `FURSAH_ALLOWED_ORIGINS` | Leave it for now. You set it in step 3. |

Render sets `PORT`, and the Dockerfile's last line binds to it. Don't set `FURSAH_PHOENIX_ENABLED=true` on Render: the deploy image doesn't include the tracing packages, so the app would crash at startup.

**Check:** the deploy log ends with `Your service is live`, and `https://<your-backend>.onrender.com/health` shows:

```json
{"status":"ok","service":"fursah-api"}
```

Then open `https://<your-backend>.onrender.com/ready`. It must also return 200. If it returns 503, read its `checks`: your app is running but a part of it is not ready. `storage` is your repository, and `application` is your `application_is_ready`.

## Step 2: deploy the frontend

Create a new **Static Site** from the same repository:

| Setting | Value |
|---|---|
| Root Directory | `fursah-starter`. **Not** `fursah-starter/frontend`: the frontend reads files from `data/`. |
| Build Command | `cd frontend && npm ci && npm run build` |
| Publish Directory | `frontend/dist` |

Add one variable under **Environment**:

| Variable | Value |
|---|---|
| `VITE_API_BASE_URL` | `https://<your-backend>.onrender.com`, starting with `https://`, with no path and no trailing `/` |

This address is written into the frontend **when it is built**. If you change it later, choose **Save, rebuild, and deploy**; a plain save does nothing. If it's missing, the build stops with a clear error instead of silently pointing at `localhost`.

**Check:** the deploy shows **Live**, and `https://<your-frontend>.onrender.com` opens the app.

## Step 3: connect them

Go back to the backend service. Under **Environment**, set:

| Variable | Value |
|---|---|
| `FURSAH_ALLOWED_ORIGINS` | `https://<your-frontend>.onrender.com`, exactly as the browser shows it, with no path |

Save and deploy. The backend now accepts requests from your frontend.

**Check:** open your frontend URL, click an example request, then press **اكتشف الفرص**. You see results, or a sensible `needs_info` or `no_match` answer. Finally, write your frontend URL at the top of your project's README.

## When something fails

Start with the logs. Build failures show in that deploy's log on the **Deploys** page; runtime failures show on the service's **Logs** page. For an `error_code`, see the [error table in the guide](GUIDE.md#error-codes).

| What you see | Cause | Fix |
|---|---|---|
| Backend build fails with a `COPY` error | The Root Directory is `fursah-starter/backend` | Set it to `fursah-starter` |
| Backend build fails on `pip install` | A library is missing from `backend/requirements.txt`, or a version does not exist | Fix `backend/requirements.txt`, then run `python -m pip install -r requirements.txt` locally |
| Frontend build fails with a TypeScript error | Type errors fail the build | Run `npm run build` locally and fix the first error |
| Frontend build fails asking for `VITE_API_BASE_URL` | The variable isn't set | Set it, then choose **Save, rebuild, and deploy** |
| Deploy fails with "port scan timeout" or "no open ports" | The app doesn't listen on `0.0.0.0` and `$PORT` | Keep the Dockerfile's last line unchanged |
| Deploy cancelled after a failing health check | The health check path is wrong, or the app crashed at startup | Use `/health`, then read the runtime log |
| The frontend says it can't reach the service | `FURSAH_ALLOWED_ORIGINS` doesn't match the frontend URL exactly (a trailing `/` breaks it); `VITE_API_BASE_URL` is wrong or starts with `http://`; or the backend is asleep or crashed | Check each in this order. Open `<backend>/health` in the browser |
| The first search is slow | The free service was asleep | Wait; the next ones are fast |
| `FURSAH_MODEL_KEY_REJECTED` | The key is missing or wrong on Render | Set `OPENROUTER_API_KEY` on the backend and redeploy |
| `FURSAH_DATA_ERROR`, or `/ready` says storage is not ready | `data/prepared/` was not committed, or the image did not copy it | Run `git ls-files data/prepared`. Commit and push, then redeploy |
| Answers differ from your laptop | Different settings or different data | Compare your local `backend/.env` with the Render variables, and check `data/prepared/` is the same |

Still stuck? Use the help template in the [README](README.md#getting-help) and paste the log lines.
