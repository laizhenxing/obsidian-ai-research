import pytest
from src.post_cache import PostCache


def test_merge_new_post(tmp_path):
    cache = PostCache(str(tmp_path / "cache.json"))
    posts = [
        {
            "permalink": "/r/test/comments/1",
            "title": "Hello",
            "subreddit": "test",
            "score": 10,
            "num_comments": 2,
            "url": "",
            "selftext": "body",
            "author": "u1",
            "created_utc": 1710000000.0,
        }
    ]
    new, updated = cache.merge(posts)
    assert len(new) == 1
    assert len(updated) == 0
    assert "/r/test/comments/1" in cache._data


def test_merge_updates_existing_post(tmp_path):
    cache = PostCache(str(tmp_path / "cache.json"))
    cache.merge(
        [
            {
                "permalink": "/r/test/comments/1",
                "title": "Hello",
                "subreddit": "test",
                "score": 10,
                "num_comments": 2,
                "url": "",
                "selftext": "body",
                "author": "u1",
                "created_utc": 1710000000.0,
            }
        ]
    )
    new, updated = cache.merge(
        [
            {
                "permalink": "/r/test/comments/1",
                "title": "Hello updated",
                "subreddit": "test",
                "score": 15,
                "num_comments": 5,
                "url": "",
                "selftext": "body updated",
                "author": "u1",
                "created_utc": 1710000000.0,
            }
        ]
    )
    assert len(new) == 0
    assert len(updated) == 1
    assert cache._data["/r/test/comments/1"]["score"] == 15
    assert cache._data["/r/test/comments/1"]["num_comments"] == 5


def test_get_today_new(tmp_path):
    cache = PostCache(str(tmp_path / "cache.json"))
    cache.merge(
        [
            {
                "permalink": "/r/test/comments/1",
                "title": "Today",
                "subreddit": "test",
                "score": 1,
                "num_comments": 0,
                "url": "",
                "selftext": "",
                "author": "u1",
                "created_utc": 1710000000.0,
            }
        ]
    )
    assert len(cache.get_today_new()) == 1
