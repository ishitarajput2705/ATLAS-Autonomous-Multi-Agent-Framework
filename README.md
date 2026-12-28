# ATLAS-Autonomous-Multi-Agent-Framework
ATLAS – Autonomous Multi-Agent Framework | An AI-powered framework that uses multiple specialized agents for research, analysis, task execution, and output verification to solve complex problems efficiently.
multi_agent - Agentic AI Chatbot
multi_agent is an intelligent Retrieval-Augmented Generation (RAG) system. It combines dynamic routing, intelligent document extraction, and advanced LangGraph workflows to answer queries accurately based on indexed documents or the web.

⚡ Quickstart: Running the Application
Follow these minimal steps to get the application running immediately.

1. Configure API Keys
You only need to provide your API keys to get started.

Rename .env.example to .env
Open .env and fill in your keys:
OPENAI_API_KEY="sk-..."
TAVILY_API_KEY="tvly-..."
(Note: The database settings for Qdrant and MongoDB are already pre-configured for local defaults).
2. Install Dependencies
Make sure you have uv installed, then run:

# Create and sync virtual environment
uv sync
3. Run the Project
To run the project, you need two terminal windows: one for the backend API and one for the frontend UI.

Terminal 1 (Backend API):

uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
API docs available at: http://localhost:8000/docs

Terminal 2 (Streamlit UI):

uv run streamlit run streamlit_app/home.py
Web interface available at: http://localhost:8501

📁 Usage Details
Upload Docs: Use the sidebar in the Streamlit UI to upload your documents (PDF, TXT).
Chat: The agent will automatically decide whether to check your uploaded documents, search the web, or fallback to general LLM logic based on your question!
For detailed vector database usage, refer to QDRANT_SETUP_GUIDE.md.
