# Plan: replace deprecated items (Python 3.10+ / 3.12)

**Inventory:** see `DEPRECATION.md`.

## Evaluation (short)

| Area | Difficulty | Risk | Why |
|------|------------|------|-----|
| **`loop=` removal + `Queue()`** | Medium | Medium–high | Touches core ESL I/O; must stay correct across the background thread and `run_coroutine_threadsafe` call sites. |
| **`just_yield()` / `@asyncio.coroutine`** | Low | Low | Replace with a normal `async def` that yields control (e.g. `await asyncio.sleep(0)`), then delete the decorator. |
| **`get_connection()` / `get_event_loop()`** | Medium | Medium | Behavior must match today: a usable loop when callers pass `loop=None`, without relying on deprecated implicit main-thread loops. |
| **`distutils.spawn` → `shutil.which`** | Low | Low | Single test helper; stdlib-only. |
| **`@pytest.yield_fixture` → `@pytest.fixture`** | Low | Low | Mechanical rename; same yield semantics. |
| **`six` → `urllib.parse`** | Low | Low | One import in `protocol.py`; drops undeclared dependency if nothing else needs `six`. |
| **`Session.broadcast()`** | Policy | Low–medium | Either remove and document breaking change, or keep thin wrapper calling `execute()` and drop the warning once callers are migrated. |

**Rough order of effort:** asyncio sweep (largest) → small test/import cleanups → API policy for `broadcast` → bump `python_requires`, classifiers, and CI to 3.10+ (or 3.12 only) after tests pass.

## Plan (simple, direct)

1. **Asyncio: drop `loop=` and legacy coroutine**
   - In `switchio/loop.py`, `switchio/connection.py`, `switchio/models.py`, `switchio/protocol.py`, and `tests/test_connection.py`, remove every `loop=` argument from APIs that dropped it in 3.10 (`ensure_future`, `wait_for`, `wait`, `wrap_future`, etc.).
   - Replace `asyncio.Queue(loop=loop)` with `asyncio.Queue()` and rely on the loop that is **running** when the queue is created (ensure `InboundProtocol` is still constructed only after the dedicated loop exists, as today).
   - Replace `just_yield()` with an `async def` helper using `await asyncio.sleep(0)` (or equivalent) and remove `@asyncio.coroutine`.

2. **`get_connection()` loop acquisition**
   - When `loop` is `None`, create or reuse a loop in a way that matches this package’s threading model (e.g. `new_event_loop()` where appropriate, or require callers to pass `loop`—pick one strategy and document it). Avoid `asyncio.get_event_loop()` as the default path for “no loop yet.”

3. **Tests and hygiene**
   - `tests/conftest.py`: replace `distutils.spawn.find_executable` with `shutil.which`.
   - Replace `@pytest.yield_fixture` with `@pytest.fixture` in `tests/conftest.py` and `tests/apps/conftest.py`.
   - `switchio/protocol.py`: `from urllib.parse import unquote` (drop `six` if unused elsewhere).

4. **`utils.all_tasks` / `current_task`**
   - If the new minimum Python is ≥3.7, remove the `Task.all_tasks` / `Task.current_task` fallbacks and use `asyncio.all_tasks` / `asyncio.current_task` only (optional cleanup).

5. **`Session.broadcast()`**
   - Decide: **(A)** remove the method in a major version, or **(B)** reimplement using `execute()` and deprecate for one release, or **(C)** keep as a documented alias without warning. Record the choice in changelog/README.

6. **Packaging and CI**
   - Set `python_requires` and Trove classifiers to the new minimum (e.g. `>=3.10`).
   - Update `.github/workflows/python-app.yml` (and any Travis config if still used) to the supported matrix.
   - Run the full test suite on 3.10 and 3.12 at least once before release.

7. **Verify**
   - Grep for `loop=`, `get_event_loop`, `distutils`, `yield_fixture`, `@asyncio.coroutine`, `six.moves`, and `broadcast` warnings to confirm nothing intended is left.

**Success criteria:** clean run on target Pythons with no `DeprecationWarning` from the items above (except any you deliberately keep), and CI aligned with `python_requires`.
