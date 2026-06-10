"""Convert RVC .pth to ONNX format (standalone).

Usage:
    python convert_rvc_onnx.py <model.pth> [--output <output.onnx>]

This uses the official RVC ONNX export code from:
    https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI
"""

import sys
import os
from pathlib import Path

# Add rvc_infer to path so infer_pack is importable
sys.path.insert(0, str(Path(__file__).parent / "rvc_infer"))

import torch
import onnx
import onnxsim
from infer_pack.models_onnx import SynthesizerTrnMsNSFsidM


def export_onnx(model_path: str, exported_path: str):
    print(f"[loading] {model_path}")
    cpt = torch.load(model_path, map_location="cpu")

    # Fix config: set n_speakers from embedding weight
    cpt["config"][-3] = cpt["weight"]["emb_g.weight"].shape[0]
    vec_channels = 256 if cpt.get("version", "v1") == "v1" else 768

    print(f"[info] Version: {cpt.get('version', 'v1')}, vec_channels: {vec_channels}")

    # Dummy inputs for ONNX tracing
    test_phone = torch.rand(1, 200, vec_channels)
    test_phone_lengths = torch.tensor([200]).long()
    test_pitch = torch.randint(size=(1, 200), low=5, high=255)
    test_pitchf = torch.rand(1, 200)
    test_ds = torch.LongTensor([0])
    test_rnd = torch.rand(1, 192, 200)

    device = "cpu"

    print("[building] Model architecture...")
    net_g = SynthesizerTrnMsNSFsidM(
        *cpt["config"], is_half=False, version=cpt.get("version", "v1")
    )
    net_g.load_state_dict(cpt["weight"], strict=False)
    net_g.eval()

    input_names = ["phone", "phone_lengths", "pitch", "pitchf", "ds", "rnd"]
    output_names = ["audio"]

    print(f"[exporting] ONNX to {exported_path}...")
    torch.onnx.export(
        net_g,
        (
            test_phone.to(device),
            test_phone_lengths.to(device),
            test_pitch.to(device),
            test_pitchf.to(device),
            test_ds.to(device),
            test_rnd.to(device),
        ),
        exported_path,
        dynamic_axes={
            "phone": [1],
            "pitch": [1],
            "pitchf": [1],
            "rnd": [2],
        },
        do_constant_folding=False,
        opset_version=18,
        verbose=False,
        input_names=input_names,
        output_names=output_names,
    )

    print("[simplifying] Running onnxsim...")
    model, _ = onnxsim.simplify(exported_path)
    onnx.save(model, exported_path)

    size_mb = os.path.getsize(exported_path) / 1024 / 1024
    print(f"[done] {exported_path} ({size_mb:.1f} MB)")


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("pth_path")
    parser.add_argument("--output", "-o", default=None)
    args = parser.parse_args()

    pth = Path(args.pth_path)
    if not pth.exists():
        print(f"[error] File not found: {pth}")
        sys.exit(1)

    output = args.output or str(pth.parent / (pth.stem + ".onnx"))

    try:
        export_onnx(str(pth), output)
    except Exception as e:
        print(f"[error] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
