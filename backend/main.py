# file: main.py

from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager
from typing import Optional, List, Dict, Any
from fastapi.middleware.cors import CORSMiddleware

# --- Imports from our local files ---
# We import the agent creation function and ResponseFormat from our new agent.py
from agent import create_etas_agent, ResponseFormat
from vector_store_search import search_etas_documents #, get_download_url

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
    download_url: str = None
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
    app.state.agent = create_etas_agent()
    yield
    print("Server shutting down...")


# --- FastAPI App Initialization ---

app = FastAPI(
    title="ETAS Agent API",
    description="API endpoint for the ETAS document agent",
    lifespan=lifespan  # Use the lifespan function defined above
)

# --- CORS (Cross-Origin Resource Sharing) ---
# This enables cross-origin requests for local development.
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
    
    # Retrieve the globally loaded agent from the app state
    agent = request.app.state.agent
    if not agent:
        raise HTTPException(status_code=500, detail="Agent not initialized.")

    # Configuration for the agent invocation, specifying the session ID
    config = {
        "configurable": {"thread_id": request_body.thread_id},
        "recursion_limit": 5  # Add the hard stop limit here
    }

    try:
        # Use `ainvoke` for asynchronous execution in an async endpoint
        response = await agent.ainvoke(
            {"messages": [{"role": "user", "content": request_body.query}]},
            config=config
        )
        
        # Extract the structured response object
        agent_response: ResponseFormat = response.get('structured_response')
        
        if agent_response:
            # Return the response using the ChatResponse model
            return ChatResponse(
                helpful_response=agent_response.helpful_response,
                source_document=agent_response.source_document
            )
        else:
            # Fallback if the structured_response is not in the expected format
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
            
#            download_url = get_download_url(meta.get('id', '')) if meta.get('id') else None

            formatted_results.append(
                SearchResult(
                    name=meta.get('name', 'N/A'),
                    product=meta.get('product', 'N/A'),
                    type=meta.get('type', 'N/A'),
                    id=meta.get('id', 'N/A'),
#                    download_url=download_url,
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