# RAG System v2 — Local AI Chat with Documents

A local Retrieval-Augmented Generation (RAG) system that allows you to chat with your documents using LM Studio (or any OpenAI-compatible local API). Supports structured (CSV, JSON), semi-structured (HTML, XML, MD), and unstructured (PDF, DOCX, TXT) data.

---

## ⚡️ Quick Start

Starting the app is easy. Just run:

```bash
./run
```

This will start the FastAPI server on [http://localhost:8000](http://localhost:8000).

---

## 🛠 Prerequisites

1.  **LM Studio** (or Ollama/LocalAI):
    *   Open **LM Studio** and start the **Local Server** (usually on port `1234`).
    *   Make sure you have a model loaded.
2.  **Python 3.9+** and a virtual environment (`venv/`) set up with dependencies installed.

---

## 🚀 Installation & Setup

If you're setting this up for the first time:

1.  **Clone the repository**:
    ```bash
    git clone <your-repo-url>
    cd <your-repo-folder>
    ```

2.  **Create a Virtual Environment**:
    ```bash
    python3 -m venv venv
    source venv/bin/activate  # On Windows: venv\Scripts\activate
    ```

3.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

4.  **Configure Environment** (Optional):
    Copy `.env.example` to `.env` and adjust settings like `LM_STUDIO_BASE_URL` if needed.

---

## 📖 How to Use

### 1. Upload Documents
Drag and drop your files into the sidebar or select a folder to ingest. The system will automatically chunk and vectorize them into the local database (`vector_db/`).

### 2. Select Your Model
The sidebar will automatically list models available in your LM Studio instance. Select the one you want to use for the chat.

### 3. Start Chatting
Ask questions about your documents in the input box. The system will:
*   Search for relevant context in your documents.
*   **Stream** the response back to you in real-time.
*   Show you which sources were used for the answer.

---

## 🧪 Features

*   **Token Streaming**: Responses appear instantly as the model generates them.
*   **Rich UI**: Custom "OLED" pure black theme with a smooth, interactive loader.
*   **Multi-format Support**: PDF, DOCX, TXT, CSV, JSON, MD, and more.
*   **Source Citation**: View the exact chunks used to generate the assistant's response.
*   **Makefile Support**: Use `make run` for a quick start.

---

## 🏗 Project Structure

*   `app/`: Backend logic (FastAPI routers, RAG services).
*   `static/`: Frontend code (HTML, CSS, JS).
*   `vector_db/`: Local vector database (ChromaDB).
*   `data/uploads/`: Original uploaded documents.
*   `run`: Shortcut script for starting the app.
