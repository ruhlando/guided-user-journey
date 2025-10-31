# file: main.py

from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel
from contextlib import asynccontextmanager
from typing import Optional

# Import the agent creation function and response schema
from agent_setup import create_etas_agent, ResponseFormat


class ChatRequest(BaseModel):
    """API model for incoming chat requests."""
    query: str
    thread_id: str  # Used to maintain conversation history

class ChatResponse(BaseModel):
    """API model for outgoing chat responses."""
    helpful_response: str
    source_document: Optional[str] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Handles application startup and shutdown events.
    Loads the agent on startup and stores it in the app state.
    """
    print("Server starting up...")
    # Load the agent instance into the app state
    app.state.agent = create_etas_agent()
    yield
    # (Optional) Code to run on shutdown
    print("Server shutting down...")


app = FastAPI(
    title="ETAS Agent API",
    description="API endpoint for the ETAS document agent",
    lifespan=lifespan
)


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
    config = {"configurable": {"thread_id": request_body.thread_id}}

    try:
        # Use `ainvoke` for asynchronous execution in an async endpoint
        response = await agent.ainvoke(
            {"messages": [{"role": "user", "content": request_body.query}]},
            config=config
        )
        
        # Extract the structured response object
        agent_response: ResponseFormat = response.get('structured_response')
        
        if agent_response:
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

@app.get("/")
def read_root():
    """Health check endpoint."""
    return {"status": "ETAS Agent API is online"}