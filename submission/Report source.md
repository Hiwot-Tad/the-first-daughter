# The First Daughter

Production report / review draft

## Purpose and audience

This first-person Amharic film follows a daughter who leaves school to support her younger siblings, starts a business, hires her first employee, and earns a qualification through distance learning. It is intended for family, younger relatives, and people who have paused an ambition to care for others. The ending leaves space for the daughter to name her own future.

## Creative and technical choices

The closed and reopened notebook connects leaving school with returning to study. A shared illustrated contact sheet gives the fictional stand-in a consistent color palette, braided hair and teal clothing. The source sheet is bundled as a build input. FFmpeg movement is the fallback for unavailable GPU shots. The score uses an original four-note motif, with a quieter middle and a return near graduation.

## Hardest problem

The hosted speech path failed in multiple ways. Gemini returned an incompatible request error on both tested model IDs. Edge first listed Amharic voices but its synthesis connection failed; a retry generated two lines before failing again. The pinned Meta MMS Amharic checkpoint produced all ten lines on CPU. The original speech ran from 4.22 to 15.98 seconds per line. Redistributing shot slots and applying pitch-preserving tempo adjustments brought the narration within the 90-second edit. The mix balances voice and score before ducking and normalizing.

## Practices tested

Per-shot caching isolated an edit to the graduation line. An unchanged rerun hit all ten narration cache entries. Changing shot 08 produced one new synthesis call and nine cache hits. Restoring the original text recovered the bundled clip. Independent reference-first generation was less practical in this build because the image API had no working credentials. A single illustrated sheet made the consistency review cheaper, at the cost of individually prompt-driven regeneration on the default path.

## Audience evidence and next work

The two viewer rounds remain pending. The report cannot yet attribute a storyboard revision to viewer feedback. Show the black-screen cut and the near-final film to at least three intended viewers per round, then add observed feedback and decisions here. Next, test two narration settings with Amharic listeners and align subtitle cues to the spoken phrases.

## Additional experiment and export checks

Vectorizing the score synthesis reduced measured render time from 95.91 to 10.30 seconds in consecutive implementation trials. Machine load was not controlled. A separate verifier confirmed two 90-second H.264/AAC deliverables, non-silent speech on all ten shots, 22 complete subtitle cues, and integrated loudness of -16.24 LUFS with a -1.44 dBTP true peak on both exports. Subtitle cue timing and pronunciation still need a native-speaker review.

## Repository evidence

See DESIGN.md for shot intent and viewer test notes, EXPERIMENTS.md for measured comparisons, FAILURES.md for provider errors and workarounds, COSTS.md for timing, and ETHICS.md for likeness, voice, and disclosure.
