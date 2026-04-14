# Qwen3 TTS Parameter Comparison

Compare the effect of temperature and top_p on Qwen3 Clone ICL voice quality.

## What it does

Generates 4 audio variants of the same text (first 5 shots of v03_anxiete)
using the deep600 voice reference, with different parameter combinations:

| Variant | Temperature | Top-P | Purpose |
|---------|------------|-------|---------|
| A | 0.9 | 1.0 | Current production baseline |
| B | 0.6 | 0.90 | Recommended new params |
| C | 0.6 | 1.0 | Isolate temperature effect |
| D | 0.9 | 0.90 | Isolate top_p effect |

Fixed across all: seed=42, repetition_penalty=1.05, max_tokens=2048.

## How to run

```bash
# Preview (no GPU needed)
python tests/tts_param_comparison/compare_qwen3_params.py --dry-run

# Full generation (kill ComfyUI first, needs ~6 GB VRAM)
python tests/tts_param_comparison/compare_qwen3_params.py
```

## How to interpret

Listen to all 4 WAVs and compare:
- **Stability**: Does the voice maintain consistent tone throughout?
- **Naturalness**: Does it sound like natural speech?
- **Hallucination**: Any repeated words, garbled sounds, or trailing noise?
- **Duration**: Significant duration differences suggest instability.

If B sounds as good or better than A with fewer artifacts, consider adopting
temperature=0.6 and top_p=0.90 for production.

## Important

- Production parameters are NOT affected by this test
- All outputs stay in this directory
- The comparison_report.json has all metadata for reproducibility
