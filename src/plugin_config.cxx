#include "plugin_config.hxx"

#include "json_mini.hxx"
#include "paths.hxx"

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <sstream>

#ifdef _WIN32
#include <windows.h>
#endif

namespace pluginhost
{
namespace
{
bool readFile(const std::string& path, std::string& out)
{
    std::ifstream in(path, std::ios::binary);
    if (!in)
        return false;
    std::stringstream buf;
    buf << in.rdbuf();
    out = buf.str();
    return true;
}
}

bool loadPluginConfig(const std::string& installDir, PluginConfig& out, std::string& error)
{
    std::string text;
    const std::string path = pathJoin(installDir, "config.json");
    if (!readFile(path, text))
    {
        error = "cannot read " + path;
        return false;
    }
    JsonValue root;
    if (!parseJson(text, root) || !root.isObject())
    {
        error = "config.json is not a valid JSON object: " + path;
        return false;
    }

    out = PluginConfig();
    out.installDir = installDir;
    out.guid = root.getString("guid");
    out.name = root.getString("name");
    out.version = root.getString("version");
    if (out.guid.empty())
    {
        error = "config.json has no guid: " + path;
        return false;
    }

    if (const JsonValue* isVisual = root.get("isVisual"))
        if (isVisual->kind == JsonValue::Kind::Bool)
            out.isVisual = isVisual->boolean;
    if (const JsonValue* isSystem = root.get("isSystem"))
        if (isSystem->kind == JsonValue::Kind::Bool)
            out.isSystem = isSystem->boolean;

    if (const JsonValue* perms = root.get("hostPermissions"))
    {
        out.permissionsDeclared = true;
        for (const JsonValue& p : perms->array)
            if (p.isString())
                out.permissions.push_back(p.str);
    }

    // variations[].url is the entry page; the prototype uses the first one.
    if (const JsonValue* variations = root.get("variations"))
    {
        for (const JsonValue& v : variations->array)
        {
            const std::string url = v.getString("url");
            if (!url.empty())
                out.variationUrls.push_back(url);
            // The handshake data kind is defined on every variation; the prototype uses the first,
            // matching variationUrls (its entry page). ONLYOFFICE: common/plugins.js:1298.
            if (out.initDataType.empty())
                out.initDataType = v.getString("initDataType");
        }
    }
    if (out.variationUrls.empty())
    {
        error = "config.json has no variations[].url: " + path;
        return false;
    }
    error.clear();
    return true;
}

std::vector<PluginConfig> scanPlugins(const std::string& root)
{
    std::vector<PluginConfig> result;
    std::vector<std::string> folders;
#ifdef _WIN32
    WIN32_FIND_DATAA fd{};
    HANDLE h = FindFirstFileA((root + "\\*").c_str(), &fd);
    if (h == INVALID_HANDLE_VALUE)
        return result;
    do
    {
        const std::string name = fd.cFileName;
        if ((fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) && name != "." && name != "..")
            folders.push_back(name);
    } while (FindNextFileA(h, &fd));
    FindClose(h);
    std::sort(folders.begin(), folders.end());
    for (const std::string& f : folders)
    {
        PluginConfig cfg;
        std::string err;
        if (loadPluginConfig(root + "\\" + f, cfg, err))
            result.push_back(cfg);
    }
#else
    std::error_code ec;
    for (const auto& entry : std::filesystem::directory_iterator(root, ec))
        if (entry.is_directory())
            folders.push_back(entry.path().filename().string());
    if (ec)
        return result;
    std::sort(folders.begin(), folders.end());
    for (const std::string& f : folders)
    {
        PluginConfig cfg;
        std::string err;
        if (loadPluginConfig(pathJoin(root, f), cfg, err))
            result.push_back(cfg);
    }
#endif
    return result;
}
}
