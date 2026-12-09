#pragma once

// UTF-8 std::string -> OUString. Outside LibreOffice's own build (LIBO_INTERNAL_ONLY) OUString::fromUtf8 takes an
// OString, not a std::string or string_view, so a plain fromUtf8(std::string) does not compile in an SDK build.

#include <rtl/string.hxx>
#include <rtl/ustring.hxx>

#include <string>

namespace pluginhost
{
inline rtl::OUString utf8ToOUString(const std::string& s)
{
    return rtl::OUString::fromUtf8(rtl::OString(s.data(), static_cast<sal_Int32>(s.size())));
}

// OUString -> UTF-8 std::string with the full byte length. `ou.toUtf8().getStr()` silently truncates at an
// embedded NUL because std::string(const char*) stops there; every string that crosses the JSON boundary
// has to use the explicit length (cell text can contain U+0000 from an imported document).
inline std::string utf8FromOUString(const rtl::OUString& s)
{
    const rtl::OString utf8 = s.toUtf8();
    return std::string(utf8.getStr(), static_cast<size_t>(utf8.getLength()));
}
}
