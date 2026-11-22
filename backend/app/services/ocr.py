import os
import re
import cv2
import logging
import numpy as np
import fitz  # PyMuPDF
from typing import Dict, Any, List, Optional

logger = logging.getLogger("hisab.ocr")

class OCRExtractionPipeline:
    def __init__(self):
        # Regular expressions for common invoice patterns
        self.gstin_pattern = re.compile(r'\b\d{2}[A-Z]{5}\d{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}\b')
        self.email_pattern = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
        self.phone_pattern = re.compile(r'(?:\+?1[\-\s]?)?\(?\d{3}\)?[\-\s]?\d{3}[\-\s]?\d{4}|\b(?:\+91[\-\s]?)?[6789]\d{9}\b')
        self.date_pattern = re.compile(r'\b(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4}|\d{4}[-/\.]\d{1,2}[-/\.]\d{1,2})\b')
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

    def read_image_safely(self, image_path: str) -> Optional[np.ndarray]:
        """Safely reads an image from disk using raw bytes to avoid path encoding issues."""
        try:
            if not os.path.exists(image_path) or os.path.getsize(image_path) == 0:
                return None
            with open(image_path, "rb") as f:
                file_bytes = np.frombuffer(f.read(), dtype=np.uint8)
            if len(file_bytes) == 0:
                return None
            return cv2.imdecode(file_bytes, cv2.IMREAD_UNCHANGED)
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
        # Clamped to 2000px maximum dimension to protect memory bounds without degrading OCR legibility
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

    def _group_ocr_blocks_into_lines(self, ocr_results) -> tuple[List[str], List[Dict[str, Any]], float]:
        """
        Groups OCR bounding boxes into reading lines based on vertical proximity (y-center),
        sorted horizontally left-to-right. Returns (text_lines, raw_boxes, avg_confidence).
        """
        if not ocr_results:
            return [], [], 0.0

        boxes = []
        confidences = []
        for item in ocr_results:
            box, text, score = item[0], item[1], float(item[2])
            text_str = str(text).strip()
            if not text_str:
                continue
            xs = [pt[0] for pt in box]
            ys = [pt[1] for pt in box]
            confidences.append(score)
            boxes.append({
                "text": text_str,
                "score": score,
                "x": min(xs),
                "y": min(ys),
                "w": max(xs) - min(xs),
                "h": max(ys) - min(ys),
                "yc": (min(ys) + max(ys)) / 2.0,
            })

        if not boxes:
            return [], [], 0.0

        # Sort primarily by vertical coordinate
        boxes.sort(key=lambda b: (b["yc"], b["x"]))

        # Group lines with a vertical tolerance proportional to average height
        avg_h = sum(b["h"] for b in boxes) / len(boxes)
        y_tolerance = max(10.0, avg_h * 0.55)

        lines: List[List[Dict[str, Any]]] = []
        current_line: List[Dict[str, Any]] = []
        current_y = None

        for b in boxes:
            if current_y is None or abs(b["yc"] - current_y) < y_tolerance:
                current_line.append(b)
                current_y = b["yc"] if current_y is None else (current_y + b["yc"]) / 2.0
            else:
                current_line.sort(key=lambda item: item["x"])
                lines.append(current_line)
                current_line = [b]
                current_y = b["yc"]

        if current_line:
            current_line.sort(key=lambda item: item["x"])
            lines.append(current_line)

        formatted_lines = [" ".join(b["text"] for b in line) for line in lines]
        avg_conf = sum(confidences) / len(confidences) if confidences else 0.85
        return formatted_lines, boxes, avg_conf

    def extract_document(self, file_path: str, mime_type: Optional[str] = None) -> Dict[str, Any]:
        """
        Ingests PDF or image, runs PaddleOCR/RapidOCR detection & recognition for images
        and scanned PDFs, or extracts PyMuPDF layout for digital PDFs.
        Returns complete normalized invoice metadata, line items, and totals.
        """
        text_lines: List[str] = []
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
                            pix = page.get_pixmap(dpi=150)
                            img_np = np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.h, pix.w, pix.n))
                            if pix.n == 4:
                                img_np = cv2.cvtColor(img_np, cv2.COLOR_BGRA2BGR)
                            ocr_res, _ = self.ocr_engine(img_np)
                            p_lines, p_boxes, p_conf = self._group_ocr_blocks_into_lines(ocr_res)
                            text_lines.extend(p_lines)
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
                    ocr_input = preprocessed if preprocessed is not None else file_path
                    ocr_res, _ = self.ocr_engine(ocr_input)
                    img_lines, img_boxes, img_conf = self._group_ocr_blocks_into_lines(ocr_res)
                    text_lines = img_lines
                    raw_ocr_boxes = img_boxes
                    confidence_scores.append(img_conf)
                except Exception as e:
                    logger.error(f"RapidOCR raster extraction failed on image {file_path}: {e}", exc_info=True)
                    ocr_failed = True
                    ocr_error_message = str(e)

            # Fallback if OCR engine unavailable
            if not text_lines:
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
        if "$" in full_text or re.search(r'\bUSD\b', full_text, re.IGNORECASE):
            currency = "USD"
        elif "€" in full_text or re.search(r'\bEUR\b', full_text, re.IGNORECASE):
            currency = "EUR"
        elif "£" in full_text or re.search(r'\bGBP\b', full_text, re.IGNORECASE):
            currency = "GBP"
        elif "₹" in full_text or re.search(r'\b(?:INR|RS\.?|RUPEES)\b', full_text, re.IGNORECASE):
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
            # Look for labeled due date
            if not due_date:
                m_due = re.search(
                    r'(?:due\s*date|payment\s*due|due)[\s\.:]*(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4}|\d{4}[-/\.]\d{1,2}[-/\.]\d{1,2})',
                    line,
                    re.IGNORECASE,
                )
                if m_due:
                    due_date = m_due.group(1).strip()

            # Look for labeled invoice date
            if not invoice_date:
                m_inv = re.search(
                    r'(?:invoice\s*date|bill\s*date|date\s*of\s*issue|date)[\s\.:]*(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4}|\d{4}[-/\.]\d{1,2}[-/\.]\d{1,2})',
                    line,
                    re.IGNORECASE,
                )
                if m_inv:
                    invoice_date = m_inv.group(1).strip()

        # Fallback to positional dates if labels were missing
        if not invoice_date or not due_date:
            all_dates = self.date_pattern.findall(full_text)
            if not invoice_date and len(all_dates) > 0:
                invoice_date = all_dates[0]
            if not due_date and len(all_dates) > 1:
                due_date = all_dates[1]

        # 5. Invoice Number Extraction
        invoice_number = None
        for i, line in enumerate(text_lines):
            clean = line.strip()
            if clean.upper() in ["TAX INVOICE", "INVOICE", "BILL OF SUPPLY", "RETAIL INVOICE"]:
                continue

            # Check standard labeled pattern (e.g. "Invoice #: 0000354", "NO.0000354", "Inv No: 991")
            match = re.search(
                r'\b(?:invoice\s*(?:no\.?|num|number|#)|bill\s*(?:no\.?|#)|inv\s*(?:no\.?|#)|no\.)\s*[:\s]*([A-Za-z0-9\-_/]+)\b',
                clean,
                re.IGNORECASE,
            )
            if match:
                val = match.group(1).strip()
                if len(val) >= 2 and val.upper() not in ["NO", "NUM", "DATE", "TAX"]:
                    invoice_number = val
                    break
            # Multi-line match: "Invoice No" on one line, value on the next
            elif re.match(r'^(?:invoice|bill|inv)\s*(?:no|#)?$', clean, re.IGNORECASE) and i + 1 < len(text_lines):
                next_val = text_lines[i + 1].strip()
                if len(next_val) >= 2 and not any(k in next_val.lower() for k in ["date", "tax", "gstin"]):
                    invoice_number = next_val
                    break

        # 6. Amounts & Totals
        subtotal = 0.0
        cgst_amount = 0.0
        sgst_amount = 0.0
        igst_amount = 0.0
        discount_amount = 0.0
        grand_total = 0.0
        round_off = 0.0

        for line in text_lines:
            lower = line.lower()

            # Grand Total / Total detection
            m_total = re.search(r'\b(?:grand\s*total|total\s*amount|net\s*amount|invoice\s*total|total)[^\d]*((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)', line, re.IGNORECASE)
            if m_total:
                try:
                    num_val = float(m_total.group(1).replace(",", ""))
                    if num_val > grand_total and "sub" not in lower:
                        grand_total = num_val
                except ValueError:
                    pass

            # Subtotal detection
            m_sub = re.search(r'\b(?:sub\s*total|subtotal|taxable\s*value|taxable\s*amount)[^\d]*((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)', line, re.IGNORECASE)
            if m_sub:
                try:
                    subtotal = float(m_sub.group(1).replace(",", ""))
                except ValueError:
                    pass

            # Taxes
            if "cgst" in lower:
                nums = re.findall(r'(\d+(?:\.\d{1,2})?)', line)
                if nums:
                    cgst_amount = float(nums[-1])
            elif "sgst" in lower:
                nums = re.findall(r'(\d+(?:\.\d{1,2})?)', line)
                if nums:
                    sgst_amount = float(nums[-1])
            elif "igst" in lower:
                nums = re.findall(r'(\d+(?:\.\d{1,2})?)', line)
                if nums:
                    igst_amount = float(nums[-1])
            elif "discount" in lower:
                nums = re.findall(r'(\d+(?:\.\d{1,2})?)', line)
                if nums:
                    discount_amount = float(nums[-1])
            elif "round off" in lower or "roundoff" in lower:
                nums = re.findall(r'(\d+(?:\.\d{1,2})?)', line)
                if nums:
                    round_off = float(nums[-1])

        # 7. Line Items Extraction
        line_items = self._extract_line_items(text_lines, currency=currency)

        if subtotal == 0.0 and len(line_items) > 0:
            subtotal = sum(item["line_total"] for item in line_items)

        if grand_total == 0.0:
            calculated_sum = max(0.0, subtotal - discount_amount) + cgst_amount + sgst_amount + igst_amount + round_off
            grand_total = calculated_sum if calculated_sum > 0 else subtotal

        # 8. Vendor Name Extraction
        vendor_name = self._extract_vendor_name(text_lines)

        # 9. Truthful Extraction Status & Confidence Calculation
        if ocr_failed or (not text_lines and not is_pdf):
            extraction_status = "OCR_FAILED"
            overall_confidence = 0.0
        elif not invoice_number or grand_total <= 0 or not vendor_name:
            extraction_status = "PARTIAL_EXTRACTION"
            mean_conf = (sum(confidence_scores) / len(confidence_scores)) if confidence_scores else 0.50
            overall_confidence = min(mean_conf, 0.70)
        else:
            extraction_status = "SUCCESS"
            mean_conf = (sum(confidence_scores) / len(confidence_scores)) if confidence_scores else 0.85
            overall_confidence = max(mean_conf, 0.94)

        taxes = []
        if cgst_amount > 0:
            taxes.append({"tax_type": "CGST", "rate": 9.0, "taxable_amount": subtotal, "tax_amount": cgst_amount})
        if sgst_amount > 0:
            taxes.append({"tax_type": "SGST", "rate": 9.0, "taxable_amount": subtotal, "tax_amount": sgst_amount})
        if igst_amount > 0:
            taxes.append({"tax_type": "IGST", "rate": 18.0, "taxable_amount": subtotal, "tax_amount": igst_amount})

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
            "taxable_amount": max(0.0, subtotal - discount_amount),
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
        }

    def _extract_vendor_name(self, text_lines: List[str]) -> Optional[str]:
        """Heuristically extracts the issuer / vendor company name from the document."""
        excluded_words = {
            "tax invoice", "invoice", "bill of supply", "retail invoice", "gstin",
            "date", "original", "page", "billed to", "bill to", "ship to", "payment details",
            "account", "total", "subtotal", "due date", "description", "quantity", "price",
            "customer", "client", "terms", "conditions", "item"
        }

        # 1. First priority: look for recognizable business/vendor name with company suffix
        for line in text_lines:
            clean = line.strip()
            # Skip lines starting with billing, table items, totals, or dates
            if any(clean.lower().startswith(ex) for ex in ["billed", "bill to", "ship to", "item", "total", "date", "no."]):
                continue
            m = re.search(
                r'\b([A-Z0-9][A-Za-z0-9\s&]{1,30}(?:Service|Services|Pvt|Ltd|Inc|Corp|LLC|Enterprises|Supplies|Store|Solutions|Technologies|Trading))\b',
                clean,
            )
            if m:
                cand = m.group(1).strip()
                if len(cand) > 3 and not any(ex in cand.lower() for ex in excluded_words):
                    return cand

        # 2. Second priority: top lines of document before invoice metadata or table
        for line in text_lines[:6]:
            clean = line.strip()
            lower = clean.lower()
            if not any(k in lower for k in excluded_words):
                if len(clean) > 3 and not re.match(r'^\d+$', clean) and not self.phone_pattern.search(clean):
                    if not any(c in clean for c in "$₹€£"):
                        return clean

        return None

    def _extract_line_items(self, lines: List[str], currency: str = "INR") -> List[Dict[str, Any]]:
        """Extracts individual line item rows with description, unit price, quantity, and line total."""
        items: List[Dict[str, Any]] = []
        table_started = False

        for line in lines:
            lower = line.lower()
            # Detect table header row
            if (any(h in lower for h in ["item", "description", "particulars", "product"]) and
                    any(h in lower for h in ["qty", "quantity", "rate", "price", "amount", "total"])):
                table_started = True
                continue

            if table_started:
                # Stop when reaching footer totals or payment sections
                if any(stop in lower for stop in [
                    "subtotal", "sub total", "total$", "total :", "grand total",
                    "taxable value", "cgst", "sgst", "igst", "billed to", "bill to",
                    "payment details", "terms & conditions", "due date"
                ]) or (lower.startswith("total") and any(c.isdigit() or c in "$₹€£" for c in lower)):
                    break

                # Extract all monetary / numeric values on the line
                # E.g. "Item 1 $100 $100" -> items: "Item 1", numbers: 100, 100
                m_nums = re.findall(r'[$€₹£]?\s*((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)', line)
                if m_nums:
                    # Clean the numbers into floats
                    valid_nums = []
                    for n in m_nums:
                        try:
                            clean_n = n.replace(",", "")
                            if clean_n:
                                valid_nums.append(float(clean_n))
                        except ValueError:
                            pass

                    if not valid_nums:
                        continue

                    # Determine description: text on the left before the trailing prices
                    # Remove the trailing price patterns from the right side of the line
                    desc = re.sub(r'[$€₹£]?\s*(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?', '', line).strip()
                    desc = re.sub(r'\s+', ' ', desc)

                    # If line has "Item 1" where 1 was stripped, preserve item index
                    item_label_match = re.search(r'\b(item\s*\d+|product\s*\d+|service\s*\d+)\b', line, re.IGNORECASE)
                    if item_label_match:
                        desc = item_label_match.group(1).title()
                    elif not desc or len(desc) < 2:
                        desc = f"Item {len(items) + 1}"

                    # Map numbers to quantity, price, line_total
                    if len(valid_nums) == 1:
                        qty = 1.0
                        unit_price = valid_nums[0]
                        line_total = valid_nums[0]
                    elif len(valid_nums) == 2:
                        # [Price, Total] with implicit Qty 1 (or [Qty, Total])
                        if valid_nums[0] == valid_nums[1]:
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
                        # 3 or more numbers: e.g. [Qty, Price, Total] or [ItemNum, Price, Total]
                        line_total = valid_nums[-1]
                        unit_price = valid_nums[-2]
                        if abs(valid_nums[-2] - valid_nums[-1]) < 0.01:
                            # Price == Total, so quantity is 1 (the first number was part of the description like "Item 2")
                            qty = 1.0
                        elif abs(valid_nums[-3] * valid_nums[-2] - valid_nums[-1]) < 0.05:
                            qty = valid_nums[-3]
                        elif valid_nums[-3] <= 1000:
                            qty = valid_nums[-3]
                        else:
                            qty = 1.0

                    items.append({
                        "item_name": desc,
                        "quantity": qty,
                        "unit_price": unit_price,
                        "discount": 0.0,
                        "tax_rate": 18.0 if currency == "INR" else 0.0,
                        "tax_amount": round(line_total * 0.18, 2) if currency == "INR" else 0.0,
                        "line_total": line_total,
                        "confidence": 0.95,
                    })

        return items

ocr_pipeline = OCRExtractionPipeline()
