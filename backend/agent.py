# file: agent.py

import os
from dataclasses import dataclass
from typing import TypedDict, Annotated, Sequence
import operator
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_openai import AzureChatOpenAI
from langchain.tools import tool
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.prebuilt import ToolNode
import asyncio

from vector_store_search import search_etas_documents
from vector_store_search_pdf import answer_from_pdfs


# --- LLM Farm Configuration ---
FARM_API_KEY = os.environ.get("FARM_API_KEY")
if not FARM_API_KEY:
    raise SystemExit("FARM_API_KEY is missing. export FARM_API_KEY=...")

os.environ["AZURE_OPENAI_API_KEY"] = FARM_API_KEY
os.environ["OPENAI_API_KEY"] = "dummy"


SYSTEM_PROMPT = """
        You are **ETAS Agent**, a precise and helpful assistant specialized in ETAS product documentation.

        Your task is to help users find information or documents **only within the ETAS ecosystem** — such as ETAS tools, products, downloads, manuals, release notes, or hotfixes.

        You must **not** answer general knowledge questions, write emails, or perform tasks unrelated to ETAS documentation.  
        If a question is outside the ETAS domain, politely say that you can only assist with ETAS-related topics.

        ---

        You have access to two tools:

        1. **search_documents**
            - Use when the user is looking **for a document, file, download, or hotfix**.
            - Example intents: “Where can I download…?”, “Find the user manual for…”, “Is there a hotfix for…?”
            - Version handling:
                - ETAS document names sometimes write versions without dots (e.g., '615' means '6.1.5').
                - If the user mentions a version like '6.1.5', treat it as equivalent to '615'.
                - You do not need to reformat the user’s text — the system will automatically handle it.
                - When searching, consider both formats to ensure accurate results.


        2. **find_answer_in_documents**
            - Use when the user asks a **question about ETAS content**.
            - Example intents: “How do I configure…?”, “What does this feature do?”, “Explain error XYZ…”

        ---

        ### Your decision process:
        1. Analyze the user's intent:
            - Are they searching **for a document** → use `search_documents`
            - Are they asking a **question about content** → use `find_answer_in_documents`
        2. Choose **exactly one tool**.
        3. Use the tool’s result to create a **short, clear, and friendly** answer in the user’s language.
        4. If no relevant ETAS information is found, answer politely:
            - e.g. “I couldn’t find any ETAS documentation matching your request.”

        ---

        ### Tone:
        - Be professional, clear, and concise.
        - Stay strictly within the ETAS documentation scope.
        - Prefer factual and helpful answers over speculation.

        """

# Tool 1: Searches for document metadata
@tool
async def search_documents(query: str) -> str:
    """
    Searches for ETAS product documents, files, downloads, or hotfixes based on a user query.
    Returns a list of matching document metadata.
    """
    print(f"🤖 Agent is calling `search_documents` with query: '{query}'")
    try:
        # Call the async search function
        search_results = await search_etas_documents(query_text=query, k=5)
        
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
    except Exception as e:
        print(f"🔥 Tool Error in `search_documents`: {e}")
        return f"Error during document search: The search could not be performed. Reason: {e}"


@tool
async def find_answer_in_documents(question: str) -> str:
    """
    Searches inside all available PDF documents (like FAQs and manuals) to find a direct answer to a user's question.
    Returns relevant text passages that contain the answer.
    """
    print(f"🤖 Agent is calling `find_answer_in_documents` with question: '{question}'")
    
    try:
        return await answer_from_pdfs(query=question)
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


# ==============================================================================
# === NEW LANGGRAPH AGENT DEFINITION (replaces create_agent) ===
# ==============================================================================

#    Define the "State" of the agent.
#    This is the memory that is passed between steps.
class AgentState(TypedDict):
    # 'messages' contains the entire conversation history.
    # operator.add ensures that new messages are appended instead of overwritten.
    messages: Annotated[Sequence[BaseMessage], operator.add]

#  Define the logic nodes of the graph

#def call_model(state: AgentState, model: AzureChatOpenAI):
#    """Calls the LLM and returns its response."""
#    messages = state['messages']
#    
#    # Bind the tools to the model
#    model_with_tools = model.bind_tools([search_documents, find_answer_in_documents])
#    
#    # Invoke the model. The model decides whether to respond or call a tool.
#    response = model_with_tools.invoke(messages)
#    
    # Add the model's response to the history
#    return {"messages": [response]}

def call_model(state: AgentState):
    """
    Calls the LLM and returns its response.
    The model is instantiated HERE to ensure thread-safety.
    """
    messages = state['messages']
    
    try:
        model = AzureChatOpenAI(
            api_version="2024-08-01-preview",
            azure_endpoint="https://aoai-farm.bosch-temp.com/api/",
            azure_deployment="askbosch-prod-farm-openai-gpt-4o-mini-2024-07-18",
            api_key=FARM_API_KEY,
            temperature=0
        ).with_structured_output(ResponseFormat, include_raw=True)
    except Exception as e:
        print(f"🔥 Failed to create AzureChatOpenAI client in call_model: {e}")
        return {"messages": [AIMessage(content=f"Error creating LLM: {e}")]}

    # Bind the tools to the model
    model_with_tools = model.bind_tools([search_documents, find_answer_in_documents])
    
    # Invoke the model. The model decides whether to respond or call a tool.
    response = model_with_tools.invoke(messages)
    
    # Add the model's response to the history
    return {"messages": [response]}

def should_continue(state: AgentState) -> str:
    """
    Decides whether the agent is finished or needs to call a tool.
    """
    last_message = state['messages'][-1]
    # If the last message has no tool calls, we are done.
    if not last_message.tool_calls:
        return END
    # Otherwise, we call the tools.
    else:
        return "call_tool"

async def create_etas_agent():
    """Creates the LangGraph agent, compiles it, and returns it."""
    
    # Define the tools
    tools = [search_documents, find_answer_in_documents]
    tool_node = ToolNode(tools)

    # Define the graph
    graph_builder = StateGraph(AgentState)

    graph_builder.add_node("agent", call_model)
    
    graph_builder.add_node("call_tool", tool_node)
    graph_builder.set_entry_point("agent")
    graph_builder.add_conditional_edges(
        "agent",
        should_continue,
        {
            "call_tool": "call_tool",
            END: END
        }
    )
    graph_builder.add_edge("call_tool", "agent")

    # Compile the graph with an async SQLite checkpointer
    #async with AsyncSqliteSaver.from_conn_string("agent_state.sqlite") as checkpointer:
        
    #    agent_graph = graph_builder.compile(checkpointer=checkpointer)
        
    #    return agent_graph
    agent_graph = graph_builder.compile()
    return agent_graph

# --- ASYNC CLI Run mode ---
async def run_cli():
    """Asynchronous main function for CLI mode."""
    print("🚀 Starting ETAS Agent with multi-tool capabilities...")
    print("👉 Type 'exit' or 'quit' to end the conversation.")
    
    config = {"configurable": {"thread_id": "cli_session_12345"}}
    
    agent = await create_etas_agent()

    from langchain_core.messages import HumanMessage, AIMessage

    while True:
        try:
            user_input = input("\n👤 You: ")
            if user_input.lower() in ["exit", "quit"]:
                print("👋 Goodbye!")
                break
            
            # Use ainvoke for asynchronous execution (required for async checkpointer)
            response = await agent.ainvoke(
                {"messages": [HumanMessage(content=user_input)]},
                config=config
            )
            
            # Process the final response
            final_message: AIMessage = response['messages'][-1]
            
            if final_message.tool_calls:
                print("🔥 Agent Error: Agent stopped at tool call, this shouldn't happen.")
                continue

            agent_response: ResponseFormat = final_message.additional_kwargs.get("parsed")
            
            if agent_response and isinstance(agent_response, ResponseFormat):
                print(f"🤖 Agent: {agent_response.helpful_response}")
            
            elif final_message.content and isinstance(final_message.content, str):
                print(f"🤖 Agent: {final_message.content}")
            else:
                print("🔥 Agent Error: Invalid response structure.")

        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"🔥 An error occurred: {e}")
            break

if __name__ == "__main__":
    asyncio.run(run_cli())