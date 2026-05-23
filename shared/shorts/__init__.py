"""shared.shorts — pipeline for YouTube Shorts vertical 1080×1920.

Distinct from microlearning_youtube (Petit Malin) pipeline :
- No TTS, no narration audio (music only)
- Static text cards (1 PNG per short, looped over music duration)
- 6-10 second duration typical
- DA defined per-project in `projects/<id>/config.json::da`

See `projects/petit_sage/PLAYBOOK.md` for full context.
"""
