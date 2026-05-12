#!/usr/bin/env python3
"""Generate an Instagram-style sosie image via Flux 2 Dev.

Reads `personalities/{personality}.json`, resolves a post by id, substitutes
{CHARACTER} with the personality's character_block, and queues a Flux 2 job
on ComfyUI. Saves the result to `segments/{personality}/{post_id}_{slug}_F.png`
plus a `_manifest.json` next to it with full lineage (prompt verbatim, seed,
steps, cfg, model, timestamp).

Usage:
    python projects/sosie_instagram/scripts/generate_sosie_post.py \
        --personality brigitte_macron --post post_01

    python projects/sosie_instagram/scripts/generate_sosie_post.py \
        --personality brigitte_macron --post post_01 --seed 1234

    python projects/sosie_instagram/scripts/generate_sosie_post.py \
        --personality brigitte_macron --all      # generate all posts
"""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import (
    Flux2PromptBuilder,
    Flux2PuLIDPromptBuilder,
    Flux2RefLatentPromptBuilder,
)

PROJECT = ROOT / "projects/sosie_instagram"
PULID_REFS_DIR = PROJECT / "_pulid_refs"
REFLATENT_REFS_DIR = PROJECT / "_pulid_refs"  # same dir, same images


def render(
    personality_id: str,
    post_id: str | None = None,
    seed_override: int | None = None,
    all_posts: bool = False,
    variant_id: str | None = None,
    all_variants: bool = False,
    pulid_ref: str | None = None,
    pulid_strength: float = 1.0,
    reflatent_ref: str | None = None,
    reflatent_megapixels: float = 1.0,
    pulid_refs: list | None = None,
    steps_override: int | None = None,
    width_override: int | None = None,
    height_override: int | None = None,
) -> None:
    """Generate one or all posts for a personality.

    Variant resolution:
      - If variant_id is given, use personality.variants[variant_id].character_block
      - If all_variants is True, generate the post once per variant
      - Otherwise use personality.character_block (default)
    """
    pers_path = PROJECT / "personalities" / f"{personality_id}.json"
    if not pers_path.exists():
        sys.exit(f"❌ personality not found: {pers_path}")
    pers = json.loads(pers_path.read_text(encoding="utf-8"))

    cfg_path = PROJECT / "config.json"
    project_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    seg_dir = PROJECT / "segments" / personality_id
    seg_dir.mkdir(parents=True, exist_ok=True)

    if all_posts:
        posts = pers["posts"]
    else:
        posts = [p for p in pers["posts"] if p["post_id"] == post_id]
        if not posts:
            sys.exit(f"❌ post_id '{post_id}' not in {personality_id}.json")

    variants_by_id = {v["variant_id"]: v for v in pers.get("variants", [])}
    if all_variants:
        if not variants_by_id:
            sys.exit("❌ --all-variants requested but no variants[] in personality file")
        variants_to_use = list(variants_by_id.values())
    elif variant_id:
        if variant_id not in variants_by_id:
            sys.exit(f"❌ variant '{variant_id}' not found. Available: {list(variants_by_id)}")
        variants_to_use = [variants_by_id[variant_id]]
    else:
        variants_to_use = [None]  # use top-level character_block (no variant tag)

    client = ComfyUIClient()
    if not client.is_running():
        sys.exit("❌ ComfyUI not running. Launch it first: bash launch_comfyui.sh")

    defaults = pers.get("generation_defaults", {})
    width = width_override or defaults.get("width") or project_cfg.get("image_width", 1080)
    height = height_override or defaults.get("height") or project_cfg.get("image_height", 1352)
    steps = steps_override if steps_override is not None else defaults.get("steps", 28)
    cfg = defaults.get("cfg", 3.5)
    base_seed = defaults.get("seed", 4242)

    if pulid_ref and reflatent_ref:
        sys.exit("❌ cannot use --pulid-ref and --reflatent-ref together (mutually exclusive)")
    if pulid_refs and (pulid_ref or reflatent_ref):
        sys.exit("❌ --pulid-refs is mutually exclusive with --pulid-ref and --reflatent-ref")

    def _ref_tag_and_input(ref_filename: str, prefix: str, in_dir: Path):
        """Compute tag like '_PuLID_R1' or '_RefLatent_R2' from the ref filename
        (refN_*.ext convention), plus the deterministic comfyui input filename.

        Search order: in_dir/{filename}, then in_dir/v1/{filename},
        in_dir/v2/{filename}, etc., for backward compat after the v1/v2 reorg.
        """
        candidates = [in_dir / ref_filename]
        for sub in sorted(in_dir.glob("v*/")):
            if sub.is_dir():
                candidates.append(sub / ref_filename)
        ref_path = next((p.resolve() for p in candidates if p.exists()), None)
        if ref_path is None:
            sys.exit(f"❌ ref not found in {in_dir} or its v*/ subdirs: {ref_filename}")
        ref_stem_first = ref_path.stem.split("_")[0]
        if ref_stem_first.lower().startswith("ref") and ref_stem_first[3:].isdigit():
            tag = f"_{prefix}_R{ref_stem_first[3:]}"
        else:
            safe = "".join(c if c.isalnum() else "-" for c in ref_path.stem)[:32]
            tag = f"_{prefix}_{safe}"
        input_filename = f"sosie_{prefix.lower()}ref_{ref_path.name}"
        return ref_path, tag, input_filename

    pulid_tag = ""
    pulid_meta = None
    pulid_input_filename = None
    ref_path = None
    # Strength tag (e.g. "_s07" for 0.7) appended only when ≠ 1.0 so legacy
    # outputs (strength=1.0) keep their existing filenames for backward compat.
    strength_tag = (
        "" if abs(pulid_strength - 1.0) < 0.01 else f"_s{int(round(pulid_strength * 10)):02d}"
    )
    if pulid_ref:
        ref_path, pulid_tag, pulid_input_filename = _ref_tag_and_input(
            pulid_ref, "PuLID", PULID_REFS_DIR
        )
        pulid_tag = pulid_tag + strength_tag
        pulid_meta = {
            "ref_local_path": str(ref_path.relative_to(ROOT)),
            "ref_filename_in_comfyui_input": pulid_input_filename,
            "pulid_strength": pulid_strength,
            "pulid_weights": "pulid_flux2_klein_v2.safetensors",
        }

    pulid_multi_paths = []
    pulid_multi_input_filenames = []
    if pulid_refs:
        for rfn in pulid_refs:
            rp, _, rinp = _ref_tag_and_input(rfn, "PuLID", PULID_REFS_DIR)
            pulid_multi_paths.append(rp)
            pulid_multi_input_filenames.append(rinp)
        # Build a multi-ref tag like "_PuLIDx2_R2-R1" or "_PuLIDx3_R2-R1-R3"
        ref_ids = []
        for rp in pulid_multi_paths:
            stem0 = rp.stem.split("_")[0]
            if stem0.lower().startswith("ref") and stem0[3:].isdigit():
                ref_ids.append(f"R{stem0[3:]}")
            else:
                ref_ids.append(rp.stem[:8])
        pulid_tag = f"_PuLIDx{len(pulid_multi_paths)}_" + "-".join(ref_ids) + strength_tag
        pulid_meta = {
            "refs_local_paths": [str(p.relative_to(ROOT)) for p in pulid_multi_paths],
            "refs_filenames_in_comfyui_input": pulid_multi_input_filenames,
            "pulid_strength": pulid_strength,
            "pulid_weights": "pulid_flux2_klein_v2.safetensors",
            "multi_ref_count": len(pulid_multi_paths),
        }

    reflatent_tag = ""
    reflatent_meta = None
    reflatent_input_filename = None
    if reflatent_ref:
        ref_path, reflatent_tag, reflatent_input_filename = _ref_tag_and_input(
            reflatent_ref, "RefLatent", REFLATENT_REFS_DIR
        )
        reflatent_meta = {
            "ref_local_path": str(ref_path.relative_to(ROOT)),
            "ref_filename_in_comfyui_input": reflatent_input_filename,
            "reflatent_megapixels": reflatent_megapixels,
        }
        pulid_meta = {
            "ref_local_path": str(ref_path.relative_to(ROOT)),
            "ref_filename_in_comfyui_input": pulid_input_filename,
            "pulid_strength": pulid_strength,
            "pulid_weights": "pulid_flux2_klein_v2.safetensors",
        }

    for variant in variants_to_use:
        if variant is None:
            char_block = pers["character_block"]
            variant_tag = ""
            variant_meta = None
        else:
            char_block = variant["character_block"]
            variant_tag = f"_{variant['variant_id']}"
            variant_meta = {
                "variant_id": variant["variant_id"],
                "label": variant.get("label"),
                "name_in_prompt": variant.get("name_in_prompt"),
                "framing": variant.get("framing"),
                "departure_intensity": variant.get("departure_intensity"),
                "hypothesis": variant.get("hypothesis"),
            }

        for post in posts:
            post_id_str = post["post_id"]
            slug = post["situation_slug"]
            prompt_template = post["prompt"]
            full_prompt = prompt_template.replace("{CHARACTER}", char_block)
            seed = seed_override if seed_override is not None else base_seed

            out_name = f"{post_id_str}_{slug}{variant_tag}{pulid_tag}{reflatent_tag}_F.png"
            out_path = seg_dir / out_name

            label_suffix = f" [{variant['variant_id']}: {variant['label']}]" if variant else ""
            workflow_suffix = ""
            if pulid_refs:
                workflow_suffix = f" [PuLIDx{len(pulid_multi_paths)} refs={[p.stem for p in pulid_multi_paths]}, strength={pulid_strength}]"
            elif pulid_ref:
                workflow_suffix = f" [PuLID ref={Path(pulid_ref).stem}, strength={pulid_strength}]"
            elif reflatent_ref:
                workflow_suffix = (
                    f" [RefLatent ref={Path(reflatent_ref).stem}, mp={reflatent_megapixels}]"
                )
            print(
                f"\n[generate] {personality_id} / {post_id_str} ({slug}){label_suffix}{workflow_suffix}"
            )
            print(f"  resolution: {width}×{height}, seed={seed}, steps={steps}, cfg={cfg}")
            print(f"  prompt ({len(full_prompt)} chars): {full_prompt[:160]}…")

            prefix = f"sosie_{personality_id}_{post_id_str}{variant_tag}{pulid_tag}{reflatent_tag}"

            if pulid_refs:
                for rp, rinp in zip(pulid_multi_paths, pulid_multi_input_filenames):
                    client.copy_to_input(rp, rinp)
                workflow = Flux2PuLIDPromptBuilder.image(
                    text=full_prompt,
                    ref_image_filenames=pulid_multi_input_filenames,
                    width=width,
                    height=height,
                    seed=seed,
                    steps=steps,
                    cfg=cfg,
                    pulid_strength=pulid_strength,
                    filename_prefix=prefix,
                )
            elif pulid_ref:
                client.copy_to_input(ref_path, pulid_input_filename)
                workflow = Flux2PuLIDPromptBuilder.image(
                    text=full_prompt,
                    ref_image_filename=pulid_input_filename,
                    width=width,
                    height=height,
                    seed=seed,
                    steps=steps,
                    cfg=cfg,
                    pulid_strength=pulid_strength,
                    filename_prefix=prefix,
                )
            elif reflatent_ref:
                client.copy_to_input(ref_path, reflatent_input_filename)
                workflow = Flux2RefLatentPromptBuilder.image(
                    text=full_prompt,
                    ref_image_filename=reflatent_input_filename,
                    width=width,
                    height=height,
                    seed=seed,
                    steps=steps,
                    cfg=cfg,
                    ref_megapixels=reflatent_megapixels,
                    filename_prefix=prefix,
                )
            else:
                workflow = Flux2PromptBuilder.image(
                    text=full_prompt,
                    width=width,
                    height=height,
                    seed=seed,
                    steps=steps,
                    cfg=cfg,
                    filename_prefix=prefix,
                )

            t0 = time.time()
            # 900s = 15 min for PuLID/RefLatent which can run longer than standard
            timeout_s = 900 if (pulid_ref or pulid_refs or reflatent_ref) else 600
            result = client.queue(workflow, timeout=timeout_s)
            elapsed = time.time() - t0

            client.extract_image(result, node_id="8", output_path=out_path)
            print(f"  ✓ saved {out_path.name}  ({elapsed:.1f}s)")

            manifest_path = (
                seg_dir
                / f"{post_id_str}_{slug}{variant_tag}{pulid_tag}{reflatent_tag}_manifest.json"
            )
            workflow_kind = "flux2"
            if pulid_refs:
                workflow_kind = f"flux2_pulid_multi_x{len(pulid_multi_paths)}"
            elif pulid_ref:
                workflow_kind = "flux2_pulid"
            elif reflatent_ref:
                workflow_kind = "flux2_reflatent"
            manifest = {
                "post_id": post_id_str,
                "personality_id": personality_id,
                "situation_slug": slug,
                "post_type": post.get("post_type"),
                "variant": variant_meta,
                "pulid": pulid_meta,
                "reflatent": reflatent_meta,
                "workflow": workflow_kind,
                "model": "flux2_dev_fp8mixed",
                "model_files": {
                    "unet": "diffusion_models/flux2_dev_fp8mixed.safetensors",
                    "clip": "text_encoders/mistral_3_small_flux2_fp8.safetensors",
                    "vae": "vae/flux2-vae.safetensors",
                    **(
                        {
                            "pulid": "pulid/pulid_flux2_klein_v2.safetensors",
                            "insightface": "insightface/models/antelopev2/*.onnx",
                        }
                        if (pulid_ref or pulid_refs)
                        else {}
                    ),
                },
                "resolution": [width, height],
                "seed": seed,
                "steps": steps,
                "cfg": cfg,
                "sampler": "euler",
                "scheduler": "simple",
                "prompt_template": prompt_template,
                "character_block": char_block,
                "prompt_full": full_prompt,
                "negative_prompt": pers.get("negative_prompt_default", ""),
                "generated_at": datetime.now().isoformat(timespec="seconds"),
                "elapsed_s": round(elapsed, 1),
                "output_file": out_name,
                "comfyui_workflow_node_id_image": "8",
            }
            manifest_path.write_text(
                json.dumps(manifest, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

            if not variant:
                caption_path = seg_dir / f"{post_id_str}_{slug}_caption.txt"
                caption = post.get("caption_idea", "")
                hashtags = " ".join(post.get("hashtags", []))
                caption_path.write_text(
                    f"{caption}\n\n{hashtags}\n",
                    encoding="utf-8",
                )


def main():
    p = argparse.ArgumentParser(description="Generate sosie Instagram posts via Flux 2")
    p.add_argument("--personality", required=True, help="e.g. brigitte_macron")
    p.add_argument("--post", help="post_id (e.g. post_01); ignored if --all")
    p.add_argument("--all", action="store_true", help="generate all posts in this personality")
    p.add_argument("--variant", help="variant_id from personality.variants (e.g. V1, V2…)")
    p.add_argument(
        "--all-variants",
        action="store_true",
        help="generate the post once per variant in personality.variants",
    )
    p.add_argument("--seed", type=int, help="override default seed")
    p.add_argument(
        "--steps",
        type=int,
        help="override default steps (28 for Flux 2 Dev). Use 18-20 for fast comparative tests.",
    )
    p.add_argument("--width", type=int, help="override output width (1080 default Insta 4:5)")
    p.add_argument("--height", type=int, help="override output height (1352 default Insta 4:5)")
    p.add_argument(
        "--pulid-ref",
        help="filename of a face-reference image inside _pulid_refs/ (e.g. ref1_closer_06_2024.jpg). Routes to Flux2PuLIDPromptBuilder.",
    )
    p.add_argument(
        "--pulid-refs",
        help="comma-separated filenames for MULTI-REF PuLID (chained ApplyPuLIDFlux2). e.g. 'ref2_wikipedia_*.png,ref1_jdf_*.jpg'. Mutually exclusive with --pulid-ref.",
    )
    p.add_argument(
        "--pulid-strength",
        type=float,
        default=1.0,
        help="PuLID identity strength applied at EACH ApplyPuLIDFlux2 node, 0.0=off, 1.0=standard, 2.0=aggressive (default 1.0). For multi-ref, consider lowering to 0.7-0.8.",
    )
    p.add_argument(
        "--reflatent-ref",
        help="filename of a reference image inside _pulid_refs/ for native Flux 2 ReferenceLatent. Mutually exclusive with --pulid-ref.",
    )
    p.add_argument(
        "--reflatent-megapixels",
        type=float,
        default=1.0,
        help="Reference image is scaled to this many megapixels before VAE encoding (default 1.0).",
    )
    args = p.parse_args()

    if not args.all and not args.post:
        p.error("specify --post POST_ID or --all")

    pulid_refs_list = None
    if args.pulid_refs:
        pulid_refs_list = [s.strip() for s in args.pulid_refs.split(",") if s.strip()]
        if len(pulid_refs_list) < 2:
            p.error("--pulid-refs needs at least 2 filenames (else use --pulid-ref)")

    render(
        args.personality,
        args.post,
        args.seed,
        args.all,
        variant_id=args.variant,
        all_variants=args.all_variants,
        pulid_ref=args.pulid_ref,
        pulid_strength=args.pulid_strength,
        reflatent_ref=args.reflatent_ref,
        reflatent_megapixels=args.reflatent_megapixels,
        pulid_refs=pulid_refs_list,
        steps_override=args.steps,
        width_override=args.width,
        height_override=args.height,
    )


if __name__ == "__main__":
    main()
