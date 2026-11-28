from: WP-M6
target: tests/api/test_contract.py
owner: WP-P1
blocking: no
reason: |
  `test_review_feedback_and_dismiss` asserts the old stub behaviour: it expects
  `POST /v1/feedback` to return 503 `overlay_unavailable` because
  `learning.apply_feedback` raised `NotImplementedError`. WP-M6 has implemented
  `apply_feedback` (UC-06, ADR-0017), so an empty feedback request now legitimately
  resolves the open item and returns 200 `{"applied": [], "item_status": "resolved"}`.
  The test's later `dismiss` call therefore hits `already_closed` (409), not 200.
  This is the only known full-suite failure on branch wp/WP-M6-learning and it is
  owned by WP-P1, so it is not edited from here (R-51).
proposal: |
  Replace the body of `test_review_feedback_and_dismiss` with:

      def test_review_feedback_and_dismiss(client):
          client.post("/v1/understand", json={"text": "hello", "pack": "xx-mini"})
          assert len(client.get("/v1/review", params={"pack": "xx-mini"}).json()["items"]) == 1

          # empty feedback resolves the item (no corrections, no intent)
          response = client.post("/v1/feedback", json={"message_id": "m1", "reviewer": "r"})
          assert response.status_code == 200
          assert response.json() == {"applied": [], "item_status": "resolved"}
          assert client.get("/v1/review", params={"pack": "xx-mini"}).json()["items"] == []
          assert client.post("/v1/review/m1/dismiss").status_code == 409  # already_closed

          # re-queue and dismiss
          client.post("/v1/understand", json={"text": "hello", "pack": "xx-mini"})
          assert client.post("/v1/review/m1/dismiss").json()["item_status"] == "dismissed"
          assert client.post("/v1/review/missing/dismiss").status_code == 404

  Optional hardening in the same fixture (not required by the failing assertion):
  add `"state": tmp_path / "state"` to the `paths.model_copy(update=...)` in the
  `StubPipeline.cfg` so a future feedback test with real corrections writes the
  overlay under pytest's tmp_path instead of the repository's `state/`.
test: tests/learning/test_loop_end_to_end.py (WP-M6's implementation is covered there and green)
