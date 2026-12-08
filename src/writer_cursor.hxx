#pragma once

#include <com/sun/star/text/XTextCursor.hpp>
#include <rtl/ustring.hxx>

#include <algorithm>
#include <limits>
#include <stdexcept>

namespace pluginhost
{
// Moves a detached cursor right by `count` text positions in XTextCursor::goRight-legal chunks.
//
// goRight takes a sal_Int16 (XTextCursor.idl) and the narrowing is silent, so a raw 32-bit offset is
// unsound: measured on 25.8.7.3, goRight(70000) moved only 4464 and still answered true. Chunking at
// 32767 reaches any length. goRight also counts ONE step per inline frame even though a frame adds no
// character (measured: "A<image>B" has string "AB" but three cursor positions), which is why callers must
// resolve endpoints through text portions rather than treat a character offset as a step count.
//
// The boolean alone does NOT prove containment: measured, goRight(4) past the end of a final "ABC"
// returns false but lands ON the end, while with a following paragraph it returns true and lands at that
// paragraph's start. So a false answer is a hard failure here, and every caller re-checks the endpoint.
inline void goRightChecked(const css::uno::Reference<css::text::XTextCursor>& cursor, sal_Int32 count, bool expand)
{
    if (count < 0)
        throw std::runtime_error("internal: negative cursor step");
    sal_Int32 remaining = count;
    while (remaining > 0)
    {
        const sal_Int32 step = std::min<sal_Int32>(remaining, std::numeric_limits<sal_Int16>::max());
        if (!cursor->goRight(static_cast<sal_Int16>(step), expand))
            throw std::runtime_error("the paragraph is shorter than its text indicates");
        remaining -= step;
    }
}

// Cursor positions a text run consumes: XTextCursor counts Unicode SCALARS, but getLength() counts
// UTF-16 code units, so a supplementary character (surrogate pair) is ONE cursor step yet two units.
// Pass 2 used getLength() as a step count, which walked one position too far per surrogate pair and
// formatted the wrong character (the same class of miscount as the per-image step bug fixed in slice 61).
inline sal_Int32 scalarLength(const rtl::OUString& s)
{
    sal_Int32 n = 0;
    for (sal_Int32 i = 0; i < s.getLength(); ++i)
    {
        const sal_Unicode c = s[i];
        if (c >= 0xD800 && c <= 0xDBFF && i + 1 < s.getLength()
            && s[i + 1] >= 0xDC00 && s[i + 1] <= 0xDFFF)
            ++i; // the low surrogate belongs to this character
        ++n;
    }
    return n;
}
}
