from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "src/webhost_linux.cxx").read_text()
SOURCE_HEADER = (ROOT / "src/webhost_linux.hxx").read_text()
CONFIG = (ROOT / "src/plugin_config.cxx").read_text()
PROTOCOL = (ROOT / "src/protocol_adapter.cxx").read_text()
PROTOCOL_HEADER = (ROOT / "src/protocol_adapter.hxx").read_text()
HOST_HEADER = (ROOT / "src/host_service.hxx").read_text()
CONTEXT_MENU = (ROOT / "src/context_menu.cxx").read_text()
PANEL = (ROOT / "src/plugin_panel.cxx").read_text()
HOST = (ROOT / "src/host_service.cxx").read_text()

# Permissions: plugin-declared permissions are the only ones honoured.
assert 'out.permissionsDeclared = true;' in CONFIG
assert 'if (!cfg->permissionsDeclared)' in PROTOCOL
assert 'permission == "document.read" || permission == "document.edit" || permission == "menu"' in PROTOCOL

# Embedding: the view is reffed before GTK reparenting and unreffed once.
assert 'g_object_ref(m_view);' in SOURCE
assert SOURCE.index('g_object_ref(m_view);') < SOURCE.index('g_object_unref(m_view);', SOURCE.index('g_object_ref(m_view);'))

assert 'bool ensureX11Gtk()' in SOURCE
assert 'gdk_set_allowed_backends("x11")' in SOURCE
assert 'GDK_IS_X11_DISPLAY(display)' in SOURCE
assert 'if (!ensureX11Gtk())' in SOURCE
assert 'logEvent("webhost", "error", "WebKitGTK embedding needs GTK on an X11 or XWayland display")' in SOURCE
assert 'm_window = gtk_window_new(GTK_WINDOW_TOPLEVEL);' in SOURCE
assert 'gtk_plug_get_embedded(GTK_PLUG(plug))' in SOURCE
assert 'logEvent("webhost", "plug-rejected", "parent is not a GtkSocket");' in SOURCE
assert 'logEvent("webhost", "ready", "mode=floating");' in SOURCE
assert ': m_userDataDir(std::move(userDataDir)), m_width(960), m_height(720)' in SOURCE
assert 'm_width = 960;' not in SOURCE
assert 'if (m_window && !m_plug)' in SOURCE
# The undocked window keeps its size; only the view's size request follows the panel.
assert 'The undocked window deliberately keeps its size' in SOURCE
set_bounds = SOURCE.split('void WebHostLinux::setBounds', 1)[1].split('void WebHostLinux::setVisible', 1)[0]
assert 'gtk_window_resize' not in set_bounds
assert 'gtk_widget_set_size_request(GTK_WIDGET(m_view)' in set_bounds
try_plug = SOURCE.split('bool WebHostLinux::tryPlug', 1)[1].split('void WebHostLinux::showFloating', 1)[0]
assert 'GtkWidget* previousWindow = m_window;' in try_plug
assert 'gtk_container_remove(GTK_CONTAINER(previousWindow), GTK_WIDGET(m_view));' in try_plug
assert 'gtk_widget_destroy(previousWindow);' in try_plug
assert 'if (tryPlug(parent))' in SOURCE
assert 'Try the new parent even when currently undocked' in SOURCE
assert 'const Window parent = nativeParentHandle' in SOURCE

mapping = SOURCE.split('void WebHostLinux::mapFolder', 1)[1].split('void WebHostLinux::onScriptMessage', 1)[0]
assert 'for (auto& mapping : m_mappings)' in mapping
assert 'if (mapping.first == hostName)' in mapping
assert 'mapping.second = folder;' in mapping
assert 'return;' in mapping
assert mapping.index('mapping.second = folder;') < mapping.index('m_mappings.emplace_back(hostName, folder);')
assert SOURCE.index('for (const auto& mapping : m_mappings)') < SOURCE.index('void WebHostLinux::mapFolder')
scheme_lookup = SOURCE.split('void WebHostLinux::onUriSchemeRequest', 1)[1]
assert 'for (const auto& mapping : self->m_mappings)' in scheme_lookup
assert 'if (mapping.first == host)' in scheme_lookup

assert 'logEvent("panel", "fallback-floating", "no child XID; using an undocked window");' in PANEL
assert 'logEvent("panel", "error", "no native window handle");' not in PANEL
assert 'm_sessionKey = HostService::sessionKeyFor(m_xFrame, m_pluginId);' in PANEL
assert 'if (cfg.variationUrls.empty())' in PANEL
assert 'const std::string sessionPrefix = m_pluginId + "|";' in PANEL
assert 'm_sessionKey.rfind(sessionPrefix, 0) == 0' in PANEL
assert 'logEvent("panel", "error", "invalid session key");' in PANEL
assert 'pluginDataDir(m_pluginId, docKey)' in PANEL
assert 'HostService::instance().release(m_sessionKey)' in PANEL
assert 'const std::string legacyKey = legacyPathToken(savedUrl);' in PANEL
assert 'if (docKey != pathToken(savedUrl))' in PANEL
assert 'session key does not match saved URL' in PANEL
assert 'if (oldExists && !newExists)' in PANEL
assert 'if (ec)' in PANEL
assert 'data-dir-migration-query-failed' in PANEL
assert 'std::filesystem::is_directory(oldDir, ec)' in PANEL
assert 'std::filesystem::is_directory(newDir, ec)' in PANEL
assert 'std::filesystem::rename(oldDir, newDir, ec);' in PANEL
assert 'else if (oldExists && newExists && oldDir != newDir)' in PANEL

assert 'logEvent("webhost", "loaded")' in SOURCE
assert 'logEvent("webhost", "load-failed", details)' in SOURCE
assert 'g_signal_connect(m_view, "web-process-terminated", G_CALLBACK(onWebProcessTerminated), this);' in SOURCE
assert 'void WebHostLinux::onWebProcessTerminated' in SOURCE
load_failed = SOURCE.split('gboolean WebHostLinux::onLoadFailed', 1)[1].split('void WebHostLinux::onWebProcessTerminated', 1)[0]
assert 'm_onFailure' not in load_failed
terminated = SOURCE.split('void WebHostLinux::onWebProcessTerminated', 1)[1].split('// The state reserved the load itself', 1)[0]
assert 'WEBKIT_WEB_PROCESS_TERMINATED_BY_API' in terminated
# Renderer recovery goes through the bounded LoadState budget instead of an unbounded reload flag.
assert 'm_reloading' not in SOURCE
assert 'webkit_web_view_reload' not in SOURCE
assert 'self->m_load.readyCrash(attempt)' in terminated
assert 'self->m_load.terminated(url, attempt)' in terminated
assert 'm_onFailure' not in terminated
assert 'self->applyLoadAction(action, url);' in terminated
apply_action = SOURCE.split('void WebHostLinux::applyLoadAction', 1)[1].split('void WebHostLinux::reportFailure', 1)[0]
assert 'case LoadState::Action::Failed:' in apply_action
assert apply_action.index('case LoadState::Action::Failed:') < apply_action.index('reportFailure();')

# Renderer exhaustion replaces the dead blank view with a readable failure page. The page load itself
# must not be mistaken for a successful plugin load.
failure_page = SOURCE.split('void WebHostLinux::showFailurePage', 1)[1].split(
    'void WebHostLinux::reportFailure', 1)[0]
assert 'void showFailurePage(const std::string& url);' in SOURCE_HEADER
assert 'bool m_failurePage = false;' in SOURCE_HEADER
assert 'webkit_web_view_load_html(m_view, html.c_str(), "pluginhost://error");' in failure_page
assert 'logEvent("webhost", "failure-page", url);' in failure_page
assert 'Plugin host could not load the plugin' in failure_page
assert 'm_failurePage = true;' in failure_page
assert apply_action.index('logEvent("webhost", "recovery-exhausted", url);') < \
    apply_action.index('showFailurePage(url);')
assert apply_action.index('showFailurePage(url);') < apply_action.index('reportFailure();')
assert 'self->m_failurePage = false;' not in SOURCE
load_changed = SOURCE.split('void WebHostLinux::onLoadChanged', 1)[1].split(
    'gboolean WebHostLinux::onLoadFailed', 1)[0]
assert load_changed.index('if (self->m_failurePage)') < load_changed.index('WEBKIT_LOAD_STARTED')

assert "g_uri_unescape_segment" in SOURCE
assert '"invalid plugin URI escape"' in SOURCE
assert '"path escapes plugin root"' in SOURCE
assert 'if (root.empty())' in SOURCE
assert 'if (canonicalRoot.empty())' in SOURCE
assert 'case \'\\n\': quoted += "\\\\n";' in SOURCE
assert 'case \'\\r\': quoted += "\\\\r";' in SOURCE
assert 'case \'\\t\': quoted += "\\\\t";' in SOURCE
assert 'std::deque<std::string> m_pendingPosts;' in (ROOT / 'src/webhost_linux.hxx').read_text()
assert 'void WebHostLinux::emitPostMessage' in SOURCE
assert 'if(window.chrome&&window.chrome.webview&&window.chrome.webview._dispatch)' in SOURCE
assert 'webkit_web_view_run_javascript_finish' in SOURCE
assert 'webkit_javascript_result_unref(javascriptResult);' in SOURCE
assert 'logEvent("webhost", "js-failed"' in SOURCE
assert 'g_error_free(error);' in SOURCE
assert 'event == WEBKIT_LOAD_STARTED' in SOURCE
assert 'm_pendingPosts.pop_front()' in SOURCE
assert 'while (!self->m_pendingPosts.empty())' in SOURCE

# navigate(): readiness clears synchronously; the reserved LoadState attempt is the only
# path to a load, and a refused attempt is never silently retried here.
navigate = SOURCE.split('bool WebHostLinux::navigate', 1)[1].split('void WebHostLinux::emitPostMessage', 1)[0]
assert navigate.index('if (!m_view)') < navigate.index('return false;')
assert navigate.index('return false;') < navigate.index('m_load.start(url);')
assert navigate.index('m_load.start(url);') < navigate.index('m_load.takeAttempt(')
assert 'm_failurePage = false;' in navigate
assert 'webkit_web_view_load_uri(m_view, mappedUrl(target).c_str());' in navigate
assert 'm_load.attemptRefused();' in navigate
assert 'm_loadInFlight' not in SOURCE
assert 'm_pendingUrl' not in SOURCE
assert 'm_activeUrl' not in SOURCE

# postMessage(): messages posted before readiness are queued for the new page.
post = SOURCE.split('void WebHostLinux::postMessage', 1)[1].split('void WebHostLinux::setBounds', 1)[0]
not_ready_post = post.split('if (!m_load.ready())', 1)[1]
assert not_ready_post.index('m_pendingPosts.push_back(jsonUtf8);') < not_ready_post.index('return;')
assert 'emitPostMessage(jsonUtf8);' in not_ready_post.split('return;', 1)[1]
assert 'm_ready' not in SOURCE  # readiness lives in LoadState

# A superseded load finishes stale and is never reported as loaded.
load = SOURCE.split('void WebHostLinux::onLoadChanged', 1)[1].split('gboolean WebHostLinux::onLoadFailed', 1)[0]
started = load.split('WEBKIT_LOAD_STARTED', 1)[1].split('WEBKIT_LOAD_FINISHED', 1)[0]
finished = load.split('WEBKIT_LOAD_FINISHED', 1)[1]
assert 'self->m_load.started(' in started
assert 'self->m_pendingPosts' not in started
assert 'self->m_load.loaded(' in finished
assert finished.index('if (action != LoadState::Action::Finished)') < finished.index('logEvent("webhost", "loaded")')
assert 'stale-load-finished' in finished
assert finished.index('logEvent("webhost", "loaded")') < finished.index('while (!self->m_pendingPosts.empty())')
assert 'self->emitPostMessage(message);' in finished
assert 'webkit_web_view_load_uri' not in finished
assert 'm_onFailure' not in load

# A failed load is recovered by the state machine (one retry per URL), not requeued forever.
load_failed = SOURCE.split('gboolean WebHostLinux::onLoadFailed', 1)[1].split('void WebHostLinux::onWebProcessTerminated', 1)[0]
assert 'self->m_load.loadFailed(url, attempt)' in load_failed
assert 'self->applyLoadAction(' in load_failed
assert 'm_onFailure' not in load_failed

assert 'if (c < 0x20)' in SOURCE
assert SOURCE.count('catch (...)') >= 3
assert SOURCE.count('logEvent("webhost", "callback_exception")') >= 3
scheme = SOURCE.split('void WebHostLinux::onUriSchemeRequest', 1)[1].split('WebHost* createWebHost', 1)[0]
assert scheme.index('try') < scheme.index('const std::string text(uri);')
assert 'const std::string text(uri);' in scheme
assert scheme.index('const std::string text(uri);') < scheme.index('std::filesystem::canonical(root, ec)')
assert 'std::filesystem::canonical(root, ec)' in scheme
assert 'std::filesystem::canonical(canonicalRoot / relative, ec)' in scheme
assert 'std::transform(ext.begin(), ext.end(), ext.begin()' in scheme
for mime in ('".htm"', '".png"', '".jpg"', '".jpeg"', '".gif"', '".svg"', '".webp"', '".ico"', '".wasm"', '".woff"', '".woff2"', '".ttf"', '".txt"', '".xml"'):
    assert mime in scheme
assert 'WebKitUserScript* script = webkit_user_script_new(' in SOURCE
assert 'webkit_user_content_manager_add_script(m_content, script);' in SOURCE
assert 'webkit_user_script_unref(script);' in SOURCE
document_script = SOURCE.split('void WebHostLinux::addDocumentScript', 1)[1].split('void WebHostLinux::mapFolder', 1)[0]
assert 'webkit_user_content_manager_add_script(m_content, script);' in document_script
assert 'webkit_user_script_unref(script);' in document_script
assert scheme.count('catch (...)') == 1
assert 'logEvent("webhost", "callback_exception")' in scheme
assert 'webkit_uri_scheme_request_finish_error(request, g_error_new_literal(G_IO_ERROR, G_IO_ERROR_FAILED, "plugin resource lookup failed"));' in scheme
assert 'm_onFailure' not in scheme
assert '"plugin resource lookup failed"' in scheme

# Session keys are internal routing identities; reject malformed delimiters before
# permission checks or document dispatch instead of silently truncating at '|'.
assert "splitSessionKey" in HOST_HEADER
assert PROTOCOL.count("HostService::splitSessionKey(sessionKey, pluginId, documentToken)") == 3
assert "sessionKey.substr(0, sessionKey.find('|'))" not in PROTOCOL
assert "m_sessionKey.substr(0, m_sessionKey.find('|'))" not in CONTEXT_MENU
assert 'void sendEvent(const std::string& sessionKey' in PROTOCOL_HEADER
assert '"malformed_session_key"' in PROTOCOL
assert '"malformed_session_key"' in CONTEXT_MENU

# Session failure handling stays on the main thread and reaches markFailed exactly once per browser.
assert 'try\n    {\n        m_onFailure();\n    }\n    catch (...)\n    {\n        logEvent("webhost", "callback_exception");' in SOURCE
assert 'try\n        {\n            self->m_onMessage(text);\n        }\n        catch (...)' in SOURCE
failure = HOST.split('s.web->setFailureHandler', 1)[1].split('s.web->addDocumentScript', 1)[0]
assert 'postToMainThread([sessionKey]() { HostService::instance().markFailed(sessionKey); });' in failure
assert 'HostService::instance().markFailed(sessionKey);' not in failure.replace(
    'postToMainThread([sessionKey]() { HostService::instance().markFailed(sessionKey); });', '', 1)

# The closed-session rule: one bounded creation budget, fail closed, then drop the session.
assert 'SessionBudget::Decision::Closed' in HOST
assert '"session-closed"' in HOST
assert 'm_sessions.erase(it);' in HOST
assert 'kMaxCreatesPerSession' not in HOST

# Restore path: panel creation is deferred to the document event, never built inside LO's load stack.
assert 'm_deferRaw = new pluginhost::DeferListener(this, broadcaster);' in PANEL
assert 'broadcaster->addDocumentEventListener(m_xDefer);' in PANEL
assert 'm_fallbackId = g_timeout_add(1500, onDeferFallback, this);' in PANEL
assert 'logEvent("panel", "defer", "waiting for document load/new event");' in PANEL
assert 'logEvent("panel", "defer-ready", name);' in PANEL
assert '"OnNew"' in PANEL and '"OnLoad"' in PANEL
assert 'if (m_attached || m_attaching)' in PANEL
assert 'm_deferRaw->detach();' in PANEL
print("check_linux_runtime_hardening: PASS")
