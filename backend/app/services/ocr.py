import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import cv2
import fitz  # PyMuPDF
import numpy as np
from PIL import Image

logger = logging.getLogger("hisab.ocr")


class OCRExtractionPipeline:
    def __init__(self):
        # Regular expressions for common invoice patterns
        self.gstin_pattern = re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}\b")
        self.email_pattern = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
        self.phone_pattern = re.compile(
            r"(?:\+?1[\-\s]?)?\(?\d{3}\)?[\-\s]?\d{3}[\-\s]?\d{4}|\b(?:\+91[\-\s]?)?[6789]\d{9}\b"
        )
        # Match numeric dates (DD/MM/YY, DD/MM/YYYY, YYYY-MM-DD) even when adjacent to non-digit text
        self.date_pattern = re.compile(
            r"(?<!\d)(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4}|\d{4}[-/\.]\d{1,2}[-/\.]\d{1,2})(?!\d)"
        )
        self.alpha_date_pattern = re.compile(
            r"\b(\d{1,2}[-\s](?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[-\s,]*\d{2,4})\b",
            re.IGNORECASE,
        )
        self._ocr_engine = None

    @property
    def ocr_engine(self):
        """Lazy-loaded RapidOCR engine with PaddleOCR PP-OCRv4 models."""
        if self._ocr_engine is None:
            try:
                from rapidocr_onnxruntime import RapidOCR

                self._ocr_engine = RapidOCR()
            except Exception:
                self._ocr_engine = None
        return self._ocr_engine

    @staticmethod
    def _apply_exif_orientation(image_path: str, img: np.ndarray) -> np.ndarray:
        """Applies EXIF orientation tag (common on mobile camera JPEGs) without altering pixel channels."""
        try:
            with Image.open(image_path) as pil_img:
                exif = pil_img.getexif()
                orientation = exif.get(274) if exif else None
        except Exception:
            return img

        if orientation == 2:
            return cv2.flip(img, 1)
        if orientation == 3:
            return cv2.rotate(img, cv2.ROTATE_180)
        if orientation == 4:
            return cv2.flip(img, 0)
        if orientation == 5:
            return cv2.flip(cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE), 1)
        if orientation == 6:
            return cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        if orientation == 7:
            return cv2.flip(cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE), 1)
        if orientation == 8:
            return cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
        return img

    def read_image_safely(self, image_path: str) -> Optional[np.ndarray]:
        """Safely reads an image from disk using raw bytes to avoid path encoding issues."""
        try:
            if not os.path.exists(image_path) or os.path.getsize(image_path) == 0:
                return None
            with open(image_path, "rb") as f:
                file_bytes = np.frombuffer(f.read(), dtype=np.uint8)
            if len(file_bytes) == 0:
                return None
            img = cv2.imdecode(file_bytes, cv2.IMREAD_UNCHANGED)
            if img is None:
                return None
            return self._apply_exif_orientation(image_path, img)
        except Exception:
            return None

    def preprocess_image(self, image_path: str) -> Optional[np.ndarray]:
        """
        Applies robust image decoding, aspect-ratio preserving downscaling for
        excessively large images (>2000px) to prevent memory exhaustion,
        and alpha channel composite over white background for transparent images.
        Does not apply to PDFs.
        """
        img = self.read_image_safely(image_path)
        if img is None:
            return None

        # Downscale excessively large raster images while strictly preserving aspect ratio
        h, w = img.shape[:2]
        max_dim = max(h, w)
        if max_dim > 2000:
            scale = 2000.0 / float(max_dim)
            new_w = max(1, int(round(w * scale)))
            new_h = max(1, int(round(h * scale)))
            img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)

        # Handle 4-channel RGBA / BGRA images (e.g. transparent PNGs)
        if len(img.shape) == 3 and img.shape[2] == 4:
            bgr = img[:, :, :3].astype(np.float32)
            alpha = (img[:, :, 3].astype(np.float32) / 255.0)[:, :, np.newaxis]
            white_bg = np.ones_like(bgr) * 255.0
            composite = (bgr * alpha + white_bg * (1.0 - alpha)).astype(np.uint8)
            return composite
        return img

    @staticmethod
    def _build_thermal_enhanced_variant(img: np.ndarray) -> np.ndarray:
        """
        Enhances faded thermal receipts and closely spaced digits via:
        1. Upscaling low/medium-resolution images so thin digits have sufficient width.
        2. Illumination/background normalization (removes shadows and paper grain).
        3. Gentle contrast stretch so column whitespace stays crisp and unmerged.
        """
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img.copy()

        h, w = gray.shape[:2]
        max_dim = max(h, w)
        if max_dim <= 1200:
            scale = 2.0
        elif max_dim <= 1600:
            scale = 1.5
        else:
            scale = 1.0

        if scale > 1.0:
            up = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        else:
            up = gray

        uh, uw = up.shape[:2]
        k = max(31, (int(min(uh, uw) * 0.04) // 2) * 2 + 1)
        bg = cv2.GaussianBlur(up, (k, k), 0)
        norm = np.clip((up.astype(np.float32) / np.maximum(bg.astype(np.float32), 1.0)) * 255.0, 0, 255).astype(
            np.uint8
        )
        stretched = np.clip((norm.astype(np.float32) - 40.0) * (255.0 / 195.0), 0, 255).astype(np.uint8)
        return stretched

    @staticmethod
    def _normalize_ocr_boxes(ocr_results: Any, width: int, height: int) -> List[Dict[str, Any]]:
        if not ocr_results or width <= 0 or height <= 0:
            return []
        boxes: List[Dict[str, Any]] = []
        for item in ocr_results:
            box, text, score = item[0], item[1], float(item[2])
            text_str = str(text).strip()
            if not text_str:
                continue
            xs = [float(pt[0]) for pt in box]
            ys = [float(pt[1]) for pt in box]
            x1, x2 = min(xs), max(xs)
            y1, y2 = min(ys), max(ys)
            boxes.append(
                {
                    "text": text_str,
                    "score": score,
                    "nx1": x1 / width,
                    "nx2": x2 / width,
                    "ny1": y1 / height,
                    "ny2": y2 / height,
                    "nxc": (x1 + x2) / (2.0 * width),
                    "nyc": (y1 + y2) / (2.0 * height),
                    "nw": (x2 - x1) / width,
                    "nh": (y2 - y1) / height,
                }
            )
        return boxes

    @staticmethod
    def _box_iou(a: Dict[str, Any], b: Dict[str, Any]) -> float:
        ix1 = max(a["nx1"], b["nx1"])
        iy1 = max(a["ny1"], b["ny1"])
        ix2 = min(a["nx2"], b["nx2"])
        iy2 = min(a["ny2"], b["ny2"])
        if ix2 <= ix1 or iy2 <= iy1:
            return 0.0
        inter = (ix2 - ix1) * (iy2 - iy1)
        area_a = max(1e-9, (a["nx2"] - a["nx1"]) * (a["ny2"] - a["ny1"]))
        area_b = max(1e-9, (b["nx2"] - b["nx1"]) * (b["ny2"] - b["ny1"]))
        return inter / (area_a + area_b - inter)

    @staticmethod
    def _vertical_overlap_ratio(a: Dict[str, Any], b: Dict[str, Any]) -> float:
        iy1 = max(a["ny1"], b["ny1"])
        iy2 = min(a["ny2"], b["ny2"])
        if iy2 <= iy1:
            return 0.0
        min_h = max(1e-9, min(a["nh"], b["nh"]))
        return (iy2 - iy1) / min_h

    @staticmethod
    def _horizontal_overlap_ratio(a: Dict[str, Any], b: Dict[str, Any]) -> float:
        ix1 = max(a["nx1"], b["nx1"])
        ix2 = min(a["nx2"], b["nx2"])
        if ix2 <= ix1:
            return 0.0
        min_w = max(1e-9, min(a["nw"], b["nw"]))
        return (ix2 - ix1) / min_w

    def _fuse_ocr_passes(
        self, base_boxes: List[Dict[str, Any]], enh_boxes: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Merges baseline and thermal-enhanced OCR passes in normalized coordinates:
        - Replaces a wide base box if the enhanced pass cleanly splits it into 2+ non-overlapping tokens
          (prevents adjacent column digits like '1' + '33.33' from fusing into '133.33').
        - Fills spatial gaps where the baseline detector missed faint/small text.
        - Preserves clean high-confidence baseline boxes over noisy enhanced variants.
        """
        if not enh_boxes:
            return base_boxes
        if not base_boxes:
            return enh_boxes

        replaced_base_indices = set()
        consumed_enh_indices = set()
        result_boxes: List[Dict[str, Any]] = []

        # 1. Detect merged wide base boxes split into >= 2 enhanced boxes on the same row
        for b_idx, b in enumerate(base_boxes):
            contained = []
            for e_idx, e in enumerate(enh_boxes):
                if self._vertical_overlap_ratio(b, e) >= 0.45:
                    # e lies substantially within b's horizontal span
                    if e["nx1"] >= b["nx1"] - 0.02 and e["nx2"] <= b["nx2"] + 0.02:
                        contained.append((e_idx, e))
            if len(contained) >= 2:
                # Ensure the enhanced sub-boxes are horizontally distinct and high confidence
                contained.sort(key=lambda item: item[1]["nx1"])
                distinct = True
                for k in range(len(contained) - 1):
                    if self._horizontal_overlap_ratio(contained[k][1], contained[k + 1][1]) > 0.35:
                        distinct = False
                        break
                avg_enh_score = sum(item[1]["score"] for item in contained) / len(contained)
                if distinct and avg_enh_score >= 0.85:
                    replaced_base_indices.add(b_idx)
                    for e_idx, e in contained:
                        consumed_enh_indices.add(e_idx)
                        result_boxes.append(e)

        # 2. Keep remaining base boxes, upgrading only when overlapping enhanced box is clearly better
        for b_idx, b in enumerate(base_boxes):
            if b_idx in replaced_base_indices:
                continue
            chosen = b
            for e_idx, e in enumerate(enh_boxes):
                if e_idx in consumed_enh_indices:
                    continue
                iou = self._box_iou(b, e)
                if iou >= 0.40 or (
                    self._vertical_overlap_ratio(b, e) >= 0.6 and self._horizontal_overlap_ratio(b, e) >= 0.6
                ):
                    consumed_enh_indices.add(e_idx)
                    # Only prefer enhanced over base when base score is weak or enhanced adds decimal precision
                    if b["score"] < 0.88 and e["score"] >= b["score"] + 0.05:
                        # Avoid replacing clean integer '1' with noisy '.1'
                        if not (re.fullmatch(r"\d+", b["text"]) and e["text"].startswith(".")):
                            chosen = e
                    break
            result_boxes.append(chosen)

        # 3. Fill spatial gaps where baseline missed boxes completely (e.g., faded '33.33')
        for e_idx, e in enumerate(enh_boxes):
            if e_idx in consumed_enh_indices:
                continue
            overlaps_any = any(
                self._box_iou(e, existing) >= 0.15
                or (
                    self._vertical_overlap_ratio(e, existing) >= 0.45
                    and self._horizontal_overlap_ratio(e, existing) >= 0.35
                )
                for existing in result_boxes
            )
            if not overlaps_any and e["score"] >= 0.70:
                result_boxes.append(e)

        return result_boxes

    def _run_ocr_with_enhancement(self, img: np.ndarray) -> tuple[List[Dict[str, Any]], float]:
        """
        Executes RapidOCR on the image, automatically running a thermal-enhanced
        pass when needed (low/medium resolution or faded/low-confidence detections)
        and fusing spatial boxes.
        """
        h, w = img.shape[:2]
        ocr_res1, _ = self.ocr_engine(img)
        base_boxes = self._normalize_ocr_boxes(ocr_res1, w, h)

        mean_conf = (sum(b["score"] for b in base_boxes) / len(base_boxes)) if base_boxes else 0.0
        should_run_enhanced = (
            min(h, w) < 1600
            or len(base_boxes) < 25
            or mean_conf < 0.96
            or any(b["score"] < 0.90 for b in base_boxes)
        )

        if should_run_enhanced:
            try:
                enh_img = self._build_thermal_enhanced_variant(img)
                eh, ew = enh_img.shape[:2]
                ocr_res2, _ = self.ocr_engine(enh_img)
                enh_boxes = self._normalize_ocr_boxes(ocr_res2, ew, eh)
                fused = self._fuse_ocr_passes(base_boxes, enh_boxes)
            except Exception as exc:
                logger.debug("Enhanced OCR pass skipped due to error: %s", exc)
                fused = base_boxes
        else:
            fused = base_boxes

        avg_conf = (sum(b["score"] for b in fused) / len(fused)) if fused else 0.0
        return fused, avg_conf

    def _group_boxes_into_structured_lines(
        self, boxes: List[Dict[str, Any]]
    ) -> tuple[List[str], List[List[Dict[str, Any]]], float]:
        """
        Groups normalized OCR bounding boxes into reading lines based on vertical proximity
        to row anchor (avoiding running-average drift across skewed rows), sorted left-to-right.
        """
        if not boxes:
            return [], [], 0.0

        sorted_boxes = sorted(boxes, key=lambda b: (b["nyc"], b["nx1"]))
        heights = sorted(b["nh"] for b in sorted_boxes if b["nh"] > 0)
        median_h = heights[len(heights) // 2] if heights else 0.02
        y_tolerance = max(0.008, median_h * 0.62)

        lines: List[List[Dict[str, Any]]] = []
        current_line: List[Dict[str, Any]] = []
        anchor_y: Optional[float] = None

        for b in sorted_boxes:
            if anchor_y is None or abs(b["nyc"] - anchor_y) <= y_tolerance or self._vertical_overlap_ratio(
                current_line[0], b
            ) >= 0.55:
                current_line.append(b)
                if anchor_y is None:
                    anchor_y = b["nyc"]
                else:
                    # Keep anchor anchored to median of line rather than drifting on final outliers
                    ys = sorted(item["nyc"] for item in current_line)
                    anchor_y = ys[len(ys) // 2]
            else:
                current_line.sort(key=lambda item: item["nx1"])
                lines.append(current_line)
                current_line = [b]
                anchor_y = b["nyc"]

        if current_line:
            current_line.sort(key=lambda item: item["nx1"])
            lines.append(current_line)

        formatted_lines = [" ".join(b["text"] for b in line) for line in lines]
        confidences = [b["score"] for b in boxes]
        avg_conf = sum(confidences) / len(confidences) if confidences else 0.85
        return formatted_lines, lines, avg_conf

    def _group_ocr_blocks_into_lines(self, ocr_results) -> tuple[List[str], List[Dict[str, Any]], float]:
        """Compatibility wrapper converting raw RapidOCR boxes into grouped text lines."""
        if not ocr_results:
            return [], [], 0.0
        # Estimate canvas bounds from box coordinates
        max_x = max((max(pt[0] for pt in item[0]) for item in ocr_results), default=1000.0)
        max_y = max((max(pt[1] for pt in item[0]) for item in ocr_results), default=1000.0)
        norm_boxes = self._normalize_ocr_boxes(ocr_results, max(1, int(max_x)), max(1, int(max_y)))
        formatted_lines, _, avg_conf = self._group_boxes_into_structured_lines(norm_boxes)
        return formatted_lines, norm_boxes, avg_conf

    def extract_document(self, file_path: str, mime_type: Optional[str] = None) -> Dict[str, Any]:
        """
        Ingests PDF or image, runs PaddleOCR/RapidOCR detection & recognition for images
        and scanned PDFs, or extracts PyMuPDF layout for digital PDFs.
        Returns complete normalized invoice metadata, line items, totals, and confidence signals.
        """
        text_lines: List[str] = []
        structured_lines: List[List[Dict[str, Any]]] = []
        raw_ocr_boxes: List[Dict[str, Any]] = []
        page_count = 1
        confidence_scores: List[float] = []
        ocr_failed = False
        ocr_error_message = None
        is_pdf = (mime_type == "application/pdf") or file_path.lower().endswith(".pdf")

        if is_pdf:
            try:
                doc = fitz.open(file_path)
                page_count = len(doc)
                pdf_has_text = False

                for page in doc:
                    page_text = page.get_text("text")
                    if page_text and len(page_text.strip()) > 20:
                        pdf_has_text = True
                        for line in page_text.split("\n"):
                            clean_line = line.strip()
                            if clean_line:
                                text_lines.append(clean_line)

                # If scanned PDF (no extractable digital text layer), render pages to images & run OCR
                if not pdf_has_text and self.ocr_engine:
                    for page in doc:
                        try:
                            pix = page.get_pixmap(dpi=200)
                            img_np = np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.h, pix.w, pix.n))
                            if pix.n == 4:
                                img_np = cv2.cvtColor(img_np, cv2.COLOR_BGRA2BGR)
                            p_boxes, p_conf = self._run_ocr_with_enhancement(img_np)
                            p_lines, p_struct, p_conf = self._group_boxes_into_structured_lines(p_boxes)
                            text_lines.extend(p_lines)
                            structured_lines.extend(p_struct)
                            raw_ocr_boxes.extend(p_boxes)
                            confidence_scores.append(p_conf)
                        except Exception as e:
                            logger.error(f"RapidOCR page extraction failed on PDF {file_path}: {e}", exc_info=True)
                            ocr_failed = True
                            ocr_error_message = str(e)

                doc.close()
            except Exception as e:
                logger.error(f"PDF document reading error on {file_path}: {e}", exc_info=True)
                ocr_failed = True
                ocr_error_message = str(e)
        else:
            # Raster Image (PNG, JPG, JPEG, WEBP)
            page_count = 1
            preprocessed = self.preprocess_image(file_path)
            if self.ocr_engine:
                try:
                    if preprocessed is not None:
                        img_boxes, _ = self._run_ocr_with_enhancement(preprocessed)
                        img_lines, img_struct, img_conf = self._group_boxes_into_structured_lines(img_boxes)
                    else:
                        ocr_res, _ = self.ocr_engine(file_path)
                        img_lines, img_boxes, img_conf = self._group_ocr_blocks_into_lines(ocr_res)
                        img_struct = []
                    text_lines = img_lines
                    structured_lines = img_struct
                    raw_ocr_boxes = img_boxes
                    if img_boxes:
                        confidence_scores.append(img_conf)
                except Exception as e:
                    logger.error(f"RapidOCR raster extraction failed on image {file_path}: {e}", exc_info=True)
                    ocr_failed = True
                    ocr_error_message = str(e)

            # Fallback if OCR engine unavailable
            if not text_lines and not ocr_failed:
                try:
                    img_doc = fitz.open(file_path)
                    page = img_doc[0]
                    text = page.get_text("text")
                    if text:
                        text_lines = [l.strip() for l in text.split("\n") if l.strip()]
                    img_doc.close()
                except Exception:
                    pass

        full_text = "\n".join(text_lines)

        # 1. Currency Detection
        currency = "INR"
        if "$" in full_text or re.search(r"\bUSD\b", full_text, re.IGNORECASE):
            currency = "USD"
        elif "€" in full_text or re.search(r"\bEUR\b", full_text, re.IGNORECASE):
            currency = "EUR"
        elif "£" in full_text or re.search(r"\bGBP\b", full_text, re.IGNORECASE):
            currency = "GBP"
        elif "₹" in full_text or re.search(r"\b(?:INR|RS\.?|RUPEES)\b", full_text, re.IGNORECASE):
            currency = "INR"

        # 2. Tax Identification (GSTIN)
        gstins = self.gstin_pattern.findall(full_text)
        vendor_gstin = gstins[0] if len(gstins) > 0 else None
        customer_gstin = gstins[1] if len(gstins) > 1 else None

        # 3. Contact Details
        emails = self.email_pattern.findall(full_text)
        vendor_email = emails[0] if emails else None

        phones = self.phone_pattern.findall(full_text)
        vendor_phone = phones[0] if phones else None

        # 4. Dates Extraction
        invoice_date = None
        due_date = None

        for line in text_lines:
            if not due_date:
                m_due = re.search(
                    r"(?:due\s*date|payment\s*due|due)[\s\.:]*(?<!\d)(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4}|\d{4}[-/\.]\d{1,2}[-/\.]\d{1,2})(?!\d)",
                    line,
                    re.IGNORECASE,
                )
                if m_due:
                    due_date = m_due.group(1).strip()

            if not invoice_date:
                m_inv = re.search(
                    r"(?:invoice\s*date|bill\s*date|date\s*of\s*issue|date)[\s\.:]*(?<!\d)(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4}|\d{4}[-/\.]\d{1,2}[-/\.]\d{1,2})(?!\d)",
                    line,
                    re.IGNORECASE,
                )
                if m_inv:
                    invoice_date = m_inv.group(1).strip()

        if not invoice_date:
            m_alpha = self.alpha_date_pattern.search(full_text)
            if m_alpha:
                invoice_date = m_alpha.group(1).strip()

        # Fallback to positional dates if labels were missing
        if not invoice_date or not due_date:
            all_dates = self.date_pattern.findall(full_text)
            if not invoice_date and len(all_dates) > 0:
                invoice_date = all_dates[0]
            if not due_date and len(all_dates) > 1:
                due_date = all_dates[1]

        # 5. Invoice / Bill Number Extraction
        invoice_number = None
        for i, line in enumerate(text_lines):
            clean = line.strip()
            if clean.upper() in ["TAX INVOICE", "INVOICE", "BILL OF SUPPLY", "RETAIL INVOICE"]:
                continue

            match = re.search(
                r"\b(?:invoice\s*(?:no\.?|num|number|#)|bill\s*(?:no\.?|num|number|#)|inv\s*(?:no\.?|#)|receipt\s*(?:no\.?|#)|no\.)[\s\.:]*([A-Za-z0-9\-_/]+)",
                clean,
                re.IGNORECASE,
            )
            if match:
                val = match.group(1).strip("<>|[](){},.;:")
                if len(val) >= 2 and val.upper() not in ["NO", "NUM", "DATE", "TAX"]:
                    invoice_number = val
                    break
            elif re.match(r"^(?:invoice|bill|inv)\s*(?:no\.?|#)?$", clean, re.IGNORECASE) and i + 1 < len(text_lines):
                next_val = text_lines[i + 1].strip("<>|[](){},.;: ")
                if len(next_val) >= 2 and not any(k in next_val.lower() for k in ["date", "tax", "gstin"]):
                    invoice_number = next_val
                    break

        # 6. Amounts, Taxes & Totals Extraction
        subtotal = 0.0
        cgst_amount = 0.0
        sgst_amount = 0.0
        igst_amount = 0.0
        cgst_rate: Optional[float] = None
        sgst_rate: Optional[float] = None
        igst_rate: Optional[float] = None
        discount_amount = 0.0
        grand_total = 0.0
        round_off = 0.0

        def _extract_non_percent_amounts(text: str) -> List[float]:
            # Remove percentage expressions like "2.5%" or "18 %" before extracting currency numbers
            cleaned = re.sub(r"\d+(?:\.\d+)?\s*%+", " ", text)
            raw_nums = re.findall(r"([-+]?\s*(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)", cleaned)
            vals: List[float] = []
            for rn in raw_nums:
                try:
                    vals.append(float(rn.replace(",", "").replace(" ", "")))
                except ValueError:
                    pass
            return vals

        for idx, line in enumerate(text_lines):
            lower = line.lower()

            # Grand Total / Net Payable detection (skip "Total Qty", "Total Items", "Sub Total")
            if not any(skip in lower for skip in ["sub total", "subtotal", "total qty", "total items", "total quantity"]):
                if re.search(
                    r"\b(?:grand\s*total|total\s*amount|net\s*amount|net\s*payable|amount\s*payable|total\s*payable|bill\s*amount|invoice\s*total|g\.?\s*total|total)\b",
                    lower,
                ):
                    nums = _extract_non_percent_amounts(line)
                    if nums:
                        cand = abs(nums[-1])
                        if cand > grand_total:
                            grand_total = cand

            # Subtotal detection (also handles stacked/OCR-degraded "Sub Total" / "Sut. ... Total" labels)
            is_sub_line = bool(
                re.search(r"\b(?:sub\s*total|subtotal|taxable\s*value|taxable\s*amount|sut\.?)\b", lower)
            )
            if is_sub_line:
                nums = _extract_non_percent_amounts(line)
                if nums:
                    # Prefer rightmost value (avoids picking "Total Qty: 2" on combined rows)
                    cand = abs(nums[-1])
                    # Guard against picking quantity count when label says "Total Qty: 2 Sut." and amount is on next line
                    if "qty" in lower and len(nums) == 1 and idx + 1 < len(text_lines):
                        next_nums = _extract_non_percent_amounts(text_lines[idx + 1])
                        if next_nums:
                            cand = abs(next_nums[-1])
                    subtotal = cand
                elif idx + 1 < len(text_lines):
                    next_nums = _extract_non_percent_amounts(text_lines[idx + 1])
                    if next_nums:
                        subtotal = abs(next_nums[-1])

            # Taxes (CGST / SGST / IGST) with actual printed percentage extraction
            m_rate = re.search(r"(\d+(?:\.\d{1,2})?)\s*%", line)
            if "cgst" in lower:
                if m_rate:
                    cgst_rate = float(m_rate.group(1))
                nums = _extract_non_percent_amounts(line)
                if nums:
                    cgst_amount = abs(nums[-1])
            elif "sgst" in lower:
                if m_rate:
                    sgst_rate = float(m_rate.group(1))
                nums = _extract_non_percent_amounts(line)
                if nums:
                    sgst_amount = abs(nums[-1])
            elif "igst" in lower:
                if m_rate:
                    igst_rate = float(m_rate.group(1))
                nums = _extract_non_percent_amounts(line)
                if nums:
                    igst_amount = abs(nums[-1])
            elif "discount" in lower:
                nums = _extract_non_percent_amounts(line)
                if nums:
                    discount_amount = abs(nums[-1])
            elif "round off" in lower or "roundoff" in lower or "round-off" in lower:
                nums = _extract_non_percent_amounts(line)
                if nums:
                    round_off = nums[-1]

        # 7. Line Items Extraction (column-aware & confidence-aware)
        line_items = self._extract_line_items(
            text_lines,
            structured_lines=structured_lines,
            currency=currency,
            gst_rate=(cgst_rate or 0.0) + (sgst_rate or 0.0) + (igst_rate or 0.0) or None,
        )

        if subtotal == 0.0 and len(line_items) > 0:
            subtotal = round(sum(item["line_total"] for item in line_items), 2)

        if grand_total == 0.0:
            calculated_sum = max(0.0, subtotal - discount_amount) + cgst_amount + sgst_amount + igst_amount + round_off
            grand_total = round(calculated_sum, 2) if calculated_sum > 0 else subtotal

        # 8. Vendor Name Extraction
        vendor_name = self._extract_vendor_name(text_lines)

        # 9. Truthful Extraction Status, Confidence & Uncertain Field Flags
        uncertain_fields: List[Dict[str, Any]] = []
        low_conf_boxes = [b for b in raw_ocr_boxes if b["score"] < 0.80]
        for idx, item in enumerate(line_items):
            if item.get("confidence", 1.0) < 0.82 or item.get("needs_review"):
                uncertain_fields.append(
                    {
                        "field_name": "line_items",
                        "line_item_index": idx,
                        "message": f'Line item "{item["item_name"]}" was extracted with low confidence or column ambiguity. Please verify rate and quantity.',
                        "extracted_value": f"Qty {item['quantity']} × {item['unit_price']:.2f} = {item['line_total']:.2f}",
                    }
                )

        if ocr_failed or (not text_lines and not is_pdf):
            extraction_status = "OCR_FAILED"
            overall_confidence = 0.0
        else:
            mean_conf = (sum(confidence_scores) / len(confidence_scores)) if confidence_scores else 0.88
            if line_items:
                item_min_conf = min(it.get("confidence", 1.0) for it in line_items)
                mean_conf = min(mean_conf, (mean_conf * 0.7 + item_min_conf * 0.3))
            if not invoice_number or grand_total <= 0 or not vendor_name:
                extraction_status = "PARTIAL_EXTRACTION"
                overall_confidence = min(mean_conf, 0.70)
            else:
                extraction_status = "SUCCESS"
                # Do not artificially inflate confidence above actual OCR quality
                overall_confidence = round(min(max(mean_conf, 0.0), 0.99), 2)
                if low_conf_boxes and overall_confidence > 0.90:
                    overall_confidence = round(mean_conf, 2)

        taxes = []
        if cgst_amount > 0:
            inferred_cgst = cgst_rate if cgst_rate is not None else (
                round((cgst_amount / subtotal) * 100.0, 2) if subtotal > 0 else None
            )
            taxes.append({"tax_type": "CGST", "rate": inferred_cgst, "taxable_amount": subtotal, "tax_amount": cgst_amount})
        if sgst_amount > 0:
            inferred_sgst = sgst_rate if sgst_rate is not None else (
                round((sgst_amount / subtotal) * 100.0, 2) if subtotal > 0 else None
            )
            taxes.append({"tax_type": "SGST", "rate": inferred_sgst, "taxable_amount": subtotal, "tax_amount": sgst_amount})
        if igst_amount > 0:
            inferred_igst = igst_rate if igst_rate is not None else (
                round((igst_amount / subtotal) * 100.0, 2) if subtotal > 0 else None
            )
            taxes.append({"tax_type": "IGST", "rate": inferred_igst, "taxable_amount": subtotal, "tax_amount": igst_amount})

        return {
            "invoice_number": invoice_number,
            "invoice_date": invoice_date,
            "due_date": due_date,
            "currency": currency,
            "vendor_name": vendor_name,
            "vendor_gstin": vendor_gstin,
            "vendor_phone": vendor_phone,
            "vendor_email": vendor_email,
            "customer_gstin": customer_gstin,
            "subtotal": subtotal,
            "discount_amount": discount_amount,
            "taxable_amount": max(0.0, round(subtotal - discount_amount, 2)),
            "cgst_amount": cgst_amount,
            "sgst_amount": sgst_amount,
            "igst_amount": igst_amount,
            "round_off": round_off,
            "grand_total": grand_total,
            "page_count": page_count,
            "overall_confidence": round(overall_confidence, 2),
            "line_items": line_items,
            "taxes": taxes,
            "raw_text": full_text,
            "extraction_status": extraction_status,
            "ocr_error": ocr_error_message,
            "uncertain_fields": uncertain_fields,
        }

    def _extract_vendor_name(self, text_lines: List[str]) -> Optional[str]:
        """Heuristically extracts the issuer / vendor company name from the top of the document."""
        excluded_words = {
            "tax invoice", "invoice", "bill of supply", "retail invoice", "gstin",
            "date", "original", "page", "billed to", "bill to", "ship to", "payment details",
            "account", "total", "subtotal", "due date", "description", "quantity", "price",
            "customer", "client", "terms", "conditions", "item", "cashier", "token no",
        }

        # 1. Recognizable business/vendor name with formal company suffix anywhere outside billing/item lines
        for line in text_lines:
            clean = line.strip()
            if any(clean.lower().startswith(ex) for ex in ["billed", "bill to", "ship to", "item", "total", "date", "no."]):
                continue
            m = re.search(
                r"\b([A-Z0-9][A-Za-z0-9\s&]{1,30}(?:Service|Services|Pvt|Ltd|Inc|Corp|LLC|Enterprises|Supplies|Store|Solutions|Technologies|Trading))\b",
                clean,
            )
            if m:
                cand = m.group(1).strip()
                if len(cand) > 3 and not any(ex in cand.lower() for ex in excluded_words):
                    return cand

        # 2. Top lines of document before invoice metadata or table
        for line in text_lines[:6]:
            clean = line.strip()
            lower = clean.lower()
            if not any(k in lower for k in excluded_words):
                if len(clean) > 3 and not re.match(r"^\d+$", clean) and not self.phone_pattern.search(clean):
                    if not any(c in clean for c in "$₹€£"):
                        return clean

        return None

    @staticmethod
    def _is_footer_line(lower: str) -> bool:
        return any(
            stop in lower
            for stop in [
                "subtotal", "sub total", "total qty", "total items", "total quantity",
                "total$", "total :", "grand total", "net payable", "bill amount",
                "taxable value", "cgst", "sgst", "igst", "billed to", "bill to",
                "payment details", "terms & conditions", "due date", "paid via",
                "thanks for", "thank you",
            ]
        ) or (lower.startswith("total") and any(c.isdigit() or c in "$₹€£" for c in lower))

    @staticmethod
    def _detect_column_positions(header_boxes: List[Dict[str, Any]]) -> Dict[str, float]:
        """Infers approximate normalized x-centers for qty, price/rate, and amount/total columns."""
        cols: Dict[str, float] = {}
        for b in header_boxes:
            parts = re.split(r"\s+", b["text"].strip())
            n_parts = len(parts)
            for idx, part in enumerate(parts):
                p_low = part.lower().strip(".:")
                # Approximate horizontal center of sub-word inside merged header box
                sub_xc = b["nx1"] + (b["nw"] * ((idx + 0.5) / max(1, n_parts)))
                if any(k in p_low for k in ["qty", "quantity"]):
                    cols["qty"] = sub_xc
                elif any(k in p_low for k in ["rate", "price", "mrp"]):
                    cols["rate"] = sub_xc
                elif any(k in p_low for k in ["amount", "amt", "amour", "total", "value"]):
                    cols["amount"] = sub_xc
        return cols

    def _extract_line_items(
        self,
        lines: List[str],
        structured_lines: Optional[List[List[Dict[str, Any]]]] = None,
        currency: str = "INR",
        gst_rate: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """
        Extracts individual line item rows with description, unit price, quantity, line total,
        and per-item confidence. Supports wrapped item descriptions and column-guided mapping.
        """
        items: List[Dict[str, Any]] = []
        table_started = False
        col_positions: Dict[str, float] = {}
        use_struct = bool(structured_lines and len(structured_lines) == len(lines))
        effective_tax_rate = gst_rate if gst_rate is not None else (18.0 if currency == "INR" else 0.0)

        for row_idx, line in enumerate(lines):
            lower = line.lower()

            # Detect table header row (supports "amt", "amour"/"amoun" clipped thermal headers)
            if not table_started and (
                any(h in lower for h in ["item", "description", "desc", "particulars", "product", "service"])
                and any(h in lower for h in ["qty", "quantity", "rate", "price", "mrp", "amount", "amt", "amour", "total", "value"])
            ):
                table_started = True
                if use_struct and structured_lines is not None:
                    col_positions = self._detect_column_positions(structured_lines[row_idx])
                continue

            if not table_started:
                continue

            if self._is_footer_line(lower):
                break

            row_boxes = structured_lines[row_idx] if (use_struct and structured_lines is not None) else []

            # Extract numeric tokens, preserving box coordinates and OCR confidence if available
            numeric_tokens: List[Dict[str, Any]] = []
            text_tokens: List[str] = []

            if row_boxes:
                qty_boundary = col_positions.get("qty", 0.42)
                for b in row_boxes:
                    txt = b["text"].strip()
                    # Check if box is purely numeric/currency (e.g. "1", ".1", "₹33.33", "28.5")
                    m_pure = re.fullmatch(r"[$€₹£]?\s*(\.?\d+(?:,\d{3})*(?:\.\d{1,2})?)", txt)
                    if m_pure and b["nx1"] >= qty_boundary - 0.10:
                        raw_num = m_pure.group(1).replace(",", "")
                        # Handle stray leading dot on single integer in qty column (e.g. '.1' -> '1' with lower conf)
                        leading_dot_artifact = raw_num.startswith(".") and len(raw_num) == 2
                        val = float(raw_num[1:] if leading_dot_artifact else raw_num)
                        conf = min(b["score"], 0.72) if leading_dot_artifact else b["score"]
                        numeric_tokens.append({"val": val, "nxc": b["nxc"], "score": conf})
                    else:
                        # Check for mixed text+numbers inside a single box (e.g., "Item 1 $100 $100")
                        sub_nums = re.findall(r"[$€₹£]?\s*((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)", txt)
                        if sub_nums and b["nx1"] >= qty_boundary - 0.10 and not re.search(r"[A-Za-z]{2,}", txt):
                            for sn in sub_nums:
                                try:
                                    numeric_tokens.append({"val": float(sn.replace(",", "")), "nxc": b["nxc"], "score": b["score"]})
                                except ValueError:
                                    pass
                        else:
                            text_tokens.append(txt)

            # Fallback regex path for digital PDFs or lines without structured boxes
            if not row_boxes or (not numeric_tokens and not text_tokens):
                m_nums = re.findall(r"[$€₹£]?\s*((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)", line)
                for n in m_nums:
                    try:
                        clean_n = n.replace(",", "")
                        if clean_n:
                            numeric_tokens.append({"val": float(clean_n), "nxc": 0.75, "score": 0.95})
                    except ValueError:
                        pass

            # Wrapped multi-line description continuation (no numbers on this line, text in left column)
            if not numeric_tokens:
                clean_cont = re.sub(r"[-_=*]{3,}", "", line).strip()
                if clean_cont and len(clean_cont) >= 2 and items:
                    # Only append if text sits in description area (not right-aligned metadata)
                    if not row_boxes or row_boxes[0]["nx1"] < col_positions.get("qty", 0.45):
                        items[-1]["item_name"] = f"{items[-1]['item_name']} {clean_cont}".strip()
                continue

            valid_nums = [nt["val"] for nt in numeric_tokens]

            # Build item description cleanly
            if text_tokens:
                desc = " ".join(text_tokens).strip()
            else:
                desc = re.sub(r"[$€₹£]?\s*(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?", "", line).strip()
            desc = re.sub(r"\s+", " ", desc)

            item_label_match = re.search(r"\b(item\s*\d+|product\s*\d+|service\s*\d+)\b", line, re.IGNORECASE)
            if item_label_match:
                desc = item_label_match.group(1).title()
            elif not desc or len(desc) < 2:
                desc = f"Item {len(items) + 1}"

            # Column-guided mapping when 2+ numbers and header columns are known
            qty = 1.0
            unit_price = 0.0
            line_total = 0.0
            needs_review = False

            if len(valid_nums) == 1:
                qty = 1.0
                unit_price = valid_nums[0]
                line_total = valid_nums[0]
            elif len(valid_nums) == 2:
                if col_positions and "qty" in col_positions and "amount" in col_positions:
                    # Determine whether first token aligns with Qty or Price/Rate column
                    first_x = numeric_tokens[0]["nxc"]
                    dist_qty = abs(first_x - col_positions["qty"])
                    dist_rate = abs(first_x - col_positions.get("rate", col_positions["amount"]))
                    if dist_qty < dist_rate and valid_nums[0] <= 100 and valid_nums[1] > valid_nums[0]:
                        qty = valid_nums[0]
                        line_total = valid_nums[1]
                        unit_price = round(line_total / qty, 2) if qty > 0 else line_total
                        needs_review = True
                    else:
                        qty = 1.0
                        unit_price = valid_nums[0]
                        line_total = valid_nums[1]
                elif valid_nums[0] == valid_nums[1]:
                    qty = 1.0
                    unit_price = valid_nums[0]
                    line_total = valid_nums[1]
                elif valid_nums[0] <= 100 and valid_nums[1] > valid_nums[0]:
                    qty = valid_nums[0]
                    unit_price = round(valid_nums[1] / qty, 2)
                    line_total = valid_nums[1]
                else:
                    qty = 1.0
                    unit_price = valid_nums[0]
                    line_total = valid_nums[1]
            else:
                # 3 or more numbers: typically [Qty, Rate, LineTotal]
                line_total = valid_nums[-1]
                unit_price = valid_nums[-2]
                if abs(valid_nums[-2] - valid_nums[-1]) < 0.01 and valid_nums[-3] != 1:
                    # Price == Total and leading number was part of description (e.g. "Item 2 300 300")
                    qty = 1.0
                elif abs(valid_nums[-3] * valid_nums[-2] - valid_nums[-1]) <= 0.15:
                    qty = valid_nums[-3]
                elif valid_nums[-3] <= 1000:
                    qty = valid_nums[-3]
                else:
                    qty = 1.0

            # Confidence calculation from OCR token scores + arithmetic alignment
            row_scores = [nt["score"] for nt in numeric_tokens]
            if row_boxes:
                row_scores.extend(b["score"] for b in row_boxes if b["text"].strip() in text_tokens)
            row_conf = min(row_scores) if row_scores else 0.90

            if abs((qty * unit_price) - line_total) > 0.10:
                needs_review = True
                row_conf = min(row_conf, 0.72)

            items.append(
                {
                    "item_name": desc,
                    "quantity": qty,
                    "unit_price": unit_price,
                    "discount": 0.0,
                    "tax_rate": round(effective_tax_rate, 2),
                    "tax_amount": round(line_total * (effective_tax_rate / 100.0), 2),
                    "line_total": line_total,
                    "confidence": round(row_conf, 2),
                    "needs_review": needs_review,
                }
            )

        return items


ocr_pipeline = OCRExtractionPipeline()
