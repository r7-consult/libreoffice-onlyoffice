"""Static contract checks for document-scoped context-menu contributions."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HEADER = (ROOT / "src/context_menu.hxx").read_text()
SOURCE = (ROOT / "src/context_menu.cxx").read_text()
PROTOCOL = (ROOT / "src/protocol_adapter.cxx").read_text()
PANEL = (ROOT / "src/plugin_panel.cxx").read_text()

assert "setContextMenuItems(const std::string& sessionKey" in HEADER
assert "const std::string& sessionKey);" in HEADER
assert "explicit Interceptor(std::string sessionKey)" in SOURCE
assert ": m_sessionKey(std::move(sessionKey))" in SOURCE
assert "itemCache()[sessionKey] = std::move(items);" in SOURCE
assert "itemCache().find(m_sessionKey)" in SOURCE
assert "for (const auto& kv : itemCache())" not in SOURCE
assert 'setContextMenuItems(sessionKey, std::move(items));' in PROTOCOL
assert 'attachContextMenu(frame->getController(), sessionKey);' in PANEL
assert 'attachContextMenuToFrame(m_xFrame, m_sessionKey);' in PANEL
assert 'if (m_attached && !m_sessionKey.empty())' in PANEL
assert PANEL.index('if (m_attached && !m_sessionKey.empty())') < PANEL.index('attachContextMenuToFrame(m_xFrame, m_sessionKey);')
assert 'if (!web)' in PANEL
assert PANEL.index('if (!web)') < PANEL.index('m_attached = true;')

print("check_context_menu_isolation: PASS")
