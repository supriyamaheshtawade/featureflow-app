# FeatureFlow 2.0

A free-first, tablet-friendly personal AI app updates and learning dashboard.

## Free setup
- GitHub Pages hosts the app.
- GitHub Actions collects official publisher feeds daily.
- No paid service is required for the app or feed collection.
- Optional AI-generated beginner guides use Google's Gemini API free tier only if your account/project is eligible. Free access and quotas depend on model, region and account and can change. Without a key, FeatureFlow still works and marks guides as needing a tutorial.
- Never put API keys in website JavaScript or commit them to this repository.

## Optional Gemini API setup
1. Open Google AI Studio and check whether Gemini API Free Tier is available for your account/project.
2. Create an API key only if free-tier access is shown. Do not add billing or upgrade to a paid tier.
3. In this repository, open Settings → Secrets and variables → Actions → New repository secret.
4. Name it GEMINI_API_KEY and paste your key as the value.
5. Open Actions → Refresh FeatureFlow updates → Run workflow.
6. If free access is unavailable or the quota is reached, do not add billing. FeatureFlow continues without generated guides.

Google's free tier and data-use conditions can change. Check [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing), [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits), and [terms](https://ai.google.dev/gemini-api/terms). Avoid sending personal or sensitive information.

## Deploy free with GitHub Pages
1. Open repository Settings → Pages.
2. Choose Deploy from a branch, branch main, folder /(root), and Save.
3. Open the published Pages URL.

## Use
- Follow ChatGPT, Canva, Runway, Claude, Instagram and Google Gemini.
- Tap Check latest updates to import the latest collected announcements into this browser.
- When the optional Gemini free API is configured, source-grounded guides include a simple explanation, practical uses, beginner steps and an example prompt.
- Existing bookmarks, notes and progress remain stored in this browser. Export a backup under Settings before clearing browser data.

## Coverage limitations
Current official feed coverage includes OpenAI, Google AI/DeepMind, Canva Engineering and Meta Newsroom (Instagram mentions). Claude/Anthropic and Runway are not claimed as automatically covered until verified official feeds or sources are configured. Some publisher feeds contain general corporate news; filtering reduces noise but does not guarantee every item is a product feature. Always review source and availability labels.
