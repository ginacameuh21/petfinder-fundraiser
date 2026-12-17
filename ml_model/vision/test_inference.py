"""F2-3 Phase 6 — Test inference pada model gabungan (models/vision_mobilenetv3.pth)."""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd
import torch

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from ml_model.vision.combine import PawFundVisionModel
from ml_model.vision.preprocess import get_eval_transforms, load_image

SPLIT_DIR = PROJECT_ROOT / "data" / "processed" / "splits"
MODELS_DIR = PROJECT_ROOT / "models"
ADOPT_IMG_DIR = PROJECT_ROOT / "petfinder-adoption-prediction" / "train_images"
PAW_IMG_DIR = PROJECT_ROOT / "petfinder-pawpularity-score" / "train"


def main() -> None:
    from ml_model.vision.backbone import get_backbone

    model = PawFundVisionModel(get_backbone())
    model.load_state_dict(torch.load(MODELS_DIR / "vision_mobilenetv3.pth", map_location="cpu", weights_only=True))
    model.eval()

    tf = get_eval_transforms()

    # Test 1 — satu gambar adoption test
    a = pd.read_csv(SPLIT_DIR / "adoption_test.csv").iloc[0]
    a_tensor = load_image(ADOPT_IMG_DIR / a["filename_first_img"], tf).unsqueeze(0)
    with torch.no_grad():
        out_a = model(a_tensor)
    print(f"[test 1] adoption  p_condition = {out_a['p_condition'].item():.4f} "
          f"(true={a['condition_binary']})")

    # Test 2 — satu gambar pawpularity test
    p = pd.read_csv(SPLIT_DIR / "pawpularity_test.csv").iloc[0]
    p_tensor = load_image(PAW_IMG_DIR / p["filename"], tf).unsqueeze(0)
    with torch.no_grad():
        out_p = model(p_tensor)
    print(f"[test 2] pawpularity visual_appeal = {out_p['visual_appeal'].item():.4f} "
          f"(true={p['pawpularity_score']})")

    # Test 3 — batch 10 gambar mix, ukur waktu
    batch_paths = []
    a_test = pd.read_csv(SPLIT_DIR / "adoption_test.csv")
    p_test = pd.read_csv(SPLIT_DIR / "pawpularity_test.csv")
    for i in range(5):
        batch_paths.append(ADOPT_IMG_DIR / a_test.iloc[i]["filename_first_img"])
    for i in range(5):
        batch_paths.append(PAW_IMG_DIR / p_test.iloc[i]["filename"])
    batch = torch.stack([load_image(path, tf) for path in batch_paths])

    t0 = time.time()
    with torch.no_grad():
        out_b = model(batch)
    batch_ms = (time.time() - t0) * 1000

    t0 = time.time()
    with torch.no_grad():
        model(batch[:1])
    single_ms = (time.time() - t0) * 1000

    pc = out_b["p_condition"].numpy()
    va = out_b["visual_appeal"].numpy()
    assert ((pc >= 0) & (pc <= 1)).all() and ((va >= 0) & (va <= 1)).all()
    assert not (torch.isnan(out_b["p_condition"]).any() or torch.isnan(out_b["visual_appeal"]).any())

    print(f"[test 3] batch 10 → p_condition shape {tuple(pc.shape)}, visual_appeal shape {tuple(va.shape)}")
    print(f"         all outputs in [0,1], no NaN ✓")
    print(f"         batch 10 = {batch_ms:.1f} ms ({batch_ms/10:.1f} ms/gambar), single = {single_ms:.1f} ms")
    print(f"\nInference OK. Sample p_condition={out_a['p_condition'].item():.2f}, "
          f"visual_appeal={out_p['visual_appeal'].item():.2f}")


if __name__ == "__main__":
    main()
