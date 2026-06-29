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


def test_parse_number_handles_decimal_k():
    assert RedditEdgeFetcher._parse_number("1.2k") == 1200


def test_parse_number_handles_plain_int():
    assert RedditEdgeFetcher._parse_number("42") == 42


def test_fetch_subreddits_closes_once_after_loop():
    fetcher = RedditEdgeFetcher.__new__(RedditEdgeFetcher)
    fetcher._launch = MagicMock()
    fetcher.close = MagicMock()
    fetcher._get_page = MagicMock()
    fetcher._fetch_from_page = MagicMock(return_value=[{"title": "post"}])

    result = fetcher.fetch_subreddits(["python", "javascript"], limit=4)

    fetcher._launch.assert_called_once()
    assert fetcher._fetch_from_page.call_count == 2
    fetcher.close.assert_called_once()
    assert len(result) == 2


def test_search_reddit_url_encodes_query():
    fetcher = RedditEdgeFetcher.__new__(RedditEdgeFetcher)
    fetcher._launch = MagicMock()
    fetcher.close = MagicMock()
    fetcher._get_page = MagicMock()
    fetcher._fetch_from_page = MagicMock(return_value=[])

    fetcher.search_reddit("machine learning", limit=10)

    args, _ = fetcher._fetch_from_page.call_args
    url = args[1]
    assert "q=machine+learning" in url
