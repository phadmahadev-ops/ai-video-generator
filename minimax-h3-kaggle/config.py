# ==============================================================================
#  MiniMax H3  -  KAGGLE ONE-CLICK CONFIG
#  Edit this file on GitHub (pencil icon) before you run the Kaggle notebook.
#  Har baar Kaggle cell clone/pull karega, matlab hamesha yahi settings chalengi.
# ==============================================================================

# ---- 1) Model Dataset -------------------------------------------------------
# Apna Kaggle Dataset slug yahan do: "your-kaggle-username/minimaxh3"
# Khaali chhod do (auto) to script /kaggle/input ko apne aap scan kar lega.
DATASET_SLUG = ""            # example: "phadmahadev-ops/minimaxh3"

# ---- 2) Reference photo (FACE / CHARACTER) ---------------------------------
# SABSE IMPORTANT: jis character ka video chahiye, uski clear front photo do.
# Option A (easy): photo ko GitHub par is folder me upload karo:
#                  minimax-h3-kaggle/reference.png
#                  (URL neeche already set hai, bas file name ref.png rakho)
# Option B: public image URL yahan do.
# Option C: Kaggle me /kaggle/working/reference.png upload karo (URL khaali kar do).
REF_IMAGE_URL = (
    "https://raw.githubusercontent.com/phadmahadev-ops/ai-video-generator/"
    "main/minimax-h3-kaggle/reference.png"
)
REF_IMAGE_FILE = ""          # optional local/dataset path, e.g. "/kaggle/working/photo.jpg"

# Chhoti photo ko thoda upscale karein (H3 khud sirf downscale karta hai).
UPSCALE_SMALL_REFS = True
MIN_REF_SHORT_EDGE = 768

# ---- 3) What the person says ----------------------------------------------
# H3 abhi Hindi support nahi karta. Hindi bolni hai to English/roman me likho
# aur baad me TTS se dub kar lo. Prompt English me hi best chalta hai.
SPEECH_TEXT = "Hello everyone, welcome to my channel."
VOICE = "male"               # "male" ya "female"

# Apna poora custom prompt yahan likho (optional). Khaali = neeche ka
# identity-lock prompt apne aap banta hai (face drift rokne ke liye best).
PROMPT = ""

# ---- 4) Quality / consistency settings ------------------------------------
# "max" = reference image 2048px tak use hoti hai => best face matching.
# "match" = tez, lekin identity thodi kam stable. Face ke liye "max" rakho.
REF_IMAGE_SIZE = "max"       # "max" (best face) | "match" (faster)

WIDTH = 640                  # 32 ke multiple me auto-round hoga
HEIGHT = 384                 # 32 ke multiple me auto-round hoga
LENGTH = 124                 # ~5 sec; 17k+5 grid me auto-snap hoga
FPS = 24
STEPS = 20                   # 20 = clean, 12 = fast
SAMPLER = "res_multistep"
SCHEDULER = "simple"

# Alag seeds = alag "takes". Best choose karne ke liye 2-3 rakho (extra GPU time).
SEEDS = [123456789]

# ---- 5) Output / preview --------------------------------------------------
OUTPUT_DIR = "/kaggle/working/output"
EXPOSE_UI = True             # ComfyUI ka public trycloudflare link print kare
EXPOSE_DOWNLOADS = True      # output folder ka direct download link print kare

# File names (badlo mat jab tak pata na ho kya kar rahe ho)
UNET_FILE = "MiniMax-H3-Ref2VA-Pruned-Q4_K_M.gguf"
CLIP_FILE = "Qwen3-VL-32B-Instruct-MiniMax-H3-L0-49-IQ4_XS.gguf"
MMproj_FILE = "Qwen3-VL-32B-Instruct-MiniMax-H3-L0-49-mmproj-BF16.gguf"
VIDEO_VAE_FILE = "minimax_h3_video_vae_fp16.safetensors"
AUDIO_VAE_FILE = "minimax_h3_audio_vae_fp32.safetensors"
