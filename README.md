# Monash NLP Lab Website

Jekyll site served by GitHub Pages from the `gh-pages` branch. Based on the Allan Lab template (MIT License).

## Content comes from Google Drive

Most content is edited in Google Drive, not in this repo:

| What | Where to edit | Synced into |
|---|---|---|
| Team members | "MonashNLP website data" Sheet → **People** tab (photos go in the Drive "Profile photos" folder) | `_data/people.yml`, `images/teampic/synced/` |
| Publications | same Sheet → **Publications** tab | `_data/publist.yml`, `images/pubpic/synced/` |
| News | same Sheet → **News** tab | `_data/news.yml` |
| Home page text | "MonashNLP website – About" Doc | `_includes/synced/about.md` |
| Vacancies page | "MonashNLP website – Vacancies" Doc | `_includes/synced/vacancies.md` |

The workflow `.github/workflows/sync-google.yml` runs `scripts/sync_google.py` every 5 minutes (GitHub sometimes runs it later than that). The workflow commits only when something changed, and that commit rebuilds the site. Don't edit the synced files by hand, because the next sync overwrites them. The file IDs are in `scripts/google_sources.yml`.

### One-time setup

1. In Google Cloud Console, create a project. Enable the **Google Drive API** and the **Google Sheets API**.
2. Create a **service account** and add a **JSON key**.
3. Share the following with the service account's email address (`...@...iam.gserviceaccount.com`) as **Viewer**:
   - the Sheet (or the whole `website` folder, which also covers the Profile photos folder)
   - the About Doc
   - the Vacancies Doc
4. In this GitHub repo, open Settings → Secrets and variables → Actions. Add a secret named `GOOGLE_SERVICE_ACCOUNT_JSON` and paste the whole JSON key as its value.
5. Open Actions → "Sync content from Google Drive" → **Run workflow** to sync right away.

GitHub turns off scheduled workflows after 60 days without repository activity. If syncing stops, open the Actions tab and re-enable the workflow.

### Test locally without Google

```
pip install -r scripts/requirements.txt
python scripts/sync_google.py --from-dir path/to/fixtures   # sheet.json, about.md, vacancies.md, images/<drive-id>
```
