import os
import re
import json
import hashlib
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional, Tuple

# Optional dependencies handled gracefully
try:
    import fitz  # PyMuPDF
except Exception as e:
    fitz = None

try:
    from rapidfuzz import fuzz
except Exception:
    fuzz = None

# Camelot is optional; may require Ghostscript or Java. Use if available.
try:
    import camelot
except Exception:
    camelot = None

try:
    import pytesseract
    from PIL import Image
except Exception:
    pytesseract = None
    Image = None


TABLE_ANCHOR_PATTERN = re.compile(r"<\|(?P<id>TABLE_[0-9]{4}_[0-9]{4}\.xlsx)\|>")


@dataclass
class PageEntry:
    type: str  # "page"
    doc_id: str
    page_no: int  # 1-indexed
    section_path: List[str]
    text: str
    sha1: str


@dataclass
class FigureEntry:
    type: str  # "figure"
    doc_id: str
    page_no: int
    figure_id: str
    bbox: Tuple[float, float, float, float]
    image_path: str
    caption: Optional[str]


@dataclass
class TableEntry:
    type: str  # "table"
    doc_id: str
    page_no: int
    table_id: str
    csv_path: Optional[str]
    bbox: Optional[Tuple[float, float, float, float]]
    anchor_id: Optional[str]


@dataclass
class TableAnchorEntry:
    type: str  # "table_anchor"
    doc_id: str
    page_no: Optional[int]
    anchor_id: str
    context_snippet: str
    match_score: Optional[float]


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def sha1_text(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8", errors="ignore")).hexdigest()


def get_pdf_page_count(pdf_path: str) -> int:
    """获取PDF文件的页数"""
    if fitz is None:
        raise RuntimeError("PyMuPDF (fitz) is required. Please install 'pymupdf'.")
    
    try:
        doc = fitz.open(pdf_path)
        page_count = doc.page_count
        doc.close()
        return page_count
    except Exception as e:
        raise RuntimeError(f"无法获取PDF页数: {e}")


def analyze_manifest_file(manifest_path: str) -> Dict[str, Any]:
    """分析manifest文件，获取统计信息"""
    try:
        max_page_no = 0
        page_numbers = set()
        chunk_count = 0
        entry_types = {}
        
        with open(manifest_path, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    try:
                        entry = json.loads(line)
                        
                        # 统计条目类型
                        entry_type = entry.get('type', 'unknown')
                        entry_types[entry_type] = entry_types.get(entry_type, 0) + 1
                        
                        # 统计chunk数量
                        if entry_type == 'chunk':
                            chunk_count += 1
                        
                        # 统计页号信息
                        if 'page_no' in entry and entry['page_no'] is not None:
                            page_no = entry['page_no']
                            if isinstance(page_no, int) and page_no > 0:
                                max_page_no = max(max_page_no, page_no)
                                page_numbers.add(page_no)
                                
                    except json.JSONDecodeError:
                        continue
        
        return {
            'success': True,
            'max_page_no': max_page_no,
            'page_count': len(page_numbers),
            'page_numbers': page_numbers,
            'chunk_count': chunk_count,
            'entry_types': entry_types,
            'missing_pages': []  # 将在外部计算
        }
        
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


def validate_reconstruction_completeness(manifest_path: str, pdf_path: str) -> Dict[str, Any]:
    """验证重构数据的完整性"""
    try:
        # 获取原始PDF页数
        original_page_count = get_pdf_page_count(pdf_path)
        
        # 分析manifest文件
        manifest_analysis = analyze_manifest_file(manifest_path)
        
        if not manifest_analysis['success']:
            return {
                'is_complete': False,
                'error': f"分析manifest失败: {manifest_analysis.get('error', 'unknown')}"
            }
        
        max_reconstructed_page = manifest_analysis['max_page_no']
        page_numbers = manifest_analysis['page_numbers']
        
        # 验证结果：只需要PDF页数和manifest中最大页号一致
        is_complete = (max_reconstructed_page == original_page_count)
        
        # 计算缺失页面
        missing_pages = [i for i in range(1, original_page_count + 1) if i not in page_numbers]
        
        return {
            'is_complete': is_complete,
            'original_page_count': original_page_count,
            'max_reconstructed_page': max_reconstructed_page,
            'reconstructed_page_count': len(page_numbers),
            'chunk_count': manifest_analysis['chunk_count'],
            'entry_types': manifest_analysis['entry_types'],
            'missing_pages': missing_pages
        }
        
    except Exception as e:
        return {
            'is_complete': False,
            'error': str(e)
        }


def read_csv_index(csv_path: str) -> List[Dict[str, str]]:
    import csv
    rows = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def load_pdf_listing(base_dir: str) -> List[Dict[str, str]]:
    pdf_csv = os.path.join(base_dir, "pdf_file.csv")
    return read_csv_index(pdf_csv)


def get_doc_paths(base_dir: str, row: Dict[str, str]) -> Tuple[str, str, str, str]:
    pdf_rel = row.get("PDF:FILE") or row.get("pdf_path") or ""
    pdf_path = os.path.join(base_dir, pdf_rel)
    name = row.get("name") or os.path.basename(pdf_path)
    doc_id = os.path.splitext(name)[0]
    txt_path = os.path.join(base_dir, "pdf_txt_file", f"{doc_id}.txt")
    out_dir = os.path.join(base_dir, "reconstructed", doc_id)
    return doc_id, pdf_path, txt_path, out_dir


def build_toc_section_map(doc: "fitz.Document") -> Dict[int, List[str]]:
    section_map: Dict[int, List[str]] = {}
    try:
        toc = doc.get_toc()  # [[level, title, page], ...]
    except Exception:
        toc = []
    # Build a simple page->section_path map by forward-filling latest titles per level
    current: Dict[int, str] = {}
    page_count = doc.page_count
    page_to_sections: Dict[int, List[str]] = {i + 1: [] for i in range(page_count)}
    for level, title, page in toc:
        current[level] = title
        # Invalidate deeper levels if any
        for k in list(current.keys()):
            if k > level:
                del current[k]
        # Assign for this and subsequent pages until next update; we'll fill afterward
        if page in page_to_sections:
            page_to_sections[page] = [current[k] for k in sorted(current.keys())]
    # Forward fill
    last: List[str] = []
    for p in range(1, page_count + 1):
        if page_to_sections[p]:
            last = page_to_sections[p]
        else:
            page_to_sections[p] = last
    return page_to_sections


def clean_page_text(text: str) -> str:
    """Clean page text by removing redundant headers and footers"""
    if not text:
        return text
    
    lines = text.split('\n')
    cleaned_lines = []
    
    # Common header patterns to remove
    header_patterns = [
        r'^武汉力源信息技术股份有限公司\s+招股意向书\s*$',
        r'^武汉力源信息技术股份有限公司\s*$',
        r'^招股意向书\s*$',
    ]
    
    # Common footer patterns to remove  
    footer_patterns = [
        r'^\d+\s*$',  # Page numbers like "240"
        r'^第\d+页\s*$',
    ]
    
    # Skip first few lines that are likely headers
    start_idx = 0
    for i, line in enumerate(lines[:3]):
        if any(re.match(pattern, line.strip()) for pattern in header_patterns):
            start_idx = i + 1
        else:
            break
    
    # Skip last few lines that are likely footers
    end_idx = len(lines)
    for i in range(len(lines) - 1, max(start_idx, len(lines) - 3), -1):
        if any(re.match(pattern, lines[i].strip()) for pattern in footer_patterns):
            end_idx = i
        else:
            break
    
    # Extract content lines
    content_lines = lines[start_idx:end_idx]
    
    # Additional cleaning: remove excessive whitespace
    for line in content_lines:
        line = line.strip()
        if line:  # Only add non-empty lines
            cleaned_lines.append(line)
    
    return '\n'.join(cleaned_lines)


def extract_page_text(page: "fitz.Page") -> str:
    """Extract text from page, with OCR fallback if needed"""
    # Try normal text extraction first
    text = page.get_text()
    if text.strip():
        text = text.strip()
        # Clean the extracted text
        text = clean_page_text(text)
        return text
    
    # Fallback to OCR for scanned/image-only pages
    if pytesseract is None or Image is None:
        return ""
    
    try:
        mat = fitz.Matrix(200 / 72.0, 200 / 72.0)  # 200 DPI
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img_data = pix.tobytes("png")
        from io import BytesIO
        img = Image.open(BytesIO(img_data))
        text = pytesseract.image_to_string(img, lang="chi_sim+eng")
        text = text.strip()
        # Clean the OCR text
        text = clean_page_text(text)
        return text
    except Exception:
        return ""


def extract_images(page: "fitz.Page", doc: "fitz.Document", out_img_dir: str, page_no: int, doc_id: str) -> List[FigureEntry]:
    ensure_dir(out_img_dir)
    raw = page.get_text("rawdict")
    figures: List[FigureEntry] = []
    img_idx = 0
    # Build mapping of xref->bbox using raw blocks where available
    image_blocks: List[Tuple[Optional[int], Tuple[float, float, float, float]]] = []
    for b in raw.get("blocks", []):
        if b.get("type") == 1:  # image
            bbox = tuple(b.get("bbox", (0, 0, 0, 0)))  # type: ignore
            xref = None
            image_info = b.get("image") or {}
            if isinstance(image_info, dict):
                xref = image_info.get("xref")
            image_blocks.append((xref, bbox))
    # If no bbox mapping, still try to extract images via get_images (without bbox)
    xref_to_bbox: Dict[int, Tuple[float, float, float, float]] = {}
    for xref, bbox in image_blocks:
        if xref is not None:
            xref_to_bbox[int(xref)] = bbox  # type: ignore

    for img in page.get_images(full=True):
        xref = img[0]
        try:
            pix = doc.extract_image(xref)
        except Exception:
            continue
        ext = pix.get("ext", "png")
        image_bytes = pix.get("image")
        if not image_bytes:
            continue
        img_idx += 1
        figure_id = f"FIGURE_p{page_no:03d}_i{img_idx:04d}"
        img_filename = f"{figure_id}.{ext}"
        img_path = os.path.join(out_img_dir, img_filename)
        with open(img_path, "wb") as f:
            f.write(image_bytes)
        bbox = xref_to_bbox.get(xref)
        figures.append(FigureEntry(
            type="figure",
            doc_id=doc_id,
            page_no=page_no,
            figure_id=figure_id,
            bbox=bbox if bbox else (0.0, 0.0, 0.0, 0.0),
            image_path=img_path,
            caption=None,
        ))
    return figures


def try_extract_tables_with_camelot(pdf_path: str, page_no: int, out_tables_dir: str, doc_id: str) -> List[TableEntry]:
    tables: List[TableEntry] = []
    if camelot is None:
        return tables
    ensure_dir(out_tables_dir)
    page_str = str(page_no)
    try:
        # Try lattice first; fallback to stream
        try:
            results = camelot.read_pdf(pdf_path, pages=page_str, flavor="lattice")
        except Exception:
            results = camelot.read_pdf(pdf_path, pages=page_str, flavor="stream")
    except Exception:
        return tables
    for idx, t in enumerate(results):
        table_id = f"TABLE_p{page_no:03d}_t{idx+1:04d}"
        csv_path = os.path.join(out_tables_dir, f"{table_id}.csv")
        try:
            t.to_csv(csv_path)
        except Exception:
            csv_path = None
        # Camelot bbox is internal; attempt to read if present, else None
        bbox = None
        try:
            bbox = tuple(t._bbox)  # type: ignore
        except Exception:
            bbox = None
        tables.append(TableEntry(
            type="table",
            doc_id=doc_id,
            page_no=page_no,
            table_id=table_id,
            csv_path=csv_path,
            bbox=bbox,
            anchor_id=None,
        ))
    return tables


def parse_txt_table_anchors(txt_path: str, window: int = 3) -> List[Tuple[str, int, str]]:
    anchors: List[Tuple[str, int, str]] = []
    if not os.path.exists(txt_path):
        return anchors
    with open(txt_path, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.read().splitlines()
    for i, line in enumerate(lines):
        for m in TABLE_ANCHOR_PATTERN.finditer(line):
            anchor_id = m.group("id")
            start = max(0, i - window)
            end = min(len(lines), i + window + 1)
            snippet = "\n".join(lines[start:end])
            anchors.append((anchor_id, i, snippet))
    return anchors


def align_anchors_to_pages(anchors: List[Tuple[str, int, str]], page_texts: Dict[int, str]) -> List[Tuple[str, Optional[int], str, Optional[float]]]:
    aligned: List[Tuple[str, Optional[int], str, Optional[float]]] = []
    if not anchors:
        return aligned
    if fuzz is None:
        # Cannot align without fuzzy matcher
        for anchor_id, _, snippet in anchors:
            aligned.append((anchor_id, None, snippet, None))
        return aligned
    for anchor_id, _, snippet in anchors:
        best_page = None
        best_score = -1.0
        for p, text in page_texts.items():
            try:
                score = fuzz.partial_ratio(snippet, text)
            except Exception:
                score = 0.0
            if score > best_score:
                best_score = score
                best_page = p
        # Heuristic threshold to drop spurious alignments
        if best_score < 40:
            best_page = None
        aligned.append((anchor_id, best_page, snippet, float(best_score) if best_score >= 0 else None))
    return aligned


def write_jsonl(path: str, rows: List[Dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def create_overlapping_chunks(text: str, chunk_size: int = 1000, overlap_ratio: float = 0.2) -> List[str]:
    """
    Create overlapping text chunks to preserve semantic continuity.
    
    Args:
        text: Input text to chunk
        chunk_size: Target chunk size in characters
        overlap_ratio: Overlap ratio between chunks (0.0 to 0.5)
    
    Returns:
        List of text chunks
    """
    if not text or chunk_size <= 0:
        return [text] if text else []
    
    # Calculate overlap size
    overlap_size = int(chunk_size * overlap_ratio)
    step_size = chunk_size - overlap_size
    
    if step_size <= 0:
        # If overlap is too large, adjust to reasonable value
        overlap_size = int(chunk_size * 0.1)
        step_size = chunk_size - overlap_size
    
    chunks = []
    start = 0
    
    while start < len(text):
        end = start + chunk_size
        
        # If this is not the last chunk, try to break at a sentence boundary
        if end < len(text):
            # Look for sentence endings within the last 20% of the chunk
            search_start = max(start + int(chunk_size * 0.8), start)
            search_end = end
            
            # Find the last sentence boundary
            for i in range(search_end - 1, search_start - 1, -1):
                if text[i] in '。！？.!?':
                    end = i + 1
                    break
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        
        # Move to next chunk position
        start += step_size
        
        # If we're near the end, just take the remaining text
        if start + chunk_size >= len(text):
            remaining = text[start:].strip()
            if remaining and remaining != chunk:
                chunks.append(remaining)
            break
    
    return chunks


def create_page_overlapping_chunks(all_page_texts: List[Dict], overlap_ratio: float = 0.2) -> List[Dict]:
    """
    Create one chunk per page with overlap content from adjacent pages.
    
    Args:
        all_page_texts: List of page info dicts with 'page_no', 'section_path', 'text'
        overlap_ratio: Overlap ratio between consecutive pages (0.0 to 0.5)
    
    Returns:
        List of chunk entries, one per page with overlap content
    """
    if not all_page_texts:
        return []
    
    chunk_entries = []
    chunk_id = 0
    
    for i, page_info in enumerate(all_page_texts):
        page_text = page_info['text']
        if not page_text.strip():
            continue
        
        # Start with current page text
        combined_text = page_text
        
        # Add overlap from previous page if exists
        if i > 0 and overlap_ratio > 0:
            prev_page = all_page_texts[i - 1]
            prev_text = prev_page['text']
            
            if prev_text.strip():
                # Calculate overlap size
                overlap_size = int(len(prev_text) * overlap_ratio)
                if overlap_size > 0:
                    # Take the end portion of previous page
                    overlap_text = prev_text[-overlap_size:]
                    # Prepend overlap content
                    combined_text = overlap_text + "\n\n" + combined_text
        
        # Add overlap from next page if exists
        if i < len(all_page_texts) - 1 and overlap_ratio > 0:
            next_page = all_page_texts[i + 1]
            next_text = next_page['text']
            
            if next_text.strip():
                # Calculate overlap size
                overlap_size = int(len(next_text) * overlap_ratio)
                if overlap_size > 0:
                    # Take the beginning portion of next page
                    overlap_text = next_text[:overlap_size]
                    # Append overlap content
                    combined_text = combined_text + "\n\n" + overlap_text
        
        # Create single chunk for this page
        chunk_id += 1
        chunk_entries.append({
            "type": "chunk",
            "doc_id": page_info.get('doc_id', ''),
            "chunk_id": f"chunk_{chunk_id:06d}",
            "page_no": page_info['page_no'],
            "chunk_idx": 0,  # Single chunk per page
            "section_path": page_info['section_path'],
            "text": combined_text,
            "sha1": sha1_text(combined_text),
        })
    
    return chunk_entries


def reconstruct_document_with_chunks(base_dir: str, doc_row: Dict[str, str], 
                                   chunk_size: int = 1000, overlap_ratio: float = 0.2,
                                   internal_chunking: bool = False) -> str:
    """
    Reconstruct document with overlapping chunks.
    
    Args:
        base_dir: Base dataset directory
        doc_row: Document row info
        chunk_size: Target chunk size for internal chunking (only used if internal_chunking=True)
        overlap_ratio: Overlap ratio between consecutive pages
        internal_chunking: Whether to chunk within pages (False = page-level chunks with page overlap)
    """
    if fitz is None:
        raise RuntimeError("PyMuPDF (fitz) is required. Please install 'pymupdf'.")
    
    doc_id, pdf_path, txt_path, out_dir = get_doc_paths(base_dir, doc_row)
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    ensure_dir(out_dir)

    doc = fitz.open(pdf_path)
    section_map = build_toc_section_map(doc)

    # Collect all page texts first
    all_page_texts = []
    page_texts: Dict[int, str] = {}
    
    for i in range(doc.page_count):
        page_no = i + 1
        page = doc.load_page(i)
        page_text = extract_page_text(page)
        page_texts[page_no] = page_text
        
        if page_text:
            all_page_texts.append({
                'doc_id': doc_id,
                'page_no': page_no,
                'section_path': section_map.get(page_no, []),
                'text': page_text
            })

    # Create chunks based on strategy
    chunk_entries = []
    
    if internal_chunking:
        # Option 1: Internal chunking within each page
        chunk_id = 0
        for page_info in all_page_texts:
            page_text = page_info['text']
            chunks = create_overlapping_chunks(page_text, chunk_size, overlap_ratio)
            
            for chunk_idx, chunk_text in enumerate(chunks):
                chunk_id += 1
                chunk_entries.append({
                    "type": "chunk",
                    "doc_id": doc_id,
                    "chunk_id": f"chunk_{chunk_id:06d}",
                    "page_no": page_info['page_no'],
                    "chunk_idx": chunk_idx,
                    "section_path": page_info['section_path'],
                    "text": chunk_text,
                    "sha1": sha1_text(chunk_text or ""),
                })
    else:
        # Option 2: Page-level chunks with page overlap (default)
        chunk_entries = create_page_overlapping_chunks(all_page_texts, overlap_ratio)

    # Extract images and tables (unchanged)
    figure_entries: List[FigureEntry] = []
    table_entries: List[TableEntry] = []
    
    out_img_dir = os.path.join(out_dir, "images")
    out_tables_dir = os.path.join(out_dir, "tables")

    for i in range(doc.page_count):
        page_no = i + 1
        page = doc.load_page(i)
        
        # Images
        figures = extract_images(page, doc, out_img_dir, page_no, doc_id)
        figure_entries.extend(figures)

        # Tables (optional if camelot available)
        tables = try_extract_tables_with_camelot(pdf_path, page_no, out_tables_dir, doc_id)
        table_entries.extend(tables)

    # TXT anchors alignment (unchanged)
    anchors = parse_txt_table_anchors(txt_path)
    aligned = align_anchors_to_pages(anchors, page_texts)
    anchor_entries: List[TableAnchorEntry] = []
    
    for anchor_id, page_no, snippet, score in aligned:
        anchor_entries.append(TableAnchorEntry(
            type="table_anchor",
            doc_id=doc_id,
            page_no=page_no,
            anchor_id=anchor_id,
            context_snippet=snippet,
            match_score=score,
        ))

    # Serialize
    manifest_path = os.path.join(out_dir, "manifest.jsonl")
    rows: List[Dict[str, Any]] = []
    rows.extend(chunk_entries)
    rows.extend([asdict(fg) for fg in figure_entries])
    rows.extend([asdict(tb) for tb in table_entries])
    rows.extend([asdict(a) for a in anchor_entries])
    write_jsonl(manifest_path, rows)
    return manifest_path


def reconstruct_document(base_dir: str, doc_row: Dict[str, str]) -> str:
    """Original page-level reconstruction (for backward compatibility)"""
    if fitz is None:
        raise RuntimeError("PyMuPDF (fitz) is required. Please install 'pymupdf'.")
    doc_id, pdf_path, txt_path, out_dir = get_doc_paths(base_dir, doc_row)
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    ensure_dir(out_dir)

    doc = fitz.open(pdf_path)
    section_map = build_toc_section_map(doc)

    page_entries: List[PageEntry] = []
    figure_entries: List[FigureEntry] = []
    table_entries: List[TableEntry] = []

    out_img_dir = os.path.join(out_dir, "images")
    out_tables_dir = os.path.join(out_dir, "tables")

    page_texts: Dict[int, str] = {}

    for i in range(doc.page_count):
        page_no = i + 1
        page = doc.load_page(i)
        page_text = extract_page_text(page)
        page_texts[page_no] = page_text

        page_entries.append(PageEntry(
            type="page",
            doc_id=doc_id,
            page_no=page_no,
            section_path=section_map.get(page_no, []),
            text=page_text,
            sha1=sha1_text(page_text or ""),
        ))

        # Images
        figures = extract_images(page, doc, out_img_dir, page_no, doc_id)
        figure_entries.extend(figures)

        # Tables (optional if camelot available)
        tables = try_extract_tables_with_camelot(pdf_path, page_no, out_tables_dir, doc_id)
        table_entries.extend(tables)

    # TXT anchors alignment
    anchors = parse_txt_table_anchors(txt_path)
    aligned = align_anchors_to_pages(anchors, page_texts)
    anchor_entries: List[TableAnchorEntry] = []
    # Also attach anchors to tables on same page if any
    page_to_table_indices: Dict[int, List[int]] = {}
    for idx, t in enumerate(table_entries):
        page_to_table_indices.setdefault(t.page_no, []).append(idx)

    for anchor_id, page_no, snippet, score in aligned:
        anchor_entries.append(TableAnchorEntry(
            type="table_anchor",
            doc_id=doc_id,
            page_no=page_no,
            anchor_id=anchor_id,
            context_snippet=snippet,
            match_score=score,
        ))
        if page_no is not None and page_no in page_to_table_indices:
            # Attach anchor id to the first table on that page that doesn't yet have one
            for idx in page_to_table_indices[page_no]:
                if table_entries[idx].anchor_id is None:
                    table_entries[idx].anchor_id = anchor_id
                    break

    # Serialize
    manifest_path = os.path.join(out_dir, "manifest.jsonl")
    rows: List[Dict[str, Any]] = []
    rows.extend([asdict(p) for p in page_entries])
    rows.extend([asdict(fg) for fg in figure_entries])
    rows.extend([asdict(tb) for tb in table_entries])
    rows.extend([asdict(a) for a in anchor_entries])
    write_jsonl(manifest_path, rows)
    return manifest_path


def run_all(base_dir: str, limit: Optional[int] = None) -> List[str]:
    listings = load_pdf_listing(base_dir)
    outputs: List[str] = []
    count = 0
    for row in listings:
        try:
            out = reconstruct_document(base_dir, row)
            outputs.append(out)
        except Exception as e:
            print(f"[WARN] Failed {row.get('name')}: {e}")
        count += 1
        if limit is not None and count >= limit:
            break
    return outputs


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Reconstruct page-level content from PDFs with TXT anchors.")
    parser.add_argument("--base_dir", type=str, default=os.path.dirname(os.path.dirname(__file__)), help="Base dataset directory (contains pdf/, pdf_txt_file/, pdf_file.csv)")
    parser.add_argument("--doc_id", type=str, default=None, help="Specific document id (without extension) to process")
    parser.add_argument("--limit", type=int, default=None, help="Process only first N documents from listing")
    parser.add_argument("--chunk_mode", action="store_true", help="Use overlapping chunks (default: page-level chunks with page overlap)")
    parser.add_argument("--internal_chunking", action="store_true", help="Use internal chunking within pages (default: page-level chunks)")
    parser.add_argument("--chunk_size", type=int, default=1000, help="Target chunk size in characters for internal chunking (default: 1000)")
    parser.add_argument("--overlap_ratio", type=float, default=0.2, help="Overlap ratio between chunks/pages (0.0 to 0.5, default: 0.2)")
    args = parser.parse_args()

    base_dir = args.base_dir

    if args.doc_id:
        # Build a pseudo row to process a single file
        pdf_path = os.path.join(base_dir, "pdf", f"{args.doc_id}.PDF")
        row = {"name": f"{args.doc_id}.PDF", "PDF:FILE": os.path.relpath(pdf_path, base_dir)}
        
        if args.chunk_mode:
            out = reconstruct_document_with_chunks(base_dir, row, args.chunk_size, args.overlap_ratio, args.internal_chunking)
        else:
            out = reconstruct_document(base_dir, row)
        print(out)
    else:
        if args.chunk_mode:
            # Process all documents with chunking
            listings = load_pdf_listing(base_dir)
            outputs: List[str] = []
            count = 0
            for row in listings:
                try:
                    out = reconstruct_document_with_chunks(base_dir, row, args.chunk_size, args.overlap_ratio, args.internal_chunking)
                    outputs.append(out)
                except Exception as e:
                    print(f"[WARN] Failed {row.get('name')}: {e}")
                count += 1
                if args.limit is not None and count >= args.limit:
                    break
            for p in outputs:
                print(p)
        else:
            # Process all documents with page-level chunks
            outs = run_all(base_dir, limit=args.limit)
            for p in outs:
                print(p) 