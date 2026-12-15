"""Compare aligned predictors on equal-event and shared-pixel samples."""

import argparse
import warnings

import numpy as np
from scipy.stats import rankdata

from .common import read, table
from .geo import grid, raster


def standard(x):
    sd = x.std(0)
    if np.any(sd < 1e-10):
        raise ValueError("Constant variable or zero residual variance")
    return (x - x.mean(0)) / sd


def score(features, events, alpha=0.1, common=False):
    if len(events) < 2 or len({e[0] for e in events}) != len(events) or alpha <= 0:
        raise ValueError(
            "Require unique event groups, at least two, and positive ridge penalty"
        )
    base = np.isfinite(list(features.values())).all(0)
    masks = [
        base & np.isfinite(y) & (np.isfinite(nd) if nd is not None else True)
        for _, y, nd in events
    ]
    if common:
        masks = [np.logical_and.reduce(masks)] * len(events)
    rows = []
    sets = []
    for (label, y, nd), m in zip(events, masks):
        if m.sum() < max(len(features) + 3, 10):
            raise ValueError(f"{label}: too few matched cells")
        values = np.column_stack([y[m], *(x[m] for x in features.values())])
        b = standard(np.apply_along_axis(rankdata, 0, values))
        if nd is not None:
            u = standard(rankdata(nd[m]))[:, None]
            b = standard(b - u @ (u.T @ b) / len(b))
        t = b[:, 0]
        x = b[:, 1:]
        sets.append((x, t))
        row = {
            "event": label,
            "mask": "common" if common else "available",
            "n": int(m.sum()),
            "eligible": int(base.sum()),
            "coverage": float(m.sum() / base.sum()),
        }
        for j, name in enumerate(features):
            v = values[:, j + 1]
            l, h = np.percentile(v, [25, 75])
            row[name + "_rho"] = float(x[:, j] @ t / len(t))
            row[name + "_gap"] = (
                float(np.median(y[m][v <= l]) - np.median(y[m][v >= h]))
                if l < h
                else ""
            )
        rows.append(row)
    # Equal weight per training event. No responses from the held-out night fit the weights.
    for j, (x, t) in enumerate(sets):
        training = sets[:j] + sets[j + 1 :]
        gram = np.mean([a.T @ a / len(b) for a, b in training], axis=0)
        cov = np.mean([a.T @ b / len(b) for a, b in training], axis=0)
        pred = x @ np.linalg.solve(gram + alpha * np.eye(len(features)), cov)
        rows[j]["held_out_r"] = (
            float(np.corrcoef(pred, t)[0, 1]) if pred.std() > 1e-10 else ""
        )
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("events")
    p.add_argument("out")
    p.add_argument("--feature", action="append", required=True, metavar="NAME=RASTER")
    p.add_argument("--alpha", type=float, default=0.1)
    a = p.parse_args()
    spec = dict(item.split("=", 1) for item in a.feature)
    if len(spec) != len(a.feature):
        p.error("Duplicate feature")
    g = grid(next(iter(spec.values())))
    features = {k: raster(v, g) for k, v in spec.items()}
    events = [
        (
            i["event"],
            raster(i["target"], g),
            raster(i["ndvi"], g) if i.get("ndvi") else None,
        )
        for i in read(a.events)
    ]
    if len({nd is None for _, _, nd in events}) > 1:
        p.error("Supply NDVI for every event or none")
    rows = score(features, events, a.alpha)
    try:
        rows.extend(score(features, events, a.alpha, True))
    except ValueError as exc:
        warnings.warn(f"Common mask unavailable: {exc}")
    table(a.out, rows)


if __name__ == "__main__":
    main()
