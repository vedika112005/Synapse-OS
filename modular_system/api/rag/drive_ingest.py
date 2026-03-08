import os
import re
import datetime
import uuid
import io
from typing import List, Dict, Any, Optional

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

from langchain_text_splitters import RecursiveCharacterTextSplitter
import pypdf
import docx

from synapse_api.db.chroma_client import upsert_document_chunks


DATE_PATTERNS = [
    r"Effective\s+([A-Z][a-z]+)\s+(\d{4})",
    r"Updated\s+([A-Z][a-z]+)\s+(\d{4})",
    r"Valid\s+from\s+([A-Z][a-z]+)\s+(\d{4})"
]


def extract_effective_date(text: str) -> Optional[str]:
    """Extract effective date from document text."""
    for pattern in DATE_PATTERNS:

        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            month_str, year_str = match.groups()

            try:
                date_obj = datetime.datetime.strptime(
                    f"{month_str} 1, {year_str}",
                    "%B 1, %Y"
                )

                return date_obj.isoformat()

            except ValueError:
                continue

    return None


def infer_document_type(file_name: str, text: Optional[str] = None) -> str:
    """
    Infer document type from filename and content.
    Prioritizes specific keywords like 'HR', 'Finance', etc.
    """
    name = file_name.lower()
    content = text.lower() if text else ""
    
    # ── HR POLICIES ──
    hr_keywords = ["hr ", "human resource", "payroll", "leave policy", "onboarding", "recruitment", "employee benefits"]
    if any(k in name for k in hr_keywords) or any(k in content for k in hr_keywords):
        return "hr_policy"

    # ── FINANCE POLICIES ──
    finance_keywords = ["finance", "budget", "reimbursement", "expense", "tax", "audit", "billing"]
    if any(k in name for k in finance_keywords) or any(k in content for k in finance_keywords):
        return "finance_policy"

    # ── LEGAL / CONTRACTS ──
    if "contract" in name or "agreement" in name or "legal" in name or "terms of service" in content:
        return "contract"

    # ── GENERAL POLICIES ──
    if "policy" in name or "conduct" in name or "handbook" in content:
        return "policy"

    # ── MEETINGS ──
    if "meeting" in name or "transcript" in name or "minutes" in name:
        return "meeting_transcript"

    # ── TECHNICAL DOCS ──
    tech_keywords = ["architecture", "api", "technical", "engineering", "deployment", "readme"]
    if any(k in name for k in tech_keywords) or any(k in content for k in tech_keywords):
        return "technical_doc"

    # ── OTHER ──
    if "email" in name:
        return "email"
    if "memo" in name:
        return "memo"

    return "guideline"


class DriveIngestor:

    def __init__(self, service_account_path: str):

        self.creds = service_account.Credentials.from_service_account_file(
            service_account_path,
            scopes=["https://www.googleapis.com/auth/drive.readonly"]
        )

        self.service = build("drive", "v3", credentials=self.creds)

        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200
        )

    def crawl_folder(self, folder_id: str) -> List[Dict[str, Any]]:
        """Recursively crawl a Google Drive folder."""

        results = []
        page_token = None

        query = f"'{folder_id}' in parents and trashed = false"

        while True:

            response = self.service.files().list(
                q=query,
                spaces="drive",
                fields="nextPageToken, files(id, name, mimeType, webViewLink, modifiedTime)",
                pageToken=page_token
            ).execute()

            for file in response.get("files", []):

                if file["mimeType"] == "application/vnd.google-apps.folder":

                    results.extend(self.crawl_folder(file["id"]))

                else:
                    results.append(file)

            page_token = response.get("nextPageToken")

            if not page_token:
                break

        return results

    def extract_text(self, file_id: str, mime_type: str) -> str:
        """Download and safely extract text."""

        try:

            request = self.service.files().get_media(fileId=file_id)

            fh = io.BytesIO()

            downloader = MediaIoBaseDownload(fh, request)

            done = False

            while not done:
                status, done = downloader.next_chunk()

            fh.seek(0)

            # TEXT FILE
            if mime_type == "text/plain":
                return fh.read().decode("utf-8", errors="ignore")

            # PDF FILE
            if mime_type == "application/pdf":

                reader = pypdf.PdfReader(fh)

                pages_text = []

                for page in reader.pages:

                    text = page.extract_text()

                    if text:
                        pages_text.append(text)

                return "\n".join(pages_text)

            # DOCX FILE
            if mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":

                doc = docx.Document(fh)

                return "\n".join(
                    [p.text for p in doc.paragraphs if p.text]
                )

        except Exception as e:

            print(f"⚠ Extraction error for file {file_id}: {e}")
            return ""

        return ""

    def ingest_file(self, file_metadata: Dict[str, Any], role_required: str = "user"):

        file_id = file_metadata["id"]
        file_name = file_metadata["name"]
        mime_type = file_metadata["mimeType"]

        supported = [
            "text/plain",
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ]

        if mime_type not in supported:
            print(f"⚠ Skipping unsupported file: {file_name}")
            return []

        text = self.extract_text(file_id, mime_type)

        if not text or not text.strip():
            print(f"⚠ Skipping empty document: {file_name}")
            return []

        last_modified_utc = file_metadata["modifiedTime"]

        effective_date = extract_effective_date(text)

        timestamp_resolved = effective_date if effective_date else last_modified_utc

        document_type = infer_document_type(file_name, text)

        chunks = self.text_splitter.split_text(text)

        prepared_chunks = []

        for idx, chunk in enumerate(chunks):

            contextual_chunk = f"""
Document: {file_name}
Document Type: {document_type}
Last Updated: {timestamp_resolved}
Chunk: {idx + 1}

{chunk}
"""

            prepared_chunks.append({

                "id": str(uuid.uuid4()),

                "content": contextual_chunk,

                "metadata": {

                    "document_id": file_id,
                    "file_name": file_name,
                    "drive_link": file_metadata.get("webViewLink", ""),
                    "role_required": role_required,
                    "last_modified_utc": last_modified_utc,
                    "effective_date": effective_date,
                    "timestamp_resolved": timestamp_resolved,
                    "document_type": document_type,
                    "chunk_number": idx + 1

                }

            })

        return prepared_chunks

    def ingest_drive_folder(self, folder_id: str):

        print("[DRIVE] Crawling Google Drive...")

        files = self.crawl_folder(folder_id)

        print(f"[DRIVE] Found {len(files)} files")

        all_chunks = []

        for file in files:

            print(f"[DRIVE] Processing: {file['name']}")

            try:
                chunks = self.ingest_file(file)
                all_chunks.extend(chunks)

            except Exception as e:
                print(f"[WARN] Failed processing {file['name']}: {e}")

        if all_chunks:

            print(f"[DRIVE] Storing {len(all_chunks)} chunks into ChromaDB")

            documents = [c["content"] for c in all_chunks]
            metadatas = [c["metadata"] for c in all_chunks]

            upsert_document_chunks(documents, metadatas)

        print("[OK] Ingestion complete")

        return {
            "files_processed": len(files),
            "chunks_stored": len(all_chunks)
        }


class DriveUploader:
    """
    Upload files to Google Drive.
    Used when admin uploads a document — it gets stored both in ChromaDB AND Google Drive.
    """

    def __init__(self, service_account_path: str):
        from googleapiclient.http import MediaFileUpload, MediaIoBaseUpload

        self.creds = service_account.Credentials.from_service_account_file(
            service_account_path,
            scopes=["https://www.googleapis.com/auth/drive"]  # Full drive access for upload
        )
        self.service = build("drive", "v3", credentials=self.creds)

    def upload_file(self, file_path: str, file_name: str, folder_id: str, mime_type: str = None) -> dict:
        """
        Upload a file to a specific Google Drive folder.
        Supports both Shared Drives and regular Drive folders.
        """
        from googleapiclient.http import MediaFileUpload

        if not mime_type:
            ext = os.path.splitext(file_name)[1].lower()
            mime_map = {
                ".pdf": "application/pdf",
                ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ".txt": "text/plain",
                ".doc": "application/msword",
                ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            }
            mime_type = mime_map.get(ext, "application/octet-stream")

        file_metadata = {
            "name": file_name,
            "parents": [folder_id],
        }
        media = MediaFileUpload(file_path, mimetype=mime_type, resumable=True)

        # Try with Shared Drive support first (supports service account uploads)
        try:
            uploaded_file = self.service.files().create(
                body=file_metadata,
                media_body=media,
                fields="id, name, webViewLink",
                supportsAllDrives=True,
            ).execute()
        except Exception as e:
            error_str = str(e)
            if "storageQuotaExceeded" in error_str:
                # Service accounts can't own files — try impersonation
                print("[DRIVE] Storage quota issue - attempting with delegation...")
                # Re-create service with impersonation
                admin_email = os.getenv("ADMIN_NOTIFICATION_EMAIL", "")
                if admin_email:
                    try:
                        delegated_creds = self.creds.with_subject(admin_email)
                        delegated_service = build("drive", "v3", credentials=delegated_creds)
                        media = MediaFileUpload(file_path, mimetype=mime_type, resumable=True)
                        uploaded_file = delegated_service.files().create(
                            body=file_metadata,
                            media_body=media,
                            fields="id, name, webViewLink",
                            supportsAllDrives=True,
                        ).execute()
                    except Exception as e2:
                        print(f"[WARN] Delegation failed too: {e2}")
                        raise e  # Re-raise original
                else:
                    raise
            else:
                raise

        print(f"[DRIVE-UPLOAD] '{file_name}' uploaded to Drive (ID: {uploaded_file.get('id')})")

        return {
            "id": uploaded_file.get("id"),
            "name": uploaded_file.get("name"),
            "webViewLink": uploaded_file.get("webViewLink", ""),
        }


    def upload_bytes(self, file_bytes: bytes, file_name: str, folder_id: str, mime_type: str = None) -> dict:
        """
        Upload a file from bytes to a specific Google Drive folder.
        """
        from googleapiclient.http import MediaIoBaseUpload

        if not mime_type:
            ext = os.path.splitext(file_name)[1].lower()
            mime_map = {
                ".pdf": "application/pdf",
                ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ".txt": "text/plain",
            }
            mime_type = mime_map.get(ext, "application/octet-stream")

        file_metadata = {
            "name": file_name,
            "parents": [folder_id],
        }
        media = MediaIoBaseUpload(io.BytesIO(file_bytes), mimetype=mime_type, resumable=True)

        uploaded_file = self.service.files().create(
            body=file_metadata,
            media_body=media,
            fields="id, name, webViewLink"
        ).execute()

        print(f"[DRIVE-UPLOAD] '{file_name}' uploaded to Drive (ID: {uploaded_file.get('id')})")

        return {
            "id": uploaded_file.get("id"),
            "name": uploaded_file.get("name"),
            "webViewLink": uploaded_file.get("webViewLink", ""),
        }
