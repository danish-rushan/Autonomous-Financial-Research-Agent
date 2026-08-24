import os
from dotenv import load_dotenv
from groq import Groq

# Load API keys from .env file
load_dotenv()

# Get the key
api_key = os.getenv("GROQ_API_KEY")
print(f"API Key found: {'Yes! (starts with ' + api_key[:10] + '...)' if api_key else 'NO - check your .env file!'}")

# Test the connection
client = Groq(api_key=api_key)

response = client.chat.completions.create(
    model="llama-3.1-8b-instant",  # UPDATED: New model name!
    messages=[
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Say hello to Danish and confirm the API is working!"}
    ]
)

print("\n🎉 LLM Response:")
print(response.choices[0].message.content)
