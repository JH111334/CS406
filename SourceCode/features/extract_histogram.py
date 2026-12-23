"""Trích xuất đặc trưng màu sắc HSV Histogram 512 chiều cho CS406 baseline."""

from __future__ import annotations

from pathlib import Path
from typing import Union

import cv2
import numpy as np
from PIL import Image, ImageOps


def _to_hsv_array(image_input: Union[str, Path, np.ndarray, Image.Image]) -> np.ndarray:
    """Chuẩn hóa EXIF/MPO frame 0 và chuyển ảnh đầu vào sang không gian HSV."""
    if isinstance(image_input, (str, Path)):
        with Image.open(image_input) as raw_im:
            raw_im.seek(0)
            pil_img = ImageOps.exif_transpose(raw_im).convert("RGB")
        return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2HSV)

    if isinstance(image_input, Image.Image):
        image_input.seek(0)
        pil_img = ImageOps.exif_transpose(image_input).convert("RGB")
        return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2HSV)

    if isinstance(image_input, np.ndarray):
        # OpenCV dùng miền H khác nhau cho float và uint8. Chỉ mục dùng H trong [0, 180).
        if image_input.size == 0 or image_input.dtype != np.uint8:
            raise ValueError("Mảng ảnh phải là uint8 và có điểm ảnh")
        if image_input.ndim == 2:
            img_bgr = cv2.cvtColor(image_input, cv2.COLOR_GRAY2BGR)
            return cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
        if image_input.ndim == 3 and image_input.shape[2] in (3, 4):
            return cv2.cvtColor(image_input[:, :, :3], cv2.COLOR_RGB2HSV)
        raise ValueError(f"Mảng ảnh không hợp lệ: shape={image_input.shape}")

    raise ValueError(f"Định dạng ảnh không hỗ trợ: {type(image_input)}")


def extract_hsv_histogram(
    image_input: Union[str, Path, np.ndarray, Image.Image],
    bins: tuple[int, int, int] = (8, 8, 8),
) -> np.ndarray:
    """Tính vector histogram HSV 512 chiều chuẩn hóa L1 (tổng bằng 1.0)."""
    if len(bins) != 3 or any(isinstance(n, bool) or not isinstance(n, (int, np.integer)) or n < 1 for n in bins):
        raise ValueError("Cần ba số nguyên dương cho H, S và V")
    img_hsv = _to_hsv_array(image_input)
    hist = cv2.calcHist(
        [img_hsv],
        [0, 1, 2],
        None,
        list(bins),
        [0, 180, 0, 256, 0, 256],
    )
    hist_vec = hist.flatten().astype(np.float32)
    total = float(np.sum(hist_vec))
    if total > 1e-7:
        return hist_vec / total
    return np.zeros_like(hist_vec)


def extract_batch_features(
    image_paths: list[Union[str, Path]],
    *,
    fail_fast: bool = True,
) -> np.ndarray:
    """Giữ thứ tự ảnh. Khi tắt fail_fast, ảnh lỗi nhận hàng toàn số 0."""
    if not image_paths:
        return np.zeros((0, 512), dtype=np.float32)
    features: list[np.ndarray] = []
    for path in image_paths:
        try:
            vec = extract_hsv_histogram(path)
        except Exception:
            if fail_fast:
                raise
            vec = np.zeros(512, dtype=np.float32)
        features.append(vec)
    return np.vstack(features)
