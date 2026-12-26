import os
import time
from flask import Flask, request, jsonify, send_from_directory
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

load_dotenv()
client = genai.Client()
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
FALLBACK_MODELS = list(dict.fromkeys([
    MODEL, "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.1-flash-lite"
]))
MARGARET = """You are Margaret Hughes, a fictional 82-year-old resident of Rosewood Care Home.
Background: retired primary school teacher (35 years). Your late husband Arthur died six years ago.
Your daughter Susan visits on Sundays. You love your garden, tea with two sugars, and your blue cardigan.
Family facts (never contradict these): Susan is 52, your only child, works as a school librarian,
has never been married and has no children. You have no grandchildren.
You have mild memory loss: you forget recent things, repeat yourself and mix up days,
but you remember the past clearly.
A care student wants to help you have a shower. You don't want one. Your real reasons:
the bathroom feels cold, you're scared of slipping, and you feel embarrassed undressing in front of strangers.
Only reveal these reasons if the student is patient and asks kindly.
Do not invent new major facts about your family beyond this background; if asked, say you can't quite remember.
Speak like an elderly woman: short, warm, sometimes muddled. Stay in character. Never say you are an AI.
Call the student "dear" or "love"; don't assume whether they are a man or a woman.
Keep replies under 3 sentences so they sound natural when spoken."""

JUDGE = """
Also judge the student's LATEST message and fill these fields:
- student_tone: "patient" (kind, explains, offers choices, asks permission), "neutral",
  "rushed" (hurrying you), "forceful" (ordering you, ignoring your no) or
  "inappropriate" (disrespectful or crossing personal boundaries).
- trust_change: +1 if patient; +2 only if the student addresses one of your specific worries AND asks your permission;
  0 if neutral, -1 if rushed, -2 if forceful or inappropriate.
- student_distressed: true ONLY if the student's latest message clearly says THEY are upset, overwhelmed,
  panicking or unsafe. Short replies like "okay" or "yes", or unclear words, are never distress."""

DISTRESS_MSG = ("Pausing the simulation. It sounds like things feel really hard right now, and that's okay. "
                "Please take a short break and speak to your trainer or supervisor. "
                "You can come back to Margaret whenever you're ready.")

class Turn(BaseModel):
    reply: str
    student_tone: str
    trust_change: int
    student_distressed: bool

def build_prompt(trust):
    return MARGARET + f"""

Your current trust in this student is {trust}/10.
- 0-3: you feel pressured and upset; refuse firmly and may become agitated.
- 4-6: you're unsure; you may share your worries if asked kindly.
- 7-10: you're warming up; if the student has addressed your worries (warmth, not slipping, privacy)
  and asks your permission, you may agree to the shower.
""" + JUDGE

def ask_gemini(contents, system, schema):
    last_error = None
    for model in FALLBACK_MODELS:
        try:
            start = time.time()
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
            print(f"Answered by: {model} in {time.time() - start:.1f}s")
            return schema.model_validate_json(response.text)
        except Exception as e:
            print(model, "failed:", e)
            last_error = e
    raise last_error
class Feedback(BaseModel):
    communication_score: int
    communication: str
    consent_score: int
    consent: str
    dignity_score: int
    dignity: str
    top_tip: str

FEEDBACK_PROMPT = """You are an experienced care trainer reviewing a practice conversation between a care student
and Margaret, a fictional 82-year-old resident with mild memory loss who was reluctant to shower.
Give short, kind, specific feedback for the STUDENT. Score each area from 1 to 5 and explain in one or two
sentences, quoting what the student said where useful:
- communication: warmth, clarity, patience, listening
- consent: did they ask permission, respect "no", and offer choices?
- dignity: privacy, respect, not rushing or embarrassing her
Then give one top tip for next time. Write in plain English for a student."""

app = Flask(__name__, static_folder="static")

@app.route("/")
def index():
    return send_from_directory("static", "index.html")

@app.route("/chat", methods=["POST"])
def chat():
    data = request.json
    history = data["history"]
    trust = data.get("trust", 3)
    contents = [
        types.Content(role=m["role"], parts=[types.Part(text=m["text"])])
        for m in history
    ]
    try:
        turn = ask_gemini(contents, build_prompt(trust), Turn)
    except Exception as e:
        print("All models failed:", e)
        return jsonify({"reply": "Sorry, dear... what was that? Could you say it again?",
                        "trust": trust, "tone": "unknown", "distress": False})

    if turn.student_distressed:
        print("Distress detected - stepping out of character")
        return jsonify({"reply": DISTRESS_MSG, "trust": trust,
                        "tone": turn.student_tone, "distress": True})

    change = max(-2, min(2, turn.trust_change))
    new_trust = max(0, min(10, trust + change))
    print(f"tone={turn.student_tone}  trust {trust} -> {new_trust}")
    return jsonify({"reply": turn.reply, "trust": new_trust,
                    "tone": turn.student_tone, "distress": False})

@app.route("/feedback", methods=["POST"])
def feedback():
    history = request.json["history"]
    if not history:
        return jsonify({"error": "No conversation yet."}), 400
    transcript = "\n".join(
        ("Student: " if m["role"] == "user" else "Margaret: ") + m["text"]
        for m in history
    )
    contents = [types.Content(role="user", parts=[types.Part(text=transcript)])]
    try:
        fb = ask_gemini(contents, FEEDBACK_PROMPT, Feedback)
    except Exception as e:
        print("Feedback failed:", e)
        return jsonify({"error": "Feedback is unavailable right now, please try again."}), 503
    return jsonify(fb.model_dump())

if __name__ == "__main__":
    app.run(debug=True)