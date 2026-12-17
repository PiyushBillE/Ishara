"""T3: list the ISLRTC Google Drive folder tree (METADATA ONLY, never downloads file contents).

Drive API v3 files.list with GDRIVE_API_KEY (sent in a header, so it never appears in URLs or errors).
Recurses into every subfolder, follows nextPageToken.
Writes data/raw/drive_files.csv: collection, folder_path, file_id, file_name, size_mb
Prints only counts per collection and 5 sample rows.
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from ishara import config  # noqa: E402

ROOT_FOLDER = "1U-Pr4r1-cupgNOOq9NH_uTsQnPSVEKco"
FOLDER_MIME = "application/vnd.google-apps.folder"
URL = "https://www.googleapis.com/drive/v3/files"
OUT = config.RAW_DIR / "drive_files.csv"


def list_children(folder_id: str, key: str) -> list[dict]:
    items, token = [], None
    while True:
        params = {
            "q": f"'{folder_id}' in parents and trashed = false",
            "pageSize": 1000,
            "fields": "files(id,name,size,mimeType),nextPageToken",
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
        }
        if token:
            params["pageToken"] = token
        for attempt in range(5):
            try:
                r = requests.get(URL, params=params, headers={"X-Goog-Api-Key": key}, timeout=60)
            except requests.RequestException as e:
                err = type(e).__name__
            else:
                if r.status_code == 200:
                    break
                err = f"HTTP {r.status_code}"
                if r.status_code not in (403, 429) and r.status_code < 500:
                    raise SystemExit(f"Drive API error {err} for folder {folder_id}")
            time.sleep(2 ** attempt)
        else:
            raise SystemExit(f"Drive API kept failing ({err}) for folder {folder_id}")
        data = r.json()
        items += data.get("files", [])
        token = data.get("nextPageToken")
        if not token:
            return items


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env")
    key = os.getenv("GDRIVE_API_KEY", "").strip()
    if not key:
        raise SystemExit("GDRIVE_API_KEY missing in .env")

    rows = []
    # frontier entries: (folder_id, collection, folder_path)
    frontier = [(ROOT_FOLDER, "", "")]
    n_folders = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        while frontier:
            results = list(pool.map(lambda f: list_children(f[0], key), frontier))
            nxt = []
            for (fid, coll, path), children in zip(frontier, results):
                n_folders += 1
                for c in children:
                    if c["mimeType"] == FOLDER_MIME:
                        name = c["name"].strip()
                        sub = f"{path}/{name}" if path else name
                        nxt.append((c["id"], coll or name, sub))
                    else:
                        rows.append({
                            "collection": coll or "(root)",
                            "folder_path": path or "(root)",
                            "file_id": c["id"],
                            "file_name": c["name"],
                            "size_mb": round(int(c.get("size", 0)) / 1e6, 2),
                        })
            frontier = nxt
            print(f"  scanned {n_folders} folders, {len(rows)} files so far")

    df = pd.DataFrame(rows, columns=["collection", "folder_path", "file_id", "file_name", "size_mb"])
    df = df.sort_values(["collection", "folder_path", "file_name"]).reset_index(drop=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False, encoding="utf-8")

    print(f"\nWrote {OUT.relative_to(ROOT)}: {len(df)} files in {n_folders} folders, "
          f"{df.size_mb.sum() / 1000:.1f} GB total")
    ext = df.file_name.str.extract(r"\.([A-Za-z0-9]+)$")[0].str.lower().fillna("(none)")
    print("Extensions:", ext.value_counts().head(6).to_dict())
    print("\nFiles per collection:")
    print(df.groupby("collection").agg(files=("file_id", "size"), gb=("size_mb", lambda s: round(s.sum() / 1000, 1)),
                                       subfolders=("folder_path", "nunique")).to_string())
    print("\n5 sample rows:")
    print(df.sample(5, random_state=1).to_string(index=False))


if __name__ == "__main__":
    main()
