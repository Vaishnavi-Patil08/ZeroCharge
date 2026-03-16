# ZeroCharge — Agentic Subscription Exhumation
 
ZeroCharge is an autonomous AI agent that hunts down free trial confirmation emails and physically navigates the web to cancel them before your credit card is billed. It acts as an active immune system for your inbox.
 
---
 
> **Note to Judges**
>
> Because ZeroCharge uses Amazon Nova Act and Playwright to visually take over a browser and manipulate the DOM, it is designed to run locally for demonstration purposes so you can watch the agent work in real time.
 
---
 
## Architecture
 
ZeroCharge is built on a split-stack architecture that separates the Reasoning Engine from the Digital Muscle.
 
**Reasoning — Amazon Nova 2 Lite**
Ingests raw marketing emails, structures the data, and calculates the exact cancellation window.
 
**Muscle — Amazon Nova Act + Playwright**
When a trial expires today, the backend triggers an autonomous browser session. Nova Act interprets the DOM, locates the cancellation flow visually, and clicks the necessary buttons to terminate the subscription.
 
**Orchestration — Next.js + FastAPI**
A fault-tolerant async loop that safely handles Playwright teardown exceptions and guarantees the user dashboard reflects the successful interception.
 
---
 
## Prerequisites
 
- Node.js
- Python 3.10 or higher
- AWS credentials configured locally for Bedrock access (`~/.aws/credentials`)
- Nova Act API key
 
---
 
## Local Setup
 
### 1. Clone the Repository
 
```bash
git clone https://github.com/your-username/zerocharge.git
cd zerocharge
```
 
### 2. Backend Setup
 
Navigate to the backend directory, create a virtual environment, and install dependencies.
 
```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```
 
**Environment variables**
 
Create a `.env` file in a secure location outside the project directory and add your Nova Act API key:
 
```
NOVA_ACT_API_KEY=your_api_key_here
```
 
Update the `secret_path` variable in `agent.py` to point to that file.
 
**Start the backend server**
 
```bash
uvicorn main:app
```
 
The API will be live at `http://127.0.0.1:8000`.
 
### 3. Frontend Setup
 
Open a new terminal, navigate to the frontend directory, and install dependencies.
 
```bash
cd frontend
npm install
npm run dev
```
 
The dashboard will be live at `http://localhost:3000`.
 
---
 
## Running the Demo
 
1. Open your browser to `http://localhost:3000`
2. Paste a mock trial confirmation email into the ingestion panel. Ensure the text implies the trial expires today.
3. Click **Verify Subscription Status**.
4. Take your hands off the keyboard.
5. Watch as the backend orchestrates the Nova Act agent, opens a browser window, clicks the cancellation buttons, and updates the dashboard to reflect your recovered capital.
 
---
 
## Tech Stack
 
| Layer | Technology |
|---|---|
| Frontend | Next.js, React, Tailwind CSS |
| Backend | Python, FastAPI, Pydantic |
| AI Models | Amazon Nova 2 Lite, Amazon Nova Act |
| Automation | Playwright |
| Cloud | Amazon Bedrock (us-east-1) |
 
---
 
## Project Structure
 
```
zerocharge/
├── backend/
│   ├── main.py          # FastAPI routes and Bedrock integration
│   ├── agent.py         # Nova Act browser automation agent
│   └── requirements.txt
└── frontend/
    └── app/
        └── page.tsx     # Next.js dashboard
```
 
---
