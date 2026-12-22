"""Turn the original files into passages that remember where they came from."""
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from llama_index.core.node_parser import SentenceSplitter
from pypdf import PdfReader


@dataclass(frozen=True)
class Chunk:
    doc_id: str
    title: str
    version: str
    current: bool
    audience: str
    location: str  # section name for Markdown, page number for PDF
    text: str

    def to_dict(self) -> dict:
        return asdict(self)


def read_parts(path: Path) -> list[tuple[str, str]]:
    if path.suffix == ".pdf":
        return [(f"page {n}", page.extract_text().strip())
                for n, page in enumerate(PdfReader(path).pages, start=1)]
    sections = re.split(r"^## +", path.read_text(encoding="utf-8"), flags=re.M)[1:]
    return [(head.strip(), body.strip()) for head, _, body in (s.partition("\n") for s in sections)]


def load_chunks(data_dir: str | Path) -> list[Chunk]:
    data_dir = Path(data_dir)
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    splitter = SentenceSplitter(chunk_size=200, chunk_overlap=30)
    chunks = []
    for doc in manifest:
        for location, text in read_parts(data_dir / doc["file"]):
            if not text:
                raise ValueError(f"No text in {doc['file']} {location}; scanned pages need OCR")
            # The title and heading travel with the text so search can use them.
            heading = "" if location.startswith("page ") else f"{location}. "
            for piece in splitter.split_text(f"{doc['title']}. {heading}{text}"):
                chunks.append(Chunk(doc["doc_id"], doc["title"], doc["version"],
                                    doc["current"], doc["audience"], location, piece))
    return chunks


if __name__ == "__main__":  # print the extracted text so it can be checked by eye
    for c in load_chunks("sample_data"):
        print(f"--- {c.doc_id} | {c.location} | {c.audience}\n{c.text}")
