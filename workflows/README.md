# AZZOY Fashion Photography — ComfyUI Workflows

Photorealistic fashion photography workflows for AZZOY luxury menswear, launching October 2026 from Cairo, Egypt.

## What's Included

| File | Description |
|---|---|
| `flat-lay-workflow.json` | Flat lay product shots — 4:5 ratio, 30 steps, 832×1024 |
| `lookbook-workflow.json` | On-model lookbook shots — 4:5 ratio, 40 steps, 832×1024 |
| `detail-workflow.json` | Macro detail shots — 1:1 ratio, 40 steps, 1024×1024 |
| `prompts.json` | All 35 image prompts (22 flat lays + 6 lookbook + 7 detail) |
| `batch-generate.py` | Python script to batch-queue all prompts through ComfyUI API |

## Prerequisites

- **ComfyUI** installed and running
- **Python 3.8+** (for the batch script)
- **GPU**: 12GB+ VRAM recommended (fp8 model uses ~10GB)

## Model Setup

### Flux Dev (Recommended)

Download the Flux Dev fp8 checkpoint and place it in ComfyUI's models directory:

```
ComfyUI/models/checkpoints/flux1-dev-fp8.safetensors
```

**Download URL:**
https://huggingface.co/Comfy-Org/flux1-dev/resolve/main/flux1-dev-fp8.safetensors

> The workflows auto-download this model if you load them in ComfyUI's UI (it's listed in the workflow's `models` section).

### SDXL Fallback

If Flux is unavailable, edit each workflow JSON and change the checkpoint name:

```json
"widgets_values": ["sd_xl_base_1.0.safetensors"]
```

Also adjust KSampler settings for SDXL:
- **CFG**: Change from `1` to `7.5`
- **Steps**: Keep at 30-40
- **Sampler**: Change to `"dpmpp_2m"`
- **Scheduler**: Change to `"karras"`

Add a meaningful negative prompt to node 3 (the negative CLIP encode):
```
"widgets_values": ["blurry, low quality, blue tones, cold colors, logos, text, branding, studio background"]
```

SDXL checkpoint: https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0

## Usage

### Option 1: Load in ComfyUI UI

1. Start ComfyUI: `python main.py`
2. Open http://127.0.0.1:8188 in your browser
3. Drag any workflow JSON file onto the ComfyUI canvas
4. Edit the positive prompt text with the desired prompt from `prompts.json`
5. Click "Queue Prompt"

### Option 2: Batch Generate (All 35 Images)

```bash
# Start ComfyUI server first
python main.py --listen &

# Generate everything
python workflows/batch-generate.py

# Generate only flat lays
python workflows/batch-generate.py --type flat_lays

# Generate only lookbook shots
python workflows/batch-generate.py --type lookbook

# Generate only detail/macro shots
python workflows/batch-generate.py --type details

# Generate a single specific image
python workflows/batch-generate.py --id flat-01-cream

# Preview without generating
python workflows/batch-generate.py --dry-run

# Custom server address
python workflows/batch-generate.py --host 192.168.1.10 --port 8190
```

### Output Location

Images are saved to:
```
ComfyUI/output/AZZOY/flat-lay/    — 22 flat lay images
ComfyUI/output/AZZOY/lookbook/    — 6 lookbook images
ComfyUI/output/AZZOY/detail/      — 7 detail images
```

## Workflow Architecture

All three workflows share the same node structure:

```
CheckpointLoader → CLIP Encode (positive) ─┐
                 → CLIP Encode (negative) ──┤
EmptyLatentImage ───────────────────────────┤
                                            ├→ KSampler → VAEDecode → SaveImage
```

### Key Settings (Flux Dev)

| Parameter | Flat Lay | Lookbook | Detail |
|---|---|---|---|
| Steps | 30 | 40 | 40 |
| CFG | 1.0 | 1.0 | 1.0 |
| Sampler | euler | euler | euler |
| Scheduler | simple | simple | simple |
| Resolution | 832×1024 | 832×1024 | 1024×1024 |
| Aspect Ratio | 4:5 | 4:5 | 1:1 |

> Flux Dev ignores negative prompts (CFG 1.0 = unconditional generation). The negative prompt node exists for SDXL compatibility.

## Brand Visual Rules

- Hard natural light, one direction, deep shadows
- Warm tones ONLY — never blue, never cold
- Raw backgrounds: limestone, warm plaster, sandstone, raw linen
- No visible logos or branding on garments
- Warm natural skin tones
- Aesthetic reference: Loro Piana, Brunello Cucinelli campaigns

## Prompt IDs Reference

### Flat Lays (22)
`flat-01-cream`, `flat-01-stone`, `flat-01-nile`, `flat-02-parch`, `flat-02-night`, `flat-03-stone`, `flat-03-cream`, `flat-03-navy`, `flat-04-stone`, `flat-04-navy`, `flat-04-nile`, `flat-05-cream`, `flat-05-ash`, `flat-05-nile`, `flat-06-ash`, `flat-06-navy`, `flat-06-night`, `flat-07-night`, `flat-07-parch`, `flat-07-stone`, `flat-08-cream`, `flat-08-stone`, `flat-08-navy`

### Lookbook (6)
`look-01-introduction`, `look-02-opening-night`, `look-03-zamalek-saturday`, `look-04-winter-dinner`, `look-05-new-cairo-meeting`, `look-06-nile-side`

### Details (7)
`detail-01-zipper`, `detail-02-buttons`, `detail-03-brushed-cotton`, `detail-04-drawstring`, `detail-05-side-adjuster`, `detail-06-cashmere-knit`, `detail-07-brand-label`
