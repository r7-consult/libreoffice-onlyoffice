#pragma once

// Methods reached through executeMethod (stage 4). Each returns a JSON text
// for the result, or throws std::runtime_error with a message for the page.
// Writer only in stage 4: GetSelectedText, PasteText. Slice 55 adds the four
// content-control methods (GetAllContentControls, GetCurrentContentControl,
// SelectContentControl, MoveCursorToContentControl); MLR-69 records their
// InternalId/token contract.

#include <string>

namespace pluginhost
{
// argsJson is a JSON array text, e.g. ["text"]. sessionKey selects the bound document.
std::string callDocumentMethod(const std::string& sessionKey, const std::string& name, const std::string& argsJson);

// executeMethod("PasteText") on a Calc session. Same argsJson contract as callDocumentMethod.
// Defined in api_bridge.cxx next to the bounded calc.setRange writer, so it shares the undo
// context and range guards without exporting that machinery.
std::string callCalcPasteText(const std::string& sessionKey, const std::string& argsJson);
}
