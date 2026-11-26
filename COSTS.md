# Costs and timings

Measurements are local elapsed time unless otherwise stated. Run records are in runs.jsonl. These calls used the available workspace and free/open routes. Local CPU stages incurred no per-call charge. No billing receipt was available for the bundled ImageGen tool, and no GPU jobs were launched.

| Stage | Observed latency | GPU minutes |
|---|---|---|
| Gemini text smoke | 5.30 s, HTTP 503 | Hosted, unreported |
| Illustration | One generated contact sheet. Exact provider latency and billing unavailable. | Hosted, unreported |
| Crop images and references | 12 operations, median 1.03 s | 0 |
| FFmpeg motion | 17 shot renders across both timing passes, median 2.48 s | 0 |
| Original score | 95.91 s loop run, 10.30 s vectorized run | 0 |
| Meta MMS Amharic | 11 successful calls including the initial trial, median 48.11 s | 0 |
| Wan and ACE-Step | No model run or GPU reservation | 0 |

The 26 November 2026 Gemini standard list price gives a directional speech comparison of about USD 0.020 for 87 seconds of audio (USD 0.00225 per 10 seconds, before input charges). This is a hypothetical equivalent for the timeline speech allowance and was not charged. No frontier quality or speed comparison was performed because the hosted TTS trials did not return usable audio. https://ai.google.dev/gemini-api/docs/pricing

FLUX credentials were unavailable. Kaggle GPU quota and Cloudflare free-tier capacity were not measured in this workspace.

- Latest assembled 9:16: 65.37 s elapsed, CPU only.

- Latest assembled 16:9: 41.36 s elapsed, CPU only.

- Latest assembled radio: 15.97 s elapsed, CPU only.
