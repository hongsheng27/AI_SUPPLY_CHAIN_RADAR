from anthropic import Anthropic
from dotenv import load_dotenv
import os

load_dotenv()
client = Anthropic()

our_first_message = client.messages.create(
    model="claude-haiku-4-5",
    max_tokens = 1000,
    messages = [
        {
            "role": "user",
            "content": "Hi there! Please write me a haiku about a pet chicken"
        }
    ]
)
print(our_first_message)