"""Publish staged covers through gh and sync the local backend when configured."""
import base64
import json
import os
import subprocess
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
REPOSITORIES = (
    "sql-data-warehouse-project", "smartCity_etlPipeline",
    "givenchy-anaplan-epm-case-study", "BidConnect", "camunda-bpmn-quote-automation",
    "moroccan-real-estate-avm", "hotel-cancellation-glm-r",
)


def read_file(path):
    response = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if response.returncode == 0:
        return json.loads(response.stdout)
    if "HTTP 404" not in response.stderr:
        raise SystemExit(f"Could not inspect {path}: {response.stderr}")
    return None


def write_file(path, data, message, current=None):
    if current is None:
        current = read_file(path)
    payload = {"message": message, "content": base64.b64encode(data).decode()}
    if current:
        if base64.b64decode(current.get("content", "")) == data:
            return
        payload["sha"] = current["sha"]
    subprocess.run(
        ["gh", "api", "--method", "PUT", path, "--input", "-", "--jq", ".commit.sha"],
        input=json.dumps(payload), text=True, check=True,
    )


def main():
    token = os.environ["ADMIN_SYNC_TOKEN"]
    backend_url = os.environ.get("BACKEND_URL", "http://localhost:8000").rstrip("/")
    covers = {}
    for repo in REPOSITORIES:
        candidates = [
            ROOT / "cover-staging" / f"{repo}.{ext}" for ext in ("webp", "png", "jpg")
        ]
        files = [path for path in candidates if path.is_file()]
        if len(files) > 1:
            raise SystemExit(f"Keep one staged cover for {repo}")
        if files:
            covers[repo] = files[0]
    if not covers:
        raise SystemExit("No staged covers")

    for repo, cover in covers.items():
        contents = f"repos/HamzaAderdour/{repo}/contents"
        cover_path = f"assets/cover{cover.suffix}"
        write_file(f"{contents}/{cover_path}", cover.read_bytes(), "Update portfolio cover")
        manifest_path = f"{contents}/portfolio.json"
        current = read_file(manifest_path)
        if current is None:
            raise SystemExit(f"Missing portfolio.json for {repo}")
        manifest = json.loads(base64.b64decode(current["content"]))
        if manifest.get("cover_image") != cover_path:
            manifest["cover_image"] = cover_path
            document = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
            write_file(manifest_path, document.encode(), "Select portfolio cover", current)
    request = Request(f"{backend_url}/admin/sync-github", method="POST",
                      headers={"X-Admin-Token": token})
    with urlopen(request, timeout=180) as response:
        print(response.read().decode())


if __name__ == "__main__":
    main()
