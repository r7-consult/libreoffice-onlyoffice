#include "paths.hxx"
#include "plugin_config.hxx"

#include <cstdlib>
#include <iostream>
#include <filesystem>
#include <fstream>
#include <initializer_list>
#include <vector>

#define CHECK(condition) \
    do \
    { \
        if (!(condition)) \
        { \
            std::cerr << "linux_paths_smoke: failed: " #condition << '\n'; \
            std::filesystem::remove_all(root); \
            return 1; \
        } \
    } while (false)
int main()
{
    const auto root = std::filesystem::temp_directory_path() / "pluginhost-linux-smoke";
    std::filesystem::remove_all(root);
    std::filesystem::create_directories(root / "b");
    std::filesystem::create_directories(root / "a");
    std::ofstream(root / "b" / "config.json") << R"({"guid":"b","variations":[{"url":"index.html"}]})";
    std::ofstream(root / "a" / "config.json") << R"({"guid":"a","variations":[{"url":"index.html"}]})";
    setenv("PLUGINHOST_PLUGINS_DIR", root.c_str(), 1);
    const auto plugins = pluginhost::scanPlugins(pluginhost::pluginsRoot());
    CHECK(plugins.size() == 2 && plugins[0].guid == "a" && plugins[1].guid == "b");
    CHECK(pluginhost::pathJoin("/tmp/a", "b") == "/tmp/a/b");
    CHECK(pluginhost::pathJoin("/tmp/a", "/etc") == "");
    CHECK(pluginhost::pathJoin("/tmp/a", "../escape") == "");
    CHECK(pluginhost::pathJoin("/tmp/a", "nested/../../escape") == "");
    CHECK(pluginhost::pathJoin("/tmp/a", "nested/../b") == "/tmp/a/b");
    CHECK(pluginhost::pathBaseName("/tmp/a") == "a");
    setenv("PLUGINHOST_DATA_DIR", "/tmp/pluginhost-data", 1);
    CHECK(pluginhost::pluginDataDir("hello") == "/tmp/pluginhost-data/hello");
    CHECK(pluginhost::pluginDataDir("hello", "file___tmp_book.ods") == "/tmp/pluginhost-data/hello/file___tmp_book.ods");
    const std::string stableKey = pluginhost::pathToken("file:///tmp/a.ods");
    CHECK(stableKey.size() == 32);
    CHECK(stableKey == pluginhost::pathToken("file:///tmp/a.ods"));
    const std::string spacedUrl = "file:///tmp/a%20b.ods";
    const std::string underscoredUrl = "file:///tmp/a_20b.ods";
    CHECK(spacedUrl != underscoredUrl);
    CHECK(pluginhost::pathToken(spacedUrl) != pluginhost::pathToken(underscoredUrl));
    CHECK(pluginhost::legacyPathToken(spacedUrl) == pluginhost::legacyPathToken(underscoredUrl));
    CHECK(pluginhost::pathToken(std::string(10000, 'x')).size() == 32);
    CHECK(pluginhost::pathToken("") == "untitled");

    // Migration contract: an unambiguous legacy directory is movable; an old/new
    // collision is preserved without merge or deletion.
    const auto dataRoot = root / "data";
    setenv("PLUGINHOST_DATA_DIR", dataRoot.c_str(), 1);
    const std::string savedUrl = "file:///tmp/a%20b.ods";
    const std::string oldKey = pluginhost::legacyPathToken(savedUrl);
    const std::string newKey = pluginhost::pathToken(savedUrl);
    const auto oldDir = std::filesystem::path(pluginhost::pluginDataDir("migration", oldKey));
    const auto newDir = std::filesystem::path(pluginhost::pluginDataDir("migration", newKey));
    std::filesystem::create_directories(oldDir);
    std::ofstream(oldDir / "state") << "old";
    CHECK(std::filesystem::exists(oldDir) && !std::filesystem::exists(newDir));
    std::filesystem::create_directories(newDir.parent_path());
    std::filesystem::rename(oldDir, newDir);
    CHECK(!std::filesystem::exists(oldDir) && std::filesystem::exists(newDir));
    std::filesystem::create_directories(oldDir);
    std::ofstream(oldDir / "state") << "legacy";
    CHECK(std::filesystem::exists(oldDir) && std::filesystem::exists(newDir));
    CHECK(std::filesystem::exists(oldDir / "state") && std::filesystem::exists(newDir / "state"));

    const auto permissionDir = root / "permissions";
    std::filesystem::create_directories(permissionDir);
    const auto checkPermissions = [&](const std::string& json, bool declared,
                                      std::initializer_list<std::string> expected) -> bool {
        std::ofstream(permissionDir / "config.json") << json;
        pluginhost::PluginConfig cfg;
        std::string error;
        if (!pluginhost::loadPluginConfig(permissionDir.string(), cfg, error)
            || cfg.permissionsDeclared != declared
            || cfg.permissions != std::vector<std::string>(expected))
        {
            std::cerr << "linux_paths_smoke: permission contract failed\n";
            return false;
        }
        return true;
    };
    CHECK(checkPermissions(R"({"guid":"permissions","variations":[{"url":"index.html"}]})",
                           false, {}));
    CHECK(checkPermissions(R"({"guid":"permissions","hostPermissions":[],"variations":[{"url":"index.html"}]})",
                           true, {}));
    CHECK(checkPermissions(R"({"guid":"permissions","hostPermissions":["document.read","menu"],"variations":[{"url":"index.html"}]})",
                           true, {"document.read", "menu"}));
    CHECK(checkPermissions(R"({"guid":"permissions","hostPermissions":["document.read",7,true,null],"variations":[{"url":"index.html"}]})",
                           true, {"document.read"}));
    std::filesystem::remove_all(root);
}
