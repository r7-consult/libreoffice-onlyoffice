#pragma once

#include <string>

namespace pluginhost
{
// Wires a session's UNO selection source to the page as ONLYOFFICE editor events.
//
// Upstream plugins call Asc.plugin.attachEditorEvent("onTargetPositionChanged", fn) (Quick Translator,
// Originality) and "onSelectionChanged" (Text Highlighter). The host owns the LibreOffice selection, so on
// the first attach for a session we add one XSelectionChangeListener to the document controller's
// XSelectionSupplier and forward each change as {type:"event", name:"onTargetPositionChanged", data:{}}.
// The callers re-read the selection in their handler, so a minimal payload is honest.
bool isSelectionEvent(const std::string& name);

// Idempotent per session. Returns false (and logs) when the controller has no XSelectionSupplier yet.
bool installSelectionListener(const std::string& sessionKey);
}
