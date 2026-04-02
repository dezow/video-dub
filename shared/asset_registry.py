"""
shared/asset_registry.py
────────────────────────
Complete asset tracking registry for the video-dub studio.

Logs EVERY generated asset (image, audio, video) with full metadata:
- What: file path, type, dimensions, duration
- How: model, prompt, seed, temperature, parameters
- When: timestamp of generation
- From: source files used (voice ref, input image, etc.)
- Status: generated, validated, rejected, archived

CRITICAL RULE: Never overwrite a file without logging it first.
All generation scripts MUST call register_asset() after creating a file.

Usage:
    from shared.asset_registry import AssetRegistry

    registry = AssetRegistry("fraise_vs_avocat")

    # Log a new image
    registry.register_asset(
        file_path="segments/s01e01/scene_01.png",
        asset_type="image",
        model="flux2_dev_fp8",
        prompt="Vertical 9:16...",
        seed=711,
        params={"width": 720, "height": 1280},
        sources=["scripts/script_s01e01_v3_confessionnal.json"],
    )

    # Log a TTS audio
    registry.register_asset(
        file_path="segments/s01e01/000_fraise.wav",
        asset_type="tts",
        model="qwen3_clone_xvector",
        prompt="",
        seed=42,
        params={"temperature": 0.9, "ref_audio": "voice_ref_fraise.wav"},
        sources=["voice_ref_fraise.wav"],
    )

    # Log a video
    registry.register_asset(
        file_path="segments/s01e01/000_fraise_ltx_v4.mp4",
        asset_type="ltx_video",
        model="ltx_2.3_fp8",
        prompt="The strawberry woman...",
        seed=-1,
        params={"width": 720, "height": 1280, "fps": 30, "duration": 12.5},
        sources=["scene_01.png", "000_fraise_padded_v4.wav"],
    )

    # Find all assets for a line
    assets = registry.get_assets_for_line(episode="s01e01", line=0)

    # Get the history of a file (all versions)
    history = registry.get_file_history("segments/s01e01/scene_01.png")
"""
import json
import hashlib
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECTS_DIR = ROOT / "projects"


class AssetRegistry:
    """Track all generated assets with full metadata."""

    def __init__(self, project_id: str):
        self.project_id = project_id
        self.project_dir = PROJECTS_DIR / project_id
        self.registry_path = self.project_dir / "asset_registry.json"
        self.data = self._load()

    def _load(self) -> dict:
        if self.registry_path.exists():
            return json.loads(self.registry_path.read_text(encoding="utf-8"))
        return {
            "project_id": self.project_id,
            "created": datetime.now().isoformat(),
            "assets": [],
        }

    def save(self):
        self.data["last_updated"] = datetime.now().isoformat()
        self.registry_path.write_text(
            json.dumps(self.data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def register_asset(
        self,
        file_path: str,
        asset_type: str,
        model: str = "",
        prompt: str = "",
        seed: int = -1,
        params: dict = None,
        sources: list = None,
        episode: str = "",
        line: int = -1,
        variant: str = "",
        notes: str = "",
    ) -> dict:
        """Register a newly generated asset.

        file_path: relative to project dir (e.g. "segments/s01e01/scene_01.png")
        asset_type: "image", "tts", "voice_ref", "ltx_video", "padded_audio", "final_video"
        model: model used (e.g. "flux2_dev_fp8", "qwen3_clone_xvector", "ltx_2.3_fp8")
        prompt: the prompt used to generate
        seed: generation seed
        params: dict of additional parameters (temperature, dimensions, etc.)
        sources: list of source file paths used as input
        episode: episode ID (e.g. "s01e01")
        line: line index in the script (-1 if N/A)
        variant: "A", "B", "C" or ""
        """
        # Compute file hash if file exists
        full_path = self.project_dir / file_path
        file_hash = ""
        file_size = 0
        if full_path.exists():
            file_size = full_path.stat().st_size
            # Quick hash (first 8KB only for speed)
            with open(full_path, "rb") as f:
                file_hash = hashlib.md5(f.read(8192)).hexdigest()[:8]

        entry = {
            "id": f"{file_path}@{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "file_path": file_path,
            "asset_type": asset_type,
            "model": model,
            "prompt": prompt[:500] if prompt else "",  # truncate long prompts
            "seed": seed,
            "params": params or {},
            "sources": sources or [],
            "episode": episode,
            "line": line,
            "variant": variant,
            "timestamp": datetime.now().isoformat(),
            "file_hash": file_hash,
            "file_size": file_size,
            "status": "generated",
            "notes": notes,
        }

        self.data["assets"].append(entry)
        self.save()
        return entry

    def get_assets_for_line(self, episode: str, line: int) -> list:
        """Get all assets associated with a specific line."""
        return [
            a for a in self.data["assets"]
            if a.get("episode") == episode and a.get("line") == line
        ]

    def get_assets_by_type(self, asset_type: str, episode: str = "") -> list:
        """Get all assets of a specific type."""
        results = [a for a in self.data["assets"] if a.get("asset_type") == asset_type]
        if episode:
            results = [a for a in results if a.get("episode") == episode]
        return results

    def get_file_history(self, file_path: str) -> list:
        """Get all registry entries for a specific file path (all versions)."""
        return [
            a for a in self.data["assets"]
            if a.get("file_path") == file_path
        ]

    def get_latest(self, file_path: str) -> dict:
        """Get the most recent registry entry for a file."""
        history = self.get_file_history(file_path)
        return history[-1] if history else {}

    def update_status(self, file_path: str, status: str, notes: str = ""):
        """Update the status of the latest version of a file.

        status: "generated", "validated", "rejected", "archived"
        """
        history = self.get_file_history(file_path)
        if history:
            history[-1]["status"] = status
            if notes:
                history[-1]["notes"] = notes
            self.save()

    def get_stats(self) -> dict:
        """Get registry statistics."""
        assets = self.data["assets"]
        types = {}
        for a in assets:
            t = a.get("asset_type", "unknown")
            types[t] = types.get(t, 0) + 1

        return {
            "total_assets": len(assets),
            "by_type": types,
            "total_size_mb": round(sum(a.get("file_size", 0) for a in assets) / 1e6, 1),
        }


def scan_existing_assets(project_id: str) -> AssetRegistry:
    """Scan project directory and register all existing assets.

    Useful for bootstrapping the registry from an existing project.
    Won't duplicate entries that are already registered.
    """
    registry = AssetRegistry(project_id)
    project_dir = PROJECTS_DIR / project_id
    registered_paths = {a["file_path"] for a in registry.data["assets"]}

    # Scan segments directories
    for seg_dir in sorted(project_dir.glob("segments/*")):
        if not seg_dir.is_dir() or seg_dir.name.startswith("_"):
            continue

        episode = seg_dir.name

        # Images
        for img in sorted(seg_dir.glob("scene_*.png")):
            rel = str(img.relative_to(project_dir))
            if rel not in registered_paths:
                registry.register_asset(
                    file_path=rel,
                    asset_type="image",
                    model="flux2_dev_fp8",
                    episode=episode,
                    notes="bootstrapped from scan",
                )

        # Voice refs
        for ref in sorted(seg_dir.glob("voice_ref_*.wav")):
            rel = str(ref.relative_to(project_dir))
            if rel not in registered_paths:
                registry.register_asset(
                    file_path=rel,
                    asset_type="voice_ref",
                    episode=episode,
                    notes="bootstrapped from scan",
                )

        # TTS
        for wav in sorted(seg_dir.glob("[0-9][0-9][0-9]_*.wav")):
            if "padded" in wav.name or "voice_ref" in wav.name:
                continue
            rel = str(wav.relative_to(project_dir))
            if rel not in registered_paths:
                # Extract line index and speaker from filename
                parts = wav.stem.split("_")
                line_idx = int(parts[0]) if parts[0].isdigit() else -1
                speaker = "_".join(parts[1:])
                registry.register_asset(
                    file_path=rel,
                    asset_type="tts",
                    episode=episode,
                    line=line_idx,
                    notes="bootstrapped from scan",
                )

        # LTX videos
        for vid in sorted(seg_dir.glob("*_ltx*.mp4")):
            rel = str(vid.relative_to(project_dir))
            if rel not in registered_paths:
                parts = vid.stem.split("_")
                line_idx = int(parts[0]) if parts[0].isdigit() else -1
                registry.register_asset(
                    file_path=rel,
                    asset_type="ltx_video",
                    model="ltx_2.3_fp8",
                    episode=episode,
                    line=line_idx,
                    notes="bootstrapped from scan",
                )

    registry.save()
    return registry
