# Architecture

The validated storyboard is the contract. Shot ID ties together image, motion, speech and its English subtitle. A JSON Schema validates field types, and the loader checks unique shot IDs and overall duration.

| Stage | Inputs | Outputs |
|---|---|---|
| Keyframes | Storyboard and bundled contact sheet, or configured Cloudflare provider | Reference images and one PNG per shot |
| Motion | Keyframe content, shot seed, motion settings, duration and optional imported clip | 720x1280, 24 fps silent shot |
| Score | Storyboard BPM and runtime, or explicitly selected candidate | WAV |
| Narration | Amharic text, voice/backend and seed settings | One WAV per shot |
| Assembly | Motion, score, narration, subtitle text and end card | SRT, mixed WAV and two MP4s |

Each generation stage hashes its inputs. The cache also verifies the output's digest so an overwritten artifact cannot satisfy an older key. Assembly is rebuilt after any edit. Voice is rendered per shot so an edit to one line bypasses the cache only for that line. The local motion stage uses the shot image digest instead of file modification time. Output directories and provider credentials can be configured locally.

The bundled contact sheet preserves character traits across panels and stays reusable offline. The two reference panels were generated in the same sheet. They were not independently approved or used as image conditioning. The optional Cloudflare path adds the shared character and style description.

Remote speech can fail through quota, request incompatibility, or DNS. The legacy Edge path retries transient I/O failures up to three times and records each attempt. The default build restores bundled WAVs for matching text, model and seed. For an edited line it loads the pinned Meta MMS checkpoint on CPU and saves the result to the shot cache. The default local build avoids hosted speech calls. FFmpeg failures stop assembly with an error. Narration that overruns beyond the permitted tempo adjustment also stops assembly, preserving the spoken words.

The mix lowers music first, applies voice-triggered compression, combines the tracks, then normalizes the result. Padding keeps the score and picture running through the end card. The horizontal composition keeps the square action centered with a blurred side fill. The two formats share a single timed subtitle file.
