"""
PO PDF extractor for Utopia Industries system-generated purchase orders.

Extracts:
  - PO header (PO number, dates, department, delivery location, supplier/buyer)
  - Line items (variable 1-N SKUs with delivery date, qty, unit cost, totals)

Uses pdfplumber for text extraction from computer-generated PDFs.
"""
import re
from datetime import datetime

MONTH_REGEX = r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)'
LINE_DATE_REGEX = r'(?:' + MONTH_REGEX + r'\s+\d{1,2},\s+\d{4}|\d{4}-\d{2}-\d{2})'
# Unit pattern — extend here to support new units across all parsers
UNIT_PATTERN = r'(?:PIECE|PCS|UNIT|SET|BOX|ROLL|PACK|KG|METER|YARD|NOS|EA|EACH|RL|MTR)\.?' 
_SKU_TOKEN_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._/-]{2,}$')
_SKU_BLOCK_WORDS = {
    'DATED',
    'GENERATED',
    'QUOTATION',
    'APPROVAL',
    'PURCHASE',
    'ORDER',
    'DEPARTMENT',
    'BROKER',
    'DELIVERY',
    'LOCATION',
    'SUPPLIER',
    'BUYER',
    'DETAILS',
    'REFERENCE',
    'INCOTERM',
    'NAME',
    'THIS',
}


def _looks_like_date_token(value):
    token = str(value or '').strip()
    if not token:
        return False

    # 2026-03-12, 12/03/2026, 12-03-2026
    if re.match(r'^\d{4}-\d{2}-\d{2}$', token):
        return True
    if re.match(r'^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$', token):
        return True

    # Mar 12, 2026
    if re.match(r'^(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},\s+\d{4}$', token, re.IGNORECASE):
        return True

    return False


def _parse_date(text):
    """Parse 'Apr 10, 2026' or 'Apr 10, 2026 01:37 AM' or '2026-04-10' -> ISO date string."""
    if not text:
        return None
    text = str(text).strip()
    # Strip watermark chars like "D\n" prefix from PDF page-border text
    text = re.sub(r'^[A-Z]\n', '', text).strip()
    for fmt in ('%b %d, %Y %I:%M %p', '%b %d, %Y'):
        try:
            return datetime.strptime(text, fmt).strftime('%Y-%m-%d')
        except ValueError:
            continue
    # Try direct ISO
    try:
        return datetime.strptime(text[:10], '%Y-%m-%d').strftime('%Y-%m-%d')
    except ValueError:
        return None


def _clean_amount(text):
    """Convert amount strings to float. Handles Rs/€ and both European and US formats."""
    if not text:
        return None
    cleaned = re.sub(r'[Rs€\$\s]', '', str(text)).strip()
    if not cleaned:
        return None
    if re.search(r',\d{2}$', cleaned):
        cleaned = cleaned.replace('.', '').replace(',', '.')
    else:
        cleaned = cleaned.replace(',', '')
    try:
        return float(cleaned)
    except ValueError:
        return None


def _clean_location(text):
    if not text:
        return None
    cleaned = str(text).strip().strip(':').strip()
    cleaned = re.split(r'\s+(?:Buyer\s+Details|SUPPLIER\s+DETAILS|BUYER\s+DETAILS)\b', cleaned, maxsplit=1)[0].strip()
    return cleaned or None


def _clean_party_name(text):
    if not text:
        return None
    cleaned = str(text).strip().strip(':').strip()
    cleaned = re.split(
        r'\b(?:NTN|STRN|Address|Phone|Contact|Email|SUPPLIER\s+DETAILS|BUYER\s+DETAILS|Delivery\s+Date|Description|GRAND\s+TOTAL)\b',
        cleaned,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0].strip()
    return cleaned or None


def _extract_party_name_from_section(text, section_label, end_markers):
    start_match = re.search(section_label, text, flags=re.IGNORECASE)
    if not start_match:
        return None

    start_idx = start_match.end()
    end_idx = len(text)
    tail = text[start_idx:]
    for marker in end_markers:
        marker_match = re.search(marker, tail, flags=re.IGNORECASE)
        if marker_match:
            end_idx = min(end_idx, start_idx + marker_match.start())

    block = text[start_idx:end_idx]
    if not block.strip():
        return None

    name_match = re.search(r'\bName\b\s*[:\-]?\s*([^\n]+)', block, flags=re.IGNORECASE)
    if name_match:
        return _clean_party_name(name_match.group(1))

    for line in (ln.strip() for ln in block.splitlines() if ln and ln.strip()):
        candidate = _clean_party_name(line)
        if candidate:
            return candidate
    return None


def _looks_like_sku_token(value):
    if not value:
        return False
    token = str(value).strip()
    if _looks_like_date_token(token):
        return False
    if token.isalpha() and len(token) < 6:
        return False
    if not _SKU_TOKEN_RE.match(token):
        return False
    upper = token.upper()
    if upper in _SKU_BLOCK_WORDS:
        return False
    if upper.startswith(('PO-', 'PR-', 'SITE-', 'NTN', 'STR', 'RS')):
        return False
    if upper in {'PIECE', 'PCS', 'UNIT', 'SET', 'BOX', 'ROLL', 'PACK', 'KG', 'METER', 'YARD'}:
        return False
    return True


def _extract_best_sku_token(raw_value):
    text = str(raw_value or '').strip()
    if not text:
        return None
    if _looks_like_sku_token(text):
        return text
    tokens = re.findall(r'[A-Za-z0-9._/-]+', text)
    candidates = [tok for tok in tokens if _looks_like_sku_token(tok)]
    if not candidates:
        return None
    non_dimension = [tok for tok in candidates if not re.fullmatch(r'\d{2,4}x\d{2,4}', tok, re.IGNORECASE)]
    pool = non_dimension or candidates
    pool = sorted(
        pool,
        key=lambda tok: (
            tok[0].isalpha(),
            len(tok),
            any(ch.isdigit() for ch in tok),
        ),
        reverse=True,
    )
    return pool[0]


def _build_sku_jobname_map(text, table_blobs=None):
    mapping = {}

    lines = [ln.strip() for ln in str(text).splitlines() if ln and ln.strip()]
    for idx, line in enumerate(lines):
        if not _looks_like_sku_token(line):
            continue
        if idx == 0:
            continue
        candidate_name = lines[idx - 1].strip()
        if not candidate_name:
            continue
        if re.search(r'(PURCHASE ORDER|DELIVERY DATE|GRAND TOTAL|SUPPLIER DETAILS|BUYER DETAILS|DESCRIPTION)', candidate_name, re.IGNORECASE):
            continue
        if _looks_like_sku_token(candidate_name):
            continue
        mapping[line.upper()] = candidate_name

    if table_blobs:
        blobs = [str(b).strip() for b in table_blobs if str(b).strip()]
        for idx, blob in enumerate(blobs):
            first_token = blob.split()[0] if blob.split() else ''
            if not _looks_like_sku_token(first_token):
                continue
            if idx == 0:
                continue
            prev_blob = blobs[idx - 1]
            if re.search(r'(DELIVERY DATE|QUANTITY|UNIT COST|SUBTOTAL|GST|NET TOTAL)', prev_blob, re.IGNORECASE):
                continue
            if _looks_like_sku_token(prev_blob):
                continue
            mapping[first_token.upper()] = prev_blob

    return mapping


def extract_po_from_pdf(file_obj):
    """
    Extract PO data from a file-like object (Django uploaded file).
    Returns dict with keys: po_number, po_date, approval_date, department,
    delivery_location, supplier_name, buyer_name, grand_total, items[].
    Raises ValueError with a message if extraction fails.
    """
    try:
        import pdfplumber
    except ImportError:
        raise ValueError("pdfplumber is not installed. Run: pip install pdfplumber")

    full_text = ''
    table_blobs = []
    table_rows = []
    with pdfplumber.open(file_obj) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text(x_tolerance=3, y_tolerance=3) or ''
            full_text += page_text + '\n'
            for table in (page.extract_tables() or []):
                for row in table or []:
                    parts = [str(col).strip() for col in (row or []) if str(col).strip()]
                    if parts:
                        table_blobs.append(' '.join(parts))
                        table_rows.append(parts)

    if not full_text.strip():
        raise ValueError("Could not extract any text from the PDF. Please check the file.")

    result = _parse_po_text(full_text, table_blobs, table_rows)
    return result


def _parse_po_text(text, table_blobs=None, table_rows=None):
    po_number = None
    m = re.search(r'PURCHASE ORDER\s+(PO-[\w-]+)', text)
    if m:
        po_number = m.group(1).strip()

    if not po_number:
        m = re.search(r'\b(PO-\d{2}-\d{4}-\d+)\b', text)
        if m:
            po_number = m.group(1)

    po_date = None
    m = re.search(r'Dated\s+((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},\s+\d{4}(?:\s+\d{1,2}:\d{2}\s+[AP]M)?)', text)
    if m:
        po_date = _parse_date(m.group(1))

    approval_date = None
    m = re.search(r'Approval Date\s+((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},\s+\d{4}(?:\s+\d{1,2}:\d{2}\s+[AP]M)?)', text)
    if m:
        approval_date = _parse_date(m.group(1))

    department = None
    delivery_location = None
    m = re.search(r'Department\s*/\s*Broker\s+(.+?)(?=\n|Delivery Location)', text)
    if m:
        raw = m.group(1).strip()
        parts = raw.split('/')
        department = parts[0].strip()

    m = re.search(r'Department\s*/\s*Broker\s+([\w &]+(?:\s*/\s*[\w &]+)?)', text)
    if m:
        raw = m.group(1).strip()
        parts = re.split(r'\s*/\s*', raw, maxsplit=1)
        department = parts[0].strip()

    delivery_patterns = [
        r'Delivery\s*Location\s*[:\-]?\s*([^\n]+)',
        r'Delivery\s*Location\s*[:\-]?\s*\n\s*([^\n]+)',
        r'Location\s*[:\-]\s*([^\n]+)',
    ]
    for pattern in delivery_patterns:
        m = re.search(pattern, text, flags=re.IGNORECASE)
        if not m:
            continue
        candidate = _clean_location(m.group(1))
        if candidate:
            delivery_location = candidate
            break

    supplier_name = None
    buyer_name = None
    paired_name_match = re.search(
        r'SUPPLIER\s+DETAILS\s+BUYER\s+DETAILS\s+Name\s+(.+?)\s+Name\s+(.+?)\s+(?:NTN|Contact\s+Person|Address|#\s*SKU)',
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if paired_name_match:
        supplier_name = _clean_party_name(paired_name_match.group(1))
        buyer_name = _clean_party_name(paired_name_match.group(2))

    if not supplier_name:
        supplier_name = _extract_party_name_from_section(
            text,
            r'SUPPLIER\s+DETAILS',
            [r'BUYER\s+DETAILS', r'GRAND\s+TOTAL', r'Delivery\s+Date', r'\n\s*#\s*\n'],
        )
    if not buyer_name:
        buyer_name = _extract_party_name_from_section(
            text,
            r'BUYER\s+DETAILS',
            [r'Delivery\s+Date', r'GRAND\s+TOTAL', r'\n\s*#\s*\n'],
        )

    if not supplier_name:
        m = re.search(r'SUPPLIER\s+DETAILS\s+Name\s+([^\n]+)', text, flags=re.IGNORECASE)
        if m:
            supplier_name = _clean_party_name(m.group(1))

    if not buyer_name:
        m = re.search(r'BUYER\s+DETAILS\s+Name\s+([^\n]+)', text, flags=re.IGNORECASE)
        if m:
            buyer_name = _clean_party_name(m.group(1))

    items = []
    sku_job_map = _build_sku_jobname_map(text, table_blobs)

    if table_rows:
        for row in table_rows:
            if len(row) < 3:
                continue
            sku = _extract_best_sku_token(row[0])
            if not sku:
                continue
            qty = None
            try:
                qty = float(str(row[1]).replace(',', '').strip())
            except (ValueError, TypeError):
                qty = None
            line = {
                'sku': sku,
                'job_name': sku_job_map.get(sku.upper()),
                'description': str(row[2]).strip(),
                'qty': qty,
            }
            items.append(line)

    if not items and table_blobs:
        for blob in table_blobs:
            parts = blob.split()
            if len(parts) < 3:
                continue
            sku = _extract_best_sku_token(parts[0])
            if not sku:
                continue
            qty = None
            try:
                qty = float(str(parts[1]).replace(',', '').strip())
            except (ValueError, TypeError):
                qty = None
            items.append({
                'sku': sku,
                'job_name': sku_job_map.get(sku.upper()),
                'description': ' '.join(parts[2:]),
                'qty': qty,
            })

    grand_total = None
    m = re.search(r'Grand\s+Total\s+[A-Za-z\$€\s]*([\d,\.]+)', text, flags=re.IGNORECASE)
    if m:
        grand_total = _clean_amount(m.group(1))

    return {
        'po_number': po_number,
        'po_date': po_date,
        'approval_date': approval_date,
        'department': department,
        'delivery_location': delivery_location,
        'supplier_name': supplier_name,
        'buyer_name': buyer_name,
        'grand_total': grand_total,
        'items': items,
    }
