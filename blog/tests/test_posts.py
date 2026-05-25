import pytest
from django.test import Client

from blog.models import Post, Tag, User


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def user(db):
    return User.objects.create(
        username="alice",
        email="alice@example.com",
        display_name="Alice",
    )


@pytest.mark.django_db
def test_list_posts_returns_published(client, user):
    tag = Tag.objects.create(name="Python", slug="python")
    post = Post.objects.create(author=user, title="Hello", body="World")
    post.tags.add(tag)
    Post.objects.create(author=user, title="Draft", body="...", is_published=False)

    response = client.get("/api/posts")

    assert response.status_code == 200
    data = response.json()
    titles = [p["title"] for p in data]
    assert "Hello" in titles
    assert "Draft" not in titles


@pytest.mark.django_db
def test_get_post_returns_detail(client, user):
    post = Post.objects.create(author=user, title="Hello", body="World")

    response = client.get(f"/api/posts/{post.id}")

    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Hello"
    assert data["author"]["username"] == "alice"
    assert data["comments"] == []


@pytest.mark.django_db
def test_list_posts_query_efficiency(client, user, django_assert_num_queries):
    # Create multiple posts and tags
    tag1 = Tag.objects.create(name="T1", slug="t1")
    tag2 = Tag.objects.create(name="T2", slug="t2")
    for i in range(10):
        p = Post.objects.create(author=user, title=f"Post {i}", body="...")
        p.tags.add(tag1, tag2)

    # Calling list posts should take exactly 2 queries:
    # 1. Fetch posts select_related author
    # 2. Prefetch tags
    with django_assert_num_queries(2):
        response = client.get("/api/posts")
        assert response.status_code == 200
        assert len(response.json()) == 10


@pytest.mark.django_db
def test_get_post_detail_query_efficiency(client, user, django_assert_num_queries):
    post = Post.objects.create(author=user, title="Hello", body="World")
    # Add comments
    from blog.models import Comment
    for i in range(5):
        Comment.objects.create(post=post, author=user, body=f"Comment {i}")

    # Calling get post details should take exactly 4 queries:
    # 1. Fetch post + author (1 query)
    # 2. Update view count (1 query)
    # 3. Prefetch tags (1 query)
    # 4. Fetch comments + authors (1 query)
    with django_assert_num_queries(4):
        response = client.get(f"/api/posts/{post.id}")
        assert response.status_code == 200
        data = response.json()
        assert len(data["comments"]) == 5

