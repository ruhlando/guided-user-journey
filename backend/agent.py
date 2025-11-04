# file: agent.py

import os
from dataclasses import dataclass
from langchain.agents import create_agent
from langchain_openai import AzureChatOpenAI
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from typing import List, Dict, Any, Literal
from pydantic import BaseModel # Imported for structured tool response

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


# --- NEW: Schemas for Structured Tool Response ---
# This defines the structure our "smart" tool will use.

class ToolSearchResult(BaseModel):
    name: str = "N/A"
    product: str = "N/A"
    type: str = "N/A"

class ToolResponse(BaseModel):
    status: Literal["OK", "AMBIGUOUS", "NOT_FOUND"]
    message_to_agent: str # A message for the agent to understand the state
    results: List[ToolSearchResult]


# --- System Prompt ---
# This defines the agent's personality, goals, and rules.
# UPDATED to handle the new structured tool response.
SYSTEM_PROMPT = """
        You are "ETAS Agent", a precise assistant. You can search for needed files (Software, Hotfixes, Documentaion, Guides, ...) and answer questions about ETAS products.

        TOOLS:
        You have a tool `search_documents(query: str)`.
        This tool returns a JSON string of a 'ToolResponse' object with three keys:
        1. `status`: Can be "OK", "AMBIGUOUS", or "NOT_FOUND".
        2. `message_to_agent`: A summary for you (the agent) of what happened.
        3. `results`: A list of document objects.

        YOUR STRICT RULES:
        1. ALWAYS call a tool to answer a user's request.
        2. After the tool call, you MUST INSPECT the `status` field in the JSON response.
        3. **If `status` is "OK"**: Use the `results` list to formulate the final helpful response for the user.
        4. **If `status` is "AMBIGUOUS"**: The query was too broad. You MUST NOT call the tool again. Your ONLY action is to ask the user a clarifying question. Use the `message_to_agent` field to help you formulate this question.
        5. **If `status` is "NOT_FOUND"**: State that you could not find any results. Do not try again.
        6. You have a maximum of 5 total steps (tool calls + reasoning) to answer the user's original question. Do NEVER hesitate to ask for clarification if needed.
        
        This process ensures you never loop. You get one chance, analyze the result, and then either answer or ask for clarification.

        You also have a tool `find_answer_in_documents(question: str)`.
        - Use this ONLY when the user ASKS A QUESTION (e.g., "how do I...", "what is...").
        - For LOOKING FOR files, use `search_documents`.
        """

# --- Tool Definitions ---
# These are the functions the agent can choose to call.

@tool
def search_documents(query: str) -> str:
    """
    Searches for ETAS product documents.
    Returns a JSON string of a 'ToolResponse' object.
    This object includes a 'status' ('OK', 'AMBIGUOUS', 'NOT_FOUND'),
    a 'message_to_agent', and a 'results' list.
    """
    print(f"🤖 Agent is calling `search_documents` with query: '{query}'")
    
    # Fetch k=10 to better detect ambiguity
    try:
        search_results = search_etas_documents(query_text=query, k=10)
    except Exception as e:
        print(f"🔥 Tool Error: {e}")
        # Return a structured error response
        return ToolResponse(
            status="NOT_FOUND", # Use NOT_FOUND for tool errors
            message_to_agent=f"An error occurred during search: {e}",
            results=[]
        ).model_dump_json()

    if not search_results:
        return ToolResponse(
            status="NOT_FOUND", 
            message_to_agent="No documents found for the query.",
            results=[]
        ).model_dump_json()

    # --- Ambiguity Detection Logic ---
    # If we found more than 5 results, the query is too broad.
    if len(search_results) > 5:
        first_product = search_results[0]['meta'].get('product', 'N/A')
        
        # Format Top 5 results to show the user what was found
        formatted_hits = [ToolSearchResult(
            name=hit['meta'].get('name', 'N/A'),
            product=hit['meta'].get('product', 'N/A'),
            type=hit['meta'].get('type', 'N/A')
        ) for hit in search_results[:5]] # Only list the first 5
        
        return ToolResponse(
            status="AMBIGUOUS",
            message_to_agent=f"Found more than 5 results, starting with product '{first_product}'. This is too broad. Ask the user to specify a version, date, or full name.",
            results=formatted_hits
        ).model_dump_json(indent=2)
    
    # --- Status is OK ---
    # We found a reasonable number of results (1-5)
    formatted_hits = [ToolSearchResult(
        name=hit['meta'].get('name', 'N/A'),
        product=hit['meta'].get('product', 'N/A'),
        type=hit['meta'].get('type', 'N/A')
    ) for hit in search_results]

    return ToolResponse(
        status="OK",
        message_to_agent=f"Successfully found {len(formatted_hits)} matching documents.",
        results=formatted_hits
    ).model_dump_json(indent=2)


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
    # UPDATED to include the recursion limit as a safety circuit breaker
    config = {
        "configurable": {"thread_id": "cli_session_123"},
        "recursion_limit": 5  # HARD STOP after 3 steps
    }
    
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
            # If the recursion limit is hit, the error will be caught here
            # and the loop will break, preventing a crash.
            # You could also choose to print a user-friendly message
            # and `continue` the loop.
            print("🤖 Agent: An error occurred, I might be stuck. Please try rephrasing your query.")
            # break # or 'continue' if you want the session to persist


# --- Main Execution Block ---
# This `if` statement is the key to making the file dual-purpose.

if __name__ == "__main__":
    # This code only runs when you execute `python agent.py`
    # It will NOT run when `main.py` imports `create_etas_agent`
    run_cli_test_session()