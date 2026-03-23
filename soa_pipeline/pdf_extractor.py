"""PDF-to-markdown extraction.

Re-exports the existing ``PDFExtractor`` class with a convenience wrapper
for the common *extract → save markdown* workflow used by the pipeline.
"""

import re
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pdfplumber


class PDFExtractor:
    """Extract tables and text from PDF documents.

    Preserves special characters and superscript formatting, and detects
    multi-column layouts commonly found in clinical-trial SoA documents.
    """

    # Default header / footer patterns to filter out.
    DEFAULT_HEADER_FOOTER_PATTERNS: List[str] = [
        r"^Page \d+",
        r"Page \d+ of \d+",
        r"^\d+ of \d+$",
        r"^\(\w\)$",
        r"^\d{1,3}$",
        r"^\w+-\w+-\w+$",
        r"GMT[+-]?\d*",
        r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}",
        r"\d{1,2}:\d{2}(:\d{2})?\s*(AM|PM|am|pm)?",
    ]

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(
        self,
        header_footer_patterns: Optional[List[str]] = None,
        format_superscripts: bool = True,
        detect_multicolumn: bool = True,
        verbose: bool = True,
    ) -> None:
        if header_footer_patterns is None:
            self.header_footer_patterns = self.DEFAULT_HEADER_FOOTER_PATTERNS.copy()
        else:
            self.header_footer_patterns = header_footer_patterns

        self.format_superscripts_enabled = format_superscripts
        self.detect_multicolumn = detect_multicolumn
        self.verbose = verbose

        self._structured_data: Optional[Dict[str, Any]] = None
        self._markdown_content: Optional[str] = None

    # ------------------------------------------------------------------
    # Pattern helpers
    # ------------------------------------------------------------------

    def add_header_footer_pattern(self, pattern: str) -> None:
        """Add a new pattern to filter as header/footer content."""
        if pattern not in self.header_footer_patterns:
            self.header_footer_patterns.append(pattern)

    def remove_header_footer_pattern(self, pattern: str) -> None:
        """Remove a pattern from header/footer filtering."""
        if pattern in self.header_footer_patterns:
            self.header_footer_patterns.remove(pattern)

    # ------------------------------------------------------------------
    # Header / footer filtering
    # ------------------------------------------------------------------

    @staticmethod
    def _is_header_footer_line(line: str) -> bool:
        """Return ``True`` if *line* should be treated as header/footer."""
        if not line or not line.strip():
            return True
        return False

    def _remove_headers_footers(self, text: str) -> str:
        if not text:
            return text
        lines = text.split("\n")
        return "\n".join(
            line for line in lines if not self._is_header_footer_line(line)
        )

    # ------------------------------------------------------------------
    # Special character preservation
    # ------------------------------------------------------------------

    @staticmethod
    def _preserve_special_chars(text: Any) -> str:
        if text is None:
            return ""
        if not isinstance(text, str):
            text = str(text)
        if not text.strip():
            return text

        result = text

        plus_minus_variants = [
            "\uf0b1",
            "ï‚±",
            "\x82\xb1",
            "\u00b1",
        ]
        for variant in plus_minus_variants:
            if variant in result and variant != "±":
                result = result.replace(variant, "±")

        replacements = {
            "beta": "β",
            "alpha": "α",
            "gamma": "γ",
            "delta": "δ",
        }
        for old, new in replacements.items():
            result = re.sub(
                r"\b" + old + r"\b", new, result, flags=re.IGNORECASE
            )

        if "±" not in result:
            result = result.replace("+/-", "±").replace("+-", "±")

        return result

    # ------------------------------------------------------------------
    # Superscript formatting
    # ------------------------------------------------------------------

    @staticmethod
    def _format_superscripts(text: str) -> str:
        if not text:
            return text

        result = text

        # After acronyms
        result = re.sub(
            r"([A-Z][A-Z0-9\-]+)([a-j])(\b|:|,|\s|$)",
            r"\1<sup>\2</sup>\3",
            result,
        )
        # After abbreviations ending with period
        result = re.sub(
            r"(\b[A-Za-z]+\.)([a-j])(\b|:|,|\s|$)",
            r"\1<sup>\2</sup>\3",
            result,
        )
        # Two-letter abbreviation + footnote marker + period
        result = re.sub(
            r"\b(No)([a-j])(\.:)", r"\1<sup>\2</sup>\3", result
        )
        # After closing parenthesis
        result = re.sub(
            r"(\))([a-j](?:,[a-j])*)(\b|:|,(?![a-j])|\s|$)",
            r"\1<sup>\2</sup>\3",
            result,
        )
        # After numbers
        result = re.sub(
            r"(\b[A-Za-z]*[0-9]+)([a-j](?:,[a-j])*)(\b|:|,(?![a-j])|\s|$)",
            r"\1<sup>\2</sup>\3",
            result,
        )
        # Clinical terms with suffix
        result = re.sub(
            r"(sion|tion)([a-j])(\b|:|,|\s|$)",
            r"\1<sup>\2</sup>\3",
            result,
        )
        # Comma-separated footnotes partial fix
        result = re.sub(
            r"<sup>([a-j])</sup>,([a-j])(\b|:|,(?![a-j])|\s|$)",
            r"<sup>\1,\2</sup>\3",
            result,
        )

        return result

    # ------------------------------------------------------------------
    # Cell / text cleaning
    # ------------------------------------------------------------------

    def _clean_cell_value(self, cell: Any) -> str:
        if cell is None:
            return ""
        cell_str = cell if isinstance(cell, str) else str(cell)
        cell_str = self._preserve_special_chars(cell_str)
        cell_str = cell_str.strip().replace("\n", " ").replace("\r", " ")
        cell_str = re.sub(r"\s+", " ", cell_str)
        if self.format_superscripts_enabled:
            cell_str = self._format_superscripts(cell_str)
        return cell_str.strip()

    @staticmethod
    def _format_footnotes(text: str) -> str:
        if not text:
            return text
        lines: List[str] = []
        current_pos = 0
        for match in re.finditer(r"\n([a-z])\s+", text):
            if match.start() > 0:
                lines.append(text[current_pos : match.start()])
                lines.append("\n\n")
                current_pos = match.start() + 1
        lines.append(text[current_pos:])
        return "".join(lines)

    def _clean_text(self, text: str) -> Optional[str]:
        if not text:
            return None
        text = self._preserve_special_chars(text)
        text = self._remove_headers_footers(text)
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        cleaned = "\n".join(lines)
        cleaned = self._format_footnotes(cleaned)
        return cleaned.strip() if cleaned.strip() else None

    # ------------------------------------------------------------------
    # Multi-column detection
    # ------------------------------------------------------------------

    def _detect_column_boundaries(
        self, lines: List[str]
    ) -> Optional[List[int]]:
        if not lines or len(lines) < 3:
            return None

        content_lines = [
            line
            for line in lines
            if len(line.strip()) > 15
            and not self._is_header_footer_line(line)
        ]
        if len(content_lines) < 5:
            return None

        max_len = max(len(line) for line in content_lines)
        position_text_count: Dict[int, int] = {}
        for line in content_lines:
            for i, char in enumerate(line):
                if char != " ":
                    position_text_count[i] = (
                        position_text_count.get(i, 0) + 1
                    )

        threshold = len(content_lines) * 0.3
        in_text_region = False
        text_regions: List[tuple] = []
        region_start = 0

        for pos in range(max_len):
            has_text = position_text_count.get(pos, 0) >= threshold
            if has_text and not in_text_region:
                region_start = pos
                in_text_region = True
            elif not has_text and in_text_region:
                text_regions.append((region_start, pos))
                in_text_region = False
        if in_text_region:
            text_regions.append((region_start, max_len))

        merged: List[tuple] = []
        for region in text_regions:
            if merged and region[0] - merged[-1][1] <= 3:
                merged[-1] = (merged[-1][0], region[1])
            else:
                merged.append(region)

        if len(merged) < 2:
            return None
        return [r[0] for r in merged]

    def _convert_multicolumn_to_table(self, text: str) -> str:
        if not text:
            return text

        lines = text.split("\n")
        content_lines: List[str] = []
        title_lines: List[str] = []

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            if self._is_header_footer_line(line):
                continue
            if stripped.startswith("Attachment") or "Protocol" in stripped:
                title_lines.append(stripped)
                continue
            content_lines.append(line)

        if len(content_lines) < 5:
            return self._clean_text(text)  # type: ignore[return-value]

        boundaries = self._detect_column_boundaries(content_lines)
        if not boundaries or len(boundaries) < 2:
            return self._clean_text(text)  # type: ignore[return-value]

        category_keywords = [
            "hematolog",
            "chemistry",
            "urinalysis",
            "coagulation",
            "csf",
            "other test",
            "serum",
        ]
        all_rows: List[tuple] = []

        for line in content_lines:
            row: List[str] = []
            for i in range(len(boundaries)):
                start = boundaries[i]
                end = (
                    boundaries[i + 1]
                    if i + 1 < len(boundaries)
                    else len(line)
                )
                if start < len(line):
                    cell = line[start:end].strip()
                    cell = self._preserve_special_chars(cell)
                    if self.format_superscripts_enabled:
                        cell = self._format_superscripts(cell)
                    row.append(cell)
                else:
                    row.append("")

            is_category = any(
                kw in line.lower() for kw in category_keywords
            )
            if any(c.strip() for c in row):
                all_rows.append(
                    ("header" if is_category else "data", row)
                )

        if not all_rows:
            return text

        num_cols = max(len(r[1]) for r in all_rows)
        normalised: List[tuple] = []
        for row_type, row in all_rows:
            while len(row) < num_cols:
                row.append("")
            normalised.append((row_type, row))

        md_lines: List[str] = []
        if title_lines:
            md_lines.append("\n".join(title_lines))
            md_lines.append("\n\n")

        header_row = None
        for row_type, row in normalised:
            if row_type == "header":
                header_row = row
                break
        if not header_row:
            header_row = [f"Column {i + 1}" for i in range(num_cols)]

        md_lines.append("| " + " | ".join(header_row) + " |")
        md_lines.append("| " + " | ".join(["---"] * num_cols) + " |")

        seen_headers: set = set()
        for row_type, row in normalised:
            row_key = "|".join(row)
            if row_type == "header":
                if row != header_row and row_key not in seen_headers:
                    seen_headers.add(row_key)
                    fmt = [
                        "**" + c + "**" if c.strip() else ""
                        for c in row
                    ]
                    md_lines.append("| " + " | ".join(fmt) + " |")
            else:
                md_lines.append("| " + " | ".join(row) + " |")

        return "\n".join(md_lines)

    def _process_text_content(self, text: str) -> Optional[str]:
        if not text:
            return None
        text = self._preserve_special_chars(text)
        if self.detect_multicolumn:
            non_empty = [l for l in text.split("\n") if l.strip()]
            if len(non_empty) >= 5:
                mc = sum(
                    1
                    for line in non_empty
                    if re.search(r"\s{3,}", line) and len(line) > 30
                )
                if mc / len(non_empty) > 0.4:
                    return self._convert_multicolumn_to_table(text)
        return self._clean_text(text)

    # ------------------------------------------------------------------
    # Table region helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_table_regions(page) -> List[tuple]:
        tables = page.find_tables()
        return [t.bbox for t in tables] if tables else []

    def _get_text_before_tables(
        self, page, table_bboxes: List[tuple]
    ) -> Optional[str]:
        if not table_bboxes:
            return self._clean_text(page.extract_text(layout=True))
        sorted_bb = sorted(table_bboxes, key=lambda x: x[1])
        first_top = sorted_bb[0][1]
        if first_top > 0:
            cropped = page.crop((0, 0, page.width, first_top))
            text = cropped.extract_text(layout=True)
            if text:
                return self._clean_text(text)
        return None

    def _get_text_after_tables(
        self, page, table_bboxes: List[tuple]
    ) -> Optional[str]:
        if not table_bboxes:
            return None
        sorted_bb = sorted(table_bboxes, key=lambda x: x[1])
        last_bottom = sorted_bb[-1][3]
        if last_bottom < page.height:
            cropped = page.crop(
                (0, last_bottom, page.width, page.height)
            )
            text = cropped.extract_text(layout=True)
            if text:
                cleaned = self._clean_text(text)
                if cleaned:
                    return cleaned
        return None

    # ------------------------------------------------------------------
    # Main extraction
    # ------------------------------------------------------------------

    def extract(self, pdf_path: Union[str, Path]) -> Dict[str, Any]:
        """Extract tables and text from a PDF file.

        Returns a structured dictionary with per-page results.
        """
        pdf_path = Path(pdf_path)
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        structured_data: Dict[str, Any] = {
            "document": str(pdf_path),
            "pages": [],
        }
        md_lines = [
            f"# PDF Extraction Results\n\n**Source:** {pdf_path}\n\n"
        ]

        if self.verbose:
            print(f"Processing PDF: {pdf_path}")
            print("=" * 80)

        with pdfplumber.open(pdf_path) as pdf:
            table_counter = 1
            for page_num, page in enumerate(pdf.pages, 1):
                if self.verbose:
                    print(f"\nProcessing PAGE {page_num}...")

                page_data: Dict[str, Any] = {
                    "page_number": page_num,
                    "tables": [],
                    "full_text": None,
                }
                md_lines.append(f"\n\n---\n\n## Page {page_num}\n\n")

                tables = page.extract_tables()
                table_bboxes = self._extract_table_regions(page)
                full_page_text = page.extract_text(layout=True)

                # Text before tables (headings / context)
                if tables:
                    heading = self._get_text_before_tables(
                        page, table_bboxes
                    )
                    if heading:
                        md_lines.append(f"{heading}\n\n")
                        page_data["context"] = heading

                # Tables
                if tables:
                    if self.verbose:
                        print(f"  Found {len(tables)} table(s)")
                    for table_idx, table in enumerate(tables, 1):
                        if not table:
                            continue
                        table_key = f"table_{table_counter}"
                        if self.verbose:
                            print(f"  Extracting {table_key}...")

                        header = table[0]
                        header_clean = [
                            self._clean_cell_value(c) for c in header
                        ]
                        data_rows = []
                        for row in table[1:]:
                            cleaned = [
                                self._clean_cell_value(c) for c in row
                            ]
                            data_rows.append(
                                {
                                    header_clean[i]: (
                                        cleaned[i]
                                        if i < len(cleaned)
                                        else ""
                                    )
                                    for i in range(len(header_clean))
                                }
                            )

                        page_data["tables"].append(
                            {
                                "table_id": table_key,
                                "page": page_num,
                                "position_in_page": table_idx,
                                "headers": header_clean,
                                "data": data_rows,
                                "row_count": len(data_rows),
                            }
                        )

                        # Markdown table
                        md_lines.append(
                            "| " + " | ".join(header_clean) + " |\n"
                        )
                        md_lines.append(
                            "| "
                            + " | ".join(["---"] * len(header_clean))
                            + " |\n"
                        )
                        for row in table[1:]:
                            cleaned = [
                                self._clean_cell_value(c) for c in row
                            ]
                            md_lines.append(
                                "| " + " | ".join(cleaned) + " |\n"
                            )
                        md_lines.append("\n\n")
                        table_counter += 1

                    # Text after tables (footnotes)
                    text_after = self._get_text_after_tables(
                        page, table_bboxes
                    )
                    if text_after:
                        md_lines.append(f"{text_after}\n\n")
                        if "context" in page_data:
                            page_data["context"] += "\n\n" + text_after
                        else:
                            page_data["context"] = text_after

                # Pages without tables
                if not tables and full_page_text:
                    processed = self._process_text_content(full_page_text)
                    page_data["full_text"] = processed
                    if processed:
                        md_lines.append(f"{processed}\n\n")
                elif tables:
                    page_data["full_text"] = self._clean_text(
                        full_page_text
                    )

                structured_data["pages"].append(page_data)

        self._structured_data = structured_data
        self._markdown_content = "".join(md_lines)

        if self.verbose:
            print("\n" + "=" * 80)
            print("EXTRACTION COMPLETE!")
            print("=" * 80)

        return structured_data

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------

    def get_json(self) -> Optional[Dict[str, Any]]:
        """Return the structured extraction data."""
        return self._structured_data

    def get_markdown(self) -> Optional[str]:
        """Return the markdown content string."""
        return self._markdown_content

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save_json(self, output_path: Union[str, Path]) -> None:
        if self._structured_data is None:
            raise ValueError("No data to save. Run extract() first.")
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as fh:
            json.dump(self._structured_data, fh, indent=2, ensure_ascii=False)
        if self.verbose:
            print(f"Saved JSON to: {output_path}")

    def save_markdown(self, output_path: Union[str, Path]) -> None:
        if self._markdown_content is None:
            raise ValueError("No data to save. Run extract() first.")
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as fh:
            fh.write(self._markdown_content)
        if self.verbose:
            print(f"Saved Markdown to: {output_path}")

    def extract_and_save(
        self,
        pdf_path: Union[str, Path],
        json_output: Optional[Union[str, Path]] = None,
        md_output: Optional[Union[str, Path]] = None,
    ) -> Dict[str, Any]:
        """Extract from PDF and optionally save both JSON and MD outputs."""
        result = self.extract(pdf_path)
        if json_output:
            self.save_json(json_output)
        if md_output:
            self.save_markdown(md_output)
        return result

    # ------------------------------------------------------------------
    # Convenience queries
    # ------------------------------------------------------------------

    def get_tables(
        self, page_number: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Return extracted tables, optionally filtered by page."""
        if self._structured_data is None:
            return []
        tables: List[Dict[str, Any]] = []
        for page in self._structured_data.get("pages", []):
            if page_number is None or page["page_number"] == page_number:
                tables.extend(page.get("tables", []))
        return tables

    def get_page_text(self, page_number: int) -> Optional[str]:
        """Return the full text for a specific page."""
        if self._structured_data is None:
            return None
        for page in self._structured_data.get("pages", []):
            if page["page_number"] == page_number:
                return page.get("full_text")
        return None
