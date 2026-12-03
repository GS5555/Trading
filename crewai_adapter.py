"""Optional bridge: builds a CrewAI crew from the agent_folders. NOT tested here. Needs: pip install crewai  and an LLM key (e.g. OPENAI_API_KEY).
Usage: python crewai_adapter.py "Should I buy RELIANCE today?"
The built-in system does NOT need CrewAI or any LLM; this is for experiments where you want an LLM to read the same roles/goals/tasks."""
import json, sys
from pathlib import Path
FOLDER = Path(__file__).parent / "agent_folders"

def load():
    out = []
    for d in sorted(FOLDER.iterdir()):
        f = d / "agent.json"
        if d.is_dir() and not d.name.startswith("_") and f.exists():
            c = json.load(open(f))
            if c.get("enabled", True): out.append(c)
    return out

def build(question):
    from crewai import Agent, Task, Crew            # imported here so the rest of the app works without crewai
    cfgs = load(); agents = {c["id"]: Agent(role=c["role"] or c["name"], goal=c["goal"], backstory=c["backstory"], allow_delegation=False) for c in cfgs}
    tasks = [Task(description=f"{'; '.join(c['tasks'])}. Question: {question}", expected_output="Score -100..100 and short reasons", agent=agents[c["id"]]) for c in cfgs if c["tier"] == 3][:8]
    ceo = agents.get("ceo")
    if ceo: tasks.append(Task(description=f"Decide BUY/SELL/HOLD/SKIP for: {question}", expected_output="Decision with size, stop, target", agent=ceo))
    return Crew(agents=list(agents.values()), tasks=tasks)

if __name__ == "__main__":
    print(build(" ".join(sys.argv[1:]) or "What is the market bias today?").kickoff())
