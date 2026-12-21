import io
from pathlib import Path

import pytest

SAMPLE_PATH = Path(__file__).resolve().parent.parent / "samples" / "sample_contract.txt"

FAIR_CONTRACT = """SERVICES AGREEMENT

1. Services
The Supplier shall provide the services described in Schedule A to the Customer with reasonable skill and care, and shall report progress to the Customer every month.

2. Fees
The Customer shall pay each invoice within 30 days of receipt. Fees for services that are not delivered will be refunded to the Customer in full.

3. Term and Termination
This Agreement continues for 12 months. Either party may terminate on thirty (30) days' written notice, or immediately if the other party commits a material breach that is not remedied within 30 days.

4. Confidentiality
Each party shall protect the other party's confidential information for three years after this Agreement ends and shall use it only to perform this Agreement.

5. Liability
Neither party is liable for indirect or consequential losses. Each party's total liability is limited to the fees paid in the previous 12 months.

6. Force Majeure
Neither party is responsible for delays caused by events beyond its reasonable control, provided it tells the other party promptly.

7. Governing Law and Disputes
This Agreement is governed by the laws of India. The parties shall first try to resolve disputes through mediation, failing which the courts of Bengaluru shall decide the matter.
"""


@pytest.fixture
def sample_text() -> str:
    return SAMPLE_PATH.read_text(encoding="utf-8")


@pytest.fixture
def fair_contract() -> str:
    return FAIR_CONTRACT


@pytest.fixture
def make_pdf():
    """Build a tiny one-page PDF containing `text` (no parentheses allowed in the text)."""

    def build(text: str) -> bytes:
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        ]
        out = bytearray(b"%PDF-1.4\n")
        offsets = []
        for number, body in enumerate(objects, start=1):
            offsets.append(len(out))
            out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
        xref_at = len(out)
        out += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
        for offset in offsets:
            out += f"{offset:010d} 00000 n \n".encode()
        out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode()
        return bytes(out)

    return build


@pytest.fixture
def make_docx():
    """Build a .docx with the given paragraphs and an optional table (list of rows)."""

    def build(paragraphs, table_rows=None) -> bytes:
        import docx

        document = docx.Document()
        for paragraph in paragraphs:
            document.add_paragraph(paragraph)
        if table_rows:
            table = document.add_table(rows=len(table_rows), cols=len(table_rows[0]))
            for r, row in enumerate(table_rows):
                for c, value in enumerate(row):
                    table.cell(r, c).text = value
        buffer = io.BytesIO()
        document.save(buffer)
        return buffer.getvalue()

    return build
