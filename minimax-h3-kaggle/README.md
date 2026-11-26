# 🔥 MiniMax H3 — Kaggle One-Click (best face consistency)

Free T4×2 GPU. **Ek cell, Run All, video ready.** ModelComfyUI + reference image
se face, hairstyle, outfit aur background same rehte hain — `ref_image_size="max"`
isliye use kiya hai (identity fidelity ke liye sabse achha option).

> Based on the [zaihouse MiniMax-H3 Kaggle guide](https://blog.zaihouse.com/en/posts/kaggle-minimax-h3-video/),
> with automatic video generation added (no manual JSON import / prompt / Queue needed).

---

## ⚡ 4 steps (one click at the end)

### 1. Kaggle pe 5 model files ka Dataset banao
Kaggle → **Datasets → + New Dataset** → name `minimaxh3`, **Private**.
Ye 5 files upload karo (naam bilkul same, case-sensitive):

| File | Size | Link |
|---|---|---|
| `MiniMax-H3-Ref2VA-Pruned-Q4_K_M.gguf` | 11.56 GB | [HF](https://huggingface.co/Abiray/MiniMax-H3-Pruned-GGUF/resolve/main/MiniMax-H3-Ref2VA-Pruned-Q4_K_M.gguf) |
| `Qwen3-VL-32B-Instruct-MiniMax-H3-L0-49-IQ4_XS.gguf` | 13.44 GB | [HF](https://huggingface.co/nif0/Qwen3-VL-32B-Instruct-MiniMax-H3-GGUF/resolve/main/Qwen3-VL-32B-Instruct-MiniMax-H3-L0-49-IQ4_XS.gguf) |
| `Qwen3-VL-32B-Instruct-MiniMax-H3-L0-49-mmproj-BF16.gguf` | 1.20 GB | [HF](https://huggingface.co/nif0/Qwen3-VL-32B-Instruct-MiniMax-H3-GGUF/resolve/main/Qwen3-VL-32B-Instruct-MiniMax-H3-L0-49-mmproj-BF16.gguf) |
| `minimax_h3_video_vae_fp16.safetensors` | 5.21 GB | [HF](https://huggingface.co/Comfy-Org/MiniMax-H3/resolve/main/vae/minimax_h3_video_vae_fp16.safetensors) |
| `minimax_h3_audio_vae_fp32.safetensors` | 605 MB | [HF](https://huggingface.co/Comfy-Org/MiniMax-H3/resolve/main/vae/minimax_h3_audio_vae_fp32.safetensors) |

Upload ke baad **New Version → tick "Make dataset available"** (warna mount nahi hoga).
~32 GB upload hota hai — raat ko shuru karo.

### 2. Apni reference photo do (character / face)
Sabse clear, front-facing photo use karo. Do me se koi ek:

- **GitHub (easy):** is folder me photo upload karo aur naam `reference.png` rakho.
  `config.py` ka `REF_IMAGE_URL` pahle se yahi point karta hai.
- **Kaggle:** notebook me `/kaggle/working/reference.png` upload karo,
  aur `config.py` me `REF_IMAGE_URL = ""` kar do.

⚠️ Photo ke bina video nahi banega. Background bhi reference se aata hai —
jo background video me chahiye, wahi photo me rakho.

### 3. Notebook import karo
Kaggle → **New Notebook → Import Notebook → GitHub** aur ye URL do:

```
https://raw.githubusercontent.com/phadmahadev-ops/ai-video-generator/main/minimax-h3-kaggle/Kaggle_OneClick.ipynb
```

Ya directly iPad se: notebook kholo → cell ka poora code `one_click_cell.py`
se copy-paste kar do (sirf ek cell hai).

**Settings (zaroori):**
- Accelerator: **GPU T4 × 2**
- Internet: **On**
- Add Input: step 1 wala `minimaxh3` Dataset

### 4. Run All ☑️
Bas. Script khud karega:

1. tumhare GitHub repo se latest `config.py` pull
2. pinned ComfyUI + GGUF plugin install (version surprise nahi)
3. 5 models ko **symlink** (32 GB copy nahi — disk bachti hai)
4. reference photo prepare + upscale
5. ComfyUI start + health check (7+ nodes)
6. Cloudflare tunnel → UI aur direct-download links
7. H3 ref2va workflow **API se automatically queue**, mp4 download
8. output → `/kaggle/working/output/`

Pehle run me 5–15 min lag sakte hain (model load + 20 steps).

---

## 🎯 Face/character consistency ke liye settings

`config.py` me ye already best value par hain:

| Setting | Value | Kyun |
|---|---|---|
| `REF_IMAGE_SIZE` | `"max"` | Reference 2048px short-edge tak jaati hai → **best identity**. `"match"` fast hai par face thoda drift karta hai. |
| `PROMPT` | identity-lock template | "same face, no deformation, no morphing, static camera, no cuts" — built-in. |
| `STEPS` | `20` | 12 se zyada clean. |
| `LENGTH` | `124` | ~5 sec, model ke trained range (124–362) me. |
| `SEEDS` | `[123456789]` | Ek se zyada seed = 2-3 takes; sab save hote hain, best pick karo. |

Ek se zyada take chahiye: `SEEDS = [123456789, 42, 777]`.
Hardar 5 sec ka extra GPU time lagega. `submitted_prompt_takeN.json` me exact
prompt dekh sakte ho.

### ⚠️ Hindi dialog
MiniMax H3 **Hindi support nahi karta** (11 languages, Hindi nahi).
`SPEECH_TEXT` English me likho. Hindi chahiye to pehle H3 se video banao,
phir kisi TTS/dub tool se Hindi audio replace kar lo. Lip-sync ke liye
English/roman words best hain.

---

## 📂 Files

| File | Kaam |
|---|---|
| `Kaggle_OneClick.ipynb` | Import karo Kaggle me — sirf ek cell, Run All |
| `one_click_cell.py` | Agar notebook import na ho to ye cell copy-paste karo |
| `config.py` | **Sirf yahi edit karo** — photo, speech, seeds, size |
| `run_pipeline.py` | Poora automation (setup → tunnel → generate → save) |
| `workflow_ui.json` | Manual ComfyUI use ke liye UI workflow (LoadImage → Queue Prompt) |

---

## 🆘 Troubleshooting

| Problem | Fix |
|---|---|
| `Dataset folder not found` | Settings → Add Input; ya `config.py` me `DATASET_SLUG = "yourname/minimaxh3"` |
| `No reference image found` | GitHub me `reference.png` ya Kaggle me `/kaggle/working/reference.png` |
| `Missing ComfyUI nodes` | Script purane pinned commits use karta hai; `comfyui-h3.log` ke last 100 lines dekho |
| Tunnel link na aaye | Internet On karo; `cloudflared-h3.log` dekho |
| Video slow / OOM | `REF_IMAGE_SIZE = "match"`, `WIDTH=512`, `HEIGHT=288`, `STEPS=12` |
| Face badal raha hai | Clear front photo, `REF_IMAGE_SIZE="max"`, `SEEDS` me se best take chuno |

Output Kaggle ke right sidebar me `/kaggle/working/output` se download kar sakte ho,
ya print hua **Direct download link** kholo.

License: MiniMax model terms apne aap check karo (commercial use se pehle).
