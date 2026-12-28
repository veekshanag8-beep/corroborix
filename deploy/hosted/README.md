# Public demo

The real dashboard, with six incidents already investigated, on [Render](https://render.com)'s free plan. The first case is a slowdown recorded from the demo platform.

The Level 1 pages show the recorded run in `backend/examples/sample_run`.

It does not run the six live services: the free plan has 512 MB of memory and a tenth of a CPU. For live detection, run `python start.py --demo`.

## Put it online

1. Sign in to Render with the GitHub account that owns the repository, and give Render access to this repository only.
2. Choose **New**, then **Blueprint**, and pick the repository. Render reads `render.yaml`.
3. Choose **Apply** and wait for the first build.
4. Check it: `python deploy/hosted/check.py https://YOUR-ADDRESS.onrender.com`

## Good to know

- Anyone with the link can read the cases. Uploading and signing in need the review token, so strangers cannot add content.
- The token and the password for the user `approver` are in Render under **Environment**. Do not put them in the repository.
- The service sleeps after 15 minutes without visitors. The next visit then takes about a minute.
- After a sleep, uploads and decisions are gone and the six prepared cases are back.
