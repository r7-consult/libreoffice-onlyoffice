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
release = section("void HostService::release", "void HostService::parkAttachment")
park = section("void HostService::parkAttachment", "WebHost* HostService::find")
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

# Every acquire replaces the attachment ID, with a counter independent of session erasure.
assert "std::uint64_t m_lastAttachmentId = 0;" in HEADER
assert acquire.index("attachmentId = ++m_lastAttachmentId;") < acquire.index("m_sessions.find(sessionKey)")
assert "s.attachmentId = attachmentId;" in acquire.split("m_sessions.emplace", 1)[0]
assert "s.attachmentId = attachmentId;" in reuse.split("s.budget.attach", 1)[0]

# Off-thread Linux disposal queues only the key and ID. Recorded UI-thread and Windows callers park inline.
assert "m_sessions" not in release
assert "#if defined(__linux__)" in release
assert "if (!onMainThread())" in release
assert "postToMainThread([sessionKey, attachmentId]" in release
assert "HostService::instance().parkAttachment(sessionKey, attachmentId);" in release
assert "return;" in release.split("postToMainThread", 1)[1].split("#endif", 1)[0]
assert "parkAttachment(sessionKey, attachmentId);" in release.split("#endif", 1)[1]

# A missing session or stale ID returns before GTK; only the current attachment parks.
stale_guard = "if (it == m_sessions.end() || it->second.attachmentId != attachmentId || !it->second.web)"
assert "m_sessions.find(sessionKey)" in park.split(stale_guard, 1)[0]
assert "return;" in park.split(stale_guard, 1)[1].split("it->second.web->setVisible(false);", 1)[0]
assert "it->second.web->reparent(nullptr);" in park.split("it->second.web->setVisible(false);", 1)[1]
assert "m_sessions.erase" not in park

assert "void release(const std::string& sessionKey, std::uint64_t attachmentId);" in HEADER
assert "WebHost* find(const std::string& sessionKey);" in HEADER
assert "void markFailed(const std::string& sessionKey, FailureKind kind);" in HEADER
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
assert "[sessionKey, kind]()" in create
assert "markFailed(sessionKey, kind)" in create
assert 'mapFolder(s.pluginId + ".plugin.invalid", s.installDir)' in create

print("check_host_service_lifecycle: PASS")
