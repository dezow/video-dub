#!/usr/bin/env python3
"""
run_workflow.py — Convert a ComfyUI app-format workflow (with components) to
API format and submit it to the ComfyUI /prompt endpoint.

Usage:
    python run_workflow.py <workflow.json> [--api http://127.0.0.1:8188]

Handles:
  - Standard nodes (widgets_values → named inputs via object_info)
  - Component nodes (subgraph expansion + proxy widget mapping)
  - External connections (links between outer and inner nodes)
"""
import argparse
import json
import sys
import requests


def get_object_info(api_url: str) -> dict:
    resp = requests.get(f"{api_url}/object_info")
    resp.raise_for_status()
    return resp.json()


# Standard scalar types that have widgets (not node connections)
_WIDGET_TYPES = {"STRING", "INT", "FLOAT", "BOOLEAN", "COMBO", "COMFY_DYNAMICCOMBO_V3"}


def get_widget_names(class_type: str, object_info: dict) -> list[str]:
    """Return ordered widget parameter names for a node class."""
    if class_type not in object_info:
        return []
    info = object_info[class_type]
    inp = info.get("input", {})
    names = []
    for section in ["required", "optional"]:
        if section not in inp:
            continue
        for name, spec in inp[section].items():
            if not isinstance(spec, list) or len(spec) == 0:
                names.append(name)
                continue
            first = spec[0]
            # Combo dropdown (list of options) — IS a widget
            if isinstance(first, list):
                names.append(name)
                continue
            # Standard scalar types — ARE widgets
            if isinstance(first, str) and first in _WIDGET_TYPES:
                names.append(name)
                continue
            # Everything else (AUDIO, IMAGE, MODEL, LATENT, etc.) — node connections, NOT widgets
            if isinstance(first, str) and first.isupper():
                continue
            names.append(name)
    return names


def _get_dynamic_combo_info(class_type: str, param_name: str, object_info: dict) -> dict | None:
    """Return the COMFY_DYNAMICCOMBO_V3 spec if this param is a dynamic combo."""
    if class_type not in object_info:
        return None
    inp = object_info[class_type].get("input", {})
    for section in ["required", "optional"]:
        if section in inp and param_name in inp[section]:
            spec = inp[section][param_name]
            if isinstance(spec, list) and len(spec) > 0 and spec[0] == "COMFY_DYNAMICCOMBO_V3":
                return spec[1] if len(spec) > 1 else {}
    return None


def convert_node(node: dict, link_lookup: dict, object_info: dict,
                 id_remap: dict = None) -> dict:
    """Convert a single node from app format to API format."""
    class_type = node["type"]
    widget_vals = list(node.get("widgets_values") or [])
    node_inputs = node.get("inputs", [])

    api_inputs = {}

    # 1. Map widget values to parameter names
    widget_names = get_widget_names(class_type, object_info)
    vi = 0  # index into widget_vals
    for wi, wname in enumerate(widget_names):
        if vi >= len(widget_vals):
            break
        # Check if this is a COMFY_DYNAMICCOMBO_V3 (consumes multiple widget values)
        dc_info = _get_dynamic_combo_info(class_type, wname, object_info)
        if dc_info:
            selected_key = widget_vals[vi]
            vi += 1
            api_inputs[wname] = selected_key
            # Add sub-parameters with dotted names (V3 API format)
            options = dc_info.get("options", [])
            selected_opt = next((o for o in options if o.get("key") == selected_key), None)
            if selected_opt:
                sub_inputs = selected_opt.get("inputs", {}).get("required", {})
                for sub_name in sub_inputs:
                    if vi < len(widget_vals):
                        api_inputs[f"{wname}.{sub_name}"] = widget_vals[vi]
                        vi += 1
        else:
            api_inputs[wname] = widget_vals[vi]
            vi += 1

    # 2. Map link connections (skip boundary -10 refs — keep widget value instead)
    for inp in node_inputs:
        link_id = inp.get("link")
        if link_id is not None and link_id in link_lookup:
            l = link_lookup[link_id]
            if isinstance(l, dict):
                src_node = str(l["origin_id"])
                src_slot = l["origin_slot"]
            else:
                src_node = str(l[1])
                src_slot = l[2]
            # Skip virtual boundary node — widget value is already set
            if src_node == "-10":
                continue
            # Apply ID remap if provided
            if id_remap and src_node in id_remap:
                src_node = id_remap[src_node]

            api_inputs[inp["name"]] = [src_node, src_slot]

    return {"class_type": class_type, "inputs": api_inputs}


def expand_workflow(wf: dict, object_info: dict) -> dict:
    """Convert full app-format workflow (with components) to flat API prompt."""
    # Build outer link lookup: link_id → [id, src, src_slot, dst, dst_slot, type]
    outer_links = {l[0]: l for l in wf.get("links", [])}

    # Find component nodes and their definitions
    comp_defs = {}
    for sg in wf.get("definitions", {}).get("subgraphs", []):
        comp_defs[sg["id"]] = sg

    api_prompt = {}

    for node in wf["nodes"]:
        nid = str(node["id"])
        ntype = node["type"]

        # Check if this is a component node
        if ntype in comp_defs:
            comp = comp_defs[ntype]
            int_links = {l["id"]: l for l in comp["links"]}

            # Build mapping: component external input slot → (internal_target_node, internal_target_slot)
            comp_input_map = {}  # input_name → list of (target_node_id, target_slot)
            for ci in comp.get("inputs", []):
                targets = []
                for lid in ci.get("linkIds", []):
                    if lid in int_links:
                        l = int_links[lid]
                        targets.append((l["target_id"], l["target_slot"]))
                comp_input_map[ci["name"]] = targets

            # Build mapping: component output → internal source node
            comp_output_map = {}  # output_name → (source_node_id, source_slot)
            for co in comp.get("outputs", []):
                for lid in co.get("linkIds", []):
                    if lid in int_links:
                        l = int_links[lid]
                        comp_output_map[co["name"]] = (l["origin_id"], l["origin_slot"])

            # Add all internal nodes
            for inode in comp["nodes"]:
                inid = str(inode["id"])
                api_node = convert_node(inode, int_links, object_info)
                api_prompt[inid] = api_node

            # Wire external inputs into internal nodes
            for inp in node.get("inputs", []):
                link_id = inp.get("link")
                inp_name = inp["name"]
                if link_id is not None and link_id in outer_links:
                    ol = outer_links[link_id]
                    src_node = str(ol[1])
                    src_slot = ol[2]

                    # Find internal target(s) for this input
                    if inp_name in comp_input_map:
                        for target_nid, target_slot in comp_input_map[inp_name]:
                            if str(target_nid) in api_prompt:
                                # Find the exact input name at target_slot
                                target_node = next(
                                    (n for n in comp["nodes"] if n["id"] == target_nid), None
                                )
                                if target_node:
                                    # Match by link ID from the component input definition
                                    ci = next((c for c in comp.get("inputs", []) if c["name"] == inp_name), None)
                                    if ci:
                                        for lid in ci.get("linkIds", []):
                                            if lid in int_links:
                                                il = int_links[lid]
                                                if il["target_id"] == target_nid:
                                                    # Find input name by matching link
                                                    for ti in target_node.get("inputs", []):
                                                        if ti.get("link") == lid:
                                                            api_prompt[str(target_nid)]["inputs"][ti["name"]] = [src_node, src_slot]
                elif inp.get("widget") and inp_name in comp_input_map:
                    # This is a proxy widget (value set via widget, not connection)
                    # The widget value was already set via widgets_values on the outer node
                    # but outer node has no widget_values for components — values are on proxy targets
                    pass

            # Proxy widgets: map outer widget values to internal nodes
            proxy = node.get("properties", {}).get("proxyWidgets", [])
            # Get outer node's widget values (for components these come from the UI)
            # Component widget values are stored differently - they're on the proxy target nodes
            # The proxy just documents the mapping; actual values are already on internal nodes

            # Fix: redirect any outer node that connects TO the component output
            for ol_id, ol in outer_links.items():
                if ol[1] == node["id"]:  # src is this component node
                    # Find internal source for this output slot
                    out_slot = ol[2]
                    comp_outputs = node.get("outputs", [])
                    if out_slot < len(comp_outputs):
                        out_name = comp_outputs[out_slot]["name"]
                        if out_name in comp_output_map:
                            int_src, int_slot = comp_output_map[out_name]
                            # Redirect: any node receiving from component → receives from internal node
                            dst_nid = str(ol[3])
                            if dst_nid in api_prompt:
                                dst_node_def = next(
                                    (n for n in wf["nodes"] if n["id"] == ol[3]), None
                                )
                                if dst_node_def:
                                    for di in dst_node_def.get("inputs", []):
                                        if di.get("link") == ol_id:
                                            api_prompt[dst_nid]["inputs"][di["name"]] = [str(int_src), int_slot]
        else:
            # Standard node
            api_node = convert_node(node, outer_links, object_info)
            api_prompt[nid] = api_node

    # ── Post-processing ─────────────────────────────────────────────────────

    # Remove virtual nodes (-10 input, -20 output)
    for bad_id in ["-10", "-20"]:
        api_prompt.pop(bad_id, None)

    # Bypass Reroute nodes (visual-only pass-through)
    reroute_ids = [nid for nid, n in api_prompt.items() if n["class_type"] == "Reroute"]
    for rid in reroute_ids:
        reroute = api_prompt[rid]
        # Reroute has a single unnamed input "" that passes through
        src = None
        for inp_name, val in reroute["inputs"].items():
            if isinstance(val, list):
                src = val
                break
        if src:
            # Redirect all references to this reroute → original source
            for nid, node in api_prompt.items():
                for inp_name, val in node["inputs"].items():
                    if isinstance(val, list) and str(val[0]) == rid:
                        node["inputs"][inp_name] = src
        del api_prompt[rid]

    # Build component output redirect map: component_node_id → {slot: (internal_src_id, internal_src_slot)}
    comp_redirect = {}
    for node in wf["nodes"]:
        ntype = node["type"]
        if ntype not in comp_defs:
            continue
        comp = comp_defs[ntype]
        int_links_local = {l["id"]: l for l in comp["links"]}
        redirect = {}
        for co in comp.get("outputs", []):
            for lid in co.get("linkIds", []):
                if lid in int_links_local:
                    l = int_links_local[lid]
                    slot_idx = next(
                        (i for i, o in enumerate(node.get("outputs", [])) if o["name"] == co["name"]),
                        0,
                    )
                    redirect[slot_idx] = (str(l["origin_id"]), l["origin_slot"])
        comp_redirect[str(node["id"])] = redirect

    # Fix all references: replace component node IDs with internal output nodes
    for nid, node in api_prompt.items():
        for inp_name, val in list(node["inputs"].items()):
            if isinstance(val, list) and len(val) == 2:
                ref_node = str(val[0])
                ref_slot = val[1]
                # Redirect component references
                if ref_node in comp_redirect and ref_slot in comp_redirect[ref_node]:
                    int_src, int_slot = comp_redirect[ref_node][ref_slot]
                    node["inputs"][inp_name] = [int_src, int_slot]
                # Remove -10 boundary references (use widget default instead)
                elif ref_node == "-10":
                    del node["inputs"][inp_name]

    return api_prompt


def queue_prompt(api_url: str, prompt: dict) -> dict:
    resp = requests.post(f"{api_url}/prompt", json={"prompt": prompt})
    return resp.json()


def main():
    parser = argparse.ArgumentParser(description="Queue a ComfyUI workflow via API")
    parser.add_argument("workflow", help="Path to workflow JSON (app format)")
    parser.add_argument("--api", default="http://127.0.0.1:8188", help="ComfyUI API URL")
    parser.add_argument("--dry-run", action="store_true", help="Print API prompt without submitting")
    args = parser.parse_args()

    with open(args.workflow) as f:
        wf = json.load(f)

    print(f"[run_workflow] Loading object_info from {args.api}...")
    object_info = get_object_info(args.api)

    print(f"[run_workflow] Converting workflow ({len(wf.get('nodes', []))} outer nodes)...")
    api_prompt = expand_workflow(wf, object_info)
    print(f"[run_workflow] Expanded to {len(api_prompt)} API nodes")

    if args.dry_run:
        print(json.dumps(api_prompt, indent=2, ensure_ascii=False))
        return

    print(f"[run_workflow] Submitting prompt...")
    result = queue_prompt(args.api, api_prompt)

    if "prompt_id" in result:
        print(f"[run_workflow] Queued! prompt_id={result['prompt_id']}")
    else:
        print(f"[run_workflow] Error: {json.dumps(result, indent=2)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
