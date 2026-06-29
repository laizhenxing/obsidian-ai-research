from unittest.mock import MagicMock
from src.reddit_edge_fetcher import RedditEdgeFetcher


def test_parse_post_extracts_fields():
    fetcher = RedditEdgeFetcher.__new__(RedditEdgeFetcher)

    elements = {
        "a[slot='title']": MagicMock(
            inner_text=MagicMock(return_value="My Post Title")
        ),
        "h3": MagicMock(inner_text=MagicMock(return_value="")),
        "a[href^='/r/']": MagicMock(
            inner_text=MagicMock(return_value="r/test")
        ),
        "faceplate-number": MagicMock(
            inner_text=MagicMock(return_value="42")
        ),
        "a[href*='comments']": MagicMock(
            inner_text=MagicMock(return_value="7 comments"),
            get_attribute=MagicMock(return_value="/r/test/comments/1/my_post/"),
        ),
        "a[href^='/user/']": MagicMock(
            inner_text=MagicMock(return_value="u/author")
        ),
        "[slot='text-body']": MagicMock(
            inner_text=MagicMock(return_value="Body text")
        ),
    }

    def make_locator(selector):
        loc = MagicMock()
        loc.first = elements.get(selector, MagicMock())
        return loc

    article = MagicMock()
    article.locator.side_effect = make_locator

    post = fetcher._parse_post(article)
    assert post["title"] == "My Post Title"
    assert post["subreddit"] == "test"
    assert post["score"] == 42
