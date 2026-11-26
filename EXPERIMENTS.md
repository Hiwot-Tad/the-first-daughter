# Experiments

| # | Hypothesis | Change | Observed result and decision |
|---|---|---|---|
| 1 | The configured Gemini text route is usable. | Run a provider smoke test. | It returned 503 in 5.30 s. Kept the authored storyboard and recorded the failed call. |
| 2 | Updating the Gemini TTS model ID will fix speech. | Try 2.5 Flash Preview and 3.8 Flash TTS. | Both returned HTTP 400 for speechConfig. A model-name change alone did not fix the route. |
| 3 | A published Amharic stock voice will work over Edge. | List voices, retry DNS and synthesize with Mekdes. | Voice discovery worked. Later trials produced two lines, then returned NoAudioReceived on shot 03. |
| 4 | A local Amharic checkpoint can replace hosted speech. | Generate on CPU with Meta MMS and fixed seeds. | All ten WAVs were generated at 16 kHz. The default cut uses this stock checkpoint. |
| 5 | A common artwork pass can replace placeholder frames. | Generate a 12-panel sheet and crop it by code. | Ten narrative panels and two reference panels were extracted. The teal shawl and braided bun recur on the lead, and no panel is a placeholder. |
| 6 | A CPU pan-and-zoom can cover the entire timeline without GPU access. | Fix FFmpeg resolution and animate all ten images. | All ten shots rendered. The delivery cut uses these moves. |
| 7 | Applying target duration without checking speech can cut words. | Measure all narration WAVs and redistribute shot slots. | Shot 05 was 14.32 s for an 8 s slot. Moving time from shorter lines and applying pitch-preserving tempo fit the speech in a 90 s timeline. |
| 8 | Vectorized audio synthesis can reduce score latency. | Replace Python per-sample loops with NumPy operations. | Observed score render fell from 95.91 s in the preceding loop run to 10.30 s in the vectorized run. These wall-clock trials were not isolated CPU benchmarks. |
| 9 | Storyboard schema alone misses cross-field errors. | Inject a duplicate shot ID and a 91 s timeline in memory. | Each failed semantic validation. No production storyboard was modified for those checks. |
| 10 | Two-line wrapping can preserve every subtitle word. | Segment phrases into multiple cues rather than discarding overflow. | The verifier compares the entire SRT word sequence with the storyboard, including the three original closing sentences. |

Provider results, model IDs and timings appear in runs.jsonl. These are engineering and editorial observations. The two audience tests are tracked separately in DESIGN.md.

The incremental test restored all ten bundled speech files in a separate workspace. A repeat hit the cache ten times. An edit to shot 08 produced nine hits and one new Meta MMS call. Restoring the original text reused the matching bundled file. See submission/incremental-evidence.json.
