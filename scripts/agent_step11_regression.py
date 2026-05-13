import asyncio
import json
import os
import sys
import uuid
from pathlib import Path

import httpx

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from main import app
import agent.api.router as agent_router

TOKEN = os.environ.get("AGENT_TEST_TOKEN", "ec72a586-abc9-4b5e-bbac-b1fd0abb50f1")
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
MSG_LOAD = "修改我刚发布那篇标题改短一点"
MSG_UPDATE = "现在更新这篇"
MSG_DELETE = "删除这篇"
MSG_STREAM = "列出我最近发布的新闻"
MSG_CANCEL = "删除这篇"  # will be used for cancel flow


class FakeLLM:
    """Fake LLM for integration testing without real model calls."""
    name = "fake-step11"

    async def summarize_messages(self, existing_summary, messages):
        return existing_summary or ""

    async def chat(self, user_message, context_messages, tools=None, tool_results=None, memory_context=None):
        return {
            "type": "final",
            "reply": "stub",
            "intent": "chat",
        }

    async def generate_news_draft(self, user_message, current_draft=None, categories=None):
        draft = current_draft or {}
        title = draft.get("title") or "default-title"
        if "短一点" in user_message:
            title = title[:12]
        return {
            "reply": "我已经按要求调整了当前草稿。",
            "replace": False,
            "title": title,
            "description": draft.get("description"),
            "content": draft.get("content"),
            "image": draft.get("image"),
            "categoryId": draft.get("categoryId"),
            "sourceMode": draft.get("sourceMode") or "rewrite_existing",
        }


def make_unique_title(tag: str) -> str:
    return f"step11-{tag}-{uuid.uuid4().hex[:8]}"


async def test_publish_flow(client, session_id: str) -> int:
    """Publish a news item and verify it exists."""
    publish_payload = {
        "title": make_unique_title("pub"),
        "description": "step11 publish flow description",
        "content": "step11 publish flow content.",
        "image": "http://127.0.0.1:8000/uploads/images/step11-test.png",
        "categoryId": 7,
    }
    resp = await client.post("/api/news/publish", headers=HEADERS, json=publish_payload)
    assert resp.status_code == 200, f"publish failed: {resp.text}"
    news_id = resp.json()["data"]["id"]
    assert news_id is not None
    return int(news_id)


async def test_load_published_news_into_draft(client, session_id: str, news_id: int):
    """Send 'modify the news I just published' and verify draft is loaded."""
    resp = await client.post(
        "/api/agent/chat",
        headers=HEADERS,
        json={"sessionId": session_id, "message": MSG_LOAD},
    )
    assert resp.status_code == 200, f"load draft failed: {resp.text}"
    data = resp.json()["data"]
    assert data["draft"]["sourceNewsId"] == news_id, f"sourceNewsId mismatch: {data}"
    assert data["draft"]["sourceMode"] == "rewrite_existing", f"sourceMode mismatch: {data}"
    assert data["draftUpdated"] is True
    return data


async def test_update_confirm_flow(client, session_id: str):
    """Request update → confirm → verify the update was applied."""
    resp = await client.post(
        "/api/agent/chat",
        headers=HEADERS,
        json={"sessionId": session_id, "message": MSG_UPDATE},
    )
    assert resp.status_code == 200, f"update intent failed: {resp.text}"
    data = resp.json()["data"]
    assert data["requiresConfirmation"] is True, data
    assert data["pendingAction"]["toolName"] == "news.update_my_news", data
    assert "confirmationMessage" in data["pendingAction"]
    action_id = data["pendingAction"]["actionId"]

    confirm_resp = await client.post(f"/api/agent/actions/{action_id}/confirm", headers=HEADERS)
    assert confirm_resp.status_code == 200, f"confirm update failed: {confirm_resp.text}"
    confirm_data = confirm_resp.json()["data"]
    assert confirm_data["success"] is True, confirm_data
    return confirm_data


async def test_cancel_flow(client, session_id: str, news_id: int):
    """Initiate a delete action → cancel it → verify news still exists."""
    # First load the news into draft so the agent can resolve 'this'
    load_resp = await client.post(
        "/api/agent/chat",
        headers=HEADERS,
        json={"sessionId": session_id, "message": f"修改我刚发布那篇 newsId {news_id}"},
    )
    assert load_resp.status_code == 200, f"pre-cancel load failed: {load_resp.text}"

    delete_resp = await client.post(
        "/api/agent/chat",
        headers=HEADERS,
        json={"sessionId": session_id, "message": MSG_CANCEL},
    )
    assert delete_resp.status_code == 200, f"delete intent failed: {delete_resp.text}"
    delete_data = delete_resp.json()["data"]
    assert delete_data["requiresConfirmation"] is True, delete_data
    assert delete_data["pendingAction"]["toolName"] == "news.delete_my_news", delete_data
    action_id = delete_data["pendingAction"]["actionId"]

    cancel_resp = await client.post(f"/api/agent/actions/{action_id}/cancel", headers=HEADERS)
    assert cancel_resp.status_code == 200, f"cancel delete failed: {cancel_resp.text}"
    cancel_data = cancel_resp.json()["data"]
    assert cancel_data["status"] == "cancelled", cancel_data

    # Verify the news still exists
    detail = await client.get(f"/api/news/my/detail?id={news_id}", headers=HEADERS)
    assert detail.status_code == 200, f"news should still exist after cancel: {detail.text}"
    return cancel_data


async def test_draft_expires_pending_actions(client, session_id: str, news_id: int):
    """When draft changes, pending confirmation actions should be auto-expired."""
    # Load the news into draft
    load_resp = await client.post(
        "/api/agent/chat",
        headers=HEADERS,
        json={"sessionId": session_id, "message": f"修改 newsId {news_id} 这篇"},
    )
    assert load_resp.status_code == 200, f"expiry load failed: {load_resp.text}"

    # Trigger an update confirmation
    update_resp = await client.post(
        "/api/agent/chat",
        headers=HEADERS,
        json={"sessionId": session_id, "message": MSG_UPDATE},
    )
    assert update_resp.status_code == 200, f"expiry update failed: {update_resp.text}"
    update_data = update_resp.json()["data"]
    assert update_data["requiresConfirmation"] is True
    action_id = update_data["pendingAction"]["actionId"]

    # Now modify the draft — this should expire the pending update action
    modify_resp = await client.post(
        "/api/agent/chat",
        headers=HEADERS,
        json={"sessionId": session_id, "message": "把标题改短一点"},
    )
    assert modify_resp.status_code == 200, f"modify draft failed: {modify_resp.text}"

    # The old pending action should now be expired (confirm should fail)
    confirm_resp = await client.post(f"/api/agent/actions/{action_id}/confirm", headers=HEADERS)
    # Should fail because action was expired
    assert confirm_resp.status_code in (400, 404, 500), \
        f"confirm should fail after draft change, got {confirm_resp.status_code}: {confirm_resp.text}"
    return True


async def test_delete_confirm_flow(client, session_id: str, news_id: int):
    """Delete a news item with confirmation and verify it's gone."""
    # Load the news so agent resolves 'this'
    load_resp = await client.post(
        "/api/agent/chat",
        headers=HEADERS,
        json={"sessionId": session_id, "message": f"修改我刚发布那篇 newsId {news_id}"},
    )
    assert load_resp.status_code == 200, f"pre-delete load failed: {load_resp.text}"

    delete_resp = await client.post(
        "/api/agent/chat",
        headers=HEADERS,
        json={"sessionId": session_id, "message": MSG_DELETE},
    )
    assert delete_resp.status_code == 200, f"delete intent failed: {delete_resp.text}"
    delete_data = delete_resp.json()["data"]
    assert delete_data["requiresConfirmation"] is True, delete_data
    assert delete_data["pendingAction"]["toolName"] == "news.delete_my_news", delete_data
    action_id = delete_data["pendingAction"]["actionId"]

    confirm_resp = await client.post(f"/api/agent/actions/{action_id}/confirm", headers=HEADERS)
    assert confirm_resp.status_code == 200, f"confirm delete failed: {confirm_resp.text}"

    # Verify deletion
    detail = await client.get(f"/api/news/my/detail?id={news_id}", headers=HEADERS)
    assert detail.status_code == 404, f"news should be deleted, got {detail.status_code}: {detail.text}"
    return True


async def test_stream_events(client, session_id: str):
    """Verify SSE stream events are well-formed."""
    async with client.stream(
        "POST",
        "/api/agent/chat/stream",
        headers=HEADERS,
        json={"sessionId": session_id, "message": MSG_STREAM},
    ) as stream_resp:
        assert stream_resp.status_code == 200
        body = ""
        async for chunk in stream_resp.aiter_text():
            body += chunk

    events_found = []
    for event_name in ("message_start", "message_chunk", "message_end"):
        if f"event: {event_name}" in body:
            events_found.append(event_name)
    assert "message_start" in events_found, f"missing message_start: {body[:500]}"
    assert "message_chunk" in events_found, f"missing message_chunk: {body[:500]}"
    assert "message_end" in events_found, f"missing message_end: {body[:500]}"
    return events_found


async def test_my_list_intent(client, session_id: str):
    """List 'my published news' intent returns valid results."""
    resp = await client.post(
        "/api/agent/chat",
        headers=HEADERS,
        json={"sessionId": session_id, "message": "列出我最近发布的新闻"},
    )
    assert resp.status_code == 200, f"my_list failed: {resp.text}"
    data = resp.json()["data"]
    assert "reply" in data or data.get("reply") is not None
    # Should not require confirmation for read-only action
    assert data["requiresConfirmation"] is False
    return data


async def test_login_required():
    """Unauthenticated requests should get login prompt."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver", timeout=30) as client:
        resp = await client.post(
            "/api/agent/chat",
            json={"message": "hello"},
        )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert "登录" in data["reply"], f"should ask for login: {data}"
        return True


async def main():
    fake = FakeLLM()
    agent_router.agent_service.llm_provider = fake
    agent_router.agent_service.agent_memory_manager.llm_provider = fake

    results = {
        "passed": [],
        "failed": [],
    }

    def record(name: str, ok: bool, detail: str = ""):
        if ok:
            results["passed"].append(name)
        else:
            results["failed"].append((name, detail))

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver", timeout=120) as client:
        # Create a session for the main flow
        session_resp = await client.post("/api/agent/sessions", headers=HEADERS, json={"title": "step11-regression"})
        assert session_resp.status_code == 200, session_resp.text
        session_id = session_resp.json()["data"]["sessionId"]

        # 1. Publish
        try:
            news_id = await test_publish_flow(client, session_id)
            record("publish_flow", True, f"newsId={news_id}")
        except Exception as e:
            record("publish_flow", False, str(e))
            news_id = None

        # 2. Load published news into draft
        if news_id:
            try:
                await test_load_published_news_into_draft(client, session_id, news_id)
                record("load_published_draft", True, "")
            except Exception as e:
                record("load_published_draft", False, str(e))

        # 3. Update confirm flow
        try:
            await test_update_confirm_flow(client, session_id)
            record("update_confirm_flow", True, "")
        except Exception as e:
            record("update_confirm_flow", False, str(e))

        # 4. Cancel flow (create a new news for this)
        cancel_news_id = None
        try:
            cancel_news_id = await test_publish_flow(client, session_id)
            await test_cancel_flow(client, session_id, cancel_news_id)
            record("cancel_flow", True, "")
        except Exception as e:
            record("cancel_flow", False, str(e))

        # 5. Draft expiry of pending actions
        expiry_news_id = None
        try:
            expiry_news_id = await test_publish_flow(client, session_id)
            await test_draft_expires_pending_actions(client, session_id, expiry_news_id)
            record("draft_expiry", True, "")
        except Exception as e:
            record("draft_expiry", False, str(e))

        # 6. Delete confirm flow (create new news for this)
        del_news_id = None
        try:
            del_news_id = await test_publish_flow(client, session_id)
            await test_delete_confirm_flow(client, session_id, del_news_id)
            record("delete_confirm_flow", True, "")
        except Exception as e:
            record("delete_confirm_flow", False, str(e))

        # 7. Stream events
        try:
            events = await test_stream_events(client, session_id)
            record("stream_events", True, f"events={events}")
        except Exception as e:
            record("stream_events", False, str(e))

        # 8. My list
        try:
            await test_my_list_intent(client, session_id)
            record("my_list_intent", True, "")
        except Exception as e:
            record("my_list_intent", False, str(e))

        # Cleanup
        await client.delete(f"/api/agent/sessions/{session_id}", headers=HEADERS)

    # 9. Login required
    try:
        await test_login_required()
        record("login_required", True, "")
    except Exception as e:
        record("login_required", False, str(e))

    print(json.dumps(results, ensure_ascii=False, indent=2))

    if results["failed"]:
        print(f"\nFAILURES: {len(results['failed'])}")
        for name, detail in results["failed"]:
            print(f"  - {name}: {detail}")
        sys.exit(1)
    else:
        print(f"\nAll {len(results['passed'])} tests passed.")


if __name__ == "__main__":
    asyncio.run(main())
