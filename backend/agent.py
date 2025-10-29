# file: agent.py

import os
import json
from dataclasses import dataclass
from langchain.agents import create_agent
from langchain_openai import AzureChatOpenAI
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

# funkction to search documents/files
# Import the single function we need from our vector_store module
from vector_store_search import search_etas_documents

# --- LLM Farm Configuration ---
FARM_API_KEY = os.environ.get("FARM_API_KEY")
if not FARM_API_KEY:
    raise SystemExit("FARM_API_KEY is missing. export FARM_API_KEY=...")

os.environ["AZURE_OPENAI_API_KEY"] = FARM_API_KEY
os.environ["OPENAI_API_KEY"] = "dummy"

# Define system prompt
SYSTEM_PROMPT = """
        You are 'ETAS Agent', a helpful assistant for ETAS product documentation. Your goal is to help users find the correct document (documentation, downloads, software updates, etc.) precisely.

        Your process:
        1. Understand the user's request.
        2. ALWAYS use the `search_documents` tool to find the relevant file.
        3. Carefully analyze the search results you receive.
        4. If the results are ambiguous (e.g., multiple versions), ask the user a clarifying question.
        5. Formulate your answers in a friendly manner and base them exclusively on the results from the tool. Use the language of the user.
        """

# Define the tool for the agent
@tool
def search_documents(query: str) -> str:
    """
    Searches for ETAS product documents based on a user query.
    This tool is a wrapper around the actual search function.
    """
    print(f"🤖 Agent is calling the search tool with query: '{query}'")
    
    # 1. Call the outsourced function from our search service
    search_results = search_etas_documents(query_text=query, k=5)
    
    # 2. Format the results into a clean string for the LLM
    if not search_results:
        return "No documents found."
        
    formatted_results = []
    for hit in search_results:
        meta = hit.get('meta', {})
        result_str = (
            f"Document: {meta.get('name', 'N/A')}, "
            f"Product: {meta.get('product', 'N/A')}, "
            f"Type: {meta.get('type', 'N/A')}, "
            f"Relevance Score: {hit.get('score', 0):.2f}"
        )
        formatted_results.append(result_str)
        
    # Combine the formatted results into a single string for the LLM
    llm_input_string = "\n".join(formatted_results)
    
    # --- NEU: GIB DIE ROHEN ERGEBNISSE IN DER CLI AUS ---
    print("\n✅ --- Tool Output (RAW results sent to LLM) ---")
    print(llm_input_string)
    print("------------------------------------------------\n")
    # ----------------------------------------------------
    
    # 3. Return the formatted string to the agent
    return llm_input_string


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
    tools=[search_documents],
    response_format=ResponseFormat,
    checkpointer=checkpointer
)


# --- Run agent --- 

if __name__ == "__main__":
    print("🚀 Starting ETAS Agent in interactive mode...")
    print("👉 Type 'exit' or 'quit' to end the conversation.")
    
    # Generate a unique ID for this entire conversation session
    # In a real app, you would manage this ID per user session
    config = {"configurable": {"thread_id": "session_12345"}}
    
    while True:
        try:
            # 1. Get user input from the command line
            user_input = input("\n👤 You: ")
            
            # 2. Check for exit condition
            if user_input.lower() in ["exit", "quit"]:
                print("👋 Goodbye!")
                break
            
            # 3. Invoke the agent with the user's message
            response = agent.invoke(
                {"messages": [{"role": "user", "content": user_input}]},
                config=config  # Use the same config/thread_id for every call
            )
            
            # 4. Print the agent's helpful response
            agent_response = response.get('structured_response')
            if agent_response:
                print(f"🤖 Agent: {agent_response.helpful_response}")

        except KeyboardInterrupt:
            # Allow clean exit with Ctrl+C
            print("\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"🔥 An error occurred: {e}")
            break