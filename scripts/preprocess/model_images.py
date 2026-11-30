"""모델 대표 이미지를 모은다: 기아 인증중고차의 공식 모델 이미지(모델·색별)를 받아 작게 줄여 assets/model_images/에 둔다.

매물 사진을 화면에 바로 쓸 수 없는 매물(기아 인증중고차는 사진이 장당 4MB라 카드에 쓰기 무겁다)에 쓴다.
파일 이름: 기아_{모델}_{색}.webp, 모델별로 가장 흔한 이미지는 기아_{모델}.webp. 색은 backend.db.color_group 값.
실행: uv run python scripts/preprocess/model_images.py (이미 받은 파일은 건너뜀)
"""

import io
import json
import shutil
import urllib.request
from collections import Counter

import pandas as pd
from PIL import Image

from backend.config import CARS_CSV, MODEL_IMAGE_DIR, ROOT
from backend.db import color_group

KIA_CDN = "https://cpo-cdn.kia.com/"
WIDTH = 640

cars = pd.read_csv(CARS_CSV, dtype={"id": str})
kia = cars[cars["source"] == "kia"].set_index("id")

# (모델, 색) → 공식 이미지 경로별 매물 수
counts = {}
path = sorted((ROOT / "data" / "processed" / "kia").glob("*.jsonl"))[-1]
for line in open(path, encoding="utf-8"):
    item = json.loads(line)
    image = ((item.get("detail") or {}).get("car") or {}).get("exteriorImagePath")
    if not image or str(item["id"]) not in kia.index:
        continue
    row = kia.loc[str(item["id"])]
    counts.setdefault((row["model_group"], color_group(row["color"])), Counter())[image] += 1


def save(image_path, target):
    if target.exists():
        return
    request = urllib.request.Request(KIA_CDN + image_path, headers={"User-Agent": "Mozilla/5.0"})
    picture = Image.open(io.BytesIO(urllib.request.urlopen(request, timeout=30).read())).convert("RGBA")
    picture.thumbnail((WIDTH, WIDTH))
    background = Image.new("RGBA", picture.size, (255, 255, 255, 0))
    Image.alpha_composite(background, picture).save(target, "WEBP", quality=82)


MODEL_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
by_model = {}
for (model, color), images in counts.items():
    image, n = images.most_common(1)[0]
    if color:
        save(image, MODEL_IMAGE_DIR / f"기아_{model}_{color}.webp")
    by_model.setdefault(model, Counter())[(image, color)] += sum(images.values())

# 모델 이미지: 매물이 가장 많은 색의 이미지
for model, images in by_model.items():
    (image, color), _ = images.most_common(1)[0]
    target = MODEL_IMAGE_DIR / f"기아_{model}.webp"
    source = MODEL_IMAGE_DIR / f"기아_{model}_{color}.webp"
    if source.exists() and not target.exists():
        shutil.copy(source, target)
    else:
        save(image, target)

files = list(MODEL_IMAGE_DIR.glob("*.webp"))
print(MODEL_IMAGE_DIR, len(files), "files", round(sum(f.stat().st_size for f in files) / 1e6, 1), "MB")
