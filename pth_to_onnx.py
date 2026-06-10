"""Convert RVC .pth voice model to ONNX format.

Usage:
    python pth_to_onnx.py <model.pth> [--output <output.onnx>] [--device cpu|cuda]

Requires: torch, onnx, onnxruntime
Install: pip install torch onnx onnxruntime
"""

import argparse
import os
import sys
from pathlib import Path


def load_rvc_model(pth_path: str):
    """Load RVC .pth checkpoint and extract the generator model."""
    import torch

    checkpoint = torch.load(pth_path, map_location="cpu", weights_only=False)

    # RVC checkpoints typically have 'model' key containing the generator
    if isinstance(checkpoint, dict):
        if "model" in checkpoint:
            model_state = checkpoint["model"]
        elif "weight" in checkpoint:
            model_state = checkpoint["weight"]
        elif "state_dict" in checkpoint:
            model_state = checkpoint["state_dict"]
        else:
            # Try to find the model state dict by looking for known RVC keys
            # RVC generator has keys like 'emb_g.weight', 'enc_p.*', 'dec.*'
            model_state = checkpoint
    else:
        model_state = checkpoint

    # Print info
    print(f"[info] Checkpoint type: {type(checkpoint)}")
    if isinstance(checkpoint, dict):
        print(f"[info] Keys: {list(checkpoint.keys())[:10]}")
    print(f"[info] State dict entries: {len(model_state)}")

    # Determine if v1 or v2 based on key names
    is_v2 = any("emb_g" in k for k in model_state.keys())
    print(f"[info] Model version: {'v2' if is_v2 else 'v1'}")

    return model_state, is_v2


def build_rvc_v1_generator(state_dict):
    """Build RVC v1 generator from state dict."""
    import torch
    import torch.nn as nn

    class RVCGeneratorV1(nn.Module):
        def __init__(self):
            super().__init__()
            # We'll build dynamically from state dict keys
            pass

        def forward(self, x, f0):
            raise NotImplementedError("Dynamic forward not implemented")

    # Try to build using known RVC architecture
    from collections import OrderedDict

    # Build a simple wrapper that just returns the state dict
    # The actual ONNX export needs a concrete model structure

    return state_dict


def convert_pth_to_onnx(pth_path: str, output_path: str, device: str = "cpu"):
    """Convert RVC .pth to ONNX.

    RVC models consist of:
    - A content encoder (from HuBERT features)
    - A generator (produces audio features)

    The ONNX export wraps the generator with standard input shapes.
    """
    import torch

    pth_path = Path(pth_path)
    if not pth_path.exists():
        print(f"[error] File not found: {pth_path}")
        return False

    print(f"[loading] {pth_path}")
    checkpoint = torch.load(str(pth_path), map_location="cpu", weights_only=False)

    if not isinstance(checkpoint, dict):
        print("[error] Unexpected checkpoint format")
        return False

    # Detect model version
    if "model" in checkpoint:
        model_state = checkpoint["model"]
    elif "weight" in checkpoint:
        model_state = checkpoint["weight"]
    else:
        model_state = checkpoint

    print(f"[info] Model keys sample: {list(model_state.keys())[:5]}")

    # Determine architecture
    sample_keys = list(model_state.keys())
    is_v2 = any("emb_g" in k for k in sample_keys)

    # For ONNX export, we build a torch module from the state dict
    # RVC uses a custom architecture, so we need to reconstruct it

    try:
        # Import RVC architecture modules if available
        sys.path.insert(0, str(Path(__file__).parent))
        try:
            from rvc_model import SynthesizerTrn
            print("[info] Using local rvc_model module")
        except ImportError:
            print("[error] Cannot find RVC model architecture module.")
            print("[hint] The RVC model architecture is needed for ONNX export.")
            print("[hint] Please provide the rvc_model.py or synthesizer module.")
            return False

        # Build model
        # Determine model config from checkpoint
        n_speakers = checkpoint.get("n_speakers", 1)
        c_in = checkpoint.get("c_in", 768)  # HuBERT feature dim
        c_out = checkpoint.get("c_out", 512)

        # Build model based on version
        if is_v2:
            model = SynthesizerTrn(
                c_in,
                c_out,
                n_speakers=n_speakers,
                version="v2",
            )
        else:
            model = SynthesizerTrn(
                c_in,
                c_out,
                n_speakers=n_speakers,
                version="v1",
            )

        model.load_state_dict(model_state, strict=False)
        model.eval()
        model.to(device)

        # Dummy inputs for ONNX export
        # RVC input: HuBERT features (1, T, 768) + F0 (1, T)
        T = 50  # arbitrary time dimension
        dummy_hubert = torch.randn(1, T, c_in, device=device)
        dummy_f0 = torch.randn(1, T, device=device)
        dummy_sid = torch.zeros(1, dtype=torch.long, device=device)

        print(f"[exporting] ONNX to {output_path}...")

        torch.onnx.export(
            model,
            (dummy_hubert, dummy_f0, dummy_sid),
            output_path,
            input_names=["hubert_features", "f0", "speaker_id"],
            output_names=["audio_features"],
            dynamic_axes={
                "hubert_features": {0: "batch", 1: "time"},
                "f0": {0: "batch", 1: "time"},
                "speaker_id": {0: "batch"},
                "audio_features": {0: "batch", 1: "time"},
            },
            opset_version=15,
            do_constant_folding=True,
        )

        size_mb = os.path.getsize(output_path) / 1024 / 1024
        print(f"[done] Exported: {output_path} ({size_mb:.1f} MB)")
        return True

    except Exception as e:
        print(f"[error] ONNX export failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    parser = argparse.ArgumentParser(description="Convert RVC .pth to ONNX")
    parser.add_argument("pth_path", help="Path to .pth model file")
    parser.add_argument("--output", "-o", help="Output .onnx path")
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda"],
                        help="Device for export (default: cpu)")
    parser.add_argument("--info-only", action="store_true",
                        help="Only print model info, don't export")
    args = parser.parse_args()

    if args.info_only:
        state_dict, is_v2 = load_rvc_model(args.pth_path)
        return

    if args.output is None:
        p = Path(args.pth_path)
        args.output = str(p.parent / (p.stem + ".onnx"))

    success = convert_pth_to_onnx(args.pth_path, args.output, args.device)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
