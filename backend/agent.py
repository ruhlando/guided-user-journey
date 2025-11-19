# file: agent.py

from dataclasses import dataclass
import os

# LangChain Imports
from langchain.agents import create_agent
from langchain_openai import AzureChatOpenAI
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

# --- Imports from our local files ---
from vector_store_search import search_etas_documents
from vector_store_search_pdf import answer_from_pdfs

# --- Import Constants ---
from constants import SYSTEM_PROMPT, FARM_API_KEY


# --- LLM Farm Configuration ---
if not FARM_API_KEY:
    raise SystemExit("FARM_API_KEY is missing. export FARM_API_KEY=...")

os.environ["AZURE_OPENAI_API_KEY"] = FARM_API_KEY
os.environ["OPENAI_API_KEY"] = "dummy"

# ==========================

# Tool 1: Searches for document metadata
@tool
def search_documents(query: str) -> str:
    """
    Searches for ETAS product documents, files, downloads, or hotfixes based on a user query.
    Returns a list of matching document metadata.
    """
    print(f"🤖 Agent is calling `search_documents` with query: '{query}'")
    try:
        search_results = search_etas_documents(query_text=query, k=5)
        if not search_results:
            return "No documents found."
            
        llm_input_string = "\n".join(
            [
                f"Document: {hit['meta'].get('name', 'N/A')}, Product: {hit['meta'].get('product', 'N/A')}, Type: {hit['meta'].get('type', 'N/A')}, Download URL: {hit['download_url']}"
                for hit in search_results
            ]
        )
        
        print("\n✅ --- Tool Output (RAW results sent to LLM) ---")
        print(llm_input_string)
        print("------------------------------------------------\n")
        return llm_input_string
    except Exception as e:
        print(f"🔥 Tool Error in `search_documents`: {e}")
        
        # Give the agent a clear error message instead of failing silently
        # The agent will then present this message to the user
        return f"Error during document search: The search could not be performed. Reason: {e}"


@tool
def find_answer_in_documents(question: str) -> str:
    """
    Searches inside all available PDF documents (like FAQs and manuals) to find a direct answer to a user's question.
    Returns relevant text passages that contain the answer.
    """
    print(f"🤖 Agent is calling `find_answer_in_documents` with question: '{question}'")
    
    try:
        return answer_from_pdfs(query=question)
    except Exception as e:
        print(f"🔥 Tool Error in `find_answer_in_documents`: {e}")
        
        # Give the agent a clear error message instead of failing silently
        # The agent will then present this message to the user
        return f"Error during document search: The search could not be performed. Reason: {e}"

# Define response format
@dataclass
class ResponseFormat:
    """Response schema for the agent."""
    helpful_response: str
    source_document: str | None = None


def create_etas_agent():
    """Creates and returns a configured ETAS Agent instance."""
    
    # Configure model for LLM Farm
    model = AzureChatOpenAI(
        api_version="2024-08-01-preview",
        azure_endpoint="https://aoai-farm.bosch-temp.com/api/",
        azure_deployment="askbosch-prod-farm-openai-gpt-4o-mini-2024-07-18",
        api_key=FARM_API_KEY,
        temperature=0
    )

    # Set up memory
    checkpointer = InMemorySaver() # Simple in-memory checkpointer -> must be replaced with persistent storage in production!

    # Create agent
    agent = create_agent(
        model=model,
        system_prompt=SYSTEM_PROMPT,
        tools=[search_documents, find_answer_in_documents],
        response_format=ResponseFormat,
        checkpointer=checkpointer
    )

    return agent


# --- CLI Run mode ---
if __name__ == "__main__":
    print("🚀 Starting ETAS Agent with multi-tool capabilities...")
    print("👉 Type 'exit' or 'quit' to end the conversation.")
    
    config = {"configurable": {"thread_id": "session_12345"}}
    agent = create_etas_agent()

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
