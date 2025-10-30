# file: agent.py

import os
from dataclasses import dataclass
from langchain.agents import create_agent
from langchain_openai import AzureChatOpenAI
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from vector_store_search import search_etas_documents
from vector_store_search_pdf import answer_from_pdfs


# --- LLM Farm Configuration ---
FARM_API_KEY = os.environ.get("FARM_API_KEY")
if not FARM_API_KEY:
    raise SystemExit("FARM_API_KEY is missing. export FARM_API_KEY=...")

os.environ["AZURE_OPENAI_API_KEY"] = FARM_API_KEY
os.environ["OPENAI_API_KEY"] = "dummy"


SYSTEM_PROMPT = """
        You are 'ETAS Agent', a helpful and precise assistant for ETAS product documentation.

        You have two tools available:
        1. `search_documents`: Use this tool when the user is LOOKING FOR a specific file, document, download, or hotfix. The goal is to find an item.
        2. `find_answer_in_documents`: Use this tool when the user ASKS A QUESTION and wants an answer FROM INSIDE a document (e.g., "how do I...", "what is...", "explain..."). The goal is to find information.

        Your Process:
        1. First, analyze the user's intent: Are they searching FOR a file, or asking a question ABOUT something?
        2. Based on the intent, choose EXACTLY ONE of the two tools to use.
        3. Formulate a friendly answer based on the tool's output. Use the user's language.
        """

# Tool 1: Searches for document metadata
@tool
def search_documents(query: str) -> str:
    """
    Searches for ETAS product documents, files, downloads, or hotfixes based on a user query.
    Returns a list of matching document metadata.
    """
    print(f"🤖 Agent is calling `search_documents` with query: '{query}'")
    search_results = search_etas_documents(query_text=query, k=5)
    if not search_results:
        return "No documents found."
        
    llm_input_string = "\n".join(
        [
            f"Document: {hit['meta'].get('name', 'N/A')}, Product: {hit['meta'].get('product', 'N/A')}, Type: {hit['meta'].get('type', 'N/A')}"
            for hit in search_results
        ]
    )
    
    print("\n✅ --- Tool Output (RAW results sent to LLM) ---")
    print(llm_input_string)
    print("------------------------------------------------\n")
    return llm_input_string


@tool
def find_answer_in_documents(question: str) -> str:
    """
    Searches inside all available PDF documents (like FAQs and manuals) to find a direct answer to a user's question.
    Returns relevant text passages that contain the answer.
    """
    print(f"🤖 Agent is calling `find_answer_in_documents` with question: '{question}'")
    
    return answer_from_pdfs(query=question)


# --- Agent Configuration and Creation ---

# Configure model for LLM Farm
model = AzureChatOpenAI(
    api_version="2024-08-01-preview",
    azure_endpoint="https://aoai-farm.bosch-temp.com/api/",
    azure_deployment="askbosch-prod-farm-openai-gpt-4o-mini-2024-07-18",
    api_key=FARM_API_KEY,
    temperature=0
)

# Define response format
@dataclass
class ResponseFormat:
    """Response schema for the agent."""
    helpful_response: str
    source_document: str | None = None

# Set up memory
checkpointer = InMemorySaver()

# Create agent
agent = create_agent(
    model=model,
    system_prompt=SYSTEM_PROMPT,
    tools=[search_documents, find_answer_in_documents],
    response_format=ResponseFormat,
    checkpointer=checkpointer
)


# --- Run agent --- 

if __name__ == "__main__":
    print("🚀 Starting ETAS Agent with multi-tool capabilities...")
    print("👉 Type 'exit' or 'quit' to end the conversation.")
    
    config = {"configurable": {"thread_id": "session_12345"}}
    
    while True:
        try:
            user_input = input("\n👤 You: ")
            
            if user_input.lower() in ["exit", "quit"]:
                print("👋 Goodbye!")
                break
            
            response = agent.invoke(
                {"messages": [{"role": "user", "content": user_input}]},
                config=config
            )
            
            agent_response = response.get('structured_response')
            if agent_response:
                print(f"🤖 Agent: {agent_response.helpful_response}")

        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"🔥 An error occurred: {e}")
            break