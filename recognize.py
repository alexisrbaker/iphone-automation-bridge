"""Per-frame adaptive tile recognition with no fixed icon palette.

A cluster is only merged when every member agrees with every other member.
This prevents chained merges from collapsing distinct icons and keeps rare
special tiles as singletons.
"""
import argparse
import json
from PIL import Image, ImageDraw
import numpy as np
from match3 import moves

ROWS, COLS = 8, 6
MISSING = {(0, 0), (7, 5)}


def tile_crops(im):
    im = im.convert("RGB")
    w, h = im.size
    for y in range(ROWS):
        for x in range(COLS):
            if (y, x) in MISSING:
                continue
            cx, cy = (55 + 73.5*x)*w/479, (296 + 73.5*y)*h/1033
            # Keep the central silhouette, excluding most cell border/highlight.
            rx, ry = 24*w/479, 25*h/1033
            crop = im.crop((round(cx-rx), round(cy-ry),
                            round(cx+rx), round(cy+ry))).resize((32, 32))
            yield (y, x, cx, cy), np.asarray(crop, dtype=np.float32)/255.


def features(rgb):
    # Normalize brightness locally so animations and highlights don't dominate.
    lo = np.percentile(rgb, 10, axis=(0, 1))
    hi = np.percentile(rgb, 90, axis=(0, 1))
    normalized = np.clip((rgb-lo)/(hi-lo+0.12), 0, 1)
    saturation = rgb.max(2)-rgb.min(2)
    foreground = np.clip((saturation-0.07)*5, 0, 1)
    gray = normalized.mean(2)
    gy, gx = np.gradient(gray)
    edges = np.sqrt(gx*gx+gy*gy)
    # Small spatial descriptors, tolerant of animation / subpixel shifts.
    def pool(a):
        return a.reshape(8, 4, 8, 4).mean((1, 3)).ravel()
    return np.concatenate((pool(normalized[:,:,0])*0.45,
                           pool(normalized[:,:,1])*0.45,
                           pool(normalized[:,:,2])*0.45,
                           pool(foreground)*1.4,
                           pool(edges)*1.1))


def classify(crops):
    """Return labels and confidence. No assumed number of tile types."""
    vectors = np.stack([features(c) for c in crops])
    d = np.sqrt(np.mean((vectors[:,None]-vectors[None,:])**2, axis=2))
    nonzero = d[np.triu_indices(len(crops), 1)]
    # Find the valley between nearest-neighbor within-icon and between-icon
    # distances, rather than imposing an absolute threshold.
    nearest = np.partition(d + np.eye(len(d))*10, 0, axis=1)[:,0]
    nearest = np.sort(nearest)
    gaps = np.diff(nearest)
    valid = np.where((nearest[:-1] > 0.008) &
                     (nearest[:-1] < np.median(nonzero)*0.85))[0]
    if len(valid):
        split = valid[np.argmax(gaps[valid])]
        cutoff = min(float((nearest[split]+nearest[split+1])/2),
                     float(np.median(nonzero)*0.72))
    else:
        cutoff = float(np.median(nearest)*1.25)
    # Guard against a large accidental cutoff in a board of distinct icons.
    cutoff = min(cutoff, float(np.percentile(nonzero, 30))*0.9)
    clusters = [[i] for i in range(len(crops))]
    while True:
        choices = [(float(d[np.ix_(a,b)].max()), i, j)
                   for i,a in enumerate(clusters)
                   for j,b in enumerate(clusters) if i < j]
        if not choices:
            break
        distance, i, j = min(choices)
        if distance > cutoff:
            break
        clusters[i].extend(clusters.pop(j))
    labels = [-1]*len(crops)
    for label, cluster in enumerate(sorted(clusters, key=min)):
        for index in cluster:
            labels[index] = label
    # Confidence reflects separation from the closest competing class.
    confidence = []
    for i, label in enumerate(labels):
        competing = [d[i,j] for j in range(len(labels)) if labels[j]!=label]
        within = [d[i,j] for j in range(len(labels)) if j!=i and labels[j]==label]
        margin = min(competing) if competing else 0
        confidence.append(float(np.clip((margin-(max(within) if within else 0))/
                                        (margin+1e-6), 0, 1)))
    return labels, confidence


def analyze(im, threshold=None, return_confidence=False):
    """threshold is accepted for backwards compatibility, but is not used."""
    items = list(tile_crops(im))
    labels, confidence = classify([c for _,c in items])
    board = [[None]*COLS for _ in range(ROWS)]
    scores = [[None]*COLS for _ in range(ROWS)]
    preview = im.convert("RGB").copy()
    draw = ImageDraw.Draw(preview)
    for ((y,x,cx,cy), _), label, score in zip(items,labels,confidence):
        board[y][x] = label
        scores[y][x] = score
        draw.rectangle((cx-13,cy-12,cx+13,cy+12), fill="black")
        draw.text((cx-10,cy-8),str(label),fill="white")
    if return_confidence:
        return board, preview, scores
    return board, preview


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("image")
    p.add_argument("--preview",default="preview.png")
    a=p.parse_args()
    board, preview, confidence=analyze(Image.open(a.image),return_confidence=True)
    preview.save(a.preview)
    print(json.dumps({"board":board,"confidence":confidence,
                      "candidate_moves":moves(board)},indent=2))
