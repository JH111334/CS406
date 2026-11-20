"""Trich xuat dac trung mau sac HSV Histogram 512 chieu.

Chuyen anh RGB sang khong gian mau HSV, chia 8 bin cho moi kenh H, S, V
va chuan hoa L1 de tao vector dac trung 512 chieu cho baseline retrieval.
"""

from __future__ import annotations

from pathlib import Path
from typing import Union

import cv2
import numpy as np
from PIL import Image, ImageOps


def extract_hsv_histogram(
    image_input: Union[str, Path, np.ndarray, Image.Image],
    bins: tuple[int, int, int] = (8, 8, 8),
) -> np.ndarray:
    """Tinh vector dac trung histogram mau HSV 512 chieu tu anh.

    Chuyen anh sang HSV va tinh histogram 3D 8x8x8 bins, chuan hoa tong bang 1.
    """
    if isinstance(image_input, (str, Path)):
        img_bgr = cv2.imread(str(image_input))
        if img_bgr is None:
            # Fallback PIL voi seek(0) va exif_transpose cho MPO/EXIF
            with Image.open(image_input) as raw_im:
                raw_im.seek(0)
                pil_img = ImageOps.exif_transpose(raw_im).convert("RGB")
            img_rgb = np.array(pil_img)
            img_hsv = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2HSV)
        else:
            img_hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    elif isinstance(image_input, Image.Image):
        img_rgb = np.array(ImageOps.exif_transpose(image_input).convert("RGB"))
        img_hsv = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2HSV)
    elif isinstance(image_input, np.ndarray):
        if len(image_input.shape) == 2:
            img_bgr = cv2.cvtColor(image_input, cv2.COLOR_GRAY2BGR)
            img_hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
        elif image_input.shape[2] == 3:
            img_hsv = cv2.cvtColor(image_input, cv2.COLOR_RGB2HSV)
        else:
            img_hsv = cv2.cvtColor(image_input[:, :, :3], cv2.COLOR_RGB2HSV)
    else:
        raise ValueError(f"Dinh dang anh khong ho tro: {type(image_input)}")

    # Tinh histogram 3 chieu [8, 8, 8] tren cac dai gia tri [0-180, 0-256, 0-256]
    hist = cv2.calcHist(
        [img_hsv],
        [0, 1, 2],
        None,
        list(bins),
        [0, 180, 0, 256, 0, 256],
    )

    # Lam phang thanh vector 512 chieu
    hist_vec = hist.flatten().astype(np.float32)

    # Chuan hoa L1: tong gia tri vector bang 1.0
    total = np.sum(hist_vec)
    if total > 1e-7:
        hist_vec = hist_vec / total
    else:
        hist_vec = np.zeros_like(hist_vec)

    return hist_vec


def extract_batch_features(
    image_paths: list[Union[str, Path]],
    *,
    fail_fast: bool = False,
) -> np.ndarray:
    """Trich xuat vector dac trung hang loat cho danh sach anh."""
    features = []
    for path in image_paths:
        try:
            vec = extract_hsv_histogram(path)
        except Exception:
            if fail_fast:
                raise
            vec = np.zeros(512, dtype=np.float32)
        features.append(vec)
    return np.vstack(features)
