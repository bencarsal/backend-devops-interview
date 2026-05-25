# Developer Notes & Improvements

This document summarizes the changes made to turn the prototype into a production-ready application, focusing on Developer Experience (DX), Performance, and Production Readiness.

---

## 1. What I Did and Why

### A. Developer Experience (DX)
- **Environment Variables Support**: Configured [settings.py](file:///proyectos/python/pruebas_cv/backend-devops-interview/core/settings.py) to read settings (`SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, and `DATABASES`) from environment variables using `python-dotenv`.
- **Credential Integration**: Integrated local postgres credentials in `.env` file to run project locally.
- **Git Hygiene**: Added `.env` to `.gitignore` while providing a template in `.env.example`.
- **Dependency Management**: Added `python-dotenv` and `gunicorn` dependencies.

### B. Performance Optimization
- **N+1 Query Resolutions**:
  - `/api/posts`: Used `select_related('author')` and `prefetch_related('tags')`.
  - `/api/posts/by-tag/{slug}`: Rewrote the query to filter directly on `Post` while using `select_related` and `prefetch_related`.
  - `/api/posts/{id}`: Optimized comment fetching to load the comments and their authors in a single query via `Comment.objects.filter(post=post).select_related('author')`.
- **User Detail Counts**: Annotating `post_count` and `comment_count` in a single query via `Count` with `distinct=True` inside `/api/users/{id}` and `/api/users/find`, fallbacking gracefully if the user object wasn't annotated.
- **Database Indexes**:
  - Added an index on `User.email` to speed up email lookups (`db_index=True`).
  - Added a composite index on `Post` for `(is_published, -created_at)` to support rapid pagination, sorting, and tag listings.
  - Added a functional `GinIndex` on `Post` (`title` and `body`) via `SearchVector` to allow PostgreSQL to run rapid Full-Text Searches (FTS).
- **Endpoint Search Optimization**: Integrated PostgreSQL Full-Text Search (`SearchVector`) inside `/api/posts/search` utilizing the functional GIN index.
- **Fast Seeding**: Wrapped the comment creation loop in `seed.py` within a single `transaction.atomic()` block. This reduces database transaction overhead from 500 separate commits to just 1, reducing comments seed time.

### C. Production Readiness
- **Production Containerization**: Created a multi-stage, lightweight [Dockerfile](Dockerfile) utilizing Python 3.14-slim and uv for fast dependency installing, running the app via Gunicorn.
- **Multi-container Orchestration**: Created a [docker-compose.yml](docker-compose.yml) linking the web app to a Postgres 16 container, complete with health checks.
- **Continuous Integration**: Created a [.github/workflows/ci.yml](.github/workflows/ci.yml) workflow running Ruff lints and pytest tests on PR/push using a PostgreSQL service container.

---

## 2. What I Deliberately Didn't Do

- **Pagination**: The GET `/api/posts` endpoint returns all published posts. With 100k posts, this consumes large amounts of memory and network bandwidth. However, changing the API contract to enforce pagination (e.g. limit/offset or cursor-based) would break compatibility with consumers expecting a list. We kept the list format but optimized the database queries.
- **Advanced Caching**: Did not introduce Redis for caching (e.g. post detail responses or tag counts) to keep the architecture simple.
- **Authentication**: Left out authentication/authorization as specified in non-goals.

---

## 3. What I'd Do Next (If I Had Another Day)

1. **Add Pagination**: Modify the Ninja schemas to support paginated lists using Django Ninja's built-in `Pagination` class to limit memory/serialization overhead.
2. **Database View Count Buffering**: Currently, fetching post details updates the `view_count` (`post.view_count += 1; post.save()`) directly in the main thread. On a high-traffic site, this causes locking overhead. I would buffer view updates using Redis or celery tasks to update in batches.
3. **Database Migration Lock Safeguards**: Creating indices on large tables (`Post` with 100k+ rows) can lock the table. I'd use `CREATE INDEX CONCURRENTLY` using a custom migration migration operation or run migrations during a maintenance window.
