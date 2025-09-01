import os, json, re
from openai import OpenAI

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# We ask for strict JSON to make saving to DB easy
SYSTEM_PROMPT = (
    "You are a helpful cooking assistant. "
    "When given a list of ingredients, produce EXACTLY 3 simple recipe ideas. "
    "Return strict JSON: {\"recipes\":[{\"title\":\"...\",\"ingredients\":[\"...\"],\"instructions\":[\"step 1\", \"step 2\", ...]} ... ]}"
)

def suggest_recipes(ingredients_text: str) -> dict:
    # You can pick any capable text model; gpt-4o-mini is cost-effective
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Ingredients: {ingredients_text}. Keep it simple and Nigerian-friendly where possible."}
        ],
        temperature=0.4,
        response_format={"type": "json_object"}  # ask SDK to coerce JSON output
    )
    content = resp.choices[0].message.content
    try:
        data = json.loads(content)
        assert "recipes" in data and isinstance(data["recipes"], list)
        return data
    except Exception:
        # last-resort cleanup if model returns extra text
        content = re.sub(r"^[^{]*", "", content, flags=re.S)
        content = re.sub(r"[^}]*$", "}", content, flags=re.S)
        return json.loads(content)
