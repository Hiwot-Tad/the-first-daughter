# The First Daughter

A 90-second Amharic illustrated short based on a first-person story about leaving school to support younger siblings, building a business, and returning to education.

## Build

Install Python 3.12 and an FFmpeg distribution with libx264 and libass, then run:

    python -m pip install -r requirements.txt
    python -m pipeline.run_all

Run python -m pipeline.verify for FFprobe checks, subtitle text coverage, narration signal and measured mix loudness.

Open film_vertical.mp4 and film_horizontal.mp4 under outputs/assembly. The default picture path uses the included AI contact sheet and creates individual keyframes and slow camera moves from it. The published artwork prompt is in assets/art-prompt.txt. The score is composed and synthesized in Python. The bundled Amharic narration is reused when its text, model and seed match. An edited narration line is synthesized locally with Meta MMS and may download model weights on the first edit. This makes the baseline rebuild independent of speech-provider availability. See ETHICS.md for attribution and usage terms.

For the black-screen prototype, run:

    python -m pipeline.assemble --radio

To demonstrate incremental generation after a successful build, edit one Amharic narration line in storyboard.json and run the same command again. Other narration and shot inputs should hit the cache. The assembled movies are rebuilt to include the new voice line. Revert the edit and rebuild after recording the walkthrough.

## Stages and evidence

- pipeline.validate checks schema, unique IDs and runtime.
- pipeline.keyframes prepares the character and shot images.
- pipeline.shots animates the stills. Optional imported Wan clips require a matching production run.
- pipeline.music generates the score or imports a selected candidate.
- pipeline.narration synthesizes individual lines.
- pipeline.assemble balances voice and music, ducks the score, normalizes the mix, burns English subtitles and adds the AI end card.
- ARCHITECTURE.md, DESIGN.md, EXPERIMENTS.md, FAILURES.md, COSTS.md and ETHICS.md contain evidence for the written assessment.

The included art is a reproducible input to the default build. Changing a text image prompt alone does not create new AI artwork from the bundled sheet. The optional Cloudflare branch requires credentials in .env and a supported model. No credentials belong in Git.

See SUBMISSION.md for the two assignment checklists. Audience feedback and public submission links require real review and publication.
