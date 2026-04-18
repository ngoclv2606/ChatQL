import os
import logging
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from api_client import APIClient
from agent import ChatbotAgent

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load local .env file if it exists
load_dotenv()

app = FastAPI(title="QLHoaDon Chatbot Middleware")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize API and Agent singletons
api_email = os.getenv("API_EMAIL")
api_password = os.getenv("API_PASSWORD")
gemini_api_key = os.getenv("GEMINI_API_KEY")
hf_api_key = os.getenv("HF_TOKEN")
groq_api_key = os.getenv("GROQ_API_KEY")
vertex_api_key = os.getenv("VERTEX_API_KEY")

api_client = None
agent = None

if api_email and api_password:
    api_client = APIClient(email=api_email, password=api_password)
    # Attempt login on startup
    api_client.login()
    
    # Cấu hình danh sách AI providers tốt nhất cho hệ thống QLHoaDon
    clients_config = [
        {"name": "Azure", "model": "gpt-4o", "base_url": os.getenv("AZURE_BASE_URL") or "https://your-resource-name.openai.azure.com/", "api_key": os.getenv("AZURE_API_KEY") or "dummy_key", "is_azure": True, "api_version": "2025-01-01-preview"},
        {"name": "Vertex", "model": "free/deepseek-v3", "base_url": "https://vertex-key.com/api/v1", "api_key": vertex_api_key or "dummy_key"},
        {"name": "Vertex", "model": "free/deepseek-r1", "base_url": "https://vertex-key.com/api/v1", "api_key": vertex_api_key or "dummy_key"},
        {"name": "Vertex", "model": "gemini-2.5-flash-chat", "base_url": "https://vertex-key.com/api/v1", "api_key": vertex_api_key or "dummy_key"},
        {"name": "Vertex", "model": "xai/grok-4-fast", "base_url": "https://vertex-key.com/api/v1", "api_key": vertex_api_key or "dummy_key"},
        {"name": "Vertex", "model": "omega/claude-sonnet-4-6", "base_url": "https://vertex-key.com/api/v1", "api_key": vertex_api_key or "dummy_key"},
    ]
        
    agent = ChatbotAgent(clients_config=clients_config, api_client=api_client)
    logger.info(f"Agent đã sẵn sàng với {len(clients_config)} models. Mặc định: {agent.model_name}")
else:
    logger.warning("Missing ERP API_EMAIL or API_PASSWORD. Please configure .env file.")

# Ensure static folder exists
os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

# In-memory store for conversation history (for testing purposes)
# In production, use a database session
SESSIONS = {}

@app.get("/", response_class=HTMLResponse)
async def serve_ui():
    """Serves the simple Web UI."""
    with open(os.path.join("static", "index.html"), "r", encoding="utf-8") as f:
        html = f.read()
    return HTMLResponse(content=html)

@app.get("/models")
async def get_models():
    """Returns the list of available AI models/providers."""
    if not agent:
        return JSONResponse(status_code=500, content={"error": "Agent not initialized"})
    
    # Trả về danh sách các provider đang cấu hình
    return [{"name": c["name"], "model": c["model"]} for c in agent.clients]

@app.post("/chat")
async def chat_endpoint(request: Request):
    """API Endpoint to chat with the bot (Main entry point for web backend)."""
    if not agent:
        return JSONResponse(
            status_code=500, 
            content={"error": "Agent is not configured properly. Check .env variables."}
        )
        
    try:
        body = await request.json()
        message = body.get("message")
        
        if not message:
            return JSONResponse(status_code=400, content={"error": "Missing message in request payload"})
            
        # Sử dụng một session duy nhất cho tất cả (đơn giản nhất)
        session_id = "global_session"
        history = SESSIONS.get(session_id, None)
        
        # Lấy tên model từ request
        model_name = body.get("model") or body.get("provider")
        
        # Extract dynamic API key/token
        auth_header = request.headers.get("Authorization")
        api_key = (auth_header.split(" ")[1] if auth_header and auth_header.startswith("Bearer ") else None) or \
                  body.get("api_key") or body.get("token")
        
        logger.info(f"Đang xử lý yêu cầu chat: Model = '{model_name}'")
        reply, new_history = agent.process_message(message, history, provider=model_name, api_key=api_key)
        
        # Save history back
        SESSIONS[session_id] = new_history
        
        # Làm sạch markdown: Xóa **, *, ##, __ để trả về text thuần
        import re
        clean_reply = re.sub(r'\*{1,3}|_{1,3}|`{1,3}|#{1,6}\s?', '', reply)
        clean_reply = re.sub(r'\n{3,}', '\n\n', clean_reply).strip()
        
        return {
            "reply": clean_reply, 
            "model": agent.model_name
        }
        
    except Exception as e:
        logger.error(f"Error handling chat request: {e}")
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.get("/chat")
async def chat_get_info():
    """Provides usage information for the /chat endpoint."""
    return JSONResponse(
        status_code=405,
        content={
            "error": "Method Not Allowed",
            "message": "Vui lòng sử dụng phương thức POST để gọi API Chat. Nếu bạn đang dùng trình duyệt, hãy quay lại trang chủ để dùng giao diện Web.",
            "endpoint": "/chat",
            "method_required": "POST",
            "example_payload": {"message": "Chào bạn", "model": "Vertex"}
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
