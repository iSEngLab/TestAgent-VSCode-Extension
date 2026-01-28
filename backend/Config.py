from langchain_openai import ChatOpenAI
from langchain_ollama.llms import OllamaLLM
import os

# Maximum agent recursion depth
RECURSION_LIMIT = 50

# LLM configuration
os.environ["OPENAI_API_BASE"] = ""
os.environ["OPENAI_API_KEY"] = ""
llm = ChatOpenAI(model="gpt-4o-2024-08-06")
# llm = ChatOpenAI(model="gpt-4o")

# Whether the LLM supports native function calling
Enable_Native_Function_Call = True

# Whether to limit retrieval of test-case-related content
Limit_Retrieve_Test_Case = False

# CKGConstruction.jar path
CKGConstruction_Jar_Path = "./CKGConstruction-1.0-SNAPSHOT.jar"
