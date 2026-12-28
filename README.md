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
🤖 ATLAS – Autonomous Multi-Agent Framework

An AI-Powered Framework for Intelligent Task Automation

📌 About the Project

ATLAS (Autonomous Multi-Agent Framework) is an AI-powered framework designed to solve complex problems through collaboration between multiple specialized AI agents.

Instead of relying on a single AI model, ATLAS divides complex tasks into smaller subtasks and assigns them to different agents based on their responsibilities.

These agents collaborate through a structured workflow involving research, analysis, execution, and verification to generate reliable and meaningful results.

🎯 Project Objectives

- Develop an autonomous multi-agent system.
- Divide complex problems into manageable subtasks.
- Enable collaboration between specialized AI agents.
- Improve task execution through intelligent coordination.
- Verify generated results for quality and accuracy.

✨ Key Features

1. 🔍 Research Agent

Collects relevant information and gathers supporting data.

2. 🧠 Analysis Agent

Analyzes collected information and identifies important insights.

3. ⚙️ Execution Agent

Performs assigned subtasks and generates results.

4. 🛡️ Critic / Verification Agent

Reviews outputs, identifies potential errors, and checks result quality.

5. 🤝 Multi-Agent Collaboration

Allows specialized agents to work together to solve complex tasks.

🛠️ Proposed Technology Stack

- Python
- LangGraph
- CrewAI
- Ollama
- Llama 3 / Mistral
- Sentence Transformers
- ChromaDB
- FastAPI
- Streamlit

🔮 Future Scope

- Advanced agent coordination.
- Improved memory management.
- Real-time task monitoring.
- Better output verification.
- Support for additional language models.
- Scalable multi-agent workflows.

🌟 Project Vision

To build an intelligent autonomous system where multiple AI agents collaborate, reason, execute, and verify tasks to solve complex real-world problems efficiently.

---

ATLAS – Think Together. Execute Smarter. 🚀
