# file: main.py

from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager
from typing import Optional, List, Dict, Any
from fastapi.middleware.cors import CORSMiddleware

# --- Imports from our local files ---
# We import the agent creation function and ResponseFormat from our new agent.py
from agent import create_etas_agent, ResponseFormat
from vector_store_search import search_etas_documents

# --- API Data Models ---
# These classes define the structure of JSON data for requests and responses.

class ChatRequest(BaseModel):
    """API model for incoming chat requests."""
    query: str
    thread_id: str  # Used to maintain conversation history

class ChatResponse(BaseModel):
    """API model for outgoing chat responses."""
    helpful_response: str
    source_document: Optional[str] = None

class SearchRequest(BaseModel):
    """API model for incoming search requests."""
    query: str
    k: Optional[int] = 5 # Number of results to return

class SearchResult(BaseModel):
    """Represents a single search result document."""
    name: str = "N/A"
    product: str = "N/A"
    type: str = "N/A"
    id: str = "N/A"
    score: float = Field("relevance_score", description="Relevance score")

class SearchResponse(BaseModel):
    """API model for outgoing search results."""
    results: List[SearchResult]

# --- Application Lifespan ---
# This function runs when the server starts and stops.

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Handles application startup and shutdown events.
    Loads the agent on startup and stores it in the app state.
    """
    print("Server starting up...")
    # Load the agent instance into the app state
    # This ensures the agent is loaded only once.
    app.state.agent = await create_etas_agent()
    yield
    print("Server shutting down...")


# --- FastAPI App Initialization ---

app = FastAPI(
    title="ETAS Agent API",
    description="API endpoint for the ETAS document agent",
    lifespan=lifespan  # Use the lifespan function defined above
)

# --- CORS (Cross-Origin Resource Sharing) ---
# This allows your frontend (e.g., http://127.0.0.1:5500)
# to make requests to this backend.

origins = [
    "http://127.0.0.1:5500",  # Your frontend's address
    "http://localhost:5500"  # Also allow localhost
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,       # Allow the origins defined above
    allow_credentials=True,
    allow_methods=["*"],         # Allow all methods (GET, POST, etc.)
    allow_headers=["*"],         # Allow all headers
)

# --- API Endpoints ---
# These are the "routes" or "URLs" that the server will respond to.

@app.post("/chat", response_model=ChatResponse)
async def chat_with_agent(request_body: ChatRequest, request: Request):
    """
    Main chat endpoint. Receives a user query and returns the agent's response.
    """
    
    agent = request.app.state.agent
    if not agent:
        raise HTTPException(status_code=500, detail="Agent not initialized.")

    config = {
        "configurable": {"thread_id": request_body.thread_id},
        "recursion_limit": 5
    }

    try:
        # We must wrap the user message as a HumanMessage object
        from langchain_core.messages import HumanMessage, AIMessage

        # Use `ainvoke` for asynchronous execution
        response = await agent.ainvoke(
            {"messages": [HumanMessage(content=request_body.query)]},
            config=config
        )
        
        # The final response is the last message in the list
        final_message: AIMessage = response['messages'][-1]
        
        # If the last message is a tool call, something went wrong
        if final_message.tool_calls:
            raise HTTPException(status_code=500, detail="Agent stopped unexpectedly at tool call.")

        # Extract the structured response
        agent_response: ResponseFormat = final_message.additional_kwargs.get("parsed")
        
        if agent_response and isinstance(agent_response, ResponseFormat):
            return ChatResponse(
                helpful_response=agent_response.helpful_response,
                source_document=agent_response.source_document
            )
        else:
            # Fallback if the structured response is missing
            # Possibly a general response ("I can't help")
            if final_message.content and isinstance(final_message.content, str):
                 return ChatResponse(
                    helpful_response=final_message.content,
                    source_document=None
                )
            raise HTTPException(status_code=500, detail="Invalid response structure from agent.")

    except Exception as e:
        print(f"🔥 An error occurred: {e}")
        raise HTTPException(status_code=500, detail=f"Error during agent processing: {e}")
    
@app.post("/search", response_model=SearchResponse)
async def direct_search(request_body: SearchRequest):
    """
    Performs a direct vector search for documents and returns raw results
    with scores, bypassing the LLM agent.
    """
    try:
        # Call the search function directly
        raw_hits = search_etas_documents(
            query_text=request_body.query, 
            k=request_body.k
        )
        
        # Format the raw results into the SearchResponse model
        formatted_results: List[SearchResult] = []
        for hit in raw_hits:
            meta = hit.get('meta', {})
            score = hit.get('score', 0.0)
            
            formatted_results.append(
                SearchResult(
                    name=meta.get('name', 'N/A'),
                    product=meta.get('product', 'N/A'),
                    type=meta.get('type', 'N/A'),
                    id=meta.get('id', 'N/A'),
                    score=score
                )
            )

        return SearchResponse(results=formatted_results)

    except Exception as e:
        print(f"🔥 An error occurred during search: {e}")
        raise HTTPException(status_code=500, detail=f"Error during search processing: {e}")

@app.get("/")
def read_root():
    """Health check endpoint. Tells you if the server is running."""
    return {"status": "ETAS Agent API is online"}