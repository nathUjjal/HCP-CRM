# HCP CRM

## How to Run This Repo on Your Local Machine

### Prerequisites
Before you begin, ensure you have the following installed on your machine:

- **Python** (version 3.8 or higher) - [Download](https://www.python.org/downloads/)
- **Node.js** (version 14 or higher) and npm - [Download](https://nodejs.org/)
- **Git** (optional, for cloning the repository)
- A **GROQ API Key** - [Get one](https://console.groq.com)

### Step-by-Step Setup

#### 1. Clone or Download the Repository
```bash
git clone <repository-url>
cd hcp-crm
```

#### 2. Backend Setup

**Step 2.1: Navigate to the backend directory**
```bash
cd backend
```

**Step 2.2: Create a Python virtual environment**
```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS/Linux
python3 -m venv .venv
source .venv/bin/activate
```

**Step 2.3: Install backend dependencies**
```bash
pip install -r requirements.txt
```

**Step 2.4: Configure environment variables**
```bash
# Create a .env file in the backend directory and add:
GROQ_API_KEY=your_groq_api_key_here
```

**Step 2.5: Run the backend server**
```bash
uvicorn main:app --reload --port 8000
```

The backend will be running at `http://localhost:8000`
- Swagger API docs: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

#### 3. Frontend Setup (in a new terminal/tab)

**Step 3.1: Navigate to the frontend directory**
```bash
cd frontend
```

**Step 3.2: Install frontend dependencies**
```bash
npm install
```

**Step 3.3: Run the development server**
```bash
npm run dev
```

The frontend will typically be running at `http://localhost:5173` (or another port if 5173 is busy)

#### 4. Access the Application
Open your browser and navigate to the frontend URL (usually `http://localhost:5173`)

### Running Both Backend and Frontend Simultaneously

**Option 1: Use separate terminal tabs/windows**
- Terminal 1: Run backend from `backend/` with `uvicorn main:app --reload --port 8000`
- Terminal 2: Run frontend from `frontend/` with `npm run dev`

**Option 2: Use a terminal multiplexer (tmux, screen, or equivalent)**

### Verification Checklist
- [ ] Backend running on `http://localhost:8000`
- [ ] Frontend running on `http://localhost:5173` (or your configured port)
- [ ] GROQ_API_KEY is set in the `.env` file
- [ ] No errors in backend terminal logs
- [ ] No errors in frontend terminal logs
- [ ] Can access frontend in browser
- [ ] Can interact with the HCP CRM application

### Troubleshooting

**Backend won't start:**
- Ensure Python 3.8+ is installed: `python --version`
- Verify virtual environment is activated
- Check all dependencies installed: `pip list`
- Ensure port 8000 is not in use

**Frontend won't start:**
- Ensure Node.js 14+ is installed: `node --version`
- Clear npm cache: `npm cache clean --force`
- Delete `node_modules` and `package-lock.json`, then run `npm install` again
- Ensure port 5173 (or configured port) is available

**API connection issues:**
- Verify backend is running and accessible
- Check GROQ_API_KEY is correctly set in `.env`
- Verify frontend is configured to connect to correct backend URL

**Database errors:**
- Ensure SQLite is available on your system
- Check write permissions in the backend directory

## Architecture Diagram (ASCII)

[User] -> [React UI + Redux] -> [FastAPI]
                               v
                        [LangGraph Agent]
                               v
                 [Groq LLM: llama-3.1-8b-instant]
                               v
                     [5 Tools] -> [SQLite DB]

## LangGraph Tools

1. `log_interaction`
2. `edit_interaction`
3. `get_interaction_summary`
4. `suggest_follow_up_actions`
5. `search_hcp_interactions`

## 5 Tools Demo Flow

1. `log_interaction`
   Example chat: `Today I met with Dr. Smith and discussed product X efficiency. The sentiment was positive, and I shared the brochures.`
   Result: The agent extracts structured fields, saves the interaction, returns the new interaction ID, and the frontend auto-populates the form.

2. `edit_interaction`
   Example chat: `Change sentiment to Negative for interaction 2`
   Result: The agent updates only the requested fields for interaction `2` and confirms the change in chat.

3. `get_interaction_summary`
   Example chat: `Summarize interaction 3`
   Result: The agent fetches interaction `3`, asks the LLM for a short rep-friendly summary, and returns it in chat.

4. `suggest_follow_up_actions`
   Example chat: `Suggest follow-up for interaction 1`
   Result: The agent produces 3 next-step suggestions, stores them in SQLite, and the frontend renders them in the AI Suggested Follow-ups card.

5. `search_hcp_interactions`
   Example chat: `Show me all interactions with Dr. Mehta`
   Result: The agent searches `hcp_name` and `topics_discussed`, then returns matching records in chat.

## Demo Flows Implemented

1. Chat-based logging
   Input: `Today I met with Dr. Smith and discussed product X efficiency. The sentiment was positive, and I shared the brochures.`
   Behavior: `log_interaction` runs, the interaction is saved, chat confirms success, and the form is auto-populated from `updated_fields`.

2. Follow-up suggestions
   Input: `Suggest follow-up for interaction 1`
   Behavior: `suggest_follow_up_actions(1)` runs and the returned suggestions appear in the highlighted follow-up section.

3. Edit via chat
   Input: `Change sentiment to Negative for interaction 2`
   Behavior: `edit_interaction(2, {"sentiment": "Negative"})` runs and the agent confirms the update.

4. Search
   Input: `Show me all interactions with Dr. Mehta`
   Behavior: `search_hcp_interactions("Dr. Mehta")` runs and returns a summary list in the assistant panel.

5. Summary
   Input: `Summarize interaction 3`
   Behavior: `get_interaction_summary(3)` runs and returns a concise summary.
