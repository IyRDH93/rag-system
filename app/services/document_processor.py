import os
import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Tuple

from langchain.schema import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import settings, SUPPORTED_EXTENSIONS

logger = logging.getLogger(__name__)


class DocumentProcessor:
    def __init__(self):
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    def get_data_type(self, file_path: str) -> str:
        ext = Path(file_path).suffix.lower()
        return SUPPORTED_EXTENSIONS.get(ext, "unstructured")

    def is_supported(self, file_path: str) -> bool:
        ext = Path(file_path).suffix.lower()
        return ext in SUPPORTED_EXTENSIONS

    def load_document(self, file_path: str) -> Tuple[List[Document], str]:
        ext = Path(file_path).suffix.lower()
        data_type = self.get_data_type(file_path)
        filename = Path(file_path).name

        loaders = {
            ".pdf": self._load_pdf,
            ".docx": self._load_docx,
            ".doc": self._load_docx,
            ".txt": self._load_txt,
            ".rtf": self._load_txt,
            ".csv": self._load_csv,
            ".xlsx": self._load_excel,
            ".xls": self._load_excel,
            ".json": self._load_json,
            ".xml": self._load_xml,
            ".html": self._load_html,
            ".htm": self._load_html,
            ".md": self._load_markdown,
            ".yaml": self._load_yaml,
            ".yml": self._load_yaml,
        }

        loader_fn = loaders.get(ext)
        if not loader_fn:
            raise ValueError(f"Unsupported file type: {ext}")

        docs = loader_fn(file_path, filename)
        return docs, data_type

    def chunk_documents(self, docs: List[Document]) -> List[Document]:
        return self.splitter.split_documents(docs)

    def process(self, file_path: str) -> Tuple[List[Document], str]:
        docs, data_type = self.load_document(file_path)
        chunks = self.chunk_documents(docs)
        logger.info(f"Processed {file_path}: {len(docs)} docs → {len(chunks)} chunks")
        return chunks, data_type

    # ---- Loaders ----

    def _load_pdf(self, path: str, filename: str) -> List[Document]:
        try:
            import pdfplumber
            docs = []
            with pdfplumber.open(path) as pdf:
                for i, page in enumerate(pdf.pages):
                    text = page.extract_text() or ""
                    tables = page.extract_tables()
                    table_text = ""
                    for table in tables:
                        for row in table:
                            clean_row = [str(c) if c else "" for c in row]
                            table_text += " | ".join(clean_row) + "\n"
                    combined = f"{text}\n{table_text}".strip()
                    if combined:
                        docs.append(Document(
                            page_content=combined,
                            metadata={"source": filename, "page": i + 1, "type": "pdf"}
                        ))
            return docs
        except Exception as e:
            logger.error(f"PDF load error: {e}")
            from pypdf import PdfReader
            reader = PdfReader(path)
            docs = []
            for i, page in enumerate(reader.pages):
                text = page.extract_text() or ""
                if text.strip():
                    docs.append(Document(
                        page_content=text,
                        metadata={"source": filename, "page": i + 1, "type": "pdf"}
                    ))
            return docs

    def _load_docx(self, path: str, filename: str) -> List[Document]:
        from docx import Document as DocxDocument
        doc = DocxDocument(path)
        full_text = []
        for para in doc.paragraphs:
            if para.text.strip():
                full_text.append(para.text)
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells)
                if row_text.strip():
                    full_text.append(row_text)
        content = "\n".join(full_text)
        return [Document(page_content=content, metadata={"source": filename, "type": "docx"})]

    def _load_txt(self, path: str, filename: str) -> List[Document]:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        return [Document(page_content=content, metadata={"source": filename, "type": "txt"})]

    def _load_csv(self, path: str, filename: str) -> List[Document]:
        import pandas as pd
        df = pd.read_csv(path)
        docs = []
        # Summary doc
        summary = f"CSV file: {filename}\nColumns: {', '.join(df.columns.tolist())}\nRows: {len(df)}\n\nSample data:\n{df.head(5).to_string()}"
        docs.append(Document(page_content=summary, metadata={"source": filename, "type": "csv", "section": "summary"}))
        # Row batches (every 50 rows)
        batch_size = 50
        for i in range(0, len(df), batch_size):
            batch = df.iloc[i:i + batch_size]
            content = batch.to_string(index=False)
            docs.append(Document(
                page_content=content,
                metadata={"source": filename, "type": "csv", "rows": f"{i}-{min(i+batch_size, len(df))}"}
            ))
        return docs

    def _load_excel(self, path: str, filename: str) -> List[Document]:
        import pandas as pd
        ext = Path(path).suffix.lower()
        engine = "xlrd" if ext == ".xls" else "openpyxl"

        xl = pd.ExcelFile(path, engine=engine)
        docs = []
        for sheet_name in xl.sheet_names:
            df = pd.read_excel(xl, sheet_name=sheet_name, engine=engine)
            df = df.fillna("").astype(str)
            
            # 1. Summary Doc for the sheet
            cols = df.columns.tolist()
            summary = (
                f"Excel Sheet: {sheet_name} (File: {filename})\n"
                f"Columns: {', '.join(str(c) for c in cols)}\n"
                f"Total Rows: {len(df)}"
            )
            docs.append(Document(
                page_content=summary,
                metadata={"source": filename, "type": "excel", "sheet": sheet_name, "section": "summary"}
            ))

            # 2. Each row as a standalone descriptive string
            # This makes retrieval much more accurate
            for i, row in df.iterrows():
                row_data = []
                for col in cols:
                    val = str(row[col]).strip()
                    if val and val.lower() != "nan":
                        row_data.append(f"{col}: {val}")
                
                content = f"Sheet: {sheet_name} | Row {i+1}:\n" + "\n".join(row_data)
                docs.append(Document(
                    page_content=content,
                    metadata={"source": filename, "type": "excel", "sheet": sheet_name, "row": i+1}
                ))
        xl.close()
        return docs

    def _load_json(self, path: str, filename: str) -> List[Document]:
        import json
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            docs = []
            
            # If it's a list (e.g., records), each item is a doc
            if isinstance(data, list):
                for i, item in enumerate(data):
                    item_str = json.dumps(item, indent=2)
                    docs.append(Document(
                        page_content=f"JSON entry {i+1} from {filename}:\n{item_str}",
                        metadata={"source": filename}
                    ))
            
            # If it's a dict, split by top-level keys
            elif isinstance(data, dict):
                for k, v in data.items():
                    v_str = json.dumps(v, indent=2)
                    docs.append(Document(
                        page_content=f"JSON data '{k}' in {filename}:\n{v_str}",
                        metadata={"source": filename}
                    ))
            
            # Fallback for simple values
            else:
                docs.append(Document(
                    page_content=f"JSON from {filename}:\n{json.dumps(data)}",
                    metadata={"source": filename}
                ))
            
            return docs
            
        except Exception as e:
            logger.error(f"JSON load error for {filename}: {e}")
            return []

    def _load_xml(self, path: str, filename: str) -> List[Document]:
        from bs4 import BeautifulSoup
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        soup = BeautifulSoup(content, "lxml-xml")
        text = soup.get_text(separator="\n", strip=True)
        return [Document(page_content=text, metadata={"source": filename, "type": "xml"})]

    def _load_html(self, path: str, filename: str) -> List[Document]:
        from bs4 import BeautifulSoup
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        soup = BeautifulSoup(content, "html.parser")
        for tag in soup(["script", "style", "nav", "footer"]):
            tag.decompose()
        text = soup.get_text(separator="\n", strip=True)
        return [Document(page_content=text, metadata={"source": filename, "type": "html"})]

    def _load_markdown(self, path: str, filename: str) -> List[Document]:
        import markdown
        with open(path, "r", encoding="utf-8") as f:
            md_content = f.read()
        html = markdown.markdown(md_content)
        from bs4 import BeautifulSoup
        text = BeautifulSoup(html, "html.parser").get_text(separator="\n", strip=True)
        # Also keep raw markdown for better readability
        combined = f"{md_content}\n\n---\n\n{text}"
        return [Document(page_content=combined, metadata={"source": filename, "type": "markdown"})]

    def _load_yaml(self, path: str, filename: str) -> List[Document]:
        try:
            import yaml
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            content = json.dumps(data, indent=2, default=str)
        except ImportError:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
        return [Document(page_content=content, metadata={"source": filename, "type": "yaml"})]
