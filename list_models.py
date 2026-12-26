from dotenv import load_dotenv
from google import genai

load_dotenv()                 # reads GEMINI_API_KEY from .env
client = genai.Client()       # picks up the key automatically

for m in client.models.list():
    if "generateContent" in m.supported_actions:
        print(m.name)