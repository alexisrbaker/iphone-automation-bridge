"""Adaptive, board-local visual clustering for Match 3 tiles."""
import argparse
import json

from PIL import Image, ImageDraw
import numpy as np

from match3 import moves

ROWS, COLS = 8, 6
MISSING = {(0, 0), (7, 5)}


def tile_crops(im):
    im = im.convert("RGB")
    width, height = im.size
    for row in range(ROWS):
        for col in range(COLS):
            if (row, col) in MISSING:
                continue
            cx = (55 + 73.5 * col) * width / 479
            cy = (296 + 73.5 * row) * height / 1033
            rx, ry = 21 * width / 479, 22 * height / 1033
            crop = im.crop((round(cx-rx), round(cy-ry), round(cx+rx), round(cy+ry)))
            crop = crop.resize((48, 48), Image.Resampling.BILINEAR)
            yield (row, col, cx, cy), np.asarray(crop, dtype=np.float32) / 255.0


def _pool(a):
    # Medians ignore small glints and animated sparkles within a tile.
    return np.mean(a.reshape(6, 8, 6, 8), axis=(1, 3)).ravel()


def features(rgb):
    """Brightness tolerant spatial, color, and silhouette descriptor."""
    pixels = np.asarray(rgb, dtype=np.float32)
    if pixels.shape[:2] != (48, 48):
        resized = Image.fromarray(np.uint8(np.clip(pixels, 0, 1) * 255))
        pixels = np.asarray(resized.resize((48, 48), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    chroma = pixels / np.maximum(pixels.sum(axis=2, keepdims=True), 1e-4)
    value = pixels.mean(axis=2)
    low, high = np.percentile(value, (5, 95))
    value = np.clip((value-low) / max(float(high-low), 0.08), 0, 1)
    maximum, minimum = pixels.max(axis=2), pixels.min(axis=2)
    saturation = (maximum-minimum) / np.maximum(maximum, 0.08)
    gray = pixels @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    gy, gx = np.gradient(gray)
    edge = np.hypot(gx, gy)
    edge = np.clip(edge / max(float(np.percentile(edge, 95)), 0.015), 0, 1)
    red, green, blue = np.moveaxis(pixels, 2, 0)
    delta = maximum-minimum
    hue = np.zeros_like(value)
    valid = delta > 1e-4
    mask = valid & (maximum == red)
    hue[mask] = ((green[mask]-blue[mask]) / delta[mask]) % 6
    mask = valid & (maximum == green)
    hue[mask] = (blue[mask]-red[mask]) / delta[mask] + 2
    mask = valid & (maximum == blue)
    hue[mask] = (red[mask]-green[mask]) / delta[mask] + 4
    hist, _ = np.histogram(hue/6, bins=12, range=(0, 1), weights=saturation)
    hist = hist.astype(np.float32)
    hist /= max(float(hist.sum()), 1e-4)

    # Coarse pools resist sparkle noise; fine pools retain small shape details.
    fine = lambda image: np.mean(image.reshape(12, 4, 12, 4), axis=(1, 3)).ravel()
    return np.concatenate((
        _pool(chroma[:, :, 0]) * 0.8,
        _pool(chroma[:, :, 1]) * 0.8,
        _pool(chroma[:, :, 2]) * 0.8,
        _pool(value) * 0.25,
        _pool(saturation) * 1.1,
        _pool(edge) * 0.8,
        fine(chroma[:, :, 0]) * 0.3,
        fine(chroma[:, :, 1]) * 0.3,
        fine(chroma[:, :, 2]) * 0.3,
        fine(saturation) * 0.3,
        fine(edge) * 0.3,
        hist * 0.65,
    ))

def _adaptive_cutoff(distances):
    """Separate repeated-icon distances from between-icon distances per board."""
    samples = distances[np.triu_indices(len(distances), 1)]
    samples = samples[np.isfinite(samples) & (samples > 1e-5)]
    if len(samples) < 8:
        return None
    # Ignore near-identical copies while finding the split between populations.
    samples = samples[samples > float(np.median(samples)) * 0.05]
    if len(samples) < 8:
        return None
    ordered = np.sort(samples)
    logs = np.log(ordered)
    gaps = np.diff(logs)
    if not len(gaps):
        return None
    spread = float(np.median(np.abs(logs - np.median(logs))))
    split = max(
        range(len(gaps)),
        key=lambda i: gaps[i] * np.sqrt((i + 1) * (len(gaps) - i) / len(gaps)),
    )
    if gaps[split] < max(0.18, 1.5 * spread):
        return None
    cutoff = float(np.exp((logs[split] + logs[split + 1]) / 2))
    # Reject ambiguous splits when the proposed neighbor groups are not much
    # closer than the board-wide pairwise distribution.
    if cutoff >= float(np.median(samples)) * 0.60:
        return None
    return cutoff

def classify(crops):
    """Discover icon classes from this board; return labels and separation scores."""
    if not crops:
        return [], []
    vectors = np.stack([features(crop) for crop in crops])
    diff = vectors[:, None, :] - vectors[None, :, :]
    distances = np.sqrt(np.mean(diff * diff, axis=2))
    np.fill_diagonal(distances, np.inf)
    cutoff = _adaptive_cutoff(distances)

    # A few screenshots have no sharp gap in the full pairwise distribution:
    # glints, drop shadows, and small tile shifts spread same-icon distances
    # across the boundary. Estimate the within-icon scale from each tile's
    # nearest neighbor, then only use it when that neighborhood is clearly
    # tighter than the board-wide pair distribution. This leaves boards of
    # genuinely unique special tiles unclustered.
    nearest = np.min(distances, axis=1)
    upper = distances[np.triu_indices(len(distances), 1)]
    neighborhood = float(np.percentile(nearest, 90))
    board_scale = float(np.median(upper))
    if neighborhood < board_scale * 0.55:
        cutoff = max(cutoff or 0.0, neighborhood * 2.5)

    # Complete-link merging prevents chaining unlike icons into one class.
    clusters = [[i] for i in range(len(crops))]
    if cutoff is not None:
        while True:
            best = None
            for left in range(len(clusters)):
                for right in range(left + 1, len(clusters)):
                    distance = float(np.max(distances[np.ix_(clusters[left], clusters[right])]))
                    if best is None or distance < best[0]:
                        best = (distance, left, right)
            if best is None or best[0] > cutoff:
                break
            _, left, right = best
            clusters[left].extend(clusters.pop(right))

    labels = [None] * len(crops)
    for label, cluster in enumerate(sorted(clusters, key=min)):
        for index in cluster:
            labels[index] = label

    confidence = []
    for index, label in enumerate(labels):
        same = [distances[index, j] for j, other in enumerate(labels)
                if j != index and other == label]
        other = [distances[index, j] for j, value in enumerate(labels)
                 if value != label]
        within = float(max(same)) if same else 0.0
        margin = float(min(other)) if other else 0.0
        confidence.append(float(np.clip((margin-within)/(margin+1e-6), 0, 1)))
    return labels, confidence


def board_is_complete(board):
    """Check recognized cells only; valid boards may contain any number of icons."""
    if len(board) != ROWS or any(len(row) != COLS for row in board):
        return False
    return all(
        board[row][col] is None if (row, col) in MISSING
        else board[row][col] is not None
        for row in range(ROWS) for col in range(COLS)
    )


def analyze(im, threshold=None, return_confidence=False):
    """Recognize one settled frame; threshold is retained for API compatibility."""
    items = list(tile_crops(im))
    labels, confidence = classify([crop for _, crop in items])
    board = [[None] * COLS for _ in range(ROWS)]
    scores = [[None] * COLS for _ in range(ROWS)]
    preview = im.convert("RGB").copy()
    draw = ImageDraw.Draw(preview)
    for ((row, col, cx, cy), _), label, score in zip(items, labels, confidence):
        board[row][col] = label
        scores[row][col] = score
        draw.rectangle((cx-13, cy-12, cx+13, cy+12), fill="black")
        draw.text((cx-10, cy-8), str(label), fill="white")
    if return_confidence:
        return board, preview, scores
    return board, preview


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("image")
    parser.add_argument("--preview", default="preview.png")
    args = parser.parse_args()
    board, preview, confidence = analyze(Image.open(args.image), return_confidence=True)
    preview.save(args.preview)
    print(json.dumps({"board": board, "confidence": confidence,
                      "candidate_moves": moves(board)}, indent=2))


