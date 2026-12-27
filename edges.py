"""Edge-aware mask refinement and optional background color cleanup."""
import cv2
import numpy as np
from PIL import Image, ImageChops


def refine(image, mask, softness=35, shift=0, refine_edges=True, clean_color=True):
    width, height = image.size
    scale = min(1.0, 2200 / max(width, height))
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    small = image.convert("RGB").resize(size, Image.Resampling.LANCZOS)
    rgb = np.asarray(small, dtype=np.float32) / 255.0
    alpha = cv2.resize(mask, size, interpolation=cv2.INTER_LINEAR).astype(np.float32)

    if refine_edges:
        # Guided filtering transfers local image edges into the coarse model mask.
        guide = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        radius = max(2, round(max(size) / 160))
        kernel = (2 * radius + 1, 2 * radius + 1)
        def mean(a):
            return cv2.boxFilter(a, -1, kernel, normalize=True, borderType=cv2.BORDER_REFLECT)
        mean_i, mean_p = mean(guide), mean(alpha)
        variance = mean(guide * guide) - mean_i * mean_i
        covariance = mean(guide * alpha) - mean_i * mean_p
        a = covariance / (variance + 0.001)
        b = mean_p - a * mean_i
        alpha = np.clip(mean(a) * guide + mean(b), 0, 1)

    # Positive shift expands the foreground, negative shift contracts it.
    if shift:
        radius = max(1, round(abs(shift) * max(size) / 1024))
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (radius * 2 + 1, radius * 2 + 1))
        alpha = cv2.dilate(alpha, kernel) if shift > 0 else cv2.erode(alpha, kernel)

    # A narrower transition produces a firmer edge while retaining partial alpha.
    half_width = 0.04 + 0.44 * softness / 100
    t = np.clip((alpha - (0.5 - half_width)) / (2 * half_width), 0, 1)
    alpha = t * t * (3 - 2 * t)
    alpha_image = Image.fromarray(np.uint8(np.clip(alpha * 255 + 0.5, 0, 255)))

    if clean_color:
        # Estimate nearby background color using confident background pixels.
        # Apply the correction only near partially transparent edges.
        bg = (alpha < 0.06).astype(np.float32)
        sigma = max(3.0, max(size) / 100)
        weight = cv2.GaussianBlur(bg, (0, 0), sigma)
        estimate = cv2.GaussianBlur(rgb * bg[..., None], (0, 0), sigma)
        estimate /= np.maximum(weight[..., None], 1e-5)
        confidence = np.clip(weight / 0.15, 0, 1)
        # Resize the correction source, preserving the original image resolution.
        bg_image = Image.fromarray(np.uint8(np.clip(estimate * 255, 0, 255)))
        bg_full = np.asarray(bg_image.resize(image.size, Image.Resampling.BILINEAR))
        conf_full = np.asarray(Image.fromarray(np.uint8(confidence * 255)).resize(image.size, Image.Resampling.BILINEAR))
        alpha_full = np.asarray(alpha_image.resize(image.size, Image.Resampling.BILINEAR))
        rgba = np.array(image)
        # Process in strips to limit temporary allocations on large images.
        for y in range(0, height, 128):
            sl = slice(y, min(y + 128, height))
            a = alpha_full[sl].astype(np.float32) / 255
            color = rgba[sl, :, :3].astype(np.float32) / 255
            background = bg_full[sl].astype(np.float32) / 255
            strength = 0.65 * (conf_full[sl].astype(np.float32) / 255) * (a > 0.01) * (a < 0.99)
            correction = (color - background) * ((1 - a) / np.maximum(a, 0.15) * strength)[..., None]
            rgba[sl, :, :3] = np.uint8(np.clip((color + correction) * 255 + 0.5, 0, 255))
        image = Image.fromarray(rgba)

    alpha_image = alpha_image.resize(image.size, Image.Resampling.BILINEAR)
    image.putalpha(ImageChops.multiply(alpha_image, image.getchannel("A")))
    return image
