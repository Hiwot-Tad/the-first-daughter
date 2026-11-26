# GPU notebooks (Kaggle / Colab)

Drop finished assets into the local repo so the Python stages pick them up:

| Produce on GPU | Save as |
|----------------|---------|
| Wan 2.2 clip for a shot | `outputs/shots/shot_XX_wan.mp4` |
| ACE-Step music candidates | `outputs/music/candidate_01.wav` … `candidate_03.wav` |

Then locally:

```bash
python -m pipeline.shots          # prefers *_wan.mp4 over Ken Burns
python -m pipeline.music --select candidate_02
python -m pipeline.assemble --aspect both
```

Add your actual Kaggle/Colab notebooks here when ready (`wan_ti2v.ipynb`, `ace_step.ipynb`).
