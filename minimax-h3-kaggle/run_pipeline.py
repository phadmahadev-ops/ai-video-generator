"""
MiniMax-H3  ->  Kaggle one-click pipeline
=========================================
Setup ComfyUI (pinned), symlink the 5 GGUF/VAE models from a Kaggle Dataset,
launch ComfyUI + Cloudflare tunnel, build an API-format H3 ref2va workflow,
queue it, wait for the mp4, and copy everything into /kaggle/working/output.

Designed to be imported by Kaggle_OneClick.ipynb (one cell -> Run All).
Nothing here writes to the model Dataset; ComfyUI only reads via symlinks.
"""
from __future__ import annotations

import ast
import glob as _glob
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import sysconfig
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path("/kaggle/working")
REPO_DIR = Path(os.environ.get("H3_REPO_DIR", str(ROOT / "ai-video-generator")))
PACK_DIR = REPO_DIR / "minimax-h3-kaggle"
COMFY = ROOT / "ComfyUI-H3"
COMFY_COMMIT = "8cfe5e1ecb97512dea8deaac15e1228d7e6feeb1"
GGUF_COMMIT = "b6a9358c40e0f36febd6b1b06ec3d1cd0fa82ce7"
CLOUDFLARED_URL = (
    "https://github.com/cloudflare/cloudflared/releases/latest/download/"
    "cloudflared-linux-amd64"
)


def log(*parts):
    print(*parts, flush=True)


def run(*args, **kwargs):
    log("+", " ".join(str(a) for a in args))
    subprocess.run(args, check=True, **kwargs)


# ---------------------------------------------------------------------------
# config
# ---------------------------------------------------------------------------
def load_config():
    spec = importlib.util.spec_from_file_location("h3_config", PACK_DIR / "config.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("config.py not found at " + str(PACK_DIR))
    cfg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cfg)
    return cfg


# ---------------------------------------------------------------------------
# 1/7  locate the model Dataset
# ---------------------------------------------------------------------------
def find_data_dir(cfg):
    names = [
        cfg.UNET_FILE, cfg.CLIP_FILE, cfg.MMproj_FILE,
        cfg.VIDEO_VAE_FILE, cfg.AUDIO_VAE_FILE,
    ]
    candidates = []
    if getattr(cfg, "DATASET_SLUG", "").strip():
        slug = cfg.DATASET_SLUG.strip().strip("/")
        candidates += [
            Path("/kaggle/input/datasets") / slug,
            Path("/kaggle/input") / Path(slug).name,
        ]
    # legacy / auto-discovery
    candidates.append(Path("/kaggle/input/datasets/casper62985/minimaxh3"))
    for hit in _glob.glob("/kaggle/input/**/" + cfg.UNET_FILE, recursive=True):
        candidates.append(Path(hit).parent)

    seen = set()
    for c in candidates:
        c = c.resolve() if c.exists() else c
        if str(c) in seen:
            continue
        seen.add(str(c))
        if all((c / n).exists() for n in names):
            log("Dataset folder:", c)
            return c
    raise FileNotFoundError(
        "MiniMax-H3 model files not found. In Kaggle: Settings -> Add Input -> "
        "attach your Dataset containing all 5 files. Also check DATASET_SLUG in config.py."
    )


# ---------------------------------------------------------------------------
# 2/7  ComfyUI + GGUF plugin, pinned versions, deps
# ---------------------------------------------------------------------------
def setup_comfy():
    if not (COMFY / "main.py").exists():
        run("git", "clone", "https://github.com/Comfy-Org/ComfyUI.git", str(COMFY))
    run("git", "-C", str(COMFY), "checkout", "-q", COMFY_COMMIT)

    plugin = COMFY / "custom_nodes" / "ComfyUI-GGUF"
    if not plugin.exists():
        run("git", "clone", "https://github.com/Nif00/ComfyUI-GGUF.git", str(plugin))
    run("git", "-C", str(plugin), "checkout", "-q", GGUF_COMMIT)

    marker = ROOT / "h3-setup.done"
    signature = "|".join([
        sys.version.split()[0], COMFY_COMMIT, GGUF_COMMIT,
        getattr(sys.modules.get("torch"), "__version__", ""),
    ])
    if not marker.exists() or marker.read_text(encoding="utf-8") != signature:
        import importlib.metadata
        constraints = ROOT / "h3-constraints.txt"
        versions = []
        for package in ("torch", "torchvision", "torchaudio"):
            try:
                versions.append(package + "==" + importlib.metadata.version(package))
            except importlib.metadata.PackageNotFoundError:
                pass
        constraints.write_text("\n".join(versions), encoding="utf-8")
        run(
            sys.executable, "-m", "pip", "install", "--no-cache-dir", "-q",
            "-c", str(constraints),
            "-r", str(COMFY / "requirements.txt"),
            "-r", str(plugin / "requirements.txt"),
        )
        marker.write_text(signature, encoding="utf-8")
    else:
        log("Dependencies already installed in this session; skipping pip.")

    # Known Python 3.12 typing issue inside comfy_kitchen (safe + idempotent).
    package = Path(sysconfig.get_paths()["purelib"]) / "comfy_kitchen"
    if package.exists():
        for p in package.rglob("*.py"):
            original = p.read_text(encoding="utf-8")
            updated = re.sub(
                r"(?<![\w.])list\[(int|bool|float|str)\]",
                r"typing.List[\1]", original,
            )
            if updated == original:
                continue
            insert_at = 0
            try:
                for node in ast.parse(original).body:
                    if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                            and isinstance(node.value.value, str)):
                        insert_at = node.end_lineno
                    elif isinstance(node, ast.ImportFrom) and node.module == "__future__":
                        insert_at = node.end_lineno
                    else:
                        break
            except SyntaxError:
                continue
            lines = updated.splitlines(keepends=True)
            if "import typing\n" not in lines:
                lines.insert(insert_at, "import typing\n")
                updated = "".join(lines)
            p.write_text(updated, encoding="utf-8")

    run(
        sys.executable, "-c",
        "import torch, torch._dynamo, comfy_kitchen; "
        "assert torch.cuda.is_available(); print('CUDA / deps OK')",
    )


# ---------------------------------------------------------------------------
# 3/7  symlink models (never copy: saves 32 GB of Notebook disk)
# ---------------------------------------------------------------------------
def link_models(cfg, data):
    groups = {
        "unet": [cfg.UNET_FILE],
        "text_encoders": [cfg.CLIP_FILE, cfg.MMproj_FILE],
        "vae": [cfg.VIDEO_VAE_FILE, cfg.AUDIO_VAE_FILE],
    }
    for folder, names in groups.items():
        target = COMFY / "models" / folder
        target.mkdir(parents=True, exist_ok=True)
        for name in names:
            dest = target / name
            if dest.is_symlink() or dest.exists():
                dest.unlink()
            dest.symlink_to(data / name)
            log("   ", name, "->", data / name)


# ---------------------------------------------------------------------------
# 4/7  reference image -> ComfyUI/input/reference.png
# ---------------------------------------------------------------------------
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")


def _download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as f:
        shutil.copyfileobj(resp, f)


def prepare_reference(cfg, data):
    from PIL import Image, ImageOps

    sources = []
    if getattr(cfg, "REF_IMAGE_FILE", "").strip():
        sources.append(Path(cfg.REF_IMAGE_FILE).expanduser())
    url = getattr(cfg, "REF_IMAGE_URL", "").strip()
    if url:
        tmp = ROOT / "downloaded_reference"
        try:
            _download(url, tmp)
            sources.insert(0, tmp)
            log("Downloaded reference image from:", url)
        except Exception as exc:
            log("   ! URL failed:", repr(exc))
    sources += [ROOT / ("reference" + ext) for ext in IMAGE_EXTS]
    if data.exists():
        sources += sorted(p for p in data.iterdir() if p.suffix.lower() in IMAGE_EXTS)

    picked = None
    for src in sources:
        try:
            if not src.exists() or src.stat().st_size < 1024:
                continue
            with Image.open(src) as im:
                im.verify()
            picked = src
            break
        except Exception:
            continue
    if picked is None:
        raise FileNotFoundError(
            "No reference image found. Upload a clear front-facing photo as "
            "minimax-h3-kaggle/reference.png in the GitHub repo, or set "
            "REF_IMAGE_URL / REF_IMAGE_FILE in config.py."
        )

    with Image.open(picked) as im:
        img = ImageOps.exif_transpose(im).convert("RGB")
    short = min(img.size)
    if getattr(cfg, "UPSCALE_SMALL_REFS", True) and short < int(cfg.MIN_REF_SHORT_EDGE):
        scale = float(cfg.MIN_REF_SHORT_EDGE) / short
        size = (round(img.width * scale), round(img.height * scale))
        img = img.resize(size, Image.Resampling.LANCZOS)
        log("   Upscaled reference:", picked.name, img.size)

    (COMFY / "input").mkdir(parents=True, exist_ok=True)
    dest = COMFY / "input" / "reference.png"
    img.save(dest, format="PNG")
    shutil.copy2(dest, ROOT / "reference_used.png")
    log("Reference image:", picked, "->", dest, img.size)
    return picked


# ---------------------------------------------------------------------------
# 5/7  prompt
# ---------------------------------------------------------------------------
IDENTITY_PROMPT = """<Picture 1> is the ONLY person in this video and the ONLY speaker. Reproduce this person's exact identity in every single frame: identical face shape, eyes, nose, lips, eyebrows, skin tone, hairstyle, hair color, body and clothing, identical background. No face deformation, no identity drift, no morphing, no changing face, no outfit changes, no extra people. Static locked-off camera, eye-level medium close-up, front-facing, centered, one continuous shot, no cuts, no zoom, no camera movement. The person stays in exactly the same position and only makes subtle natural movements: a gentle blink, a slight head nod, natural breathing and realistic lip movement. The person speaks in a clear natural {voice} voice, perfectly lip-synced: "{speech}" Only this person speaks. No narrator, no music, no subtitles, no on-screen text, no other people, only faint room ambience."""


def build_prompt(cfg):
    text = (getattr(cfg, "PROMPT", "") or "").strip()
    if not text:
        text = IDENTITY_PROMPT.format(
            voice=getattr(cfg, "VOICE", "male"),
            speech=(getattr(cfg, "SPEECH_TEXT", "") or "").replace('"', "'"),
        )
    if "<Picture 1>" not in text:
        text = "<Picture 1> " + text
    return text


# ---------------------------------------------------------------------------
# 6/7  ComfyUI server + tunnels
# ---------------------------------------------------------------------------
def free_port(start):
    for port in range(start, start + 40):
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError("No free port in range " + str(start))


def get_object_info(port):
    last = None
    for _ in range(120):
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/object_info", timeout=5
            ) as resp:
                return json.load(resp)
        except Exception as exc:
            last = exc
            time.sleep(2)
    raise RuntimeError("ComfyUI did not start. Check " + str(ROOT / "comfyui-h3.log") + ": " + repr(last))


def start_cloudflared(binary, port, logname, label):
    logfile = ROOT / logname
    proc = subprocess.Popen(
        [str(binary), "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
        stdout=logfile.open("w"), stderr=subprocess.STDOUT,
    )
    for _ in range(90):
        text = logfile.read_text(errors="replace")
        m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", text)
        if m:
            log(label + ":", m.group())
            return proc, m.group()
        if proc.poll() is not None:
            raise RuntimeError(logname + " exited:\n" + text[-2000:])
        time.sleep(1)
    raise RuntimeError("No tunnel URL in " + logname)


def launch_services(cfg):
    port = free_port(8188)
    logfile = ROOT / "comfyui-h3.log"
    server = subprocess.Popen(
        [
            sys.executable, str(COMFY / "main.py"),
            "--listen", "127.0.0.1", "--port", str(port),
            "--lowvram", "--reserve-vram", "1", "--cpu-vae",
        ],
        cwd=str(COMFY), stdout=logfile.open("w"), stderr=subprocess.STDOUT,
    )
    info = get_object_info(port)

    required = [
        "UnetLoaderGGUF", "CLIPLoaderGGUF", "VAELoader", "LoadImage",
        "MiniMaxH3ReferenceToVideo", "BasicGuider", "RandomNoise",
        "KSamplerSelect", "BasicScheduler", "SamplerCustomAdvanced",
        "VAEDecode", "VAEDecodeAudio", "CreateVideo", "SaveVideo",
    ]
    missing = [n for n in required if n not in info]
    if missing:
        raise RuntimeError(
            "Missing ComfyUI nodes: " + ", ".join(missing)
            + "\nLast 100 log lines:\n" + "\n".join(logfile.read_text(errors="replace").splitlines()[-100:])
        )
    log("ComfyUI ready on port", port, "| all required nodes loaded.")

    tunnel = ROOT / "cloudflared"
    if not tunnel.exists():
        urllib.request.urlretrieve(CLOUDFLARED_URL, tunnel)
    tunnel.chmod(0o755)

    ui_url = None
    if getattr(cfg, "EXPOSE_UI", True):
        _, ui_url = start_cloudflared(tunnel, port, "cloudflared-h3.log", "ComfyUI UI link")

    download_url = None
    outdir = Path(cfg.OUTPUT_DIR)
    outdir.mkdir(parents=True, exist_ok=True)
    if getattr(cfg, "EXPOSE_DOWNLOADS", True):
        http_port = free_port(8200)
        subprocess.Popen(
            [sys.executable, "-m", "http.server", str(http_port),
             "--bind", "127.0.0.1", "--directory", str(outdir)],
            stdout=(ROOT / "http-server.log").open("w"), stderr=subprocess.STDOUT,
        )
        _, download_url = start_cloudflared(
            tunnel, http_port, "cloudflared-downloads.log", "Direct download link"
        )
    return port, info, ui_url, download_url


# ---------------------------------------------------------------------------
# 7/7  build API prompt, queue, wait, collect
# ---------------------------------------------------------------------------
def input_key(info, node, *candidates):
    spec = info[node].get("input", {})
    keys = []
    for group in ("required", "optional", "hidden"):
        keys += list(spec.get(group, {}).keys())
    for c in candidates:
        if c in keys:
            return c
    raise RuntimeError(f"Node {node}: none of {candidates} found. Keys: {keys}")


def ref_image_key(info):
    spec = info["MiniMaxH3ReferenceToVideo"].get("input", {})
    for group in ("required", "optional"):
        for key in spec.get(group, {}):
            if key.startswith("ref_images.") and "ref_image" in key:
                return key
    raise RuntimeError(
        "Could not find the reference-image input on MiniMaxH3ReferenceToVideo. "
        "Keys: " + str(spec)
    )


def snap(value, multiple, label):
    rounded = max(multiple, int(value) // multiple * multiple)
    if rounded != value:
        log(f"   {label}: {value} -> {rounded} (multiple of {multiple})")
    return rounded


def snap_length(value):
    n = max(5, int(value))
    while n % 17 != 5:
        n += 1
    if n != value:
        log(f"   length: {value} -> {n} (model grid 17k+5, ~{round(n/24, 2)}s)")
    return n


def build_api_prompt(info, cfg, seed, filename_prefix):
    h3 = "MiniMaxH3ReferenceToVideo"
    refkey = ref_image_key(info)
    w = snap(cfg.WIDTH, 32, "width")
    h = snap(cfg.HEIGHT, 32, "height")
    length = snap_length(cfg.LENGTH)

    return {
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {
            input_key(info, "UnetLoaderGGUF", "unet_name"): cfg.UNET_FILE,
        }},
        "2": {"class_type": "CLIPLoaderGGUF", "inputs": {
            input_key(info, "CLIPLoaderGGUF", "clip_name"): cfg.CLIP_FILE,
            input_key(info, "CLIPLoaderGGUF", "type"): "minimax",
        }},
        "3": {"class_type": "VAELoader", "inputs": {
            input_key(info, "VAELoader", "vae_name"): cfg.VIDEO_VAE_FILE,
        }},
        "4": {"class_type": "VAELoader", "inputs": {
            input_key(info, "VAELoader", "vae_name"): cfg.AUDIO_VAE_FILE,
        }},
        "5": {"class_type": "LoadImage", "inputs": {
            input_key(info, "LoadImage", "image"): "reference.png",
        }},
        "6": {"class_type": h3, "inputs": {
            input_key(info, h3, "clip"): ["2", 0],
            input_key(info, h3, "vae"): ["3", 0],
            input_key(info, h3, "audio_vae"): ["4", 0],
            input_key(info, h3, "prompt"): build_prompt(cfg),
            input_key(info, h3, "width"): w,
            input_key(info, h3, "height"): h,
            input_key(info, h3, "length"): length,
            input_key(info, h3, "ref_image_size"): getattr(cfg, "REF_IMAGE_SIZE", "max"),
            refkey: ["5", 0],
        }},
        "7": {"class_type": "BasicGuider", "inputs": {
            input_key(info, "BasicGuider", "model"): ["1", 0],
            input_key(info, "BasicGuider", "conditioning"): ["6", 0],
        }},
        "8": {"class_type": "RandomNoise", "inputs": {
            input_key(info, "RandomNoise", "noise_seed"): int(seed),
        }},
        "9": {"class_type": "KSamplerSelect", "inputs": {
            input_key(info, "KSamplerSelect", "sampler_name"): cfg.SAMPLER,
        }},
        "10": {"class_type": "BasicScheduler", "inputs": {
            input_key(info, "BasicScheduler", "scheduler"): cfg.SCHEDULER,
            input_key(info, "BasicScheduler", "steps"): int(cfg.STEPS),
            input_key(info, "BasicScheduler", "denoise"): 1.0,
        }},
        "11": {"class_type": "SamplerCustomAdvanced", "inputs": {
            input_key(info, "SamplerCustomAdvanced", "noise"): ["8", 0],
            input_key(info, "SamplerCustomAdvanced", "guider"): ["7", 0],
            input_key(info, "SamplerCustomAdvanced", "sampler"): ["9", 0],
            input_key(info, "SamplerCustomAdvanced", "sigmas"): ["10", 0],
            input_key(info, "SamplerCustomAdvanced", "latent_image"): ["6", 1],
        }},
        "12": {"class_type": "VAEDecode", "inputs": {
            input_key(info, "VAEDecode", "samples"): ["11", 0],
            input_key(info, "VAEDecode", "vae"): ["3", 0],
        }},
        "13": {"class_type": "VAEDecodeAudio", "inputs": {
            input_key(info, "VAEDecodeAudio", "samples"): ["11", 0],
            input_key(info, "VAEDecodeAudio", "vae"): ["4", 0],
        }},
        "14": {"class_type": "CreateVideo", "inputs": {
            input_key(info, "CreateVideo", "images"): ["12", 0],
            input_key(info, "CreateVideo", "fps"): float(cfg.FPS),
            input_key(info, "CreateVideo", "audio"): ["13", 0],
            input_key(info, "CreateVideo", "bit_depth"): 8,
            input_key(info, "CreateVideo", "color_space"): "sRGB",
        }},
        "15": {"class_type": "SaveVideo", "inputs": {
            input_key(info, "SaveVideo", "video"): ["14", 0],
            input_key(info, "SaveVideo", "filename_prefix"): filename_prefix,
            input_key(info, "SaveVideo", "format"): "mp4",
        }},
    }


def queue_prompt(port, prompt):
    payload = json.dumps({"prompt": prompt, "client_id": "kaggle-one-click"}).encode("utf-8")
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/prompt", data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        result = json.load(resp)
    if result.get("node_errors"):
        raise RuntimeError("Node validation errors: " + json.dumps(result["node_errors"], indent=2))
    return result["prompt_id"]


def wait_for_completion(port, prompt_id, timeout=7200):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/history/{prompt_id}", timeout=15
            ) as resp:
                history = json.load(resp)
        except Exception:
            time.sleep(4)
            continue
        entry = history.get(prompt_id)
        if entry:
            status = entry.get("status", {})
            if status.get("completed"):
                if status.get("status_str") == "error":
                    raise RuntimeError(
                        "Generation failed:\n" + json.dumps(entry.get("messages", []), indent=2)[:4000]
                    )
                return entry
        time.sleep(4)
    raise TimeoutError("Generation timed out. Check " + str(ROOT / "comfyui-h3.log"))


def collect_outputs(prefix, outdir):
    found = []
    for f in sorted(COMFY.glob("output/" + prefix + "*"), key=lambda p: p.stat().st_mtime):
        if f.suffix.lower() in (".mp4", ".webm", ".mkv", ".mov"):
            dest = Path(outdir) / f.name
            shutil.copy2(f, dest)
            found.append(dest)
            log("   Saved:", dest)
    return found


def main():
    t0 = time.time()
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("Kaggle Settings -> Accelerator must be GPU T4 x2.")
    log("GPU:", torch.cuda.get_device_name(0), "| PyTorch:", torch.__version__)

    cfg = load_config()
    log("[1/7] Locating model Dataset ...")
    data = find_data_dir(cfg)
    log("[2/7] Preparing pinned ComfyUI + ComfyUI-GGUF ...")
    setup_comfy()
    log("[3/7] Symlinking models (no disk copy) ...")
    link_models(cfg, data)
    log("[4/7] Preparing reference image ...")
    prepare_reference(cfg, data)
    log("[5/7] Starting ComfyUI + tunnels ...")
    port, info, ui_url, download_url = launch_services(cfg)

    outdir = Path(cfg.OUTPUT_DIR)
    outdir.mkdir(parents=True, exist_ok=True)
    all_outputs = []
    seeds = list(getattr(cfg, "SEEDS", [123456789]))
    for i, seed in enumerate(seeds, 1):
        prefix = f"H3_take{i}_seed{seed}"
        prompt = build_api_prompt(info, cfg, seed, prefix)
        dump = ROOT / f"submitted_prompt_take{i}.json"
        dump.write_text(json.dumps(prompt, indent=2), encoding="utf-8")
        log(f"[6/7] Queueing take {i}/{len(seeds)} | seed={seed} | {cfg.WIDTH}x{cfg.HEIGHT} | "
            f"ref_image_size={getattr(cfg, 'REF_IMAGE_SIZE', 'max')} ...")
        prompt_id = queue_prompt(port, prompt)
        wait_for_completion(port, prompt_id)
        got = collect_outputs(prefix, outdir)
        if not got:
            raise RuntimeError("No mp4 produced. Inspect " + str(ROOT / "comfyui-h3.log"))
        all_outputs += got

    log("[7/7] Done.")
    log("\n" + "=" * 70)
    log("VIDEO(S) READY:")
    for f in all_outputs:
        log("   ", f, f"({round(f.stat().st_size / 1024 / 1024, 1)} MB)")
    if ui_url:
        log("ComfyUI UI:", ui_url)
    if download_url:
        log("Download all files:", download_url)
    log("Submitted workflow JSON:", ROOT / "submitted_prompt_take1.json")
    log("Reference used:", ROOT / "reference_used.png")
    log("Logs:", ROOT / "comfyui-h3.log")
    log("Tip: Kaggle right sidebar -> /kaggle/working/output -> right-click -> Download.")
    log("Total time:", round((time.time() - t0) / 60, 1), "min")
    log("=" * 70)
    return all_outputs


if __name__ == "__main__":
    main()
