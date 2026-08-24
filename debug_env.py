import os
from dotenv import load_dotenv

print("🔍 Debugging .env file...")

# Try to load .env
loaded = load_dotenv()
print(f"load_dotenv() returned: {loaded}")

# Check current directory
print(f"Current directory: {os.getcwd()}")

# List files in current directory
print(f"Files here: {[f for f in os.listdir('.') if f.startswith('.env')]}")

# Try to read .env manually
try:
    with open('.env', 'r') as f:
        content = f.read()
        print(f"\n.env content (first 200 chars):")
        print(content[:200])
except FileNotFoundError:
    print("\n❌ .env file NOT FOUND in current directory!")

# Check environment variables
print(f"\nGROQ_API_KEY from os.getenv: {'FOUND!' if os.getenv('GROQ_API_KEY') else 'NOT FOUND'}")
print(f"NEWS_API_KEY from os.getenv: {'FOUND!' if os.getenv('NEWS_API_KEY') else 'NOT FOUND'}")
