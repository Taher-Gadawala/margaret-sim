# Margaret: voice roleplay for care training

A web prototype where a care student speaks with "Margaret", a fictional 82-year-old resident
with mild memory loss who is reluctant to have a shower. Built for the GEMINI Education internship assignment.

## What it does
- Voice in, voice out (browser Web Speech API), with a type-instead box as a fallback
- Margaret stays in character, remembers the conversation and has a fixed backstory
- A trust level (0-10) changes how she responds: patient, respectful students can win her over;
  rushed or forceful students make her resist
- If the student seems genuinely distressed, the app steps out of character and directs them to a trainer
- End-of-session feedback on communication, consent and dignity, with scores out of 5

## How it works
- Frontend (static/index.html): speech recognition, speech synthesis, chat log, trust meter, feedback view
- Backend (app.py, Flask): sends the conversation and current trust level to Gemini and gets structured
  JSON back: Margaret's reply, the student's tone, a trust change and a distress flag
- The model labels tone and distress; the code does the trust maths and decides when to break character,
  so behaviour stays predictable
- Automatic fallback across several Gemini models if one is busy or over its free-tier quota

## Run it locally
1. python -m venv .venv, then activate it
2. pip install -r requirements.txt
3. Copy .env.example to .env and add your Gemini API key
4. python app.py
5. Open http://127.0.0.1:5000 in Chrome and allow the microphone

All characters and data are fictional. No real student or resident data is used.