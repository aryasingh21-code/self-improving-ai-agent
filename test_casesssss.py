from config import OLLAMA_MODEL, OLLAMA_BASE_URL
from langchain_ollama import ChatOllama

llm = ChatOllama(
    model=OLLAMA_MODEL,
    base_url=OLLAMA_BASE_URL,
)

response = llm.invoke("Hello")

print("CONTENT")
print(response.content)

print("\nUSAGE")
print(response.usage_metadata)

print("\nRESPONSE METADATA")
print(response.response_metadata)