import re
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
FACTORY = (ROOT / "src/panel_factory.cxx").read_text()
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

assert 'logEvent("panel", "fallback-floating", "no child XID; using an undocked window");' in PANEL
assert 'logEvent("panel", "error", "no native window handle");' not in PANEL
assert 'm_sessionKey = HostService::sessionKeyFor(m_xFrame, m_pluginId);' in PANEL
assert 'if (cfg.variationUrls.empty())' in PANEL
assert 'const std::string sessionPrefix = m_pluginId + "|";' in PANEL
assert 'm_sessionKey.rfind(sessionPrefix, 0) == 0' in PANEL
assert 'logEvent("panel", "error", "invalid session key");' in PANEL
assert 'pluginDataDir(m_pluginId, docKey)' in PANEL
assert 'width, height, m_attachmentId);' in PANEL

# Static checks cover trigger routing, not actual VCL lock ownership or GLib dispatch.
# The factory must own the panel before any attach callback can reference it.
create = FACTORY.split('PanelFactory::createUIElement(', 1)[1].split('\n}', 1)[0]
assert create.index('Reference<XUIElement> element(panel);') < create.index('panel->startAttach();') < create.index('return element;')
ctor = PANEL.split('PluginPanel::PluginPanel(', 1)[1].split('\n}', 1)[0]
assert not any(call in ctor for call in ('addDocumentEventListener', 'g_timeout_add', 'finishAttach', 'startAttach'))
start = PANEL.split('void PluginPanel::startAttach()', 1)[1].split('\n}', 1)[0]
assert start.index('if (!m_xChild.is())') < start.index('if (broadcaster.is())')
registered, no_broadcaster = start.split('logEvent("panel", "defer", "waiting for document load/new event");', 1)
assert 'g_timeout_source_new(1500)' in registered
assert 'armPanelSource(m_fallbackSource, onDeferFallback, this);' in registered
assert re.fullmatch(r'\s*return;\s*\}\s*#if defined\(__linux__\)\s*postFinishAttach\(\);\s*'
                    r'#else\s*finishAttach\(\);\s*#endif\s*', no_broadcaster)
assert 'static_cast<PluginPanel*>(owner.get())->finishAttachOnMainThread();' in PANEL
fallback = PANEL.split('int PluginPanel::onDeferFallback', 1)[1].split('\n}', 1)[0]
assert 'self->postFinishAttach();' in fallback
assert 'onMainThread()' not in fallback and 'finishAttach' not in fallback
doc_event = PANEL.split('void PluginPanel::finishAttachOnMainThread()', 1)[1].split('\n}', 1)[0]
assert doc_event.strip().startswith('{\n#if !defined(__linux__)')
assert doc_event.split('#endif', 1)[1].strip() == 'postFinishAttach();'
post = PANEL.split('void PluginPanel::postFinishAttach()', 1)[1].split('\n}', 1)[0]
linux_post = post.split('#if defined(__linux__)', 1)[1].split('#else', 1)[0]
assert 'AsyncCallback::create(' in linux_post and 'addCallback(new LockedAttachCallback(this)' in linux_post
assert 'postToMainThread' not in linux_post and 'finishAttach();' not in linux_post
receiver = PANEL.split('void PluginPanel::deliverLockedAttach()', 1)[1].split('\n}', 1)[0]
assert re.search(r'if \(isLinuxUiThread\(\)\)\s*\{\s*finishAttach\(\);\s*return;\s*\}', receiver)
assert receiver.count('finishAttach();') == 1
assert receiver.index('newLinuxUiSource()') < receiver.index('->attachWithPeerLock();')
peer = PANEL.split('void PluginPanel::attachWithPeerLock()', 1)[1].split('\n}', 1)[0]
assert 'setVisible' not in peer and 'finishAttach();' not in peer
assert peer.index('!window->isVisible()') < peer.index('peer->addEventListener') < peer.index('peer->dispose();')
# A posted attach must not resurrect a disposed panel.
assert 'm_disposed = true;' in PANEL.split('void SAL_CALL PluginPanel::disposing', 1)[1]
assert 'HostService::instance().release(m_sessionKey, m_attachmentId)' in PANEL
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
assert 'self->applyLoadAction(action, url, FailureKind::Renderer);' in terminated
# A failed load (resource) must not be classified as a renderer failure. The load-failed path threads
# FailureKind::Resource so the session log reports "resource-failed", not "renderer_failed".
assert 'self->applyLoadAction(self->m_load.loadFailed(url, attempt), url, FailureKind::Resource);' in load_failed
apply_action = SOURCE.split('void WebHostLinux::applyLoadAction', 1)[1].split('void WebHostLinux::reportFailure', 1)[0]
assert 'case LoadState::Action::Failed:' in apply_action
assert apply_action.index('case LoadState::Action::Failed:') < apply_action.index('reportFailure(kind);')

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
assert apply_action.index('showFailurePage(url);') < apply_action.index('reportFailure(kind);')
assert 'self->m_failurePage = false;' not in SOURCE
load_changed = SOURCE.split('void WebHostLinux::onLoadChanged', 1)[1].split(
    'gboolean WebHostLinux::onLoadFailed', 1)[0]
assert load_changed.index('if (self->m_failurePage)') < load_changed.index('WEBKIT_LOAD_STARTED')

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
# Both consumers must use the shared host lookup and canonical file resolver.
mapped_root = SOURCE.split('std::string WebHostLinux::mappedRoot', 1)[1].split(
    'void WebHostLinux::onUriSchemeRequest', 1)[0]
assert re.search(r'for\s*\([^)]*:\s*m_mappings\s*\)\s*'
                 r'if\s*\(mapping\.first\s*==\s*host\)\s*return\s+mapping\.second\s*;', mapped_root)
assert re.search(r'return\s*\{\}\s*;', mapped_root)
plugin_file = SOURCE.split('std::filesystem::path pluginFile', 1)[1].split(
    'bool isModalHtmlPath', 1)[0]
assert re.search(r'if\s*\(root\.empty\(\)\)\s*return\s*\{\}\s*;', plugin_file)
assert re.search(r'canonical\(root,\s*ec\)\s*;\s*if\s*\(ec\)\s*return\s*\{\}\s*;', plugin_file)
assert re.search(
    r'canonical\(canonicalRoot\s*/\s*relative,\s*ec\)\s*;\s*if\s*\(ec\s*\|\|\s*'
    r'file\.string\(\)\.rfind\(\(canonicalRoot\s*/\s*""\)\.string\(\),\s*0\)\s*!=\s*0\s*\|\|\s*'
    r'!std::filesystem::is_regular_file\(file,\s*ec\)\)\s*return\s*\{\}\s*;\s*return\s+file\s*;',
    plugin_file,
)
modal = SOURCE.split('bool WebHostLinux::showModal', 1)[1].split(
    'gboolean WebHostLinux::onModalPolicy', 1)[0]
assert re.search(r'file\s*=\s*pluginFile\(mappedRoot\(host\),\s*relative\)\s*;\s*'
                 r'if\s*\(file\.extension\(\)\s*!=\s*"\.html"\s*&&\s*'
                 r'file\.extension\(\)\s*!=\s*"\.htm"\)\s*return\s+false\s*;', modal)
assert modal.index('pluginFile') < modal.index('webkit_web_view_load_uri')

scheme = SOURCE.split('void WebHostLinux::onUriSchemeRequest', 1)[1].split('WebHost* createWebHost', 1)[0]
scheme_try, scheme_catch = re.split(r'\bcatch\s*\(\s*\.\.\.\s*\)', scheme)
scheme_try = re.split(r'\btry\s*\{', scheme_try, maxsplit=1)[1]
assert re.search(r'root\s*=\s*self->mappedRoot\(pluginHost\(uri\)\)\s*;\s*'
                 r'if\s*\(root\.empty\(\)\)\s*\{\s*'
                 r'fail\(G_IO_ERROR_NOT_FOUND,\s*"unknown plugin host"\)\s*;\s*return\s*;', scheme_try)
assert re.search(r'unescapedPath\s*=\s*g_uri_unescape_segment\(pathPart,[^;]*;\s*'
                 r'if\s*\(!unescapedPath\)\s*\{\s*'
                 r'fail\(G_IO_ERROR_INVALID_ARGUMENT,\s*"invalid plugin URI escape"\)\s*;\s*return\s*;', scheme_try)
assert re.search(r'candidate\s*=\s*pluginFile\(root,\s*relative\)\s*;\s*'
                 r'if\s*\(candidate\.empty\(\)\s*\|\|[^{}]*\{\s*'
                 r'fail\(G_IO_ERROR_NOT_FOUND,\s*"plugin resource not found"\)\s*;\s*return\s*;', scheme_try)
assert scheme_try.index('pluginFile') < scheme_try.index('g_file_get_contents')
assert re.search(r'if\s*\(!g_file_get_contents\(candidate\.c_str\(\),[^;]*\{\s*'
                 r'fail\(G_IO_ERROR_NOT_FOUND,\s*"plugin resource not found"\)\s*;\s*return\s*;', scheme_try)
assert 'std::transform(ext.begin(), ext.end(), ext.begin()' in scheme
for mime in ('".htm"', '".png"', '".jpg"', '".jpeg"', '".gif"', '".svg"', '".webp"', '".ico"', '".wasm"', '".woff"', '".woff2"', '".ttf"', '".txt"', '".xml"'):
    assert mime in scheme
assert 'WebKitUserScript* script = webkit_user_script_new(' in SOURCE
assert 'webkit_user_content_manager_add_script(m_content, script);' in SOURCE
assert 'webkit_user_script_unref(script);' in SOURCE
document_script = SOURCE.split('void WebHostLinux::addDocumentScript', 1)[1].split('void WebHostLinux::mapFolder', 1)[0]
assert 'webkit_user_content_manager_add_script(m_content, script);' in document_script
assert 'webkit_user_script_unref(script);' in document_script
# The document bridge and the page shim answer for exactly one plugin session. A same-origin
# subframe inheriting them could call executeMethod/callCommand as that plugin. WebKitGTK 4.1
# exposes no frame identity on script-message-received, so the enforced boundary is TOP_FRAME.
assert 'WEBKIT_USER_CONTENT_INJECT_ALL_FRAMES' not in SOURCE, \
    'the plugin shim must never be injected into subframes'
assert SOURCE.count('WEBKIT_USER_CONTENT_INJECT_TOP_FRAME') >= 3, \
    'bridge script, document script and modal child shim must all be top-frame only'
# The bridge-script creation site (createView) must be top-frame only too.
bridge_call = SOURCE.split('bridgeScript(),', 1)[1].split(')', 1)[0]
assert 'WEBKIT_USER_CONTENT_INJECT_TOP_FRAME' in bridge_call
assert 'WEBKIT_USER_CONTENT_INJECT_TOP_FRAME' in document_script
assert re.search(r'fail\s*=\s*\[request\][^{]*\{\s*'
                 r'GError\s*\*\s*error\s*=\s*g_error_new_literal\(G_IO_ERROR,\s*code,\s*message\)\s*;\s*'
                 r'webkit_uri_scheme_request_finish_error\(request,\s*error\)\s*;\s*'
                 r'g_error_free\(error\)\s*;', scheme)
assert re.search(r'^\s*\{\s*logEvent\("webhost",\s*"callback_exception"\)\s*;\s*'
                 r'fail\(G_IO_ERROR_FAILED,\s*"plugin resource lookup failed"\)\s*;', scheme_catch)
assert 'm_onFailure' not in scheme

# Session keys are internal routing identities; reject malformed delimiters before
# permission checks or document dispatch instead of silently truncating at '|'.
# Every session-scoped protocol handler must validate the routing key the same way; assert the
# invariant (all listed handlers validate) rather than a magic total, so adding a channel cannot
# silently ship an unvalidated path and a correct new channel cannot fail this gate.
assert "splitSessionKey" in HOST_HEADER
for _handler in ("onPageMessage", "handleReady", "handleCallCommand", "handleCommandScript"):
    _body = PROTOCOL.split("void ProtocolAdapter::" + _handler + "(", 1)[1].split(
        "\nvoid ProtocolAdapter::", 1)[0]
    assert "HostService::splitSessionKey(sessionKey, pluginId, documentToken)" in _body, \
        _handler + " must reject a malformed session key before dispatch"
assert "sessionKey.substr(0, sessionKey.find('|'))" not in PROTOCOL
assert "m_sessionKey.substr(0, m_sessionKey.find('|'))" not in CONTEXT_MENU
assert 'void sendEvent(const std::string& sessionKey' in PROTOCOL_HEADER
assert '"malformed_session_key"' in PROTOCOL
assert '"malformed_session_key"' in CONTEXT_MENU

# Session failure handling stays on the main thread and reaches markFailed exactly once per browser.
assert 'try\n    {\n        m_onFailure(kind);\n    }\n    catch (...)\n    {\n        logEvent("webhost", "callback_exception");' in SOURCE
assert 'try\n        {\n            self->m_onMessage(text);\n        }\n        catch (...)' in SOURCE
failure = HOST.split('s.web->setFailureHandler', 1)[1].split('s.web->addDocumentScript', 1)[0]
assert ('postToMainThread([sessionKey, kind]() '
        '{ HostService::instance().markFailed(sessionKey, kind); });') in failure
assert 'HostService::instance().markFailed(sessionKey);' not in failure

# A resource failure and a renderer failure must stay distinguishable all the way to the log.
mark_failed = HOST.split('void HostService::markFailed', 1)[1]
assert 'FailureKind::Resource ? "resource-failed" : "renderer_failed"' in mark_failed

# The closed-session rule: one bounded creation budget, fail closed, then drop the session.
assert 'SessionBudget::Decision::Closed' in HOST
assert '"session-closed"' in HOST
assert 'm_sessions.erase(it);' in HOST
assert 'kMaxCreatesPerSession' not in HOST

# Restore path: panel creation is deferred to the document event, never built inside LO's load stack.
assert 'new DeferListener(this, broadcaster)' in registered
assert 'broadcaster->addDocumentEventListener(listener);' in registered
assert 'logEvent("panel", "defer", "waiting for document load/new event");' in PANEL
assert 'logEvent("panel", "defer-ready", name);' in PANEL
assert '"OnNew"' in PANEL and '"OnLoad"' in PANEL
assert 'if (m_disposed || m_attached || m_attaching)' in PANEL
assert 'static_cast<DeferListener*>(m_xDefer.get())->detach();' in PANEL

# QuickJS realms are per plugin session, not per plugin id. Two documents that use the same
# plugin must not share one realm, and a dropped session must free its realm.
ENGINE = (ROOT / "src/command_engine.cxx").read_text()
ENGINE_HEADER = (ROOT / "src/command_engine.hxx").read_text()
assert 'One JSRuntime + JSContext per plugin session (pluginId|documentToken)' in ENGINE_HEADER
assert 'Engine& engineFor(const std::string& sessionKey)' in ENGINE
assert 'engines().find(sessionKey)' in ENGINE
assert 'engines()[sessionKey]' in ENGINE
assert 'sessionKey selects the document bound by the panel and owns the QuickJS runtime' in ENGINE_HEADER
assert 'void CommandEngine::dispose(const std::string& sessionKey)' in ENGINE
assert 'auto it = engines().find(sessionKey)' in ENGINE.split('void CommandEngine::dispose', 1)[1]
assert 'CommandEngine::instance().dispose(sessionKey);' in HOST.split('SessionBudget::Decision::Closed', 1)[1]

# Per-document preference (localStorage) isolation is structural: every session gets its own WebKit
# data manager rooted at its own data directory, so the origin-scoped localStorage store cannot be
# shared between two documents. tests/test_pref_isolation.py proves it live on both prebuilts.
WEBHOST = (ROOT / "src/webhost_linux.cxx").read_text()
assert 'webkit_website_data_manager_new(' in WEBHOST
assert '"base-data-directory", m_userDataDir.c_str(), "base-cache-directory", cacheDir.c_str()' in WEBHOST
assert 's.web.reset(createWebHost(parentHandle, s.dataDir));' in HOST
print("check_linux_runtime_hardening: PASS")
