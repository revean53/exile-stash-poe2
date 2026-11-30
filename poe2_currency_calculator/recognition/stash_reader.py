"""Currency Stash Tab verification and stack-count digit recognition using Pillow."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Literal

from PIL import Image

from config import BUNDLE_DIR

LAYOUT_FILE = BUNDLE_DIR / "recognition" / "stash_layout.json"
TEMPLATES_DIR = BUNDLE_DIR / "recognition" / "digit_templates"

MIN_DIGIT_ZNCC = 0.80
LOW_CONFIDENCE_THRESHOLD = 0.85
MIN_DIGIT_MARGIN = 0.04


@dataclass(slots=True)
class SlotReadResult:
    currency_id: str
    quantity: int | Literal["unknown"]
    confidence: float
    tier_verified: bool = True
    note: str = ""

    @property
    def needs_review(self) -> bool:
        return self.quantity == "unknown" or self.confidence < LOW_CONFIDENCE_THRESHOLD


@dataclass(slots=True)
class StashReadReport:
    is_valid_tab: bool
    error_message: str
    slots: dict[str, SlotReadResult]
    resolution: tuple[int, int]


def _img_vector(img: Image.Image) -> list[float]:
    return [float(v) for v in img.get_flattened_data()]


def _zncc(a: list[float], b: list[float]) -> float:
    n = len(a)
    if n == 0 or n != len(b):
        return 0.0
    mean_a = sum(a) / n
    mean_b = sum(b) / n
    num = 0.0
    da = 0.0
    db = 0.0
    for va, vb in zip(a, b):
        xa = va - mean_a
        xb = vb - mean_b
        num += xa * xb
        da += xa * xa
        db += xb * xb
    denom = math.sqrt(da * db)
    if denom <= 1e-6:
        return 0.0
    return num / denom


class StashReader:
    """Reads Exalted, Chaos, and Divine currency families from a cropped Currency Stash Tab."""

    def __init__(
        self,
        layout_file: Path = LAYOUT_FILE,
        templates_dir: Path = TEMPLATES_DIR,
    ) -> None:
        self.layout = json.loads(layout_file.read_text(encoding="utf-8"))
        self.templates: dict[str, list[list[float]]] = {}
        for d in range(10):
            vecs: list[list[float]] = []
            for p in sorted(templates_dir.glob(f"{d}*.png")):
                im = Image.open(p).convert("L").resize((12, 16), Image.Resampling.BILINEAR)
                vecs.append(_img_vector(im))
            if vecs:
                self.templates[str(d)] = vecs

    @staticmethod
    def _crop_rel(img: Image.Image, rel: dict) -> Image.Image:
        w, h = img.size
        x0 = max(0, int(round(rel["x"] * w)))
        y0 = max(0, int(round(rel["y"] * h)))
        x1 = min(w, int(round((rel["x"] + rel["w"]) * w)))
        y1 = min(h, int(round((rel["y"] + rel["h"]) * h)))
        return img.crop((x0, y0, max(x0 + 1, x1), max(y0 + 1, y1)))

    def verify_currency_tab(self, region_img: Image.Image) -> tuple[bool, str]:
        """Verify that the cropped region is actually a PoE2 Currency Stash Tab."""
        if region_img.width < 180 or region_img.height < 180:
            return False, "Captured region is too small to be a Currency Stash Tab."

        tv = self.layout.get("tab_verification", {})
        well_cfg = tv.get("crafting_well")
        if well_cfg:
            well = self._crop_rel(region_img, well_cfg).convert("L")
            vals = list(well.get_flattened_data())
            mean_luma = sum(vals) / max(1, len(vals))
            if mean_luma > float(well_cfg.get("max_mean_luma", 55.0)):
                return (
                    False,
                    "This does not look like the PoE2 Currency Stash Tab "
                    "(center crafting well not detected). Please open the Currency tab and reselect if needed.",
                )

        # Ensure slot interiors are not uniformly bright/blank white
        gray = region_img.convert("L")
        g_vals = list(gray.get_flattened_data())
        overall_mean = sum(g_vals) / max(1, len(g_vals))
        if overall_mean > 120.0 or overall_mean < 6.0:
            return (
                False,
                "Captured region brightness does not match a PoE2 Currency Stash Tab.",
            )

        return True, ""

    @staticmethod
    def _to_whiteness(rgb_img: Image.Image) -> Image.Image:
        rgb = rgb_img.convert("RGB")
        px = rgb.load()
        w, h = rgb.size
        out = Image.new("L", (w, h))
        opx = out.load()
        for y in range(h):
            for x in range(w):
                r, g, b = px[x, y]
                opx[x, y] = min(r, g, b)
        return out

    def _segment_digits(self, digit_crop: Image.Image) -> list[Image.Image]:
        """Segment individual digit glyphs from the slot's top-left count box."""
        gray = self._to_whiteness(digit_crop)
        cw, ch = gray.size
        px = gray.load()

        col_peaks = [max(px[x, y] for y in range(ch)) for x in range(cw)]
        global_peak = max(col_peaks, default=0)
        if global_peak < 130:
            return []

        thresh = max(125, int(global_peak * 0.64))
        active_cols = [x for x, pk in enumerate(col_peaks) if pk >= thresh]
        if not active_cols:
            return []

        spans: list[list[int]] = []
        for x in active_cols:
            if not spans or x > spans[-1][1] + 1:
                spans.append([x, x])
            else:
                spans[-1][1] = x

        # Recursively split merged multi-digit spans at local column-sum valleys
        min_split_w = max(9, int(round(cw * 0.24)))
        split_spans: list[tuple[int, int]] = []

        def _split_span(x0: int, x1: int) -> None:
            w = x1 - x0 + 1
            if w > int(round(cw * 0.52)) and x0 > int(round(cw * 0.30)):
                return
            if w >= min_split_w and (x1 - x0) >= 6:
                col_sums = [
                    (x, sum(px[x, y] for y in range(ch)))
                    for x in range(x0 + 2, x1 - 1)
                ]
                if col_sums:
                    vx, vmin = min(col_sums, key=lambda t: t[1])
                    avg_sum = sum(s for _, s in col_sums) / len(col_sums)
                    if vmin < avg_sum * 0.92 or w >= int(round(cw * 0.30)):
                        _split_span(x0, max(x0, vx - 1))
                        _split_span(min(x1, vx + 1), x1)
                        return
            split_spans.append((x0, x1))

        for x0, x1 in spans:
            _split_span(x0, x1)

        glyphs: list[Image.Image] = []
        min_h = max(5, int(round(ch * 0.35)))
        max_y0 = max(3, int(round(ch * 0.45)))
        prev_x1: int | None = None
        for x0, x1 in split_spans:
            if (x1 - x0 + 1) < 2:
                continue
            # A large horizontal gap after already finding digits indicates orb artwork
            if prev_x1 is not None and (x0 - prev_x1) > max(4, int(round(cw * 0.14))):
                break
            ys = [
                y
                for y in range(ch)
                for x in range(x0, x1 + 1)
                if px[x, y] >= max(115, int(global_peak * 0.58))
            ]
            if not ys:
                continue
            y0, y1 = min(ys), max(ys)
            if y0 > max_y0 or (y1 - y0 + 1) < min_h:
                continue
            g = gray.crop((x0, y0, x1 + 1, y1 + 1)).resize((12, 16), Image.Resampling.BILINEAR)
            glyphs.append(g)
            prev_x1 = x1

        return glyphs

    def _match_digit(self, glyph: Image.Image) -> tuple[str | None, float]:
        if not self.templates:
            return None, 0.0
        vec = _img_vector(glyph)
        scores = sorted(
            (
                (digit, max(_zncc(vec, tv) for tv in tpl_vecs))
                for digit, tpl_vecs in self.templates.items()
            ),
            key=lambda t: -t[1],
        )
        best_digit, best_score = scores[0]
        second_score = scores[1][1] if len(scores) > 1 else 0.0
        if best_score < MIN_DIGIT_ZNCC:
            return None, max(0.0, best_score)
        if best_score < 0.92 and (best_score - second_score) < MIN_DIGIT_MARGIN:
            return None, max(0.0, best_score)
        return best_digit, min(1.0, best_score)

    def _verify_tier_mark(self, slot_img: Image.Image, expected_tier: int) -> bool:
        if expected_tier == 1:
            return True
        tier_box = self._crop_rel(slot_img, self.layout["tier_mark_in_slot"]).convert("L")
        vals = list(tier_box.get_flattened_data())
        return max(vals, default=0) >= 85

    def read_slot(self, slot_img: Image.Image, currency_id: str, expected_tier: int) -> SlotReadResult:
        digit_crop = self._crop_rel(slot_img, self.layout["digit_box_in_slot"])
        icon_crop = self._crop_rel(slot_img, self.layout["icon_box_in_slot"]).convert("L")
        icon_vals = list(icon_crop.get_flattened_data())
        icon_mean = sum(icon_vals) / max(1, len(icon_vals))
        icon_max = max(icon_vals, default=0)

        glyphs = self._segment_digits(digit_crop)
        if not glyphs:
            # Treat as empty (0) ONLY when icon area is genuinely dark & ghosted
            if icon_mean < 35.0 and icon_max < 95:
                return SlotReadResult(
                    currency_id=currency_id,
                    quantity=0,
                    confidence=0.98,
                    tier_verified=True,
                )
            return SlotReadResult(
                currency_id=currency_id,
                quantity="unknown",
                confidence=0.0,
                tier_verified=False,
                note="Icon present but stack count unreadable",
            )

        digits: list[str] = []
        confs: list[float] = []
        for g in glyphs:
            d, conf = self._match_digit(g)
            if d is None:
                return SlotReadResult(
                    currency_id=currency_id,
                    quantity="unknown",
                    confidence=conf,
                    tier_verified=False,
                    note="Low-confidence digit read",
                )
            digits.append(d)
            confs.append(conf)

        try:
            qty = int("".join(digits))
        except ValueError:
            return SlotReadResult(
                currency_id=currency_id,
                quantity="unknown",
                confidence=0.0,
                tier_verified=False,
                note="Invalid digit sequence",
            )

        tier_ok = self._verify_tier_mark(slot_img, expected_tier)
        min_conf = min(confs) if confs else 0.0
        if not tier_ok:
            min_conf = min(min_conf, 0.65)

        return SlotReadResult(
            currency_id=currency_id,
            quantity=qty,
            confidence=round(min_conf, 3),
            tier_verified=tier_ok,
            note="" if tier_ok else "Tier mark unverified",
        )

    def read_stash(self, region_img: Image.Image) -> StashReadReport:
        """Verify Currency Stash Tab and read all configured currency slots."""
        ok, err = self.verify_currency_tab(region_img)
        if not ok:
            return StashReadReport(
                is_valid_tab=False,
                error_message=err,
                slots={},
                resolution=region_img.size,
            )

        results: dict[str, SlotReadResult] = {}
        for cid, cfg in self.layout.get("slots", {}).items():
            slot_img = self._crop_rel(region_img, cfg)
            expected_tier = int(cfg.get("tier", 1))
            results[cid] = self.read_slot(slot_img, cid, expected_tier)

        return StashReadReport(
            is_valid_tab=True,
            error_message="",
            slots=results,
            resolution=region_img.size,
        )
