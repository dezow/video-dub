"""LLM agents used by the production pipeline.

Agents have a system prompt (versioned .md file) + a small Python wrapper
that handles the API call + output parsing + validation. They are
deterministic given a fixed seed when run against the same SLM backend.
"""
