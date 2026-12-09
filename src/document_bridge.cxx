#include "document_bridge.hxx"

#include "utf8.hxx" // utf8ToOUString (SDK-safe std::string -> OUString)
#include "writer_cursor.hxx"
#include "host_service.hxx"
#include "json_mini.hxx"
#include "log.hxx"

#include <com/sun/star/frame/Desktop.hpp>
#include <com/sun/star/frame/XController.hpp>
#include <com/sun/star/frame/XDesktop.hpp>
#include <com/sun/star/frame/XModel.hpp>
#include <com/sun/star/beans/XPropertySet.hpp>
#include <com/sun/star/container/XNameAccess.hpp>
#include <com/sun/star/lang/Locale.hpp>
#include <com/sun/star/style/XStyleFamiliesSupplier.hpp>
#include <com/sun/star/text/XTextViewCursorSupplier.hpp>
#include <com/sun/star/text/XTextViewCursor.hpp>
#include <com/sun/star/text/XWordCursor.hpp>
#include <com/sun/star/text/ControlCharacter.hpp>
#include <com/sun/star/lang/XMultiComponentFactory.hpp>
#include <com/sun/star/datatransfer/DataFlavor.hpp>
#include <com/sun/star/datatransfer/UnsupportedFlavorException.hpp>
#include <com/sun/star/datatransfer/XTransferable.hpp>
#include <com/sun/star/datatransfer/XTransferableSupplier.hpp>
#include <com/sun/star/sheet/XCellRangeAddressable.hpp>
#include <com/sun/star/sheet/XSheetCellRanges.hpp>
#include <com/sun/star/sheet/XSpreadsheetDocument.hpp>
#include <com/sun/star/text/XContentControlsSupplier.hpp>
#include <com/sun/star/text/XTextRangeCompare.hpp>
#include <com/sun/star/text/XTextDocument.hpp>
#include <com/sun/star/container/XEnumerationAccess.hpp>
#include <com/sun/star/container/XEnumeration.hpp>
#include <com/sun/star/lang/XServiceInfo.hpp>
#include <com/sun/star/text/XTextContent.hpp>
#include <com/sun/star/text/XTextRange.hpp>
#include <com/sun/star/text/XText.hpp>
#include <com/sun/star/text/XTextCursor.hpp>
#include <com/sun/star/container/XIndexAccess.hpp>
#include <com/sun/star/lang/XComponent.hpp>
#include <com/sun/star/lang/DisposedException.hpp>
#include <com/sun/star/beans/UnknownPropertyException.hpp>
#include <com/sun/star/document/XUndoManager.hpp>
#include <com/sun/star/document/XUndoManagerSupplier.hpp>
#include <com/sun/star/document/XDocumentInsertable.hpp>
#include <com/sun/star/beans/PropertyValue.hpp>
#include <com/sun/star/io/SequenceInputStream.hpp>
#include <com/sun/star/io/XSeekableInputStream.hpp>
#include <com/sun/star/uno/Exception.hpp>
#include <com/sun/star/uno/Reference.hxx>
#include <rtl/ustring.hxx>
#include <cppuhelper/weakref.hxx>

#include <array>
#include <cstdint>
#include <cstring>
#include <optional>
#include <set>
#include <stdexcept>
#include <utility>
#include <vector>

namespace pluginhost
{
using css::uno::Reference;
using css::uno::UNO_QUERY;
using css::uno::UNO_QUERY_THROW;

// Defined alongside the active command context in api_bridge.cxx.
bool commandOwnsUndoManager(const Reference<css::document::XUndoManager>& manager);

namespace
{
// Reported by executeMethod("GetVersion"). Plugins use this only to gate API
// availability, and several parse it as major.minor.patch. It is the plugin-host
// API level, deliberately not a LibreOffice release number: a low value makes a
// plugin take its conservative path, which is what an incompletely covered host
// should advertise.
constexpr const char* kHostApiVersion = "1.0.0";

// The Writer view cursor of the document bound to this page session.
Reference<css::text::XTextViewCursor> writerCursor(const std::string& sessionKey)
{
    Reference<css::frame::XModel> model = HostService::instance().modelFor(sessionKey);
    if (!model.is())
        throw std::runtime_error("no document for this plugin session");
    Reference<css::frame::XController> controller = model->getCurrentController();
    Reference<css::text::XTextViewCursorSupplier> supplier(controller, UNO_QUERY);
    if (!supplier.is())
        throw std::runtime_error("active document is not a text document");
    Reference<css::text::XTextViewCursor> cursor(supplier->getViewCursor(), UNO_QUERY);
    if (!cursor.is())
        throw std::runtime_error("no view cursor");
    return cursor;
}

// The text of the live Writer selection with a *selected* PARAGRAPH mark rendered as `paraSeparator`.
// A soft line break inside a paragraph stays as "\n" (it is part of that paragraph's own text).
// For a partial first/last paragraph the slice is the intersection of that paragraph and the
// selection, so a word-level selection reads back unchanged.
//
// A paragraph mark is text too. The separator is emitted whenever the selection actually covers the
// mark -- i.e. the selection's end is at or past this paragraph's end -- not merely between retained
// paragraphs. That is what makes a selection of exactly one paragraph break (from `P.end` to
// `Q.start`) read back as the separator instead of "", and it drops the trailing separator only when
// the last paragraph's mark is outside the selection. (Measured, probe22 Q4 on 25.8.7.3: the
// P.end..Q.start range's getString() is "\n"; clamping it to a non-empty intersection lost that mark.)
std::string writerSelectionText(const std::string& sessionKey, const std::string& paraSeparator)
{
    Reference<css::text::XTextViewCursor> view = writerCursor(sessionKey);
    Reference<css::text::XText> body = view->getText();
    Reference<css::text::XTextRangeCompare> compare(body, UNO_QUERY);
    if (!compare.is())
        throw std::runtime_error("the text document has no range comparison");
    if (compare->compareRegionStarts(view->getStart(), view->getEnd()) == 0)
        return std::string(); // empty selection (collapsed caret): no text, as before
    std::string joined;
    Reference<css::container::XEnumerationAccess> access(body, UNO_QUERY);
    if (!access.is())
        return view->getString().toUtf8().getStr();
    Reference<css::container::XEnumeration> en = access->createEnumeration();
    while (en->hasMoreElements())
    {
        // The body enumeration also yields text tables, which are not paragraphs.
        Reference<css::lang::XServiceInfo> info(en->nextElement(), UNO_QUERY);
        if (!info.is() || !info->supportsService("com.sun.star.text.Paragraph"))
            continue;
        Reference<css::text::XTextRange> paragraph(info, UNO_QUERY);
        if (!paragraph.is())
            continue;
        // compareRegionStarts(a,b) = +1 when a starts BEFORE b, 0 at the same position, -1 after
        // (measured: p0.start vs p1.start = +1, p1.start vs p0.start = -1). Skip only a paragraph
        // that ends STRICTLY before the selection start. A paragraph whose end EQUALS the selection
        // start is not skipped: the paragraph mark sits in [paragraph->getEnd(), next->getStart()),
        // so a selection from exactly `P.end` to `Q.start` must still emit P's separator below. The
        // earlier `>= 0` form dropped that mark, so a selection of exactly one paragraph break read
        // back as "".
        if (compare->compareRegionStarts(paragraph->getEnd(), view->getStart()) > 0)
            continue; // paragraph ends strictly before the selection start: not selected
        if (compare->compareRegionStarts(paragraph->getStart(), view->getEnd()) <= 0)
            break; // paragraph starts at or after the selection end (enumeration is in order)
        // Intersection endpoints: the LATER start (paragraph vs selection) and the EARLIER end.
        // compareRegionStarts(a,b) = +1 when a starts BEFORE b. So if the paragraph starts before the
        // selection, the selection's start is the LATER one; if the paragraph ends before the
        // selection's end, the paragraph's end is the EARLIER one.
        const bool paraStartsFirst =
            compare->compareRegionStarts(paragraph->getStart(), view->getStart()) >= 0;
        const bool paraEndsFirst =
            compare->compareRegionStarts(paragraph->getEnd(), view->getEnd()) >= 0;
        Reference<css::text::XTextRange> begin = paraStartsFirst ? view->getStart() : paragraph->getStart();
        Reference<css::text::XTextRange> finish = paraEndsFirst ? paragraph->getEnd() : view->getEnd();
        // Copy this paragraph's text slice only when the intersection is non-empty. When the selection
        // begins exactly at this paragraph's end, begin == finish, so adding the separator below still
        // records the covered mark without appending phantom text.
        if (compare->compareRegionStarts(begin, finish) != 0)
        {
            Reference<css::text::XTextCursor> cursor = body->createTextCursorByRange(begin);
            if (cursor.is())
            {
                cursor->gotoRange(finish, true);
                joined += cursor->getString().toUtf8().getStr();
            }
        }
        // The mark is selected iff the selection ends STRICTLY past this paragraph's end. Equal
        // endpoints mean the selection stops at the paragraph's last character (e.g. the document's
        // final paragraph, whose mark is not part of the selectable body), so no separator.
        if (compare->compareRegionStarts(paragraph->getEnd(), view->getEnd()) > 0)
            joined += paraSeparator;
    }
    return joined;
}

// Declared later in this file; forward-declared so the undo context can wrap the whole splice.
Reference<css::document::XUndoManager> sessionUndoManager(const std::string& sessionKey);

// Replace each selected plain-text paragraph slice independently. Equal scalar lengths preserve
// the eight character properties below at their run positions. Extra entries append paragraphs.
void replaceTextSmartInWriter(const std::string& sessionKey, const JsonValue& args)
{
    // sdkjs signature is ReplaceTextSmart(textStrings, tab, newLine). Writer's callers
    // (Serbian Text Converter code.js:497-500) pass all three; the shim accepts 1..3. tab/newLine
    // only annotated how textStrings was assembled, so they are validated for type and not re-split
    // here. An array shorter than the selected paragraph count leaves the extra paragraphs emptied
    // (upstream drops them), one per string.
    if (!args.isArray() || args.array.empty() || args.array.size() > 3 || !args.array[0].isArray())
        throw std::runtime_error("ReplaceTextSmart expects [arrayOfStrings, tab?, newLine?]");
    const JsonValue& strings = args.array[0];
    constexpr size_t kMaxReplacedParagraphs = 10000;
    if (strings.array.size() > kMaxReplacedParagraphs)
        throw std::runtime_error("ReplaceTextSmart accepts at most 10000 output paragraphs");
    for (const JsonValue& value : strings.array)
    {
        if (!value.isString())
            throw std::runtime_error("ReplaceTextSmart expects an array of strings");
        if (value.str.find('\r') != std::string::npos)
            throw std::runtime_error("ReplaceTextSmart expects separate array entries for paragraph breaks");
    }
    for (size_t extra = 1; extra < args.array.size(); ++extra)
    {
        if (!args.array[extra].isString())
            throw std::runtime_error("ReplaceTextSmart tab/newLine must be strings");
    }

    Reference<css::text::XTextDocument> document(HostService::instance().modelFor(sessionKey), UNO_QUERY);
    if (!document.is())
        throw std::runtime_error("ReplaceTextSmart is Writer-only");
    Reference<css::text::XText> body = document->getText();
    // The live selection as a text range, plus the view cursor it was cloned from.
    Reference<css::text::XTextViewCursor> view = writerCursor(sessionKey);
    Reference<css::text::XTextRange> selection(view, UNO_QUERY_THROW);
    Reference<css::text::XTextRangeCompare> compare(body, UNO_QUERY);
    if (!compare.is())
        throw std::runtime_error("the text document has no range comparison");
    if (compare->compareRegionStarts(selection->getStart(), selection->getEnd()) == 0)
        throw std::runtime_error("ReplaceTextSmart needs a non-empty selection");

    // Writer compares positions in reverse numerical order: +1 means the first is BEFORE the second.
    const auto start = selection->getStart();
    const auto end = selection->getEnd();
    if (start->getText() != body || end->getText() != body)
        throw std::runtime_error("ReplaceTextSmart needs a selection in the main document body");

    static const char* const kCharProps[] = {"CharWeight", "CharPosture", "CharHeight", "CharFontName",
                                             "CharColor", "CharUnderline", "CharStrikeout", "CharEscapement"};
    struct Run
    {
        sal_Int32 steps;
        std::array<css::uno::Any, std::size(kCharProps)> values;
    };
    struct Slice
    {
        Reference<css::text::XTextCursor> target;
        rtl::OUString output;
        bool changed;
        std::vector<Run> runs;
    };
    std::vector<Slice> slices;
    Reference<css::text::XTextRange> lastParagraph;
    auto clippedCursor = [&](const Reference<css::text::XTextRange>& range,
                             const Reference<css::text::XTextRange>& begin,
                             const Reference<css::text::XTextRange>& finish) {
        const auto first = range->getStart();
        const auto last = range->getEnd();
        auto cursor = body->createTextCursorByRange(compare->compareRegionStarts(first, begin) > 0 ? begin : first);
        if (!cursor.is())
            throw std::runtime_error("ReplaceTextSmart cannot create a cursor in the selected text");
        cursor->gotoRange(compare->compareRegionStarts(last, finish) > 0 ? last : finish, true);
        return cursor;
    };

    // Finish the plan before opening an Undo context. A refusal must preserve pending user Redo.
    Reference<css::container::XEnumerationAccess> access(body, UNO_QUERY_THROW);
    auto en = access->createEnumeration();
    while (en->hasMoreElements())
    {
        Reference<css::lang::XServiceInfo> info(en->nextElement(), UNO_QUERY_THROW);
        if (!info->supportsService("com.sun.star.text.Paragraph"))
        {
            // Both endpoints are in the body. A table encountered after the first selected
            // paragraph and before the end of the selection lies inside that selection.
            if (!slices.empty())
                throw std::runtime_error("ReplaceTextSmart needs plain text; selection crosses a body object");
            continue;
        }
        Reference<css::text::XTextRange> paragraph(info, UNO_QUERY_THROW);
        if (compare->compareRegionStarts(paragraph->getEnd(), start) > 0)
            continue; // equality keeps the selected leading paragraph mark as an empty slice
        if (compare->compareRegionStarts(paragraph->getStart(), end) <= 0)
            break;
        if (slices.size() == kMaxReplacedParagraphs)
            throw std::runtime_error("ReplaceTextSmart selection is too large: more than 10000 paragraphs");

        auto target = clippedCursor(paragraph, start, end);
        const auto original = target->getString();
        const size_t index = slices.size();
        Slice slice{target, index < strings.array.size() ? utf8ToOUString(strings.array[index].str)
                                                        : rtl::OUString(), false, {}};
        slice.changed = original != slice.output;
        const auto begin = target->getStart();
        const auto finish = target->getEnd();
        Reference<css::container::XEnumerationAccess> portions(paragraph, UNO_QUERY_THROW);
        auto children = portions->createEnumeration();
        while (children->hasMoreElements() && !target->isCollapsed())
        {
            Reference<css::text::XTextRange> child(children->nextElement(), UNO_QUERY_THROW);
            if (compare->compareRegionStarts(child->getEnd(), begin) >= 0)
                continue;
            if (compare->compareRegionStarts(child->getStart(), finish) <= 0)
                break;
            Reference<css::beans::XPropertySet> props(child, UNO_QUERY_THROW);
            rtl::OUString type;
            props->getPropertyValue(utf8ToOUString("TextPortionType")) >>= type;
            if (type != "Text")
                throw std::runtime_error("ReplaceTextSmart needs plain text; selection contains "
                                         + utf8FromOUString(type));
            if (!slice.changed)
                continue;
            auto clipped = clippedCursor(child, begin, finish);
            Run run{scalarLength(clipped->getString()), {}};
            if (!run.steps)
                continue;
            for (size_t j = 0; j < run.values.size(); ++j)
                run.values[j] = props->getPropertyValue(utf8ToOUString(kCharProps[j]));
            slice.runs.push_back(std::move(run));
        }
        if (slice.runs.size() > 1 && scalarLength(original) != scalarLength(slice.output))
            throw std::runtime_error("ReplaceTextSmart cannot map length-changing text across formatting runs");
        if (slice.runs.size() == 1)
            slice.runs.front().steps = scalarLength(slice.output);
        slices.push_back(std::move(slice));
        lastParagraph = paragraph;
        if (compare->compareRegionStarts(paragraph->getEnd(), end) <= 0)
            break;
    }
    if (slices.empty())
        throw std::runtime_error("ReplaceTextSmart needs a selection inside a body paragraph");

    auto replace = [&]()
    {
        // Per-run text cursors drift into adjacent replacements. Write one intersection, then
        // rebuild its format ranges from the start of the inserted text in Unicode scalar steps.
        for (auto it = slices.rbegin(); it != slices.rend(); ++it)
        {
            if (!it->changed)
                continue;
            it->target->setString(it->output);
            if (it->output.isEmpty() || it->runs.empty())
                continue;
            const auto finish = it->target->getEnd();
            auto span = body->createTextCursorByRange(it->target->getStart());
            if (!span.is())
                throw std::runtime_error("ReplaceTextSmart cannot create a cursor on the replacement text");
            for (const Run& run : it->runs)
            {
                goRightChecked(span, run.steps, true);
                if (compare->compareRegionStarts(span->getEnd(), finish) < 0)
                    throw std::runtime_error("ReplaceTextSmart formatting extends past the replacement text");
                Reference<css::beans::XPropertySet> props(span, UNO_QUERY_THROW);
                for (size_t j = 0; j < run.values.size(); ++j)
                    props->setPropertyValue(utf8ToOUString(kCharProps[j]), run.values[j]);
                span->collapseToEnd();
            }
            if (compare->compareRegionStarts(span->getEnd(), finish) != 0)
                throw std::runtime_error("ReplaceTextSmart formatting does not cover the replacement text");
        }
        if (strings.array.size() > slices.size())
        {
            Reference<css::text::XTextRange> tail(body->createTextCursorByRange(lastParagraph->getEnd()), UNO_QUERY);
            if (!tail.is())
                throw std::runtime_error("ReplaceTextSmart cannot append after the last paragraph");
            for (size_t i = slices.size(); i < strings.array.size(); ++i)
            {
                body->insertControlCharacter(tail, css::text::ControlCharacter::PARAGRAPH_BREAK, false);
                body->insertString(tail, utf8ToOUString(strings.array[i].str), false);
            }
        }
    };

    const auto manager = sessionUndoManager(sessionKey);
    if (manager->isLocked())
        throw std::runtime_error("ReplaceTextSmart cannot run while the undo manager is locked");
    if (commandOwnsUndoManager(manager))
    {
        replace();
        return; // the command engine commits or rolls back the complete script
    }

    // Writer drops empty contexts. Never undo the caller's previous action if our first write fails.
    static unsigned long long sequence = 0;
    auto title = utf8ToOUString("ReplaceTextSmart #" + std::to_string(++sequence));
    if (manager->isUndoPossible() && manager->getCurrentUndoActionTitle() == title)
        title = utf8ToOUString("ReplaceTextSmart #" + std::to_string(++sequence));
    manager->enterUndoContext(title);
    try
    {
        replace();
    }
    catch (...)
    {
        // A nested foreign context or a failure closing our own may leave no provable rollback.
        // Never undo a different entry or clear the user's entire history to recover.
        try
        {
            manager->leaveUndoContext();
            if (!manager->isUndoPossible() || manager->getCurrentUndoActionTitle() != title)
                throw std::runtime_error("ReplaceTextSmart could not confirm rollback; inspect the document before retrying");
            manager->undo();
            manager->clearRedo();
        }
        catch (const css::uno::Exception& e)
        {
            throw std::runtime_error(std::string("ReplaceTextSmart rollback failed; inspect the document before retrying: ")
                                     + e.Message.toUtf8().getStr());
        }
        throw;
    }
    try
    {
        manager->leaveUndoContext();
    }
    catch (const css::uno::Exception& e)
    {
        throw std::runtime_error(std::string("ReplaceTextSmart could not close its undo context; inspect the document before retrying: ")
                                 + e.Message.toUtf8().getStr());
    }
}

std::string argString(const JsonValue& args, size_t index)
{
    if (!args.isArray() || index >= args.array.size() || !args.array[index].isString())
        throw std::runtime_error("expected string argument");
    return args.array[index].str;
}

// The document's undo manager for this plugin session. executeMethod("Undo"/"Redo"/
// "CanUndo"/"CanRedo") must act on the SAME document the plugin edits; the undo manager
// is the document's own stack, so this is a direct mapping onto an existing UNO owner and
// not a separate undo store. Throws when the document exposes no undo manager.
Reference<css::document::XUndoManager> sessionUndoManager(const std::string& sessionKey)
{
    Reference<css::frame::XModel> model = HostService::instance().modelFor(sessionKey);
    if (!model.is())
        throw std::runtime_error("no document for this plugin session");
    Reference<css::document::XUndoManagerSupplier> supplier(model, UNO_QUERY);
    if (!supplier.is())
        throw std::runtime_error("document does not support undo");
    Reference<css::document::XUndoManager> manager = supplier->getUndoManager();
    if (!manager.is())
        throw std::runtime_error("document does not support undo");
    return manager;
}

// The Calc controller's clipboard text for the current selection. A sheet selection has no
// text cursor, so the transferable is the only UNO path that carries the selected cells.
// The layout is the clipboard's own: rows separated by newlines and cells by tabs. A
// multi-row selection ends with a newline; a single row does not. An empty or non-text
// selection yields an empty string, which is ONLYOFFICE's "nothing selected" reply.
std::string calcSelectionTransferableText(Reference<css::frame::XModel> model)
{
    Reference<css::frame::XController> controller = model->getCurrentController();
    Reference<css::datatransfer::XTransferableSupplier> supplier(controller, UNO_QUERY);
    if (!supplier.is())
        throw std::runtime_error("controller does not support transferables");
    Reference<css::datatransfer::XTransferable> transferable = supplier->getTransferable();
    if (!transferable.is())
        throw std::runtime_error("selection is not transferable");
    css::uno::Sequence<css::datatransfer::DataFlavor> flavors = transferable->getTransferDataFlavors();
    for (sal_Int32 f = 0; f < flavors.getLength(); ++f)
    {
        if (!flavors[f].MimeType.startsWith("text/plain"))
            continue;
        css::uno::Any data;
        try
        {
            data = transferable->getTransferData(flavors[f]);
        }
        catch (const css::datatransfer::UnsupportedFlavorException&)
        {
            // An empty cell advertises text/plain but has no data to transfer.
            return {};
        }
        rtl::OUString text;
        if (data >>= text)
            return text.toUtf8().getStr();
        css::uno::Sequence<sal_Int8> bytes;
        if (data >>= bytes)
        {
            // UTF-8 text flavour delivered as bytes.
            return std::string(reinterpret_cast<const char*>(bytes.getConstArray()),
                               static_cast<std::size_t>(bytes.getLength()));
        }
    }
    return {};
}

// Whether the selected cells form one rectangle larger than a single cell. Only then is the
// split/re-join safe: a single cell's clipboard text is not escaped, so a tab or newline in it
// would be corrupted, and a multi-area selection has no single tab/newline grid to split on.
bool isMultiCellRectangle(Reference<css::frame::XModel> model)
{
    const Reference<css::uno::XInterface> selection = model->getCurrentSelection();
    if (Reference<css::sheet::XSheetCellRanges>(selection, UNO_QUERY).is())
        return false; // multiple disjoint areas
    Reference<css::sheet::XCellRangeAddressable> addressable(selection, UNO_QUERY);
    if (!addressable.is())
        return false;
    const css::table::CellRangeAddress address = addressable->getRangeAddress();
    return address.EndColumn > address.StartColumn || address.EndRow > address.StartRow;
}

// ONLYOFFICE reports the document language as an exact BCP-47 string ("en-US", "fr-FR") and
// plugins compare it against literal option values. The closest shared LibreOffice state is the
// document's default style CharLocale: Writer names it "Standard", Calc "Default". A locale
// without a country degrades to the bare language so the reply stays BCP-47.
std::string documentLanguage(Reference<css::frame::XModel> model)
{
    Reference<css::style::XStyleFamiliesSupplier> families(model, UNO_QUERY);
    if (!families.is())
        throw std::runtime_error("document does not expose style families");
    const bool calc = Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is();
    const char* familyName = calc ? "CellStyles" : "ParagraphStyles";
    Reference<css::container::XNameAccess> family;
    if (!(families->getStyleFamilies()->getByName(utf8ToOUString(familyName)) >>= family) || !family.is())
        throw std::runtime_error(std::string("document has no ") + familyName);
    // Calc names its default cell style "Default"; Writer's default paragraph style is exposed
    // as "Default Paragraph Style" (older/alternate trees call it "Standard").
    const char* candidates[] = {"Default", "Default Paragraph Style", "Standard"};
    Reference<css::beans::XPropertySet> style;
    for (const char* candidate : candidates)
    {
        if (!family->hasByName(utf8ToOUString(candidate)))
            continue;
        css::uno::Any value = family->getByName(utf8ToOUString(candidate));
        if ((value >>= style) && style.is())
            break;
    }
    if (!style.is())
        throw std::runtime_error("document has no default style with a CharLocale");
    css::lang::Locale locale;
    if (!(style->getPropertyValue(utf8ToOUString("CharLocale")) >>= locale))
        throw std::runtime_error("Default style has no CharLocale");
    const std::string language = locale.Language.toUtf8().getStr();
    const std::string country = locale.Country.toUtf8().getStr();
    if (language.empty())
        return "en-US";
    return country.empty() ? language : language + "-" + country;
}

// Inserts an HTML fragment at the caret without the system clipboard. The item-14 crash was a
// nested g_main_loop_run from gtk_clipboard_wait_*, so this path must never touch GTK. Instead
// the HTML travels as an in-memory SequenceInputStream: Writer's insertDocumentFromURL reads
// MediaDescriptor "InputStream" and skips the URL fetch entirely, and the insert runs inside one
// UnoActionContext, so the fragment is a single Undo action.
void insertHtmlAtCaret(const std::string& sessionKey, const std::string& html)
{
    Reference<css::text::XTextViewCursor> view = writerCursor(sessionKey);
    Reference<css::text::XTextRange> caret(view, UNO_QUERY);
    if (!caret.is())
        throw std::runtime_error("view cursor is not a text range");
    // Clone a model-level cursor: the view cursor does not export XDocumentInsertable.
    Reference<css::text::XTextCursor> cursor = view->getText()->createTextCursorByRange(caret);
    if (!cursor.is())
        throw std::runtime_error("cannot clone a cursor at the caret");
    Reference<css::document::XDocumentInsertable> insertable(cursor, UNO_QUERY);
    if (!insertable.is())
        throw std::runtime_error("text cursor cannot insert a document");
    css::uno::Sequence<sal_Int8> bytes(static_cast<sal_Int32>(html.size()));
    if (!html.empty())
        std::memcpy(bytes.getArray(), html.data(), html.size());
    Reference<css::io::XSeekableInputStream> stream = css::io::SequenceInputStream::createStreamFromSequence(
        HostService::instance().context(), bytes);
    if (!stream.is())
        throw std::runtime_error("cannot create the HTML input stream");
    css::uno::Sequence<css::beans::PropertyValue> options(2);
    options[0].Name = "InputStream";
    options[0].Value <<= stream;
    options[1].Name = "FilterName";
    options[1].Value <<= utf8ToOUString("HTML (StarWriter)");
    // The URL is a label only: SfxMedium takes the InputStream and skips the URL open branch.
    insertable->insertDocumentFromURL(utf8ToOUString("private:stream"), options);
}

// The separator a plugin asked for, or the ONLYOFFICE default when it did not ask. The SDK
// forwards unset properties as undefined, so this host is where the defaults take effect.
// Api.GetSelectedText defaults: TableCellSeparator "\t", TableRowSeparator "\r\n".
std::string selectionSeparator(const JsonValue& args, const char* key, const char* fallback)
{
    if (!args.isArray() || args.array.empty() || !args.array[0].isObject())
        return fallback;
    const JsonValue* value = args.array[0].get(key);
    if (!value || !value->isString())
        return fallback;
    return value->str;
}

// Re-joins Calc's transferable text (rows on "\n", cells on "\t") with the separators the
// plugin asked for. Upstream plugins split the result on those separators, so the host must
// honour them instead of always returning the clipboard's own tab/newline layout.
std::string rejoinCalcSelection(const std::string& transferableText, const std::string& cellSeparator,
                                 const std::string& rowSeparator)
{
    // Split rows on newlines. A multi-row transferable ends with a newline, which yields one
    // trailing empty element that must not become an extra empty row.
    std::vector<std::string> rows;
    std::string row;
    for (const char c : transferableText)
    {
        if (c == '\n')
        {
            rows.push_back(row);
            row.clear();
            continue;
        }
        row += c;
    }
    if (!row.empty())
        rows.push_back(row);

    std::string out;
    for (std::size_t r = 0; r < rows.size(); ++r)
    {
        if (r)
            out += rowSeparator;
        // Split the row's cells on tabs and re-join them with the requested cell separator.
        std::string cell;
        bool first = true;
        for (const char c : rows[r])
        {
            if (c == '\t')
            {
                if (!first)
                    out += cellSeparator;
                out += cell;
                cell.clear();
                first = false;
                continue;
            }
            cell += c;
        }
        if (!first)
            out += cellSeparator;
        out += cell;
    }
    return out;
}

// Base64 for the GetImageDataFromSelection payload. Self-contained, matching the bridge's
// existing small-helper style (jsonEscape, utf8ToOUString).
std::string encodeBase64(const css::uno::Sequence<sal_Int8>& bytes)
{
    static const char* table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    const sal_Int8* p = bytes.getConstArray();
    std::size_t n = static_cast<std::size_t>(bytes.getLength());
    std::string out;
    out.reserve(((n + 2) / 3) * 4);
    std::size_t i = 0;
    while (i + 3 <= n)
    {
        unsigned v = (static_cast<unsigned char>(p[i]) << 16)
                     | (static_cast<unsigned char>(p[i + 1]) << 8)
                     | static_cast<unsigned char>(p[i + 2]);
        out += table[(v >> 18) & 63];
        out += table[(v >> 12) & 63];
        out += table[(v >> 6) & 63];
        out += table[v & 63];
        i += 3;
    }
    if (n - i == 1)
    {
        unsigned v = static_cast<unsigned char>(p[i]) << 16;
        out += table[(v >> 18) & 63];
        out += table[(v >> 12) & 63];
        out += "==";
    }
    else if (n - i == 2)
    {
        unsigned v = (static_cast<unsigned char>(p[i]) << 16)
                     | (static_cast<unsigned char>(p[i + 1]) << 8);
        out += table[(v >> 18) & 63];
        out += table[(v >> 12) & 63];
        out += table[(v >> 6) & 63];
        out += "=";
    }
    return out;
}

// A word cursor anchored at the caret, cloned from the view cursor so moving it does not
// hijack the user's selection. Throws when the document has no text (e.g. Calc), matching
// the documented Writer-only behavior of GetSelectedText.
Reference<css::text::XWordCursor> wordCursorAtCaret(const std::string& sessionKey)
{
    Reference<css::text::XTextViewCursor> view = writerCursor(sessionKey);
    Reference<css::text::XTextRange> caret(view, UNO_QUERY);
    if (!caret.is())
        throw std::runtime_error("view cursor is not a text range");
    Reference<css::text::XTextCursor> cloned = view->getText()->createTextCursorByRange(caret);
    if (!cloned.is())
        throw std::runtime_error("cannot clone a cursor at the caret");
    Reference<css::text::XWordCursor> word(cloned, UNO_QUERY);
    if (!word.is())
        throw std::runtime_error("cloned cursor does not support word navigation");
    return word;
}

// ---------------------------------------------------------------------------
// Content-control registry (MLR-69): a stable, selector-safe string token per
// live Writer content control, shared by every plugin session on the same
// model. ONLYOFFICE hands plugins an opaque "InternalId"; LO 25.8 has no such
// property (Id may repeat across controls, index/offset shift on edits), so
// the host owns the identity. A retained XTextContent compares equal across
// re-enumerations (UNO wrapper reuse), so a token survives "Refresh list" and
// all four content-control methods work as separate executeMethods - which is
// exactly how the pinned examples use them.
//
// Lifecycle: entries are pruned after every COMPLETE supplier enumeration (a
// control the document no longer yields is gone). Tokens are never reused, so
// a stale id cannot silently navigate to a newer control. A saved file that is
// closed and reopened is a new XComponent and therefore a new token sequence.
struct ControlEntry
{
    // WEAK on purpose: a strong reference to a control keeps its document alive, so a closed
    // document would never dispose. get() returns null once the control is gone.
    css::uno::WeakReference<css::text::XTextContent> control;
};

// Identity is the live XComponent pointer: a reopened document is a distinct
// object, so its map (and token sequence) starts fresh. Tokens are
// "cc" + a per-model monotonic counter, always selector-safe (navigation uses
// them as element ids in `$('#divG #' + id)`).
struct ControlRegistryState
{
    std::map<css::lang::XComponent*, std::map<std::string, ControlEntry>> entries;
    std::map<css::lang::XComponent*, std::uint64_t> nextToken;
};

ControlRegistryState& controlRegistry()
{
    static ControlRegistryState s;
    return s;
}

Reference<css::frame::XModel> modelForSession(const std::string& sessionKey)
{
    Reference<css::frame::XModel> model = HostService::instance().modelFor(sessionKey);
    if (!model.is())
        throw std::runtime_error("no document for this plugin session");
    return model;
}

// Parses a token and returns the control it names for this model, or throws
// when the token is unknown/stale in this document. Tokens are per-model, so a
// token from a different document can never resolve here.
Reference<css::text::XTextContent> controlByToken(const std::string& sessionKey, const std::string& token)
{
    Reference<css::frame::XModel> model = modelForSession(sessionKey);
    Reference<css::lang::XComponent> component(model, css::uno::UNO_QUERY_THROW);
    auto bucket = controlRegistry().entries.find(component.get());
    if (bucket == controlRegistry().entries.end())
        throw std::runtime_error("content control id is not known in this document");
    auto found = bucket->second.find(token);
    if (found == bucket->second.end())
        throw std::runtime_error("content control id is not known in this document");
    Reference<css::text::XTextContent> control(found->second.control.get(), UNO_QUERY);
    if (!control.is())
        throw std::runtime_error("content control no longer exists");
    return control;
}

// Enumerates every content control of the document (body AND table cells) via
// the supplier. The supplier is what makes table-cell controls visible; a
// paragraph-portion walk sees body controls only. Cost is C indexed reads and
// LO sorts its internal vector on each access (O(C^2 log C) worst case), which
// stays cheap for realistic documents and is measured by the slice gate.
std::vector<Reference<css::text::XTextContent>> enumerateContentControls(const std::string& sessionKey)
{
    std::vector<Reference<css::text::XTextContent>> out;
    Reference<css::frame::XModel> model = modelForSession(sessionKey);
    Reference<css::text::XContentControlsSupplier> supplier(model, UNO_QUERY);
    if (!supplier.is())
        return out; // older runtime: no content-control API. Report empty, not a partial body list.
    Reference<css::container::XIndexAccess> controls(supplier->getContentControls(), UNO_QUERY);
    if (!controls.is())
        return out;
    const sal_Int32 count = controls->getCount();
    out.reserve(static_cast<size_t>(count));
    for (sal_Int32 i = 0; i < count; ++i)
    {
        Reference<css::text::XTextContent> control;
        if (!(controls->getByIndex(i) >>= control) || !control.is())
            continue;
        out.push_back(control);
    }
    return out;
}

std::string controlTag(const Reference<css::text::XTextContent>& control)
{
    Reference<css::beans::XPropertySet> props(control, UNO_QUERY);
    if (!props.is())
        return std::string();
    try
    {
        return props->getPropertyValue(utf8ToOUString("Tag")).get<rtl::OUString>().toUtf8().getStr();
    }
    catch (const css::beans::UnknownPropertyException&)
    {
        return std::string();
    }
}

long controlId(const Reference<css::text::XTextContent>& control)
{
    Reference<css::beans::XPropertySet> props(control, UNO_QUERY);
    if (!props.is())
        return 0;
    try
    {
        return props->getPropertyValue(utf8ToOUString("Id")).get<sal_Int32>();
    }
    catch (const css::beans::UnknownPropertyException&)
    {
        return 0;
    }
}

// Assigns a token to each control and returns the document's current controls in
// supplier order as {token, control} pairs. A control not seen in this complete
// enumeration is retired so a deleted control cannot be reached again.
std::vector<std::pair<std::string, Reference<css::text::XTextContent>>>
syncContentControls(const std::string& sessionKey)
{
    Reference<css::frame::XModel> model = modelForSession(sessionKey);
    Reference<css::lang::XComponent> component(model, css::uno::UNO_QUERY_THROW);
    auto& registry = controlRegistry();
    std::map<std::string, ControlEntry>& bucket = registry.entries[component.get()];
    std::uint64_t& next = registry.nextToken[component.get()];
    if (next == 0)
        next = 1;

    const auto live = enumerateContentControls(sessionKey);
    std::set<css::text::XTextContent*> seen;
    std::vector<std::pair<std::string, Reference<css::text::XTextContent>>> out;
    out.reserve(live.size());
    for (const auto& control : live)
    {
        seen.insert(control.get());
        // Existing token for this exact live object (UNO wrapper reuse keeps the pointer stable
        // across re-enumeration); otherwise mint the next per-model token.
        std::string token;
        for (const auto& [candidate, entry] : bucket)
        {
            Reference<css::text::XTextContent> held(entry.control.get(), UNO_QUERY);
            if (held.is() && held.get() == control.get())
            {
                token = candidate;
                break;
            }
        }
        if (token.empty())
        {
            token = "cc" + std::to_string(next++);
            bucket[token] = ControlEntry{css::uno::WeakReference<css::text::XTextContent>(control)};
        }
        out.emplace_back(token, control);
    }
    // Retire any entry whose control is dead or no longer returned by the supplier.
    for (auto it = bucket.begin(); it != bucket.end();)
    {
        Reference<css::text::XTextContent> held(it->second.control.get(), UNO_QUERY);
        if (!held.is() || seen.count(held.get()) == 0)
            it = bucket.erase(it);
        else
            ++it;
    }
    return out;
}

// The live view cursor of the document, or a throw.
Reference<css::text::XTextViewCursor> contentViewCursor(const std::string& sessionKey)
{
    Reference<css::frame::XModel> model = modelForSession(sessionKey);
    Reference<css::frame::XController> controller = model->getCurrentController();
    Reference<css::text::XTextViewCursorSupplier> supplier(controller, UNO_QUERY);
    if (!supplier.is())
        throw std::runtime_error("the document has no text view cursor");
    return supplier->getViewCursor();
}

// Selects a control's whole range with the live view cursor (no content edit). Not provably Undo-free in
// every Writer state (a live-caret move can commit a pending table-cell number), which is why the caller
// is edit-gated; see isReadOnlyMethod in protocol_adapter.cxx.
// The control itself is an XText (its own story), so both endpoints are cursors
// in that inner story: gotoRange(start,false) collapses to the start and
// gotoRange(end,true) extends to the end. Measured on 25.8.7.3: this selects
// exactly the control's text. The anchor range is only the fallback for a
// control that exposes no inner text (its own story is empty).
void selectControlRange(const std::string& sessionKey, const Reference<css::text::XTextContent>& control)
{
    Reference<css::text::XTextViewCursor> view = contentViewCursor(sessionKey);
    Reference<css::text::XText> story(control, UNO_QUERY);
    Reference<css::text::XTextRange> start;
    Reference<css::text::XTextRange> end;
    if (story.is())
    {
        // Two DISTINCT cursors: a cursor is a live position, so reusing one for both
        // endpoints would alias them (moving the "end" would move the "start").
        Reference<css::text::XTextCursor> startCursor = story->createTextCursor();
        startCursor->gotoStart(false);
        start = Reference<css::text::XTextRange>(startCursor, UNO_QUERY);
        Reference<css::text::XTextCursor> endCursor = story->createTextCursor();
        endCursor->gotoEnd(false);
        end = Reference<css::text::XTextRange>(endCursor, UNO_QUERY);
    }
    else
    {
        // Defensive: a control with no inner XText (nothing yet observed in
        // 25.8). The anchor endpoints are then the only story to address.
        Reference<css::text::XTextRange> range(control->getAnchor(), UNO_QUERY);
        if (!range.is())
            throw std::runtime_error("content control has no text range");
        start = range->getStart();
        end = range->getEnd();
    }
    if (!start.is() || !end.is())
        throw std::runtime_error("content control has no text range");
    view->gotoRange(start, false);
    view->gotoRange(end, true);
}

// Places the collapsed live caret at the control's start or end INSIDE its own
// story (the control is an XText). Using the anchor's boundary points instead
// leaves the caret at the story edge - the next setString then inserts OUTSIDE
// the control (measured on 25.8.7.3), which is exactly the failure the gate
// caught. The anchor range is again only the fallback for a story-less control.
void moveCursorIntoControl(
    const std::string& sessionKey, const Reference<css::text::XTextContent>& control, bool atStart)
{
    Reference<css::text::XTextViewCursor> view = contentViewCursor(sessionKey);
    Reference<css::text::XText> story(control, UNO_QUERY);
    Reference<css::text::XTextRange> target;
    if (story.is())
    {
        Reference<css::text::XTextCursor> cursor = story->createTextCursor();
        if (atStart)
            cursor->gotoStart(false);
        else
            cursor->gotoEnd(false);
        target = Reference<css::text::XTextRange>(cursor, UNO_QUERY);
    }
    else
    {
        Reference<css::text::XTextRange> range(control->getAnchor(), UNO_QUERY);
        if (!range.is())
            throw std::runtime_error("content control has no text range");
        target = atStart ? range->getStart() : range->getEnd();
    }
    if (!target.is())
        throw std::runtime_error("content control has no text range");
    view->gotoRange(target, false);
}

// The token of the content control containing the view cursor's start, or null.
std::string currentControlToken(const std::string& sessionKey)
{
    Reference<css::text::XTextViewCursor> view = contentViewCursor(sessionKey);
    const auto pairs = syncContentControls(sessionKey);
    for (const auto& [token, control] : pairs)
    {
        Reference<css::text::XTextRange> range(control->getAnchor(), UNO_QUERY);
        if (!range.is())
            continue;
        Reference<css::text::XTextRangeCompare> compare(range->getText(), UNO_QUERY);
        if (!compare.is())
            continue;
        try
        {
            if (compare->compareRegionStarts(range->getStart(), view->getStart()) >= 0
                && compare->compareRegionStarts(range->getEnd(), view->getStart()) <= 0)
                return "\"" + token + "\"";
        }
        catch (const css::uno::Exception&)
        {
            continue; // a different text story cannot be compared; not this control
        }
    }
    return "null";
}
}

// Function-try-block: a css::uno::Exception does not derive from std::exception, so it is converted here to a
// std::runtime_error that the caller (reached from C code) can handle.
std::string callDocumentMethod(const std::string& sessionKey, const std::string& name, const std::string& argsJson)
try
{
    // Parsed once for every branch that reads a positional argument. Array-ness is checked by the
    // branch that needs it: upstream also calls executeMethod with an object (PasteHtml, ResizeWindow),
    // and those must reach the "method not supported" throw, not a bogus argument error.
    JsonValue args;
    if (!parseJson(argsJson, args))
        throw std::runtime_error("arguments are not valid JSON");
    if (name == "GetSelectedText")
    {
        // Writer: the view cursor already holds the selection as text.
        // Calc: a sheet selection has no text cursor, so read the controller transferable and
        // re-join it with the separators the plugin asked for (upstream translation, typography
        // and converter plugins split the reply on TableCellSeparator/TableRowSeparator).
        Reference<css::frame::XModel> model = HostService::instance().modelFor(sessionKey);
        if (!model.is())
            throw std::runtime_error("no document for this plugin session");
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
        {
            const std::string cellSeparator = selectionSeparator(args, "TableCellSeparator", "\t");
            const std::string rowSeparator = selectionSeparator(args, "TableRowSeparator", "\r\n");
            const std::string text = calcSelectionTransferableText(model);
            const std::string reply = isMultiCellRectangle(model)
                ? rejoinCalcSelection(text, cellSeparator, rowSeparator)
                : text;
            return "\"" + jsonEscape(reply) + "\"";
        }
        // Writer: join the covered body paragraphs with the requested ParaSeparator (upstream
        // converters split the reply on it, e.g. Serbian Text Converter splits on "\r"), keeping a
        // soft line break WITHIN a paragraph as "\n" (NewLineSeparator). A view-cursor getString()
        // joins paragraphs with "\n" and ignores the requested separator, so a multi-paragraph
        // selection collapsed into one "\n"-joined "paragraph" for the plugin.
        const std::string paraSeparator = selectionSeparator(args, "ParaSeparator", "\n");
        return "\"" + jsonEscape(writerSelectionText(sessionKey, paraSeparator)) + "\"";
    }
    if (name == "GetVersion")
        return std::string("\"") + kHostApiVersion + "\"";
    if (name == "GetSelectionType")
    {
        // ONLYOFFICE returns "none" | "text" | "drawing". Calc always has an
        // active cell, so a sheet selection is "text"; the translation plugins
        // use that answer to take the selection-replacing path. Writer reports
        // "text" only for a non-empty selection. Graphical selections report
        // "none" (GetImageDataFromSelection is the supported image path).
        Reference<css::frame::XModel> model = HostService::instance().modelFor(sessionKey);
        if (!model.is())
            throw std::runtime_error("no document for this plugin session");
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            return "\"text\"";
        Reference<css::text::XTextViewCursor> cursor = writerCursor(sessionKey);
        return cursor->getString().isEmpty() ? "\"none\"" : "\"text\"";
    }
    if (name == "GetSelectedContent")
    {
        if (!args.isArray())
            throw std::runtime_error("GetSelectedContent arguments must be a JSON array");
        // ONLYOFFICE executeMethod("GetSelectedContent", [{type:"text"}]) returns the current
        // selection as text; {type:"html"} is the only other documented format and is not
        // implemented here. Refuse it explicitly instead of answering a text request silently.
        if (!args.array.empty())
        {
            const JsonValue& prop = args.array[0];
            if (!prop.isObject())
                throw std::runtime_error("GetSelectedContent expects a properties object");
            if (const JsonValue* type = prop.get("type"))
            {
                if (!type->isString())
                    throw std::runtime_error("GetSelectedContent type must be a string");
                if (type->str != "text")
                    throw std::runtime_error("unsupported GetSelectedContent type: " + type->str);
            }
        }
        Reference<css::frame::XModel> model = HostService::instance().modelFor(sessionKey);
        if (!model.is())
            throw std::runtime_error("no document for this plugin session");
        // Writer: same paragraph-aware join as GetSelectedText above (the clipboard transferable
        // does not expose a plain text/plain flavour). GetSelectedContent documents no
        // ParaSeparator property, so paragraphs are joined with "\n".
        const bool isCalc = Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is();
        if (!isCalc)
        {
            return "\"" + jsonEscape(writerSelectionText(sessionKey, "\n")) + "\"";
        }
        // Calc: a sheet selection has no text cursor, so read the controller transferable
        // (shared with GetSelectedText above, which additionally re-joins on the plugin's
        // separators; GetSelectedContent returns the clipboard layout verbatim).
        return "\"" + jsonEscape(calcSelectionTransferableText(model)) + "\"";
    }
    if (name == "ReplaceTextSmart")
    {
        // executeMethod("ReplaceTextSmart", [[...strings]]) shares ONE owner with the
        // Api.ReplaceTextSmart shim (api_bridge nativeCall delegates here). The old api_bridge copy
        // was reachable only from the shim; the plugin's executeMethod went to the "method not
        // supported" throw at the bottom of this function. See replaceTextSmartInWriter (MLR-73).
        replaceTextSmartInWriter(sessionKey, args);
        return "true";
    }
    if (name == "PasteText")
    {
        const std::string text = argString(args, 0);
        // Calc has no text cursor; the bounded cell writer owns the spreadsheet path
        // (one Undo, literal text, merged/array/protection preflights).
        Reference<css::frame::XModel> model = HostService::instance().modelFor(sessionKey);
        if (model.is() && Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            return callCalcPasteText(sessionKey, argsJson);
        Reference<css::text::XTextViewCursor> cursor = writerCursor(sessionKey);
        // setString replaces the selection, or inserts at the caret when nothing is selected.
        cursor->setString(utf8ToOUString(text));
        return "true";
    }
    if (name == "GetCurrentWord")
    {
        Reference<css::text::XWordCursor> word = wordCursorAtCaret(sessionKey);
        word->gotoStartOfWord(false);
        word->gotoEndOfWord(true);
        return "\"" + jsonEscape(word->getString().toUtf8().getStr()) + "\"";
    }
    if (name == "GetDocumentLang")
    {
        Reference<css::frame::XModel> model = HostService::instance().modelFor(sessionKey);
        if (!model.is())
            throw std::runtime_error("no document for this plugin session");
        return "\"" + jsonEscape(documentLanguage(model)) + "\"";
    }
    if (name == "PasteHtml")
    {
        // Upstream always sends [htmlString] (optionally followed by a merge options object).
        // Calc has no rich-text model to receive HTML, so it is refused explicitly instead of
        // silently degrading to literal text.
        const std::string html = argString(args, 0);
        Reference<css::frame::XModel> model = HostService::instance().modelFor(sessionKey);
        if (!model.is())
            throw std::runtime_error("no document for this plugin session");
        if (Reference<css::sheet::XSpreadsheetDocument>(model, UNO_QUERY).is())
            throw std::runtime_error("PasteHtml is Writer-only");
        insertHtmlAtCaret(sessionKey, html);
        return "true";
    }
    if (name == "ReplaceCurrentWord")
    {
        const std::string text = argString(args, 0);
        Reference<css::text::XWordCursor> word = wordCursorAtCaret(sessionKey);
        word->gotoStartOfWord(false);
        word->gotoEndOfWord(true);
        word->setString(utf8ToOUString(text));
        return "true";
    }
    if (name == "GetImageDataFromSelection")
    {
        // The controller's transferable already encodes "what is selected" for Writer and Calc,
        // including graphical selections, so cursor/shape distinctions stay inside UNO.
        Reference<css::frame::XModel> model = HostService::instance().modelFor(sessionKey);
        if (!model.is())
            throw std::runtime_error("no document for this plugin session");
        Reference<css::frame::XController> controller = model->getCurrentController();
        Reference<css::datatransfer::XTransferableSupplier> supplier(controller, UNO_QUERY);
        if (!supplier.is())
            throw std::runtime_error("controller does not support transferables");
        Reference<css::datatransfer::XTransferable> transferable = supplier->getTransferable();
        if (!transferable.is())
            throw std::runtime_error("selection is not transferable");
        css::uno::Sequence<css::datatransfer::DataFlavor> flavors = transferable->getTransferDataFlavors();
        for (sal_Int32 f = 0; f < flavors.getLength(); ++f)
        {
            if (flavors[f].MimeType != "image/png")
                continue;
            css::uno::Any data = transferable->getTransferData(flavors[f]);
            css::uno::Sequence<sal_Int8> bytes;
            if (!(data >>= bytes) || bytes.getLength() == 0)
                throw std::runtime_error("image/png flavor delivered no bytes");
            // Return the pixels actually exported by UNO, not the shape's layout size.
            const auto* p = reinterpret_cast<const unsigned char*>(bytes.getConstArray());
            if (bytes.getLength() < 33 || std::memcmp(p, "\x89PNG\r\n\x1a\n\0\0\0\x0dIHDR", 16) != 0)
                throw std::runtime_error("invalid PNG header");
            auto dimension = [](const unsigned char* b) {
                return (std::uint32_t(b[0]) << 24) | (std::uint32_t(b[1]) << 16)
                       | (std::uint32_t(b[2]) << 8) | std::uint32_t(b[3]);
            };
            const auto width = dimension(p + 16), height = dimension(p + 20);
            if (!width || !height || width > 0x7fffffffu || height > 0x7fffffffu)
                throw std::runtime_error("invalid PNG dimensions");
            return "{\"width\":" + std::to_string(width) + ",\"height\":" + std::to_string(height)
                   + ",\"src\":\"data:image/png;base64," + encodeBase64(bytes) + "\"}";
        }
        throw std::runtime_error("selection contains no image");
    }
    if (name == "CanUndo" || name == "CanRedo")
    {
        // The plugin polls this to decide whether its "revert" button is offered. ONLYOFFICE
        // answers a boolean; a document without an undo stack answers false rather than throwing
        // so a poll cannot break the plugin's UI.
        Reference<css::document::XUndoManager> manager;
        try
        {
            manager = sessionUndoManager(sessionKey);
        }
        catch (const std::runtime_error&)
        {
            return "false";
        }
        const bool possible = name == "CanUndo" ? manager->isUndoPossible() : manager->isRedoPossible();
        return possible ? "true" : "false";
    }
    if (name == "Undo" || name == "Redo")
    {
        // Upstream plugins (Text Cleaner, Text Highlighter) revert a batch by calling Undo once
        // per applied step. This maps onto the document's own stack, so it reverts exactly what a
        // user's Ctrl+Z would. A locked stack (a command is running) is refused explicitly instead
        // of reporting a no-op success. The reply is the boolean ONLYOFFICE documents.
        Reference<css::document::XUndoManager> manager = sessionUndoManager(sessionKey);
        if (manager->isLocked())
            throw std::runtime_error("undo manager is locked by a running command");
        const bool possible = name == "Undo" ? manager->isUndoPossible() : manager->isRedoPossible();
        if (!possible)
            return "false";
        if (name == "Undo")
            manager->undo();
        else
            manager->redo();
        return "true";
    }
    if (name == "GetAllContentControls")
    {
        // ONLYOFFICE returns one record per content control: {InternalId, Id, Tag}. InternalId is
        // the host's document-scoped token (LO has no native stable id). Id and Tag are the
        // control's own properties (Tag "" when unset, Id 0 when never set), so a caller that
        // needs a field subset still sees the real values. Read-only: no Undo action is added.
        const auto pairs = syncContentControls(sessionKey);
        std::string out = "[";
        for (size_t i = 0; i < pairs.size(); ++i)
        {
            const std::string tag = controlTag(pairs[i].second);
            const long id = controlId(pairs[i].second);
            if (i)
                out += ",";
            out += "{\"InternalId\":\"" + pairs[i].first + "\",\"Id\":" + std::to_string(id)
                + ",\"Tag\":\"" + jsonEscape(tag) + "\"}";
        }
        out += "]";
        return out;
    }
    if (name == "GetCurrentContentControl")
    {
        // Token of the content control containing the view cursor's start, or null. Read-only.
        return currentControlToken(sessionKey);
    }
    if (name == "SelectContentControl")
    {
        // executeMethod("SelectContentControl", [InternalId]): select the whole control. This moves the
        // user's view selection (that is the call's contract) and makes no content edit; it is edit-gated
        // because a live-caret move is not provably Undo-free in every Writer state.
        const std::string token = argString(args, 0);
        selectControlRange(sessionKey, controlByToken(sessionKey, token));
        return "null";
    }
    if (name == "MoveCursorToContentControl")
    {
        // executeMethod("MoveCursorToContentControl", [InternalId, isBegin]). The pinned SDK maps an
        // omitted isBegin to TRUE (start); false places the caret at the end. A collapse needs just
        // the one endpoint. No content edit, but edit-gated (a live-caret move is not provably Undo-free).
        const std::string token = argString(args, 0);
        const Reference<css::text::XTextContent> control = controlByToken(sessionKey, token);
        bool atStart = true;
        if (args.isArray() && args.array.size() > 1 && args.array[1].kind == JsonValue::Kind::Bool)
            atStart = args.array[1].boolean;
        moveCursorIntoControl(sessionKey, control, atStart);
        return "null";
    }
#ifdef PH_TEST_HOOKS
    if (name == "LogTest")
    {
        // Test-only: the hello fixture reports its check results through the log file.
        logEvent("plugin-test", argString(args, 0).c_str(), argString(args, 1));
        return "true";
    }
#endif
    throw std::runtime_error("method not supported: " + name);
}
catch (const css::uno::Exception& e)
{
    throw std::runtime_error(std::string("UNO error: ")
                             + ::rtl::OUStringToOString(e.Message, RTL_TEXTENCODING_UTF8).getStr());
}
}
