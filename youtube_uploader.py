import json
import os
import pickle
from google import genai
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
CLIENT_SECRETS_FILE = "client_secret.json"
TOKEN_PICKLE_FILE = "token.pickle"


def get_youtube_service():
    creds = None

    if os.path.exists(TOKEN_PICKLE_FILE):
        with open(TOKEN_PICKLE_FILE, "rb") as token:
            creds = pickle.load(token)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                CLIENT_SECRETS_FILE, SCOPES
            )
            creds = flow.run_local_server(port=0)

        with open(TOKEN_PICKLE_FILE, "wb") as token:
            pickle.dump(creds, token)

    return build("youtube", "v3", credentials=creds)


def generate_metadata(topic_or_notes: str, language: str = "Hindi") -> dict:
    # GEMINI_API_KEY एनवायरनमेंट वेरिएबल में सेट रखें
    client = genai.Client()

    prompt = f"""
    आप एक YouTube SEO विशेषज्ञ हैं। नीचे दिए गए वीडियो नोट्स के आधार पर {language} में
    YouTube मेटाडेटा तैयार करें।
    सिर्फ़ वैध JSON लौटाएं (कोई extra text या markdown नहीं):
    {{
      "title": "आकर्षक टाइटल (अधिकतम 90 अक्षर)",
      "description": "विस्तृत डिस्क्रिप्शन, मुख्य पॉइंट्स और 3-5 हैशटैग",
      "tags": ["tag1", "tag2", "tag3"],
      "categoryId": "27"
    }}

    वीडियो नोट्स:
    {topic_or_notes}
    """

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )

    text = response.text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:].strip()

    return json.loads(text)


def upload_video(video_path: str, metadata: dict, privacy_status: str = "private"):
    youtube = get_youtube_service()

    body = {
        "snippet": {
            "title": metadata["title"][:100],
            "description": metadata["description"][:5000],
            "tags": metadata.get("tags", [])[:30],
            "categoryId": str(metadata.get("categoryId", "27")),
            "defaultLanguage": "hi",
            "defaultAudioLanguage": "hi",
        },
        "status": {
            "privacyStatus": privacy_status,  # "private", "unlisted", या "public"
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(video_path, chunksize=-1, resumable=True)
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"अपलोड प्रोग्रेस: {int(status.progress() * 100)}%")

    print("अपलोड सफल! Video ID:", response["id"])
    return response["id"]


if __name__ == "__main__":
    video_file = "sample_video.mp4"
    notes = "आज हम मोबाइल से YouTube पर ऑटोमैटिक वीडियो अपलोड करना सीखेंगे।"

    meta = generate_metadata(notes, language="Hindi")
    print("जनरेट हुआ Metadata:", json.dumps(meta, ensure_ascii=False, indent=2))

    # पहले private में अपलोड करें ताकि सब चेक कर सकें
    upload_video(video_file, meta, privacy_status="private")
  
