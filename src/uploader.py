"""YouTube Data API v3 upload (Shorts) with OAuth installed-app flow.

First run opens a browser for consent and writes token.json.
Subsequent runs reuse / refresh the cached token silently.
"""
from __future__ import annotations
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

import config

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def _get_credentials() -> Credentials:
    token_path = Path(config.YT_TOKEN_FILE)
    secret_path = Path(config.YT_CLIENT_SECRET)
    creds: Credentials | None = None

    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        if not secret_path.exists():
            raise FileNotFoundError(
                f"OAuth client secret not found at {secret_path}. "
                "Download it from Google Cloud Console (Credentials -> OAuth client ID)."
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(secret_path), SCOPES)
        creds = flow.run_local_server(port=0)

    token_path.write_text(creds.to_json(), encoding="utf-8")
    return creds


def upload(
    video_path: Path,
    title: str,
    description: str,
    tags: list[str] | None = None,
    privacy: str | None = None,
    category_id: str = "28",  # Science & Technology
) -> str:
    privacy = privacy or config.YT_PRIVACY
    if privacy not in {"public", "unlisted", "private"}:
        raise ValueError(f"invalid privacy: {privacy}")
    if not video_path.exists():
        raise FileNotFoundError(video_path)

    creds = _get_credentials()
    youtube = build("youtube", "v3", credentials=creds)

    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:4900],
            "tags": (tags or [])[:15],
            "categoryId": category_id,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True, chunksize=4 * 1024 * 1024)
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = req.next_chunk()
        if status:
            pct = int(status.progress() * 100)
            print(f"  upload {pct}%")

    video_id = response["id"]
    return f"https://www.youtube.com/watch?v={video_id}"


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--title", required=True)
    ap.add_argument("--description", default="")
    ap.add_argument("--tags", default="")
    ap.add_argument("--privacy", default=None, choices=["public", "unlisted", "private"])
    args = ap.parse_args()
    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    url = upload(Path(args.video), args.title, args.description, tags, args.privacy)
    print(url)
