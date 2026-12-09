#include "paths.hxx"

#include <cstdlib>
#include <cctype>
#include <cstdint>
#include <filesystem>
#include <iomanip>
#include <sstream>
#include <string>

#ifdef _WIN32
#include <windows.h>
#else
#include <dlfcn.h>
#endif

namespace pluginhost
{
std::string moduleDirectory()
{
#ifdef _WIN32
    HMODULE module = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                       reinterpret_cast<LPCWSTR>(&moduleDirectory), &module);
    wchar_t wide[MAX_PATH] = {};
    GetModuleFileNameW(module, wide, MAX_PATH);
    std::wstring w(wide);
    const size_t slash = w.find_last_of(L'\\');
    if (slash == std::wstring::npos)
        return std::string();
    w = w.substr(0, slash + 1);
    const int n = WideCharToMultiByte(CP_UTF8, 0, w.c_str(), static_cast<int>(w.size()), nullptr, 0, nullptr, nullptr);
    std::string utf8(n > 0 ? static_cast<size_t>(n) : 0, '\0');
    if (n > 0)
        WideCharToMultiByte(CP_UTF8, 0, w.c_str(), static_cast<int>(w.size()), &utf8[0], n, nullptr, nullptr);
    return utf8;
#else
    Dl_info info{};
    if (dladdr(reinterpret_cast<void*>(&moduleDirectory), &info) == 0 || !info.dli_fname)
        return std::string();
    return std::filesystem::path(info.dli_fname).parent_path().string() + "/";
#endif
}

std::string pluginsRoot()
{
    if (const char* override = std::getenv("PLUGINHOST_PLUGINS_DIR"))
        if (*override)
            return override;
#ifdef _WIN32
    const char* base = std::getenv("LOCALAPPDATA");
    return pathJoin(pathJoin(base ? base : ".", "PluginHost"), "plugins");
#else
    const char* base = std::getenv("XDG_DATA_HOME");
    if (!base || !*base)
    {
        base = std::getenv("HOME");
        return pathJoin(pathJoin(pathJoin(base ? base : ".", ".local"), "share"), "PluginHost/plugins");
    }
    return pathJoin(pathJoin(base, "PluginHost"), "plugins");
#endif
}

std::string pluginDataDir(const std::string& pluginId, const std::string& documentKey)
{
    std::string root;
#ifdef _WIN32
    const char* base = std::getenv("LOCALAPPDATA");
    root = pathJoin(pathJoin(pathJoin(base ? base : ".", "PluginHost"), "data"), pluginId);
#else
    const char* override = std::getenv("PLUGINHOST_DATA_DIR");
    if (override && *override)
        root = pathJoin(override, pluginId);
    else
    {
        const char* base = std::getenv("XDG_DATA_HOME");
        if (!base || !*base)
        {
            base = std::getenv("HOME");
            root = pathJoin(pathJoin(pathJoin(pathJoin(base ? base : ".", ".local"), "share"), "PluginHost"),
                            pathJoin("data", pluginId));
        }
        else
            root = pathJoin(pathJoin(pathJoin(base, "PluginHost"), "data"), pluginId);
    }
#endif
    return documentKey.empty() ? root : pathJoin(root, documentKey);
}

std::string pathJoin(const std::string& parent, const std::string& child)
{
    const std::filesystem::path childPath(child);
    if (childPath.has_root_path() || childPath.is_absolute())
        return std::string();
    const std::filesystem::path normalizedChild = childPath.lexically_normal();
    for (const auto& component : normalizedChild)
        if (component == std::filesystem::path(".."))
            return std::string();
    if (parent.empty())
        return child;
    return (std::filesystem::path(parent) / childPath).lexically_normal().string();
}

std::string pathBaseName(const std::string& path)
{
    return std::filesystem::path(path).filename().string();
}

std::string pathToken(const std::string& text)
{
    if (text.empty())
        return "untitled";
    // Two independent stable non-cryptographic lanes keep the key fixed-size
    // without adding a crypto dependency; the full URL is the input to both.
    uint64_t first = 1469598103934665603ULL;
    uint64_t second = 1099511628211ULL ^ 0x9e3779b97f4a7c15ULL;
    for (unsigned char c : text)
    {
        first ^= c;
        first *= 1099511628211ULL;
        second ^= static_cast<uint64_t>(c) + 0x9d;
        second *= 14029467366897019727ULL;
    }
    std::ostringstream out;
    out << std::hex << std::setfill('0') << std::setw(16) << first << std::setw(16) << second;
    return out.str();
}

std::string legacyPathToken(const std::string& text)
{
    std::string out;
    out.reserve(text.size());
    for (unsigned char c : text)
    {
        if (std::isalnum(c) || c == '.' || c == '_' || c == '-')
            out += static_cast<char>(c);
        else
            out += '_';
    }
    return out.empty() ? "untitled" : out;
}

std::string fileUrl(const std::string& path)
{
    std::string normalized = path;
    for (char& c : normalized)
        if (c == '\\')
            c = '/';
    std::string url = normalized.rfind('/', 0) == 0 ? "file://" : "file:///";
    for (unsigned char c : normalized)
    {
        if (std::isalnum(c) || c == '/' || c == '.' || c == '_' || c == '-' || c == '~' || c == ':')
            url += static_cast<char>(c);
        else
        {
            const char hex[] = "0123456789ABCDEF";
            url += '%';
            url += hex[c >> 4];
            url += hex[c & 15];
        }
    }
    return url;
}
}
