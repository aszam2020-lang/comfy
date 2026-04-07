#!/usr/bin/env python3
"""
AZZOY Fashion Photography — ComfyUI Batch Generator

Loads workflow templates, injects prompts from prompts.json,
and queues them through ComfyUI's HTTP API.

Usage:
    python batch-generate.py                          # Generate all 35 images
    python batch-generate.py --type flat_lays          # Only flat lays (22 images)
    python batch-generate.py --type lookbook           # Only lookbook (6 images)
    python batch-generate.py --type details            # Only details (7 images)
    python batch-generate.py --id flat-01-cream        # Single specific image
    python batch-generate.py --host 192.168.1.10       # Custom ComfyUI host
    python batch-generate.py --port 8190               # Custom port
"""

import argparse
import copy
import json
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent

# Workflow type -> (workflow file, latent width, latent height, steps)
WORKFLOW_CONFIG = {
    "flat_lays": ("flat-lay-workflow.json", 832, 1024, 30),
    "lookbook":  ("lookbook-workflow.json",  832, 1024, 40),
    "details":   ("detail-workflow.json",    1024, 1024, 40),
}

# Node IDs in the API format (these match our workflow structure)
NODE_CHECKPOINT = "1"
NODE_POSITIVE_PROMPT = "2"
NODE_NEGATIVE_PROMPT = "3"
NODE_LATENT = "4"
NODE_KSAMPLER = "5"
NODE_VAE_DECODE = "6"
NODE_SAVE_IMAGE = "7"


def load_json(path: Path) -> dict:
    with open(path) as f:
        return json.load(f)


def ui_workflow_to_api(workflow: dict) -> dict:
    """Convert a ComfyUI UI-format workflow to the API prompt format.

    The UI format has 'nodes' with visual layout info. The API format
    is a flat dict keyed by node ID with 'class_type' and 'inputs'.
    """
    api = {}
    # Build a map of node id -> node for lookup
    node_map = {n["id"]: n for n in workflow["nodes"]}

    # Build link map: link_id -> (source_node_id, source_slot)
    link_map = {}
    for link in workflow.get("links", []):
        # link format: [link_id, source_node, source_slot, target_node, target_slot, type]
        link_id, src_node, src_slot = link[0], link[1], link[2]
        link_map[link_id] = (src_node, src_slot)

    for node in workflow["nodes"]:
        if node["type"] == "Note":
            continue

        node_id = str(node["id"])
        class_type = node.get("properties", {}).get("Node name for S&R", node["type"])

        inputs = {}

        # Process widget values based on class type
        widgets = node.get("widgets_values", [])
        if class_type == "CheckpointLoaderSimple" and widgets:
            inputs["ckpt_name"] = widgets[0]
        elif class_type == "CLIPTextEncode" and widgets:
            inputs["text"] = widgets[0]
        elif class_type in ("EmptyLatentImage", "EmptySD3LatentImage") and len(widgets) >= 3:
            inputs["width"] = widgets[0]
            inputs["height"] = widgets[1]
            inputs["batch_size"] = widgets[2]
        elif class_type == "KSampler" and len(widgets) >= 7:
            inputs["seed"] = widgets[0]
            inputs["steps"] = widgets[2]
            inputs["cfg"] = widgets[3]
            inputs["sampler_name"] = widgets[4]
            inputs["scheduler"] = widgets[5]
            inputs["denoise"] = widgets[6]
        elif class_type == "SaveImage" and widgets:
            inputs["filename_prefix"] = widgets[0]

        # Process input connections (links from other nodes)
        for inp in node.get("inputs", []):
            link_id = inp.get("link")
            if link_id is not None and link_id in link_map:
                src_node_id, src_slot = link_map[link_id]
                inputs[inp["name"]] = [str(src_node_id), src_slot]

        api[node_id] = {
            "class_type": class_type,
            "inputs": inputs,
        }

    return api


def queue_prompt(api_prompt: dict, host: str, port: int) -> dict:
    """Send a prompt to ComfyUI's /prompt endpoint."""
    url = f"http://{host}:{port}/prompt"
    data = json.dumps({"prompt": api_prompt}).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())
    except urllib.error.URLError as e:
        print(f"  ERROR: Could not connect to ComfyUI at {url}: {e}")
        sys.exit(1)


def build_api_prompt(workflow_type: str, prompt_text: str, filename_prefix: str, seed: int = 0) -> dict:
    """Build an API-format prompt from a workflow template and prompt text."""
    wf_file, width, height, steps = WORKFLOW_CONFIG[workflow_type]
    wf_path = SCRIPT_DIR / wf_file
    workflow = load_json(wf_path)
    api = ui_workflow_to_api(workflow)

    # Override the positive prompt
    api[NODE_POSITIVE_PROMPT]["inputs"]["text"] = prompt_text

    # Override filename prefix
    api[NODE_SAVE_IMAGE]["inputs"]["filename_prefix"] = filename_prefix

    # Override latent dimensions
    api[NODE_LATENT]["inputs"]["width"] = width
    api[NODE_LATENT]["inputs"]["height"] = height

    # Override steps
    api[NODE_KSAMPLER]["inputs"]["steps"] = steps

    # Set seed (0 = random via ComfyUI)
    if seed > 0:
        api[NODE_KSAMPLER]["inputs"]["seed"] = seed

    return api


def main():
    parser = argparse.ArgumentParser(description="AZZOY ComfyUI Batch Generator")
    parser.add_argument("--host", default="127.0.0.1", help="ComfyUI server host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8188, help="ComfyUI server port (default: 8188)")
    parser.add_argument("--type", choices=["flat_lays", "lookbook", "details", "all"], default="all",
                        help="Which shot type to generate (default: all)")
    parser.add_argument("--id", type=str, default=None, help="Generate a single image by prompt ID")
    parser.add_argument("--dry-run", action="store_true", help="Print prompts without queuing")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay in seconds between queue submissions")
    args = parser.parse_args()

    prompts_path = SCRIPT_DIR / "prompts.json"
    prompts_data = load_json(prompts_path)

    # Collect all prompts to process
    jobs = []
    type_map = {
        "flat_lays": ("flat_lays", prompts_data["flat_lays"]),
        "lookbook":  ("lookbook",  prompts_data["lookbook"]),
        "details":   ("details",   prompts_data["details"]),
    }

    types_to_run = [args.type] if args.type != "all" else ["flat_lays", "lookbook", "details"]

    for shot_type in types_to_run:
        wf_type, prompt_list = type_map[shot_type]
        for entry in prompt_list:
            if args.id and entry["id"] != args.id:
                continue
            jobs.append((wf_type, entry))

    if not jobs:
        if args.id:
            print(f"No prompt found with ID '{args.id}'")
            print("Available IDs:")
            for t in ["flat_lays", "lookbook", "details"]:
                for e in prompts_data[t]:
                    print(f"  {e['id']}")
        sys.exit(1)

    print(f"AZZOY Fashion Photography Generator")
    print(f"{'=' * 50}")
    print(f"Server: http://{args.host}:{args.port}")
    print(f"Jobs: {len(jobs)}")
    print(f"Dry run: {args.dry_run}")
    print()

    for i, (wf_type, entry) in enumerate(jobs, 1):
        prompt_id = entry["id"]
        prompt_text = entry["prompt"]
        filename_prefix = entry["filename_prefix"]

        print(f"[{i}/{len(jobs)}] {prompt_id}")
        print(f"  File: {filename_prefix}")

        api_prompt = build_api_prompt(wf_type, prompt_text, filename_prefix)

        if args.dry_run:
            print(f"  Prompt: {prompt_text[:100]}...")
            print()
            continue

        result = queue_prompt(api_prompt, args.host, args.port)
        prompt_queue_id = result.get("prompt_id", "unknown")
        print(f"  Queued: {prompt_queue_id}")
        print()

        if i < len(jobs):
            time.sleep(args.delay)

    print(f"{'=' * 50}")
    if args.dry_run:
        print(f"Dry run complete. {len(jobs)} prompts ready to queue.")
    else:
        print(f"All {len(jobs)} prompts queued successfully.")
        print(f"Images will be saved to: ComfyUI/output/AZZOY/")


if __name__ == "__main__":
    main()
