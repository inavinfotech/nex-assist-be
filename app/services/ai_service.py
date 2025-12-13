from openai import OpenAI
from typing import List
import os

api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    raise RuntimeError("OPENAI_API_KEY not set in environment")

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def generate_ai_reply(
    system_prompt: str,
    messages: List[dict]
) -> str:
    response = client.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[
            {"role": "system", "content": system_prompt},
            *messages
        ],
        max_tokens=300,
        temperature=0.4
    )

    return response.choices[0].message.content
