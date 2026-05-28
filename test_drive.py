import os
import sys

# Ensure backend source is in python path
sys.path.append(os.path.join(os.getcwd(), "apps", "api", "src"))

from synapse_api.rag.drive_ingest import DriveIngestor


def test_ingestion(folder_id: str, creds_path: str = "service_account.json"):

    print("\n🔍 SynapseOS Google Drive Ingestion Test\n")

    # Check credentials file
    if not os.path.exists(creds_path):
        print(f"❌ ERROR: {creds_path} not found.")
        print("Place your Google Service Account key in the project root and name it 'service_account.json'.")
        return

    try:
        print(f"🚀 Starting test ingestion for folder: {folder_id}\n")

        ingestor = DriveIngestor(creds_path)

        result = ingestor.ingest_drive_folder(folder_id)

        print("\n🎉 Ingestion Completed Successfully!\n")

        print(f"📁 Files processed : {result['files_processed']}")
        print(f"📦 Chunks stored   : {result['chunks_stored']}")

        if result["chunks_stored"] == 0:
            print("\n⚠ WARNING: No chunks were stored.")
            print("Possible reasons:")
            print("- Files contain only images")
            print("- Unsupported document types")
            print("- Text extraction failed")

    except Exception as e:

        print("\n❌ Ingestion failed!\n")
        print(f"Error details: {str(e)}")
        print("\nPossible causes:")
        print("- Drive folder not shared with service account")
        print("- Invalid folder ID")
        print("- Unsupported file type")
        print("- PDF has no extractable text")


if __name__ == "__main__":

    print("📂 Google Drive Folder Ingestion\n")

    folder_id = input("Enter your Google Drive Folder ID: ").strip()

    if not folder_id:
        print("❌ Folder ID is required.")
    else:
        test_ingestion(folder_id)