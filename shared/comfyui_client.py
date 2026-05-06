"""
shared/comfyui_client.py
────────────────────────
Client unifié pour l'API ComfyUI.

Remplace les 4 implémentations dispersées de queue_and_wait().
Gère : soumission de prompts, polling, extraction d'outputs (image/audio/video).

Usage :
    from shared.comfyui_client import ComfyUIClient
    client = ComfyUIClient()
    result = client.queue(prompt, timeout=900)
    client.queue_audio(prompt, "2", output_path, filename_prefix="orch_dubbed")
"""
import json
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

import requests
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
COMFYUI_OUTPUT = ROOT / "comfyui" / "output"
COMFYUI_INPUT = ROOT / "comfyui" / "input"


class ComfyUIClient:
    """Client pour l'API REST ComfyUI."""

    def __init__(self, api_url: str = "http://127.0.0.1:8188"):
        self.api = api_url.rstrip("/")

    def is_running(self) -> bool:
        try:
            requests.get(f"{self.api}/system_stats", timeout=3)
            return True
        except Exception:
            return False

    def queue(self, prompt: dict, timeout: int = 900) -> dict:
        """Submit prompt and wait for completion. Returns full history entry.

        Raises:
            ComfyUIExecutionError: workflow failed (model crash, OOM, invalid input)
            ComfyUITimeoutError: prompt didn't complete within `timeout` seconds
        """
        from shared.exceptions import ComfyUIExecutionError, ComfyUITimeoutError

        resp = requests.post(f"{self.api}/prompt", json={"prompt": prompt}, timeout=10)
        data = resp.json()
        if "prompt_id" not in data:
            raise ComfyUIExecutionError(f"ComfyUI rejected prompt: {json.dumps(data)[:500]}")

        pid = data["prompt_id"]
        deadline = time.time() + timeout

        while time.time() < deadline:
            time.sleep(3)
            try:
                hist = requests.get(f"{self.api}/history/{pid}", timeout=10).json()
            except requests.exceptions.RequestException:
                continue

            if pid in hist:
                entry = hist[pid]
                status = entry.get("status", {})

                if status.get("completed"):
                    return entry

                if status.get("status_str") == "error":
                    for m in status.get("messages", []):
                        if m[0] == "execution_error":
                            raise ComfyUIExecutionError(
                                f"ComfyUI execution error: "
                                f"{m[1].get('exception_message', '')[:300]}"
                            )
                    raise ComfyUIExecutionError("ComfyUI execution failed (unknown error)")

        raise ComfyUITimeoutError(prompt_id=pid, timeout_s=float(timeout))

    def queue_remaining(self) -> int:
        """Get number of prompts remaining in queue."""
        try:
            data = requests.get(f"{self.api}/prompt", timeout=5).json()
            return data.get("exec_info", {}).get("queue_remaining", 0)
        except Exception:
            return -1

    def clear_queue(self):
        """Clear all queued prompts."""
        requests.post(f"{self.api}/queue",
                      json={"clear": True}, timeout=5)

    def free_memory(self):
        """Request ComfyUI to unload models and free VRAM."""
        try:
            requests.post(f"{self.api}/free",
                          json={"unload_models": True}, timeout=5)
        except Exception:
            pass

    # ── Output extraction helpers ────────────────────────────────────────

    def extract_image(self, result: dict, node_id: str,
                      output_path: Path) -> Path:
        """Extract image output from ComfyUI result.

        Tries the specified node_id first, then searches all output nodes
        for any image (handles node ID remapping by ComfyUI).
        """
        outputs = result.get("outputs", {})

        # Try exact node_id first
        images = outputs.get(node_id, {}).get("images", [])

        # Fallback: search all nodes for any image output
        if not images:
            for nid, node_out in outputs.items():
                if "images" in node_out and node_out["images"]:
                    images = node_out["images"]
                    break

        if not images:
            raise FileNotFoundError(f"No image output from node {node_id} (or any node)")

        src = COMFYUI_OUTPUT / images[0].get("subfolder", "") / images[0]["filename"]
        if not src.exists():
            raise FileNotFoundError(f"Image not found: {src}")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(src), str(output_path))
        return output_path

    def extract_audio(self, result: dict, node_id: str,
                      output_path: Path,
                      filename_prefix: str = "") -> Path:
        """Extract audio output, convert FLAC→WAV if needed."""
        outputs = result.get("outputs", {}).get(node_id, {})
        audios = outputs.get("audio", [])

        src = None
        if audios:
            info = audios[0]
            src = COMFYUI_OUTPUT / info.get("subfolder", "") / info["filename"]

        # Fallback for cached results
        if (src is None or not src.exists()) and filename_prefix:
            candidates = sorted(
                COMFYUI_OUTPUT.glob(f"{filename_prefix}*"),
                key=lambda p: p.stat().st_mtime, reverse=True,
            )
            if candidates:
                src = candidates[0]

        if src is None or not src.exists():
            raise FileNotFoundError(
                f"No audio from node {node_id} (prefix={filename_prefix})"
            )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix != ".wav":
            data, sr = sf.read(str(src), dtype="float32")
            sf.write(str(output_path), data, sr)
        else:
            shutil.copy2(str(src), str(output_path))

        return output_path

    def extract_video_from_result(self, result: dict,
                                  output_path: Path) -> Path:
        """Extract video from ComfyUI result using prompt_id tracking (reliable).

        Preferred over extract_latest_video() — uses the actual result dict
        to find the output file, not a time-based glob.
        """
        outputs = result.get("outputs", {})
        for nid, node_out in outputs.items():
            videos = node_out.get("videos") or node_out.get("gifs", [])
            if videos:
                info = videos[0]
                src = COMFYUI_OUTPUT / info.get("subfolder", "") / info["filename"]
                if src.exists():
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(str(src), str(output_path))
                    return output_path

        # Fallback: glob-based (legacy behavior)
        return self.extract_latest_video(output_path)

    def extract_latest_video(self, output_path: Path,
                             pattern: str = "LTX_2.3_ia2v_*.mp4") -> Path:
        """Copy the most recently generated video (glob fallback)."""
        video_dir = COMFYUI_OUTPUT / "video"
        videos = sorted(
            video_dir.glob(pattern),
            key=lambda p: p.stat().st_mtime, reverse=True,
        )
        if not videos:
            raise FileNotFoundError(f"No video matching {pattern}")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(videos[0]), str(output_path))
        return output_path

    @staticmethod
    def copy_to_input(file_path: Path, name: str) -> str:
        """Copy a file to comfyui/input/ and return the filename."""
        COMFYUI_INPUT.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(file_path), str(COMFYUI_INPUT / name))
        return name


# ── Module-level helpers (shared across scripts) ─────────────────────────────

def stop_comfyui(wait: float = 3.0):
    """Stop ComfyUI to free VRAM for other GPU tasks."""
    try:
        result = subprocess.run(["pgrep", "-f", "comfyui/main.py"],
                                capture_output=True, text=True)
        for pid in result.stdout.strip().split("\n"):
            if pid:
                os.kill(int(pid), signal.SIGTERM)
        time.sleep(wait)
    except Exception:
        pass


def ensure_comfyui(timeout: int = 180):
    """Start ComfyUI if not running, wait until ready.
    Always uses .venv_comfyui/bin/python regardless of caller venv — ComfyUI has
    its own torch build and deps that don't belong in the main .venv.
    """
    client = ComfyUIClient()
    if client.is_running():
        return
    print("  [ComfyUI] Starting...")
    comfy_python = ROOT / ".venv_comfyui" / "bin" / "python"
    if not comfy_python.exists():
        raise RuntimeError(f"ComfyUI venv python not found at {comfy_python}")
    log_path = ROOT / "workspace" / ".cache" / "comfyui_startup.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_fh = open(log_path, "a")
    log_fh.write(f"\n=== ensure_comfyui() start {time.strftime('%H:%M:%S')} ===\n")
    log_fh.flush()
    subprocess.Popen(
        [str(comfy_python), "comfyui/main.py", "--listen", "127.0.0.1", "--port", "8188",
         "--extra-model-paths-config", "comfyui/extra_model_paths.yaml"],
        stdout=log_fh, stderr=log_fh,
        cwd=str(ROOT),
    )
    for _ in range(timeout // 2):
        time.sleep(2)
        if client.is_running():
            print("  [ComfyUI] Ready")
            return
    raise RuntimeError(f"ComfyUI failed to start (check {log_path})")
