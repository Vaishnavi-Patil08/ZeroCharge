import os
import asyncio
from dotenv import load_dotenv
from nova_act import NovaAct, SecurityOptions

# ---------------------------------------------------------------------------
# Load API key from external vault outside the project workspace
# ---------------------------------------------------------------------------
secret_path = os.path.expanduser("/Users/vaishnavipatil/Documents/Projects/nova_secrets/.env")
load_dotenv(dotenv_path=secret_path)


def run_exhumation_agent_sync(target_url: str) -> dict:
    """
    Synchronous Nova Act agent. Navigates to target_url, clicks the cancel
    button, and confirms in the modal.

    Playwright frequently throws event-loop teardown errors after the browser
    closes. We track action_completed BEFORE the with-block exits so we can
    safely ignore those teardown exceptions while still surfacing real failures.
    """
    api_key = os.getenv("NOVA_ACT_API_KEY")
    if not api_key:
        return {"status": "error", "message": "NOVA_ACT_API_KEY not found in external vault."}

    file_path = target_url.replace("file://", "")
    sec_opts = SecurityOptions(allowed_file_open_paths=[file_path])

    action_completed = False

    try:
        try:
            with NovaAct(
                starting_page=target_url,
                headless=False,
                nova_act_api_key=api_key,
                security_options=sec_opts,
            ) as nova:
                instruction = (
                    'Find the cancel subscription button using data-testid="initiate-cancel-btn" '
                    "and click it. "
                    "A modal will appear. Inside the modal, find the confirmation button using "
                    'data-testid="confirm-cancel-btn" and click it.'
                )
                nova.act(instruction)
                # Mark success BEFORE the context manager's __exit__ runs
                action_completed = True

        except Exception as inner_exc:
            if action_completed:
                # Playwright teardown crash after a successful action — safe to ignore
                print(f"[INFO] Ignored Playwright teardown error (action completed): {inner_exc}")
            else:
                # Failure happened during the actual agent run — re-raise
                raise inner_exc

        return {"status": "success", "message": "Subscription successfully exhumed"}

    except Exception as exc:
        print(f"[ERROR] Nova Act Agent failed: {exc}")
        return {"status": "error", "message": str(exc)}


async def run_exhumation_agent(target_url: str) -> dict:
    """
    Async wrapper: runs the synchronous Nova Act agent in a thread pool so
    FastAPI's event loop stays unblocked during the ~20s browser session.
    Awaited directly by the /api/exhume endpoint — no fire-and-forget.
    """
    return await asyncio.to_thread(run_exhumation_agent_sync, target_url)