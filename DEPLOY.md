# Deploying this demo

Runs on Vercel Hobby (free, no card) as project **medislot**, public URL
https://medislot-demo-tan.vercel.app/ . Vercel serves a single Python function and
the rewrite below sends every request to it.

The app's own code is unchanged. Everything host-specific lives beside it:

- `api/index.py` - a WSGI wrapper. It builds the app's own route table with
  `app.get_hub()` + `ui.api.build_routes(hub)`, dispatches `/api/*` to it exactly
  like `ui/server.py` does, serves the files in `web/` for everything else, and
  injects the demo bar into `index.html`. The database path comes from the
  `APP_DB` environment variable (default `/tmp/clinic.db`), so the per-instance
  SQLite file is seeded on first use by the app's own `data/seed.py`.
- `vercel.json` - the rewrite, and it is the part that bites:

```json
{
  "functions": { "api/index.py": { "maxDuration": 30 } },
  "rewrites": [ { "source": "/(.*)", "destination": "/api/index?__p=/$1" } ]
}
```

**The original path must travel in the query string.** Vercel sets `PATH_INFO` to
the function path (`/api/index`), not to what the visitor asked for. A wrapper that
dispatches on `PATH_INFO` answers `{"error": "Unknown action"}` to every request,
including `/theme.css` and `/`, so the site looks blank. `api/index.py` therefore
reads `__p` first (and `X-Original-Path` / `X-Forwarded-Uri` / `REQUEST_URI` as
fallbacks) and dispatches on that.

## Deploy

```sh
cd <the folder with app code + api/index.py + vercel.json>
npx vercel@latest link --yes --project medislot
npx vercel@latest deploy --prod --yes
# if the public URL still serves an older build, point the alias at the new one:
npx vercel@latest alias set <deployment-url> medislot-demo-tan.vercel.app
```

Roll back a bad deploy (this is the fastest way out, it needs no rebuild):

```sh
npx vercel@latest ls medislot            # find the previous production deployment
npx vercel@latest rollback <previous-deployment-url> --yes
```

## Check it before believing it

```sh
curl -sI https://medislot-demo-tan.vercel.app/            # text/html
curl -sI https://medislot-demo-tan.vercel.app/theme.css    # text/css
curl -s  https://medislot-demo-tan.vercel.app/api/dashboard # JSON
```

All three answering `{"error": "Unknown action"}` means the wrapper is not seeing
the original path - check the rewrite. Then measure the layout at 390px on the
public URL (`document.documentElement.scrollWidth` must equal `window.innerWidth`)
before calling it done.

## Local run, no host involved

```sh
python3 app.py --browser     # the app's own server, the app's own code
```

## The demo database ships with the deployment

The wrapper looks for `seed.db` beside the app. If it is there and the writable
database does not exist yet, it copies it into place (a few milliseconds) instead
of letting the app seed itself inside the first request. Seeding in the request is
what made a cold start take 33 seconds on Vercel, and one first request returned
504. With the bundled file the first request answers in about 0.3s.

Build it with the app's own seed script, so the data is the app's own data:

```sh
python3 -c "import sys; sys.path.insert(0, '.'); from data.seed import seed; seed('seed.db')"
```

Rebuild it at every deploy if the sample data is date-relative, otherwise the
demo opens on the dates from the day it was built.

## `vercel link` can attach you to the wrong project

`npx vercel link --yes --project medislot-demo` created (or attached to) a
project called `medislot` instead, and a `--prod` deploy then moved nothing: the
public URL kept serving the old build. Link by project id when the name is
ambiguous, and check `.vercel/project.json` says `"projectName": "medislot-demo"`
before deploying:

```sh
npx vercel@latest link --yes --project prj_N5JXuagyXAS2GXA7lkSpH7CeeANv
```
