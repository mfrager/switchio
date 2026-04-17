# Deprecation summary: Python 3.8 → 3.12 (switchio codebase)

This document lists **deprecated or removed** language/stdlib (and closely related test-stack) items that matter when moving from the **highest Python version called out in project metadata** (classifiers and CI currently emphasize through **3.8**) to **Python 3.12**. It is based on reading this repository’s source and on CPython/pytest release behavior; it does not modify application code.

## Project context

- `setup.py` declares `python_requires='>=3.6'` and Trove classifiers through **Python 3.8**; GitHub Actions still matrix **3.6–3.8**.
- The codebase predates modern asyncio style (explicit `loop=` arguments, `asyncio.get_event_loop()` at import/call time, and legacy coroutine helpers).

## 1. Deprecations declared inside switchio (not CPython)

| Item | Location | Notes |
|------|----------|--------|
| **`Session.broadcast()`** | `switchio/models.py` | Emits `DeprecationWarning`: FreeSWITCH `uuid_broadcast` behavior is considered unreliable; callers are directed toward **`Session.execute()`**. This is a **library-level** deprecation, independent of the Python version. |

## 2. CPython / `asyncio`: removed or tightened between 3.8 and 3.12

These are the main **stdlib** changes that intersect **actual usage** in this repo.

### 2.1 Removed in Python 3.10 (hard break if unchanged)

Python **3.10** removed the `loop` parameter from many `asyncio` APIs and removed generator-based “`asyncio` coroutines.” Anything in this project that still passes `loop=` to those APIs will raise **`TypeError`** on 3.10+.

| Deprecated / removed pattern | Where it appears in this repo |
|-------------------------------|--------------------------------|
| **`@asyncio.coroutine`** (generator-based asyncio coroutine) | `switchio/loop.py` — `just_yield()`; comment in source already notes legacy generator coroutines. **Removed in 3.10** (`asyncio.coroutine` / decorator-based `@asyncio.coroutine`). |
| **`asyncio.ensure_future(..., loop=...)`** | `switchio/connection.py`, `switchio/loop.py` |
| **`asyncio.wait_for(..., loop=...)`** | `switchio/connection.py`, `switchio/models.py` |
| **`asyncio.wait(..., loop=...)`** | `switchio/loop.py`, `tests/test_connection.py` |
| **`asyncio.wrap_future(..., loop=...)`** | `switchio/connection.py` |
| **`asyncio.Queue(loop=...)`** | `switchio/protocol.py` |

**Migration direction (conceptual):** use native `async def`/`await` coroutines only, bind work to the **running** loop (`asyncio.get_running_loop()` from coroutines/callbacks running on that loop), and drop explicit `loop=` arguments per [Python 3.10 asyncio changes](https://docs.python.org/3/whatsnew/3.10.html#removed) and related issues (e.g. bpo-42392).

### 2.2 `asyncio.get_event_loop()` behavior and warnings (3.10 → 3.12)

| Pattern | Where it appears | Notes |
|---------|------------------|--------|
| **`asyncio.get_event_loop()`** when no loop is running / implicit loop creation | `switchio/connection.py` — `get_connection()` uses `loop or asyncio.get_event_loop()` | From **3.10** onward, relying on implicit loop creation or calling from contexts without a running loop is **deprecated** and increasingly discouraged; **3.12** continues tightening this story (see CPython issues around finishing `get_event_loop()` deprecation). Prefer **`asyncio.new_event_loop()`** / **`asyncio.set_event_loop()`** where a dedicated loop is intended, or **`asyncio.run()`** at app boundaries, and **`get_running_loop()`** inside coroutines. |

This repo’s design (dedicated background thread + explicit `self.loop`) is exactly the style that needs careful alignment with post-3.10 asyncio expectations.

### 2.3 `distutils` (stdlib): deprecated then removed

| Item | Where it appears | Notes |
|------|------------------|--------|
| **`from distutils import spawn`** | `tests/conftest.py` (`spawn.find_executable`) | **PEP 632**: `distutils` deprecated in **3.10**, **removed from the stdlib in 3.12**. Tests importing `distutils` fail on a stock 3.12 install unless a compatibility layer (e.g. setuptools vendored `distutils`, or replacing with **`shutil.which`**) is provided. |

### 2.4 `asyncio.Task` compatibility shim (informational)

| Item | Where it appears | Notes |
|------|------------------|--------|
| **`asyncio.Task.all_tasks` / `asyncio.Task.current_task`** fallbacks | `switchio/utils.py` | These were the pre-3.7 spellings; the code already prefers **`asyncio.all_tasks`** / **`asyncio.current_task`** when present. On 3.8+ the modern names exist, so the fallback is for **≤3.6**. Not a 3.12 regression, but the comment is stale relative to a 3.8 floor. |

## 3. Test tooling (not CPython, but typical on a 3.12 stack)

| Item | Where it appears | Notes |
|------|------------------|--------|
| **`@pytest.yield_fixture`** | `tests/conftest.py`, `tests/apps/conftest.py` | **Deprecated since pytest 6.2** in favor of **`@pytest.fixture`** with the same `yield` pattern. Modern pytest on a 3.12 environment may warn more visibly. |

## 4. Third-party import worth noting

| Item | Where it appears | Notes |
|------|------------------|--------|
| **`six.moves.urllib.parse`** | `switchio/protocol.py` | Not a CPython deprecation; `six` is a Python 2/3 compatibility layer. **`urllib.parse.unquote`** is available in the stdlib on 3.8–3.12. `six` is **not** listed in `setup.py` `install_requires` (possible undeclared dependency if not pulled in transitively). |

## 5. References (online / upstream docs)

- Python **3.10** “What’s new” — asyncio `loop` parameter removals and related cleanup:  
  https://docs.python.org/3/whatsnew/3.10.html  
- **PEP 632** — Deprecating `distutils`:  
  https://peps.python.org/pep-0632/  
- Pytest deprecations (including `yield_fixture`):  
  https://docs.pytest.org/en/stable/deprecations.html  

---

**Bottom line:** Moving this tree to **Python 3.12** is blocked or noisy primarily by **`asyncio` API surface from before 3.10** (`loop=` kwargs, `@asyncio.coroutine`, `Queue(loop=...)`, and `get_event_loop()` usage patterns), by **`distutils` in tests**, and optionally by **pytest**’s deprecated **`yield_fixture`**. Separately, **`Session.broadcast()`** is deprecated by the project itself for FreeSWITCH-related reasons.
