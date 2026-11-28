cmake_minimum_required(VERSION 3.20)
project(pluginhost LANGUAGES C CXX)

# DRAFT: not compiled yet. Written on Windows without a compiler; expect fixes on first build.
#
# Required:
#   -DLO_SDK=<path to unpacked LibreOffice SDK>
# Optional:
#   -DPH_GEN_DIR=<generated UNO headers, default build/gen>
#   -DPH_WEBVIEW2_DIR=<third_party/webview2/pkg/build/native>
#   -DPH_QUICKJS_DIR=<third_party/quickjs-ng>

if(NOT DEFINED LO_SDK)
  message(FATAL_ERROR "Set -DLO_SDK=<path to LibreOffice SDK>")
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreadedDLL")

set(PH_GEN_DIR "${CMAKE_BINARY_DIR}/gen" CACHE PATH "Generated UNO headers (scripts/gen_uno_headers.ps1)")
set(PH_WEBVIEW2_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../third_party/webview2/pkg/build/native" CACHE PATH
    "Unpacked Microsoft.Web.WebView2 nupkg (build/native)")
set(PH_QUICKJS_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../third_party/quickjs-ng" CACHE PATH
    "quickjs-ng 0.18.0 source tree")

# Test builds only. ON enables PLUGINHOST_API_DIR (run JS from the repository) and PLUGINHOST_TEST_SERVICE (the
# TestRunner UNO service used by tests/run_member.py). Release builds keep it OFF: those switches must not exist there.
option(PH_TEST_HOOKS "Test builds: honour PLUGINHOST_API_DIR and PLUGINHOST_TEST_SERVICE" OFF)

# --- QuickJS-ng (static) ----------------------------------------------------
# Use upstream's own CMake: it carries the MSVC flags QuickJS needs (/experimental:c11atomics,
# _GNU_SOURCE, warning suppressions). A hand-written source list drifted already (0.18.0 has no cutils.c).
# pluginhost is a shared library and qjs is linked into it as a static library: on Linux that needs position-independent
# code. The variable must be set before add_subdirectory so that the qjs target inherits it.
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
set(QJS_ENABLE_INSTALL OFF CACHE BOOL "" FORCE)
set(QJS_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(QJS_BUILD_LIBC OFF CACHE BOOL "" FORCE)
add_subdirectory(${PH_QUICKJS_DIR} ${CMAKE_BINARY_DIR}/quickjs-ng EXCLUDE_FROM_ALL)

# --- pluginhost.dll --------------------------------------------------------
set(PH_SOURCES
  component.cxx
  log.cxx
  mainthread.cxx
  paths.cxx
  json_mini.cxx
  bridge_native.cxx
  bridge_convert.cxx
  plugin_config.cxx
  host_service.cxx
  protocol_adapter.cxx
  document_bridge.cxx
  command_engine.cxx
  api_bridge.cxx
  context_menu.cxx
  menu_dispatch.cxx
  panel_factory.cxx
  test_runner.cxx
  plugin_panel.cxx
)
if(WIN32)
  list(APPEND PH_SOURCES webhost_win.cxx)
else()
  # Linux: WebKitGTK 4.1 in a GtkPlug (see docs/DECISION_LOG.md). webhost_stub.cxx stays for macOS, not built here.
  list(APPEND PH_SOURCES webhost_linux_webkitgtk.cxx)
  find_package(PkgConfig REQUIRED)
  pkg_check_modules(PH_GTK3 REQUIRED IMPORTED_TARGET gtk+-3.0)
  pkg_check_modules(PH_WEBKIT REQUIRED IMPORTED_TARGET webkit2gtk-4.1)
endif()

add_library(pluginhost SHARED ${PH_SOURCES})
if(NOT WIN32)
  target_link_libraries(pluginhost PRIVATE ${CMAKE_DL_LIBS} PkgConfig::PH_GTK3 PkgConfig::PH_WEBKIT) # dladdr; web host
endif()

if(PH_TEST_HOOKS)
  target_compile_definitions(pluginhost PRIVATE PH_TEST_HOOKS=1)
endif()

target_include_directories(pluginhost PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}"
  "${PH_GEN_DIR}"
  "${LO_SDK}/include"
  "${PH_WEBVIEW2_DIR}/include"
)

if(WIN32)
  # Same as sdk/settings/settings.mk for 64-bit MSVC: the UNO bridge ABI is "mscx" (msci = 32-bit).
  target_compile_definitions(pluginhost PRIVATE WIN32 WNT CPPU_ENV=mscx WIN32_LEAN_AND_MEAN NOMINMAX)
  target_compile_options(pluginhost PRIVATE /EHsc /Zc:__cplusplus /utf-8)
else()
  # Same as sdk/settings/settings.mk on Linux. LINUX is needed: osl/endian.h stops with "Target platform not specified"
  # without it.
  target_compile_definitions(pluginhost PRIVATE UNX LINUX GCC CPPU_ENV=gcc3)
endif()

target_link_directories(pluginhost PRIVATE "${LO_SDK}/lib" "${PH_WEBVIEW2_DIR}/x64")
target_link_libraries(pluginhost PRIVATE qjs)
if(WIN32)
  # Windows import libraries in sdk/lib carry an "i" prefix.
  target_link_libraries(pluginhost PRIVATE isal icppu icppuhelper isalhelper
                        WebView2LoaderStatic user32 ole32 shlwapi version advapi32)
else()
  target_link_libraries(pluginhost PRIVATE uno_sal uno_cppu uno_cppuhelpergcc3 uno_salhelpergcc3)
endif()

set_target_properties(pluginhost PROPERTIES
  PREFIX ""
  OUTPUT_NAME "pluginhost"
  RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin"   # Windows: the .dll
  LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin"   # Linux: the .so
)

if(NOT WIN32)
  # LibreOffice loads this module with RTLD_GLOBAL: export only component_getFactory (marked SAL_DLLPUBLIC_EXPORT), so
  # our QuickJS and helper symbols cannot clash with other libraries in the soffice process. --exclude-libs also hides
  # the symbols of the static qjs library.
  set_target_properties(pluginhost PROPERTIES
    CXX_VISIBILITY_PRESET hidden
    C_VISIBILITY_PRESET hidden
    VISIBILITY_INLINES_HIDDEN ON)
  target_link_options(pluginhost PRIVATE -Wl,--exclude-libs,ALL)
endif()
