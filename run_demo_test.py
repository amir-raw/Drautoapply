"""
Run Demo Automation Test
========================
Triggers the 5-phase autonomous agent loop on the demo form with fake information.
"""

import asyncio
from backend.app.database import SessionLocal
from backend.app.services.agent_loop import AgentLoop

async def main():
    print("🚀 Starting Demo Test Application Auto-Fill...")
    db = SessionLocal()
    try:
        agent = AgentLoop(db)
        result = await agent.run(
            portal_url="http://localhost:8000/demo-form.html",
            application_id=1,
            auto_submit=False  # Pauses before submission for human review
        )
        print("\n--- DEMO TEST RESULT ---")
        print(f"Status: {result.get('status')}")
        print(f"Filled Fields Count: {result.get('filled_fields_count')}")
        print(f"Strategy: {result.get('portal_strategy')}")
        print("\nLogs Summary:")
        for log in result.get('logs', []):
            print(f"  [{log['status'].upper()}] {log['step']}: {log['message']}")
    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(main())
