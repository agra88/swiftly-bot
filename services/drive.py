"""
Google Drive integration.
Uses a Service Account — no OAuth flow needed.
The service account must be given viewer access to the root Swiftly folder.
"""

import io
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
from google.oauth2 import service_account
from config import GOOGLE_SERVICE_ACCOUNT_JSON, GOOGLE_DRIVE_ROOT_FOLDER_ID

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]


def _get_service():
    creds = service_account.Credentials.from_service_account_file(
        GOOGLE_SERVICE_ACCOUNT_JSON, scopes=SCOPES
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def list_client_folders() -> list[dict]:
    """List all subfolders in the root Swiftly Drive folder."""
    service = _get_service()
    result = service.files().list(
        q=f"'{GOOGLE_DRIVE_ROOT_FOLDER_ID}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false",
        fields="files(id, name)",
        orderBy="name"
    ).execute()
    return result.get("files", [])


def list_files_in_folder(folder_id: str) -> list[dict]:
    """List all files in a client folder (non-recursive)."""
    service = _get_service()
    result = service.files().list(
        q=f"'{folder_id}' in parents and mimeType!='application/vnd.google-apps.folder' and trashed=false",
        fields="files(id, name, mimeType, size, modifiedTime)",
        orderBy="name"
    ).execute()
    return result.get("files", [])


def list_all_files_recursive(folder_id: str) -> list[dict]:
    """List all files in a client folder and all subfolders."""
    service = _get_service()
    all_files = []

    def _recurse(fid: str):
        # Get files in this folder
        res = service.files().list(
            q=f"'{fid}' in parents and mimeType!='application/vnd.google-apps.folder' and trashed=false",
            fields="files(id, name, mimeType, size, modifiedTime)"
        ).execute()
        all_files.extend(res.get("files", []))
        # Get subfolders
        sub = service.files().list(
            q=f"'{fid}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false",
            fields="files(id, name)"
        ).execute()
        for folder in sub.get("files", []):
            _recurse(folder["id"])

    _recurse(folder_id)
    return all_files


def download_file(file_id: str) -> bytes:
    """Download a file from Drive and return its bytes."""
    service = _get_service()
    request = service.files().get_media(fileId=file_id)
    buffer = io.BytesIO()
    downloader = MediaIoBaseDownload(buffer, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    return buffer.getvalue()


def get_file_metadata(file_id: str) -> dict:
    service = _get_service()
    return service.files().get(
        fileId=file_id,
        fields="id, name, mimeType, size, modifiedTime"
    ).execute()


def get_direct_link(file_id: str) -> str:
    """Generate a direct Google Drive view link."""
    return f"https://drive.google.com/file/d/{file_id}/view"
