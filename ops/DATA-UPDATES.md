# How the site's data stays up to date

**The weekly work that needs reading and judgement is described in [WEEKLY-UPDATE.md](WEEKLY-UPDATE.md):
that is the document to hand to whoever, or whatever agent, does it.** This page is the overview.

Three kinds of data, three ways of keeping them fresh. The rule throughout: anything a
public source publishes as a number is fetched by script, never typed; anything that
needs judgement (is this a harness? what does its licence allow?) is proposed by an agent
with a quoted source and approved by a person before it goes live.

## 1. Fully automatic (GitHub Actions, every 6 hours, nobody involved)

| Data | Source | How often it changes | Job |
|---|---|---|---|
| Model releases, scores, prices | Artificial Analysis API | daily | `pipeline/fetch.py` |
| GPU rental prices | GetDeploying open dataset | weekly | `pipeline/fetch_hardware.py` |
| Exchange rates | ECB via frankfurter.dev | daily | `pipeline/fetch_fx.py` |
| Buy-now graphics-card prices, 8 countries | one shop each: Caseking, Overclockers UK, LDLC, Dospara, PLE | daily | `pipeline/fetch_retail.py` |
| Harness adoption: npm, PyPI, GitHub stars and releases, VS Code installs, Open VSX downloads, Docker pulls, desktop-app downloads | public APIs | daily | `pipeline/fetch_harnesses.py` |
| Harness benchmark (Terminal-Bench) and OpenRouter tokens | tbench.ai, openrouter.ai | daily | `pipeline/fetch_harnesses.py` |
| Licence and archived status of every open repository | GitHub API | daily | `pipeline/fetch_harnesses.py` |

**What broke in autumn 2026, and what changed.** On 4 Nov the Artificial Analysis API moved to a new
address; that step failed first and stopped the whole job, so nothing updated until 30 Dec. Now a dead
source no longer blocks the others: the rest refreshes and deploys, and the run is marked failed (GitHub
e-mails about that). A lab that vanishes from the data (a renamed creator) also fails the model step
instead of silently emptying its lane.

Safety nets already in place: every fetcher keeps the last good file when its source
fails; the run opens one GitHub issue when it breaks and closes it when it recovers; the
page shows a banner once data is 24 hours old.

**Change alerts (built 15 Oct 2026, `pipeline/harness_watch.py`).** The daily job compares what it fetched with what the
page says, and keeps one GitHub issue, "Harness watch", up to date with:
- a licence that changed (e.g. MIT to a source-available licence) or a repository archived;
- a harness that stopped releasing for 90 days, or whose package was deprecated;
- **candidates**: apps entering the OpenRouter top 50, agents new on Terminal-Bench, and
  GitHub repositories tagged as agents that pass 15,000 stars (lists and tutorials skipped), none of which are on
  the list yet. (This is how DeepSeek Harness would have been caught in its first week.)

The issue is a to-do list, not an automatic edit: nothing is added to the site without a review.

## 2. Weekly, by an agent following WEEKLY-UPDATE.md; plus a monthly price check on the maintainer's machine

| Data | Why it needs an agent | Output |
|---|---|---|
| Purchase prices of home-lab and datacenter hardware in five markets | no keyless source publishes them | a pull request with every price quoted from its page |
| Harness facts (pricing, models, local models, telemetry, licence), new harnesses, new hardware, lab statements | written on web pages, not in an API | the weekly update: every change has a link, and `scripts/check_data.py` must pass before it is published |

The price check runs on the systemd timer `aa-price-check.timer` (3rd of each month) and opens a pull
request. Its November and December runs found nothing it could verify, because its main source had
closed and it could not see price and stock inside shops' order forms; both were fixed on 30 Dec 2026,
and the registry now lists shops that allow automated reading. US offers, mini PCs and harness facts
are covered by the weekly update.

## 3. Editorial (a person decides)

- which harnesses are followed (`build/harnesses.json`), using the "Harness watch" candidates;
- which model releases are "notable" and the labs' statements (`build/labs.json`, `statements.json`);
- approving the monthly pull requests.

Every harness fact carries the date it was last verified (`facts.checked` in `build/harnesses.json`) and its source link, and the page
shows a fact as "unverified" when the check is more than 120 days old, so stale facts are
visible instead of silently wrong.

## What it costs

GitHub Actions: free for public repositories. The monthly agent uses the existing MiniMax
subscription. No paid Claude plan and no logged-in session are needed.
