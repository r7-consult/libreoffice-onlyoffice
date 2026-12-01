"""Static contract checks for HostService lifecycle and plugin isolation.

The behaviour-level rules (bounded creation budget, duplicate failure signals) are executed by
tests/load_state_check.cxx; this file only pins where those pieces are wired.
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "src/host_service.cxx").read_text()
HEADER = (ROOT / "src/host_service.hxx").read_text()
BUDGET = (ROOT / "src/session_budget.hxx").read_text()


def section(start: str, end: str) -> str:
    return SOURCE.split(start, 1)[1].split(end, 1)[0]


acquire = section("WebHost* HostService::acquire", "void HostService::release")
create = section("WebHost* HostService::createSession", "WebHost* HostService::acquire")
release = section("void HostService::release", "WebHost* HostService::find")
failure = section("void HostService::markFailed", "std::vector<std::string> HostService::pluginIds")

# First acquire creates and stores a session with all plugin-specific inputs.
assert "m_sessions.find(sessionKey)" in acquire
assert "Session s;" in acquire
assert "s.pageUrl = pageUrl;" in acquire
assert "s.dataDir = dataDir;" in acquire
assert "s.installDir = installDir;" in acquire
assert "m_sessions.emplace(sessionKey, std::move(s))" in acquire
assert "return createSession(sessionKey, it->second" in acquire

# A healthy session is reattached and shown without creating or navigating again.
reuse = acquire.split("Session& s = it->second", 1)[1]
assert "s.budget.attach(s.web != nullptr)" in reuse
assert "case SessionBudget::Decision::Reattach" in reuse
assert "case SessionBudget::Decision::Recreate" in reuse
assert "case SessionBudget::Decision::Closed" in reuse
assert "s.web->reparent(parentHandle);" in reuse
assert "s.web->setVisible(true);" in reuse
assert "createSession(sessionKey, s" not in reuse.split("// Reuse:", 1)[1]
assert "s.web->navigate" not in reuse.split("// Reuse:", 1)[1]

# A closed session is dropped, never rebuilt in place; downstream consumers hold keys, not pointers.
closed = reuse.split("case SessionBudget::Decision::Closed", 1)[1]
assert "m_sessions.erase(it);" in closed.split("return nullptr;", 1)[0]
assert 'logEvent("webhost", "session-closed", sessionKey);' in closed

# Release parks the existing browser while retaining the session for reattach.
assert "if (it == m_sessions.end() || !it->second.web)" in release
assert "it->second.web->setVisible(false);" in release
assert "it->second.web->reparent(nullptr);" in release
assert "m_sessions.erase" not in release

assert "void release(const std::string& sessionKey);" in HEADER
assert "WebHost* find(const std::string& sessionKey);" in HEADER
assert "void markFailed(const std::string& sessionKey);" in HEADER
assert "SessionBudget budget;" in HEADER
assert "#include \"session_budget.hxx\"" in HEADER

# The creation budget has one owner; failure marks it, creation resets the "last browser failed" flag.
assert "int createFailures" not in HEADER
assert "bool failed" not in HEADER
assert "static constexpr int kMaxFailures = 3;" in BUDGET
assert "it->second.budget.failed();" in failure
assert "budget.failures()" in failure
assert "s.budget.created();" in create
assert "s.web.reset();" in create
assert "s.web.reset(createWebHost(parentHandle, s.dataDir));" in create
assert "s.createCount++;" in create

# Session identity stays one string key. Unsaved models derive a pointer token without a second cache.
assert "std::map<std::string, Session> m_sessions;" in HEADER
assert "m_unsavedKeys" not in HEADER
assert "unsaved-" in SOURCE
assert 'return pluginId + "|untitled";' in SOURCE
assert "[sessionKey](const std::string& json)" in create
assert "onPageMessage(sessionKey, json)" in create
assert "[sessionKey]()" in create
assert "markFailed(sessionKey)" in create
assert 'mapFolder(s.pluginId + ".plugin.invalid", s.installDir)' in create

print("check_host_service_lifecycle: PASS")
