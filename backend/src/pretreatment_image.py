import math
import os
import tempfile

import numpy as np
from PIL import Image


def resize_image_for_ocr(image_path: str, max_dim: int = 1024) -> str:
    """
    Resizes the image at image_path so that its largest dimension is at most max_dim.
    Returns the path to the resized image (a new temp file) if resizing was performed,
    otherwise returns the original image_path.
    """
    try:
        with Image.open(image_path) as img:
            width, height = img.size
            if width <= max_dim and height <= max_dim:
                return image_path

            if width > height:
                new_width = max_dim
                new_height = int(height * (max_dim / width))
            else:
                new_height = max_dim
                new_width = int(width * (max_dim / height))

            print(f"Resizing image from {width}x{height} to {new_width}x{new_height}...", flush=True)
            img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

            fd, new_path = tempfile.mkstemp(suffix=".jpg")
            os.close(fd)
            img.save(new_path, quality=95)
            return new_path
    except Exception as e:
        print(f"Error resizing image: {e}", flush=True)
        return image_path


def _compute_adaptive_threshold(image_array: np.ndarray) -> int:
    """Compute adaptive threshold using histogram-based method."""
    hist, _ = np.histogram(image_array, bins=256)
    cumsum = np.cumsum(hist)
    total = cumsum[-1]
    if total == 0:
        return 180
    # Find intensity where cumsum reaches 40% (more foreground-biased)
    mid_idx = np.argmax(cumsum >= total * 0.4)
    return max(100, min(int(mid_idx), 240))


def _compute_otsu_threshold(image_array: np.ndarray) -> int:
    """Compute Otsu threshold from grayscale histogram."""
    hist = np.bincount(image_array.ravel(), minlength=256).astype(np.float64)
    total = hist.sum()
    if total <= 0:
        return 180

    probability = hist / total
    omega = np.cumsum(probability)
    mu = np.cumsum(probability * np.arange(256))
    mu_t = mu[-1]

    denominator = omega * (1.0 - omega)
    denominator[denominator == 0] = 1e-12
    sigma_b2 = ((mu_t * omega - mu) ** 2) / denominator

    threshold = int(np.argmax(sigma_b2))
    return max(80, min(threshold, 245))


def _enhance_black_white(image_array: np.ndarray) -> np.ndarray:
    """Stretch contrast so receipt text/paper separation is easier for thresholding."""
    low = float(np.percentile(image_array, 2))
    high = float(np.percentile(image_array, 98))
    if high - low < 10:
        return image_array.copy()

    stretched = (image_array.astype(np.float32) - low) * (255.0 / (high - low))
    stretched = np.clip(stretched, 0, 255)
    return stretched.astype(np.uint8)


def _local_density_mask(binary_mask: np.ndarray, window_size: int = 31, min_density: float = 0.01) -> np.ndarray:
    """Keep pixels that belong to locally dense foreground regions."""
    if window_size < 3:
        return binary_mask
    if window_size % 2 == 0:
        window_size += 1

    pad = window_size // 2
    padded = np.pad(binary_mask.astype(np.uint8), ((pad, pad), (pad, pad)), mode="constant")

    integral = np.cumsum(np.cumsum(padded, axis=0), axis=1)
    integral = np.pad(integral, ((1, 0), (1, 0)), mode="constant")

    h, w = binary_mask.shape
    y0 = np.arange(0, h)
    y1 = y0 + window_size
    x0 = np.arange(0, w)
    x1 = x0 + window_size

    window_sums = (
        integral[y1[:, None], x1[None, :]]
        - integral[y0[:, None], x1[None, :]]
        - integral[y1[:, None], x0[None, :]]
        + integral[y0[:, None], x0[None, :]]
    )
    density = window_sums / float(window_size * window_size)
    return density >= min_density


def _rotation_score(grayscale_image: Image.Image) -> float:
    """
    Scores how horizontally aligned the foreground pixels are for one rotation.
    Uses adaptive threshold and row-variance-based scoring.
    """
    image_array = np.array(grayscale_image)
    threshold = _compute_adaptive_threshold(image_array)
    
    foreground = image_array < threshold
    if not np.any(foreground):
        return 0.0

    y_coords, x_coords = np.where(foreground)
    if len(y_coords) == 0:
        return 0.0
    
    crop = image_array[y_coords.min() : y_coords.max() + 1, x_coords.min() : x_coords.max() + 1]
    cropped_foreground = crop < threshold
    row_counts = np.sum(cropped_foreground, axis=1)
    
    # Higher variance = more distinct text lines = better alignment
    # Normalize by number of rows to avoid bias toward larger images
    variance = float(np.var(row_counts))
    return variance


def estimate_deskew_angle(
    image_path: str,
    max_degrees: float = 5.0,
    step_degrees: float = 0.25,
    threshold: int = None,
) -> float:
    """
    Estimates the corrective angle, in degrees, that best deskews a receipt image.
    Uses a two-pass search: coarse (1.0°) then fine (0.25°) for better convergence.
    Searches ±5 degrees with adaptive thresholding (realistic for most receipts).
    The returned angle should be passed to PIL.Image.rotate.
    """
    try:
        with Image.open(image_path) as img:
            grayscale = img.convert("L")

            # Pass 1: Coarse search (1.0 degree steps) with regularization
            best_angle_coarse = 0.0
            best_score_coarse = float("-inf")
            candidate = -max_degrees
            while candidate <= max_degrees + 1e-9:
                rotated = grayscale.rotate(
                    candidate,
                    resample=Image.Resampling.BICUBIC,
                    expand=True,
                    fillcolor=255,
                )
                score = _rotation_score(rotated)
                # Regularization: prefer smaller angles (most receipts have small skew)
                regularization = -0.01 * (abs(candidate) ** 1.5)
                score_with_reg = score + regularization
                if score_with_reg > best_score_coarse:
                    best_score_coarse = score_with_reg
                    best_angle_coarse = candidate
                candidate += 1.0

            # Pass 2: Fine search around best coarse angle (0.25 degree steps)
            best_angle = best_angle_coarse
            best_score = best_score_coarse
            search_range = 1.5  # Search ±1.5 degrees around coarse best
            search_start = max(-max_degrees, best_angle_coarse - search_range)
            search_end = min(max_degrees, best_angle_coarse + search_range)
            candidate = search_start
            while candidate <= search_end + 1e-9:
                rotated = grayscale.rotate(
                    candidate,
                    resample=Image.Resampling.BICUBIC,
                    expand=True,
                    fillcolor=255,
                )
                score = _rotation_score(rotated)
                # Regularization: prefer smaller angles
                regularization = -0.01 * (abs(candidate) ** 1.5)
                score_with_reg = score + regularization
                if score_with_reg > best_score:
                    best_score = score_with_reg
                    best_angle = candidate
                candidate += step_degrees

            return best_angle
    except Exception as e:
        print(f"Error estimating deskew angle: {e}", flush=True)
        return 0.0


def deskew_receipt(
    image_path: str,
    max_degrees: float = 5.0,
    step_degrees: float = 0.25,
) -> str:
    """
    Rotates a receipt image to reduce skew and returns the path to a new temp file.
    Searches ±5 degrees with 0.25 degree precision (realistic for most receipts).
    If no reliable angle is found (< 0.1 degrees), returns the original image path unchanged.
    """
    try:
        angle = estimate_deskew_angle(
            image_path,
            max_degrees=max_degrees,
            step_degrees=step_degrees,
        )

        if abs(angle) < 0.1:
            return image_path

        with Image.open(image_path) as img:
            deskewed = img.rotate(
                angle,
                resample=Image.Resampling.BICUBIC,
                expand=True,
                fillcolor=255,
            )

        fd, deskewed_path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        deskewed.save(deskewed_path)
        print(f"Deskewed image by {angle:.2f} degrees", flush=True)
        return deskewed_path
    except Exception as e:
        print(f"Error deskewing image: {e}", flush=True)
        return image_path


def crop_to_ticket_rectangle(image_path: str, threshold: int = None, padding: int = 12) -> str:
    """
    Crops a deskewed receipt to the smallest axis-aligned rectangle containing
    the foreground pixels. By default, threshold is chosen from histogram
    analysis on a contrast-enhanced grayscale image.
    """
    try:
        with Image.open(image_path) as img:
            image_array = np.array(img.convert("L"))

        enhanced = _enhance_black_white(image_array)
        effective_threshold = threshold if threshold is not None else _compute_otsu_threshold(enhanced)

        # Foreground is mostly dark receipt ink after contrast stretching.
        ink_mask = enhanced < effective_threshold
        dense_ink_mask = _local_density_mask(ink_mask, window_size=31, min_density=0.008)
        foreground = ink_mask & dense_ink_mask

        if not np.any(foreground):
            foreground = ink_mask

        if not np.any(foreground):
            return image_path

        y_coords, x_coords = np.where(foreground)
        min_y, max_y = np.min(y_coords), np.max(y_coords)
        min_x, max_x = np.min(x_coords), np.max(x_coords)

        height, width = image_array.shape
        crop_x1 = max(0, min_x - padding)
        crop_y1 = max(0, min_y - padding)
        crop_x2 = min(width, max_x + padding)
        crop_y2 = min(height, max_y + padding)

        crop_area = max(0, crop_x2 - crop_x1) * max(0, crop_y2 - crop_y1)
        if crop_area < int(0.02 * width * height):
            return image_path

        if crop_x1 == 0 and crop_y1 == 0 and crop_x2 == width and crop_y2 == height:
            return image_path

        with Image.open(image_path) as img:
            cropped = img.crop((crop_x1, crop_y1, crop_x2, crop_y2))

        fd, ticket_path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        cropped.save(ticket_path)
        print(
            f"Cropped ticket rectangle: ({crop_x1}, {crop_y1}) to ({crop_x2}, {crop_y2})",
            flush=True,
        )
        return ticket_path
    except Exception as e:
        print(f"Error cropping ticket rectangle: {e}", flush=True)
        return image_path


def crop_to_content(image_path: str) -> str:
    """
    Crops the image to the bounding box of dark pixels with a 10px margin.
    Creates a new temp file for the cropped image and returns its path.
    """
    try:
        with Image.open(image_path) as img:
            grayscale = img.convert("L")
            img_array = np.array(grayscale)

        black_pixels = np.where(img_array < 127)
        if len(black_pixels[0]) == 0:
            return image_path

        y_coords, x_coords = black_pixels
        min_y, max_y = np.min(y_coords), np.max(y_coords)
        min_x, max_x = np.min(x_coords), np.max(x_coords)

        margin = 10
        h_img, w_img = img_array.shape

        crop_y1 = max(0, min_y - margin)
        crop_y2 = min(h_img, max_y + margin)
        crop_x1 = max(0, min_x - margin)
        crop_x2 = min(w_img, max_x + margin)

        with Image.open(image_path) as img:
            cropped = img.crop((crop_x1, crop_y1, crop_x2, crop_y2))

        fd, cropped_path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        cropped.save(cropped_path)
        print(f"Cropped image to content: ({crop_x1}, {crop_y1}) to ({crop_x2}, {crop_y2})", flush=True)
        return cropped_path
    except Exception as e:
        print(f"Error cropping image: {e}", flush=True)
        return image_path


def split_tall_image(image_path: str, max_height: int = 2000, overlap: int = 150) -> list:
    """
    Splits a very tall image into overlapping vertical slices to improve OCR accuracy.
    Returns a list of temp file paths for each slice.
    If the image is short enough (height <= max_height), returns [image_path] unchanged.
    Each slice overlaps the next by `overlap` pixels to avoid cutting words at boundaries.
    """
    try:
        with Image.open(image_path) as img:
            width, height = img.size
            if height <= max_height:
                return [image_path]

            n_slices = math.ceil((height - overlap) / (max_height - overlap))
            print(
                f"Image too tall ({width}x{height}px), splitting into {n_slices} slices (max_height={max_height}, overlap={overlap})...",
                flush=True,
            )

            slice_paths = []
            for i in range(n_slices):
                top = i * (max_height - overlap)
                bottom = min(top + max_height, height)

                with Image.open(image_path) as img_src:
                    slice_img = img_src.crop((0, top, width, bottom))
                    fd, slice_path = tempfile.mkstemp(suffix=".png")
                    os.close(fd)
                    slice_img.save(slice_path)
                    slice_paths.append(slice_path)
                    print(f"  Slice {i + 1}/{n_slices}: y={top} → y={bottom} ({bottom - top}px)", flush=True)

            return slice_paths
    except Exception as e:
        print(f"Error splitting image: {e}", flush=True)
        return [image_path]