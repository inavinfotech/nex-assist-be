from openai import OpenAI, APIConnectionError, RateLimitError
import os
from app.utils.logger import get_logger

logger = get_logger("nexassist.ai")

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def generate_ai_reply(system_prompt, messages):
    try:
        response = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                *messages
            ],
            temperature=0,
            max_tokens=150,
            timeout=15,
        )

        return response.choices[0].message.content.strip()

    except APIConnectionError:
        return (
            "I'm having trouble connecting right now. "
            "Please try again in a moment."
        )

    except RateLimitError:
        return (
            "I'm receiving too many requests at the moment. "
            "Please wait a bit and try again."
        )

    except Exception as e:
        logger.error(f"AI generation error: {e}")
        return (
            "Something went wrong while processing your request. "
            "Please try again."
        )