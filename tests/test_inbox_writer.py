from src.inbox_writer import InboxWriter


def test_render_creates_inbox_note(tmp_path):
    writer = InboxWriter(str(tmp_path), "Inbox/Reddit Inbox.md")
    posts = [
        {
            "title": "Test Post",
            "subreddit": "test",
            "score": 42,
            "num_comments": 7,
            "permalink": "https://reddit.com/r/test/comments/1",
            "url": "",
            "selftext": "Some body text",
            "author": "u1",
            "first_seen_at": "2026-06-29T09:00:00",
            "last_updated_at": "2026-06-29T09:00:00",
        }
    ]
    path = writer.render(posts, {}, "2026-06-29T09:00:00")
    assert path.exists()
    content = path.read_text(encoding="utf-8")
    assert "Test Post" in content
    assert "r/test" in content
    assert "Reddit Inbox" in content
