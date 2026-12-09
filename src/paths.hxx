#pragma once

#include <string>

namespace pluginhost
{
// Directory that contains pluginhost (the unpacked extension root), with a trailing separator.
std::string moduleDirectory();

// Root of installed plugin packages (or PLUGINHOST_PLUGINS_DIR when set).
std::string pluginsRoot();

// Per-plugin browser data folder. documentKey adds one child directory when a document URL is known.
std::string pluginDataDir(const std::string& pluginId, const std::string& documentKey = std::string());

// Stable bounded key for a non-empty saved-document URL. Empty input becomes untitled.
std::string pathToken(const std::string& text);

// Pre-existing lossy token format, retained only for data-directory migration.
std::string legacyPathToken(const std::string& text);

std::string pathJoin(const std::string& parent, const std::string& child);
std::string pathBaseName(const std::string& path);

// Converts a filesystem path to a file URL.
std::string fileUrl(const std::string& path);
}
