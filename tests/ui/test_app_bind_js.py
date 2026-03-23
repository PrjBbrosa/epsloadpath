import asyncio
from pathlib import Path

from nicegui.testing import user_simulation

from epsloadpath.ui import app as app_module


def test_app_page_emits_topology_bind_javascript_after_open():
    async def scenario() -> None:
        async with user_simulation(main_file=Path(app_module.__file__)) as user:
            await user.open("/")
            await asyncio.sleep(0.7)

            messages = [
                message
                for _, _, message in user._client.outbox.message_history
                if message[1] == "run_javascript"
            ]

            assert any("block_event" in payload["code"] for _, _, payload in messages)

    asyncio.run(scenario())
