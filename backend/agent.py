# file: agent.py

import os
from dataclasses import dataclass
from langchain.agents import create_agent
from langchain_openai import AzureChatOpenAI
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from typing import List, Dict, Any

# Local imports from your other files
from vector_store_search import search_etas_documents
from vector_store_search_pdf import answer_from_pdfs


# --- LLM Farm Configuration ---
# Load the API key from environment variables
FARM_API_KEY = os.environ.get("FARM_API_KEY")
if not FARM_API_KEY:
    raise SystemExit("FARM_API_KEY is missing. export FARM_API_KEY=...")

# Set environment variables required by LangChain for Azure
os.environ["AZURE_OPENAI_API_KEY"] = FARM_API_KEY
os.environ["OPENAI_API_KEY"] = "dummy" # Often needed as a placeholder


# --- System Prompt ---
# This defines the agent's personality, goals, and rules.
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

# --- Tool Definitions ---
# These are the functions the agent can choose to call.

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
        
    # Format the results into a simple string for the LLM to understand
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
    
    # This function is expected to return a string with the answer
    return answer_from_pdfs(query=question)


# --- Response Schema (also imported by main.py) ---
# This defines the structured output we want from the agent.
@dataclass
class ResponseFormat:
    """Response schema for the agent."""
    helpful_response: str
    source_document: str | None = None


# --- Agent Factory Function (imported by main.py) ---
# This function builds and returns the agent instance.
# We use a function so that `main.py` can call it to get the agent.

def create_etas_agent():
    """
    Initializes and creates the ETAS agent.
    """
    print("🚀 Initializing ETAS Agent...")
    
    # 1. Configure the LLM
    model = AzureChatOpenAI(
        api_version="2024-08-01-preview",
        azure_endpoint="https://aoai-farm.bosch-temp.com/api/",
        azure_deployment="askbosch-prod-farm-openai-gpt-4o-mini-2024-07-18",
        api_key=FARM_API_KEY,
        temperature=0  # Low temperature for more predictable, factual answers
    )

    # 2. Set up memory (to remember conversation history)
    checkpointer = InMemorySaver()

    # 3. Create the agent
    agent = create_agent(
        model=model,
        system_prompt=SYSTEM_PROMPT,
        tools=[search_documents, find_answer_in_documents],
        response_format=ResponseFormat, # Tell the agent to use our schema
        checkpointer=checkpointer
    )
    
    print("✅ ETAS Agent is ready.")
    return agent


# --- CLI Test Function ---
# This function is used for testing the agent from the command line.

def run_cli_test_session():
    """Runs an interactive command-line session for testing the agent."""
    
    print("🚀 Starting ETAS Agent in CLI mode...")
    print("👉 Type 'exit' or 'quit' to end the conversation.")
    
    # Create an agent instance just for this test
    agent = create_etas_agent()
    # A config object to define a unique session ID for memory
    config = {"configurable": {"thread_id": "cli_session_123"}}
    
    while True:
        try:
            user_input = input("\n👤 You: ")
            
            if user_input.lower() in ["exit", "quit"]:
                print("👋 Goodbye!")
                break
            
            # Call the agent with the user's input
            response = agent.invoke(
                {"messages": [{"role": "user", "content": user_input}]},
                config=config
            )
            
            # Extract the structured response
            agent_response = response.get('structured_response')
            if agent_response:
                print(f"🤖 Agent: {agent_response.helpful_response}")

        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"🔥 An error occurred: {e}")
            break


# --- Main Execution Block ---
# This `if` statement is the key to making the file dual-purpose.

if __name__ == "__main__":
    # This code only runs when you execute `python agent.py`
    # It will NOT run when `main.py` imports `create_etas_agent`
    run_cli_test_session()